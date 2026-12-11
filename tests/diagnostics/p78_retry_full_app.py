#!/usr/bin/env python3
"""Issue #209: real App/native recovery after one deliberately withheld reply.

Run on unmodified main for the red, then on the product patch for the green:
  python tests/diagnostics/p78_retry_full_app.py --out /tmp/p78-retry-red \
    --browser /path/to/chrome --native-dir /tmp/p78-native

Only the first grid-trial-query HTTP response in each fresh browser context is
held for 18 seconds. The actual native reply is recorded; the App's original
AbortSignal.timeout(15000) remains in effect. No product JS, native result,
recovery function, deadline, or input value is replaced. This is fault injection,
not a reproduction or explanation of the historical natural P78 timeout.

--action cancel checks real Tab/Escape after the failure and retains the draft.
--action stale creates a native source, edits its name through the UI, then
injects a legal external preview/confirm changing the source from 600 to 700 mm.
The trial is a read-only query (R32), not a formal preview (R54/D57): the retry
must query the current inputs as before and become ready, without writing the
World or the retained raw draft.
--action stale-direct and --action draft-limit hold no reply (no fault). They
check that the trial behaves as before #572: an externally updated source, or an
unsaved 17th draft (16-draft cap), must not block the read-only trial query.
--width 1400 or 390 narrows a diagnostic; omit it for both required viewports.

The test uses real clicks / Enter, with 1400x1000 and 390x844 viewports. Every
case uses an isolated browser context, the owned loopback service, and TEMP
feedback/output. Existing services and user profiles are never touched.
Exit 0: both cases pass. Exit 1: named product assertion. Exit 2: setup/tool error.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from urllib.request import urlopen

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


INIT = r"""(() => {
  const realFetch=window.fetch;
  window.__p78Events=[]; let request=0;
  const emit=(event,data={})=>window.__p78Events.push({event,ms:performance.now(),...data});
  window.fetch=function(input,options){
    let command;try{command=JSON.parse(options?.body||'{}').cmd;}catch{}
    if(!command)return realFetch.apply(this,arguments);
    const id=++request;emit('fetch.begin',{id,command});
    options.signal?.addEventListener('abort',()=>emit('fetch.abort',{
      id,command,name:options.signal.reason?.name,message:options.signal.reason?.message
    }),{once:true});
    return realFetch.apply(this,arguments).then(r=>{
      emit('fetch.response',{id,command,status:r.status});return r;
    },e=>{emit('fetch.reject',{id,command,name:e.name,message:e.message});throw e;});
  };
  new MutationObserver(records=>{for(const r of records)if(r.target.id==='igTrial')
    emit('trial.state',{old:r.oldValue,state:r.target.dataset.trialState});
  }).observe(document,{subtree:true,attributes:true,attributeOldValue:true,attributeFilter:['data-trial-state']});
})();"""

UI_STATE = r"""() => {
  const retry=document.getElementById('igTrialRetry');
  const g=retry?.getBoundingClientRect();
  const center=g?document.elementFromPoint(g.left+g.width/2,g.top+g.height/2):null;
  return {connection:{phase:connection.phase,error:connection.error,recovering:connection.recovering},
    workspaceOpen:!!document.getElementById('infiniteGridWorkspace')?.open,
    trial:document.getElementById('igTrial')?.dataset.trialState,
    note:document.getElementById('igTrialNote')?.textContent,
    ghosts:document.querySelectorAll('[data-ig-trial-ghost]').length,
    dimensions:['X','Y','Width','Height'].map(k=>document.getElementById('igTrial'+k)?.value),
    retry:retry?{hidden:retry.hidden,disabled:retry.disabled,rect:g.toJSON(),
      hit:!!g.width&&!!g.height&&(center===retry||retry.contains(center)),focused:document.activeElement===retry}:null,
    sameDialog:window.__p78Owner?.dialog===document.getElementById('infiniteGridWorkspace'),
    sameTrial:window.__p78Owner?.trial===document.getElementById('igTrial'),
    sameContext:window.__p78Owner?.context===ReferenceWorkspace.context(),
    sameFrame:window.__p78Owner?.frame===ReferenceWorkspace.history.frame};
}"""

APP_VALUE = r"""async() => {
  const dump=await apiRequest('dump'),engineering=await apiRequest('engineering-read');
  if(!dump.ok||!engineering.ok)throw Error('P78_SNAPSHOT_READ_FAILED');
  const h=ReferenceWorkspace.history;
  return {dump:dump.text,nativeRevision:engineering.revision,
    project:ReferenceWorkspace.getProjectState(),
    history:{undo:h.undo.length,redo:h.redo.length,group:!!h.group},
    draft:ReferenceWorkspace.readFeatureAttachment('grid-draft')};
}"""


NO_FAULT=("stale-direct","draft-limit")


async def external_source_change(context,url,case_dir,source_id,before,emit,check):
    definition=f"grid-system {source_id} name-hex 503738 main-along none u repeat 0 700 v repeat 0 400"
    preview=await (await context.request.post(url+"api",data={"cmd":"line preview "+definition})).json()
    save(case_dir/"external-preview.json",preview)
    if not preview.get("preview",{}).get("valid"):
        raise RuntimeError("P78_EXTERNAL_FIXTURE_PREVIEW_INVALID: "+json.dumps(preview,ensure_ascii=False))
    command="line confirm "+str(preview["preview"]["token"])
    external_change=await (await context.request.post(url+"api",data={"cmd":command})).json()
    emit("injection.external-source-change",command=command,result=external_change)
    check("P78_EXTERNAL_SOURCE_CHANGED",external_change.get("ok"),external_change)
    dump=await (await context.request.post(url+"api",data={"cmd":"dump"})).json()
    engineering=await (await context.request.post(url+"api",data={"cmd":"engineering-read"})).json()
    external={"dump":dump.get("text"),"nativeRevision":engineering.get("revision")}
    save(case_dir/"after-external.json",external)
    check("P78_EXTERNAL_IS_DIFFERENT_WORLD",external["dump"]!=before["dump"] and "u repeat 0 700" in external["dump"],external)
    return external


async def make_draft_cap(page,emit):
    # 16 new-source opens/closes keep 16 unsaved-source drafts (MAX_GRID_DRAFTS).
    for i in range(16):
        if not await page.locator("#btnNewGridSystem").is_visible():
            await page.locator("#toggleLeft").click()
        await page.locator("#btnNewGridSystem").click(timeout=10000)
        await page.wait_for_function("document.getElementById('infiniteGridWorkspace')?.open||document.getElementById('gridDraftChooser')?.open",timeout=15000)
        if await page.evaluate("!!document.getElementById('gridDraftChooser')?.open"):
            await page.locator("#gridDraftChooser button",has_text="建立新來源").click()
        await page.wait_for_function("document.getElementById('infiniteGridWorkspace')?.open&&document.getElementById('igTrialEnabled')&&!document.getElementById('infiniteGridWorkspace').classList.contains('ig-busy')",timeout=15000)
        await page.wait_for_timeout(300)
        await page.locator("#igClose").click()
        await page.wait_for_function("!document.getElementById('infiniteGridWorkspace')?.open",timeout=15000)
    count=await page.evaluate("ReferenceWorkspace.readGridDrafts().drafts.length")
    emit("fixture.draft-cap",drafts=count)
    return count


async def run_case(browser, url, out, width, height, action):
    case_dir=out/f"{width}x{height}"
    case_dir.mkdir()
    events=[]
    queries=[]
    replies=[]
    requery=asyncio.Event()
    pending=set()
    errors=[]
    context=await browser.new_context(viewport={"width":width,"height":height})
    page=await context.new_page()
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.on("dialog",lambda dialog: asyncio.ensure_future(dialog.accept()))
    started=time.monotonic()
    def emit(event, **data):
        row={"event":event,"seconds":time.monotonic()-started,**data}
        events.append(row)
        print(json.dumps({"viewport":width,**row},ensure_ascii=False),flush=True)
    def check(name, passed, detail=None):
        emit("assertion",name=name,passed=bool(passed),detail=detail)
        if not passed:
            raise AssertionError(name+": "+json.dumps(detail,ensure_ascii=False))
    async def route_api(route):
        request=route.request
        try:
            command=request.post_data_json.get("cmd","")
        except (ValueError,AttributeError,TypeError):
            command=""
        if not command.startswith("grid-trial-query "):
            await route.continue_()
            return
        index=len(queries)+1
        queries.append(command)
        emit("trial.request",index=index,command=command)
        if index>1:requery.set()
        task=asyncio.current_task()
        pending.add(task)
        try:
            reply=await route.fetch()
            body=await reply.body()
            parsed=json.loads(body)
            replies.append(parsed)
            save(case_dir/("withheld-native-reply.json" if index==1 else f"native-reply-{index}.json"),parsed)
            if index!=1 or action in NO_FAULT:
                emit("trial.native-reply",index=index,status=reply.status,ok=parsed.get("ok"),exact=parsed.get("exact"),mode=parsed.get("mode"))
                await route.fulfill(response=reply,body=body)
                return
            emit("injection.reply-held",holdSeconds=18,status=reply.status,ok=parsed.get("ok"),
                 exact=parsed.get("exact"),mode=parsed.get("mode"),sha256=hashlib.sha256(body).hexdigest())
            await asyncio.sleep(18)
            try:
                await route.fulfill(response=reply,body=body)
                emit("injection.late-fulfill")
            except Exception as error:
                emit("injection.client-already-aborted",message=str(error))
        finally:
            pending.discard(task)
    await page.route("**/api",route_api)
    await page.add_init_script(INIT)
    result={"width":width,"height":height,"action":action,"passed":False}
    source_id=209 if width==1400 else 210
    try:
        await page.goto(url,wait_until="load")
        await page.wait_for_function("typeof connection==='object'&&connection.phase==='ready'",timeout=30000)
        if action in ("stale","stale-direct"):
            fixture=f"line grid-system {source_id} name-hex 503738 main-along none u repeat 0 600 v repeat 0 400"
            created=await page.evaluate("async fixture=>{const result=await apiRequest(fixture.command);if(result.ok){await renderObjects();centerOnNode('grid-system',fixture.id);}return result;}",{"command":fixture,"id":source_id})
            emit("fixture.native-source",command=fixture,result=created)
            check("P78_STALE_FIXTURE_CREATED",created.get("ok"),created)
            await page.locator(f'.ocard[data-kind="grid-system"][data-id="{source_id}"]').dblclick()
        else:
            if action=="draft-limit":
                count=await make_draft_cap(page,emit)
                check("P78_DRAFT_CAP_FIXTURE",count==16,count)
            if not await page.locator("#btnNewGridSystem").is_visible():
                await page.locator("#toggleLeft").click()
            await page.locator("#btnNewGridSystem").click(timeout=10000)
            if action=="draft-limit":
                await page.wait_for_function("document.getElementById('gridDraftChooser')?.open",timeout=15000)
                await page.locator("#gridDraftChooser button",has_text="建立新來源").click()
        await page.wait_for_function("document.getElementById('infiniteGridWorkspace')?.open&&document.getElementById('igTrialEnabled')",timeout=15000)
        if action in ("stale","stale-direct"):
            # A real UI name edit establishes the raw draft/baseRef whose
            # accepted source pin must survive the injected external mutation.
            await page.locator("#igName").fill("P78 草稿")
            await page.locator("#igName").press("Tab")
        await page.locator("#igTrial summary").click()
        await page.evaluate("window.__p78Owner={dialog:document.getElementById('infiniteGridWorkspace'),trial:document.getElementById('igTrial'),context:ReferenceWorkspace.context(),frame:ReferenceWorkspace.history.frame}")
        before=await page.evaluate(APP_VALUE)
        save(case_dir/"before.json",before)
        if action in NO_FAULT:
            external=None
            if action=="stale-direct":
                external=await external_source_change(context,url,case_dir,source_id,before,emit,check)
            else:
                note=await page.evaluate("document.getElementById('igDraftNote')?.textContent")
                emit("fixture.draft-note",note=note)
                check("P78_DRAFT_CAP_UNSAVED",note and "上限" in note,note)
            await page.locator("#igTrialEnabled").click()
            await page.wait_for_function("['ready','error'].includes(document.getElementById('igTrial')?.dataset.trialState)",timeout=30000)
            await page.wait_for_timeout(500)
            state=await page.evaluate(UI_STATE)
            save(case_dir/"trial-state.json",state)
            name="P78_STALE_DIRECT_TRIAL_READY" if action=="stale-direct" else "P78_DRAFT_LIMIT_TRIAL_READY"
            check(name,state["trial"]=="ready" and state["ghosts"]>0 and len(queries)==1 and (state["retry"] is None or state["retry"]["hidden"]),{"state":state,"queries":queries})
            after=await page.evaluate(APP_VALUE)
            save(case_dir/"after.json",after)
            if external:
                check("P78_STALE_DIRECT_NO_WORLD_WRITE",all(after[k]==external[k] for k in ["dump","nativeRevision"]),{"afterExternal":external,"after":{k:after[k] for k in external}})
            else:
                check("P78_DRAFT_LIMIT_NO_WORLD_WRITE",all(after[k]==before[k] for k in ["dump","nativeRevision"]),{"before":before,"after":after})
            check("P78_NO_LOCAL_WRITE",all(after[k]==before[k] for k in ["project","history","draft"]),{"before":before,"after":after})
            check("P78_NO_JS_EXCEPTIONS",not errors,errors)
            result.update(passed=True,queries=len(queries),trial=state["trial"],ghosts=state["ghosts"])
            return result
        await page.locator("#igTrialEnabled").click()
        await page.wait_for_function("document.getElementById('igTrial')?.dataset.trialState==='error'&&connection.phase==='error'",timeout=21000)
        failure=await page.evaluate(UI_STATE)
        save(case_dir/"error.json",failure)
        emit("trial.error",state=failure)
        aborts=await page.evaluate("window.__p78Events.filter(e=>e.event==='fetch.abort'&&e.command.startsWith('grid-trial-query '))")
        check("P78_REAL_TIMEOUT",len(aborts)==1 and aborts[0]["name"]=="TimeoutError",aborts)
        await page.locator("#igTrialNote").scroll_into_view_if_needed()
        await page.screenshot(path=str(case_dir/"error.png"))
        check("P78_FAILED_TRIAL_NO_GHOSTS",failure["ghosts"]==0,failure["ghosts"])
        external=None
        if action=="stale":
            external=await external_source_change(context,url,case_dir,source_id,before,emit,check)
        if action=="cancel":
            focused=await page.evaluate("document.activeElement?.id")
            await page.keyboard.press("Tab")
            tab_focus=await page.evaluate("document.activeElement?.id")
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(100)
            cancelled=await page.evaluate(UI_STATE)
            emit("cancel.keyboard",beforeFocus=focused,afterTabFocus=tab_focus,state=cancelled)
            save(case_dir/"cancel.json",cancelled)
            check("P78_ERROR_ESCAPE_CLOSE",not cancelled["workspaceOpen"],cancelled)
            check("P78_ERROR_TAB_ALLOWED",focused!=tab_focus,{"before":focused,"after":tab_focus})
            # These two direct HTTP calls are read-only diagnostics. The UI is
            # deliberately still offline; no recovery or mutation is invoked.
            dump=await (await context.request.post(url+"api",data={"cmd":"dump"})).json()
            engineering=await (await context.request.post(url+"api",data={"cmd":"engineering-read"})).json()
            meta=await page.evaluate("""() => {const h=ReferenceWorkspace.history;return {
              project:ReferenceWorkspace.getProjectState(),history:{undo:h.undo.length,redo:h.redo.length,group:!!h.group},
              draft:ReferenceWorkspace.readFeatureAttachment('grid-draft')};}""")
            after={"dump":dump.get("text"),"nativeRevision":engineering.get("revision"),**meta}
            save(case_dir/"after.json",after)
            check("P78_CANCEL_VALUE_UNCHANGED",dump.get("ok") and engineering.get("ok") and before==after,{"before":before,"after":after})
            if pending:
                await asyncio.gather(*tuple(pending),return_exceptions=True)
            check("P78_CANCEL_NO_REQUERY",len(queries)==1,queries)
            check("P78_NO_JS_EXCEPTIONS",not errors,errors)
            result["passed"]=True
            return result
        retry=page.locator("#igTrialRetry")
        if await retry.count():
            await retry.scroll_into_view_if_needed()
        reachable=await page.evaluate(UI_STATE)
        save(case_dir/"retry-hit.json",reachable)
        check("P78_RETRY_REACHABLE",reachable["retry"] is not None and reachable["retry"]["hit"] and not reachable["retry"]["hidden"] and not reachable["retry"]["disabled"],reachable)
        if width==1400:
            # Product focus is observed; the test does not focus programmatically.
            check("P78_RETRY_KEYBOARD_FOCUS",reachable["retry"]["focused"],reachable["retry"])
            await page.keyboard.press("Enter")
        else:
            await retry.click()
        await page.wait_for_function("connection.phase==='ready'",timeout=20000)
        if action=="stale":
            # The read-only trial is not a formal preview: after recovery it
            # queries the unchanged current inputs once and shows the result.
            await page.wait_for_function("document.getElementById('igTrial')?.dataset.trialState!=='pending'&&!document.getElementById('igTrialRetry')?.disabled",timeout=20000)
            if pending:
                await asyncio.gather(*tuple(pending),return_exceptions=True)
            state=await page.evaluate(UI_STATE)
            save(case_dir/"stale-state.json",state)
            check("P78_STALE_SOURCE_TRIAL_READY",state["trial"]=="ready" and state["ghosts"]>0 and len(queries)==2 and queries[0]==queries[1] and state["retry"]["hidden"],{"state":state,"queries":queries})
            after=await page.evaluate(APP_VALUE)
            save(case_dir/"after.json",after)
            check("P78_STALE_RAW_DRAFT_RETAINED",after["draft"]==before["draft"],{"before":before["draft"],"after":after["draft"]})
            check("P78_STALE_RETRY_NO_WORLD_WRITE",all(after[k]==external[k] for k in ["dump","nativeRevision"]),{"afterExternal":external,"afterRetry":{k:after[k] for k in external}})
            check("P78_STALE_RETRY_NO_LOCAL_WRITE",all(after[k]==before[k] for k in ["project","history"]),{"before":before,"after":after})
            check("P78_NO_JS_EXCEPTIONS",not errors,errors)
            result["passed"]=True
            return result
        try:await asyncio.wait_for(requery.wait(),timeout=5)
        except asyncio.TimeoutError:pass
        check("P78_CURRENT_REQUERY_SCHEDULED",len(queries)==2,{"queries":queries,"state":await page.evaluate(UI_STATE)})
        await page.wait_for_function("document.getElementById('igTrial')?.dataset.trialState==='ready'&&document.querySelector('[data-ig-trial-ghost]')",timeout=20000)
        after=await page.evaluate(APP_VALUE)
        save(case_dir/"after.json",after)
        state=await page.evaluate(UI_STATE)
        check("P78_SAME_INPUT_REQUERIED_ONCE",len(queries)==2 and queries[0]==queries[1],queries)
        check("P78_SAME_WORKSPACE",all(state[k] for k in ["workspaceOpen","sameDialog","sameTrial","sameContext","sameFrame"]),state)
        check("P78_INPUTS_UNCHANGED",state["dimensions"]==failure["dimensions"],state["dimensions"])
        check("P78_VALUE_UNCHANGED",before==after,{"before":before,"after":after})
        check("P78_EXACT_GHOSTS",state["ghosts"]>0 and len(replies)==2 and replies[1].get("exact") is True and replies[1].get("mode")=="exact",{"ghosts":state["ghosts"],"replies":[{"exact":r.get("exact"),"mode":r.get("mode")} for r in replies]})
        check("P78_NO_JS_EXCEPTIONS",not errors,errors)
        await page.locator("#igTrialNote").scroll_into_view_if_needed()
        await page.screenshot(path=str(case_dir/"recovered.png"))
        # Let the deliberately late first HTTP reply finish and prove it cannot
        # disturb the recovered current result or schedule an additional query.
        if pending:
            await asyncio.gather(*tuple(pending),return_exceptions=True)
        late=await page.evaluate(UI_STATE)
        check("P78_LATE_REPLY_STAYS_CURRENT",late["trial"]=="ready" and late["ghosts"]==state["ghosts"] and len(queries)==2,late)
        result["passed"]=True
    except AssertionError as error:
        result.update(failure=str(error),kind="assertion")
    except Exception as error:
        result.update(failure=str(error),kind="tool",traceback=traceback.format_exc())
    finally:
        if pending:
            await asyncio.gather(*tuple(pending),return_exceptions=True)
        try:
            save(case_dir/"browser-timeline.json",await page.evaluate("window.__p78Events||[]"))
            save(case_dir/"final.json",await page.evaluate(UI_STATE))
        except Exception as error:
            result["finalSnapshotError"]=str(error)
        save(case_dir/"host-timeline.json",events)
        save(case_dir/"result.json",result)
        await context.close()
        print("P78_FULL_APP "+json.dumps(result,ensure_ascii=False),flush=True)
    return result


async def browser_run(args,url):
    async with async_playwright() as playwright:
        browser=await playwright.chromium.launch(executable_path=str(args.browser),headless=True,args=["--no-sandbox"])
        save(args.out/"browser.json",{"version":browser.version,"path":str(args.browser),"sha256":sha(args.browser)})
        try:
            viewports=[(1400,1000),(390,844)]
            if args.width:viewports=[(w,h) for w,h in viewports if w==args.width]
            return [await run_case(browser,url,args.out,w,h,args.action) for w,h in viewports]
        finally:
            await browser.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--browser",required=True,type=Path)
    parser.add_argument("--native-dir",type=Path,default=Path(tempfile.gettempdir())/"p78-retry-native")
    parser.add_argument("--action",choices=["retry","cancel","stale","stale-direct","draft-limit"],default="retry")
    parser.add_argument("--width",type=int,choices=[1400,390],help="omit to run both required viewports")
    args=parser.parse_args()
    args.out=args.out.resolve();args.browser=args.browser.resolve()
    if args.out.exists() or Path(tempfile.gettempdir()) not in args.out.parents or ROOT in args.out.parents:
        parser.error("--out must be a new dedicated directory in TEMP, outside the source tree")
    args.out.mkdir(parents=True)
    (args.out/"tool.py").write_bytes(Path(__file__).read_bytes())
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}/"
    env={k:v for k,v in os.environ.items() if not k.startswith("GEOMETRY_")}
    env["GEOMETRY_FEEDBACK_DIR"]=str(args.out/"feedback")
    command=[sys.executable,"-u",str(ROOT/"geometry-web/start_local.py"),"--port",str(port),"--binary-dir",str(args.native_dir)]
    sources={str(path.relative_to(ROOT)):sha(path) for path in [ROOT/"geometry-web/app.js",ROOT/"geometry-web/grid-trial.js",ROOT/"geometry-web/grid-system-workspace.js",ROOT/"geometry-web/grid_trial_test.js",Path(__file__)]}
    identity={"head":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),"sourceHashes":sources,"serverCommand":command,"url":url,"argv":sys.argv,"python":sys.version,"injection":"one real native HTTP reply held 18 seconds per viewport; original 15000ms AbortSignal","historicalNaturalRootCause":"unconfirmed","fullCanvas":False,"goldenCompared":False}
    save(args.out/"identity.json",identity)
    code=2
    with (args.out/"server.log").open("wb") as log:
        server=subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            deadline=time.monotonic()+180
            while time.monotonic()<deadline:
                if server.poll() is not None:
                    raise RuntimeError("owned App server exited before ready; inspect server.log")
                try:
                    with urlopen(url+"runtime",timeout=1) as response:runtime=json.load(response)
                    if runtime.get("fresh") and runtime.get("pid")==server.pid and runtime.get("root")==str(ROOT):
                        save(args.out/"runtime.json",runtime);break
                except (OSError,ValueError):
                    pass
                time.sleep(.2)
            else:raise RuntimeError("owned App runtime did not become fresh in 180 seconds")
            results=asyncio.run(browser_run(args,url))
            code=0 if all(r["passed"] for r in results) else 2 if any(r.get("kind")=="tool" for r in results) else 1
            save(args.out/"results.json",results)
        except Exception:
            traceback.print_exc()
        finally:
            os.killpg(server.pid,signal.SIGTERM)
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid,signal.SIGKILL);server.wait(timeout=5)
            identity.update(serverExit=server.returncode,sourceHashesAfter={p:sha(ROOT/p) for p in sources})
            identity["sourcesUnchanged"]=identity["sourceHashes"]==identity["sourceHashesAfter"]
            if not identity["sourcesUnchanged"]:code=2
            identity["exit"]=code
            save(args.out/"identity.json",identity)
    return code


if __name__=="__main__":
    sys.exit(main())
