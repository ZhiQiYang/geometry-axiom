'use strict';
/* #577 檢查器同窗格重複 id：真 App、真原生服務、真 renderFaceInspector／renderInspector。
 * 獨立 Playwright 驗證，不是 CI suite；只對專用服務跑（會換掉服務上的專案）。
 *   GEOMETRY_TEST_URL=http://127.0.0.1:18877/ node tests/integration/inspector_duplicate_guard_browser.cjs
 * 兩種寬度（1400×900、390×844，deviceScaleFactor 1）各跑一輪，每輪新 context。
 *
 * 依據：D56（公理層.md:1169–1176，LF）「原始輸入照原樣保存」。條文沒有規定檢查器怎麼重畫、
 * 焦點放哪裡、id 怎麼守門；以下都是工程選擇，不是條文要求。同一窗格出現兩個同名 id 是
 * renderer 缺陷（R07 第八輪零房間第二份編輯區就是這一型）。重畫不丟例外、不凍結窗格：
 *   - 只略過有歧義的 id：第二份的值不寫進唯一欄位；這一欄的內容列在錯誤訊息裡；
 *   - 其餘草稿照常保留，重建清掉重複，綁定照常完成；
 *   - 錯誤訊息用既有的欄位錯誤區塊（.grid-field-error，窗格頂端，下一次正常重畫就消失）
 *     和既有的錯誤 toast（同一個缺陷持續時不重複跳）；
 *   - renderer 自己產生重複時，原值照樣寫回，缺陷消失後重畫恢復；
 *   - 主檢查器取消選取時窗格照常隱藏，不留下已取消選取物件的表單；
 *   - 窗格內每一個 id 逐一當成重複（重畫前已存在／這次重建才產生），重畫都跑完並恢復；
 *   - 角材「建立」模式的重畫不重建窗格，留在窗格裡的邊長欄位不殘留 suppress。
 * 重畫一律從 setTimeout 呼叫，讓產品丟出的例外成為真的未攔截錯誤；F9／M8 檢查 pageerror。
 */
const {chromium}=require('playwright');
const URL_=process.env.GEOMETRY_TEST_URL;
if(!URL_)throw Error('GEOMETRY_TEST_URL must identify an isolated service');
let passed=0,failed=0,fatal=0;
function check(name,actual,expected){
  const ok=JSON.stringify(actual)===JSON.stringify(expected);
  if(ok)passed++;else failed++;
  console.log((ok?'PASS ':'FAIL ')+name+(ok?'':' actual='+JSON.stringify(actual)+' expected='+JSON.stringify(expected)));
}
async function lesson(p){
  for(const k of [p.getByRole('button',{name:'知道了'}),p.locator('.guidance-dismiss:visible')])
    for(let i=0;i<3;i++)if(await k.first().isVisible().catch(()=>false)){await k.first().click().catch(()=>{});await p.waitForTimeout(150);}
}
async function openExample(browser,viewport){
  const context=await browser.newContext({viewport,deviceScaleFactor:1});
  const p=await context.newPage();p.__errors=[];
  p.on('pageerror',e=>p.__errors.push(String(e)));
  p.on('dialog',d=>d.type()==='beforeunload'?d.dismiss():d.accept());
  await p.goto(URL_,{waitUntil:'networkidle'});await p.waitForTimeout(1200);await lesson(p);
  await p.click('#fileMenuBtn');await p.waitForTimeout(200);await p.click('#exampleMenuBtn');await p.waitForTimeout(200);
  await p.click('#btnEx');await p.waitForTimeout(1800);await lesson(p);
  return {context,p};
}
// 窄版（≤680 px）檢查器在右側抽屜：面編輯按 #workspaceToggleRight；物件畫面的 #toggleRight
// 在 390 寬被物件清單蓋住，改用產品既有的 openPanel('right', toggleRight)（選取參數卡等流程同一路徑）。
async function rightPanel(p,toggle){
  if(!await p.evaluate(()=>innerWidth<=680&&!document.body.classList.contains('drawer-right-open')))return;
  if(toggle==='#toggleRight')await p.evaluate(()=>openPanel('right',document.getElementById('toggleRight')));
  else await p.click(toggle);
  await p.waitForTimeout(500);
}
/* 從 setTimeout 呼叫產品函式：它丟的例外不被測試碼攔下，而是成為 pageerror。 */
async function later(p,name,args=[]){
  await p.evaluate(([name,args])=>new Promise(done=>setTimeout(()=>{try{window[name](...args);}finally{setTimeout(done,80);}},0)),[name,args]);
}
/* 在窗格內注入同名第二份（值不同），由呼叫方決定之後怎麼重畫。 */
const INJECT=([paneId,id,value])=>{
  const pane=document.getElementById(paneId),first=pane.querySelector('#'+CSS.escape(id));
  const second=first.cloneNode(true);if('value' in second)second.value=value;first.parentElement.append(second);
  return pane.querySelectorAll('#'+CSS.escape(id)).length;
};
const PANE=([paneId,ids])=>{
  const pane=document.getElementById(paneId),all=[...pane.querySelectorAll('[id]')].map(e=>e.id);
  const note=pane.querySelector('[data-inspector-duplicate]');
  return {duplicates:[...new Set(all.filter((x,i)=>all.indexOf(x)!==i))],hidden:pane.hidden,
    overflow:document.documentElement.scrollWidth>innerWidth,
    note:note&&!pane.hidden&&note.getClientRects().length?note.textContent:null,noteRole:note?.getAttribute('role')??null,
    noteClass:note?.className??null,toasts:[...document.querySelectorAll('#toastRegion .toast.error span')].map(e=>e.textContent),
    values:Object.fromEntries(ids.map(id=>[id,pane.querySelector('#'+CSS.escape(id))?.value??null])),
    counts:Object.fromEntries(ids.map(id=>[id,pane.querySelectorAll('#'+CSS.escape(id)).length])),
    suppressed:[...pane.querySelectorAll('input[data-edge-len]')].filter(i=>i.dataset.edgeSuppress==='1').map(i=>i.id)};
};
const names=(text,parts)=>!!text&&parts.every(x=>text.includes(x));
/* 窗格內每一個 id 逐一當成重複。inject：重畫前窗格內已有同名第二份；renderer：這次重建自己
   多產生一份（攔 pane.innerHTML 的寫入）。每次都要：不丟例外、綁定完成、缺陷消失後重畫恢復。 */
const SWEEP=([paneId,fn])=>{
  const pane=document.getElementById(paneId),failures=[];
  const html=Object.getOwnPropertyDescriptor(Element.prototype,'innerHTML');
  const ids=[...new Set([...pane.querySelectorAll('[id]')].map(e=>e.id))];
  const count=id=>pane.querySelectorAll('#'+CSS.escape(id)).length;
  const stray=id=>{const e=document.createElement('span');e.id=id;e.hidden=true;return e;};
  const bound=()=>paneId!=='faceInspectorContent'||[...pane.querySelectorAll('[data-component-tab]')].every(b=>typeof b.onclick==='function');
  const redraw=()=>{try{window[fn]();
    if(paneId==='faceInspectorContent'){fe.anchorPreview=true;drawFaceEditor();renderFaceLayers();}
    return null;}catch(e){return String(e.message).slice(0,100);}};
  for(const id of ids){
    if(count(id)!==1)continue;
    const injected=stray(id);pane.append(injected);
    let error=redraw();
    if(error||count(id)!==1||!bound())failures.push(['inject',id,error,count(id),bound()]);
    injected.remove();
    if(count(id)!==1)continue;
    Object.defineProperty(pane,'innerHTML',{configurable:true,get(){return html.get.call(this);},
      set(value){html.set.call(this,value);if(this.querySelector('#'+CSS.escape(id)))this.append(stray(id));}});
    error=redraw();const wired=bound();
    delete pane.innerHTML;
    const recovered=redraw();
    if(error||!wired||recovered||count(id)>1)failures.push(['renderer',id,error,wired,recovered,count(id)]);
  }
  return {ids:ids.length,failures};
};
async function face(browser,tag,viewport){
  const {context,p}=await openExample(browser,viewport);
  const pane='faceInspectorContent',ids=['tbA','tbB','timberScheduleCutting'];
  try{
    await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(300);
    await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter');await p.waitForTimeout(1500);await lesson(p);
    await rightPanel(p,'#workspaceToggleRight');
    await p.evaluate(()=>fiShowTab('timber'));await p.waitForTimeout(500);
    check(tag+' F0 面檢查器有角材截面 A／B 欄位與邊長欄位',await p.evaluate(()=>{const pane=document.getElementById('faceInspectorContent');
      return [!!pane.querySelector('#tbA'),!!pane.querySelector('#tbB'),pane.querySelectorAll('input[data-edge-len]').length>0];}),[true,true,true]);
    await p.fill('#faceInspectorContent #tbA','123');await p.fill('#faceInspectorContent #tbB','45');
    await later(p,'renderFaceInspector');
    let s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F1 一般重畫保留打字值',[s.values.tbA,s.values.tbB],['123','45']);
    check(tag+' F2 面檢查器內沒有重複 id、沒有錯誤訊息',[s.duplicates,s.note],[[],null]);
    check(tag+' F3 沒有水平溢出',s.overflow,false);

    // 注入的同名欄位：第二份不能覆寫，打的原字串列在訊息裡；其餘草稿保留；窗格重建、不凍結。
    await p.evaluate(INJECT,[pane,'tbA','999']);
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F4 重複欄位：第二份的值不寫進重建後的唯一欄位',[s.counts.tbA,s.values.tbA!=='999'],[1,true]);
    check(tag+' F5 其餘草稿保留、重建清掉重複、沒有殘留 suppress',[s.values.tbB,s.duplicates,s.suppressed],['45',[],[]]);
    check(tag+' F6 錯誤訊息可見（既有欄位錯誤區塊），指出 id 與沒有寫回的內容，沒有水平溢出',
      [names(s.note,['tbA','「123」','「999」']),s.noteRole,s.noteClass,s.overflow],[true,'alert','grid-field-error',false]);
    check(tag+' F6b 同一則訊息另以既有的錯誤 toast 顯示一次',s.toasts.filter(t=>t===s.note).length,1);
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F7 下一次正常重畫：訊息消失，其餘草稿仍在',[s.note,s.values.tbB],[null,'45']);

    // renderer 自己產生重複（非欄位）：原值照樣寫回，綁定完成；缺陷消失後重畫恢復。
    await p.fill('#faceInspectorContent #tbA','123');
    await p.evaluate(()=>{window.__origTbSelected=window.feTbSelectedHTML;
      window.feTbSelectedHTML=(...a)=>window.__origTbSelected(...a)+'<span id="timberScheduleCutting" hidden></span>';});
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    const bound=await p.evaluate(()=>[...document.querySelectorAll('#faceInspectorContent [data-component-tab]')].every(b=>typeof b.onclick==='function'));
    check(tag+' F8a renderer 自產重複：打的原值保留',[s.values.tbA,s.values.tbB],['123','45']);
    check(tag+' F8b renderer 自產重複：分頁按鈕已綁定、訊息指出 id',[bound,names(s.note,['timberScheduleCutting'])],[true,true]);
    const firstNote=s.note;
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F8b2 缺陷持續時再重畫：訊息仍在、原值仍在、toast 不重複',
      [s.note===firstNote,s.values.tbA,s.values.tbB,s.toasts.filter(t=>t===firstNote).length],[true,'123','45',1]);
    await p.evaluate(()=>{window.feTbSelectedHTML=window.__origTbSelected;});
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F8c 缺陷消失後重畫恢復：不再重複、訊息消失、原值仍在',[s.counts.timberScheduleCutting,s.note,s.values.tbA,s.values.tbB],[1,null,'123','45']);
    await p.evaluate(()=>enterFocus('face',1));await p.waitForTimeout(1200);
    check(tag+' F8d 重新進入同一面可用',(await p.evaluate(PANE,[pane,ids])).duplicates,[]);
    const sweep=await p.evaluate(SWEEP,[pane,'renderFaceInspector']);
    check(tag+' S1 面檢查器每個 id 逐一重複（重畫前已有／重建時產生）：重畫跑完、綁定完成、恢復',[sweep.ids>100,sweep.failures],[true,[]]);
    await p.waitForTimeout(600);

    // 角材「建立」模式：TimberEdit 接手這次重畫、窗格不重建，留下的邊長欄位不能停在 suppress。
    const create=await p.evaluate(async()=>{
      const t=fe.timbers?.[0];if(!t)return 'no-timber';
      fe.sel={kind:'timber',id:t.id};fe.timberSelection=new Set([t.id]);fiShowTab('timber');renderFaceInspector();
      await TimberEdit.copy();
      fe.sel=null;fe.timberSelection=new Set();renderFaceInspector();
      TimberEdit.openCreate('paste');
      const pane=document.getElementById('faceInspectorContent');
      const edges=()=>[...pane.querySelectorAll('input[data-edge-len]')];
      const kept=edges();renderFaceInspector();
      return {form:!!pane.querySelector('#timberEditPlacement'),edges:kept.length>0,
        samePane:edges().length===kept.length&&edges().every((e,i)=>e===kept[i]),
        suppressed:edges().filter(i=>i.dataset.edgeSuppress==='1').map(i=>i.id)};});
    check(tag+' T1 角材建立模式重畫：窗格沒重建，邊長欄位不殘留 suppress',create,{form:true,edges:true,samePane:true,suppressed:[]});
    check(tag+' F9 整頁沒有未攔截的錯誤',p.__errors,[]);
  }catch(e){fatal++;console.log('FATAL '+tag+' face '+e.stack);}
  await context.close();
}
async function main(browser,tag,viewport){
  const {context,p}=await openExample(browser,viewport);
  const pane='inspectorContent';
  try{
    await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(500);await lesson(p);
    await rightPanel(p,'#toggleRight');
    const edge=await p.evaluate(()=>{const i=document.querySelector('#inspectorContent input[data-edge-len]');return i?{id:i.id,value:i.value}:null;});
    check(tag+' M0 物件檢查器有邊長欄位',!!edge?.id,true);
    if(!edge?.id)return;
    const ids=[edge.id,'inspLocate','inspDelete'];
    const typed=String(Number(edge.value)+7);
    await p.fill('#inspectorContent #'+edge.id,typed);
    await later(p,'renderInspector');
    let s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' M1 一般重畫保留打字值（未送出的邊長）',s.values[edge.id],typed);
    check(tag+' M2 物件檢查器內沒有重複 id、沒有錯誤訊息',[s.duplicates,s.note],[[],null]);

    await p.evaluate(INJECT,[pane,edge.id,'1']);
    await later(p,'renderInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' M3 重複邊長欄位：第二份的值不寫入、重建清掉重複、沒有殘留 suppress',[s.counts[edge.id],s.values[edge.id]!=='1',s.duplicates,s.suppressed],[1,true,[],[]]);
    check(tag+' M4 錯誤訊息可見（既有欄位錯誤區塊＋錯誤 toast 一次），指出 id 與沒有寫回的內容，沒有水平溢出',
      [names(s.note,[edge.id,'「'+typed+'」','「1」']),s.noteClass,s.toasts.filter(t=>t===s.note).length,s.overflow],[true,'grid-field-error',1,false]);

    await p.fill('#inspectorContent #'+edge.id,typed);
    await p.evaluate(()=>{window.__origSkeleton=window.confirmedSkeletonHTML;
      window.confirmedSkeletonHTML=(...a)=>window.__origSkeleton(...a)+'<span id="inspLocate" hidden></span>';});
    await later(p,'renderInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' M5 renderer 自產重複：邊長原值寫回（重畫跑到最後）、訊息指出 id',[s.values[edge.id],names(s.note,['inspLocate'])],[typed,true]);
    await p.evaluate(()=>{window.confirmedSkeletonHTML=window.__origSkeleton;});
    await later(p,'renderInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' M6 缺陷消失後重畫恢復',[s.counts.inspLocate,s.note,s.values[edge.id]],[1,null,typed]);

    // 窗格裡留著重複時取消選取：窗格照常隱藏，不留下已取消選取物件的表單。
    await p.evaluate(INJECT,[pane,'inspDelete','']);
    await later(p,'ocSetSelection',[[]]);
    const m=await p.evaluate(()=>{const pane=document.getElementById('inspectorContent');
      return {selection:oc.selection.length,hidden:pane.hidden,empty:!document.getElementById('inspectorEmpty').hidden,
        forms:pane.querySelectorAll('input[data-edge-len]').length};});
    check(tag+' M7 取消選取：窗格隱藏、顯示空狀態、沒有過期表單',[m.selection,m.hidden,m.empty,m.forms],[0,true,true,0]);
    await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(500);
    await rightPanel(p,'#toggleRight');
    const sweep=await p.evaluate(SWEEP,[pane,'renderInspector']);
    check(tag+' S2 物件檢查器每個 id 逐一重複（重畫前已有／重建時產生）：重畫跑完、恢復',[sweep.ids>10,sweep.failures],[true,[]]);
    await p.waitForTimeout(300);
    check(tag+' M8 整頁沒有未攔截的錯誤',p.__errors,[]);
  }catch(e){fatal++;console.log('FATAL '+tag+' main '+e.stack);}
  await context.close();
}
(async()=>{
  const browser=await chromium.launch(process.env.GEOMETRY_CHROME?{executablePath:process.env.GEOMETRY_CHROME}:{});
  for(const [tag,viewport] of [['1400',{width:1400,height:900}],['390',{width:390,height:844}]]){
    await face(browser,tag,viewport);
    await main(browser,tag,viewport);
  }
  await browser.close();
  console.log(JSON.stringify({passed,failed,fatal,total:passed+failed}));
  process.exitCode=failed||fatal?1:0;
})().catch(e=>{console.log('FATAL '+e.stack);process.exitCode=2;});
