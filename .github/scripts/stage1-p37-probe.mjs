import fs from 'node:fs';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const out = process.env.P37_OUT;
fs.mkdirSync(out,{recursive:true});
const proc=spawn('/usr/bin/google-chrome',['--headless=new','--no-sandbox','--disable-dev-shm-usage','--remote-debugging-port=9333','--user-data-dir='+out+'/profile','about:blank'],{stdio:['ignore','ignore',fs.openSync(out+'/chrome.log','w')]});
const until=async test=>{const end=Date.now()+12000;let x;while(Date.now()<end){try{if(x=await test())return x;}catch{}await new Promise(r=>setTimeout(r,40));}throw Error('P37_PROBE_NOT_READY');};
let ws;let seq=0;const pending=new Map();
try{
 const tab=await until(async()=>(await(await fetch('http://127.0.0.1:9333/json/list')).json()).find(t=>t.type==='page'));
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
 ws.onmessage=({data})=>{const msg=JSON.parse(data);if(!msg.id)return;const {resolve,reject}=pending.get(msg.id);pending.delete(msg.id);msg.error?reject(Error(JSON.stringify(msg.error))):resolve(msg.result);};
 const send=(method,params={})=>new Promise((resolve,reject)=>{let id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));});
 const evaluate=async(expr)=>{const y=await send('Runtime.evaluate',{expression:expr,returnByValue:true,awaitPromise:true});if(y.exceptionDetails)throw Error(JSON.stringify(y.exceptionDetails));return y.result.value;};
 const metrics=width=>send('Emulation.setDeviceMetricsOverride',{width,height:804,deviceScaleFactor:1,mobile:false});
 await send('Page.enable');await send('Runtime.enable');
 await send('Page.addScriptToEvaluateOnNewDocument',{source:'('+function(){
  window.early=[];
  window.snapshot=function(phase){
   const b=document.querySelector('#toggleLeft'),fb=document.querySelector('#fbButton'),dock=document.querySelector('#mainCanvasDock');
   if(!b||!fb)return null;
   const r=b.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,t=document.elementFromPoint(x,y);
   const rect=e=>e.getBoundingClientRect().toJSON();
   return{phase,innerWidth,innerHeight,scrollX,scrollY,visual:[visualViewport.width,visualViewport.offsetTop],x,y,hit:b.contains(t),target:t?.id||t?.closest('button')?.id,feedback:rect(fb),toggle:rect(b),dock:rect(dock),vars:['left','top','width'].map(k=>getComputedStyle(document.documentElement).getPropertyValue('--r123h-feedback-'+k)),classes:document.body.className};
  };
  window.addEventListener('resize',()=>{if(window.p37armed&&innerWidth===600){window.early.push(snapshot('resize-capture'));if(window.observeP37)window.observeP37();};},{capture:true});
 }.toString()+')()'});
 await metrics(1400);await send('Page.navigate',{url:'http://127.0.0.1:18839/'});
 await until(()=>evaluate("document.readyState==='complete' && document.querySelector('#fbButton') && window.WorkspaceHeight && typeof oc==='object' && typeof connection==='object' && connection.phase==='ready'"));
 const frames=()=>evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))");
 await evaluate("(async()=>{await setView3(false);resetSceneFocus();await renderObjects();closePanels();closeMenus();return true;})()");await metrics(320);await frames();await frames();
 const click=async p=>{for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x:p.x,y:p.y,button:'left',clickCount:1});};
 let base=await evaluate("snapshot('phone-stable')");fs.writeFileSync(out+'/base.json',JSON.stringify(base,null,2));console.log('P37_BASE',JSON.stringify(base));if(!base.hit){const shot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(out+'/width600.png',Buffer.from(shot.data,'base64'));}assert(base.hit,'P37_MOBILE_TOGGLE_BASE');await click(base);
 await until(()=>evaluate("document.body.classList.contains('drawer-left-open')"));
 const search=await evaluate("(()=>{const r=document.querySelector('#searchInput').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()");await click(search);
 for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Escape',code:'Escape',windowsVirtualKeyCode:27,nativeVirtualKeyCode:27});
 await until(()=>evaluate("!document.body.classList.contains('drawer-left-open') && document.activeElement.id==='toggleLeft'"));
 const results=[];
 const scripts=['t','p','withdrawn','restored','obstructed'];
 const snapPath=phase=> process.env.RUNNER_TEMP+'/p37-src-'+phase+'.js';
 for(const phase of scripts){
  const source=fs.readFileSync(snapPath(phase),'utf8'), start="await send('Emulation.setDeviceMetricsOverride',{width:600,height:804,deviceScaleFactor:1,mobile:false});", right='  for (const [button,dialog,field,cancel] of [';
  const a=source.indexOf(start),b=source.indexOf(right,a);assert(a!==-1&&b!==-1,'P37_SOURCE_TRANSITION');
  const waitSnippet=source.slice(a+start.length,b);
  const c=source.indexOf('  const clickSelector = async sel => {');
  const d=source.indexOf('    const p = await eval_(',c),e=source.indexOf('    await click(p.x,p.y);',d);
  assert(c>=0&&d>c&&e>d,'P37_ORIGINAL_CLICK_GUARD');const point=source.slice(d,e);
  const w=source.indexOf('async function waitForUI(expr, timeout=5000)'),v=source.indexOf('\n}',w);
  assert(w>=0&&v>w,'P37_ORIGINAL_BOUNDED_WAIT');const originalWait=source.slice(w,v+2);
  await metrics(320);await frames();await frames();
  // The primary resize event exposes exactly the layout phase seen by the
  // failed shard. Run the original test guard there before resize listeners
  // have published the dock. The application, event dispatch and DOM are real.
  const inject='window.resultP37=null; window.early=[]; window.p37armed=true; window.observeP37=async()=>{ const eval_=async expr=>window.eval(expr); const sleep=ms=>new Promise(r=>setTimeout(r,ms));const currentTestStep="P37-diagnostic"; const sel="#toggleLeft"; const early=snapshot("before-guard"); try{'+originalWait+'\n'+waitSnippet+'\n'+point+'\n window.resultP37={early,p,after:snapshot("after-guard")};}catch(error){window.resultP37={early,error:error.message,after:snapshot("guard-rejection")};}};void 0';
  await evaluate(inject);
  if(phase==='obstructed')await evaluate("(()=>{const e=document.createElement('div');e.id='p37PersistentCover';e.style.cssText='position:fixed;inset:0;z-index:2147483647';document.body.append(e)})()");
  await metrics(600);
  const r=await until(()=>evaluate('window.resultP37'));
  r.phase=phase;
  const expectedRed=phase==='t'||phase==='withdrawn'||phase==='obstructed';
  if(expectedRed){
    assert.match(r.error||'',/Control is not reachable #toggleLeft/);
    assert.equal(r.after.target,phase==='obstructed'?'p37PersistentCover':'fbButton','P37_EXPECTED_ACTUAL_OCCLUDER');
  }else{
    assert(!r.error&&r.p?.hit,'P37_REAL_DOCK_STATE_MUST_PRECEDE_HIT');
    await click(r.p);await until(()=>evaluate("document.body.classList.contains('drawer-left-open')"));
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:'Escape',code:'Escape',windowsVirtualKeyCode:27,nativeVirtualKeyCode:27});
    await until(()=>evaluate("!document.body.classList.contains('drawer-left-open')"));r.trustedDrawerOpened=true;
  }
  results.push(r);console.log('P37_PROOF',phase,JSON.stringify(r));
  fs.writeFileSync(out+'/proof.json',JSON.stringify(results,null,2));
  if(phase==='obstructed')await evaluate("document.getElementById('p37PersistentCover').remove()");
 }
 assert.deepEqual(results.map(r=>r.error?1:0),[1,0,1,0,1]);
 console.log('P37_TRIALS',JSON.stringify(results.map(r=>[r.phase,r.error?1:0])));
}finally{ws?.close();proc.kill();}