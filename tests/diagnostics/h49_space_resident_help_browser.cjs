/* H4-9 B2 author diagnostic (real Chromium). Not a registered browser section or CI evidence;
 * the CI-level pin is SPACE_RESIDENT_HELP_* in tests/test_pf5_space_face.js.
 *
 * 🔒 UI 減重 2026-09-29: a work screen keeps at most 3 resident explanation blocks. This walk
 * opens 空間建模 in every state a user reaches without leaving it and lists EVERY rendered text
 * block of the dialog (whatever its class), then classifies each with the ledger below:
 *   explain  text that tells the user how the screen or the geometry works      — counts
 *   empty    an empty-state hint (「目前沒有…」「尚未…」)                         — counts
 *   state    a reading that changes with the model or the current view           — does not count
 *   status   role=status / role=alert / aria-live, errors and warnings           — does not count
 *   name     a heading, a field or control label, a tab, a step name             — does not count
 * A rendered block the ledger does not know fails the run: new text must be classified by a
 * person, never silently ignored. Blocks inside a collapsed <details> are not rendered.
 * Scrolled-out blocks of the current tab DO count (scrolling is not an operation that removes them).
 *
 *   APP_URL=http://127.0.0.1:PORT/ VW=1400 VH=900 node tests/diagnostics/h49_space_resident_help_browser.cjs --out DIR
 *   APP_URL=http://127.0.0.1:PORT/ VW=390  VH=844 node tests/diagnostics/h49_space_resident_help_browser.cjs --out DIR
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {chromium}=require('playwright');
const URL_=process.env.APP_URL;if(!URL_)throw Error('APP_URL is required (a service owned by this run)');
const VW=Number(process.env.VW||1400),VH=Number(process.env.VH||900),LIMIT=3;
const outAt=process.argv.indexOf('--out'),OUT=path.resolve(outAt>=0?process.argv[outAt+1]:path.join(os.tmpdir(),'h49-space-resident-help'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
// First match wins. [selector, kind, why]
const LEDGER=[
  ['[role=status],[role=status] *,[role=alert],[role=alert] *,.sm-missing,.sm-missing *','status','狀態列／錯誤與警告（🔒 明文不計）'],
  ['#smFinishFaceSource fieldset > legend','empty','RC 障礙欄的空態或選取提示；空態提示計入'],
  ['button,button *,summary,summary *,label,label *,select,option,[role=tab]','name','控制項、欄位與分頁的名稱'],
  ['h1,h1 *,h2,h2 *,h3,h3 *,.sm-eyebrow,.sm-steps *,.sm-field-label,.sm-wire-cube,.sm-model-symbol','name','標題、步驟名與裝飾符號'],
  ['#smLibraryPanel > header p','explain','模型庫的保存說明'],
  ['#smWelcome > p,#smWelcome > small','explain','歡迎畫面的流程說明'],
  ['.sm-library-empty > p','empty','模型庫空態提示（標題與此句同一塊）'],
  ['#smSourceSummary','empty','尚未選擇來源的空態提示（有來源時這個盒子只剩讀數子塊）'],
  ['#smSourceSummary > strong,#smSourceSummary > span','state','來源名稱與來源讀數'],
  ['#smSourceSummary > small','explain','已保存模型的修改方式說明'],
  ['#smTimberEmpty','empty','來源沒有角材的空態提示'],
  ['#smProjectionSummary,#smProjectionSummary > strong','state','已保存的投影定義讀數；未定義時是必做步驟的標題'],
  ['#smProjectionSummary > p','explain','投影框內的說明句'],
  ['#smProjectionHelp','explain','投影用途說明（方向相反時是同一塊的對齊提示）'],
  ['#smBoundarySummary,#smCommitSummary,#smPreviewDescription,#smViewDirection,#smResultBadge','state','隨設定、預覽結果或目前視角變動的讀數'],
  ['#smTimberReview,#smTimberReviewList *,#smProfileReview,#smProfileReview *,#smProfileReviewList *,#smTimberCandidates *,#smGeneratedFaces *','state','本次納入內容與各面的核對讀數'],
  ['#smSaveNotice','state','存檔狀態（三種文字隨專案是否已保存而變）'],
  ['.sm-metrics > div,.sm-metrics > div > span,.sm-metrics > div > strong','state','四個量體讀數與其名稱'],
  ['.sm-metrics small,.sm-gesture,.sm-display-options small,#smIdentityNote','explain','讀數定義、手勢、顯示與身分追蹤的說明'],
  ['#smFinishFaceSource .sm-source-summary *','state','所選模型面的來源讀數'],
  ['#smFinishFaceSource [data-sm-sfc-preview] *','state','按下「預覽新面」之後才出現的候選結果（操作結果，不是常駐）'],
  ['.sm-model-card *','state','模型庫每張卡的資料'],
  ['#projectBar *,#smVersion,#smModelCount','state','專案檔名、保存狀態、服務版本與數量'],
  ['.sm-guide *,#smGuideNotes *','explain','「操作說明與幾何定義」展開後的內容（預設收合，展開才會被列到）'],
  ['.sm-help','explain','其餘說明句一律計入'],
];
const R={viewport:[VW,VH],url:URL_,limit:LIMIT,checks:[],states:{}};
const check=(code,pass,evidence={})=>{R.checks.push({code,pass:!!pass,...evidence});console.log((pass?'PASS ':'FAIL ')+code+' '+JSON.stringify(evidence).slice(0,420));return !!pass;};
let page;
const until=async(expression,ms=30000)=>{const end=Date.now()+ms;while(Date.now()<end){if(await page.evaluate(expression).catch(()=>false))return true;await delay(150);}return false;};
async function click(selector){
  const box=await page.evaluate(s=>{const e=document.querySelector(s);if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2};},selector);
  if(!box)throw Error('missing '+selector);
  await page.mouse.click(box.x,box.y);await delay(350);
}
async function lessons(){
  for(let i=0;i<4;i++){const dismiss=await page.evaluate(()=>{const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='知道了'&&e.getClientRects().length)||document.querySelector('.guidance-dismiss');if(!b||!b.getClientRects().length)return false;b.click();return true;});if(!dismiss)break;await delay(250);}
}
// Every rendered text block of the dialog: the nearest block-level box around each run of text.
const blocks=ledger=>page.evaluate(ledger=>{
  const root=document.getElementById('smWorkspace');if(!root||!root.open)return null;
  const shown=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&e.getClientRects().length>0;
  const own=e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
  const blockOf=e=>{let b=e;while(b!==root&&/^(inline|contents)$/.test(getComputedStyle(b).display))b=b.parentElement;return b;};
  const name=n=>n.tagName.toLowerCase()+(n.id?'#'+n.id:typeof n.className==='string'&&n.className.trim()?'.'+n.className.trim().split(/\s+/).join('.'):'');
  const seen=new Set(),out=[];
  for(const e of root.querySelectorAll('*')){
    if(!own(e)||!shown(e))continue;
    const b=blockOf(e);if(seen.has(b))continue;seen.add(b);
    const text=(b.innerText||'').replace(/\s+/g,' ').trim();if(!text)continue;
    const r=b.getBoundingClientRect(),where=[];
    for(let n=b;n&&n!==root;n=n.parentElement){where.unshift(name(n));if(n.id)break;}
    const entry=ledger.find(([selector])=>b.matches(selector));
    out.push({where:where.join(' > '),kind:entry?entry[1]:'UNCLASSIFIED',why:entry?entry[2]:'',inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth,text:text.slice(0,140)});
  }
  return out;
},ledger);
async function measure(label){
  const tabs=VW>720?[null]:['#smTabPreview','#smTabSetup'];
  for(const tab of tabs){
    // The library panel has no tabs: measure it once.
    const tabbed=!tab||await page.evaluate(s=>{const e=document.querySelector(s);return !!e&&e.getClientRects().length>0;},tab);
    if(tab&&!tabbed&&tab!==tabs[0])continue;
    if(tab&&tabbed){await click(tab);await delay(300);}
    const list=await blocks(LEDGER),key=label+(tab&&tabbed?' / '+(tab==='#smTabPreview'?'3D 預覽':'設定與建立'):'');
    if(!list){check('SPACE_DIALOG_OPEN '+key,false,{});continue;}
    const counted=list.filter(b=>b.kind==='explain'||b.kind==='empty'),unknown=list.filter(b=>b.kind==='UNCLASSIFIED');
    R.states[key]={counted:counted.length,blocks:list};
    fs.mkdirSync(path.join(OUT,'screens'),{recursive:true});await page.screenshot({path:path.join(OUT,'screens',`${VW}-${key.replace(/[^\w一-鿿]+/g,'-')}.png`)});
    check('EVERY_BLOCK_CLASSIFIED '+key,unknown.length===0,{unknown:unknown.map(b=>b.where+' 「'+b.text.slice(0,40)+'」')});
    check('RESIDENT_HELP_AT_MOST_'+LIMIT+' '+key,counted.length<=LIMIT,{counted:counted.length,blocks:counted.map(b=>b.kind+' '+b.where+' 「'+b.text.slice(0,30)+'」')});
  }
  if(VW<=720&&await page.evaluate(()=>document.querySelector('#smTabSetup')?.getClientRects().length>0))await click('#smTabSetup');
}
const ready=()=>until("document.querySelector('#smWorkspace').open&&SpaceModelWorkspace.snapshot().phase==='ready'");
const openList=async()=>{if(await page.evaluate(()=>document.querySelector('#smReviewFaces')?.open===false))await click('#smReviewFaces summary');await delay(400);};
const openPane=async()=>{
  const id=await page.evaluate(()=>[...document.querySelectorAll('#smGeneratedFaces [data-sm-finish-face]')].at(-1)?.dataset.smFinishFace||null);
  if(!id)return false;
  await click(`[data-sm-finish-face="${id}"]`);return until("!!document.querySelector('[data-sm-sfc=\"name\"]')",60000);
};
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
  try{
    const context=await browser.newContext({viewport:{width:VW,height:VH},deviceScaleFactor:1});
    page=await context.newPage();R.errors=[];page.on('pageerror',e=>R.errors.push(String(e)));R.version=await browser.version();
    await page.goto(URL_,{waitUntil:'networkidle'});await until("connection.phase==='ready'");
    // Fixture: an empty scene with one placed face of the user's own.
    await page.evaluate(async()=>{resetSceneFocus();await setView3(false);for(const c of ['reset','line surface 311 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000']){const r=await apiRequest(c);if(!r.ok)throw Error(c+' '+JSON.stringify(r));}await renderObjects();});
    await lessons();
    await page.evaluate(()=>SpaceModelWorkspace.openLibrary());await until("document.querySelector('#smWorkspace').open");await delay(600);
    await measure('01 模型庫（空）');
    await click('#smBackToBuild');await delay(500);
    await measure('02 尚未選來源');
    await click('#smClose');await delay(400);
    await page.evaluate(()=>enterFocus('face',311));await delay(1200);await lessons();
    await page.evaluate(()=>{SpaceModelWorkspace.openCurrentFace();});await ready();await delay(700);
    await measure('03 自有面・投影未確認');
    await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
    await measure('04 自有面・可預覽');
    await click('#smPreview');await until("!document.querySelector('#smPreviewDetails').hidden",30000);await delay(1200);
    await measure('05 已預覽');
    await openList();
    await measure('06 已預覽・面清單展開');
    await page.evaluate(()=>{const c=document.querySelector('#smConfirmFaces');if(!c.checked)c.click();});await click('#smCreate');
    await until("!!SpaceModelWorkspace.snapshot().createdId",30000);await delay(1500);
    await measure('07 已建立');
    await openList();
    await measure('08 已建立・面清單展開');
    check('FINISH_PANE_OPENED 09',await openPane(),{});await delay(500);
    await measure('09 已建立・完成面面板開');
    // Fill every explicit choice with the first offered value and preview the candidate.
    for(const selector of ['[data-sm-sfc="kind"]','[data-sm-sfc="side"]',...[0,1,2,3].map(e=>`[data-sm-sfc-fixity="0:${e}"]`)]){await page.selectOption(selector,{index:1});await delay(150);}
    await click('[data-sm-sfc="name"]');await page.keyboard.type('頂面完成面');await delay(150);
    await click('[data-sm-sfc="retreat"]');await page.keyboard.type('30');await delay(150);
    await click('[data-sm-finish-preview]');
    check('FINISH_CANDIDATE_PREVIEWED 09b',await until("!!document.querySelector('[data-sm-sfc-preview]')",60000),{});await delay(400);
    await measure('09b 已建立・完成面候選已預覽');
    await click('#smLibrary');await delay(900);
    await measure('10 模型庫（有模型）');
    await click('[data-sm-open-model]');await delay(2200);
    await measure('11 已保存模型');
    await openList();
    await measure('12 已保存模型・面清單展開');
    check('FINISH_PANE_OPENED 13',await openPane(),{});await delay(500);
    await measure('13 已保存模型・完成面面板開');
    await click('[data-sm-finish-cancel]');await delay(400);
    await click('#smEditHeightButton');await until("!document.querySelector('#smHeightEditPanel').hidden",15000);await delay(500);
    await measure('14 修改已建立空間');
    await click('#smCancelHeightEdit');await delay(500);
    await click('#smOtherExamples > summary');await click('#smTryTimberFrame');
    check('TIMBER_EXAMPLE_LOADED 15',await until("SpaceModelWorkspace.snapshot().sourceKind==='example'&&SpaceModelWorkspace.snapshot().timberCandidates.length>0",30000),{});await delay(1500);
    await measure('15 角材骨架範例');
    await click('#smPreview');await until("!document.querySelector('#smPreviewDetails').hidden",30000);await delay(1500);await openList();
    await measure('16 角材骨架範例・已預覽・面清單展開');
    check('NO_PAGE_ERROR',R.errors.length===0,{errors:R.errors.slice(0,3)});
  }finally{await browser.close();}
})().catch(error=>{R.fatal=String(error&&error.stack||error);}).finally(()=>{
  fs.mkdirSync(OUT,{recursive:true});fs.writeFileSync(path.join(OUT,`h49-space-resident-help-${VW}.json`),JSON.stringify(R,null,1)+'\n');
  const failed=R.checks.filter(c=>!c.pass).map(c=>c.code);
  console.log('CHECKS',R.checks.length,'FAILED',failed.length,R.fatal||'');
  process.exitCode=failed.length||R.fatal?1:0;
});
