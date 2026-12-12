'use strict';
/* #577 檢查器同窗格重複 id 守門：真 App、真原生服務、真 renderFaceInspector／renderInspector。
 * 獨立 Playwright 驗證，不是 CI suite；只對專用服務跑（會換掉服務上的專案）。
 *   GEOMETRY_TEST_URL=http://127.0.0.1:18877/ node tests/integration/inspector_duplicate_guard_browser.cjs
 * 兩種寬度（1400×900、390×844，deviceScaleFactor 1）各跑一輪，每輪新 context。
 *
 * 依據：D56（公理層.md:1169–1176，LF）原始輸入照原樣保存；D53（:1137–1144）表單原字串；
 * I65（:2104–2116）重畫不是寫入時點。同一窗格出現兩個同名欄位時，重畫還原若照 id 寫回，
 * 第二份的值會靜默蓋掉使用者在唯一欄位打的字。這裡以「注入第二份同名欄位」模擬 renderer
 * 缺陷（R07 第八輪零房間第二份編輯區就是這一型），驗：
 *   - 拒絕並指出窗格與 id（INSPECTOR_DUPLICATE_ID）；
 *   - 拒絕前不寫任何東西：窗格 HTML 逐字不變（含邊長欄位的 data-edge-suppress），使用者打的值不變；
 *   - 拿掉第二份後重畫恢復正常：打的值保留，新的邊長欄位沒有殘留的 suppress。
 * 另驗一般重畫（不注入）保留打字值、窗格內沒有重複 id、沒有水平溢出、整頁沒有未攔截的 INSPECTOR_* 錯誤。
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
/* 在窗格內注入同名第二份，呼叫產品的重畫，量拒絕與副作用；結束時不拿掉注入，由呼叫方決定。 */
const DUPLICATE_PROBE=([paneId,selector,value,render])=>{
  const pane=document.getElementById(paneId),first=pane.querySelector(selector);
  const second=first.cloneNode(true);second.value=value;first.parentElement.append(second);
  const before=pane.innerHTML;let error=null;
  try{window[render]();}catch(e){error=String(e&&e.message||e);}
  const fields=[...pane.querySelectorAll('#'+CSS.escape(first.id))];
  return {id:first.id,error,count:fields.length,firstValue:first.value,sameNode:fields[0]===first,htmlUnchanged:pane.innerHTML===before};
};
const RECOVER=([paneId,id,render])=>{
  const pane=document.getElementById(paneId);const fields=[...pane.querySelectorAll('#'+CSS.escape(id))];
  fields.slice(1).forEach(f=>f.remove());let error=null;
  try{window[render]();}catch(e){error=String(e&&e.message||e);}
  const now=[...pane.querySelectorAll('#'+CSS.escape(id))];
  return {error,count:now.length,value:now[0]?.value??null,
    suppressed:[...pane.querySelectorAll('input[data-edge-len]')].filter(i=>i.dataset.edgeSuppress==='1').map(i=>i.id)};
};
const PANE_STATE=paneId=>{
  const pane=document.getElementById(paneId),ids=[...pane.querySelectorAll('[id]')].map(e=>e.id);
  return {duplicates:[...new Set(ids.filter((x,i)=>ids.indexOf(x)!==i))],overflow:document.documentElement.scrollWidth>innerWidth};
};
async function face(browser,tag,viewport){
  const {context,p}=await openExample(browser,viewport);
  try{
    await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(300);
    await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter');await p.waitForTimeout(1500);await lesson(p);
    await rightPanel(p,'#workspaceToggleRight');
    await p.evaluate(()=>fiShowTab('timber'));await p.waitForTimeout(500);
    check(tag+' F0 面檢查器有角材截面 A 欄位與邊長欄位',await p.evaluate(()=>{const pane=document.getElementById('faceInspectorContent');
      return [!!pane.querySelector('#tbA'),pane.querySelectorAll('input[data-edge-len]').length>0];}),[true,true]);
    await p.fill('#faceInspectorContent #tbA','123');
    const normal=await p.evaluate(()=>{renderFaceInspector();return document.querySelector('#faceInspectorContent #tbA').value;});
    check(tag+' F1 一般重畫保留打字值',normal,'123');
    const state=await p.evaluate(PANE_STATE,'faceInspectorContent');
    check(tag+' F2 面檢查器內沒有重複 id',state.duplicates,[]);
    check(tag+' F3 沒有水平溢出',state.overflow,false);
    const g=await p.evaluate(DUPLICATE_PROBE,['faceInspectorContent','#tbA','999','renderFaceInspector']);
    check(tag+' F4 唯一欄位不被同名第二份的值覆寫',[g.firstValue,g.sameNode],['123',true]);
    check(tag+' F5 拒絕並指出窗格與 id',!!g.error&&/INSPECTOR_DUPLICATE_ID/.test(g.error)&&g.error.includes('faceInspectorContent')&&g.error.includes('tbA'),true);
    check(tag+' F6 拒絕前不寫窗格（HTML 逐字不變，含邊長 suppress）',g.htmlUnchanged,true);
    const r=await p.evaluate(RECOVER,['faceInspectorContent','tbA','renderFaceInspector']);
    check(tag+' F7 拿掉第二份後重畫恢復：保留打字值、沒有殘留 suppress',[r.error,r.count,r.value,r.suppressed],[null,1,'123',[]]);
    check(tag+' F8 整頁沒有未攔截的 INSPECTOR_* 錯誤',p.__errors.filter(e=>/INSPECTOR_/.test(e)),[]);
  }catch(e){fatal++;console.log('FATAL '+tag+' face '+e.stack);}
  await context.close();
}
async function main(browser,tag,viewport){
  const {context,p}=await openExample(browser,viewport);
  try{
    await p.click('.ocard[data-kind="boundary"][data-id="1"]');await p.waitForTimeout(500);await lesson(p);
    await rightPanel(p,'#toggleRight');
    const edge=await p.evaluate(()=>{const i=document.querySelector('#inspectorContent input[data-edge-len]');return i?{id:i.id,value:i.value}:null;});
    check(tag+' M0 物件檢查器有邊長欄位',!!edge?.id,true);
    if(!edge?.id)return;
    const typed=String(Number(edge.value)+7);
    await p.fill('#inspectorContent #'+edge.id,typed);
    const normal=await p.evaluate(id=>{renderInspector();return document.querySelector('#inspectorContent #'+id).value;},edge.id);
    check(tag+' M1 一般重畫保留打字值（未送出的邊長）',normal,typed);
    check(tag+' M2 物件檢查器內沒有重複 id',(await p.evaluate(PANE_STATE,'inspectorContent')).duplicates,[]);
    const g=await p.evaluate(DUPLICATE_PROBE,['inspectorContent','#'+edge.id,'1','renderInspector']);
    check(tag+' M3 唯一欄位不被同名第二份的值覆寫',[g.firstValue,g.sameNode],[typed,true]);
    check(tag+' M4 拒絕並指出窗格與 id',!!g.error&&/INSPECTOR_DUPLICATE_ID/.test(g.error)&&g.error.includes('inspectorContent')&&g.error.includes(edge.id),true);
    check(tag+' M5 拒絕前不寫窗格（HTML 逐字不變，含邊長 suppress）',g.htmlUnchanged,true);
    const r=await p.evaluate(RECOVER,['inspectorContent',edge.id,'renderInspector']);
    check(tag+' M6 拿掉第二份後重畫恢復：保留打字值、沒有殘留 suppress',[r.error,r.count,r.value,r.suppressed],[null,1,typed,[]]);
    check(tag+' M7 整頁沒有未攔截的 INSPECTOR_* 錯誤',p.__errors.filter(e=>/INSPECTOR_/.test(e)),[]);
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
