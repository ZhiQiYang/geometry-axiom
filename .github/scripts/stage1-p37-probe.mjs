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
  window.addEventListener('resize',()=>{if(window.p37armed&&innerWidth===600)window.early.push(snapshot('resize-capture'));},{capture:true});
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
 const snapshots=[];
 for(let i=0;i<5;i++){
  await metrics(320);await frames();await frames();await evaluate("window.early=[];window.p37armed=true");
  await metrics(600);
  const immediate=await evaluate("snapshot('cdp-immediate')");await frames();
  const record={i,early:await evaluate("window.early"),immediate,settled:await evaluate("snapshot('two-rendered-frames')")};
  snapshots.push(record);
  if(i===0){const r=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(out+'/width600.png',Buffer.from(r.data,'base64'));}
 }
 fs.writeFileSync(out+'/trace.json',JSON.stringify({base,snapshots},null,2));
 console.log(JSON.stringify(snapshots.map(x=>[x.i,x.early.map(y=>[y.x,y.y,y.target,y.hit,y.vars]),[x.immediate.target,x.immediate.hit],[x.settled.target,x.settled.hit]])));
 assert(snapshots.every(x=>x.early.length===1),'P37_ACTUAL_LAYOUT_RESIZE_EVENT');
 assert(snapshots.every(x=>x.settled.hit),'P37_SETTLED_DRAWER_TOGGLE_REACHABLE');
 const obstruction=snapshots.flatMap(x=>x.early).find(y=>!y.hit);
 if(obstruction)console.log('P37_OVERLAP',JSON.stringify(obstruction));
 assert(!obstruction,'P37_DRAWER_TOGGLE_REACHABLE_AT_320_TO_600_RESIZE');
}finally{ws?.close();proc.kill();}