/* W7 browser extension: run the same strict P2057 module, then save its real
 * project through the UI and open it in two independently owned cold contexts.
 * This supplemental receipt is not a formal canvas cost/count acceptance.
 * The original cdp_test.js dispatcher must also be run for P2057.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawn}=require('node:child_process'),{createHash}=require('node:crypto');
const {isDeepStrictEqual:same}=require('node:util');
const ROOT=path.resolve(__dirname,'../..');
const cdp=require('../../geometry-web/cdp_helpers.js');
const registry=require('../../geometry-web/canvas_registry.js');
const {createRetainedEvaluator}=require('../../geometry-web/cdp_evaluation.js');
const {evaluationValue}=require('../../geometry-web/cdp_test.js');
const {createArchiveHarness}=require('../../geometry-web/cdp_bay_repeat_io.js');
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(probe,description,timeout=20000){
  const end=Date.now()+timeout;
  while(Date.now()<end){const value=await probe();if(value)return value;await pause(50);}
  throw Error('W7_BROWSER_TIMEOUT: '+description);
}
async function stop(child){
  if(!child||child.exitCode!==null||child.signalCode!==null)return;
  try{process.kill(-child.pid,'SIGTERM');}catch(error){if(error.code!=='ESRCH')throw error;}
  await Promise.race([new Promise(resolve=>child.once('exit',resolve)),pause(2000)]);
  if(child.exitCode===null&&child.signalCode===null){try{process.kill(-child.pid,'SIGKILL');}catch(error){if(error.code!=='ESRCH')throw error;}}
}
function ownChrome(profile,out){
  const executable=process.env.GEOMETRY_CHROME;
  if(!executable||!path.isAbsolute(executable))throw Error('W7_CHROME: GEOMETRY_CHROME must name an explicit executable');
  const args=['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0',
    '--window-size=1400,900','--user-data-dir='+profile,...(process.env.GEOMETRY_CHROME_FLAGS||'').split(' ').filter(Boolean),'about:blank'];
  const child=spawn(executable,args,{cwd:ROOT,detached:true,stdio:['ignore','pipe','pipe']});
  child.output='';child.spawnError=null;child.on('error',error=>{child.spawnError=error;});
  for(const [name,stream] of [['stdout',child.stdout],['stderr',child.stderr]])stream.on('data',chunk=>{
    child.output=(child.output+chunk.toString()).slice(-32768);fs.appendFileSync(path.join(out,'chrome.'+name+'.log'),chunk);
  });
  return {child,executable,args};
}
async function connect(child,endpoint){
  const port=new URL(endpoint).port,base='http://127.0.0.1:'+port;
  const version=await fetch(base+'/json/version').then(r=>r.json());
  if(version.webSocketDebuggerUrl!==endpoint)throw Error('W7_CHROME_OWNERSHIP');
  const target=(await fetch(base+'/json').then(r=>r.json())).find(t=>t.type==='page'&&t.url==='about:blank');
  if(!target)throw Error('W7_CHROME_OWN_TARGET');
  const socket=new WebSocket(target.webSocketDebuggerUrl),pending=new Map();
  let next=0,expectedDialog=null;const errors=[];
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  socket.onmessage=event=>{
    const message=JSON.parse(event.data),entry=pending.get(message.id);
    if(entry){pending.delete(message.id);clearTimeout(entry.timer);message.error?entry.reject(Error('W7_CDP '+entry.method+': '+JSON.stringify(message.error))):entry.resolve(message);return;}
    if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails.exception?.description||message.params.exceptionDetails.text);
    if(message.method==='Inspector.targetCrashed')errors.push('source target crashed');
    if(message.method==='Page.javascriptDialogOpening'){
      const p=message.params,wanted=expectedDialog;
      if(wanted&&p.type===wanted.type&&p.message===wanted.message){expectedDialog=null;wanted.seen=true;void send('Page.handleJavaScriptDialog',{accept:wanted.accept}).catch(error=>errors.push(error.message));}
      else{errors.push('unexpected native dialog: '+p.type+' '+p.message);void send('Page.handleJavaScriptDialog',{accept:false}).catch(error=>errors.push(error.message));}
    }
  };
  socket.onclose=()=>{for(const entry of pending.values()){clearTimeout(entry.timer);entry.reject(Error('W7_CHROME_DISCONNECTED '+entry.method));}pending.clear();};
  function send(method,params={}){
    if(child.exitCode!==null||child.signalCode!==null||child.spawnError)return Promise.reject(Error('W7_CHROME_STOPPED '+child.output));
    return new Promise((resolve,reject)=>{const id=++next,timer=setTimeout(()=>{pending.delete(id);reject(Error('W7_CDP_TIMEOUT '+method));},30000);
      pending.set(id,{resolve,reject,timer,method});socket.send(JSON.stringify({id,method,params}));});
  }
  const read=createRetainedEvaluator(send,evaluationValue);
  const waitForUI=async(expression,timeout=15000)=>{await until(async()=>await read(expression)===true,expression,timeout);};
  const click=async(x,y)=>{for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1});};
  const dblclick=async(x,y)=>{const events=[];for(const clickCount of [1,2])for(const type of ['mousePressed','mouseReleased'])events.push(send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount}));await Promise.all(events);};
  async function expectNativeDialog(action,{message,accept,type='confirm'}){
    if(expectedDialog)throw Error('W7_DIALOG_EXPECTATION_BUSY');
    const expectation={message,accept,type,seen:false};expectedDialog=expectation;
    try{await action();if(!expectation.seen)throw Error('W7_EXPECTED_DIALOG_MISSING '+message);}
    finally{if(expectedDialog===expectation)expectedDialog=null;}
  }
  async function ctl(selector){
    await read(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'center'});void 0`);
    await read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
    const p=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e||e.disabled)return null;const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return r.width&&r.height&&e.contains(document.elementFromPoint(x,y))?{x,y}:null;})()`);
    if(!p)throw Error('W7_UI_CONTROL_UNREACHABLE '+selector);await click(p.x,p.y);
  }
  return {send,read,eval_:read,waitForUI,click,dblclick,ctl,expectNativeDialog,errors,version:version.Browser,close:()=>socket.close()};
}
async function main(){
  const url=new URL(process.env.GEOMETRY_TEST_URL||'');
  if(url.protocol!=='http:'||url.hostname!=='127.0.0.1'||!url.port||url.pathname!=='/'||url.search||url.hash)throw Error('W7_ISOLATED_SERVICE_REQUIRED');
  const out=path.resolve(process.env.GEOMETRY_R03_BEAM_ARTIFACT_DIR||path.join(os.tmpdir(),'geometry-r03-beam-browser'));
  fs.mkdirSync(out,{recursive:true});
  const sourceRuntime=await fetch(new URL('/runtime',url)).then(r=>r.json());
  if(sourceRuntime.fresh!==true||path.resolve(sourceRuntime.root)!==ROOT)throw Error('W7_CURRENT_SERVICE_REQUIRED');
  const staged=registry.load(ROOT,{allowCandidates:true}).extensions.find(row=>row.id==='P2057');
  if(staged?.execution?.module!=='geometry-web/canvas_sections/P2057.js')throw Error('W7_STAGED_MODULE_REQUIRED');
  const profile=fs.mkdtempSync(path.join(os.tmpdir(),'geometry-r03-beam-source-'));
  const {child,executable,args}=ownChrome(profile,out);let client,io,ioClosed=false,sourceClosed=false;
  const result={schema:'r03-beam-canvas-extension/1',acceptance:false,command:{cwd:ROOT,argv:process.argv,chrome:executable,args},
    sourceRuntime,sourceBrowser:{profile,pid:child.pid},checks:{passed:0,failed:0},cold:[],startedAt:new Date().toISOString()};
  const makeCheck=options=>cdp.makeCheck({...options,mark:ok=>{result.checks[ok?'passed':'failed']++;return ok?'✓':'✗';}});
  const check=makeCheck({prefix:'W7_COLD ',throwOnFail:true});
  try{
    const endpoint=await until(()=>{if(child.spawnError||child.exitCode!==null||child.signalCode!==null)throw Error('W7_CHROME_START '+(child.spawnError?.message||child.output));return child.output.match(/DevTools listening on (ws:\/\/\S+)/)?.[1];},'owned Chrome endpoint');
    client=await connect(child,endpoint);result.sourceBrowser.version=client.version;
    await client.send('Page.enable');await client.send('Runtime.enable');await client.send('DOM.enable');
    await client.send('Page.navigate',{url:url.href});
    await client.waitForUI("typeof ReferenceWorkspace!=='undefined'&&typeof connection!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&!oc.busy");
    const helpers={send:client.send,eval_:client.read,sleep:pause,click:client.click,dblclick:client.dblclick,
      waitForUI:client.waitForUI,makeCheck,expectNativeDialog:client.expectNativeDialog,exceptionCount:()=>client.errors.length};
    const suite=await registry.runSlotIsolation(helpers,()=>require('../../geometry-web/canvas_sections/P2057.js')(helpers));
    check('SOURCE_HAS_REAL_V2_AND_V7',suite.retained?.preview?.template.version===7&&suite.final.recipes.recipes.some(r=>r.template.version===2)&&suite.final.recipes.recipes.some(r=>r.template.version===7));
    const snapshot=()=>client.read(`(async()=>({world:(await apiRequest('dump')).text,recipes:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()`);
    const before=await snapshot(),savedArchives=[];io=await createArchiveHarness({send:client.send,read:client.read,ctl:client.ctl});
    for(const width of [1400,390]){
      await client.send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
      const saved=await io.save();check(width+' SAVE_REAL_ARCHIVE',saved.completed===true&&saved.size>0,saved);
      const file=path.join(out,'w7-'+width+'.gcanvas');fs.copyFileSync(saved.file,file);
      const archive={width,file,bytes:saved.size,sha256:createHash('sha256').update(saved.bytes).digest('hex')};
      savedArchives.push({width,saved,archive});
    }
    // Preserve both downloaded packages, then deliberately end the original
    // browser before opening either one. Cold proof cannot depend on its live
    // JavaScript state and does not need two Chromium renderers simultaneously.
    check('SOURCE_NO_EXCEPTION',client.errors.length===0,client.errors);
    await io.close();ioClosed=true;client.close();await stop(child);sourceClosed=true;
    result.sourceBrowser.closedBeforeColdOpen=true;
    for(const {width,saved,archive} of savedArchives){
      let fresh;
      try{
        fresh=await io.cold();archive.context=fresh.info;
        await fresh.send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
        check(width+' INDEPENDENT_CONTEXT',fresh.info.service.pid!==sourceRuntime.pid&&fresh.info.service.session!==sourceRuntime.session&&fresh.info.browserPid!==child.pid&&fresh.info.profile!==profile&&await fresh.read(`!window.FramingWorkspace.isOpen&&!ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)`));
        await fresh.read(`(()=>{const original=window.fetch;window.__w7ColdCalls=[];window.fetch=(...args)=>{const u=new URL(typeof args[0]==='string'?args[0]:args[0].url,location.href);if(u.pathname.startsWith('/framing-template/'))window.__w7ColdCalls.push(u.pathname);return original(...args);};})()`);
        await fresh.open(saved.file);await fresh.wait(`!ReferenceWorkspace.busy&&ReferenceWorkspace.context().provenance?.kind==='file'`);
        const opened=await fresh.read(`(async()=>({world:(await apiRequest('dump')).text,recipes:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()`);
        check(width+' COLD_EXACT_WORLD_AND_RECIPES',opened.world===before.world&&same(opened.recipes,before.recipes)&&opened.recipes.recipes.some(r=>r.template.version===2)&&opened.recipes.recipes.some(r=>r.template.version===7));
        const calls=await fresh.read('window.__w7ColdCalls');
        const generation=await fresh.read(`fetch('/framing-template/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'framing-template-read/7',boundaryId:${suite.retained.boundaryId},template:GeometryFramingRecipes.TEMPLATE_V7})}).then(r=>r.json())`);
        check(width+' COLD_ZERO_GENERATOR',calls.length===0&&generation.ok===true&&generation.generatorInvocations===0,{calls,read:generation});
        check(width+' COLD_NO_EXCEPTION',fresh.errors.length===0,fresh.errors);
        archive.generatorInvocations=generation.generatorInvocations;archive.openGenerationCalls=calls;
        const shot=await fresh.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'w7-cold-'+width+'.png'),Buffer.from(shot.result.data,'base64'));
        result.cold.push(archive);console.log('W7_COLD_ARCHIVE '+JSON.stringify(archive));
      }finally{
        if(fresh){await fresh.close();fs.rmSync(fresh.info.profile,{recursive:true,force:true});}
      }
    }
    result.completed=true;result.exitCode=0;
  }catch(error){
    result.completed=false;result.exitCode=1;result.error=error.stack||String(error);console.error(result.error);
    if(client&&!sourceClosed&&!client.errors.includes('source target crashed')){try{const shot=await client.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'source-failure.png'),Buffer.from(shot.result.data,'base64'));}catch{}}
  }finally{
    try{if(io){if(!ioClosed&&!sourceClosed&&!client?.errors.includes('source target crashed'))await io.close();for(const name of fs.readdirSync(io.directory).filter(name=>name.endsWith('.json')))fs.copyFileSync(path.join(io.directory,name),path.join(out,name));fs.rmSync(io.directory,{recursive:true,force:true});}}
    catch(error){result.cleanupError=error.stack||String(error);result.completed=false;result.exitCode=1;}
    finally{client?.close();await stop(child);fs.rmSync(profile,{recursive:true,force:true});}
    result.endedAt=new Date().toISOString();fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(result,null,2)+'\n');
    console.log('W7_BROWSER_EXTENSION_RESULT '+JSON.stringify(result));
  }
  process.exitCode=result.exitCode;
}
if(require.main===module)main().catch(error=>{console.error(error.stack||String(error));process.exitCode=2;});
