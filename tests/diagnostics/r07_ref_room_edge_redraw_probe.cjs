'use strict';
/*
 * 已知缺陷探針（R07 第七輪，BACKLOG「2026-12-05 R07 關閉前提醒」後續第七輪）：核對邊選單被重畫靜默改值。
 * 目前產品碼上預期紅（exit 1）；缺陷修好後應全綠。不在 CI，也不在任何 suite 登記；
 * repo 的 Playwright 獨立腳本沒有 expected-fail 機制，所以放在 tests/diagnostics，由 BACKLOG 指向。
 *
 * 條文：D53（公理層.md:1057）每列保存「表單原字串」；I65（公理層.md:1977–1978）寫入只發生於明選暫停等時機，值未變時不新增步驟。
 * 使用者沒動「核對邊」，暫停寫入的核對邊卻變了、還多一筆復原步驟，條文推不出。
 *
 * 機制（探針實查，見 BACKLOG）：同一面還不是房間時，檢查器把候選編輯區畫兩份
 * （app.js 的 RoomOutlineWorkspace.paneHTML(bid) 與 RoomCollectionWorkspace.paneHTML(bid) 內的 RoomOutlineWorkspace.paneHTML(bid,true)），
 * 兩份都有 id="refRoomEdge"。重畫時 inspectorState 依序記下兩份的值，restoreInspectorState 依 id 寫回第一份，第二份（未用、停在「邊 1」）蓋掉第一份。
 * 回存（room-collection-workspace.js snapshotActive）讀第一份；輸入事件（room-outline-workspace.js 輸入監聽）也只讀第一份。
 *
 * K1：專案草稿第一列核對邊是「邊 3」('2')。開檔 → 恢復核對第一列 → 不改頂點直接按「更新候選頂點」→ 明選暫停。
 *     期望：每份核對邊選單仍顯示 '2'；專案草稿仍是 '2'；不新增復原步驟、不標未保存。
 * K2：同一開檔 → 恢復核對第一列 → 只在最後一份（「同頁候選核對」底下）核對邊選單選「邊 4」('3') → 明選暫停。
 *     期望：專案草稿是 '3'，新增一筆復原步驟。
 *     （缺陷修好時若只剩一份選單，最後一份就是唯一那份，期望不變。）
 *
 * 用法：GEOMETRY_TEST_URL=http://localhost:<私有埠>/ node tests/diagnostics/r07_ref_room_edge_redraw_probe.cjs
 * 服務要在私有 mount namespace 起（見 AGENTS.md、tests/binaries.py 的 /tmp/geometry-tests）。
 */
const {chromium}=require('playwright');
const URL_=process.env.GEOMETRY_TEST_URL;
if(!URL_)throw Error('GEOMETRY_TEST_URL must identify an isolated service');
const checks=[];let failed=0,fatal=0;
function check(name,actual,expected){
  const ok=JSON.stringify(actual)===JSON.stringify(expected);checks.push({name,ok});if(!ok)failed++;
  console.log((ok?'PASS ':'FAIL ')+name+(ok?'':' actual='+JSON.stringify(actual)+' expected='+JSON.stringify(expected)));
}
const cond=(p,fn,arg)=>p.waitForFunction(fn,arg,{timeout:20000});
async function lesson(p){
  for(const k of [p.getByRole('button',{name:'知道了'}),p.locator('.guidance-dismiss:visible')])
    for(let i=0;i<3;i++)if(await k.first().isVisible().catch(()=>false)){await k.first().click().catch(()=>{});await p.waitForTimeout(150);}
}
async function openPage(browser){
  const context=await browser.newContext({viewport:{width:1400,height:900},acceptDownloads:true});
  const page=await context.newPage();page.__errors=[];
  page.on('pageerror',e=>page.__errors.push(String(e)));
  page.on('dialog',d=>d.type()==='beforeunload'?d.dismiss():d.accept());
  await page.goto(URL_,{waitUntil:'networkidle'});await page.waitForTimeout(1200);await lesson(page);
  return {context,page};
}
async function menu(p,id){await p.click('#fileMenuBtn');await p.waitForTimeout(250);await p.click(id);}
async function example(p){await p.click('#fileMenuBtn');await p.waitForTimeout(200);await p.click('#exampleMenuBtn');await p.waitForTimeout(200);await p.click('#btnEx');await p.waitForTimeout(1800);}
async function save(p){
  await p.evaluate(()=>{window.__probeSaved=null;window.showSaveFilePicker=async()=>({name:'probe.gcanvas',createWritable:async()=>({
    write:async d=>{const u=new Uint8Array(d instanceof Blob?await d.arrayBuffer():d instanceof ArrayBuffer?d:d.buffer);let s='';for(const x of u)s+=String.fromCharCode(x);window.__probeSaved=btoa(s);},close:async()=>{}})});});
  await menu(p,'#btnSaveProject');await cond(p,()=>!!window.__probeSaved&&!ReferenceWorkspace.context().dirty);
  return Buffer.from(await p.evaluate(()=>window.__probeSaved),'base64');
}
async function openFile(p,bytes){
  await p.evaluate(()=>{for(const k of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,k,{configurable:true,writable:true,value:undefined});});
  await p.click('#fileMenuBtn');await p.waitForTimeout(250);
  const [fc]=await Promise.all([p.waitForEvent('filechooser',{timeout:20000}),p.click('#btnOpenProject')]);
  await fc.setFiles({name:'probe.gcanvas',mimeType:'application/zip',buffer:bytes});await p.waitForTimeout(3000);await lesson(p);
}
async function enterFace(p){
  await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(300);
  await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter');await p.waitForTimeout(1500);await lesson(p);
  await p.click('[data-fi-tab="underlay"]');await p.waitForTimeout(700);
}
async function leaveFace(p){await p.locator('button:visible',{hasText:'物件畫布'}).first().click();await p.waitForTimeout(800);}
async function underlay(p){
  const png=await p.evaluate(async()=>{const c=new OffscreenCanvas(320,200),g=c.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,320,200);
    g.strokeStyle='#000';g.lineWidth=3;g.strokeRect(30,30,110,130);g.strokeRect(180,30,110,130);
    const u=new Uint8Array(await (await c.convertToBlob({type:'image/png'})).arrayBuffer());let s='';for(const x of u)s+=String.fromCharCode(x);return btoa(s);});
  await p.evaluate(()=>{for(const k of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,k,{configurable:true,writable:true,value:undefined});});
  const [fc]=await Promise.all([p.waitForEvent('filechooser',{timeout:15000}),p.click('#refImport')]);
  await fc.setFiles({name:'two-room.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')});await p.waitForTimeout(1500);
  await p.click('#refApply');await p.waitForTimeout(1500);
}
async function clickImgPx(p,x,y){
  const pt=await p.evaluate(([x,y])=>{const q=feUlImgToMm(ReferenceWorkspace.active(1),x,y),r=document.getElementById('faceEditorSvg').getBoundingClientRect();
    return {x:r.left+fe.panX+q[0]*fe.zoom,y:r.top+fe.panY+q[1]*fe.zoom};},[x,y]);
  await p.mouse.click(pt.x,pt.y);await p.waitForTimeout(150);
}
async function calibrate(p){
  await p.click('#ulCalibStart');await p.waitForTimeout(300);await clickImgPx(p,30,30);await clickImgPx(p,290,30);
  await p.fill('#ulCalibDist','2600');await p.click('#ulCalibApply');await p.waitForTimeout(1000);
}
async function candidates(p){
  await p.selectOption('#roomNewMethod','candidates');await p.waitForTimeout(400);await p.click('#roomNew');
  await cond(p,()=>document.querySelectorAll('[data-room-candidate]').length>=2);
}
const snap=p=>p.evaluate(()=>{const s=RoomCollectionWorkspace.candidateSnapshot();return {active:s?.active??null,parked:!!s?.parked};});
async function selectRow(p,i){
  await p.locator(`[data-room-candidate="${i}"]`).click();
  await cond(p,i=>RoomCollectionWorkspace.candidateSnapshot()?.active===i&&!!document.getElementById('refRoomCancel'),i);
}
async function park(p){
  await p.click('#roomCandidatesPark');
  await cond(p,()=>{const s=RoomCollectionWorkspace.candidateSnapshot();return !!s?.parked&&s.active===null;});
}
async function openDetails(locator){const d=locator.locator('xpath=ancestor::details[1]');if(!await d.evaluate(x=>x.open))await d.locator(':scope > summary').click();}
const edges=p=>p.evaluate(()=>[...document.querySelectorAll('#refRoomEdge')].map(e=>e.value));
const storedEdge=p=>p.evaluate(()=>ReferenceWorkspace.readFeatureAttachment('room-candidates')?.rows?.[0]?.rawInputs?.refRoomEdge??null);
const project=p=>p.evaluate(()=>({dirty:!!ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length}));

async function scenario(browser,name,fn){
  let context=null,page=null;
  try{({context,page}=await openPage(browser));await fn(page);}
  catch(e){fatal++;failed++;console.log('FAIL '+name+' 例外（本情境中止）'+String(e.stack||e).split('\n').slice(0,3).join(' | '));}
  finally{if(page)check(name+' 頁面錯誤',page.__errors,[]);await context?.close().catch(()=>{});}
}
(async()=>{
  const browser=await chromium.launch();let fixture=null;
  try{
    // 前置：第一列核對邊選「邊 3」('2')，明選暫停寫入專案，再保存。
    await scenario(browser,'前置',async page=>{
      await example(page);await enterFace(page);await underlay(page);await calibrate(page);await candidates(page);
      await selectRow(page,0);const e=page.locator('#refRoomEdge').first();await openDetails(e);await e.selectOption('2');
      await cond(page,()=>RoomOutlineWorkspace.snapshot()?.rawInputs?.refRoomEdge==='2');
      await park(page);check('前置：專案草稿第一列核對邊是 2',await storedEdge(page),'2');
      await leaveFace(page);fixture=await save(page);
    });
    if(!fixture)throw Error('前置專案未產生');
    await scenario(browser,'K1',async page=>{
      await openFile(page,fixture);await enterFace(page);
      check('K1 前提：開檔後專案草稿核對邊是 2、未保存為否',{edge:await storedEdge(page),dirty:(await project(page)).dirty},{edge:'2',dirty:false});
      await selectRow(page,0);
      check('K1 前提：恢復核對時第一份核對邊選單顯示 2',(await edges(page))[0],'2');
      const before=await project(page),vertices=page.locator('#refRoomVertices').first();await openDetails(vertices);
      const text=await vertices.inputValue(),rev=await page.evaluate(()=>RoomOutlineWorkspace.snapshot().revision);
      await page.locator('#refRoomApplyVertices').first().click();
      // 等編輯器接受這次修正（修訂號加一）且面板已重畫出同樣的頂點文字。
      await cond(page,([t,r])=>RoomOutlineWorkspace.snapshot()?.revision===r+1&&document.getElementById('refRoomVertices')?.value===t,[text,rev]);
      check('K1 不改頂點按「更新候選頂點」後，每份核對邊選單仍顯示 2',(await edges(page)).every(v=>v==='2'),true);
      await park(page);
      check('K1 明選暫停：專案草稿核對邊仍是 2（使用者沒改核對邊）',await storedEdge(page),'2');
      check('K1 明選暫停：值未變，不新增復原步驟、不標未保存',await project(page),before);
    });
    await scenario(browser,'K2',async page=>{
      await openFile(page,fixture);await enterFace(page);await selectRow(page,0);
      const before=await project(page),e=page.locator('#refRoomEdge').last();await openDetails(e);
      check('K2 前提：最後一份核對邊選單看得到',await e.isVisible(),true);
      await e.selectOption('3');await page.waitForTimeout(300);
      await park(page);
      check('K2 在最後一份選單選「邊 4」再明選暫停：專案草稿核對邊是 3',await storedEdge(page),'3');
      check('K2 值改了：新增一筆復原步驟',(await project(page)).undo-before.undo,1);
    });
  }catch(e){fatal++;failed++;console.log('FAIL fatal '+(e.stack||e));}
  finally{await browser.close();}
  const summary={passed:checks.filter(c=>c.ok).length,failed,fatal,total:checks.length};
  console.log(JSON.stringify(summary));
  if(failed)console.log('KNOWN-DEFECT：見 BACKLOG R07 後續第七輪；修好前預期紅。');
  process.exitCode=failed?1:0;
})();
