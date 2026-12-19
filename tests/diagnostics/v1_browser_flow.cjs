'use strict';
// V1 live-browser diagnostic. Requires a real Chromium executable and Playwright.
// See V1-BROWSER.md for isolated service inputs and evidence semantics.
if(!process.env.V1_CHROMIUM&&!process.env.GEOMETRY_CHROME)throw Error('V1_CHROMIUM or GEOMETRY_CHROME is required');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawn}=require('node:child_process');
const {chromium}=require(process.env.V1_PLAYWRIGHT_MODULE||'playwright');
const root=process.env.V1_ROOT,url=process.env.V1_URL,out=process.env.V1_OUT;
if(!root||!url||!out)throw Error('V1_ROOT, V1_URL and V1_OUT are required');
fs.mkdirSync(out,{recursive:true});
const events=[],errors=[],browserConsole=[];
let browser,page,cdp,server,shot=0;
const started=new Date().toISOString();
const record=(kind,value)=>{events.push({kind,value});console.log(kind+' '+JSON.stringify(value));};
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
async function main(){
  if(process.env.V1_SERVER_ROOT){
    const serverLog=fs.openSync(path.join(out,'server.log'),'w'),serverRoot=process.env.V1_SERVER_ROOT;
    server=spawn(process.env.V1_PYTHON||'python3',['-B','-u',path.join(serverRoot,'geometry-web/serve.py'),new URL(url).port],{cwd:serverRoot,env:{...process.env,GEOMETRY_BRIDGE_EXECUTABLE:process.env.V1_BRIDGE,GEOMETRY_TEST_BRIDGE:process.env.V1_BRIDGE,GEOMETRY_FEEDBACK_DIR:path.join(out,'feedback')},stdio:['ignore',serverLog,serverLog]});
    server.on('error',e=>record('SERVER_ERROR',String(e)));
    const deadline=Date.now()+30000;let ready=false;
    while(Date.now()<deadline){if(server.exitCode!==null)throw Error('SERVER_EXIT '+server.exitCode);try{const response=await fetch(new URL('/runtime',url));if(response.ok){ready=true;break;}}catch{}await new Promise(r=>setTimeout(r,100));}
    if(!ready)throw Error('SERVER_START_TIMEOUT');record('SERVER',{pid:server.pid,root:serverRoot,bridge:process.env.V1_BRIDGE});
  }
  browser=await chromium.launch({executablePath:process.env.V1_CHROMIUM||process.env.GEOMETRY_CHROME,headless:true,args:['--no-sandbox','--disable-gpu']});
  page=await browser.newPage({viewport:{width:1400,height:900},acceptDownloads:true});
  await page.addInitScript(()=>{Object.defineProperty(window,'showSaveFilePicker',{configurable:true,value:undefined});});
  page.on('pageerror',e=>{errors.push(String(e));record('PAGEERROR',String(e));});
  page.on('console',m=>{if(['warning','error'].includes(m.type()))browserConsole.push({type:m.type(),text:m.text()});});
  cdp=await page.context().newCDPSession(page);
  await cdp.send('Runtime.enable');await cdp.send('Page.enable');
  await page.goto(url,{waitUntil:'domcontentloaded'});
  await page.waitForFunction("typeof api==='function'&&typeof oc==='object'&&connection.phase==='ready'",null,{timeout:30000});
  record('IDENTITY',{url:page.url(),title:await page.title(),version:browser.version(),runtime:await page.evaluate("fetch('/runtime').then(r=>r.json())")});
  const evaluate=expression=>page.evaluate(expression);
  const send=async(method,args={})=>{
    const value=await cdp.send(method,args);
    if(method==='Page.captureScreenshot'){
      const bytes=Buffer.from(value.data,'base64'),filename=String(++shot).padStart(2,'0')+'-commit.png';
      fs.writeFileSync(path.join(out,filename),bytes);record('SCREENSHOT',{filename,bytes:bytes.length,sha256:sha(bytes)});
    }
    return {result:value};
  };
  const helpers={send,eval_:evaluate,sleep:ms=>new Promise(r=>setTimeout(r,ms)),click:(x,y)=>page.mouse.click(x,y),dblclick:(x,y)=>page.mouse.dblclick(x,y),
    waitForUI:(expr,timeout=15000)=>page.waitForFunction(expr,null,{timeout}).then(()=>true),exceptionCount:()=>errors.length,
    makeCheck:opts=>(name,value,detail)=>{record('CHECK',{name:(opts.prefix||'')+name,pass:value===true,...(value!==true?{detail}:{})});if(value!==true&&opts.throwOnFail)throw Error(name+' '+JSON.stringify(detail));}};
  const source=path.join(root,'geometry-web/canvas_sections/P5091.js');
  record('MODULE',{path:source,sha256:sha(fs.readFileSync(source))});
  await require(source)(helpers);
  const state=await evaluate("(async()=>({world:(await apiRequest('dump')).text,project:ReferenceWorkspace.getProjectState(),recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()");
  fs.writeFileSync(path.join(out,'state.json'),JSON.stringify(state,null,2)+'\n');
  const downloadPromise=page.waitForEvent('download',{timeout:30000});
  await page.locator('#fileMenuBtn').click();await page.locator('#btnSaveProject').click();
  const download=await downloadPromise,file=path.join(out,'three-faces.gcanvas');await download.saveAs(file);
  await page.waitForFunction('!ReferenceWorkspace.busy&&!oc.busy',null,{timeout:30000});
  const bytes=fs.readFileSync(file);record('SAVED',{file,bytes:bytes.length,sha256:sha(bytes),status:await page.locator('#status').innerText()});
  const zip=require(path.join(root,'geometry-web/vendor/fflate/umd/index.js')),entries=zip.unzipSync(bytes);
  fs.writeFileSync(path.join(out,'saved-world.scene'),entries['world.scene']);
  fs.writeFileSync(path.join(out,'saved-manifest.json'),entries['manifest.json']);
  if(Buffer.from(entries['world.scene']).toString('utf8')!==state.world)throw Error('SAVE_WORLD_CHANGED');
  record('COMPLETE',{checks:events.filter(e=>e.kind==='CHECK').length,errors:errors.length});
}
main().then(()=>{process.exitCode=0;}).catch(async e=>{
  record('FAILURE',{message:e.message,stack:e.stack});process.exitCode=1;
  if(page){try{fs.writeFileSync(path.join(out,'failure.png'),await page.screenshot());fs.writeFileSync(path.join(out,'failure-state.json'),JSON.stringify(await page.evaluate("(async()=>({world:typeof apiRequest==='function'?(await apiRequest('dump')).text:null,status:document.querySelector('[data-ft-status]')?.textContent,phase:document.querySelector('[data-ft-status]')?.dataset.ftStatus,body:document.body.innerText,project:typeof ReferenceWorkspace!=='undefined'?ReferenceWorkspace.getProjectState():null}))()"),null,2)+'\n');}catch(x){record('CAPTURE_FAILURE',String(x));}}
}).finally(async()=>{
  fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({schema:'v1-browser-diagnostic/1',started,finished:new Date().toISOString(),exit:process.exitCode,events,errors,browserConsole},null,2)+'\n');
  if(browser)await browser.close();
  if(server&&server.exitCode===null){server.kill('SIGINT');await new Promise(r=>server.once('exit',r));}
});
