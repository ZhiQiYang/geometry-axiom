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
 *   - 錯誤訊息用既有的欄位錯誤區塊（.grid-field-error，窗格頂端）和既有的錯誤 toast
 *     （同一個缺陷持續時不重複跳）；
 *   - 窗格內有任何重複 id 時，這個窗格不送出寫入（W 系列）：不管處理器讀不讀那個 id；
 *   - 同 id 的元素只有一個是表單控制項：值照樣寫回。兩個都是控制項：兩份內容留在訊息裡、
 *     欄位標成待確認、窗格不送出，直到使用者改那一欄；訊息不因重畫消失；
 *   - 參考線「建立」送出的算式等於畫面上的來源與比例；投影套用送出的項目等於畫面上的勾選；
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
    const held=s.note;
    await later(p,'renderFaceInspector');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F7 下一次正常重畫：兩份內容的訊息還在（沒有再跳 toast），欄位標成待確認，其餘草稿仍在',
      [names(s.note,['tbA','「123」','「999」']),s.toasts.filter(t=>t===s.note).length+s.toasts.filter(t=>t===held).length>0,
       await p.evaluate(()=>document.querySelector('#faceInspectorContent #tbA').getAttribute('aria-invalid')),s.values.tbB],[true,true,'true','45']);

    // renderer 自己產生重複（非欄位）：原值照樣寫回，綁定完成；缺陷消失後重畫恢復。
    await p.fill('#faceInspectorContent #tbA','123');
    s=await p.evaluate(PANE,[pane,ids]);
    check(tag+' F7b 使用者改過那一欄：訊息消失、標記拿掉',[s.note,await p.evaluate(()=>document.querySelector('#faceInspectorContent #tbA').getAttribute('aria-invalid'))],[null,null]);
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
/* W 系列：缺陷存在時送出寫入。量的是原生 World 的 dump（寫進去的字），不是畫面。 */
const DUMP=async()=>(await api('dump')).text;
const added=(before,after)=>after.split('\n').filter(l=>!before.split('\n').includes(l)&&!/^#/.test(l)&&!/^canvas-pos/.test(l));
/* 每次重建窗格都多一份（renderer 缺陷持續）；UNHOOK 拿掉。 */
const HOOK=([id,html])=>{const pane=document.getElementById('faceInspectorContent'),d=Object.getOwnPropertyDescriptor(Element.prototype,'innerHTML');
  Object.defineProperty(pane,'innerHTML',{configurable:true,get(){return d.get.call(this);},
    set(v){d.set.call(this,v);if(this.querySelector('#'+CSS.escape(id)))this.insertAdjacentHTML('beforeend',html);}});};
const UNHOOK=()=>{delete document.getElementById('faceInspectorContent').innerHTML;};
/* 重建之後才出現的一份（沒有重畫）；回傳前先標記，STRAYS_OFF 只拿掉這些。 */
const STRAY=([paneId,id])=>{const s=document.createElement('span');s.id=id;s.hidden=true;s.setAttribute('data-test-stray','');document.getElementById(paneId).append(s);};
const CLONE=([id,value])=>{const f=document.querySelector('#faceInspectorContent #'+CSS.escape(id)),c=f.cloneNode(true);c.setAttribute('data-test-stray','');c.value=value;f.after(c);};
const STRAYS_OFF=()=>{for(const e of document.querySelectorAll('[data-test-stray]'))e.remove();};
const FORM=ids=>{const pane=document.getElementById('faceInspectorContent'),note=pane.querySelector('[data-inspector-duplicate]');
  return {v:Object.fromEntries(ids.map(id=>[id,pane.querySelector('#'+CSS.escape(id)+':not([data-test-stray])')?.value??null])),
    invalid:ids.filter(id=>pane.querySelector('#'+CSS.escape(id)+':not([data-test-stray])')?.getAttribute('aria-invalid')==='true'),
    note:note&&note.getClientRects().length?note.textContent:null,
    refused:[...document.querySelectorAll('#toastRegion .toast.error span')].filter(e=>e.textContent.startsWith('這次操作沒有送出。')).length,
    noteFits:!note||note.scrollWidth<=note.clientWidth+1,paneFits:pane.scrollWidth<=pane.clientWidth+1,pageFits:document.documentElement.scrollWidth<=innerWidth};};
async function settle(p,ms=900){await p.waitForTimeout(ms);}
async function clearToasts(p){await p.evaluate(()=>document.getElementById('toastRegion').replaceChildren());}
async function writes(browser,tag,viewport){
  const {context,p}=await openExample(browser,viewport);
  const real=id=>'#faceInspectorContent #'+id+':not([data-test-stray])';
  try{
    await p.evaluate(async()=>{await emitLine('boundary 2 outline 0,0 1000,0 1000,1000 0,1000');await renderObjects();});await p.waitForTimeout(600);
    await p.evaluate(()=>{selectObject('boundary',1);return enterFocus('face',1);});await p.waitForTimeout(1500);await lesson(p);
    await rightPanel(p,'#workspaceToggleRight');

    // ---- B1 參考線：送出的算式＝畫面上的來源與比例；顯示用 id 重複時零寫入 ----
    await p.evaluate(()=>fiShowTab('guide'));await p.waitForTimeout(500);
    const gids=['refGuideSource','refGuideRatio','refGuideAxis','refGuideExpr','refGuideMode'];
    let f=await p.evaluate(FORM,gids);
    const source=await p.evaluate(()=>[...document.querySelector('#faceInspectorContent #refGuideSource').options].map(o=>o.value).find(v=>v&&v!==document.querySelector('#faceInspectorContent #refGuideSource').value));
    check(tag+' W0 參考線表單可用：有另一個位置來源可選',[f.v.refGuideMode,!!source,f.v.refGuideExpr===f.v.refGuideSource],['source',true,true]);
    const expected='1/2*'+source;
    // (a) 重建之後才出現（沒有重畫）：顯示用的 refGuideExprLabel 多一份
    let d0=await p.evaluate(DUMP);
    await p.evaluate(STRAY,['faceInspectorContent','refGuideExprLabel']);
    await p.selectOption(real('refGuideSource'),source);await p.selectOption(real('refGuideRatio'),'1/2');await p.waitForTimeout(200);
    f=await p.evaluate(FORM,gids);
    check(tag+' W1 重建後才出現的顯示 id 重複：要送出的算式仍跟著畫面上的來源與比例',[f.v.refGuideSource,f.v.refGuideRatio,f.v.refGuideExpr],[source,'1/2',expected]);
    await clearToasts(p);await p.click(real('refGuideCreate'));await settle(p);
    f=await p.evaluate(FORM,gids);
    check(tag+' W2 按「建立」：零寫入、有訊息指出 id、表單內容不變',[added(d0,await p.evaluate(DUMP)),f.refused,names(f.note,['refGuideExprLabel']),f.v.refGuideExpr],[[],1,true,expected]);
    await p.evaluate(STRAYS_OFF);await p.click(real('refGuideCreate'));await settle(p,1500);
    let lines=added(d0,await p.evaluate(DUMP)).filter(l=>/^guide /.test(l));
    check(tag+' W3 重複消失（沒有重畫）後按「建立」：寫入的算式＝畫面上的來源與比例',lines.map(l=>l.replace(/^guide \d+ \d+ /,'')),['u '+expected]);
    await p.evaluate(()=>doUndoRedo('undo'));await settle(p,900);
    check(tag+' W3b 復原後 World 回到原狀',await p.evaluate(DUMP)===d0,true);
    // (b) renderer 每次重建都多一份 refGuideSourceFields（持續）
    await p.evaluate(()=>fiShowTab('guide'));
    await p.evaluate(HOOK,['refGuideSourceFields','<span id="refGuideSourceFields" hidden></span>']);
    await later(p,'renderFaceInspector');
    await p.selectOption(real('refGuideSource'),source);await p.selectOption(real('refGuideRatio'),'1/2');await p.waitForTimeout(200);
    f=await p.evaluate(FORM,gids);
    check(tag+' W4 renderer 持續重複：來源選單仍可用，要送出的算式跟著畫面',[f.v.refGuideSource,f.v.refGuideRatio,f.v.refGuideExpr,names(f.note,['refGuideSourceFields'])],[source,'1/2',expected,true]);
    await clearToasts(p);await p.click(real('refGuideCreate'));await settle(p);
    f=await p.evaluate(FORM,gids);
    check(tag+' W5 持續重複時按「建立」：零寫入、有訊息',[added(d0,await p.evaluate(DUMP)),f.refused],[[],1]);
    await p.evaluate(UNHOOK);await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,gids);
    check(tag+' W6 缺陷消失後重畫：訊息消失，來源與比例還在',[f.note,f.v.refGuideSource,f.v.refGuideRatio,f.v.refGuideExpr],[null,source,'1/2',expected]);

    // ---- B2 投影勾選（假的障礙物資料；攔下 apply-proj，只量送出的指令）----
    const proj=await p.evaluate(async()=>{const pane=document.getElementById('faceInspectorContent');
      const wait=fn=>new Promise(r=>setTimeout(()=>{try{fn();}finally{setTimeout(r,80);}},0));
      const sent=[],realEmit=window.emitLine;window.emitLine=async l=>{if(/^apply-proj/.test(l)){sent.push(l);return false;}return realEmit(l);};
      fe.obstacles={ok:true,items:[{id:1,type:'column',cls:'hole',rect:[100,100,300,300]},{id:2,type:'beam',cls:'notch',rect:[500,0,700,200]}]};
      faceProjectionDrafts.delete(oc.edit);fiShowTab('shape');await wait(()=>renderFaceInspector());
      const boxes=()=>[...pane.querySelectorAll('#faceProjectionEditor:not([data-test-stray]) .fe-ob-check')],checks=()=>boxes().map(c=>c.checked);
      const set=(i,on)=>{const c=boxes()[i];c.checked=on;c.dispatchEvent(new Event('change',{bubbles:true}));};
      const refused=()=>[...document.querySelectorAll('#toastRegion .toast.error span')].filter(e=>e.textContent.startsWith('這次操作沒有送出。')).length;
      const apply=async()=>{const n=sent.length;pane.querySelector('#faceProjectionEditor:not([data-test-stray]) #feApplyProj').click();await new Promise(r=>setTimeout(r,250));return sent.slice(n);};
      const r={initial:checks()};
      set(0,false);await wait(()=>renderFaceInspector());r.stored=checks();   // 草稿存成「只留 b2」
      set(0,true);set(1,false);r.chose=checks();r.button=pane.querySelector('#feApplyProj').textContent;
      // 暫時多一份（沒有標記成目前編輯的那一份），發生一次重畫
      let stray=document.createElement('section');stray.id='faceProjectionEditor';stray.hidden=true;stray.setAttribute('data-test-stray','');pane.append(stray);
      await wait(()=>renderFaceInspector());
      r.afterRedraw=checks();r.buttonAfter=pane.querySelector('#feApplyProj').textContent;r.count=pane.querySelectorAll('#faceProjectionEditor').length;
      r.sent=await apply();
      // 重建後才出現的一份（沒有重畫）：套用被擋下；直接呼叫 feApplyProj 也一樣
      stray=document.createElement('section');stray.id='faceProjectionEditor';stray.hidden=true;stray.setAttribute('data-test-stray','');pane.append(stray);
      const t0=refused();r.sentLate=await apply();r.refusedLate=refused()-t0;
      try{await feApplyProj();r.direct='returned';}catch(e){r.direct=String(e.message||e);}await new Promise(r=>setTimeout(r,200));r.sentDirect=sent.filter(l=>l!==r.sent[0]).length;r.refusedDirect=refused()-t0;
      stray.remove();
      // 兩份都標記成目前編輯、勾選不同：讀不出來 → 兩份原樣留著、不重建、不能套用
      const twin=pane.querySelector('#faceProjectionEditor').cloneNode(true);twin.setAttribute('data-test-stray','');twin._projectionEdit=oc.edit;
      for(const c of twin.querySelectorAll('.fe-ob-check'))c.checked=true;pane.querySelector('#faceProjectionEditor').after(twin);
      await wait(()=>renderFaceInspector());
      r.twinKept=[pane.querySelectorAll('#faceProjectionEditor').length,checks(),[...twin.querySelectorAll('.fe-ob-check')].map(c=>c.checked),twin.isConnected];
      const t1=refused();r.sentTwin=await apply();r.refusedTwin=refused()-t1;
      r.note=pane.querySelector('[data-inspector-duplicate]')?.textContent??null;
      twin.remove();await wait(()=>renderFaceInspector());
      r.recovered=[pane.querySelectorAll('#faceProjectionEditor').length,checks(),pane.querySelector('[data-inspector-duplicate]')?.textContent??null];
      r.sentRecovered=await apply();
      window.emitLine=realEmit;fe.obstacles=null;faceProjectionDrafts.delete(oc.edit);await wait(()=>renderFaceInspector());return r;});
    check(tag+' W10 投影清單起始兩項都勾、先存過一次「只留 b2」的草稿',[proj.initial,proj.stored],[[true,true],[false,true]]);
    check(tag+' W11 暫時重複＋一次重畫：勾選＝使用者最後的勾選（不是舊草稿），重複已清掉',[proj.afterRedraw,proj.buttonAfter,proj.count],[proj.chose,proj.button,1]);
    check(tag+' W12 按「套用」送出的項目＝畫面上勾的那一項',proj.sent,['apply-proj 1 c1']);
    check(tag+' W13 重複還在時按「套用」或直接呼叫 feApplyProj：不送出、各有一則訊息',[proj.sentLate,proj.refusedLate,proj.direct,proj.sentDirect,proj.refusedDirect],[[],1,'returned',0,2]);
    check(tag+' W14 兩份都是目前編輯的投影區：兩份原樣留著（不重建）、不能套用、有訊息',
      [proj.twinKept,proj.sentTwin,proj.refusedTwin,names(proj.note,['faceProjectionEditor'])],[[2,[true,false],[true,true],true],[],1,true]);
    check(tag+' W15 多的那份拿掉後：勾選仍是使用者最後的勾選，套用送出同一項',[proj.recovered,proj.sentRecovered],[[1,[true,false],null],['apply-proj 1 c1']]);

    // ---- B3 角材：非控制項重複時值寫回；兩個控制項時待確認、不送出 ----
    await p.evaluate(()=>fiShowTab('timber'));await p.waitForTimeout(400);
    const tids=['tbAnchor','tbA','tbB','tbSide'];
    d0=await p.evaluate(DUMP);
    await p.selectOption(real('tbAnchor'),'at-face e3');await p.fill(real('tbA'),'41');await p.fill(real('tbB'),'52');await p.selectOption(real('tbSide'),'-n');
    await p.evaluate(STRAY,['faceInspectorContent','tbA']);await p.evaluate(STRAY,['faceInspectorContent','tbAnchor']);
    await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,tids);
    check(tag+' W20 角材：同 id 的另一份不是欄位（隱藏 span）→ 打的值照樣寫回，沒有訊息',[f.v,f.note,f.invalid],[{tbAnchor:'at-face e3',tbA:'41',tbB:'52',tbSide:'-n'},null,[]]);
    const modelB=await p.evaluate(()=>document.querySelector('#faceInspectorContent #tbB').defaultValue);
    // 游標留在 tbB、內容還沒送出 change：重建拿掉這一欄時瀏覽器會對它發 change，那不是使用者處理。
    await p.focus(real('tbB'));await p.keyboard.press('Control+A');await p.keyboard.type('53');
    await p.evaluate(CLONE,['tbB','999']);
    await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,tids);
    check(tag+' W21 角材：同 id 兩個欄位 → 兩份內容留在訊息、欄位標成待確認、其餘值保留',
      [names(f.note,['tbB','「53」','「999」']),f.invalid,f.v.tbB===modelB,f.v.tbA,f.v.tbAnchor,f.v.tbSide],[true,['tbB'],true,'41','at-face e3','-n']);
    await clearToasts(p);await p.click(real('tbPlace'));await settle(p);
    f=await p.evaluate(FORM,tids);
    check(tag+' W22 待確認時按「放置角材」：零寫入、有訊息',[added(d0,await p.evaluate(DUMP)),f.refused],[[],1]);
    await clearToasts(p);
    const direct=await p.evaluate(()=>fePlaceTimberFromForm(1));await settle(p,400);
    f=await p.evaluate(FORM,tids);
    check(tag+' W23 待確認時從畫布路徑呼叫 fePlaceTimberFromForm：一樣零寫入、有訊息',[direct,added(d0,await p.evaluate(DUMP)),f.refused],[false,[],1]);
    await later(p,'renderFaceInspector');await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,tids);
    check(tag+' W24 再重畫兩次：訊息與標記都還在（不因重畫消失）',[names(f.note,['tbB','「53」','「999」']),f.invalid],[true,['tbB']]);
    await p.fill(real('tbB'),'52');
    f=await p.evaluate(FORM,tids);
    check(tag+' W25 使用者重新輸入那一欄：訊息與標記消失',[f.note,f.invalid,f.v.tbB],[null,[],'52']);
    await p.click(real('tbPlace'));await settle(p,1800);
    lines=added(d0,await p.evaluate(DUMP));
    check(tag+' W26 放置角材：寫入的截面與定位＝使用者打的與選的',
      [lines.filter(l=>/^timber /.test(l)).map(l=>l.replace(/^timber \d+ /,'').replace(/ role .*/,'')),lines.filter(l=>/^place /.test(l)).map(l=>/ (at-face e3) .*([+-]n)$/.exec(l)?.slice(1).join(' ')??l)],[['41 52'],['at-face e3 -n']]);

    // ---- 殺 A9：歧義的 tbAnchor 不供值給畫布定位預示 ----
    const preview=await p.evaluate(()=>{const count=()=>document.querySelectorAll('.fe-anchor-hi').length;
      fiShowTab('timber');fe.anchorPreview=true;drawFaceEditor();const unique=count();
      const sel=document.querySelector('#faceInspectorContent #tbAnchor'),twin=sel.cloneNode(true);twin.value=sel.value;sel.after(twin);
      drawFaceEditor();const ambiguous=count();twin.remove();drawFaceEditor();const again=count();fe.anchorPreview=false;drawFaceEditor();
      return [unique>0,ambiguous,again>0];});
    check(tag+' W30 畫布定位預示：id 唯一時畫、兩份時不採用任何一份、恢復後再畫',preview,[true,0,true]);
    // ---- 殺 A1：步驟只吸收重複 id 的拒絕，其他 INSPECTOR_ 錯誤照丟 ----
    check(tag+' W31 inspectorStep 不吞 INSPECTOR_PANE_REQUIRED／INSPECTOR_FIELD_OWNER',await p.evaluate(()=>{const run=fn=>{try{inspectorStep(fn);return 'swallowed';}catch(e){return e.message;}};
      return [run(()=>inspectorField(document,'tbA')),run(()=>{throw new Error('INSPECTOR_FIELD_OWNER: faceInspectorContent / tbA');}),
        (()=>{const pane=document.getElementById('faceInspectorContent'),t=document.createElement('span');t.id='tbA';t.hidden=true;pane.append(t);const r=run(()=>faceInspectorField('tbA'));t.remove();return r;})()];}),
      ['INSPECTOR_PANE_REQUIRED','INSPECTOR_FIELD_OWNER: faceInspectorContent / tbA','swallowed']);
    await p.evaluate(()=>{const n=document.querySelector('#faceInspectorContent [data-inspector-duplicate]');if(n)renderFaceInspector();});await p.waitForTimeout(200);

    // renderer 每次重建都多一份非欄位的 tbA（持續）：打的值每次重畫都寫回。
    await p.evaluate(HOOK,['tbA','<span id="tbA" hidden data-test-stray></span>']);
    await later(p,'renderFaceInspector');
    await p.fill(real('tbA'),'47');
    await later(p,'renderFaceInspector');await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,tids);
    check(tag+' W27 renderer 每次重建都多一份非欄位的 tbA：打的值每次重畫都寫回、不標待確認，訊息指出 id',[f.v.tbA,names(f.note,['tbA']),f.invalid],['47',true,[]]);
    await p.evaluate(UNHOOK);await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,tids);
    check(tag+' W28 缺陷消失後重畫：打的值還在、訊息消失',[f.v.tbA,f.note],['47',null]);

    // ---- 缺陷持續時：表單照樣可編輯、分頁照樣可切；會送出寫入的按鈕都擋 ----
    await p.evaluate(HOOK,['timberScheduleCutting','<span id="timberScheduleCutting" hidden></span>']);
    await later(p,'renderFaceInspector');await clearToasts(p);
    await p.fill(real('tbA'),'43');
    await p.click('#faceInspectorContent [data-component-tab="guide"]');await p.waitForTimeout(250);
    const guideShown=await p.evaluate(()=>!!document.querySelector('#faceInspectorContent #refGuideCreate')?.getClientRects().length);
    await p.click('#faceInspectorContent [data-component-tab="timber"]');await p.waitForTimeout(250);
    f=await p.evaluate(FORM,tids);
    check(tag+' W40 缺陷持續：打字與切分頁照常、沒有被當成寫入擋下',[f.v.tbA,guideShown,f.refused],['43',true,0]);
    d0=await p.evaluate(DUMP);
    await p.click('#faceInspectorContent #timberScheduleCutting:not([hidden])');await p.waitForTimeout(300);
    f=await p.evaluate(FORM,tids);
    check(tag+' W41 缺陷持續：窗格內其他按鈕（未逐一接守門的）也被同一道守門擋下並說明',[f.refused,await p.evaluate(()=>document.querySelectorAll('dialog[open]').length),added(d0,await p.evaluate(DUMP))],[1,0,[]]);
    await p.evaluate(()=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();});
    await p.evaluate(UNHOOK);await later(p,'renderFaceInspector');

    // ---- 長而不斷字的內容：訊息區塊不水平溢出 ----
    const long='9'.repeat(180);
    await p.evaluate(v=>{const d=document.querySelector('#faceInspectorContent #tbNewSegmentDetails');d.open=true;
      const i=document.querySelector('#faceInspectorContent #tbSelector');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}));},long);
    await p.evaluate(CLONE,['tbSelector','8'.repeat(180)]);
    await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,['tbSelector']);
    check(tag+' W50 180 字不斷字的內容列在訊息裡：區塊、窗格、頁面都沒有水平溢出',[names(f.note,[long]),f.noteFits,f.paneFits,f.pageFits],[true,true,true,true]);
    await p.evaluate(()=>{const i=document.querySelector('#faceInspectorContent #tbSelector');i.value='';i.dispatchEvent(new Event('input',{bubbles:true}));});
    f=await p.evaluate(FORM,['tbSelector']);
    check(tag+' W51 清掉那一欄後訊息消失',f.note,null);

    // ---- B3 放置表單（未放置的面 2）：placeSubmit 守門；非控制項重複時值寫回 ----
    await p.evaluate(()=>{selectObject('boundary',2);return enterFocus('face',2);});await p.waitForTimeout(1500);await lesson(p);
    await rightPanel(p,'#workspaceToggleRight');
    await p.evaluate(()=>fiShowTab('prop'));await p.waitForTimeout(400);
    d0=await p.evaluate(DUMP);
    await p.fill(real('placeOZ'),'2600');
    await p.evaluate(STRAY,['faceInspectorContent','placeOZ']);
    await later(p,'renderFaceInspector');
    f=await p.evaluate(FORM,['placeOZ']);
    check(tag+' W60 放置表單：同 id 的另一份是隱藏 span → 打的 2600 還在欄位裡，沒有訊息',[f.v.placeOZ,f.note,f.invalid],['2600',null,[]]);
    await p.evaluate(STRAY,['faceInspectorContent','placeValid']);await clearToasts(p);
    await p.click(real('placeSubmit'));await settle(p);
    f=await p.evaluate(FORM,['placeOZ']);
    check(tag+' W61 窗格內有重複 id（放置表單不讀的那個）時按「放置」：零寫入、有訊息、打的值還在',
      [added(d0,await p.evaluate(DUMP)),f.refused,names(f.note,['placeValid']),f.v.placeOZ],[[],1,true,'2600']);
    // 面內邊長：change 送出也走同一道守門，打的長度留在欄位
    await p.focus(real('edgeLength0'));await p.keyboard.press('Control+A');await p.keyboard.type('1010');await clearToasts(p);await p.keyboard.press('Enter');await settle(p,700);
    f=await p.evaluate(FORM,['edgeLength0']);
    check(tag+' W62 窗格內有重複 id 時改邊長：零寫入、有訊息、打的長度還在',[added(d0,await p.evaluate(DUMP)),f.refused,f.v.edgeLength0],[[],1,'1010']);
    await p.evaluate(STRAYS_OFF);
    await p.focus(real('edgeLength0'));await p.keyboard.press('Control+A');await p.keyboard.type('1020');await p.keyboard.press('Enter');await settle(p,1500);
    lines=added(d0,await p.evaluate(DUMP));
    check(tag+' W63 重複消失後改邊長：寫入打的長度',lines.filter(l=>/^boundary 2 outline/.test(l)).map(l=>l.includes('1020,0')),[true]);
    d0=await p.evaluate(DUMP);
    f=await p.evaluate(FORM,['placeOZ']);
    if(f.v.placeOZ!=='2600')await p.fill(real('placeOZ'),'2600');
    await p.click(real('placeSubmit'));await settle(p,1800);
    lines=added(d0,await p.evaluate(DUMP)).filter(l=>/^placement /.test(l));
    check(tag+' W64 重複消失後按「放置」：寫入的原點 z＝打的 2600',lines.map(l=>/origin (-?\d+) (-?\d+) (-?\d+)/.exec(l)?.[3]),['2600']);
    check(tag+' W99 整頁沒有未攔截的錯誤',p.__errors,[]);
  }catch(e){fatal++;console.log('FATAL '+tag+' writes '+e.stack);}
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
    // 物件檢查器的按鈕走同一道守門：有重複 id 時「刪除」不送出；導覽用的「定位卡片」照常。
    // 用一個沒有人依賴的新面（面 2），基準上按「刪除」真的會刪掉它。
    await p.evaluate(async()=>{await emitLine('boundary 2 outline 0,0 1000,0 1000,1000 0,1000');await renderObjects();});await p.waitForTimeout(600);
    await p.evaluate(()=>selectObject('boundary',2));await p.waitForTimeout(500);await rightPanel(p,'#toggleRight');
    const dump=()=>p.evaluate(async()=>(await api('dump')).text);
    const refusedBy=()=>p.evaluate(()=>[...document.querySelectorAll('#toastRegion .toast.error span')].filter(e=>e.textContent.startsWith('這次操作沒有送出。')).length);
    const d0=await dump();
    await p.evaluate(()=>{const s=document.createElement('span');s.id='inspLocate';s.hidden=true;s.setAttribute('data-test-stray','');document.getElementById('inspectorContent').append(s);
      document.getElementById('toastRegion').replaceChildren();});
    await p.evaluate(()=>document.querySelector('#inspectorContent button#inspLocate').click());await p.waitForTimeout(300);
    const afterLocate=await refusedBy();
    await p.evaluate(()=>document.querySelector('#inspectorContent button#inspDelete').click());await p.waitForTimeout(1200);
    check(tag+' M9 物件檢查器有重複 id：「定位卡片」照常、「刪除」零寫入並說明、面 2 還在',
      [/^boundary 2 /m.test(d0),afterLocate,await refusedBy(),await dump()===d0],[true,0,1,true]);
    await p.evaluate(()=>{for(const e of document.querySelectorAll('[data-test-stray]'))e.remove();});
    await p.evaluate(()=>document.querySelector('#inspectorContent button#inspDelete')?.click());await p.waitForTimeout(1500);
    check(tag+' M10 重複消失後按「刪除」：面 2 刪掉了',/^boundary 2 /m.test(await dump()),false);
    check(tag+' M8 整頁沒有未攔截的錯誤',p.__errors,[]);
  }catch(e){fatal++;console.log('FATAL '+tag+' main '+e.stack);}
  await context.close();
}
(async()=>{
  const browser=await chromium.launch(process.env.GEOMETRY_CHROME?{executablePath:process.env.GEOMETRY_CHROME}:{});
  for(const [tag,viewport] of [['1400',{width:1400,height:900}],['390',{width:390,height:844}]]){
    if(!process.env.ONLY||process.env.ONLY==='face')await face(browser,tag,viewport);
    if(!process.env.ONLY||process.env.ONLY==='writes')await writes(browser,tag,viewport);
    if(!process.env.ONLY||process.env.ONLY==='main')await main(browser,tag,viewport);
  }
  await browser.close();
  console.log(JSON.stringify({passed,failed,fatal,total:passed+failed}));
  process.exitCode=failed||fatal?1:0;
})().catch(e=>{console.log('FATAL '+e.stack);process.exitCode=2;});
