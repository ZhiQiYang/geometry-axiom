#!/usr/bin/env python3
"""F1 living room: shipping UI only; read-only observations are explicitly marked.

Launches the real server and Chromium in the same network namespace. Each width
gets a new browser context and a new project via the File menu. This diagnostic
records incomplete stages as blocked, never as an end-to-end acceptance pass.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import zipfile

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCENARIO = json.loads((HERE/'scenario.json').read_text(encoding='utf-8'))
BROWSER_ARGS = ['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--renderer-process-limit=1','--js-flags=--max-old-space-size=128']


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def observe(page):
    """Read-only product observations, never used to create or repair a scene."""
    return page.evaluate("""async () => {
      const dump = await apiRequest('dump');
      if (!dump.ok) throw Error(JSON.stringify(dump));
      const panelFill = await apiRequest('panel-fill-read');
      const references = await apiRequest('references');
      const state = ReferenceWorkspace.getProjectState();
      return {scene:dump.text, revision:state.revision, dirty:state.dirty, session:connection.session,
        undo:ReferenceWorkspace.history.undo.length, redo:ReferenceWorkspace.history.redo.length,
        panelFill, references,
        visibleText:document.body.innerText};
    }""")


def idle(page):
    page.wait_for_function("typeof connection !== 'undefined' && connection.phase === 'ready' && !oc.busy && !ReferenceWorkspace.busy", timeout=30000)


def click(page, selector):
    page.locator(selector+":visible").click(timeout=15000)
    idle(page)


def fill(page, selector, value):
    field = page.locator(selector+":visible")
    field.fill(str(value))
    field.press("Tab")
    idle(page)


def right_panel(page):
    for selector in ("#workspaceToggleRight", "#toggleRight"):
        control = page.locator(selector)
        if control.is_visible() and control.get_attribute("aria-expanded") == "false":
            click(page, selector)
            return


def close_right_panel(page):
    for selector in ("#workspaceToggleRight", "#toggleRight"):
        control = page.locator(selector)
        if control.is_visible() and control.get_attribute("aria-expanded") == "true":
            click(page, selector)
            return


def open_create(page):
    click(page,'#mobileCreateObject' if page.locator('#mobileCreateObject').is_visible() else '#btnCreateObject')


def point(page, x, y):
    # Geometry-to-screen conversion reads the actual SVG transform, then uses
    # the normal pointer. It never writes coordinates into product state.
    q=page.locator("#faceEditorRoot").evaluate("(el,xy)=>{const p=new DOMPoint(...xy).matrixTransform(el.getScreenCTM());return {x:p.x,y:p.y}}",[x,y])
    page.mouse.click(q["x"],q["y"])


def drag_rectangle(page, x0, y0, x1, y1):
    points=page.locator('#faceEditorRoot').evaluate('(el,pts)=>pts.map(xy=>{const p=new DOMPoint(...xy).matrixTransform(el.getScreenCTM());return {x:p.x,y:p.y}})',[[x0,y0],[x1,y1]])
    page.mouse.move(points[0]['x'],points[0]['y'])
    page.mouse.down()
    page.mouse.move(points[1]['x'],points[1]['y'],steps=8)
    page.mouse.up()


def wait_scene(page, text):
    page.wait_for_function("async text=>(await apiRequest('dump')).text.includes(text)",arg=text,timeout=30000)


def enter_face(page):
    toggle=page.locator("#toggleLeft")
    if toggle.is_visible() and toggle.get_attribute("aria-expanded")=="false": click(page,"#toggleLeft")
    page.locator('.object-row[data-kind="boundary"][data-id="1"]:visible').dblclick()
    page.locator("#faceEditorRoot").wait_for(state="visible")
    dismiss_lessons(page)
    right_panel(page)


def open_finish(page):
    right_panel(page)
    click(page,'[data-fi-tab="prop"]')
    click(page,'[data-face-settings="1"]')
    click(page,'[data-panel-fill-open="1"]')
    page.locator('[data-pf-field="name"]').wait_for(state="visible")


def dismiss_lessons(page):
    for _ in range(3):
        buttons=page.get_by_role("button",name="知道了",exact=True)
        if buttons.count() and buttons.first.is_visible(): buttons.first.click()
        else: break
    for selector in ("#lessonClose", "#welcomeClose", "[data-lesson-close]", "#faceTeachClose", "#paramGridLessonClose"):
        if page.locator(selector).count() and page.locator(selector).first.is_visible():
            page.locator(selector).first.click()


def run_width(browser, base_url, width, out):
    geometry,layout=SCENARIO['geometry'],SCENARIO['layout']
    outer=geometry['outer'];max_x=max(p[0] for p in outer);max_y=max(p[1] for p in outer)
    height=geometry['fixtureFinishHeightMm'];hole=geometry['holes'][0];beam=geometry['beam']
    # This driver deliberately describes this one F1 topology, not a generic
    # model importer. All dimension values come from the shared source fixture.
    assert len(outer)==6 and len(geometry['holes'])==1 and layout['bearingThresholdMm']==8
    folder = out / str(width)
    folder.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(viewport={"width":width,"height":900 if width==1400 else 844}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(15000)
    result = {"viewport":{"width":width,"height":900 if width==1400 else 844},"steps":[],"checks":[],"status":"running","errors":[]}
    page.on("pageerror", lambda error: result["errors"].append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept("F1 客廳—幾何與鋪排已建，骨架待支援") if dialog.type=="prompt" else dialog.accept())
    # Select the product's real download fallback in a headless environment.
    # Only this browser capability is changed, never product state or replies.
    page.add_init_script("Object.defineProperty(window,'showSaveFilePicker',{configurable:true,writable:true,value:undefined})")
    result["saveRoute"]="File menu → Save As → built-in download fallback (headless File System Access picker disabled)"
    network=[]
    def record_response(response):
        if any(x in response.url for x in ("/panel-fill/preview","/framing-template/")):
            try:
                network.append({"url":response.url,"status":response.status,"request":response.request.post_data,"response":response.json()})
                write_json(folder/"native-ui-responses.json",network)
            except Exception as error:
                result["errors"].append("Network observation: "+str(error))
    page.on("response",record_response)

    def shot(name, data=None):
        idle(page)
        page.screenshot(path=str(folder / (name + ".png")), full_page=False)
        (folder / (name + ".txt")).write_text(page.locator("body").inner_text(), encoding="utf-8")
        result["steps"].append({"name":name,"screenshot":name+".png","data":data})
        write_json(folder / "result.json", result)
        print("STEP",width,name,flush=True)

    try:
        page.goto(base_url,wait_until="domcontentloaded")
        idle(page)
        dismiss_lessons(page)
        click(page,"#fileMenuBtn")
        click(page,"#btnNewProject")
        dismiss_lessons(page)
        shot("01-new-project")
        open_create(page)
        click(page,"#btnCreatePoly")
        page.locator("#faceEditorRoot").wait_for(state="visible")
        page.keyboard.press("Escape")
        idle(page)
        dismiss_lessons(page)
        shot("02-initial-face")
        right_panel(page)
        fill(page,"#mainEdgeLength0",max_x)
        expect(page.locator("#mainEdgeLength2")).to_have_value(str(max_x))
        fill(page,"#mainEdgeLength1",max_y)
        expect(page.locator("#mainEdgeLength3")).to_have_value(str(max_y))
        for field,value in (("placeOX",0),("placeOY",0),("placeOZ",height)):
            fill(page,"#"+field,value)
        page.locator("#placeU:visible").select_option("+x")
        page.locator("#placeV:visible").select_option("+y")
        click(page,"#placeSubmit")
        wait_scene(page,f"placement 1 on boundary 1 origin 0 0 {height} u +x v +y")
        shot("03-outer-size-and-finish-height")
        click(page,"#inspEnter")
        page.locator("#faceEditorRoot").wait_for(state="visible")
        dismiss_lessons(page)
        close_right_panel(page)
        click(page,'[data-face-hit="v:0:2"]')
        click(page,'[data-fe-act="op:corner"]:visible')
        fill(page,'[data-fe-param="w"]',max_x-outer[3][0])
        fill(page,'[data-fe-param="d"]',max_y-outer[3][1])
        click(page,"#feOpApply")
        wait_scene(page,"5000,3000 3200,3000 3200,4800")
        expect(page.locator('[data-face-hit="v:0:5"]')).to_be_visible()
        shot("04-l-shaped-outer")
        click(page,'[data-face-tool="hole"]')
        close_right_panel(page)
        drag_rectangle(page,min(p[0] for p in hole),min(p[1] for p in hole),max(p[0] for p in hole),max(p[1] for p in hole))
        wait_scene(page,"hole")
        page.wait_for_function('oc.bmap[1]?.length === 2')
        shot("05-column-footprint-hole")
        click(page,"#workspaceBackButton")
        page.locator("#objectWorkspace").wait_for(state="hidden")
        open_create(page)
        click(page,"#btnNewBeam")
        bx0,by0,bx1,by1=beam['xy'];bz0,bz1=beam['z']
        for key,value in (("rcW",by1-by0),("rcD",bz1-bz0),("rcA",bx0),("rcB",bx1),("rcC",(by0+by1)//2),("rcTop",bz1)):
            fill(page,"#"+key,value)
        page.locator("#rcAxis").select_option("x")
        page.locator("#rcSpace").select_option("0")
        shot("06-b1-explicit-dimensions")
        click(page,"#rcSubmit")
        page.locator("#rcDialog").wait_for(state="hidden")
        wait_scene(page,"beam ")
        shot("07-b1-created")
        click(page,"#fileMenuBtn")
        click(page,"#btnEngineeringSpecs")
        page.wait_for_function("document.querySelector('#ewStatus')?.textContent.includes('已讀取目前工程')")
        dismiss_lessons(page)
        click(page,'.ew-nav [data-ew-section="materials"]')
        click(page,'[data-ew-new-material="panel"]')
        for key,value in (("name",f"F1 面材 {layout['widthMm']}×{layout['lengthMm']}×{layout['thicknessMm']}"),("width",layout['widthMm']),("length",layout['lengthMm']),("thickness",layout['thicknessMm'])):
            fill(page,"#ewField-material-"+key,value)
        click(page,"#ewPreview")
        page.locator("#ewReviewed").wait_for(state="visible")
        shot("08-material-preview")
        page.locator("#ewReviewed").check()
        click(page,"#ewConfirm")
        page.wait_for_function("document.querySelector('#ewStatus')?.dataset.kind === 'success'")
        click(page,"#ewClose")
        enter_face(page)
        open_finish(page)
        page.locator('[data-pf-field="fill"]').check()
        click(page,'[data-pf-action="propose-threshold"]')
        page.locator("#paramReturnToPanelFill").wait_for(state="visible")
        dismiss_lessons(page)
        right_panel(page)
        click(page,"#paramPreview")
        page.locator("#paramConfirm").wait_for(state="visible")
        click(page,"#paramConfirm")
        page.wait_for_function("document.querySelector('#paramReturnToPanelFill') && !document.querySelector('#paramReturnToPanelFill').disabled && document.querySelector('#parameterEditor')?.getAttribute('aria-busy') !== 'true' && !ReferenceWorkspace.busy")
        page.wait_for_function("async ()=>(await apiRequest('engineering-read')).state.parameters.some(p=>p.fields.some(f=>f.name==='X' && f.value?.num==='8' && f.value?.den==='1'))")
        shot("09-threshold-source")
        click(page,"#paramReturnToPanelFill")
        page.locator('[data-pf-field="name"]').wait_for(state="visible")
        fill(page,'[data-pf-field="name"]',"F1 客廳完成面（來源初值）")
        for key,value in (("origin.0",0),("origin.1",0),("origin.2",height)):
            fill(page,f'[data-pf-field="{key}"]',value)
        for key,value in (("U","+X"),("V","+Y"),("N","+Z"),("side","1")):
            page.locator(f'[data-pf-field="{key}"]').select_option(value)
        page.locator('[data-pf-obstacle="b1"]').check()
        page.locator('[data-pf-field="fill"]').check()
        page.locator('[data-pf-field="panel"]').select_option(index=1)
        page.locator('[data-pf-field="lengthAlong"]').select_option(layout['lengthAlong'])
        page.locator('[data-pf-field="pattern"]').select_option("straight")
        page.locator('[data-pf-field="threshold"]').select_option(index=1)
        for key,value in (("fillOrigin.0",layout['originMm'][0]),("fillOrigin.1",layout['originMm'][1]),("gap.value",layout['gapMm'])):
            fill(page,f'[data-pf-field="{key}"]',value)
        page.locator('[data-pf-field="host"]').check()
        fill(page,'[data-pf-field="h.value"]',layout['timberSectionMm'][1])
        shot("10-finish-and-layout-inputs")
        click(page,'[data-pf-action="preview"]')
        page.locator('[data-pf-action="confirm"]:enabled').wait_for(state="visible",timeout=30000)
        page.locator('[data-pf-fill-result]').scroll_into_view_if_needed()
        shot("11-finish-and-layout-preview")
        click(page,'[data-pf-action="confirm"]')
        page.locator('[data-pf-status="committed"]').wait_for(state="visible")
        page.locator('[data-pf-fill-result]').scroll_into_view_if_needed()
        shot("12-finish-and-layout-confirmed")
        result["afterFinish"] = observe(page)
        # Follow-fill grid is a distinct ordinary form action after confirmation.
        page.locator('[data-pf-field="createGrid"]').check()
        page.locator('[data-pf-field="gridMainAlong"]').select_option("v")
        click(page,'[data-pf-action="preview"]')
        page.locator('[data-pf-action="confirm"]:enabled').wait_for(state="visible")
        click(page,'[data-pf-action="confirm"]')
        page.locator('[data-pf-status="committed"]').wait_for(state="visible")
        page.locator('[data-pf-grid-existing]').scroll_into_view_if_needed()
        shot("13-follow-fill-grid")
        before=observe(page)
        result["framing"] = []
        for ordinal,mode in enumerate(("framing-fixed","framing","framing-beam"),14):
            page.locator('[data-face-product-mode]').select_option(mode)
            page.locator('[data-ft-status="rejected"]').wait_for(state="visible")
            status=page.locator('[data-ft-status]').inner_text()
            expect(page.locator('[data-ft-action="preview"]')).to_be_disabled()
            expect(page.locator('[data-ft-action="confirm"]')).to_be_disabled()
            page.locator('[data-ft-status]').scroll_into_view_if_needed()
            shot(f"{ordinal:02d}-{mode}-rejected")
            result["framing"].append({"mode":mode,"phase":"rejected","reason":status,"previewDisabled":True,"confirmDisabled":True})
        after=observe(page)
        unchanged=all(before[k]==after[k] for k in ("scene","revision","undo","redo"))
        result["checks"].append({"name":"Rejected F1 reads do not write scene or history","passed":unchanged})
        if not unchanged: raise AssertionError("Framing source read mutated scene/history")
        click(page,'[data-ft-action="close"]')
        # Leave and return through normal navigation to refresh the schedule's
        # source snapshot after newly confirmed fill/host/grid definitions.
        click(page,'#workspaceBackButton')
        page.locator('#objectWorkspace').wait_for(state='hidden')
        enter_face(page)
        click(page,'[data-face-tool="timber"]')
        dismiss_lessons(page)
        right_panel(page)
        page.locator('#timberScheduleStatus').wait_for(state="visible")
        page.locator('#faceTimberSchedule').scroll_into_view_if_needed()
        result["schedule"]={"text":page.locator('#faceTimberSchedule').inner_text(),"rows":page.locator('.timber-schedule-row[data-timber-id]').count()}
        shot("17-timber-schedule-empty")
        previous_toast=page.locator('#toastRegion').inner_text()
        page.locator('#timberScheduleOrder').select_option("cutting")
        page.wait_for_function("old=>document.querySelector('#cuttingDialog')?.open || (document.querySelector('#toastRegion')?.innerText.trim() && document.querySelector('#toastRegion').innerText !== old)",arg=previous_toast)
        if page.locator('#cuttingDialog').is_visible():
            shot("18-cutting-inputs-unset")
            click(page,'#cuttingCalculate')
            page.wait_for_function("document.querySelector('#cuttingPlan')?.textContent.trim() || document.querySelector('#cuttingStatus')?.textContent.trim()")
            result["cutting"]={"status":page.locator('#cuttingStatus').inner_text(),"plan":page.locator('#cuttingPlan').inner_text(),"exportDisabled":page.locator('#cuttingExport').is_disabled(),"settings":page.locator('[data-setting]').evaluate_all("els=>Object.fromEntries(els.map(el=>[el.dataset.setting,el.value]))")}
            shot("19-cutting-blocked")
            click(page,'[aria-label="關閉裁切與採購"]')
        else:
            reason=page.locator('#toastRegion').inner_text()
            result['cutting']={'status':'entry-blocked','reason':reason,'newStockCount':None,'settings':'not reached'}
            shot('18-cutting-entry-blocked',{'reason':reason})
            if '此料單沒有正式角材' not in reason:
                raise AssertionError('Unexpected cutting entry refusal: '+reason)
        click(page,'#workspaceBackButton')
        page.locator('#objectWorkspace').wait_for(state="hidden")
        click(page,'#fileMenuBtn')
        click(page,'#btnProjectName')
        result["observation"] = observe(page)
        click(page,'#fileMenuBtn')
        with page.expect_download(timeout=30000) as download_info:
            click(page,'#btnSaveProject')
        download=download_info.value
        archive=folder/f'F1-living-room-partial-{width}.gcanvas'
        download.save_as(str(archive))
        with zipfile.ZipFile(archive) as package:
            archive_files=package.namelist()
            scene=package.read('world.scene').decode('utf-8')
        same=scene==result['observation']['scene']
        result['checks'].append({'name':'Downloaded world.scene equals the UI-built scene','passed':same})
        if not same: raise AssertionError('Saved world.scene differs from live scene')
        result['archive']={'file':archive.name,'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'entries':archive_files,'downloadSuggestedFilename':download.suggested_filename}
        shot('20-project-downloaded')
        result['status']='blocked-framing-and-missing-procurement-inputs'
    except Exception as error:
        result["status"] = "runner-error"
        result["exception"] = str(error)
        result["traceback"] = traceback.format_exc()
        try: shot("99-runner-error")
        except Exception: pass
        print(result["traceback"],flush=True)
    finally:
        write_json(folder / "result.json", result)
        context.close()
    return result


def cold_reopen(browser, base_url, width, out, result):
    """Called only after replacing the native service and browser process."""
    folder=out/str(width)
    context=browser.new_context(viewport=result['viewport'],accept_downloads=True)
    page=context.new_page();page.set_default_timeout(15000)
    page.on('dialog',lambda d:d.accept())
    page.on('pageerror',lambda e:result['errors'].append('Reopen: '+str(e)))
    try:
        page.goto(base_url,wait_until='domcontentloaded');idle(page);dismiss_lessons(page)
        startup=observe(page)
        # A new service may present its bundled starter scene. Clear it through
        # the ordinary New Project action before opening the saved artifact.
        click(page,'#fileMenuBtn');click(page,'#btnNewProject');dismiss_lessons(page)
        page.wait_for_function("async () => !(await apiRequest('dump')).text.includes('boundary ')")
        empty=observe(page)
        if 'boundary ' in empty['scene']:
            raise AssertionError('Cold service was not empty before file open')
        click(page,'#fileMenuBtn')
        with page.expect_file_chooser() as chosen:
            click(page,'#btnOpenProject')
        chosen.value.set_files(str(folder/result['archive']['file']))
        page.wait_for_function("ReferenceWorkspace.context().provenance?.kind === 'file' && !ReferenceWorkspace.busy && !oc.busy",timeout=30000)
        reopened=observe(page)
        same_scene=reopened['scene']==result['observation']['scene']
        same_pf=reopened['panelFill']['state']==result['observation']['panelFill']['state']
        changed_session=reopened['session']!=result['observation']['session']
        result['reopen']={'freshNativeService':True,'freshBrowserProcess':True,'startupScene':startup['scene'],'initialScene':empty['scene'],'nativeSessionChanged':changed_session,'sceneMatch':same_scene,'panelFillStateMatch':same_pf,'observation':reopened}
        result['checks'].extend([{'name':'Cold reopen preserves complete world.scene','passed':same_scene},{'name':'Cold reopen recomputes identical finish/fill/host/grid state','passed':same_pf}])
        if not (same_scene and same_pf and changed_session):raise AssertionError('Cold reopened data differs or native session did not change')
        page.screenshot(path=str(folder/'21-cold-reopen.png'))
        (folder/'21-cold-reopen.txt').write_text(page.locator('body').inner_text(),encoding='utf-8')
        result['steps'].append({'name':'21-cold-reopen','screenshot':'21-cold-reopen.png'})
        enter_face(page);open_finish(page)
        page.locator('[data-pf-fill-result]').scroll_into_view_if_needed()
        page.screenshot(path=str(folder/'22-cold-reopen-layout.png'))
        (folder/'22-cold-reopen-layout.txt').write_text(page.locator('body').inner_text(),encoding='utf-8')
        result['steps'].append({'name':'22-cold-reopen-layout','screenshot':'22-cold-reopen-layout.png'})
        print('COLD_REOPEN',width,'scene and native fill state identical',flush=True)
    except Exception as error:
        result['status']='runner-error';result['reopenException']=str(error);result['reopenTraceback']=traceback.format_exc()
        try:page.screenshot(path=str(folder/'99-reopen-error.png'))
        except Exception:pass
        print(result['reopenTraceback'],flush=True)
    finally:
        write_json(folder/'result.json',result);context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--widths",type=int,nargs="+",default=[1400,390])
    parser.add_argument("--port",type=int,default=18909)
    parser.add_argument("--chromium",default=shutil.which("chromium") or shutil.which("chromium-browser"))
    parser.add_argument("--binary-dir",type=Path,default=Path(tempfile.gettempdir())/"f1-living-room-20261209/bin")
    args=parser.parse_args()
    if not args.chromium:
        parser.error("Chromium is unavailable: browser stages 未查證")
    args.out=args.out.resolve();args.out.mkdir(parents=True,exist_ok=True)
    env={**os.environ,"GEOMETRY_FEEDBACK_DIR":str(args.out/"feedback")}
    # Browser profiles may use a different temporary filesystem. The native
    # launcher retains its normal /tmp-only executable discipline.
    env.pop("TMPDIR", None)
    base_url=f"http://127.0.0.1:{args.port}/"
    server=None;server_log=None
    def stop_server():
        nonlocal server,server_log
        if server is not None:
            server.terminate()
            try:server.wait(timeout=10)
            except subprocess.TimeoutExpired:server.kill();server.wait()
            server=None
        if server_log is not None:server_log.close();server_log=None
    def start_server(label):
        nonlocal server,server_log
        stop_server()
        server_log=(args.out/f'{label}-server.log').open('w',encoding='utf-8')
        server=subprocess.Popen([sys.executable,'-u',str(ROOT/'geometry-web/start_local.py'),'--port',str(args.port),'--binary-dir',str(args.binary_dir)],cwd=ROOT,env=env,stdout=server_log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+300
        while True:
            if server.poll() is not None: raise RuntimeError("Server failed; read server.log")
            try:
                with urllib.request.urlopen(base_url+"runtime",timeout=2) as response:
                    runtime=json.load(response)
                break
            except OSError:
                if time.monotonic()>deadline: raise RuntimeError("Server did not become ready")
                time.sleep(.2)
        probe=subprocess.run([sys.executable,str(ROOT/"geometry-web/runtime_version.py"),"--probe",str(args.port)],cwd=ROOT,capture_output=True,text=True)
        (args.out/f'{label}-runtime-probe.txt').write_text(probe.stdout+probe.stderr,encoding="utf-8")
        if probe.returncode: raise RuntimeError("Runtime freshness probe failed")
        write_json(args.out/f'{label}-runtime.json',runtime)
        return runtime
    try:
        runtime=start_server('build')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=args.chromium,headless=True,args=BROWSER_ARGS)
            browser_session=browser.new_browser_cdp_session()
            browser_session.send("Target.setDiscoverTargets",{"discover":True})
            browser_session.on("Target.targetCrashed",lambda e: print("BROWSER_TARGET_CRASH",json.dumps(e),flush=True))
            execution={'startedAt':datetime.now(timezone.utc).isoformat(),'base':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'browser':browser.version,'browserArgs':BROWSER_ARGS,'runtime':runtime,'scenarioSha256':hashlib.sha256((HERE/'scenario.json').read_bytes()).hexdigest(),'walkSha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
            write_json(args.out/'execution.json',execution)
            results=[run_width(browser,base_url,w,args.out) for w in args.widths]
            browser.close()
            for width,result in zip(args.widths,results):
                if result['status']=='runner-error' or 'archive' not in result:continue
                start_server(f'reopen-{width}')
                browser=pw.chromium.launch(executable_path=args.chromium,headless=True,args=BROWSER_ARGS)
                cold_reopen(browser,base_url,width,args.out,result)
                browser.close()
        execution['finishedAt']=datetime.now(timezone.utc).isoformat()
        execution['statuses']={str(w):r['status'] for w,r in zip(args.widths,results)}
        execution['exitCode']=1 if any(r['status']=='runner-error' or r['errors'] for r in results) else 2
        execution['exitMeaning']='0 only means full acceptance; 2 means reproduced blockers, 1 means runner/unexpected error'
        write_json(args.out/'execution.json',execution)
        return execution['exitCode']
    finally:
        stop_server()


if __name__=="__main__":
    raise SystemExit(main())
