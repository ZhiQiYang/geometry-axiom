'use strict';
// V1 live-browser diagnostic. Requires a real Chromium executable and Playwright.
// See V1-BROWSER.md for isolated service inputs and evidence semantics.
if(!process.env.V1_CHROMIUM&&!process.env.GEOMETRY_CHROME)throw Error('V1_CHROMIUM or GEOMETRY_CHROME is required');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{spawn}=require('node:child_process');
const {chromium}=require(process.env.V1_PLAYWRIGHT_MODULE||'playwright');
const {isDeepStrictEqual:same}=require('node:util');
const out=process.env.V1_OUT,file=process.env.V1_FILE;
if(!out||!file)throw Error('V1_OUT and V1_FILE are required');
fs.mkdirSync(out,{recursive:true});
const expected=JSON.parse(fs.readFileSync(process.env.V1_STATE,'utf8')),events=[],errors=[],servers=[],browsers=[];
const started=new Date().toISOString();
const log=(kind,data)=>{events.push({kind,data});console.log(kind+' '+JSON.stringify(data));};
const check=(name,value,detail)=>{log('CHECK',{name,pass:value===true,...(value!==true?{detail}:{})});if(value!==true)throw Error(name+' '+JSON.stringify(detail));};
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function service(root,bridge,port,label){
  const fd=fs.openSync(path.join(out,label+'-server.log'),'w');
  const child=spawn(process.env.V1_PYTHON||'python3',['-B','-u',path.join(root,'geometry-web/serve.py'),String(port)],{cwd:root,env:{...process.env,GEOMETRY_BRIDGE_EXECUTABLE:bridge,GEOMETRY_TEST_BRIDGE:bridge,GEOMETRY_FEEDBACK_DIR:path.join(out,label+'-feedback')},stdio:['ignore',fd,fd]});
  servers.push(child);const url='http://127.0.0.1:'+port+'/',deadline=Date.now()+30000;
  let runtime=null;
  while(Date.now()<deadline){if(child.exitCode!==null)throw Error('SERVER_EXIT '+label+' '+child.exitCode);try{const r=await fetch(new URL('/runtime',url));if(r.ok){runtime=await r.json();break;}}catch{}await pause(100);}
  if(!runtime)throw Error('SERVER_TIMEOUT '+label);
  log('SERVER',{label,pid:child.pid,root,bridge,runtime});return {url,runtime,pid:child.pid};
}
async function browser(service,label,width){
  const instance=await chromium.launch({executablePath:process.env.V1_CHROMIUM||process.env.GEOMETRY_CHROME,headless:true,args:['--no-sandbox','--disable-gpu']});browsers.push(instance);
  const page=await instance.newPage({viewport:{width,height:width===390?844:900},acceptDownloads:true});
  await page.addInitScript(()=>{Object.defineProperty(window,'showSaveFilePicker',{configurable:true,value:undefined});});
  page.on('dialog',dialog=>dialog.accept());page.on('pageerror',e=>errors.push({label,error:String(e)}));
  page.on('console',m=>{if(m.type()==='error')log('CONSOLE_ERROR',{label,text:m.text()});});
  await page.goto(service.url,{waitUntil:'domcontentloaded'});
  await page.waitForFunction("typeof apiRequest==='function'&&connection.phase==='ready'&&typeof ReferenceWorkspace!=='undefined'",null,{timeout:30000});
  const session=await instance.newBrowserCDPSession();let processes;
  try{processes=(await session.send('SystemInfo.getProcessInfo')).processInfo;}catch(e){processes={unavailable:String(e)};}
  log('BROWSER',{label,width,version:instance.version(),url:page.url(),title:await page.title(),processes});return page;
}
const state=page=>page.evaluate("(async()=>({world:(await apiRequest('dump')).text,project:ReferenceWorkspace.getProjectState(),recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND),history:{undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length},context:ReferenceWorkspace.context().provenance}))()");
async function openFile(page){
  await page.locator('#fileMenuBtn').click();const chooserPromise=page.waitForEvent('filechooser',{timeout:10000});
  await page.locator('#btnOpenProject').click();const chooser=await chooserPromise;await chooser.setFiles(file);
  await page.waitForFunction("!ReferenceWorkspace.busy&&document.querySelector('#projectFile').value===''&&(document.querySelector('#status').textContent.startsWith('✓ 已開啟專案')||document.querySelector('#status').textContent.startsWith('未能完成開啟專案：'))",null,{timeout:30000});
}
async function saveFile(page,name){
  await page.locator('#fileMenuBtn').click();const promised=page.waitForEvent('download',{timeout:30000});await page.locator('#btnSaveProject').click();
  const d=await promised,target=path.join(out,name);await d.saveAs(target);await page.waitForFunction('!ReferenceWorkspace.busy',null,{timeout:30000});return target;
}
async function main(){
  const fresh=await service(process.env.V1_NEW_ROOT,process.env.V1_NEW_BRIDGE,Number(process.env.V1_NEW_PORT||8893),'new');
  const page=await browser(fresh,'new',390);
  const freshState=await state(page);log('FRESH_CONTEXT',freshState);
  check('FRESH_CONTEXT_UNRELATED',freshState.world!==expected.world&&!freshState.recipe,freshState);
  const requests=[];page.on('request',r=>{if(new URL(r.url()).pathname.startsWith('/framing-template/'))requests.push(r.url());});
  await openFile(page);const opened=await state(page);
  check('NEW_COLD_OPEN_EXACT_WORLD',opened.world===expected.world,{expectedBytes:expected.world.length,actualBytes:opened.world.length,status:await page.locator('#status').innerText()});
  check('NEW_COLD_OPEN_EXACT_RECIPE',same(opened.recipe,expected.recipe));
  check('NEW_COLD_OPEN_24_GUIDES_159_TIMBERS',opened.world.split('\n').filter(x=>x.startsWith('guide ')).length===24&&opened.world.split('\n').filter(x=>x.startsWith('timber ')).length===159);
  check('NEW_COLD_OPEN_NO_SEARCH',requests.length===0,requests);
  await page.screenshot({path:path.join(out,'new-cold390.png')});fs.writeFileSync(path.join(out,'new-cold-state.json'),JSON.stringify(opened,null,2)+'\n');
  const roundtrip=await saveFile(page,'three-faces-roundtrip.gcanvas'),zip=require(path.join(process.env.V1_NEW_ROOT,'geometry-web/vendor/fflate/umd/index.js'));
  const original=zip.unzipSync(fs.readFileSync(file)),again=zip.unzipSync(fs.readFileSync(roundtrip));
  check('ROUNDTRIP_WORLD_BYTES',Buffer.from(original['world.scene']).equals(Buffer.from(again['world.scene'])));
  check('ROUNDTRIP_MANIFEST_BYTES',Buffer.from(original['manifest.json']).equals(Buffer.from(again['manifest.json'])));
  const old=await service(process.env.V1_OLD_ROOT,process.env.V1_OLD_BRIDGE,Number(process.env.V1_OLD_PORT||8894),'old'),oldPage=await browser(old,'old',1400);
  // A preserved, nonempty project is the refusal target; only fixture creation
  // uses API, the oversized project still enters through the shipping file UI.
  await oldPage.evaluate("(async()=>{for(const cmd of ['reset','line surface 80 origin 0 0 2500 u +x v +y outline 0,0 1000,0 1000,1000 0,1000']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}await renderObjects();})()");
  const before=await state(oldPage);await oldPage.evaluate("(()=>{const h=ReferenceWorkspace.history;window.__v1HistoryPin={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame};})()");
  await openFile(oldPage);const after=await state(oldPage),status=await oldPage.locator('#status').innerText();
  check('OLD_EXPLICIT_REFUSAL',status.startsWith('未能完成開啟專案：')&&/容量|上限|capacity/i.test(status)&&/輔助線|參考線|guide/i.test(status),status);
  check('OLD_PROJECT_WORLD_DIRTY_UNCHANGED',same(after,before),{before,after});
  check('OLD_HISTORY_IDENTITY_UNCHANGED',await oldPage.evaluate("(()=>{const h=ReferenceWorkspace.history,b=window.__v1HistoryPin,same=(a,z)=>a.length===z.length&&a.every((x,i)=>x===z[i]);return h.frame===b.frame&&same(h.undo,b.undo)&&same(h.redo,b.redo);})()"));
  await oldPage.screenshot({path:path.join(out,'old-refusal1400.png')});fs.writeFileSync(path.join(out,'old-refusal-state.json'),JSON.stringify({before,after,status},null,2)+'\n');
  check('NO_BROWSER_ERRORS',errors.length===0,errors);
  log('PACKAGE',{file,bytes:fs.statSync(file).size,sha256:crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')});
}
main().then(()=>{process.exitCode=0;}).catch(e=>{process.exitCode=1;log('FAILURE',{message:e.message,stack:e.stack});}).finally(async()=>{
  fs.writeFileSync(path.join(out,'result.json'),JSON.stringify({schema:'v1-cold-open-diagnostic/1',started,finished:new Date().toISOString(),exit:process.exitCode,events,errors},null,2)+'\n');
  for(const b of browsers)await b.close();
  for(const s of servers){if(s.exitCode===null){s.kill('SIGINT');await new Promise(r=>s.once('exit',r));}}
});
