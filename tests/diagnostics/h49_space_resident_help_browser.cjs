/* H4-9 B2 author diagnostic (real Chromium). Not a registered browser section or CI evidence;
 * the CI-level pins are SPACE_RESIDENT_HELP_* in tests/test_pf5_space_face.js.
 *
 * 🔒 UI 減重 2026-09-29: a work screen keeps at most 3 resident explanation blocks.
 * Counting rule (one rule, used by the ledger below and by BACKLOG):
 *   resident   = rendered in the default state, i.e. without the user expanding any <details>.
 *                #smTimberSettings is open by default, so its content is resident. Content of a
 *                <details> the walk itself expanded is listed as `opened` and never counted;
 *                content of a <details> the PRODUCT expanded is counted and fails
 *                NO_DETAILS_OPENED_BY_PRODUCT.
 *   explain    text that tells the user how the screen or the geometry works      — counts
 *   empty      an empty-state hint (「目前沒有…」「尚未…」)                         — counts
 *   state      a reading that changes with the model or the current view           — does not count,
 *              BUT a reading followed by a fixed explanation sentence counts as `explain`
 *              (each reading below carries the exact forms it may take)
 *   status     role=status / role=alert, errors and warnings                       — does not count
 *   name       a heading, a field or control label, a tab, a step name             — does not count
 * #smSaveNotice, #smBoundarySummary and the finish-candidate content shown after 「預覽新面」 do not count.
 * A rendered block the ledger does not know fails the run: new text must be classified by a
 * person, never silently ignored. Scrolled-out blocks of the current tab DO count.
 *
 *   APP_URL=http://127.0.0.1:PORT/ VW=1400 VH=900 node tests/diagnostics/h49_space_resident_help_browser.cjs --out DIR
 *   APP_URL=http://127.0.0.1:PORT/ VW=390  VH=844 node tests/diagnostics/h49_space_resident_help_browser.cjs --out DIR
 *   PARTS=main,extra,recon,profile,combo (default: all) selects groups of states.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {chromium}=require('playwright');
const URL_=process.env.APP_URL;if(!URL_)throw Error('APP_URL is required (a service owned by this run)');
const VW=Number(process.env.VW||1400),VH=Number(process.env.VH||900),LIMIT=3;
const PARTS=(process.env.PARTS||'main,extra,recon,profile,combo').split(',');
const outAt=process.argv.indexOf('--out'),OUT=path.resolve(outAt>=0?process.argv[outAt+1]:path.join(os.tmpdir(),'h49-space-resident-help'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
// <details> the product renders open before the user does anything. Their content is resident.
// (source-inspector.js opens 「保存角材料單」 itself when a saved model with timbers is shown.)
const DEFAULT_OPEN=['smTimberSettings','source-inspector inspector-block'];
// First match wins. [selector, kind, why, every form a reading may take (source of a RegExp; optional)]
const LEDGER=[
  ['details.source-inspector [data-model-schedule] > p:last-of-type','explain','保存快照料單的固定操作說明（容器是 role=status，這一句仍是說明）'],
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
  ['#smReconstructionEntry','explain','房間重建入口的供值與核對說明'],
  ['#smHeightEditSummary','explain','修改牆高的範圍說明'],
  ['#smBoundarySummary,#smSaveNotice','state','邊界選取讀數、存檔狀態（協調者裁定不計）'],
  ['#smCommitSummary,#smResultBadge,#smReconstructionSummary','state','隨設定或預覽結果變動的讀數'],
  ['#smViewDirection','state','目前視角讀數','^(立體檢視。|俯視：沿 −Z 看，來源 U 軸朝右。|仰視：沿 \\+Z 看，來源 U 軸朝右。|正視：沿 \\+Y 看，\\+Z 朝上。)$'],
  ['#smProfileUnavailable','state','拉伸件已定位／未定位數','^已定位拉伸件 \\d+ 條；未定位 \\d+ 條。$'],
  ['#smTimberReview','state','本次納入角材數','^(本次納入 \\d+ 支角材。|本次未納入角材。|本次組合已有面，未納入角材。)$'],
  ['#smProfileReview','state','本次納入拉伸件數與材料量（R59：總量須標明未扣重疊）','^本次納入 \\d+ 條拉伸件，共 \\d+ 個構件；材料量 \\d+ mm³（未扣拉伸件間重疊）。$'],
  ['#smPreviewDescription','state','預覽結果讀數','^(僅依本次已定資料的條件結果；仍有未納入的待補／待核對欄位。)?共 \\d+ 個面(，牆底 -?\\d+ mm、牆頂 -?\\d+ mm)?。(邊界已封閉。|可建立部分空間；尚未封閉，因此沒有確定的內部體積。)$'],
  ['#smTimberReviewList *,#smProfileReview *,#smProfileReviewList *,#smTimberCandidates *,#smProfileCandidates *,#smGeneratedFaces *','state','本次納入內容與各面的核對讀數'],
  ['.sm-metrics > div,.sm-metrics > div > span,.sm-metrics > div > strong','state','四個量體讀數與其名稱'],
  ['.sm-metrics small,.sm-gesture,.sm-display-options small,#smIdentityNote','explain','讀數定義、手勢、顯示與身分追蹤的說明'],
  ['#smFinishFaceSource .sm-source-summary *','state','所選模型面的來源讀數'],
  ['#smFinishFaceSource [data-sm-sfc-preview] *','state','按下「預覽新面」之後才出現的候選結果（操作結果，不是常駐）'],
  ['.sm-model-card *','state','模型庫每張卡的資料'],
  ['#projectBar *,#smVersion,#smModelCount','state','專案檔名、保存狀態、服務版本與數量'],
  ['.sm-guide *,#smGuideNotes *','explain','「操作說明與幾何定義」的內容（預設收合）'],
  ['.sm-help','explain','其餘說明句一律計入'],
];
// Every sentence that left a resident place must still be readable in the collapsed guide.
const MOVED=['孔洞不自動當成門窗或柱。選擇貫通孔會明確生成孔邊內壁。','已定位拉伸件均需逐條明選；未定位的沒有世界位置，不能納入。','切換視角只改視角，不改幾何。',
  '空間體積、扣除後淨空與材料量分別呈現。','參考包絡不計材料，原位置不隨牆高改變。未檢查碰撞、貼合或包含。','頂面僅在檢視中隱藏，幾何仍保留。'];
const DESCRIBED={smHoles:'smHolesHelp',smIncludeTimbers:'smTimberHelp',smProfileCandidates:'smTimberHelp',smProfileReview:'smTimberReviewHelp',smTimberReview:'smTimberReviewHelp',smCanvas:'smGestureHelp',smActivateIdentity:'smIdentityNote',smBottom:'smBottomHelp',smHeight:'smHeightHelp'};
const R={viewport:[VW,VH],url:URL_,limit:LIMIT,parts:PARTS,checks:[],notes:[],states:{}};
const check=(code,pass,evidence={})=>{R.checks.push({code,pass:!!pass,...evidence});console.log((pass?'PASS ':'FAIL ')+code+' '+JSON.stringify(evidence).slice(0,420));return !!pass;};
const note=(code,evidence)=>{R.notes.push({code,...evidence});console.log('NOTE '+code+' '+JSON.stringify(evidence).slice(0,900));};
let page;const userOpened=new Set();
const until=async(expression,ms=30000)=>{const end=Date.now()+ms;while(Date.now()<end){if(await page.evaluate(expression).catch(()=>false))return true;await delay(150);}return false;};
// A real pointer click. A click on a <summary> is the user expanding or collapsing that <details>.
async function click(selector){
  const box=await page.evaluate(s=>{const e=document.querySelector(s);if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect(),d=e.closest('summary')?.parentElement;
    return {x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,details:d?d.id||d.className:null};},selector);
  if(!box||!box.w)throw Error('missing/hidden '+selector);
  await page.mouse.click(box.x,box.y);await delay(350);
  if(box.details){if(await page.evaluate(s=>document.querySelector(s).closest('details').open,selector))userOpened.add(box.details);else userOpened.delete(box.details);}
}
async function fill(selector,text){await click(selector);await page.keyboard.press('Control+A');await page.keyboard.type(String(text));await page.keyboard.press('Tab');await delay(150);}
async function lessons(){
  for(let i=0;i<5;i++){const dismiss=await page.evaluate(()=>{const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='知道了'&&e.getClientRects().length)||document.querySelector('.guidance-dismiss');if(!b||!b.getClientRects().length)return false;b.click();return true;});if(!dismiss)break;await delay(250);}
}
// Every rendered text block of the dialog: the nearest block-level box around each run of text.
const blocks=()=>page.evaluate(({ledger,defaultOpen,userOpened})=>{
  const root=document.getElementById('smWorkspace');if(!root||!root.open)return null;
  const shown=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&e.getClientRects().length>0;
  const own=e=>[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
  const blockOf=e=>{let b=e;while(b!==root&&/^(inline|contents)$/.test(getComputedStyle(b).display))b=b.parentElement;return b;};
  const name=n=>n.tagName.toLowerCase()+(n.id?'#'+n.id:typeof n.className==='string'&&n.className.trim()?'.'+n.className.trim().split(/\s+/).join('.'):'');
  const key=d=>d.id||d.className;
  const seen=new Set(),out=[],small=[];
  for(const e of root.querySelectorAll('*')){
    if(e.closest('svg,canvas,script,style')||!own(e)||!shown(e))continue;
    // Rendered text only: a text run with a real box (compact labels hide their source text at 0px).
    const painted=[...e.childNodes].some(n=>{if(n.nodeType!==3||!n.textContent.trim())return false;const range=document.createRange();range.selectNodeContents(n);return [...range.getClientRects()].some(r=>r.width>0&&r.height>0);});
    const size=parseFloat(getComputedStyle(e).fontSize);
    if(painted&&size<11)small.push({where:name(e),font:size,text:(e.textContent||'').trim().slice(0,40)});
    const b=blockOf(e);if(seen.has(b))continue;seen.add(b);
    const text=(b.innerText||'').replace(/\s+/g,' ').trim();if(!text)continue;
    const r=b.getBoundingClientRect(),where=[];
    for(let n=b;n&&n!==root;n=n.parentElement){where.unshift(name(n));if(n.id)break;}
    // The <details> around the block; a <summary> is not inside its own <details> for this purpose.
    const around=[],summary=b.closest('summary');
    for(let d=b.parentElement?.closest('details');d;d=d.parentElement?.closest('details'))if(!summary||summary.parentElement!==d)around.push(key(d));
    const extra=around.filter(k=>!defaultOpen.includes(k)),auto=extra.filter(k=>!userOpened.includes(k));
    const entry=ledger.find(([selector])=>b.matches(selector));
    let kind=entry?entry[1]:'UNCLASSIFIED',why=entry?entry[2]:'';
    if(entry&&entry[3]&&!new RegExp(entry[3]).test(text)){kind='explain';why='讀數後面接了固定說明句（'+entry[2]+'）';}
    if(extra.length&&!auto.length){why='使用者自己展開的收合區（'+extra.join('、')+'）內容，不是常駐；原分類 '+kind;kind='opened';}
    out.push({where:where.join(' > '),kind,why,auto,inView:r.bottom>0&&r.top<innerHeight&&r.right>0&&r.left<innerWidth,text:text.slice(0,160)});
  }
  // Readings are checked wherever they are, expanded or not.
  const impure=[];
  for(const [selector,,why,forms] of ledger){if(!forms)continue;
    for(const e of root.querySelectorAll(selector)){const text=(e.textContent||'').replace(/\s+/g,' ').trim();if(text&&!e.hidden&&!new RegExp(forms).test(text))impure.push({where:name(e),why,text:text.slice(0,160)});}}
  return {blocks:out,small,impure,open:[...root.querySelectorAll('details[open]')].filter(d=>d.getClientRects().length).map(key)};
},{ledger:LEDGER,defaultOpen:DEFAULT_OPEN,userOpened:[...userOpened]});
async function measure(label){
  const tabs=VW>720?[null]:['#smTabPreview','#smTabSetup'];
  for(const tab of tabs){
    // The library panel has no tabs: measure it once.
    const tabbed=!tab||await page.evaluate(s=>{const e=document.querySelector(s);return !!e&&e.getClientRects().length>0;},tab);
    if(tab&&!tabbed&&tab!==tabs[0])continue;
    if(tab&&tabbed){await click(tab);await delay(300);}
    const data=await blocks(),key=label+(tab&&tabbed?' / '+(tab==='#smTabPreview'?'3D 預覽':'設定與建立'):'');
    if(!data){check('SPACE_DIALOG_OPEN '+key,false,{});continue;}
    const counted=data.blocks.filter(b=>b.kind==='explain'||b.kind==='empty'),unknown=data.blocks.filter(b=>b.kind==='UNCLASSIFIED'),auto=[...new Set(data.blocks.flatMap(b=>b.auto))];
    R.states[key]={counted:counted.length,userOpened:[...userOpened],...data};
    fs.mkdirSync(path.join(OUT,'screens'),{recursive:true});await page.screenshot({path:path.join(OUT,'screens',`${VW}-${key.replace(/[^\w一-鿿]+/g,'-').slice(0,80)}.png`)});
    check('EVERY_BLOCK_CLASSIFIED '+key,unknown.length===0,{unknown:unknown.map(b=>b.where+' 「'+b.text.slice(0,40)+'」')});
    check('RESIDENT_HELP_AT_MOST_'+LIMIT+' '+key,counted.length<=LIMIT,{counted:counted.length,blocks:counted.map(b=>b.kind+' '+b.where+' 「'+b.text.slice(0,30)+'」')});
    check('READINGS_CARRY_NO_FIXED_SENTENCE '+key,data.impure.length===0,{impure:data.impure.map(b=>b.where+' 「'+b.text.slice(0,70)+'」')});
    check('TEXT_AT_LEAST_11PX '+key,data.small.length===0,{small:data.small.slice(0,4)});
    check('NO_DETAILS_OPENED_BY_PRODUCT '+key,auto.length===0,{auto,open:data.open});
  }
  if(VW<=720&&await page.evaluate(()=>document.querySelector('#smTabSetup')?.getClientRects().length>0))await click('#smTabSetup');
}
const ready=()=>until("document.querySelector('#smWorkspace').open&&SpaceModelWorkspace.snapshot().phase==='ready'");
const previewed=()=>until("SpaceModelWorkspace.snapshot().phase==='preview'&&!document.querySelector('#smPreviewDetails').hidden",45000);
const openList=async()=>{if(await page.evaluate(()=>document.querySelector('#smReviewFaces')?.open===false))await click('#smReviewFaces > summary');await delay(400);};
const closeList=async()=>{if(await page.evaluate(()=>document.querySelector('#smReviewFaces')?.open===true))await click('#smReviewFaces > summary');await delay(300);};
const openPane=async()=>{
  const id=await page.evaluate(()=>[...document.querySelectorAll('#smGeneratedFaces [data-sm-finish-face]')].at(-1)?.dataset.smFinishFace||null);
  if(!id)return false;
  await click(`[data-sm-finish-face="${id}"]`);return until("!!document.querySelector('[data-sm-sfc=\"name\"]')",60000);
};
const scene=async lines=>{
  await page.evaluate(async lines=>{resetSceneFocus();await setView3(false);for(const c of ['reset',...lines.map(l=>'line '+l)]){const r=await apiRequest(c);if(!r.ok)throw Error(c+' '+JSON.stringify(r));}await renderObjects();},lines);
  await delay(300);await lessons();
};
const newProject=()=>page.evaluate(async()=>{if(!await ReferenceWorkspace.newProject())throw Error('new project rejected');});
const closeSpace=async()=>{if(await page.evaluate(()=>document.getElementById('smWorkspace').open)){await click('#smClose');await delay(400);}};
const enterFace=async id=>{await page.evaluate(id=>enterFocus('face',id),id);await delay(1200);await lessons();};
const openFace=async id=>{await closeSpace();await enterFace(id);await page.evaluate(()=>{SpaceModelWorkspace.openCurrentFace();});await ready();await delay(700);};
const create=async()=>{await page.evaluate(()=>{const c=document.querySelector('#smConfirmFaces');if(!c.checked)c.click();});await click('#smCreate');};
// 舊模型：the saved project loses its projection definitions, as a v2 project file has them, and is imported again.
const toLegacy=()=>page.evaluate(async()=>{
  const original=window.showSaveFilePicker;let bytes=null,closed=false;
  window.showSaveFilePicker=async()=>({name:'h49.gcanvas',createWritable:async()=>({write:async b=>{bytes=new Uint8Array(b instanceof Blob?await b.arrayBuffer():b);},close:async()=>{closed=true;},abort:async()=>{}})});
  try{document.querySelector('#projectBar [data-project-action="save"]').click();for(let i=0;i<100&&!closed;i++)await new Promise(r=>setTimeout(r,100));}finally{window.showSaveFilePicker=original;}
  if(!bytes)return {saved:false};
  const entries=fflate.unzipSync(bytes),manifest=JSON.parse(new TextDecoder().decode(entries['manifest.json']));
  manifest.format='geometry-canvas/2';delete manifest.faceProjections;for(const m of manifest.models)delete m.source.projection;
  entries['manifest.json']=new TextEncoder().encode(JSON.stringify(manifest));let error='';
  try{await ReferenceWorkspace.importBytes(fflate.zipSync(entries),'legacy-model-v2');}catch(e){error=String(e.message||e);}
  return {saved:true,error,models:ReferenceWorkspace.getSpaceModels().length};});
const part=async(name,action)=>{
  if(!PARTS.includes(name))return;
  try{userOpened.clear();await page.goto(URL_,{waitUntil:'networkidle'});await until("connection.phase==='ready'");await action();}
  catch(error){check('PART_'+name.toUpperCase()+'_COMPLETED',false,{error:String(error&&error.stack||error).slice(0,700)});await page.screenshot({path:path.join(OUT,`${VW}-${name}-ERROR.png`)}).catch(()=>{});}
};
const HOLE='outline 0,0 4000,0 4000,3000 0,3000 hole 3000,1000 3500,1000 3500,1500 3000,1500',PLAIN='outline 0,0 4000,0 4000,3000 0,3000';
const TIMBER_FACE=['boundary 1 outline 0,0 4000,0 4000,5000 0,5000','placement 1 on boundary 1 origin 0 0 0 u +x v +y','timber 0 27 33 role boundary','place 0 on 1 at-face e0 +u +n'];
// 房間重建：one record with a confirmed bottom and height, adopted for the face in focus.
const adoptRoomData=async()=>{
  if(await page.evaluate(()=>innerWidth<=900&&!document.body.classList.contains('drawer-right-open')))await page.evaluate(()=>document.getElementById('workspaceToggleRight').click());await delay(400);
  await page.evaluate(()=>fiShowTab('underlay'));await delay(400);
  if(!await page.evaluate(()=>document.querySelector('#rdPanel').open))await page.evaluate(()=>{document.querySelector('#rdPanel > summary').click();});await delay(300);
  await click('#rdAdd');await delay(300);
  await page.selectOption('#rdBottomUnit','mm');await fill('#rdBottomRaw','-37');await click('#rdConfirmBottom');
  await page.selectOption('#rdBottomBasis','world-z');await click('#rdConfirmBottom');
  await page.selectOption('#rdHeightUnit','cm');await fill('#rdHeightRaw','253.1');await click('#rdConfirmHeight');
  await click('#rdAdopt');
  const adopted=await until("SpaceModelWorkspace.snapshot().phase==='ready'&&document.querySelector('#smWorkspace').open",30000);await delay(700);
  return adopted&&await page.evaluate(()=>!document.getElementById('smReconstructionEntry').hidden);
};
// 房間重建 asks for the floor and ceiling purposes, which live in a collapsed section: the user
// expands it, chooses, and collapses it again.
const chooseReconstructionPurposes=async()=>{
  await click('#smBoundaryAdvanced > summary');
  await page.selectOption('#smFloor','none');await page.selectOption('#smCeiling','calculation-cap');
  await page.evaluate(()=>{const c=document.getElementById('smReconstructionSubset');if(!c.hidden&&!c.checked)c.click();});await delay(400);
};
// One section profile with two members and `runs` positioned runs (world frame), made through the real workspace.
const profileRuns=async(runs=1)=>{
  const settled=()=>until("!document.getElementById('spClose').disabled&&document.getElementById('spPreview').disabled&&!ReferenceWorkspace.busy",30000);
  const accept=async()=>{await click('#spPreview');await until("!document.getElementById('spImpact').hidden&&!document.getElementById('spConfirm').disabled",30000);await click('#spConfirm');await settled();};
  await page.evaluate(()=>{document.getElementById('btnCreateObject').click();});await delay(300);await page.evaluate(()=>{document.getElementById('btnNewSectionProfile').click();});
  await until("document.getElementById('sectionProfileWorkspace').open");await delay(800);await lessons();
  await fill('#spName','L 形斷面');await accept();
  for(const [u,v,o] of [[0,0,'A-u'],[373,0,'A-u']]){await click('#spNewMember');await fill('#spAValue','27');await fill('#spBValue','33');await fill('#spU',u);await fill('#spV',v);await page.selectOption('#spOrientation',o);await accept();}
  await click('#spNewRun');await page.selectOption('#spPlacement','advanced');for(const [i,value] of [1000,2000,2700].entries())await fill('#spOrigin'+i,value);
  await page.selectOption('#spN','+Y');await page.selectOption('#spVAxis','-Z');await accept();
  if(runs>1){await click('#spNewRun');await fill('#spLengthValue','1000');await accept();}
  await click('#spClose');await delay(500);
};
const chooseRun=()=>page.evaluate(()=>{const c=document.querySelector('[data-sm-profile-run]');c.scrollIntoView();if(!c.checked)c.click();});
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
  try{
    const context=await browser.newContext({viewport:{width:VW,height:VH},deviceScaleFactor:1});
    page=await context.newPage();R.errors=[];page.on('pageerror',e=>R.errors.push(String(e).slice(0,300)));page.on('dialog',d=>d.accept());R.version=await browser.version();
    // ---- one placed face of the user's own, from the empty library to a saved model ----
    await part('main',async()=>{
      await scene(['surface 311 origin 0 0 2500 u +x v +y '+PLAIN]);
      await page.evaluate(()=>SpaceModelWorkspace.openLibrary());await until("document.querySelector('#smWorkspace').open");await delay(600);
      await measure('01 模型庫（空）');
      await click('#smBackToBuild');await delay(500);
      await measure('02 尚未選來源');
      await openFace(311);
      await measure('03 自有面・投影未確認');
      await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
      await measure('04 自有面・可預覽');
      await click('#smPreview');check('PREVIEWED 05',await previewed(),{});await delay(1200);
      await measure('05 已預覽');
      for(const view of ['top','bottom','front','iso']){if(VW<=720)await click('#smTabPreview');await click(`[data-sm-view="${view}"]`);await delay(250);
        note('VIEW_READING',{view,text:await page.evaluate(()=>document.getElementById('smViewDirection').textContent)});await measure('05 已預覽・'+view+' 視角');}
      await openList();
      await measure('06 已預覽・面清單展開');
      await create();await until("!!SpaceModelWorkspace.snapshot().createdId",30000);await delay(1500);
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
      // 舊模型：the saved record loses its projection definition, as a v2 project file has it, and is reopened.
      await closeSpace();
      const legacy=await toLegacy();
      await delay(800);await lessons();
      await page.evaluate(()=>SpaceModelWorkspace.openLibrary());await until("document.querySelector('#smWorkspace').open");await delay(700);
      if(await page.evaluate(()=>!!document.querySelector('[data-sm-open-model]'))){await click('[data-sm-open-model]');await delay(2200);}
      const legacyShown=await page.evaluate(()=>document.querySelector('#smProjectionSummary')?.innerText||'');
      if(check('LEGACY_MODEL_SHOWN 17',/舊模型/.test(legacyShown),{...legacy,summary:legacyShown.slice(0,80)})){
        await measure('17 舊模型（未保存投影定義）');
        await click('#smEditHeightButton');await delay(700);await measure('17c 舊模型・修改牆高');await click('#smCancelHeightEdit');await delay(400);
      }
      await click('#smLibrary');await delay(600);await click('#smBackToBuild');await delay(500);
      await click('#smOtherExamples > summary');await click('#smTryTimberFrame');
      check('TIMBER_EXAMPLE_LOADED 15',await until("SpaceModelWorkspace.snapshot().sourceKind==='example'&&SpaceModelWorkspace.snapshot().timberCandidates.length>0",30000),{});await delay(1500);
      await measure('15 角材骨架範例');
      await click('#smPreview');check('PREVIEWED 16',await previewed(),{});await delay(1500);
      await measure('16 角材骨架範例・已預覽');
      await openList();
      await measure('16b 角材骨架範例・已預覽・面清單展開');
      // 組合既有面：the mode selector is inside 「其他建模方式與來源放置」, which the user expands and collapses again.
      await click('#smSourceAdvanced > summary');await page.selectOption('#smMode','faces');await delay(1500);
      await measure('18 組合既有面（其他建模方式展開）');
      await click('#smSourceAdvanced > summary');
      await measure('18b 組合既有面（收合區收回）');
      // Keyboard: the collapsed guide opens with Enter and holds every sentence that left a resident place.
      const before=await page.evaluate(()=>{const g=document.querySelector('#smWorkspace .sm-guide');g.querySelector('summary').focus();return {open:g.open,focused:document.activeElement===g.querySelector('summary')};});
      await page.keyboard.press('Enter');await delay(300);userOpened.add('sm-guide');
      const guide=await page.evaluate(()=>{const g=document.querySelector('#smWorkspace .sm-guide');return {open:g.open,ids:[...g.querySelectorAll('#smGuideNotes > *')].map(e=>e.id||e.tagName),hidden:[...g.querySelectorAll('#smGuideNotes > *')].filter(e=>e.hidden).map(e=>e.id),
        text:[...g.querySelectorAll('#smGuideNotes > *')].filter(e=>!e.hidden).map(e=>e.innerText).join('\n')+'\n'+g.innerText};});
      check('GUIDE_OPENS_BY_KEYBOARD',before.open===false&&before.focused&&guide.open===true,{before,ids:guide.ids,hiddenInside:guide.hidden});
      check('MOVED_SENTENCES_READABLE_IN_GUIDE',MOVED.every(sentence=>guide.text.includes(sentence)),{missing:MOVED.filter(sentence=>!guide.text.includes(sentence))});
      const described=await page.evaluate(map=>Object.entries(map).filter(([id,target])=>{const e=document.getElementById(id),t=document.getElementById(target);return !e||!t||!(e.getAttribute('aria-describedby')||'').split(/\s+/).includes(target)||!t.textContent.trim();}).map(([id])=>id),DESCRIBED);
      const dangling=await page.evaluate(()=>[...document.querySelectorAll('#smWorkspace [aria-describedby]')].flatMap(e=>e.getAttribute('aria-describedby').split(/\s+/).filter(id=>id&&!document.getElementById(id)).map(id=>(e.id||e.tagName)+'→'+id)));
      check('MOVED_SENTENCES_STAY_DESCRIPTIONS',described.length===0&&dangling.length===0,{missing:described,dangling});
      R.guideText=guide.text;
      await measure('19 「操作說明與幾何定義」已展開（使用者操作）');
      await page.keyboard.press('Enter');await delay(200);userOpened.delete('sm-guide');
    });
    // ---- a non-horizontal face, a face with a hole, an open boundary ----
    await part('extra',async()=>{
      await scene(['surface 312 origin 0 0 0 u +x v +z '+PLAIN]);
      await openFace(312);
      await measure('20 非水平面（警告框）');
      await click('#smSourceAdvanced > summary');await page.selectOption('#smMode','faces');await delay(1200);
      await page.evaluate(()=>{const c=document.querySelector('[data-sm-face="312"]');if(c&&!c.checked)c.click();});await delay(400);
      await click('#smSourceAdvanced > summary');
      await measure('20c 非水平面→組合既有面・已勾一面');
      if(await page.evaluate(()=>!document.getElementById('smPreview').disabled)){await click('#smPreview');check('PREVIEWED 20d',await previewed(),{});await delay(1200);await measure('20d 組合既有面・已預覽');}
      // The face with a hole is alone in its scene: with walls and a through hole it uses all 16 faces.
      await closeSpace();await scene(['surface 313 origin 0 0 2500 u +x v +y '+HOLE]);
      await openFace(313);
      await measure('21 含孔洞的面・投影未確認');
      await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
      await measure('22 含孔洞的面・可預覽');
      await page.selectOption('#smHoles','through');await delay(400);
      await click('#smPreview');check('PREVIEWED 22b',await previewed(),{});await delay(1200);
      await measure('22b 含孔洞的面・已預覽');
      // 開放邊界：the user expands 「調整輪廓邊、底面與頂面」, unchecks one edge and collapses it again.
      await click('#smBoundaryAdvanced > summary');
      await page.evaluate(()=>{const e=document.querySelector('#smEdges input[type=checkbox]');if(e.checked)e.click();});await delay(400);
      await measure('23 開放邊界・輪廓邊設定展開');
      await click('#smBoundaryAdvanced > summary');
      await measure('23b 開放邊界・未預覽（收合區收回）');
      await click('#smPreview');check('PREVIEWED 24',await previewed(),{});await delay(1200);
      await measure('24 開放空間・已預覽');
      await openList();
      await measure('25 開放空間・面清單展開');
    });
    // ---- 房間重建 (R13) ----
    await part('recon',async()=>{
      await newProject();await scene(['surface 4613 origin 0 0 912 u +x v +y '+PLAIN]);
      await openFace(4613);await click('#smConfirmProjection');await delay(1200);await closeSpace();
      if(!check('RECON_ENTRY_OPEN 26',await adoptRoomData(),{}))return;
      await measure('26 重建入口・已明選資料');
      await chooseReconstructionPurposes();
      await measure('27 重建入口・底頂用途展開');
      await click('#smBoundaryAdvanced > summary');
      await measure('27b 重建入口・已選用途（收合區收回）');
      await click('#smPreview');check('PREVIEWED 28',await previewed(),{});await delay(1000);
      await measure('28 重建入口・已預覽');
      await openList();
      await measure('28b 重建入口・面清單展開');
      await create();await until("ReferenceWorkspace.getSpaceModels().length===1",30000);await delay(1500);
      await measure('29 重建入口・已建立');
      await click('#smLibrary');await delay(900);
      await measure('30 模型庫（含重建模型）');
      await click('[data-sm-open-model]');await delay(2200);
      await measure('31 已保存的重建模型');
      await click('#smEditHeightButton');await until("!document.querySelector('#smHeightEditPanel').hidden",15000);await delay(500);
      await measure('32 重建模型・修改牆高');
    });
    // ---- a source with positioned profile runs ----
    await part('profile',async()=>{
      await newProject();await scene(TIMBER_FACE);await profileRuns(2);
      await openFace(1);
      note('PROFILE_SOURCE',{reading:await page.evaluate(()=>document.getElementById('smProfileUnavailable').textContent),runs:await page.evaluate(()=>document.querySelectorAll('[data-sm-profile-run]').length)});
      await measure('33 含拉伸件的來源・投影未確認');
      await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
      await measure('34 含拉伸件的來源・可預覽');
      await chooseRun();await delay(300);
      await click('#smPreview');check('PREVIEWED 35',await previewed(),{});await delay(1200);
      await measure('35 含拉伸件・已預覽');
      await openList();
      note('PROFILE_REVIEW',{text:await page.evaluate(()=>document.getElementById('smProfileReview').innerText)});
      await measure('36 含拉伸件・面清單展開');
      await create();await until("ReferenceWorkspace.getSpaceModels().length===1",30000);await delay(1500);
      await measure('37 含拉伸件・已建立');
      await click('#smLibrary');await delay(900);await click('[data-sm-open-model]');await delay(2200);
      await measure('38 已保存的含拉伸件模型');
      await openList();
      await measure('38b 已保存的含拉伸件模型・面清單展開');
      await click('#smEditHeightButton');await delay(700);await measure('38c 已保存的含角材與拉伸件模型・修改牆高');await click('#smCancelHeightEdit');await delay(500);
      await closeSpace();
      const legacy=await toLegacy();await delay(800);await lessons();
      await page.evaluate(()=>SpaceModelWorkspace.openLibrary());await until("document.querySelector('#smWorkspace').open");await delay(700);
      if(await page.evaluate(()=>!!document.querySelector('[data-sm-open-model]'))){await click('[data-sm-open-model]');await delay(2200);}
      const legacyShown=await page.evaluate(()=>document.querySelector('#smProjectionSummary')?.innerText||'');
      // A v2 project file cannot carry this model: the import refuses engineering capabilities below format 5.
      // The refusal is recorded, not failed; states 39/39c are then not measurable through a real file.
      if(legacy.error)note('LEGACY_FILE_WITH_TIMBERS_REFUSED',{...legacy,summary:legacyShown.slice(0,80)});
      else if(check('LEGACY_MODEL_SHOWN 39',/舊模型/.test(legacyShown),{...legacy,summary:legacyShown.slice(0,80)})){
        await measure('39 舊模型＋角材與拉伸件（未保存投影定義）');
        await click('#smEditHeightButton');await delay(700);await measure('39c 舊模型＋角材與拉伸件・修改牆高');await click('#smCancelHeightEdit');await delay(400);
      }
    });
    // ---- combinations: hole × profile runs × 房間重建. No <details> is expanded unless the label says so. ----
    await part('combo',async()=>{
      // hole + 房間重建
      await newProject();await scene(['surface 4613 origin 0 0 912 u +x v +y '+HOLE]);await enterFace(4613);
      if(check('RECON_ENTRY_OPEN 40',await adoptRoomData(),{})){
        await measure('40 含孔洞的面＋重建入口');
        await chooseReconstructionPurposes();await page.selectOption('#smHoles','through');await click('#smBoundaryAdvanced > summary');
        await click('#smConfirmProjection').catch(()=>{});await delay(1200);
        await measure('40b 含孔洞的面＋重建入口・已選用途（收合區收回）');
        if(await page.evaluate(()=>!document.getElementById('smPreview').disabled)){await click('#smPreview');check('PREVIEWED 40c',await previewed(),{status:await page.evaluate(()=>document.getElementById('smStatus').innerText)});await delay(1000);await measure('40c 含孔洞的面＋重建入口・已預覽');}
      }
      await closeSpace();
      // hole, no timber + profile runs in the scene
      await newProject();await scene([...TIMBER_FACE,'surface 313 origin 0 0 2500 u +x v +y '+HOLE,'surface 314 origin 6000 0 2500 u +x v +y '+PLAIN]);await profileRuns(1);
      await openFace(314);
      await measure('41 無角材的面＋場景有拉伸件・投影未確認');
      await openFace(313);
      await measure('42 含孔洞且無角材的面＋場景有拉伸件・投影未確認');
      await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
      await measure('43 含孔洞且無角材的面＋場景有拉伸件・可預覽');
      await closeSpace();
      // Previewed: the same face alone with one run. (With the two other faces above, a model with
      // material walls needs 18 of 16 faces and the preview is refused: SPACE_CAPACITY.)
      await newProject();await scene(['surface 313 origin 0 0 2500 u +x v +y '+HOLE]);await profileRuns(1);
      await openFace(313);await click('#smConfirmProjection');await delay(1200);await click('#smBottomZero');
      await page.selectOption('#smHoles','through');await delay(300);await chooseRun();await delay(300);
      await click('#smPreview');
      if(check('PREVIEWED 44',await previewed(),{status:await page.evaluate(()=>document.getElementById('smStatus').innerText),phase:await page.evaluate(()=>SpaceModelWorkspace.snapshot().phase)})){await delay(1200);
        await measure('44 含孔洞＋拉伸件・已預覽');
        await openList();
        await measure('44b 含孔洞＋拉伸件・已預覽・面清單展開');
        await closeList();await create();await until("ReferenceWorkspace.getSpaceModels().length===1",30000);await delay(1500);
        await measure('44c 含孔洞＋拉伸件・已建立');
      }
      await closeSpace();
      // hole + profile runs + 房間重建
      await newProject();await scene([...TIMBER_FACE,'surface 4613 origin 6000 0 912 u +x v +y '+HOLE]);await profileRuns(1);await enterFace(4613);
      if(check('RECON_ENTRY_OPEN 45',await adoptRoomData(),{})){
        await measure('45 含孔洞＋拉伸件＋重建入口');
        await chooseReconstructionPurposes();await page.selectOption('#smHoles','through');await click('#smBoundaryAdvanced > summary');
        await click('#smConfirmProjection').catch(()=>{});await delay(1200);await chooseRun();await delay(300);
        await measure('45b 含孔洞＋拉伸件＋重建入口・已選用途（收合區收回）');
        if(await page.evaluate(()=>!document.getElementById('smPreview').disabled)){await click('#smPreview');check('PREVIEWED 45c',await previewed(),{status:await page.evaluate(()=>document.getElementById('smStatus').innerText)});await delay(1000);await measure('45c 含孔洞＋拉伸件＋重建入口・已預覽');}
      }
    });
    check('NO_PAGE_ERROR',R.errors.length===0,{errors:R.errors.slice(0,3)});
  }finally{await browser.close();}
})().catch(error=>{R.fatal=String(error&&error.stack||error);}).finally(()=>{
  fs.mkdirSync(OUT,{recursive:true});fs.writeFileSync(path.join(OUT,`h49-space-resident-help-${VW}.json`),JSON.stringify(R,null,1)+'\n');
  const failed=R.checks.filter(c=>!c.pass).map(c=>c.code);
  console.log('CHECKS',R.checks.length,'FAILED',failed.length,'STATES',Object.keys(R.states).length,R.fatal||'');
  process.exitCode=failed.length||R.fatal?1:0;
});
