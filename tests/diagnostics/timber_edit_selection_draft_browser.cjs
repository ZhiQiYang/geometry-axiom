/* 角材編修表單：換選另一支角材後，表單只反映新選取的那一支（公理層 D56）。
 * 作者診斷，尚未接進 CI 的 browser 矩陣；1400 x 1000 與 390 x 844 各跑一次。
 * 真 App＋自有的原生橋接與服務＋Chromium。場景用原生指令明確建立；
 * 選取角材、輸入、按「套用變更／預覽變更／確認套用／復原」都用真的滑鼠與鍵盤。
 * 只有兩處直接呼叫頁面函式，並各自標明：同一目標的普通重畫（renderFaceInspector）、
 * 以及模擬「選取已換但表單沒重畫」的過期畫面（S7）。
 * 用法：GEOMETRY_BRIDGE=/absolute/current/bridge node tests/diagnostics/timber_edit_selection_draft_browser.cjs --out DIR
 * 需要 Playwright Chromium；GEOMETRY_CHROME 可指定已安裝的執行檔。
 */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,spawnSync}=require('node:child_process');
const {chromium}=require('playwright');
const ROOT=path.resolve(__dirname,'../..');
const outAt=process.argv.indexOf('--out'),OUT=path.resolve(outAt>=0?process.argv[outAt+1]:path.join(os.tmpdir(),'timber-edit-selection-draft'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const port=()=>new Promise((resolve,reject)=>{const s=net.createServer();s.once('error',reject);s.listen(0,'127.0.0.1',()=>{const n=s.address().port;s.close(()=>resolve(n));});});
const idle=page=>page.waitForFunction(()=>connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy,null,{timeout:30000});
const dump=page=>page.evaluate(async()=>{const r=await apiRequest('dump');if(!r.ok)throw Error(JSON.stringify(r));return r.text;});
const definitions=text=>text.split('\n').filter(line=>/^(timber|place) /.test(line)).sort();
const FIELDS=['A','B','Dir','Side','Role','Pri','Anchor','Selector'];
const FORM='#faceInspectorContent #tbEditForm';
/* 兩支普通角材，定義每一欄都不同（選段除外），誰的值跑到誰的表單一看就知道。 */
const TIMBERS={10:{A:'27',B:'33',Dir:'+u',Side:'+n',Role:'boundary',Pri:'1',Anchor:'at-face e0',Selector:''},
  11:{A:'20',B:'24',Dir:'-u',Side:'+n',Role:'boundary',Pri:'1',Anchor:'at-face e2',Selector:''}};
async function fixture(page){
  await page.evaluate(async()=>{
    resetSceneFocus();await setView3(false);
    for(const command of ['reset','line surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000',
      'line timber 10 27 33 role boundary','line place 10 on 1 at-face e0 +u +n',
      'line timber 11 20 24 role boundary','line place 11 on 1 at-face e2 -u +n']){
      const r=await apiRequest(command);if(!r.ok)throw Error(command+' '+JSON.stringify(r));
    }
    await renderObjects();await enterFocus('face',1);
  });
  await idle(page);
  await closeDrawers(page);
  await page.locator('[data-face-tool="select"]').click();
}
const narrow=page=>page.evaluate(()=>innerWidth<=900);
async function closeDrawers(page){
  for(const [toggle,bodyClass] of [['workspaceToggleLeft','drawer-left-open'],['workspaceToggleRight','drawer-right-open']]){
    if(await page.evaluate(c=>innerWidth<=900&&document.body.classList.contains(c),bodyClass))await page.locator('#'+toggle).click();
  }
}
/* 真滑鼠點畫布上的角材；窄版先收抽屜才點得到，再打開右欄看表單。 */
async function select(page,id){
  await closeDrawers(page);
  await page.locator('.face-timber[data-face-hit="t:'+id+'"]').click();
  await page.waitForFunction(id=>fe.sel?.kind==='timber'&&fe.sel.id===id&&fe.timberSelection.size===1,id);
  await showForm(page);
}
/* 右欄「構件」分頁的「角材」段；用真的分頁按鈕切過去。 */
async function showForm(page){
  if(await narrow(page)&&!(await page.evaluate(()=>document.body.classList.contains('drawer-right-open'))))await page.locator('#workspaceToggleRight').click();
  for(const tab of ['#faceInspectorTabs [data-fi-tab="components"]','#faceInspectorContent [data-component-tab="timber"]']){
    if(await page.locator(FORM).isVisible().catch(()=>false))break;
    await page.locator(tab).click();
  }
  await page.locator(FORM).waitFor({state:'visible'});
}
const form=page=>page.evaluate(fields=>{
  const pane=document.getElementById('faceInspectorContent');
  return {title:pane.querySelector('#tbSelected .ib-title')?.textContent??null,
    values:Object.fromEntries(fields.map(key=>[key,pane.querySelector('#tbEdit'+key)?.value??null]))};
},FIELDS);
async function type(page,key,text){
  const input=page.locator(FORM+' #tbEdit'+key);
  await input.click({clickCount:3});await page.keyboard.type(text);
  assert.equal(await input.inputValue(),text,'TBEDIT_BROWSER_TYPED_'+key);
}
function watch(page){
  const sent=[];
  page.on('request',request=>{if(request.method()!=='POST')return;
    const url=new URL(request.url()),body=request.postData()||'';
    if(url.pathname==='/api'){try{sent.push('api '+JSON.parse(body).cmd);}catch(_){sent.push('api ?');}}
    else sent.push(url.pathname+' '+body);});
  return sent;
}
const writes=sent=>sent.filter(item=>/^api line (delete|timber|place|history-begin)\b/.test(item)||/^api timber-edit-confirm /.test(item));
const toasts=page=>page.evaluate(()=>[...document.querySelectorAll('#toastRegion .toast')].map(node=>node.textContent));
async function redraw(page){ // 直接呼叫：同一目標的普通重畫
  await page.evaluate(()=>new Promise(done=>setTimeout(()=>{renderFaceInspector();setTimeout(done,80);},0)));
}
async function scenario(page,tag){
  const sent=watch(page),checks=[];
  const pass=name=>checks.push(name);
  const before=await dump(page);
  // S1 選 10、打 98 不套用；同一目標重畫時輸入要留著。
  await select(page,10);
  assert.deepEqual((await form(page)).values,TIMBERS[10],'TBEDIT_BROWSER_FORM_SHOWS_SELECTED_10');
  await type(page,'A','98');await redraw(page);
  assert.equal((await form(page)).values.A,'98','TBEDIT_BROWSER_SAME_TARGET_REDRAW_KEEPS_INPUT');pass('same-target redraw keeps input');
  // S2 真滑鼠改選 11：表單每一欄都是 11 自己的定義。
  await select(page,11);
  const switched=await form(page);
  assert.match(switched.title,/角材 11$/,'TBEDIT_BROWSER_TITLE_11');
  assert.deepEqual(switched.values,TIMBERS[11],'TBEDIT_BROWSER_SWITCH_SHOWS_NEW_TIMBER_ONLY');pass('switch shows new timber only');
  // S3 在 11 打 55、按「套用變更」：進既有的批改預覽，不走刪掉重放，鎖要放掉。
  await type(page,'A','55');sent.length=0;
  await page.locator('#faceInspectorContent #tbEditApply').click();
  await page.waitForFunction(()=>!!document.querySelector('#faceInspectorContent #timberEditForm')||
    !!document.querySelector('dialog.reference-impact[open]')||document.querySelectorAll('#toastRegion .toast').length>0,null,{timeout:15000});
  assert.equal(await page.locator('dialog.reference-impact[open]').count(),0,'TBEDIT_BROWSER_APPLY_NO_DELETE_REPLACE_DIALOG');
  assert.deepEqual(sent.filter(item=>/^api line /.test(item)),[],'TBEDIT_BROWSER_APPLY_NO_LEGACY_LINES');
  await page.locator('#faceInspectorContent #timberEditConfirm').waitFor({state:'visible',timeout:15000});
  await page.waitForFunction(()=>!oc.busy&&!document.body.classList.contains('oc-busy'),null,{timeout:10000});pass('apply releases the input lock');
  const previews=sent.filter(item=>item.startsWith('/timber-edit/preview ')).map(item=>JSON.parse(item.slice(item.indexOf(' ')+1)));
  assert.equal(previews.length,1,'TBEDIT_BROWSER_ONE_PREVIEW');
  assert.equal(previews[0].operations.length,1,'TBEDIT_BROWSER_ONE_OPERATION');
  assert.equal(previews[0].operations[0].op,'update-timber-fields','TBEDIT_BROWSER_PREVIEW_OP');
  assert.equal(previews[0].operations[0].id,11,'TBEDIT_BROWSER_PREVIEW_TARGET_IS_11');
  assert.deepEqual(Object.keys(previews[0].operations[0].fields),['A'],'TBEDIT_BROWSER_PREVIEW_ONLY_TYPED_FIELD');
  assert.match(JSON.stringify(previews[0].operations[0].fields.A),/\b55\b/,'TBEDIT_BROWSER_PREVIEW_TYPED_VALUE');pass('preview carries only the typed value for 11');
  assert.equal(await dump(page),before,'TBEDIT_BROWSER_PREVIEW_DOES_NOT_WRITE');
  await page.screenshot({path:path.join(OUT,tag+'-preview.png')});
  // S4 確認：寫入的是使用者在 11 打的 55；10 沒動。
  await page.locator('#faceInspectorContent #timberEditConfirm').click();
  await page.waitForFunction(()=>fe.timbers.find(t=>t.id===11)?.A===55&&!oc.busy,null,{timeout:20000});await idle(page);
  const written=await dump(page);
  assert.deepEqual(definitions(written),definitions(before).map(line=>line==='timber 11 20 24 role boundary'?'timber 11 55 24 role boundary':line),'TBEDIT_BROWSER_WRITES_TYPED_VALUE_ON_11_ONLY');pass('confirm writes 55 on 11 only');
  // S5 回到 10：上一支沒套用的 98 已丟棄，顯示 10 的定義（實作取捨，見 BACKLOG）。
  await select(page,10);
  assert.deepEqual((await form(page)).values,TIMBERS[10],'TBEDIT_BROWSER_RETURN_SHOWS_DEFINITION');pass('returning shows the definition');
  // S6 同一支但定義變了：選 11、打 B=77 不套用、按復原（11 的 A 回 20）→ 表單顯示復原後的定義。
  await select(page,11);
  assert.deepEqual((await form(page)).values,{...TIMBERS[11],A:'55'},'TBEDIT_BROWSER_FORM_SHOWS_WRITTEN_11');
  await type(page,'B','77');
  if(await narrow(page))await closeDrawers(page);
  await page.locator('#faceUndoButton').click();
  await page.waitForFunction(()=>fe.timbers.find(t=>t.id===11)?.A===20&&!oc.busy,null,{timeout:20000});await idle(page);
  assert.equal(await dump(page),before,'TBEDIT_BROWSER_UNDO_EXACT_WORLD');
  assert.equal(await page.evaluate(()=>fe.sel?.kind==='timber'&&fe.sel.id),11,'TBEDIT_BROWSER_UNDO_KEEPS_SELECTION');
  await showForm(page);
  assert.deepEqual((await form(page)).values,TIMBERS[11],'TBEDIT_BROWSER_CHANGED_DEFINITION_SHOWS_CURRENT');pass('changed definition shows the current one');
  // S7 過期畫面（直接改選取狀態、不重畫，模擬未知的漏重畫路徑）：按套用要拒絕並說明，零指令。
  await select(page,10);
  await page.evaluate(()=>{fe.timberSelection=new Set([11]);fe.sel={kind:'timber',id:11};});
  sent.length=0;await page.evaluate(()=>document.getElementById('toastRegion').replaceChildren());
  await page.locator('#faceInspectorContent #tbEditApply').click();
  await page.waitForFunction(()=>document.querySelectorAll('#toastRegion .toast').length>0||!!document.querySelector('dialog.reference-impact[open]')||
    !!document.querySelector('#faceInspectorContent #timberEditForm'),null,{timeout:15000});
  assert.equal(await page.locator('dialog.reference-impact[open]').count(),0,'TBEDIT_BROWSER_STALE_FORM_NO_DIALOG');
  assert.equal(await page.locator('#faceInspectorContent #timberEditForm').count(),0,'TBEDIT_BROWSER_STALE_FORM_NO_CANDIDATE');
  assert.match((await toasts(page)).join('\n'),/角材 11.*沒有送出/,'TBEDIT_BROWSER_STALE_FORM_REASON');
  assert.deepEqual(writes(sent),[],'TBEDIT_BROWSER_STALE_FORM_NO_WRITE_COMMAND');
  assert.equal(await page.evaluate(()=>oc.busy),false,'TBEDIT_BROWSER_STALE_FORM_LOCK_RELEASED');
  assert.deepEqual((await form(page)).values,TIMBERS[11],'TBEDIT_BROWSER_STALE_FORM_REREAD');
  assert.equal(await dump(page),before,'TBEDIT_BROWSER_STALE_FORM_WORLD_UNCHANGED');pass('stale form is refused with a reason');
  return checks;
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
        if(p.status===0){runtime=JSON.parse(p.stdout);assert.equal(runtime.fresh,true,'TBEDIT_BROWSER_FRESH_RUNTIME');break;}
        if(service.exitCode!==null)throw Error('owned service exited '+service.exitCode);
        await delay(250);
      }
      assert.ok(runtime,'TBEDIT_BROWSER_OWNED_SERVICE_READY');
      fs.writeFileSync(path.join(dir,'runtime.json'),JSON.stringify(runtime,null,2)+'\n');
      context=await chromium.launchPersistentContext(path.join(dir,'profile'),{headless:true,viewport,deviceScaleFactor:1,executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
      const page=context.pages()[0]||await context.newPage(),errors=[];
      page.on('pageerror',e=>errors.push(String(e)));
      await page.goto(`http://127.0.0.1:${ownedPort}/`);await idle(page);await fixture(page);
      let checks;
      try{checks=await scenario(page,tag);}
      catch(error){await page.screenshot({path:path.join(OUT,tag+'-failure.png')}).catch(()=>{});throw error;}
      assert.deepEqual(errors,[],'TBEDIT_BROWSER_NO_PAGE_ERROR');
      console.log(JSON.stringify({viewport,ok:true,checks:checks.length,names:checks}));
    }catch(error){
      console.log(JSON.stringify({viewport,ok:false,error:String(error.message||error).split('\n').slice(0,12).join('\n')}));
      process.exitCode=1;
    }finally{
      if(context)await context.close();
      if(service&&service.exitCode===null){service.kill('SIGTERM');await Promise.race([new Promise(r=>service.once('exit',r)),delay(3000)]);if(service.exitCode===null)service.kill('SIGKILL');}
      if(log!==undefined)fs.closeSync(log);
    }
  }
}
main().catch(e=>{console.error(e.stack||e);process.exitCode=1;});
