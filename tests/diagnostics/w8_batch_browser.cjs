#!/usr/bin/env node
'use strict';
/* W8 S1 native/HTTP integration in real Chromium. This is deliberately not an
 * App entry or L4 acceptance claim: only New Project uses a shipping control;
 * the new native contract is then exercised through same-origin HTTP. */
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const net=require('node:net'),crypto=require('node:crypto');
const {spawn}=require('node:child_process');
const {isDeepStrictEqual:same}=require('node:util');
const {createRetainedEvaluator}=require('../../geometry-web/cdp_evaluation.js');
const ROOT=path.resolve(__dirname,'../..'),LIMIT=30000;
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
function demand(value,name,detail){if(!value)throw Object.assign(Error(name+(detail?' '+JSON.stringify(detail):'')),{assertion:name,detail});}
function options(argv){const out={python:'python3',chrome:process.env.GEOMETRY_CHROME||'/usr/bin/chromium'};
  for(let i=0;i<argv.length;i+=2){demand(['--bridge','--out','--python','--chrome'].includes(argv[i])&&argv[i+1],'W8_ARGUMENTS');out[argv[i].slice(2)]=argv[i+1];}
  demand(out.bridge&&out.out,'W8_BRIDGE_AND_NEW_OUTPUT_REQUIRED');return out;}
async function until(probe,name,limit=LIMIT){const end=performance.now()+limit;while(performance.now()<end){const value=await probe();if(value)return value;await delay(40);}throw Object.assign(Error(name),{assertion:name});}
async function port(){return new Promise((resolve,reject)=>{const s=net.createServer();s.once('error',reject);s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(error=>error?reject(error):resolve(p));});});}
function launch(command,args,env,out,name){const child=spawn(command,args,{cwd:ROOT,env,stdio:['ignore','pipe','pipe']});child.logs='';
  const stdout=fs.openSync(path.join(out,name+'.stdout'),'wx'),stderr=fs.openSync(path.join(out,name+'.stderr'),'wx');
  child.stdout.on('data',b=>{fs.writeSync(stdout,b);child.logs=(child.logs+b.toString()).slice(-16384);});
  child.stderr.on('data',b=>{fs.writeSync(stderr,b);child.logs=(child.logs+b.toString()).slice(-16384);});
  child.once('close',()=>{fs.closeSync(stdout);fs.closeSync(stderr);});child.once('error',e=>{child.launchError=String(e);});return child;}
function alive(child,name){demand(!child.launchError&&child.exitCode===null,'W8_'+name.toUpperCase()+'_ALIVE',{error:child.launchError,exit:child.exitCode,logs:child.logs});}
async function stop(child){if(!child||child.exitCode!==null)return;child.kill('SIGTERM');await Promise.race([new Promise(r=>child.once('close',r)),delay(2000)]);if(child.exitCode===null)child.kill('SIGKILL');}
async function connect(endpoint,child,out){const base='http://127.0.0.1:'+new URL(endpoint).port;
  const targets=await fetch(base+'/json/list').then(r=>r.json()),target=targets.find(t=>t.type==='page'&&t.url==='about:blank');demand(target,'W8_OWNED_CHROME_TARGET');
  const socket=new WebSocket(target.webSocketDebuggerUrl),pending=new Map(),errors=[],dialogs=[];let serial=0;
  await new Promise((resolve,reject)=>{socket.addEventListener('open',resolve,{once:true});socket.addEventListener('error',reject,{once:true});});
  const trace=(direction,value)=>fs.appendFileSync(path.join(out,'cdp.jsonl'),JSON.stringify({direction,monotonicMs:performance.now(),...value})+'\n');
  const send=(method,params={})=>new Promise((resolve,reject)=>{alive(child,'chrome');const id=++serial,timer=setTimeout(()=>{pending.delete(id);reject(Object.assign(Error('W8_CDP_TIMEOUT '+method),{assertion:'W8_CDP_TIMEOUT'}));},LIMIT);
    const message={id,method,params};pending.set(id,{resolve,reject,timer});trace('send',message);socket.send(JSON.stringify(message));});
  socket.addEventListener('message',event=>{const m=JSON.parse(event.data);trace('receive',m);if(m.id){const p=pending.get(m.id);if(!p)return;clearTimeout(p.timer);pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result);}
    else if(m.method==='Runtime.exceptionThrown')errors.push(m.params);
    else if(m.method==='Page.javascriptDialogOpening'){dialogs.push(m.params);const accept=m.params.type==='confirm'&&m.params.message.includes('建立一份空白新專案');if(!accept)errors.push({unexpectedDialog:m.params});send('Page.handleJavaScriptDialog',{accept}).catch(e=>errors.push({dialog:String(e)}));}});
  const read=createRetainedEvaluator(send,response=>{demand(!response.exceptionDetails,'W8_PAGE_EVALUATION',response.exceptionDetails);return response.result?.value;});
  return {send,read,errors,dialogs,close(){socket.close();for(const p of pending.values()){clearTimeout(p.timer);p.reject(Error('W8_CDP_CLOSED'));}pending.clear();}};
}
function installProbe(){
  window.__w8={rows:[]};
  window.__w8.post=async function(route,value){const started=performance.now(),request=JSON.stringify(value),response=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json'},body:request,signal:AbortSignal.timeout(30000)}),text=await response.text();
    const row={route,request,status:response.status,text,elapsedMs:performance.now()-started};window.__w8.rows.push(row);if(!response.ok)throw Error('W8_HTTP '+JSON.stringify(row));return JSON.parse(text);};
  window.__w8.api=cmd=>window.__w8.post('/api',{cmd});
}
function memberValues(preview){return preview.members.map(m=>{const {surface,...geometry}=m.geometry;return {kind:m.kind,role:m.role,rect:m.rect,length:m.length,A:m.A,B:m.B,geometry};});}
async function exercise(client,width,record){const {read,send}=client;
  await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
  const wait=expr=>until(()=>read(expr),'W8_BROWSER_WAIT '+expr);
  async function click(selector){const q=JSON.stringify(selector);const r=await read(`(()=>{const e=document.querySelector(${q});if(!e)return null;const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(x,y))?{x,y}:null;})()`);demand(r,'W8_CONTROL_REACHABLE',selector);await send('Input.dispatchMouseEvent',{type:'mousePressed',button:'left',clickCount:1,...r});await send('Input.dispatchMouseEvent',{type:'mouseReleased',button:'left',clickCount:1,...r});}
  const beforeContext=await read('ReferenceWorkspace.context().id');record({width,checkpoint:'normal-new-project-before-click',beforeContext});await click('#fileMenuBtn');await click('#btnNewProject');
  await wait(`!oc.busy&&!ReferenceWorkspace.busy&&ReferenceWorkspace.context().id!==${JSON.stringify(beforeContext)}&&ReferenceWorkspace.context().provenance.kind==='new'`);
  const context=await read('({id:ReferenceWorkspace.context().id,session:connection.session,phase:connection.phase,scenario:window.GeometryNativeContext?.scenario||null})');demand(context.id&&context.session&&context.phase==='ready','W8_NORMAL_WORK_SESSION',context);record({width,assertion:'W8_NORMAL_WORK_SESSION',context});
  const post=(route,value)=>read(`__w8.post(${JSON.stringify(route)},${JSON.stringify(value)})`),api=cmd=>post('/api',{cmd});
  const accept=async promise=>{const r=await promise;demand(r.ok===true,'W8_NATIVE_ACCEPTED',r);return r;};
  const ids=(await accept(api('newid 2'))).surfaces;demand(ids.length===2&&ids[0]!==ids[1],'W8_NATIVE_SURFACE_ALLOCATION');
  for(let i=0;i<2;i++){const [w,h]=i===0?[3740,2000]:[2000,3740];await accept(api(`line surface ${ids[i]} origin ${6000*i} 0 2500 u +x v +y outline 0,0 ${w},0 ${w},${h} 0,${h}`));}
  const revision=(await accept(api('engineering-read'))).revision;
  const sources=await accept(post('/engineering/preview',{schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'w8-board',version:1,name:'W8 explicit panel',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'W8 explicit support',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]}));
  demand(sources.preview.valid,'W8_SOURCE_PREVIEW');await accept(api('engineering-confirm '+sources.preview.token));
  const faces=[],singles=[];let input;
  for(let i=0;i<2;i++){const r=await accept(post('/framing-template/read',{schema:'framing-template-read/1',boundaryId:ids[i]}));
    const face={boundaryId:ids[i],on:ids[i],template:{id:r.generator.id,version:r.generator.version,policyFingerprint:r.generator.policyFingerprint},parameters:r.generator.defaults,layout:{corner:'min-min',lengthAlong:i===0?'v':'u'},material:{boundary:'rc',timber:'literal'},sources:{panel:{id:'w8-board',version:1},threshold:{parameterId:90,fieldId:1}}};faces.push(face);
    input={schema:'framing-template-batch-generate/1',expectedRevision:r.revision,contextKey:r.contextKey,definitionFingerprint:r.definitionFingerprint,faces};
    const p=await accept(post('/framing-template/preview',{schema:'framing-template-generate/1',expectedRevision:r.revision,contextKey:r.contextKey,definitionFingerprint:r.definitionFingerprint,...face}));demand(p.preview.valid,'W8_SINGLE_ACCEPTED');singles.push(p.preview);await accept(api(`framing-template-cancel ${p.preview.token} ${p.ownerKey}`));}
  const state=async()=>({dump:(await accept(api('dump'))).text,revision:(await accept(api('engineering-read'))).revision});const before=await state();
  const preview=()=>post('/framing-template/batch-preview',input),cancel=p=>post('/framing-template/batch-cancel',{token:p.preview.token,ownerKey:p.ownerKey});
  const first=await accept(preview());demand(first.preview.valid&&first.preview.faces.length===2,'W8_TWO_FACE_PREVIEW',first);demand(same(await state(),before),'W8_BROWSER_PREVIEW_ZERO_WRITE');
  for(let i=0;i<2;i++){const row=first.preview.faces[i],single=singles[i];demand(row.boundaryId===ids[i]&&row.on===ids[i]&&row.memberCount===single.members.length&&same(memberValues(row.preview),memberValues(single))&&same(row.preview.marks,single.marks)&&same(row.preview.seams,single.seams),'W8_BROWSER_PER_FACE_EQUALS_SINGLE',{i,row});}
  demand(first.preview.existingMembers===0&&first.preview.addedMembers===66&&first.preview.totalMembers===66&&first.preview.capacity===512,'W8_BROWSER_TOTALS',first.preview);
  await accept(cancel(first));demand(same(await state(),before),'W8_BROWSER_CANCEL_ZERO_WRITE');record({width,assertion:'W8_BROWSER_PREVIEW_CANCEL_EQUIVALENCE',members:66});
  const second=await accept(preview());demand(second.preview.valid&&second.preview.token!==first.preview.token,'W8_BROWSER_FRESH_TOKEN');
  const committed=await accept(post('/framing-template/batch-confirm',{token:second.preview.token,ownerKey:second.ownerKey}));demand(committed.history_changed===true,'W8_BROWSER_COMMIT_HISTORY');const after=await state();demand(after.dump!==before.dump&&BigInt(after.revision)===BigInt(before.revision)+1n,'W8_BROWSER_COMMIT_ONE_REVISION');
  const refs=await accept(api('references'));for(const row of second.preview.faces){const members=refs.timbers.filter(t=>t.geometry&&t.geometry.surface===row.preview.members[0].geometry.surface);demand(members.length===row.memberCount,'W8_BROWSER_CONFIRMED_HOST_MEMBERS');const expected=row.preview.members.map(m=>m.geometry),actual=members.map(m=>m.geometry);demand(expected.every(e=>actual.some(a=>same(a,e))),'W8_BROWSER_CONFIRMED_NATIVE_GEOMETRY');}
  await accept(api('line undo'));demand((await state()).dump===before.dump,'W8_BROWSER_ONE_UNDO_ALL_FACES');await accept(api('line redo'));demand((await state()).dump===after.dump,'W8_BROWSER_ONE_REDO_ALL_FACES');record({width,assertion:'W8_BROWSER_ATOMIC_CONFIRM_UNDO_REDO',members:66});
  // Re-read current identity, then make just the second member unsupported.
  await accept(api('line undo'));const r=await accept(post('/framing-template/read',{schema:'framing-template-read/1',boundaryId:ids[0]})),bad=structuredClone(input);bad.expectedRevision=r.revision;bad.contextKey=r.contextKey;bad.definitionFingerprint=r.definitionFingerprint;bad.faces[1].on=4294967295;
  const rejectionBefore=await state(),rejected=await post('/framing-template/batch-preview',bad);demand(rejected.preview?.valid===false&&rejected.preview.token===null&&rejected.preview.failedFace===1,'W8_BROWSER_SECOND_FACE_REJECTED',rejected);demand(same(await state(),rejectionBefore),'W8_BROWSER_REJECTION_ZERO_WRITE');
  await accept(api('line redo'));demand((await state()).dump===after.dump,'W8_BROWSER_REJECTION_PRESERVES_REDO');record({width,assertion:'W8_BROWSER_REJECTION_ATOMIC',failedFace:1});
}
async function main(argv){const opt=options(argv),out=path.resolve(opt.out);demand(!fs.existsSync(out),'W8_OUTPUT_MUST_BE_NEW',out);fs.mkdirSync(out,{recursive:true});
  const report={schema:'w8-browser-transport/1',acceptance:false,scope:'Native/HTTP contracts in Chromium; App multi-face entry is not implemented by S1',argv:process.argv,widths:[1400,390],checks:[],failure:null};
  const record=x=>{report.checks.push(x);console.log('W8_BROWSER '+JSON.stringify(x));};let service,chrome,client;
  const profile=fs.mkdtempSync(path.join(os.tmpdir(),'w8-chrome-'));
  try{const p=await port(),url='http://127.0.0.1:'+p;
    const script='import runpy,sys;from pathlib import Path;root=Path(sys.argv[1]);launch=runpy.run_path(str(root/"geometry-web/start_local.py"));launch["ensure_stack"]() if sys.platform.startswith("linux") else None;sys.argv=[str(root/"geometry-web/serve.py"),sys.argv[2]];runpy.run_path(sys.argv[0],run_name="__main__")';
    service=launch(opt.python,['-B','-c',script,ROOT,String(p)],{...process.env,GEOMETRY_BRIDGE_EXECUTABLE:path.resolve(opt.bridge),GEOMETRY_FEEDBACK_DIR:path.join(out,'feedback'),GEOMETRY_ISOLATED_SERVICE:'1'},out,'service');
    const runtime=await until(async()=>{alive(service,'service');try{return await fetch(url+'/runtime',{signal:AbortSignal.timeout(1000)}).then(r=>r.ok?r.json():null);}catch{return null;}},'W8_SERVICE_START');demand(runtime.pid===service.pid&&runtime.fresh===true&&path.resolve(runtime.root)===ROOT,'W8_OWNED_FRESH_SERVICE',runtime);report.runtime=runtime;report.binary={path:path.resolve(opt.bridge),sha256:sha(fs.readFileSync(opt.bridge))};
    const args=['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0','--user-data-dir='+profile,'--window-size=1400,900',...(process.env.GEOMETRY_CHROME_FLAGS||'').split(' ').filter(Boolean),'about:blank'];chrome=launch(opt.chrome,args,process.env,out,'chrome');
    const endpoint=await until(()=>{alive(chrome,'chrome');return chrome.logs.match(/DevTools listening on (ws:\/\/\S+)/)?.[1];},'W8_CHROME_START');client=await connect(endpoint,chrome,out);for(const method of ['Runtime.enable','Page.enable','DOM.enable','Network.enable'])await client.send(method);
    report.browser=await client.send('Browser.getVersion');report.browserPid=chrome.pid;report.browserCommand=[opt.chrome,...args];await client.send('Page.navigate',{url});
    await until(()=>client.read(`typeof ReferenceWorkspace!=='undefined'&&typeof connection!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&!oc.busy`),'W8_APP_READY');record({checkpoint:'app-ready'});await client.read('('+installProbe.toString()+')()');
    for(const width of [1400,390]){await exercise(client,width,record);const screenshot=await client.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'viewport-'+width+'.png'),Buffer.from(screenshot.data,'base64'));}
    demand(client.errors.length===0,'W8_NO_BROWSER_EXCEPTIONS',client.errors);report.status='passed';
  }catch(error){report.status='failed';report.failure={message:String(error.stack||error),assertion:error.assertion||null,detail:error.detail||null};throw error;}
  finally{if(client){try{const rows=await client.read('__w8?.rows||[]');fs.writeFileSync(path.join(out,'http-raw.json'),JSON.stringify(rows,null,2)+'\n');}catch(error){report.rawError=String(error);}report.errors=client.errors;report.dialogs=client.dialogs;client.close();}await stop(chrome);await stop(service);report.serviceExit=service?.exitCode;report.chromeExit=chrome?.exitCode;fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,2)+'\n');}
}
if(require.main===module)main(process.argv.slice(2)).catch(error=>{console.error(error.stack||String(error));process.exitCode=1;});
