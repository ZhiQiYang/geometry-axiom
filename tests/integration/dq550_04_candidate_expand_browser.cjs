'use strict';
/* DQ-550-04 B（決策佇列.md「2026-12-10 待決題目委由雲端 Claude 判斷」表第 4 項）：
 * 同一面還不是房間時，檢查器只有一份「房間輪廓候選與人工修正」（#refOutlineDetails，R07 第八輪）。
 * 閒置時可以收合；使用者在「新增方式」明選「取得同頁候選」，這一份立即展開，取得方式與門檻可見，
 * 可先調整再按「開始」。之後仍可手動收合，一般重畫保留手動選擇；選列核對沿既有方式展開。
 * 「新增方式」的選擇不分面保留；換面再回來時檢查器沒有前次開合可還原，選單已是「取得同頁候選」就展開，
 * 與明選當下一致（情境 7，獨立審查 N3）；選單是其他方式時仍收合。
 * 不新增按鈕、不新增保存欄位、不改候選內容（D53 整疊 公理層.md:1137–1144 列欄位；I65 :2114 不恢復「已核對」；行號為 LF）。
 * 條文沒有規定這一區的開合（決策佇列 DQ-550-04 原文「解讀與已定界線」），B 是委託表的呈現決定。
 *
 * 獨立 Playwright 驗證，不是 CI suite；只對專用服務跑（會換掉服務上的專案）。
 *   GEOMETRY_TEST_URL=http://localhost:18877/ node tests/integration/dq550_04_candidate_expand_browser.cjs
 * 前置專案在 1400×900 以畫面操作建立並保存；情境在兩種寬度（1400×900、390×844，deviceScaleFactor 1）各跑一輪。操作都走畫面控制項；
 * 明選與展開、收合都用 Playwright 真指標（page.click／selectOption 會先做可點檢查），
 * 另以 elementFromPoint 核對控制項中心點命中的就是它本身（真指標命中）。
 * 「冷開」＝新 context 開檔後進入面，檢查器沒有前次的開合狀態可還原。「換面再回來」＝回物件畫布、進面 3、再回面 1。
 * 「一般重畫」＝呼叫 App 既有的 renderFaceInspector()（與其他事件觸發的重畫同一路徑）。
 * 每個情境各開一個 context；某情境失敗或例外不影響其他情境，一次列出全部失敗。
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
const WIDTHS=[{tag:'1400',viewport:{width:1400,height:900}},{tag:'390',viewport:{width:390,height:844}}];
async function openPage(browser,viewport){
  const context=await browser.newContext({viewport,deviceScaleFactor:1,acceptDownloads:true});
  const page=await context.newPage();
  page.__errors=[];
  page.on('pageerror',e=>page.__errors.push(String(e)));
  page.on('dialog',d=>d.type()==='beforeunload'?d.dismiss():d.accept());
  await page.goto(URL_,{waitUntil:'networkidle'});await page.waitForTimeout(1200);await lesson(page);
  return {context,page};
}
async function lesson(p){
  for(const k of [p.getByRole('button',{name:'知道了'}),p.locator('.guidance-dismiss:visible')])
    for(let i=0;i<3;i++)if(await k.first().isVisible().catch(()=>false)){await k.first().click().catch(()=>{});await p.waitForTimeout(150);}
}
async function menu(p,id){await p.click('#fileMenuBtn');await p.waitForTimeout(250);await p.click(id);}
async function example(p){await p.click('#fileMenuBtn');await p.waitForTimeout(200);await p.click('#exampleMenuBtn');await p.waitForTimeout(200);await p.click('#btnEx');await p.waitForTimeout(1800);}
async function save(p){
  await p.evaluate(()=>{window.__dqSaved=null;window.showSaveFilePicker=async()=>({name:'dq550-04.gcanvas',createWritable:async()=>({
    write:async d=>{const u=new Uint8Array(d instanceof Blob?await d.arrayBuffer():d instanceof ArrayBuffer?d:d.buffer);let s='';for(const x of u)s+=String.fromCharCode(x);window.__dqSaved=btoa(s);},close:async()=>{}})});});
  await menu(p,'#btnSaveProject');await p.waitForFunction(()=>!!window.__dqSaved&&!ReferenceWorkspace.context().dirty,null,{timeout:20000});
  return Buffer.from(await p.evaluate(()=>window.__dqSaved),'base64');
}
async function openFile(p,bytes){
  await p.evaluate(()=>{for(const k of ['showSaveFilePicker','showOpenFilePicker'])Object.defineProperty(window,k,{configurable:true,writable:true,value:undefined});});
  await p.click('#fileMenuBtn');await p.waitForTimeout(250);
  const [fc]=await Promise.all([p.waitForEvent('filechooser',{timeout:20000}),p.click('#btnOpenProject')]);
  await fc.setFiles({name:'dq550-04.gcanvas',mimeType:'application/zip',buffer:bytes});await p.waitForTimeout(3000);await lesson(p);
}
// byKey：改用面卡「進入 ›」既有的鍵盤操作（聚焦後按 Enter）。回到物件畫布後，窄版的面卡可能排在視窗外，
// 而「F 全部顯示」縮到 0.75 以下時卡片變精簡、「進入 ›」不顯示，所以換面時走鍵盤。
async function enterFace(p,id=1,{byKey=false}={}){
  const enter=`.ocard[data-kind="boundary"][data-id="${id}"] .card-enter`;
  if(byKey){await p.focus(enter);await p.keyboard.press('Enter');}
  else{await p.click(`.ocard[data-kind="boundary"][data-id="${id}"]`);await p.waitForTimeout(300);await p.click(enter);}
  await p.waitForTimeout(1500);await lesson(p);
  // 窄版（≤680 px）檢查器在右側抽屜，先用既有的切換鈕打開（同 tests/room_multi_candidate_browser.js 的 panel()）。
  if(await p.evaluate(()=>innerWidth<=680&&!document.body.classList.contains('drawer-right-open'))){await p.click('#workspaceToggleRight');await p.waitForTimeout(500);}
  await p.click('#faceInspectorTabs [data-fi-tab="underlay"]');await p.waitForTimeout(700);
}
// 回物件畫布：窄版先收起右側抽屜，再按面工作區既有的「返回物件畫布」。
async function leaveFace(p){
  if(await p.evaluate(()=>document.body.classList.contains('drawer-right-open'))){await p.click('#workspaceToggleRight');await p.waitForTimeout(500);}
  await p.click('#workspaceBackButton');await p.waitForTimeout(1000);
}
// 換到另一面再回到面 1（兩面專案的面 3 沒有底圖）。回到面 1 時檢查器的 bid 已換過，沒有前次開合可還原。
async function viaOtherFace(p){
  await leaveFace(p);await enterFace(p,3,{byKey:true});
  if(await p.evaluate(()=>oc.focus?.t!=='face'||oc.focus.id!==3))throw Error('沒有進入面 3');
  await leaveFace(p);await enterFace(p,1,{byKey:true});
  if(await p.evaluate(()=>oc.focus?.t!=='face'||oc.focus.id!==1))throw Error('沒有回到面 1');
}
// 兩面場景：從既有的「範例 › 場景範例」選單載入（面 1 與 room_a 同為 4000×3000 天花板；另有面 3）。
async function twoFaceScene(p){
  await p.click('#fileMenuBtn');await p.waitForTimeout(200);await p.click('#exampleMenuBtn');await p.waitForTimeout(200);
  await p.click('#sceneMenuBtn');await p.waitForTimeout(250);
  await p.click('#sceneMenuPop .scene-item[data-path$="_i11_two_surfaces_same_uv_accept.scene"]');await p.waitForTimeout(1800);
}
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
// 檢查器狀態：唯一區的份數與開合、取得方式是否可見、來源核對狀態、候選與編輯器、專案 dirty 與候選草稿。
const view=p=>p.evaluate(()=>{
  const pane=document.getElementById('faceInspectorContent'),d=pane?.querySelectorAll('#refOutlineDetails')||[];
  // 收合的 <details> 內容在 Chromium 以 content-visibility 隱藏，仍有版面框；可見性用 checkVisibility 判斷。
  const method=pane?.querySelector('#refRoomMethod');
  return {outlines:d.length,open:d.length===1?d[0].open:null,methodVisible:!!method?.checkVisibility({contentVisibilityAuto:true,visibilityProperty:true}),
    state:pane?.querySelector('[data-reconstruction-state]')?.dataset.reconstructionState??null,
    newMethod:pane?.querySelector('#roomNewMethod')?.value??null,
    rows:document.querySelectorAll('[data-room-candidate]').length,
    active:RoomCollectionWorkspace.candidateSnapshot()?.active??null,
    dirty:!!ReferenceWorkspace.context().dirty,
    draft:!!ReferenceWorkspace.readFeatureAttachment?.(GeometryRoomCandidateDraft.KIND)};
});
// 真指標命中：把元素捲進視窗，核對中心點的最上層元素是它本身（或它的子孫）。
const hits=(p,selector)=>p.evaluate(selector=>{
  const e=document.getElementById('faceInspectorContent').querySelector(selector);if(!e)return 'missing';
  e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;
  if(r.width<=0||r.height<=0||x<0||y<0||x>innerWidth||y>innerHeight)return 'offscreen';
  const top=document.elementFromPoint(x,y);return !!top&&(top===e||e.contains(top));
},selector);
const pickMethod=async(p,value)=>{await p.selectOption('#faceInspectorContent #roomNewMethod',value);await p.waitForTimeout(400);};
const toggleSummary=async p=>{await p.click('#faceInspectorContent #refOutlineDetails > summary');await p.waitForTimeout(300);};
const redraw=async p=>{await p.evaluate(()=>renderFaceInspector());await p.waitForTimeout(300);};
const buttonIds=p=>p.evaluate(()=>[...document.getElementById('faceInspectorContent').querySelectorAll('button')].map(b=>b.id||b.textContent.trim()).sort());

async function scenario(browser,viewport,name,fn){
  let context=null,page=null;
  try{({context,page}=await openPage(browser,viewport));await fn(page);}
  catch(e){fatal++;failed++;console.log('FAIL '+name+' 例外（本情境中止，其他情境照跑）'+String(e.stack||e).split('\n').slice(0,3).join(' | '));}
  finally{if(page)check(name+' 頁面錯誤',page.__errors,[]);await context?.close().catch(()=>{});}
}
const need=(fx,key)=>{if(!fx[key])throw Error('前置專案 '+key+' 未產生');return fx[key];};

(async()=>{
  const browser=await chromium.launch();
  try{
    const fx={};
    // 前置：校準後保存一份（來源未核對），再按「已逐邊核對室內淨輪廓與尺寸」保存一份（來源已核對）。
    await scenario(browser,WIDTHS[0].viewport,'DQ4 前置專案',async page=>{
      await example(page);await enterFace(page);await underlay(page);await calibrate(page);fx.unreviewed=await save(page);
      await page.click('#faceInspectorContent #refConfirmChecked');await page.waitForTimeout(800);
      check('DQ4 前置：按核對後來源狀態為已核對',(await view(page)).state,'confirmed');
      fx.confirmed=await save(page);
    });
    // 前置（N3）：兩面專案，面 1 校準並按核對後保存（來源已核對）。
    await scenario(browser,WIDTHS[0].viewport,'DQ4 前置專案（兩面）',async page=>{
      await twoFaceScene(page);await enterFace(page);await underlay(page);await calibrate(page);
      await page.click('#faceInspectorContent #refConfirmChecked');await page.waitForTimeout(800);
      check('DQ4 前置（兩面）：按核對後來源狀態為已核對',(await view(page)).state,'confirmed');
      fx.twoFaces=await save(page);
    });
    for(const {tag,viewport} of WIDTHS){
      const N=s=>`DQ4-${tag} ${s}`;
      // 1. 冷開已核對來源：閒置時收合（不因 B 改變）；明選「取得同頁候選」立即展開，取得方式可見、命中。
      await scenario(browser,viewport,N('1'),async page=>{
        await openFile(page,need(fx,'confirmed'));await enterFace(page);
        const before=await view(page),buttons=await buttonIds(page);
        check(N('1 冷開已核對來源：唯一區一份、收合、取得方式不可見、新增方式為預設'),
          {outlines:before.outlines,open:before.open,methodVisible:before.methodVisible,state:before.state,newMethod:before.newMethod},
          {outlines:1,open:false,methodVisible:false,state:'confirmed',newMethod:'adopt'});
        check(N('1 「新增方式」選單真指標命中'),await hits(page,'#roomNewMethod'),true);
        await pickMethod(page,'candidates');
        const after=await view(page);
        check(N('1 明選「取得同頁候選」：唯一區展開、取得方式可見、仍只一份'),
          {outlines:after.outlines,open:after.open,methodVisible:after.methodVisible,newMethod:after.newMethod},
          {outlines:1,open:true,methodVisible:true,newMethod:'candidates'});
        check(N('1 展開後「取得方式」真指標命中'),await hits(page,'#refRoomMethod'),true);
        check(N('1 只展開：未開始分析、無候選、專案未變更、無候選草稿'),
          {rows:after.rows,active:after.active,dirty:after.dirty,draft:after.draft},{rows:0,active:null,dirty:false,draft:false});
        check(N('1 不新增按鈕（展開前後按鈕集合相同）'),await buttonIds(page),buttons);
      });
      // 2. 展開後手動收合，一般重畫保留手動收合；再次明選才再展開。
      await scenario(browser,viewport,N('2'),async page=>{
        await openFile(page,need(fx,'confirmed'));await enterFace(page);
        await pickMethod(page,'candidates');
        check(N('2 前提：明選後展開'),(await view(page)).open,true);
        check(N('2 唯一區標題真指標命中'),await hits(page,'#refOutlineDetails > summary'),true);
        await toggleSummary(page);
        check(N('2 手動收合'),(await view(page)).open,false);
        await redraw(page);
        const kept=await view(page);
        check(N('2 一般重畫保留手動收合、選單仍是同頁候選'),{open:kept.open,newMethod:kept.newMethod},{open:false,newMethod:'candidates'});
        await pickMethod(page,'manual');
        check(N('2 明選其他方式：不改開合'),(await view(page)).open,false);
        await pickMethod(page,'candidates');
        check(N('2 再次明選「取得同頁候選」：再展開'),(await view(page)).open,true);
      });
      // 3. 冷開已核對來源：不明選，手動點標題仍可展開（既有行為，不因 B 改變）。
      await scenario(browser,viewport,N('3'),async page=>{
        await openFile(page,need(fx,'confirmed'));await enterFace(page);
        check(N('3 冷開收合、標題真指標命中'),{open:(await view(page)).open,hit:await hits(page,'#refOutlineDetails > summary')},{open:false,hit:true});
        await toggleSummary(page);
        const v=await view(page);
        check(N('3 手動點標題展開、新增方式不變'),{open:v.open,methodVisible:v.methodVisible,newMethod:v.newMethod},{open:true,methodVisible:true,newMethod:'adopt'});
      });
      // 4. 冷開未核對來源：本來就展開（需核對輪廓），明選後仍展開。
      await scenario(browser,viewport,N('4'),async page=>{
        await openFile(page,need(fx,'unreviewed'));await enterFace(page);
        const before=await view(page);
        check(N('4 冷開未核對來源：唯一區一份、展開'),{outlines:before.outlines,open:before.open,state:before.state},{outlines:1,open:true,state:'unreviewed'});
        await pickMethod(page,'candidates');
        check(N('4 明選後仍展開'),(await view(page)).open,true);
      });
      // 5. 明選 → 開始 → 有候選；手動收合後選列核對，沿既有方式展開；候選內容沒有多出欄位。
      await scenario(browser,viewport,N('5'),async page=>{
        await openFile(page,need(fx,'confirmed'));await enterFace(page);
        await pickMethod(page,'candidates');
        await page.click('#faceInspectorContent #roomNew');
        await page.waitForFunction(()=>document.querySelectorAll('[data-room-candidate]').length>0,null,{timeout:20000});await page.waitForTimeout(300);
        const listed=await view(page);
        check(N('5 開始後有候選、唯一區仍一份'),{rows:listed.rows>0,outlines:listed.outlines},{rows:true,outlines:1});
        if(listed.open)await toggleSummary(page);
        check(N('5 前提：手動收合'),(await view(page)).open,false);
        check(N('5 「選取核對」真指標命中'),await hits(page,'[data-room-candidate]'),true);
        await page.locator('#faceInspectorContent [data-room-candidate]').first().click();
        await page.waitForFunction(()=>RoomCollectionWorkspace.candidateSnapshot()?.active===0,null,{timeout:20000});await page.waitForTimeout(300);
        const review=await view(page);
        check(N('5 選列核對：展開、核對中、仍只一份'),{open:review.open,active:review.active,outlines:review.outlines},{open:true,active:0,outlines:1});
        const keys=await page.evaluate(()=>{const s=RoomCollectionWorkspace.candidateSnapshot();return Object.keys(s.candidates[0]).sort();});
        check(N('5 候選列沒有開合欄位'),keys.filter(k=>/open|expand|collapse|details/i.test(k)),[]);
      });
      // 6. 未核對來源按「已逐邊核對室內淨輪廓與尺寸」：確認後重畫保留展開（既有行為，不因 B 改變）。
      await scenario(browser,viewport,N('6'),async page=>{
        await openFile(page,need(fx,'unreviewed'));await enterFace(page);
        await page.click('#faceInspectorContent #refConfirmChecked');await page.waitForTimeout(800);
        const v=await view(page);
        check(N('6 確認後：已核對、仍展開、仍只一份'),{state:v.state,open:v.open,outlines:v.outlines},{state:'confirmed',open:true,outlines:1});
      });
      // 7. 換面再回來（審查 N3）：「新增方式」的選擇不分面保留，回到面 1 時選單仍是「取得同頁候選」。
      //    回來時沒有前次開合可還原，開合要與「目前選的是取得同頁候選」一致——展開，取得方式與門檻可先調整再按「開始」。
      //    之後仍可手動收合、一般重畫保留；選單是其他方式時換面再回來仍收合（不明選不展開）。
      await scenario(browser,viewport,N('7'),async page=>{
        await openFile(page,need(fx,'twoFaces'));await enterFace(page);
        const cold=await view(page);
        check(N('7 前提：冷開已核對來源收合、新增方式為預設'),{open:cold.open,state:cold.state,newMethod:cold.newMethod},{open:false,state:'confirmed',newMethod:'adopt'});
        await pickMethod(page,'candidates');
        check(N('7 前提：明選「取得同頁候選」後展開'),(await view(page)).open,true);
        await viaOtherFace(page);
        const back=await view(page);
        check(N('7 換面再回來：選單仍是同頁候選、唯一區展開、取得方式可見、仍只一份'),
          {outlines:back.outlines,open:back.open,methodVisible:back.methodVisible,newMethod:back.newMethod,state:back.state},
          {outlines:1,open:true,methodVisible:true,newMethod:'candidates',state:'confirmed'});
        check(N('7 回來後「取得方式」真指標命中'),await hits(page,'#refRoomMethod'),true);
        check(N('7 只展開：未開始分析、無候選、專案未變更、無候選草稿'),
          {rows:back.rows,active:back.active,dirty:back.dirty,draft:back.draft},{rows:0,active:null,dirty:false,draft:false});
        if(back.open)await toggleSummary(page);
        check(N('7 前提：手動收合'),(await view(page)).open,false);
        await redraw(page);
        const kept=await view(page);
        check(N('7 一般重畫保留手動收合'),{open:kept.open,newMethod:kept.newMethod},{open:false,newMethod:'candidates'});
        await pickMethod(page,'adopt');
        check(N('7 明選其他方式：不改開合'),(await view(page)).open,false);
        await viaOtherFace(page);
        const other=await view(page);
        check(N('7 選單為其他方式時換面再回來：收合'),{open:other.open,newMethod:other.newMethod},{open:false,newMethod:'adopt'});
      });
    }
  }finally{await browser.close();}
  console.log(JSON.stringify({passed:checks.filter(c=>c.ok).length,failed,fatal,total:checks.length}));
  process.exitCode=failed?1:0;
})();
