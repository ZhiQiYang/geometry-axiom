'use strict';
/* #550 房間／底圖檢查器的真 App 重複 id 清查。
 * 只對專用服務執行；會經真 UI 建立新專案與房間。產品碼不注入、不替身。
 * GEOMETRY_TEST_URL=http://127.0.0.1:8841/ GEOMETRY_DOM_AUDIT_OUT=/tmp/room-id-audit \
 *   node tests/diagnostics/dom_id_room_audit.cjs
 * 同一檔對已修分支跑：另給 GEOMETRY_REPO=<服務實際根目錄>。
 * 收集式斷言保留全部失敗；前置失敗另列 blocked，不冒充行為已測。
 * 公理層 D53 要求草稿保存表單原字串；以真暫停檢查附件是否保存該輸入。
 * I65 規定持久草稿的寫入時點；不把它改述成一般 DOM 重畫或聚焦條款。
 */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const inspectorCharacterization = require('./inspector_scoped_characterization.cjs');
const URL_ = process.env.GEOMETRY_TEST_URL;
const ROOT = path.resolve(process.env.GEOMETRY_REPO || path.join(__dirname, '../..'));
const OUT = path.resolve(process.env.GEOMETRY_DOM_AUDIT_OUT || '/tmp/room-id-audit-' + process.pid);
if (!URL_) throw Error('GEOMETRY_TEST_URL 必須指定獨占服務');
if (OUT === ROOT || OUT.startsWith(ROOT + path.sep)) throw Error('原始觀測輸出須在 repo 外');
fs.mkdirSync(OUT, {recursive:true});
const head = execFileSync('git', ['rev-parse', 'HEAD'], {cwd:ROOT, encoding:'utf8'}).trim();
const sha = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const report = {head, root:ROOT, url:URL_, startedAt:new Date().toISOString(),
  testSHA256:sha(__filename), sources:Object.fromEntries(['app.js','reference-workspace.js','room-collection-workspace.js','room-outline-workspace.js'].map(f => [f,sha(path.join(ROOT,'geometry-web',f))])),
  assertions:[], snapshots:[], observations:[], dialogs:[], errors:[], blocked:[]};
let page, bid, label = '啟動';
const read = (fn, arg) => page.evaluate(fn, arg);
const until = (fn, arg) => page.waitForFunction(fn, arg, {timeout:20000});
function check(name, actual, expected) {
  const ok = JSON.stringify(actual) === JSON.stringify(expected);
  report.assertions.push({label,name,ok,actual,expected});
  console.log((ok ? 'PASS ' : 'FAIL ') + label + ' ' + name + ' ' + JSON.stringify({actual,expected}));
}
async function settle() {
  await until(() => typeof connection === 'object' && connection.phase === 'ready' && !oc.busy && !ReferenceWorkspace.busy && !ReferenceWorkspace.history.group);
  await page.waitForTimeout(120); // 與既有真 App harness 相同：native 結束早於非同步檢查器重畫。
  await until(() => !oc.busy && !ReferenceWorkspace.busy && !ReferenceWorkspace.history.group);
}
async function lesson() {
  for (const locator of [page.getByRole('button', {name:'知道了', exact:true}),page.locator('.guidance-dismiss:visible')]) {
    for (let n=0;n<3 && await locator.first().isVisible();n++) await locator.first().click();
  }
}
async function panel(open=true) {
  if (await read(open => innerWidth <= 680 && document.body.classList.contains('drawer-right-open') !== open,open)) {
    await page.locator('#workspaceToggleRight').click();
    await settle();
  }
}
async function reveal(control) {
  if (await control.evaluate(e => !!e.closest('#faceInspectorContent'))) await panel(true);
  const ancestors = control.locator('xpath=ancestor::details');
  for (let i=(await ancestors.count())-1;i>=0;i--) {
    const d=ancestors.nth(i);
    if (!await d.evaluate(e => e.open)) await d.locator(':scope > summary').click();
  }
}
async function click(selector, which=0) {
  const control=typeof selector==='string'?page.locator(selector).nth(which):selector;
  await reveal(control); await control.click(); await settle();
}
async function fill(selector, value, which=0) {
  const control=page.locator(selector).nth(which); await reveal(control); await control.fill(value); await settle();
}
async function select(selector, value, which=0) {
  const control=page.locator(selector).nth(which); await reveal(control); await control.selectOption(value); await settle();
}
async function menu(selector) { await click('#fileMenuBtn'); await click(selector); }
async function sourcePoint(x,y) {
  await panel(false);
  const point=await read(([x,y]) => {
    const s=ReferenceWorkspace.active(oc.edit.bid),r=document.getElementById('faceEditorSvg').getBoundingClientRect();
    const dx=(x-s.imgW/2)*s.mmPerPx,dy=(y-s.imgH/2)*s.mmPerPx;
    const d=s.rot===0?[dx,dy]:s.rot===90?[-dy,dx]:s.rot===180?[-dx,-dy]:[dy,-dx];
    return [r.left+fe.panX+(s.x+s.imgW*s.mmPerPx/2+d[0])*fe.zoom,r.top+fe.panY+(s.y+s.imgH*s.mmPerPx/2+d[1])*fe.zoom];
  },[x,y]);
  await page.mouse.click(...point); await settle();
}
function sourcePDF() {
  // 自撰兩個不相接的房間，無外部／私有來源；PDF 來源分析走原生向量路徑。
  const stream='q 1 0 0 -1 0 210 cm 0 0 0 RG 3 w 30 30 110 130 re S 180 30 110 130 re S Q';
  const objects=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 210] /Resources << >> /Contents 4 0 R >>',`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`];
  let text='%PDF-1.4\n'; const offsets=[0];
  objects.forEach((o,i) => { offsets.push(text.length);text+=`${i+1} 0 obj\n${o}\nendobj\n`; });
  const xref=text.length;
  return Buffer.from(text+'xref\n0 5\n0000000000 65535 f \n'+offsets.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+`trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
}
async function inventory(state) {
  const snapshot=await read(() => {
    const desc=e => {const r=e.getBoundingClientRect(),style=getComputedStyle(e);return {
      tag:e.tagName,root:e.closest('#faceInspectorContent,#inspectorContent,#spaceInspectorContent,[role="dialog"],dialog')?.id||'',
      value:'value' in e?e.value:null,checked:'checked' in e?e.checked:null,disabled:'disabled' in e?e.disabled:null,
      display:style.display,visibility:style.visibility,hasBox:!!(r.width&&r.height),
      inViewport:r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth,
      hiddenAncestors:[...function*(n){for(;n;n=n.parentElement)yield n;}(e)].filter(n=>n.hidden||getComputedStyle(n).display==='none').map(n=>n.id||n.tagName),
      closedDetails:[...function*(n){for(;n;n=n.parentElement)yield n;}(e.parentElement)].filter(n=>n.tagName==='DETAILS'&&!n.open).map(n=>n.id||n.querySelector(':scope > summary')?.textContent),
      text:(e.tagName==='INPUT'||e.tagName==='SELECT'||e.tagName==='TEXTAREA')?e.getAttribute('aria-label')||e.closest('label')?.textContent?.trim().slice(0,120):e.textContent?.trim().slice(0,120)
    };};
    const groups=root => {const map=new Map();for(const e of root.querySelectorAll('[id]')){if(!map.has(e.id))map.set(e.id,[]);map.get(e.id).push(desc(e));}return [...map].filter(([,v])=>v.length>1).map(([id,nodes])=>({id,nodes}));};
    const scope=document.getElementById('faceInspectorContent');
    return {viewport:{width:innerWidth,height:innerHeight},bid:oc.edit?.bid,faceTab:fe.fiTab,scopeDuplicates:scope?groups(scope):[],globalDuplicates:groups(document),
      candidate:RoomCollectionWorkspace.candidateSnapshot(),outline:RoomOutlineWorkspace.snapshot(),reconstruction:oc.edit?ReferenceWorkspace.reconstructionState(oc.edit.bid):null};
  });
  report.snapshots.push({label,state,...snapshot});
  console.log('INVENTORY '+label+' '+state+' scope='+JSON.stringify(snapshot.scopeDuplicates.map(g=>g.id))+' global='+JSON.stringify(snapshot.globalDuplicates.map(g=>g.id)));
  const basename=label.replace(/[^a-zA-Z0-9_-]/g,'_')+'-'+state;
  await page.screenshot({path:path.join(OUT,basename+'.png')});
  fs.writeFileSync(path.join(OUT,basename+'.json'),JSON.stringify(snapshot,null,2)+'\n');
  await require('./inspector_scoped_characterization.cjs').capture(page,{family:'rooms',state,out:OUT});
  return snapshot;
}
async function selectRow(index) {
  await click(`[data-room-candidate="${index}"]`);
  await until(index => RoomCollectionWorkspace.candidateSnapshot()?.active===index&&!!RoomOutlineWorkspace.snapshot(),index);
}
async function park() {
  await click('#roomCandidatesPark');
  await until(()=>RoomCollectionWorkspace.candidateSnapshot()?.parked&&RoomCollectionWorkspace.candidateSnapshot()?.active===null);
}
const rawInputs=() => read(()=>({dom:{length:document.querySelector('#faceInspectorContent #refRoomLength')?.value,edge:document.querySelector('#faceInspectorContent #refRoomEdge')?.value},outline:RoomOutlineWorkspace.snapshot()?.rawInputs,rows:RoomCollectionWorkspace.candidateSnapshot()?.candidates.map(c=>c.rawInputs),stored:ReferenceWorkspace.readFeatureAttachment('room-candidates')?.rows?.map(c=>c.rawInputs)}));
async function walk(viewport) {
  label=viewport.width+'x'+viewport.height;
  const context=await browser.newContext({viewport,acceptDownloads:true});
  page=await context.newPage();
  page.on('pageerror',e=>report.errors.push({label,message:String(e)}));
  page.on('dialog',async d=>{report.dialogs.push({label,type:d.type(),message:d.message()});await d.accept(d.type()==='prompt'?'DOM 核對房間':undefined);});
  try {
    await page.goto(URL_);await settle();await lesson();
    await menu('#btnNewProject');await until(()=>oc.faces.length===0);await lesson();
    await inventory('00-empty');
    await click('#fileMenuBtn');
    const choosing=page.waitForEvent('filechooser');await click('#btnImportReference');
    await(await choosing).setFiles({name:'dom-id-two-room.pdf',mimeType:'application/pdf',buffer:sourcePDF()});
    await until(()=>document.getElementById('referenceDialog').open&&!document.getElementById('refApply').disabled);
    await inventory('01-import-preview');
    await click('#refApply');await until(()=>!document.getElementById('referenceDialog').open&&!!oc.edit&&!!ReferenceWorkspace.active(oc.edit.bid));
    bid=await read(()=>oc.edit.bid);await lesson();await panel(true);await click('#faceInspectorTabs [data-fi-tab="underlay"]');
    await inventory('02-underlay-uncalibrated');
    await click('#ulCalibStart');await sourcePoint(30,30);await sourcePoint(290,30);
    await until(()=>fe.ulCalib?.pts.length===2);await inventory('03-calibration-draft');
    await fill('#ulCalibDist','2600');await click('#ulCalibApply');await until(()=>!!ReferenceWorkspace.active(oc.edit.bid).calibration&&!fe.ulCalib);
    await click('#refFit');await inventory('04-calibrated-empty');
    await select('#roomNewMethod','candidates');
    const beforeAnalysis=await inventory('05-candidates-mode-empty');
    check('ROOM_ID_UNIQUE_EMPTY_CANDIDATE_MODE',beforeAnalysis.scopeDuplicates.map(g=>g.id),[]);
    await select('#faceInspectorContent #refRoomMethod','image');
    await fill('#faceInspectorContent #refRoomMinWidth','1.5');
    await fill('#faceInspectorContent #refRoomMinLength','10');
    await click('#faceInspectorContent #refRoomClearBarriers');
    const optionsAfter=await read(()=>['refRoomMethod','refRoomMinWidth','refRoomMinLength'].map(id=>document.querySelector('#faceInspectorContent #'+id).value));
    check('ROOM_ANALYSIS_OPTIONS_SURVIVE_INSPECTOR_REDRAW',optionsAfter,['image','1.5','10']);
    // 接下來兩樹均明選回原始向量參數，分析前置不受上述紅斷言左右。
    await select('#faceInspectorContent #refRoomMethod','auto');
    await fill('#faceInspectorContent #refRoomMinWidth','1');
    await fill('#faceInspectorContent #refRoomMinLength','8');
    await click('#roomNew');await until(()=>RoomCollectionWorkspace.candidateSnapshot()?.total>=2);await panel(true);
    await inventory('06-candidates-list');
    await selectRow(0);let selected=await inventory('07-candidate-review');
    check('ROOM_ID_UNIQUE_SELECTED_CANDIDATE',selected.scopeDuplicates.map(g=>g.id),[]);
    // 每個同型重複 id 都有自己的會紅斷言；固定測試的矩形是四邊。
    for (const id of ['refOutlineDetails','refRoomStatus','refFit','refRoomMethod','refRoomMinWidth','refRoomMinLength',
      'refRoomHorizontal','refRoomVertical','refRoomClearBarriers','refRoomCandidate',
      'refRoomEdgeLength0','refRoomEdgeLength1','refRoomEdgeLength2','refRoomEdgeLength3','refRoomSingleEdge',
      'refRoomEdge','refRoomLength','refRoomSetLength','refRoomVertices','refRoomApplyVertices','refRoomReviewed','refRoomConfirm','refRoomCancel']) {
      check('ROOM_ID_SINGLE_'+id,await page.locator('#faceInspectorContent [id="'+id+'"]').count(),1);
    }
    const lengths=page.locator('#faceInspectorContent #refRoomLength');
    for(let i=0;i<await lengths.count();i++)await reveal(lengths.nth(i));
    await inventory('08-both-review-forms-expanded');
    await fill('#faceInspectorContent #refRoomLength','1234');await select('#faceInspectorContent #refRoomEdge','2');
    const before=await rawInputs();
    check('ROOM_FIRST_FORM_INPUT_PRECONDITION',before.dom,{length:'1234',edge:'2'});
    // 明選「清除分隔（0）」只重畫，沒有輸入核對尺寸或切換核對邊。
    await click('#faceInspectorContent #refRoomClearBarriers');
    const after=await rawInputs();report.observations.push({label,kind:'redraw-without-edit',before,after});
    check('ROOM_LENGTH_SURVIVES_INSPECTOR_REDRAW',after.dom.length,'1234');
    check('ROOM_EDGE_SURVIVES_INSPECTOR_REDRAW',after.dom.edge,'2');
    await inventory('09-after-redraw');
    await park();const parked=await rawInputs();
    check('ROOM_PARK_PRESERVES_RAW_LENGTH',parked.stored?.[0]?.refRoomLength,'1234');
    check('ROOM_PARK_PRESERVES_RAW_EDGE',parked.stored?.[0]?.refRoomEdge,'2');
    await inventory('10-parked-draft');
    await selectRow(0);await inventory('11-resumed-review');
    // 最後一份是真 UI 中可捲到並操作的控制項，沒有調用產品內部事件。
    const last=page.locator('#faceInspectorContent #refRoomEdge').last();await reveal(last);await last.selectOption('3');await settle();
    check('ROOM_LAST_VISIBLE_EDGE_REACHES_EDITOR',await read(()=>RoomOutlineWorkspace.snapshot()?.rawInputs?.refRoomEdge),'3');
    const lastLength=page.locator('#faceInspectorContent #refRoomLength').last();await reveal(lastLength);await lastLength.fill('1456');await settle();
    check('ROOM_LAST_VISIBLE_LENGTH_REACHES_EDITOR',await read(()=>RoomOutlineWorkspace.snapshot()?.rawInputs?.refRoomLength),'1456');
    await park();const parkedLast=await rawInputs();
    check('ROOM_LAST_VISIBLE_INPUT_PARKS_EDGE',parkedLast.stored?.[0]?.refRoomEdge,'3');
    check('ROOM_LAST_VISIBLE_INPUT_PARKS_LENGTH',parkedLast.stored?.[0]?.refRoomLength,'1456');
    await selectRow(0);
    const lastReviewed=page.locator('#faceInspectorContent #refRoomReviewed').last();
    await reveal(lastReviewed);await lastReviewed.check();await settle();
    check('ROOM_LAST_VISIBLE_REVIEWED_REACHES_EDITOR',await read(()=>RoomOutlineWorkspace.snapshot()?.reviewed),true);
    // 已核對／已確認狀態：走第一份實際綁定的真按鈕，讓紅斷言不阻止後續清查。
    const firstReviewed=page.locator('#faceInspectorContent #refRoomReviewed').first();
    await reveal(firstReviewed);await firstReviewed.check();await settle();await inventory('12-reviewed-before-confirm');
    await click('#faceInspectorContent #refRoomConfirm');await until(()=>!!document.getElementById('roomConfirm'));
    await inventory('13-native-room-preview');
    await click('#roomConfirm');await until(()=>!RoomCollectionWorkspace.hasWork&&!RoomOutlineWorkspace.hasWork&&RoomCollectionWorkspace.candidateSnapshot()?.candidates[0]?.status==='accepted');
    await panel(true);const accepted=await inventory('14-first-room-confirmed');
    check('ROOM_ID_UNIQUE_CONFIRMED_ROOM',accepted.scopeDuplicates.map(g=>g.id),[]);
    await selectRow(1);const second=await inventory('15-existing-collection-review');
    check('ROOM_ID_UNIQUE_EXISTING_COLLECTION',second.scopeDuplicates.map(g=>g.id),[]);
    await park();await inventory('16-existing-collection-parked');
  } catch(e) {
    report.blocked.push({label,stage:report.snapshots.filter(s=>s.label===label).at(-1)?.state||'startup',error:String(e.stack||e)});
    console.log('BLOCKED '+label+' '+String(e.stack||e));
    await page.screenshot({path:path.join(OUT,label+'-blocked.png')}).catch(()=>{});
  } finally { try { await inspectorCharacterization.flush(page); } finally { await context.close(); } }
}
let browser;
(async()=>{
  const response=await fetch(new URL('/runtime',URL_));report.runtime=await response.json();
  console.log('RUNTIME '+JSON.stringify(report.runtime));
  if(!response.ok||report.runtime.fresh!==true||path.resolve(report.runtime.root||report.runtime.repositoryRoot||'')!==ROOT)throw Error('runtime 不是本次根目錄的 fresh 服務');
  fs.writeFileSync(path.join(OUT,'dom-id-two-room.pdf'),sourcePDF());
  const executablePath=process.env.CHROMIUM_EXECUTABLE||'/usr/bin/chromium';
  browser=await chromium.launch({headless:true,executablePath,args:['--no-sandbox','--no-proxy-server']});
  report.browser={version:browser.version(),executablePath,executableSHA256:sha(executablePath)};
  console.log('BROWSER '+JSON.stringify(report.browser));
  try{for(const viewport of require('./inspector_scoped_characterization.cjs').viewports())await walk(viewport);}
  finally{await browser.close();}
})().catch(e=>{report.blocked.push({label,error:String(e.stack||e)});console.log('BLOCKED '+String(e.stack||e));}).finally(()=>{
  report.finishedAt=new Date().toISOString();report.summary={pass:report.assertions.filter(a=>a.ok).length,fail:report.assertions.filter(a=>!a.ok).length,blocked:report.blocked.length,pageErrors:report.errors.length,snapshots:report.snapshots.length};
  fs.writeFileSync(path.join(OUT,'report.json'),JSON.stringify(report,null,2)+'\n');
  console.log('SUMMARY '+JSON.stringify(report.summary));process.exitCode=report.summary.fail||report.summary.blocked||report.summary.pageErrors?1:0;
});
