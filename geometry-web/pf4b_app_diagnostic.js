/* W3 local Chromium diagnostic, deliberately outside the formal canvas driver.
 * It does not alter registry gates or emit a CDP_RESULT/CI receipt. The current
 * source service and a newly spawned Chrome endpoint must prove ownership.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn}=require('node:child_process');
const ROOT=path.resolve(__dirname,'..');
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(probe,description,timeout=15000){
  const end=Date.now()+timeout;while(Date.now()<end){const value=await probe();if(value)return value;await pause(50);}
  throw Error('PF4B diagnostic timeout: '+description);
}
async function runtime(url){const r=await fetch(new URL('/runtime',url),{signal:AbortSignal.timeout(3000)});if(!r.ok)throw Error('/runtime '+r.status);return r.json();}
async function stop(child){
  if(!child||child.exitCode!==null||child.signalCode!==null)return;
  child.kill('SIGTERM');await Promise.race([new Promise(resolve=>child.once('exit',resolve)),pause(2000)]);
  if(child.exitCode===null&&child.signalCode===null)child.kill('SIGKILL');
}
async function startService(directory){
  const bridge=process.env.GEOMETRY_TEST_BRIDGE||process.env.GEOMETRY_BRIDGE_EXECUTABLE;
  if(!bridge||!path.isAbsolute(bridge)||!fs.existsSync(bridge))throw Error('Owned service requires an explicit existing absolute bridge');
  const port=await new Promise((resolve,reject)=>{const s=net.createServer();s.on('error',reject);s.listen({host:'127.0.0.1',port:0},()=>{const p=s.address().port;s.close(error=>error?reject(error):resolve(p));});});
  const feedback=path.join(directory,'feedback');fs.mkdirSync(feedback,{recursive:true});
  const log=fs.openSync(path.join(directory,'server.log'),'a');
  const service=spawn(process.env.GEOMETRY_PYTHON||'python3',['-B',path.join(__dirname,'serve.py'),String(port)],{cwd:ROOT,stdio:['ignore',log,log],env:{...process.env,GEOMETRY_BRIDGE_EXECUTABLE:bridge,GEOMETRY_FEEDBACK_DIR:feedback,GEOMETRY_ISOLATED_SERVICE:'1'}});
  let spawnError;service.on('error',error=>{spawnError=error;});const url='http://127.0.0.1:'+port;
  try{
    const state=await until(async()=>{if(spawnError)throw spawnError;if(service.exitCode!==null)throw Error('Owned native service exited '+service.exitCode);try{return await runtime(url);}catch{return null;}},'owned native service');
    if(state.pid!==service.pid||!state.fresh||path.resolve(state.root)!==ROOT)throw Error('Owned service identity/freshness mismatch '+JSON.stringify(state));
    return {url,state,close:async()=>{await stop(service);fs.closeSync(log);}};
  }catch(error){await stop(service);fs.closeSync(log);throw error;}
}
async function launchBrowser({url,directory,label='source',width=1400,height=900}){
  fs.mkdirSync(directory,{recursive:true});const profileRoot=process.env.GEOMETRY_PF4B_PROFILE_ROOT||directory;
  if(!path.isAbsolute(profileRoot))throw Error('Browser profile root must be absolute');
  fs.mkdirSync(profileRoot,{recursive:true});const profile=fs.mkdtempSync(path.join(profileRoot,label+'-profile-'));
  const flags=(process.env.GEOMETRY_CHROME_FLAGS||'').split(' ').filter(Boolean);
  if(flags.some(flag=>/^--(?:user-data-dir|profile-directory|remote-debugging-port|remote-debugging-address|remote-debugging-pipe)(?:=|$)/.test(flag)))throw Error('Diagnostic owns browser profile and endpoint flags');
  const command=process.env.GEOMETRY_CHROME||'/usr/bin/chromium';
  const args=['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0',`--window-size=${width},${height}`,'--user-data-dir='+profile,...flags,'about:blank'];
  const browser=spawn(command,args,{cwd:ROOT,stdio:['ignore','pipe','pipe']});let output='',spawnError;
  const log=fs.createWriteStream(path.join(directory,label+'-chrome.log'));browser.on('error',error=>{spawnError=error;});
  for(const stream of [browser.stdout,browser.stderr])stream.on('data',chunk=>{output=(output+chunk.toString()).slice(-20000);log.write(chunk);});
  let socket,client;
  const cleanup=async()=>{try{socket?.close();}finally{await stop(browser);log.end();}};
  try{
    const endpoint=await until(()=>{if(spawnError)throw spawnError;if(browser.exitCode!==null)throw Error('Chrome exited '+browser.exitCode+': '+output);return output.match(/DevTools listening on (ws:\/\/\S+)/)?.[1];},'new Chrome endpoint');
    const port=new URL(endpoint).port,version=await fetch('http://127.0.0.1:'+port+'/json/version').then(r=>r.json());
    if(version.webSocketDebuggerUrl!==endpoint)throw Error('Browser endpoint ownership mismatch');
    const targets=await fetch('http://127.0.0.1:'+port+'/json').then(r=>r.json()),target=targets.find(row=>row.type==='page'&&row.url==='about:blank');
    if(!target)throw Error('Owned Chrome has no new about:blank page');
    socket=new WebSocket(target.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
    let serial=0;const pending=new Map(),errors=[],events=new Map();
    const send=(method,params={})=>new Promise((resolve,reject)=>{
      const id=++serial,timer=setTimeout(()=>{pending.delete(id);reject(Error('CDP timeout '+method));},30000);
      pending.set(id,{resolve,reject,timer,method});socket.send(JSON.stringify({id,method,params}));
    });
    socket.onmessage=event=>{
      const message=JSON.parse(event.data),request=pending.get(message.id);
      if(request){pending.delete(message.id);clearTimeout(request.timer);message.error?request.reject(Error(request.method+': '+JSON.stringify(message.error))):request.resolve(message);return;}
      if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails.exception?.description||message.params.exceptionDetails.text);
      if(message.method==='Inspector.targetCrashed')errors.push('target crashed');
      if(message.method==='Page.javascriptDialogOpening'){
        if(!['confirm','beforeunload'].includes(message.params.type))errors.push('unexpected dialog '+message.params.type);
        void send('Page.handleJavaScriptDialog',{accept:['confirm','beforeunload'].includes(message.params.type)}).catch(error=>errors.push(error.message));
      }
      for(const listener of events.get(message.method)||[])listener(message.params);
    };
    socket.onclose=()=>{for(const request of pending.values()){clearTimeout(request.timer);request.reject(Error('Chrome disconnected '+request.method));}pending.clear();};
    const read=async expression=>{
      const message=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
      if(message.result.exceptionDetails)throw Error(message.result.exceptionDetails.exception?.description||message.result.exceptionDetails.text);
      return message.result.result.value;
    };
    const wait=async(expression,timeout=15000)=>until(()=>read(expression),expression,timeout);
    const click=async(x,y)=>{for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1});};
    const dblclick=async(x,y)=>{const jobs=[];for(const n of [1,2])for(const type of ['mousePressed','mouseReleased'])jobs.push(send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:n}));await Promise.all(jobs);};
    const sleep=async ms=>{await pause(ms);if(ms>=200)await read('window.__cdpSettleUI?.(0)');};
    const ctl=async selector=>{
      await wait('!!document.querySelector('+JSON.stringify(selector)+')');
      for(let n=0;n<8;n++){
        const p=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});let d;for(let a=e?.parentElement;a;a=a.parentElement)if(a.tagName==='DETAILS'&&!a.open)d=a;const s=d?.querySelector(':scope > summary');if(!s)return null;s.scrollIntoView({block:'nearest'});const r=s.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,hit:s.contains(document.elementFromPoint(x,y))};})()`);
        if(!p)break;if(!p.hit)throw Error('Disclosure obscured '+selector);await click(p.x,p.y);await pause(80);
      }
      const p=await until(()=>read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e||e.disabled)return null;e.scrollIntoView({block:'nearest',inline:'nearest'});const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(x,y))?{x,y}:null;})()`),'control '+selector);
      await click(p.x,p.y);await pause(80);
    };
    const once=(method,timeout=10000)=>{
      let cancel;const promise=new Promise((resolve,reject)=>{
        const handler=params=>{cancel();resolve(params);},timer=setTimeout(()=>{cancel();reject(Error('Missing event '+method));},timeout);
        cancel=()=>{clearTimeout(timer);events.get(method)?.delete(handler);};
        if(!events.has(method))events.set(method,new Set());events.get(method).add(handler);
      });promise.cancel=()=>cancel();return promise;
    };
    const screenshot=async name=>{const message=await send('Page.captureScreenshot',{format:'png'});const file=path.join(directory,name+'.png');fs.writeFileSync(file,Buffer.from(message.result.data,'base64'));return file;};
    await send('Page.enable');await send('Runtime.enable');await send('DOM.enable');await send('Page.navigate',{url});
    await wait(`typeof ReferenceWorkspace!=='undefined'&&typeof connection!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&!oc.busy`);
    client={send,read,eval_:read,wait,waitForUI:wait,click,dblclick,sleep,ctl,once,screenshot,errors,exceptionCount:()=>errors.length,
      info:{pid:browser.pid,profile,version:version.Browser,endpoint,url,command,args},close:cleanup};return client;
  }catch(error){await cleanup();throw error;}
}
async function run(){
  const directory=process.env.GEOMETRY_PF4B_EVIDENCE_DIR;
  if(!directory||!path.isAbsolute(directory)||path.relative(os.tmpdir(),directory).startsWith('..'))throw Error('Absolute TEMP GEOMETRY_PF4B_EVIDENCE_DIR required');
  fs.mkdirSync(directory,{recursive:true});const owned=process.env.GEOMETRY_TEST_URL?null:await startService(directory),url=process.env.GEOMETRY_TEST_URL||owned.url;
  const parsed=new URL(url);if(parsed.protocol!=='http:'||parsed.hostname!=='127.0.0.1'||!parsed.port)throw Error('Only explicitly owned loopback test service allowed');
  fs.mkdirSync(directory,{recursive:true});const source=await runtime(url);
  if(source.schema!=='geometry-runtime/1'||!source.fresh||path.resolve(source.root)!==ROOT)throw Error('Source service must be fresh and belong to this checkout: '+JSON.stringify(source));
  let client,pass=0,fail=0,completed=false;const captures=[];const result={schema:'pf4b-app-diagnostic/1',acceptance:false,source,root:ROOT};
  try{
    client=await launchBrowser({url,directory});result.browser=client.info;
    const makeCheck=({prefix='',throwOnFail=true}={})=>(name,value,detail)=>{
      value===true?pass++:fail++;console.log('PF4B_DIAGNOSTIC_CHECK '+JSON.stringify({name:prefix+name,pass:value===true,...(detail===undefined?{}:{detail})}));
      if(name.startsWith('PF4B_DOM_READABLE_PREVIEW')||value!==true)captures.push(client.screenshot((value===true?'preview-':'failure-')+name.replace(/[^a-zA-Z0-9_-]/g,'_')).catch(error=>({captureError:error.message})));
      if(value!==true&&throwOnFail)throw Error('Assertion failed '+name);
    };
    await require('./canvas_sections/P5073.js')({...client,makeCheck});await Promise.all(captures);
    if(fail===0&&process.env.GEOMETRY_PF4B_COLD==='1'){
      const cold=await require('./pf4b_app_cold_diagnostic.js')({client,directory,sourceRuntime:source});
      result.cold={completed:true,checks:cold.checks,archive:cold.archive};
    }
    completed=true;
    await client.screenshot('final');result.errors=[...client.errors];
  }catch(error){result.error=error.stack||String(error);if(client){result.errors=[...client.errors];try{await client.screenshot('fatal');}catch{}}}
  finally{if(client)await client.close();if(owned)await owned.close();Object.assign(result,{completed,passedAssertions:pass,failedAssertions:fail});
    fs.writeFileSync(path.join(directory,'result.json'),JSON.stringify(result,null,2)+'\n');console.log('PF4B_DIAGNOSTIC_RESULT '+JSON.stringify(result));}
  if(!completed||fail||result.errors?.length)process.exitCode=1;
}
module.exports={launchBrowser,startService,runtime,until,pause,stop};
if(require.main===module)run().catch(error=>{console.error(error.stack||error);process.exitCode=1;});
