'use strict';
/* R07（決策包第 7 題）關閉前提醒：有未存的底圖／校準／房間候選時，關閉分頁觸發瀏覽器原生
 * beforeunload 確認；空白專案、已保存的專案、開啟已保存且含暫停候選的專案時不觸發。
 * 獨立 Playwright 驗證，不是 CI suite；只對專用服務跑（會換掉服務上的專案）。
 *   GEOMETRY_TEST_URL=http://localhost:18877/ node tests/integration/r07_close_prompt_browser.cjs
 * 操作都走畫面控制項。保存用注入的 showSaveFilePicker 收下位元組（不代表 OS 檔案對話框）；
 * 開檔走既有 file chooser 後備路徑。底圖由頁內 canvas 自繪兩個矩形房間。
 * 關閉用 page.close({runBeforeUnload:true})：有提醒時按「取消」，頁面留下；沒提醒時頁面關閉。
 * 每個情境各開一個 context，只在最後關閉一次；某情境失敗或例外不影響其他情境，一次列出全部失敗。
 * 前置專案（範例／加底圖／加校準／加暫停候選）在一個不做關閉測試的頁面依序保存成位元組，各情境從開檔起步。
 * R07-14..18：切換專案前的 ReferenceWorkspace.mayLeave() 與關閉提醒同一判斷；直接呼叫函式，
 * window.confirm 暫時換成只記錄問句並回答「是」，看完整的提問順序（不真的離開）。
 * R07-19..20：開檔後恢復核對、不改、取消候選，候選與專案草稿逐值相同（I65，公理層.md:1977–1978）：
 * 關閉與切換都不問；再暫停不新增復原步驟、不變 dirty。
 * R07-23：對照組，改了輸入再取消照樣提醒；修訂號只在實際修正時加一。
 * R07-24..25：恢復核對、改了輸入又改回原值、取消：與專案草稿逐值相同（I65，公理層.md:1977–1978），
 * 關閉與切換都不問；再暫停不新增復原步驟、不變 dirty。修訂號回到專案那一版（D53 :1057–1058 列欄位不含修訂號＋I65 :1978）。
 * R07-26：比較對象是專案草稿、不是選取前的列：改輸入 → 選別列（本分頁回存）→ 回來改回專案草稿的值 → 取消，不問。
 * R07-27..28：同 R07-26 的路徑，改的是幾何：只改尺寸（R07-27）、只改頂點（R07-28），改回專案草稿的值、取消，
 * 切換與關閉都不問、再暫停不新增復原步驟（I65 :1977–1978）。比較漏看 dimensions／points 時會紅。不看修訂號數值。
 * R07-29：同一路徑，只改「核對邊」選取（原字串 refRoomEdge，D53 :1057 表單原字串），以選單改回。比較沿用列上舊的 refRoomEdge 時會紅。
 * R07-27..29 的步驟都等條件（編輯器載入、取消、暫停完成；多為 JS 內部狀態，只有取消鈕出現是 DOM），不用固定等待；開檔與進入面仍用共用的固定等待。
 * R07-21..22：問句回答「否」就不離開。R07-21 直接呼叫 mayLeave；R07-22 走「範例」真入口（loadScene→mayLeave）。
 */
const {chromium}=require('playwright');
const URL_=process.env.GEOMETRY_TEST_URL;
if(!URL_)throw Error('GEOMETRY_TEST_URL must identify an isolated service');
const checks=[];
let failed=0,fatal=0;
function check(name,actual,expected){
  const ok=JSON.stringify(actual)===JSON.stringify(expected);
  checks.push({name,ok,actual});if(!ok)failed++;
  console.log((ok?'PASS ':'FAIL ')+name+(ok?'':' actual='+JSON.stringify(actual)+' expected='+JSON.stringify(expected)));
}
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function openPage(browser){
  const context=await browser.newContext({viewport:{width:1400,height:900},acceptDownloads:true});
  const page=await context.newPage();
  page.__dialogs=[];page.__errors=[];
  page.on('pageerror',e=>page.__errors.push(String(e)));
  page.on('dialog',d=>{page.__dialogs.push(d.type());d.type()==='beforeunload'?d.dismiss():d.accept();});
  await page.goto(URL_,{waitUntil:'networkidle'});await page.waitForTimeout(1200);await lesson(page);
  return {context,page};
}
async function lesson(p){
  for(const k of [p.getByRole('button',{name:'知道了'}),p.locator('.guidance-dismiss:visible')])
    for(let i=0;i<3;i++)if(await k.first().isVisible().catch(()=>false)){await k.first().click().catch(()=>{});await p.waitForTimeout(150);}
}
// 嘗試關閉：回傳是否出現 beforeunload。出現時已按取消，頁面仍在。
async function closePrompts(page){
  const before=page.__dialogs.length;
  await page.close({runBeforeUnload:true});
  for(let i=0;i<20&&!page.isClosed()&&page.__dialogs.length===before;i++)await pause(100);
  const prompted=page.__dialogs.slice(before).includes('beforeunload');
  if(prompted)await page.waitForTimeout(300);
  return prompted;
}
const CANDIDATE_ASK='房間候選有尚未寫入專案的變更，或本分頁另有未完成的草稿，離開後無法恢復。要離開嗎？';
const DIRTY_ASK='目前專案有尚未保存的變更。要離開目前專案嗎？';
const leaveAsks=(p,answer=true)=>p.evaluate(answer=>{const old=window.confirm,asked=[];window.confirm=q=>{asked.push(q);return answer;};
  try{return {allowed:ReferenceWorkspace.mayLeave(),asked};}finally{window.confirm=old;}},answer);
const state=p=>p.evaluate(()=>({dirty:!!ReferenceWorkspace.context().dirty,mmPerPx:ReferenceWorkspace.active(1)?.mmPerPx??null,
  candidates:document.querySelectorAll('[data-room-candidate]').length}));
async function menu(p,id){await p.click('#fileMenuBtn');await p.waitForTimeout(250);await p.click(id);}
async function example(p){await p.click('#fileMenuBtn');await p.waitForTimeout(200);await p.click('#exampleMenuBtn');await p.waitForTimeout(200);await p.click('#btnEx');await p.waitForTimeout(1800);}
async function save(p){
  await p.evaluate(()=>{window.__r07Saved=null;window.showSaveFilePicker=async()=>({name:'r07.gcanvas',createWritable:async()=>({
    write:async d=>{const u=new Uint8Array(d instanceof Blob?await d.arrayBuffer():d instanceof ArrayBuffer?d:d.buffer);let s='';for(const x of u)s+=String.fromCharCode(x);window.__r07Saved=btoa(s);},close:async()=>{}})});});
  await menu(p,'#btnSaveProject');await p.waitForFunction(()=>!!window.__r07Saved&&!ReferenceWorkspace.context().dirty,null,{timeout:20000});
  return Buffer.from(await p.evaluate(()=>window.__r07Saved),'base64');
}
async function openFile(p,bytes){
  await p.evaluate(()=>{for(const k of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,k,{configurable:true,writable:true,value:undefined});});
  await p.click('#fileMenuBtn');await p.waitForTimeout(250);
  const [fc]=await Promise.all([p.waitForEvent('filechooser',{timeout:20000}),p.click('#btnOpenProject')]);
  await fc.setFiles({name:'r07.gcanvas',mimeType:'application/zip',buffer:bytes});await p.waitForTimeout(3000);await lesson(p);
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
async function candidates(p){await p.selectOption('#roomNewMethod','candidates');await p.waitForTimeout(400);await p.click('#roomNew');await p.waitForTimeout(3500);}
async function park(p){await p.click('#roomCandidatesPark');await p.waitForTimeout(1500);}

async function scenario(browser,name,fn){
  let context=null,page=null;
  try{({context,page}=await openPage(browser));await fn(page);}
  catch(e){fatal++;failed++;console.log('FAIL '+name+' 例外（本情境中止，其他情境照跑）'+String(e.stack||e).split('\n').slice(0,3).join(' | '));}
  finally{if(page)check(name+' 頁面錯誤',page.__errors,[]);await context?.close().catch(()=>{});}
}
const need=(fx,key)=>{if(!fx[key])throw Error('前置專案 '+key+' 未產生');return fx[key];};

(async()=>{
  const browser=await chromium.launch();
  const fx={};
  try{
    // 前置：依序保存四份專案位元組；本頁不做關閉測試。
    await scenario(browser,'R07-0 前置專案',async page=>{
      await example(page);fx.example=await save(page);
      await enterFace(page);await underlay(page);fx.underlay=await save(page);
      await calibrate(page);fx.calib=await save(page);
      await candidates(page);await park(page);await leaveFace(page);fx.parked=await save(page);
    });
    // 1. 空白：不提醒
    await scenario(browser,'R07-1',async page=>{
      check('R07-1 空白頁：專案未變更（dirty 為否）',(await state(page)).dirty,false);
      check('R07-1 空白頁關閉不提醒',await closePrompts(page),false);});
    // 2–6. 從前一段已存的專案開檔，只留這一段未存
    await scenario(browser,'R07-2',async page=>{
      await openFile(page,need(fx,'example'));await enterFace(page);await underlay(page);
      check('R07-2 未存底圖 dirty',(await state(page)).dirty,true);
      check('R07-2 未存底圖關閉提醒',await closePrompts(page),true);});
    await scenario(browser,'R07-3',async page=>{
      await openFile(page,need(fx,'underlay'));await enterFace(page);await calibrate(page);
      check('R07-3 未存校準 mmPerPx',(await state(page)).mmPerPx,10);
      check('R07-3 未存校準關閉提醒',await closePrompts(page),true);});
    await scenario(browser,'R07-4',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);
      check('R07-4 未暫停候選列數',(await state(page)).candidates>0,true);
      check('R07-4 未暫停候選關閉提醒',await closePrompts(page),true);});
    await scenario(browser,'R07-5',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await park(page);
      check('R07-5 暫停未存 dirty',(await state(page)).dirty,true);
      check('R07-5 暫停未存關閉提醒',await closePrompts(page),true);});
    await scenario(browser,'R07-6',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await park(page);
      await leaveFace(page);await save(page);
      check('R07-6 已保存：專案未變更（dirty 為否）',(await state(page)).dirty,false);
      check('R07-6 已保存（含暫停候選）關閉不提醒',await closePrompts(page),false);});
    // 12–13. 未暫停候選由保存前同步寫入專案（I65）並存檔：不提醒；存檔後又在本分頁排除一列：要提醒
    await scenario(browser,'R07-12',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await save(page);
      const s=await state(page);
      check('R07-12 未暫停候選存檔後：專案未變更（dirty 為否）、有列',{dirty:s.dirty,rows:s.candidates>0},{dirty:false,rows:true});
      check('R07-12 未暫停候選已存檔關閉不提醒',await closePrompts(page),false);});
    await scenario(browser,'R07-13',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await save(page);
      await page.locator('[data-room-exclude]').first().click();await page.waitForTimeout(500);
      check('R07-13 存檔後排除列（未寫入專案）：專案未變更（dirty 為否）',(await state(page)).dirty,false);
      check('R07-13 未暫停、存檔後排除列關閉提醒',await closePrompts(page),true);});
    // 7. 新分頁開啟已保存專案：候選恢復、不提醒
    await scenario(browser,'R07-7',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      const s=await state(page);
      check('R07-7 開檔後：專案未變更（dirty 為否）',s.dirty,false);check('R07-7 開檔恢復候選',s.candidates>0,true);
      check('R07-7 開檔未改關閉不提醒',await closePrompts(page),false);});
    // 8. 開檔後在暫停狀態排除一列（只在本分頁）：要提醒
    await scenario(browser,'R07-8',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-exclude]').first().click();await page.waitForTimeout(500);
      check('R07-8 排除列後（未寫入專案）：專案未變更（dirty 為否）',(await state(page)).dirty,false);
      check('R07-8 排除列未寫入專案關閉提醒',await closePrompts(page),true);});
    // 9–10. 候選與專案相同，但本分頁另有只在記憶體的草稿：要提醒（main 由候選順帶攔下，不可失去）。
    // R07-9 即驗證回報的場景 M（人工房間草稿）。
    await scenario(browser,'R07-9',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.selectOption('#roomNewMethod','manual');await page.waitForTimeout(400);await page.click('#roomNew');await page.waitForTimeout(2000);
      const w=await page.evaluate(()=>({work:RoomCollectionWorkspace.hasWork,dirty:!!ReferenceWorkspace.context().dirty}));
      check('R07-9 人工房間草稿進行中、專案未變更（dirty 為否）',w,{work:true,dirty:false});
      check('R07-9 人工房間草稿加已存暫停候選關閉提醒',await closePrompts(page),true);});
    await scenario(browser,'R07-10',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.click('#ulCalibStart');await page.waitForTimeout(300);await clickImgPx(page,30,30);
      const w=await page.evaluate(()=>({pts:fe.ulCalib?.pts?.length??0,dirty:!!ReferenceWorkspace.context().dirty}));
      check('R07-10 校準草稿已取一點、專案未變更（dirty 為否）',w,{pts:1,dirty:false});
      check('R07-10 校準草稿加已存暫停候選關閉提醒',await closePrompts(page),true);});
    // 11. 開檔後按候選列恢復核對（編輯器在用）：要提醒。驗證回報的場景 V。
    await scenario(browser,'R07-11',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-candidate]').first().click();await page.waitForTimeout(1500);
      check('R07-11 恢復核對後：專案未變更（dirty 為否）',(await state(page)).dirty,false);
      check('R07-11 恢復核對關閉提醒',await closePrompts(page),true);});
    // 14–18. 切換專案（mayLeave）：已寫入專案的候選不問候選問句；只在本分頁的候選或其他草稿才問（決策包第 7 題、I65）。
    await scenario(browser,'R07-14',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      check('R07-14 開啟已存暫停候選，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});});
    await scenario(browser,'R07-15',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await save(page);
      check('R07-15 未暫停候選已存檔，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});});
    await scenario(browser,'R07-16',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-exclude]').first().click();await page.waitForTimeout(500);
      check('R07-16 排除列未寫入專案，切換專案問候選',await leaveAsks(page),{allowed:true,asked:[CANDIDATE_ASK]});});
    await scenario(browser,'R07-17',async page=>{
      await openFile(page,need(fx,'calib'));await enterFace(page);await candidates(page);await park(page);
      check('R07-17 暫停未存，切換專案只問未保存',await leaveAsks(page),{allowed:true,asked:[DIRTY_ASK]});});
    await scenario(browser,'R07-18',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.click('#ulCalibStart');await page.waitForTimeout(300);await clickImgPx(page,30,30);
      check('R07-18 校準草稿加已存暫停候選，切換專案問候選',await leaveAsks(page),{allowed:true,asked:[CANDIDATE_ASK]});});
    // 19–20. 開檔後按候選列恢復核對、不改任何值、取消候選：與專案草稿逐值相同，已寫入專案（I65 :1977）。
    // 舊碼在載入編輯器時就把列的 draftRevision 加一，取消時回存，造成誤報，且再暫停會多一筆復原步驟（違反 :1978 值未變時不新增步驟）。
    const resumeAndCancel=async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-candidate]').first().click();await page.waitForTimeout(1500);
      await page.click('#refRoomCancel');await page.waitForTimeout(1200);
    };
    await scenario(browser,'R07-19',async page=>{
      await resumeAndCancel(page);
      const s=await page.evaluate(()=>({active:RoomCollectionWorkspace.candidateSnapshot()?.active??null,work:RoomCollectionWorkspace.hasWork,dirty:!!ReferenceWorkspace.context().dirty}));
      check('R07-19 恢復核對後取消：編輯器已釋放、專案未變更（dirty 為否）',s,{active:null,work:false,dirty:false});
      check('R07-19 恢復核對、未改、取消，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});
      check('R07-19 恢復核對、未改、取消，關閉不提醒',await closePrompts(page),false);});
    await scenario(browser,'R07-20',async page=>{
      await resumeAndCancel(page);
      const undo=await page.evaluate(()=>ReferenceWorkspace.history.undo.length);
      await park(page);
      const s=await page.evaluate(()=>({parked:!!RoomCollectionWorkspace.candidateSnapshot()?.parked,dirty:!!ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length}));
      check('R07-20 恢復核對、未改、取消後再暫停：不新增復原步驟、不變 dirty',s,{parked:true,dirty:false,undo});});
    // 23. 對照：恢復核對後改了輸入再取消，修正只在本分頁：照樣提醒（修訂號只在實際修正時加一，不可少問）。
    const rowRevision=p=>p.evaluate(()=>RoomCollectionWorkspace.candidateSnapshot()?.candidates?.[0]?.revision??null);
    const typeLength=(p,value)=>p.evaluate(value=>{const el=document.getElementById('refRoomLength');el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));},value);
    await scenario(browser,'R07-23',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      const revision=await rowRevision(page);
      await page.locator('[data-room-candidate]').first().click();await page.waitForTimeout(1500);
      await typeLength(page,'1234');
      await page.click('#refRoomCancel');await page.waitForTimeout(1200);
      check('R07-23 恢復核對、改輸入一次、取消：列的修訂號加一',{before:Number.isInteger(revision),delta:(await rowRevision(page))-revision},{before:true,delta:1});
      check('R07-23 恢復核對、改輸入、取消，切換專案問候選',await leaveAsks(page),{allowed:true,asked:[CANDIDATE_ASK]});
      check('R07-23 恢復核對、改輸入、取消，關閉提醒',await closePrompts(page),true);});
    // 24–25. 恢復核對、改了輸入又改回原值、取消：列值與專案草稿逐值相同（I65 :1977–1978），
    // 修訂號跟著回到專案草稿那一版（D53 :1057–1058：列欄位不含修訂號；I65 :1978：值未變時不新增步驟）。舊碼中途兩次修正把修訂號加二，造成誤報，再暫停也多一筆復原步驟。
    const editRevertCancel=async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      const revision=await rowRevision(page);
      await page.locator('[data-room-candidate]').first().click();await page.waitForTimeout(1500);
      const original=await page.evaluate(()=>document.getElementById('refRoomLength').value);
      await typeLength(page,original+'1234');await typeLength(page,original);
      await page.click('#refRoomCancel');await page.waitForTimeout(1200);
      return revision;
    };
    await scenario(browser,'R07-24',async page=>{
      const revision=await editRevertCancel(page);
      const s=await page.evaluate(()=>({active:RoomCollectionWorkspace.candidateSnapshot()?.active??null,work:RoomCollectionWorkspace.hasWork,dirty:!!ReferenceWorkspace.context().dirty}));
      check('R07-24 改值又改回、取消：編輯器已釋放、專案未變更（dirty 為否）',s,{active:null,work:false,dirty:false});
      check('R07-24 改值又改回、取消：修訂號回到專案草稿那一版',await rowRevision(page),revision);
      check('R07-24 改值又改回、取消，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});
      check('R07-24 改值又改回、取消，關閉不提醒',await closePrompts(page),false);});
    await scenario(browser,'R07-25',async page=>{
      await editRevertCancel(page);
      const undo=await page.evaluate(()=>ReferenceWorkspace.history.undo.length);
      await park(page);
      const s=await page.evaluate(()=>({parked:!!RoomCollectionWorkspace.candidateSnapshot()?.parked,dirty:!!ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length}));
      check('R07-25 改值又改回、取消後再暫停：不新增復原步驟、不變 dirty',s,{parked:true,dirty:false,undo});});
    // 26. 比較對象是專案草稿、不是選取前的列（D53 :1057–1058＋I65 :1978）：恢復核對第一列、改輸入、
    // 選第二列（第一列在本分頁回存改過的值，不寫入專案）、回第一列改回專案草稿裡的值、取消：
    // 列值與專案草稿逐值相同，修訂號回到專案那一版，關閉與切換都不問。若改成比選取前的列（此時是改過的值）會紅。
    await scenario(browser,'R07-26',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      const revision=await rowRevision(page);
      check('R07-26 前提：至少兩列候選',(await state(page)).candidates>=2,true);
      await page.locator('[data-room-candidate="0"]').click();await page.waitForTimeout(1500);
      const original=await page.evaluate(()=>document.getElementById('refRoomLength').value);
      await typeLength(page,original+'1234');
      await page.locator('[data-room-candidate="1"]').click();await page.waitForTimeout(1500);
      const saved=await page.evaluate(()=>{const s=RoomCollectionWorkspace.candidateSnapshot();return {active:s?.active??null,length:s?.candidates?.[0]?.rawInputs?.refRoomLength??null,revision:s?.candidates?.[0]?.revision??null};});
      check('R07-26 選第二列後：第一列在本分頁回存改過的值、修訂號加一',{active:saved.active,length:saved.length,delta:saved.revision-revision},{active:1,length:original+'1234',delta:1});
      await page.locator('[data-room-candidate="0"]').click();await page.waitForTimeout(1500);
      await typeLength(page,original);
      await page.click('#refRoomCancel');await page.waitForTimeout(1200);
      const s=await page.evaluate(()=>({active:RoomCollectionWorkspace.candidateSnapshot()?.active??null,work:RoomCollectionWorkspace.hasWork,dirty:!!ReferenceWorkspace.context().dirty}));
      check('R07-26 改回專案草稿的值、取消：編輯器已釋放、專案未變更（dirty 為否）',s,{active:null,work:false,dirty:false});
      check('R07-26 改回專案草稿的值、取消：修訂號回到專案草稿那一版',await rowRevision(page),revision);
      check('R07-26 改回專案草稿的值、取消，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});
      check('R07-26 改回專案草稿的值、取消，關閉不提醒',await closePrompts(page),false);});
    // 27–28. 與 R07-26 同一路徑，但改的是幾何（尺寸、頂點），不是單一原字串。I65（公理層.md:1977–1978）：
    // 寫入只發生於明選暫停等時機、值未變時不新增步驟。真 App 的幾何修正會同步改 refRoomVertices 原字串，
    // 比較時只看原字串、漏看 dimensions 或 points 的錯，R07-24..26 都抓不到（驗證者突變 m9／m10）。
    // 恢復核對第一列、改幾何、選第二列（本分頁回存）、回第一列以「更新候選頂點」改回專案草稿的頂點、取消：
    // 列值與專案草稿逐值相同，切換與關閉都不問；再暫停不新增復原步驟、不變 dirty。
    // 斷言提問、復原步驟數、dirty，以及第一列的頂點、尺寸、原字串（前提與改回後）；不看修訂號數值（修訂號是否屬於草稿值待決，BACKLOG R07 後續第四輪）。
    const rowValues=p=>p.evaluate(()=>{const r=RoomCollectionWorkspace.candidateSnapshot()?.candidates?.[0];
      return r?structuredClone({points:r.points,dimensions:r.dimensions,rawInputs:r.rawInputs}):null;});
    // 等條件，不用固定等待：逾時即例外，本情境中止並記一筆失敗。
    const until=(p,fn,arg)=>p.waitForFunction(fn,arg,{timeout:20000});
    const editor=p=>p.evaluate(()=>{const v=RoomOutlineWorkspace.snapshot();return v?structuredClone({points:v.points,dimensions:v.dimensions,rawInputs:v.rawInputs}):null;});
    // 選候選列：等該列進入核對、編輯器載入的是這一列、取消鈕已出現。
    const selectRow=async(p,i)=>{await p.locator(`[data-room-candidate="${i}"]`).click();
      await until(p,i=>{const s=RoomCollectionWorkspace.candidateSnapshot(),v=RoomOutlineWorkspace.snapshot();
        return s?.active===i&&v?.candidateId===s.candidates[i].id&&!!document.getElementById('refRoomCancel');},i);};
    // 取消候選：等編輯器釋放。
    const cancelRow=async p=>{await p.click('#refRoomCancel');
      await until(p,()=>RoomCollectionWorkspace.candidateSnapshot()?.active===null&&!RoomCollectionWorkspace.hasWork);};
    // 暫停：等暫停完成（parkCandidates 最後才設 parked）。
    const parkDone=async p=>{await p.click('#roomCandidatesPark');
      await until(p,()=>{const s=RoomCollectionWorkspace.candidateSnapshot();return !!s?.parked&&s.active===null;});};
    const openDetails=async control=>{const d=control.locator('xpath=ancestor::details[1]');if(!await d.evaluate(e=>e.open))await d.locator('summary').click();};
    const applyVertices=async(p,text)=>{
      // 檢查器裡有兩份同 id 的候選控制項（輪廓候選區與同頁候選區）；事件只綁在文件順序第一份（bindPane 的 querySelector），
      // 保存前回存也讀第一份（document.getElementById），所以只操作第一份。
      const text_=p.locator('#refRoomVertices').first();await openDetails(text_);
      await text_.fill(text);await p.locator('#refRoomApplyVertices').first().click();
      // 更新候選頂點會清掉核對尺寸紀錄（editPoints 預設 dimensions=[]）：等編輯器的頂點與貼上的相同、尺寸紀錄已清。
      await until(p,text=>{const v=RoomOutlineWorkspace.snapshot();return !!v&&v.dimensions.length===0&&v.points.map(q=>q.join(',')).join('\n')===text;},text);
    };
    // 核對邊選單（「進階：指定單邊尺寸」）：只操作第一份；等編輯器的原字串 refRoomEdge 跟上。
    const pickEdge=async(p,value)=>{const e=p.locator('#refRoomEdge').first();await openDetails(e);await e.selectOption(value);
      await until(p,value=>RoomOutlineWorkspace.snapshot()?.rawInputs?.refRoomEdge===value,value);};
    const geometryRevert=async(page,name,change,changed,revert=(p,original)=>applyVertices(p,original.rawInputs.refRoomVertices))=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await until(page,()=>document.querySelectorAll('[data-room-candidate]').length>=2).catch(()=>{});
      check(name+' 前提：至少兩列候選',(await state(page)).candidates>=2,true);
      const original=await rowValues(page);
      await selectRow(page,0);
      await change(page,original);
      await selectRow(page,1);
      changed(await rowValues(page),original);
      await selectRow(page,0);
      await revert(page,original);
      await cancelRow(page);
      check(name+' 改回專案草稿的值、取消：第一列的頂點、尺寸、原字串回到原值',await rowValues(page),original);
      const s=await page.evaluate(()=>({active:RoomCollectionWorkspace.candidateSnapshot()?.active??null,work:RoomCollectionWorkspace.hasWork,dirty:!!ReferenceWorkspace.context().dirty}));
      check(name+' 改回專案草稿的值、取消：編輯器已釋放、專案未變更（dirty 為否）',s,{active:null,work:false,dirty:false});
      check(name+' 改回專案草稿的值、取消，切換專案不問',await leaveAsks(page),{allowed:true,asked:[]});
      const undo=await page.evaluate(()=>ReferenceWorkspace.history.undo.length);
      await parkDone(page);
      const p=await page.evaluate(()=>({parked:!!RoomCollectionWorkspace.candidateSnapshot()?.parked,dirty:!!ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length}));
      check(name+' 再暫停：不新增復原步驟、不變 dirty',p,{parked:true,dirty:false,undo});
      check(name+' 再暫停後關閉不提醒',await closePrompts(page),false);
    };
    // 27. 只改尺寸：邊 1 的核對尺寸填入目前長度（頂點不變，尺寸多一筆人工核對入值）。漏看 dimensions 的比較在此會紅。
    await scenario(browser,'R07-27',page=>geometryRevert(page,'R07-27',async p=>{
        const edge=p.locator('#refRoomEdgeLength0').first(),value=await edge.inputValue(),before=(await editor(p)).dimensions.length;
        await edge.fill(value);await edge.press('Enter');
        await until(p,before=>RoomOutlineWorkspace.snapshot()?.dimensions?.length===before+1,before);},
      (saved,original)=>check('R07-27 前提：選第二列後，第一列在本分頁回存的只有尺寸改了',{dimensions:saved.dimensions.length-original.dimensions.length,
        points:JSON.stringify(saved.points)===JSON.stringify(original.points),rawInputs:JSON.stringify(saved.rawInputs)===JSON.stringify(original.rawInputs)},
        {dimensions:1,points:true,rawInputs:true})));
    // 28. 只改頂點：整個外環平移 100 mm（尺寸維持沒有人工核對入值）。漏看 points 的比較在此會紅；
    // 頂點與原字串一起改、一起改回，原字串的比較遮不住 points。
    await scenario(browser,'R07-28',page=>geometryRevert(page,'R07-28',(p,original)=>
        applyVertices(p,original.points.map(([x,y])=>(x+100)+','+y).join('\n')),
      (saved,original)=>check('R07-28 前提：選第二列後，第一列在本分頁回存的頂點與原字串改了、尺寸沒改',{points:JSON.stringify(saved.points)!==JSON.stringify(original.points),
        dimensions:JSON.stringify(saved.dimensions)===JSON.stringify(original.dimensions),vertices:saved.rawInputs.refRoomVertices!==original.rawInputs.refRoomVertices},
        {points:true,dimensions:true,vertices:true})));
    // 29. 只改「核對邊」選取（原字串 refRoomEdge；D53 公理層.md:1057 每列保存表單原字串）。真 App 中它只在使用者改這個選單時變
    // （room-outline-workspace.js:240 輸入事件；回存讀畫面上的選單值）。回第一列時選單顯示本分頁回存的值，再用選單改回專案草稿的值。
    // I65（公理層.md:1977–1978）：列值與專案草稿逐值相同，切換與關閉都不問、再暫停不新增步驟。比較沿用列上舊的 refRoomEdge 時會紅（驗證者突變 m14）。
    await scenario(browser,'R07-29',page=>geometryRevert(page,'R07-29',async(p,original)=>{
        check('R07-29 前提：專案草稿的核對邊是第一邊',original.rawInputs.refRoomEdge,'0');
        await pickEdge(p,'2');},
      (saved,original)=>check('R07-29 前提：選第二列後，第一列在本分頁回存的只有核對邊改了',{edge:saved.rawInputs.refRoomEdge,
        points:JSON.stringify(saved.points)===JSON.stringify(original.points),dimensions:JSON.stringify(saved.dimensions)===JSON.stringify(original.dimensions),
        others:JSON.stringify({...saved.rawInputs,refRoomEdge:null})===JSON.stringify({...original.rawInputs,refRoomEdge:null})},
        {edge:'2',points:true,dimensions:true,others:true}),
      async(p,original)=>{
        check('R07-29 前提：回第一列時核對邊選單顯示本分頁回存的值',await p.locator('#refRoomEdge').first().inputValue(),'2');
        await pickEdge(p,original.rawInputs.refRoomEdge);}));
    // 21–22. 回答「否」：不離開，候選留在本分頁。
    await scenario(browser,'R07-21',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-exclude]').first().click();await page.waitForTimeout(500);
      check('R07-21 排除列未寫入專案，候選問句答否：不離開、不再往下問',await leaveAsks(page,false),{allowed:false,asked:[CANDIDATE_ASK]});});
    await scenario(browser,'R07-22',async page=>{
      await openFile(page,need(fx,'parked'));await enterFace(page);
      await page.locator('[data-room-exclude]').first().click();await page.waitForTimeout(500);
      await leaveFace(page);
      const before=await page.evaluate(()=>{window.__r07Context=ReferenceWorkspace.context();window.__r07Asked=[];window.confirm=q=>{window.__r07Asked.push(q);return false;};
        return (RoomCollectionWorkspace.candidateSnapshot()?.candidates||[]).map(c=>c.status);});
      await example(page);
      const after=await page.evaluate(()=>({asked:window.__r07Asked,same:window.__r07Context===ReferenceWorkspace.context(),
        rows:(RoomCollectionWorkspace.candidateSnapshot()?.candidates||[]).map(c=>c.status)}));
      check('R07-22 前提：有排除列',before.includes('excluded'),true);
      check('R07-22 從「範例」切換、候選問句答否：留在目前專案，候選不變',after,{asked:[CANDIDATE_ASK],same:true,rows:before});});
  }catch(e){failed++;fatal++;console.log('FAIL fatal '+(e.stack||e));}
  finally{await browser.close();}
  console.log(JSON.stringify({passed:checks.filter(c=>c.ok).length,failed,fatal,total:checks.length}));
  process.exitCode=failed?1:0;
})();
