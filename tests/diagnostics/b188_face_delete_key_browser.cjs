/* B188 D04 author diagnostic. Not a registered browser section or CI evidence.
 * Run at BOTH 1400 x 1000 and 390 x 844 against an owned fresh bridge/service.
 * Native fixture preparation is explicit. Selection, Delete/Backspace, impact
 * cancellation/confirmation, undo and redo use real Chromium input/controls.
 * No product handler is invoked directly for the deletion under test.
 * Usage: GEOMETRY_BRIDGE=/absolute/current/bridge node tests/diagnostics/b188_face_delete_key_browser.cjs --out DIR
 * Requires Playwright Chromium; GEOMETRY_CHROME may select an installed binary.
 */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,spawnSync}=require('node:child_process');
const {chromium}=require('playwright');
const ROOT=path.resolve(__dirname,'../..');
const outAt=process.argv.indexOf('--out'),OUT=path.resolve(outAt>=0?process.argv[outAt+1]:path.join(os.tmpdir(),'b188-face-delete'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const port=()=>new Promise((resolve,reject)=>{const s=net.createServer();s.once('error',reject);s.listen(0,'127.0.0.1',()=>{const n=s.address().port;s.close(()=>resolve(n));});});
const idle=page=>page.waitForFunction(()=>connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy,null,{timeout:30000});
const dump=page=>page.evaluate(async()=>{const r=await apiRequest('dump');if(!r.ok)throw Error(JSON.stringify(r));return r.text;});
async function fixture(page){
  // Same native preparation as shipping P43: this is ordinary timber, not a pair.
  await page.evaluate(async()=>{
    resetSceneFocus();await setView3(false);
    for(const command of ['reset','line surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000',
      'line timber 10 27 33 role boundary','line place 10 on 1 at-face e0 +u +n']){
      const r=await apiRequest(command);if(!r.ok)throw Error(JSON.stringify(r));
    }
    await renderObjects();await enterFocus('face',1);
  });
  await idle(page);
  for(const [toggle,bodyClass] of [['workspaceToggleLeft','drawer-left-open'],['workspaceToggleRight','drawer-right-open']]){
    if(await page.evaluate(c=>innerWidth<=900&&document.body.classList.contains(c),bodyClass))await page.locator('#'+toggle).click();
  }
  await page.locator('[data-face-tool="select"]').click();
}
async function select(page){
  const timber=page.locator('.face-timber[data-face-hit="t:10"]');
  await timber.click();
  await page.waitForFunction(()=>fe.sel?.kind==='timber'&&fe.sel.id===10&&fe.timberSelection.size===1);
}
async function impact(page,key,action){
  await page.keyboard.press(key);
  await page.locator('dialog.reference-impact[open]').waitFor({state:'visible'});
  await page.locator(action==='confirm'?'#impact-confirm':'.reference-impact .impact-actions button:first-child').click();
  await page.locator('dialog.reference-impact[open]').waitFor({state:'detached'});
  await idle(page);
}
async function main(){
  if(!process.env.GEOMETRY_BRIDGE)throw Error('GEOMETRY_BRIDGE must name a freshly built bridge for this tree');
  fs.mkdirSync(OUT,{recursive:true});
  for(const viewport of [{width:1400,height:1000},{width:390,height:844}]){
    const tag=String(viewport.width),ownedPort=await port(),dir=fs.mkdtempSync(path.join(OUT,tag+'-'));
    let service,context,log;
    try{
      log=fs.openSync(path.join(dir,'service.log'),'w');
      service=spawn('python3',['-B',path.join(ROOT,'geometry-web/serve.py'),String(ownedPort)],{cwd:ROOT,
        env:{...process.env,GEOMETRY_BRIDGE_EXECUTABLE:process.env.GEOMETRY_BRIDGE,GEOMETRY_ISOLATED_SERVICE:'1',GEOMETRY_FEEDBACK_DIR:path.join(dir,'feedback')},stdio:['ignore',log,log]});
      let runtime;
      for(let n=0;n<120;n++){
        const p=spawnSync('python3',[path.join(ROOT,'geometry-web/runtime_version.py'),'--probe',String(ownedPort)],{encoding:'utf8'});
        if(p.status===0){runtime=JSON.parse(p.stdout);assert.equal(runtime.fresh,true,'B188_FRESH_RUNTIME');break;}
        if(service.exitCode!==null)throw Error('owned service exited '+service.exitCode);
        await delay(250);
      }
      assert.ok(runtime,'B188_OWNED_SERVICE_READY');
      fs.writeFileSync(path.join(dir,'runtime.json'),JSON.stringify(runtime,null,2)+'\n');
      context=await chromium.launchPersistentContext(path.join(dir,'profile'),{headless:true,viewport,executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
      const page=context.pages()[0]||await context.newPage(),errors=[];
      page.on('pageerror',e=>errors.push(String(e)));
      await page.goto(`http://127.0.0.1:${ownedPort}/`);await idle(page);await fixture(page);
      const before=await dump(page);
      await select(page);await impact(page,'Delete','cancel');
      assert.equal(await dump(page),before,'B188_BROWSER_CANCEL_EXACT_WORLD');
      assert.equal(await page.evaluate(()=>fe.sel?.id),10,'B188_BROWSER_CANCEL_SELECTION');
      await select(page);await impact(page,'Delete','confirm');
      await page.waitForFunction(()=>!fe.timbers.some(t=>t.id===10)&&fe.sel===null);
      const deleted=await dump(page);assert.notEqual(deleted,before,'B188_BROWSER_DELETE_WORLD_CHANGED');
      await page.locator('#faceUndoButton').click();await page.waitForFunction(()=>fe.timbers.some(t=>t.id===10));
      assert.equal(await dump(page),before,'B188_BROWSER_UNDO_EXACT_WORLD');
      await select(page);await impact(page,'Backspace','confirm');
      await page.waitForFunction(()=>!fe.timbers.some(t=>t.id===10));
      assert.equal(await dump(page),deleted,'B188_BROWSER_BACKSPACE_SAME_WORLD');
      await page.locator('#faceUndoButton').click();await page.waitForFunction(()=>fe.timbers.some(t=>t.id===10));
      await page.locator('#faceRedoButton').click();await page.waitForFunction(()=>!fe.timbers.some(t=>t.id===10));
      assert.equal(await dump(page),deleted,'B188_BROWSER_REDO_EXACT_WORLD');
      assert.deepEqual(errors,[],'B188_BROWSER_NO_PAGE_ERROR');
      await page.screenshot({path:path.join(dir,'delete-redone.png')});
      console.log(JSON.stringify({viewport,ok:true,checks:7,dir}));
    }finally{
      if(context)await context.close();
      if(service&&service.exitCode===null){service.kill('SIGTERM');await Promise.race([new Promise(r=>service.once('exit',r)),delay(3000)]);if(service.exitCode===null)service.kill('SIGKILL');}
      if(log!==undefined)fs.closeSync(log);
    }
  }
}
main().catch(e=>{console.error(e.stack||e);process.exitCode=1;});
