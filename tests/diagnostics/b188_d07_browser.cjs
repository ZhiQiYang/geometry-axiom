'use strict';
/* #548 / 18-8 D07 author-side Chromium diagnostic. NOT run in this package;
 * not registered browser CI evidence. It creates its own service/profile at
 * 1400x1000 and 390x844. Shipping controls open the genuine frozen .gcanvas,
 * then the same tab reloads its real IndexedDB checkpoint. Playwright only
 * delays/fails native verification transport; it never assigns project data,
 * calls private import helpers, alters timeout values or replaces geometry.
 * Observe the existing notice after holding verification for exactly 2500 ms.
 * This measures truthful pending UI, NOT a faster model-loading promise.
 *
 * GEOMETRY_BRIDGE=/absolute/current/bridge node tests/diagnostics/b188_d07_browser.cjs --out /absolute/output
 * Requires playwright + Chromium (GEOMETRY_CHROME may name its executable).
 */
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,spawnSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
const at=process.argv.indexOf('--out');
const OUT=path.resolve(at<0?path.join(os.tmpdir(),'b188-d07-browser'):process.argv[at+1]);
const FIXTURE=path.join(ROOT,'tests/fixtures/q38-legacy-space-model.gcanvas');
const expected=JSON.parse(fs.readFileSync(path.join(ROOT,'tests/fixtures/q38-legacy-space-model.json'),'utf8')).model;
const rows=[];
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};};
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const freePort=()=>new Promise((resolve,reject)=>{const s=net.createServer();s.on('error',reject);s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>resolve(p));});});
fs.mkdirSync(OUT,{recursive:true});

async function service(width){
  const bridge=process.env.GEOMETRY_BRIDGE;
  assert.ok(bridge && path.isAbsolute(bridge),'D07_REQUIRE_CURRENT_BRIDGE');
  const port=await freePort(),log=fs.openSync(path.join(OUT,width+'.service.log'),'w');
  const child=spawn('python3',['-B',path.join(ROOT,'geometry-web/serve.py'),String(port)],{cwd:ROOT,
    env:{...process.env,GEOMETRY_BRIDGE:bridge,GEOMETRY_BRIDGE_EXECUTABLE:bridge,GEOMETRY_ISOLATED_SERVICE:'1',
      GEOMETRY_FEEDBACK_DIR:fs.mkdtempSync(path.join(OUT,width+'.feedback-'))},stdio:['ignore',log,log]});
  fs.closeSync(log);
  try{
    for(let i=0;i<120;i++){
      assert.equal(child.exitCode,null,'D07_SERVICE_MUST_STAY_ALIVE');
      const probe=spawnSync('python3',['-B',path.join(ROOT,'geometry-web/runtime_version.py'),'--probe',String(port)],{cwd:ROOT,encoding:'utf8'});
      if(probe.status===0){const runtime=JSON.parse(probe.stdout);assert.equal(runtime.fresh,true);return {child,url:'http://127.0.0.1:'+port+'/',runtime};}
      await delay(250);
    }
    throw new Error('D07_SERVICE_NOT_READY');
  }catch(error){child.kill();throw error;}
}
async function ready(page){
  await page.waitForFunction(()=>typeof ReferenceWorkspace!=='undefined' && typeof connection!=='undefined' &&
    connection.phase==='ready' && !ReferenceWorkspace.busy && !oc.busy,null,{timeout:30000});
}
async function click(page,selector){
  const node=page.locator(selector).first();
  if(!await node.isVisible() && await page.locator('#toggleLeft').isVisible()){
    const left=await page.evaluate(s=>!!document.querySelector(s)?.closest('.sidebar-left'),selector);
    if(left)await page.locator('#toggleLeft').click();
  }
  await node.scrollIntoViewIfNeeded();await node.click({timeout:15000});
}
async function openFile(page){
  await click(page,'#fileMenuBtn');
  const chooser=page.waitForEvent('filechooser');await click(page,'#btnOpenProject');
  await (await chooser).setFiles(FIXTURE);await ready(page);
  await page.waitForFunction(id=>ReferenceWorkspace.getSpaceModels().some(m=>m.id===id),expected.id,{timeout:30000});
  assert.deepEqual(await page.evaluate(()=>ReferenceWorkspace.getSpaceModels()),[expected],'D07_NATIVE_ARCHIVE_EXACT_MODELS');
}
async function checkpoint(page){
  await page.waitForFunction(()=>ReferenceWorkspace.getProjectInfo().recovery.state==='ready',null,{timeout:30000});
}
async function library(page){
  await click(page,'#btnSpaceModels');
  await page.locator('#smLibraryPanel').waitFor({state:'visible'});
  assert.equal(await page.locator('[data-sm-open-model]').count(),1,'D07_LIBRARY_CARD_COUNT');
  assert.doesNotMatch(await page.locator('#smLibraryList').innerText(),/還沒有建立空間|正在載入 3D 模型/,'D07_READY_LIBRARY');
  await click(page,'[data-sm-open-model]');
  await page.waitForFunction(()=>SpaceModelWorkspace.snapshot().createdId!==null,null,{timeout:15000});
  assert.equal(await page.evaluate(()=>SpaceModelWorkspace.snapshot().createdId),expected.id,'D07_UI_OPEN_SAVED_MODEL');
  await click(page,'#smClose');
}
async function coldRead(page,width,fail){
  const entered=deferred(),gate=deferred();let count=0;
  const routeHandler=async route=>{count++;entered.resolve();await gate.promise;if(fail)await route.abort('failed');else await route.continue();};
  await page.route('**/model/verify',routeHandler);
  try{
    await page.reload({waitUntil:'domcontentloaded'});
    let timer;
    try{await Promise.race([entered.promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('D07_NO_REAL_VERIFICATION_REQUEST')),30000);})]);}
    finally{clearTimeout(timer);}
    const heldAt=Date.now();await delay(2500);
    const notice=page.locator('#connectionNotice');
    assert.equal(await notice.isVisible(),true,'D07_VISIBLE_NOTICE_'+width);
    assert.match(await page.locator('#connectionTitle').innerText(),/正在載入 3D 模型/,'D07_MODEL_LOADING_TITLE_'+width);
    assert.match(await page.locator('#connectionMessage').innerText(),/正在驗證空間模型/,'D07_MODEL_LOADING_STAGE_'+width);
    assert.equal(await page.locator('#spaceModelCount').textContent(),'載入中','D07_PENDING_BADGE_'+width);
    assert.equal(await page.evaluate(()=>ReferenceWorkspace.getSpaceModels().length),0,'D07_NO_PARTIAL_ADOPTION_'+width);
    const box=await notice.boundingBox();
    assert.ok(box && box.x>=0 && box.x+box.width<=width+1 && box.y>=0,'D07_NOTICE_WITHIN_VIEWPORT_'+width);
    await page.screenshot({path:path.join(OUT,width+'.'+(fail?'failure':'success')+'.pending.png')});
    rows.push({width,case:fail?'failure':'success',heldMs:Date.now()-heldAt,verificationRequests:count,pendingVisible:true});
  }finally{gate.resolve();}
  await ready(page);await page.unroute('**/model/verify',routeHandler);
  if(fail){
    assert.equal(await page.locator('#spaceModelCount').textContent(),'未載回','D07_FAILED_BADGE_'+width);
    assert.equal(await page.evaluate(()=>ReferenceWorkspace.getSpaceModels().length),0,'D07_FAILED_NO_PARTIAL_MODELS_'+width);
    await click(page,'#btnSpaceModels');
    assert.match(await page.locator('#smLibraryList').innerText(),/3D 模型尚未載回/,'D07_FAILED_LIBRARY_'+width);
    assert.doesNotMatch(await page.locator('#smLibraryList').innerText(),/還沒有建立空間/,'D07_FAILED_NOT_EMPTY_'+width);
    await page.screenshot({path:path.join(OUT,width+'.failure.result.png')});await click(page,'#smClose');
  }else{
    assert.deepEqual(await page.evaluate(()=>ReferenceWorkspace.getSpaceModels()),[expected],'D07_RECOVERED_EXACT_SNAPSHOT_'+width);
    await library(page);await page.screenshot({path:path.join(OUT,width+'.success.result.png')});
  }
}

(async()=>{
  for(const [width,height] of [[1400,1000],[390,844]]){
    const server=await service(width);let context;
    try{
      context=await chromium.launchPersistentContext(fs.mkdtempSync(path.join(OUT,width+'.profile-')),{headless:true,
        viewport:{width,height},executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
      const page=context.pages()[0]||await context.newPage(),errors=[];
      page.on('pageerror',error=>errors.push(String(error)));page.on('dialog',dialog=>dialog.accept());
      await page.goto(server.url);await ready(page);await openFile(page);await library(page);await checkpoint(page);
      await coldRead(page,width,false);await checkpoint(page);await coldRead(page,width,true);
      // Recover through the same public file-open entry after the failed read.
      await openFile(page);await library(page);assert.deepEqual(errors,[],'D07_BROWSER_ERRORS_'+width);
      rows.push({width,height,runtime:server.runtime,completed:true});
    }finally{await context?.close();server.child.kill();}
  }
  fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify({schema:'b188-d07-browser/1',formalEvidence:false,rows},null,2)+'\n');
  console.log('D07_BROWSER_RESULT '+JSON.stringify({rows,passed:true}));
})().catch(error=>{
  fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify({schema:'b188-d07-browser/1',formalEvidence:false,rows,error:String(error)},null,2)+'\n');
  console.error(error);process.exitCode=1;
});
