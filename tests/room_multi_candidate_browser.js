/* #87 bounded multi-room session acceptance, real Chromium / native / UI / ZIP.
 * GEOMETRY_TEST_URL=http://127.0.0.1:8824/ GEOMETRY_MULTIROOM_OUT=/tmp/geometry-multiroom node tests/room_multi_candidate_browser.js
 * Browser plugin not available. Uses existing Playwright and Chromium, no install.
 * All source import/calibration/selection/accept/park/history/Open use real UI.
 * Readonly page state is the oracle. Detached-input and picker failures are
 * explicitly injected controls, not claims about OS pickers or physical IME.
 * The original PDF is authored below; no private source material is used.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),zlib=require('node:zlib'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const ROOT=path.resolve(__dirname,'..');
const URL=process.env.GEOMETRY_TEST_URL;
if(!URL)throw Error('GEOMETRY_TEST_URL must identify an isolated acceptance service');
const OUT=process.env.GEOMETRY_MULTIROOM_OUT||path.join(os.tmpdir(),'geometry-multiroom-'+process.pid);
const outputRelative=path.relative(os.tmpdir(),path.resolve(OUT));
if(!outputRelative||outputRelative==='..'||outputRelative.startsWith('..'+path.sep)||path.isAbsolute(outputRelative))throw Error('GEOMETRY_MULTIROOM_OUT must be a dedicated directory under TEMP');
fs.mkdirSync(OUT,{recursive:true});
const results=[],measurements=[],errors=[],dialogs=[];
const gitHead=()=>execFileSync('git',['rev-parse','HEAD'],{cwd:ROOT,encoding:'utf8'}).trim();
const fileHash=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const run={
  head:gitHead(),
  startedAt:new Date().toISOString(),
  trackedChanges:execFileSync('git',['status','--porcelain','--untracked-files=no'],{cwd:ROOT,encoding:'utf8'}).trim(),
  sourceSHA256:{
    harness:fileHash(__filename),
    collection:fileHash(path.join(ROOT,'geometry-web/room-collection-workspace.js')),
    worker:fileHash(path.join(ROOT,'geometry-web/room-outline-worker.js')),
    app:fileHash(path.join(ROOT,'geometry-web/app.js')),
    workspace:fileHash(path.join(ROOT,'geometry-web/room-outline-workspace.js')),
    extractor:fileHash(path.join(ROOT,'geometry-web/room-outline.js'))
  }
};
let browser,context,page,bid,actions=0,current='startup',cancelNextPrompt=false;
const read=expression=>page.evaluate(expression);
async function wait(expression) {
  await page.waitForFunction(expression,null,{timeout:20000});
}
async function check(name,condition,detail) {
  const ok=condition===true;
  results.push({name,ok,...(detail===undefined?{}:{detail})});
  console.log((ok?'PASS ':'FAIL ')+name);
  if(!ok)throw Error(name);
}
async function runtime() {
  const response=await fetch(new globalThis.URL('/runtime',URL));
  if(!response.ok)throw Error('Runtime endpoint HTTP '+response.status);
  return response.json();
}
function equal(a,b){return JSON.stringify(a)===JSON.stringify(b);}
// Independent quarter-turn transform; no product transform helper in the oracle.
function world(p,q,round=true) {
  const dx=(q[0]-p.imgW/2)*p.mmPerPx,dy=(q[1]-p.imgH/2)*p.mmPerPx;
  const cx=p.x+p.imgW*p.mmPerPx/2,cy=p.y+p.imgH*p.mmPerPx/2;
  const d=p.rot===0?[dx,dy]:p.rot===90?[-dy,dx]:p.rot===180?[-dx,-dy]:[dy,-dx];
  const result=[cx+d[0],cy+d[1]];
  return round?result.map(Math.round):result;
}
async function source(){return read(`ReferenceWorkspace.active(${bid})`);}
async function points(){return read(`oc.bmap[${bid}][0].verts`);}
async function native(){return read(`api('dump').then(r=>r.text)`);}
async function settle() {
  await wait(`typeof connection==='object'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group`);
  // Native busy ends before the asynchronous inspector refresh finishes.
  // Match the existing CDP harness's settling, without flushing product state.
  await page.waitForTimeout(120);
  await wait(`!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group`);
}
async function disclose(selector) {
  for(let i=0;i<8;i++) {
    const details=await page.locator(selector).evaluate(element=>{
      for(let p=element.parentElement;p;p=p.parentElement)
        if(p.tagName==='DETAILS'&&!p.open)
          return {id:p.id,text:p.querySelector(':scope > summary').textContent};
      return null;
    });
    if(!details)return;
    const summary=details.id?page.locator('#'+details.id+' > summary'):
      page.locator('summary').filter({hasText:details.text}).first();
    actions++;
    await summary.click();
  }
}
async function ctl(selector) {
  await disclose(selector);
  actions++;
  await page.locator(selector).click();
  await settle();
}
async function fill(selector,value) {
  await disclose(selector);
  actions++;
  await page.locator(selector).fill(String(value));
  if(await page.locator(selector).inputValue()!==String(value))
    throw Error('Input changed during fill: '+selector);
  await page.locator(selector).press('Tab');
  await settle();
}
async function select(selector,value) {
  await disclose(selector);
  actions++;
  await page.locator(selector).selectOption(String(value));
  await settle();
}
async function shot(name){await page.screenshot({path:path.join(OUT,name+'.png')});}
async function panel(){if(await read(`innerWidth<=680&&!document.body.classList.contains('drawer-right-open')`))await ctl('#workspaceToggleRight');}
async function tab(name){await panel();await ctl('#faceInspectorTabs [data-fi-tab="'+name+'"]');}
async function canvasPoint(q) {
  const a=await read(`(()=>{
    const r=$('faceEditorSvg').getBoundingClientRect();
    return [r.left+fe.panX+${q[0]}*fe.zoom,r.top+fe.panY+${q[1]}*fe.zoom];
  })()`);
  actions++;
  await page.mouse.click(...a);
}
async function sourcePoint(q){return canvasPoint(world(await source(),q,false));}
async function sourceDrag(a,b) {
  const s=await source();
  const coords=await read(`(()=>{
    const r=$('faceEditorSvg').getBoundingClientRect();
    return ${JSON.stringify([world(s,a,false),world(s,b,false)])}.map(q=>
      [r.left+fe.panX+q[0]*fe.zoom,r.top+fe.panY+q[1]*fe.zoom]);
  })()`);
  actions++;
  await page.mouse.move(...coords[0]);
  await page.mouse.down();
  await page.mouse.move(...coords[1],{steps:8});
  await page.mouse.up();
}
async function menu(selector){await ctl('#fileMenuBtn');await ctl(selector);}
async function newProject(){await menu('#btnNewProject');await wait(`oc.faces.length===0&&!ReferenceWorkspace.busy`);}
async function importSource(file,number=1) {
  await ctl('#fileMenuBtn');
  const choosing=page.waitForEvent('filechooser');
  await ctl('#btnImportReference');
  await (await choosing).setFiles(file);
  await wait(`$('referenceDialog').open&&!$('refApply').disabled`);
  if(number!==1) {
    await fill('#refPageNumber',number);
    await wait(`!$('refApply').disabled&&$('refPagePreview').querySelector('img')?.alt==='第 ${number} 頁預覽'`);
  }
  await ctl('#refApply');
  await wait(`!$('referenceDialog').open&&!!oc.edit&&!!ReferenceWorkspace.active(oc.edit.bid)`);
  bid=await read('oc.edit.bid');
  await tab('underlay');
  await check(current+': imported source is the selected file bytes',
    crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')===(await source()).sourceId);
}
async function calibrate(distance=2000) {
  await ctl('#ulCalibStart');
  await sourcePoint([30,30]);
  await sourcePoint([230,30]);
  await wait(`fe.ulCalib?.pts.length===2`);
  await fill('#ulCalibDist',distance);
  await ctl('#ulCalibApply');
  await wait(`!!ReferenceWorkspace.active(${bid}).calibration&&!fe.ulCalib`);
  await ctl('#refFit');
}
async function setup(file,number=1,width=1440) {
  await page.setViewportSize({width,height:1000});
  await newProject();
  await importSource(file,number);
  await check(current+': pre-calibration candidate blocked',
    await read(`$('refRoomPick').disabled&&ReferenceWorkspace.reconstructionState(${bid})==='unreviewed'`));
  await calibrate();
  const s=await source();
  await check(current+': real calibration is 10 mm/source unit',Math.abs(s.mmPerPx-10)<.001,s.calibration);
  if(width>680&&await page.locator('#faceSnapToggle').isChecked()) {
    actions++;
    await page.locator('#faceSnapToggle').uncheck();
  }
  return s;
}
async function propose(box=false) {
  await panel();
  await ctl('#refRoomPick');
  if(box)await sourceDrag([20,20],[250,165]);
  else await sourcePoint([70,70]);
  await wait(`!!RoomOutlineWorkspace.snapshot()||!RoomOutlineWorkspace.hasWork`);
  await panel();
}
async function confirm(){await ctl('#refRoomReviewed');await ctl('#refRoomConfirm');await wait(`!RoomOutlineWorkspace.hasWork&&fe.tool==='select'&&ReferenceWorkspace.reconstructionState(${bid})==='confirmed'`);}
async function history(which) {
 await ctl(which==='undo'?'#faceUndoButton':'#faceRedoButton');await settle();
 // Restoring a persisted collection draft reads the current D3 fingerprints.
 // Wait for that read, not for an obsolete in-memory session to stay stale.
 await wait('!RoomCollectionWorkspace.candidateSnapshot()?.nativePending');
}
async function save(name) {
  await check(current+': uses real download capability',
    await read(`typeof showSaveFilePicker==='undefined'&&isSecureContext`));
  const [download]=await Promise.all([
    page.waitForEvent('download'),ctl('#objectWorkspace .project-save')
  ]);
  const destination=path.join(OUT,name+'.gcanvas');
  await download.saveAs(destination);
  await check(current+': real gcanvas file downloaded',
    download.suggestedFilename().endsWith('.gcanvas')&&fs.statSync(destination).size>100);
  return destination;
}
async function attachPage() {
  page=await context.newPage();
  page.on('pageerror',e=>errors.push({step:current,error:e.message}));
  page.on('console',m=>{
    if(m.type()==='error')errors.push({step:current,console:m.text()});
  });
  page.on('dialog',async dialog=>{
    dialogs.push({step:current,type:dialog.type(),message:dialog.message()});
    if(dialog.type()==='prompt'&&cancelNextPrompt){cancelNextPrompt=false;await dialog.dismiss();return;}
    await dialog.accept(dialog.type()==='prompt'?'Room '+dialogs.length:undefined);
  });
  await page.goto(URL);
  await settle();
}
function multiPDF(){
 const stream='q 1 0 0 -1 0 400 cm 0 0 0 RG 4 w 30 30 200 140 re S 280 30 m 540 30 l 540 90 l 440 90 l 440 170 l 280 170 l h S 50 220 200 150 re S Q';
 const objs=['<< /Type /Catalog /Pages 2 0 R >>','<< /Type /Pages /Kids [3 0 R] /Count 1 >>','<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 400] /Resources << >> /Contents 4 0 R >>',`<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`];
 let txt='%PDF-1.4\n',offset=[0];objs.forEach((o,i)=>{offset.push(txt.length);txt+=`${i+1} 0 obj\n${o}\nendobj\n`;});
 const xref=txt.length;return Buffer.from(txt+`xref\n0 5\n0000000000 65535 f \n`+offset.slice(1).map(n=>String(n).padStart(10,'0')+' 00000 n \n').join('')+`trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
}
const session=()=>read('RoomCollectionWorkspace.candidateSnapshot()');
const attachment=()=>read(`ReferenceWorkspace.readFeatureAttachment('source-rooms',ReferenceWorkspace.getProjectState().contextToken)`);
const candidateDraft=()=>read("ReferenceWorkspace.readFeatureAttachment('room-candidates',ReferenceWorkspace.getProjectState().contextToken)");
async function historyValue(label) {
 const value={scene:await native(),rooms:await attachment(),draft:await candidateDraft(),session:await session(),
  contextToken:await read('ReferenceWorkspace.getProjectState().contextToken'),
  operation:await read('ReferenceWorkspace.getModelOperationState()'),
  undoLabel:await read("ReferenceWorkspace.historyActionLabel('undo')"),
  redoLabel:await read("ReferenceWorkspace.historyActionLabel('redo')")};
 (run.historyTrace??=[]).push({label,...value});
 console.log('HISTORY '+label+' '+JSON.stringify({rooms:value.rooms?.rooms.length,
  draftId:value.draft?.draftId??null,rowStatus:value.draft?.rows.map(row=>row.status)??null,
  ownerToken:value.session?.ownerToken??null,stale:value.session?.stale??null,
  nativePending:value.session?.nativePending??null,contextToken:value.contextToken,
  operation:value.operation,undoLabel:value.undoLabel,redoLabel:value.redoLabel}));
 return value;
}
// I65: parking is its own metadata history step; undo/redo restores saved values.
// R51/R52: a retired runtime owner is not the restored draft's freshness verdict.
function restoredHistory(actual,expected,previous) {
 if(actual.scene!==expected.scene||!equal(actual.rooms,expected.rooms)||!equal(actual.draft,expected.draft)||
    actual.contextToken===previous.contextToken)return false;
 if(expected.draft===null)return actual.session===null;
 const s=actual.session;
 return !!s&&s.ownerToken===actual.contextToken&&s.parked&&s.active===null&&!s.stale&&!s.nativePending&&
  s.draftId===expected.draft.draftId&&s.candidates.length===expected.draft.rows.length&&
  s.candidates.every((row,index)=>{
   const saved=expected.draft.rows[index];
   return row.id===saved.rowKey&&row.reviewed===false&&equal(row.points,saved.pointsMm)&&
    equal(row.rawInputs,saved.rawInputs)&&row.status===(saved.status==='existing'?'accepted':saved.status);
  });
}
// Hold genuine native Worker events at the consumer seam. Release after
// terminate is explicitly injected; it does not simulate the geometry engine.
function workerGate(){
 const Native=window.Worker,entries=[];
 window.__multiWorkers={entries,release:i=>{const e=entries[i];if(!e?.event||e.delivered)throw Error('missing held result');e.delivered=true;e.callback.call(e.owner,e.event);},restore:()=>{window.Worker=Native;}};
 window.Worker=class {
  constructor(script,options){
   if(new URL(script,location.href).pathname!=='/room-outline-worker.js')return new Native(script,options);
   const e={owner:this,delivered:false,terminated:0};entries.push(e);this.entry=e;this.native=new Native(script,options);
   this.native.addEventListener('message',event=>{e.event=event;e.callback=this.onmessage;});
   this.native.addEventListener('error',event=>this.onerror?.(event));this.native.addEventListener('messageerror',event=>this.onmessageerror?.(event));
  }
  postMessage(data,transfer){this.native.postMessage(data,transfer);}
  terminate(){this.entry.terminated++;this.native.terminate();}
 };
}
async function workerRaces(){
 await page.setViewportSize({width:1440,height:1000});await panel();await page.evaluate(workerGate);
 const scene=await native();await ctl('#roomNew');await wait(`window.__multiWorkers.entries[0]?.event`);
 await ctl('#refRoomCancel');await ctl('#roomNew');await wait(`window.__multiWorkers.entries[1]?.event`);
 await page.evaluate(()=>window.__multiWorkers.release(0));
 await check('late cancelled real Worker cannot clear new batch consumer',await read(`RoomOutlineWorkspace.hasWork&&RoomCollectionWorkspace.candidateSnapshot()===null&&window.__multiWorkers.entries[0].terminated===1&&window.__multiWorkers.entries[1].terminated===0`) && await native()===scene);
 await page.evaluate(()=>window.__multiWorkers.release(1));await wait(`RoomCollectionWorkspace.candidateSnapshot()?.total===3`);
 await check('new batch survives late predecessor and uses actual native Worker result',await read(`!RoomOutlineWorkspace.hasWork&&window.__multiWorkers.entries[1].terminated===1`) && await native()===scene);
 await ctl('#roomNew');await wait(`window.__multiWorkers.entries[2]?.event`);
 const workerState=()=>read(`(()=>{const e=window.__multiWorkers.entries[2];return {
  delivered:e.delivered,terminated:e.terminated,event:e.event.data,
  working:RoomOutlineWorkspace.hasWork,status:$('refRoomStatus').textContent};})()`);
 const held=await historyValue('worker-held-before-opacity'),heldWorker=await workerState();
 await disclose('#ulOpacity');await page.locator('#ulOpacity').focus();await page.locator('#ulOpacity').press('ArrowLeft');await settle();
 await wait(`!RoomCollectionWorkspace.candidateSnapshot()?.nativePending`);
 const changed=await historyValue('worker-held-after-opacity'),changedWorker=await workerState();
 await page.evaluate(()=>window.__multiWorkers.release(2));await wait(`!RoomOutlineWorkspace.hasWork`);
 const rejected=await historyValue('worker-rejected-after-opacity'),rejectedWorker=await workerState();
 const expectedRooms=structuredClone(held.rooms),display=expectedRooms.rooms.find(room=>room.boundaryRef.id===bid).display;
 display.opacity=Number((display.opacity-0.01).toFixed(2));
 // The in-flight result owns the complete pre-change operation stamp. R51 excludes
 // opacity from the anchor: unchanged idle rows remain fresh, while that result is refused.
 const idleValue=s=>{if(!s)return null;const {stamp,nativePending=false,reason='',...value}=s;return {...value,nativePending,reason};};
 const verdict={
  heldRealResult:heldWorker.working&&!heldWorker.delivered&&heldWorker.terminated===0&&
   heldWorker.event.ok===true&&heldWorker.event.result.total===3&&heldWorker.event.result.candidates.length===3,
  displayHistoryChanged:equal(changed.rooms,expectedRooms)&&changed.operation.revision===held.operation.revision+1&&
   changed.operation.undo!==held.operation.undo&&changed.operation.context===held.operation.context&&
   changed.operation.frame===held.operation.frame&&changed.operation.contextToken===held.operation.contextToken,
  idleRowsPreserved:!!held.session&&!!changed.session&&!changed.session.stale&&!changed.session.nativePending&&
   equal(idleValue(changed.session),idleValue(held.session))&&
   changed.session.stamp.planePin===held.session.stamp.planePin&&changed.session.stamp.roomsPin===held.session.stamp.roomsPin&&
   changed.session.stamp.owner.revision===changed.operation.revision&&equal(changed.draft,held.draft),
  deliveredAndRefused:changedWorker.working&&!changedWorker.delivered&&changedWorker.terminated===0&&
   equal(changedWorker.event,heldWorker.event)&&rejectedWorker.delivered&&rejectedWorker.terminated===1&&
   !rejectedWorker.working&&equal(rejectedWorker.event,heldWorker.event)&&
   !changedWorker.status.includes('未採用晚到候選')&&rejectedWorker.status.includes('未採用晚到候選'),
  resultDidNotWrite:equal(rejected,changed)&&held.scene===scene&&changed.scene===scene&&rejected.scene===scene
 };
 await check('changed source display/history refuses old batch result and keeps native rooms',
  Object.values(verdict).every(value=>value===true),{verdict,heldWorker,changedWorker,rejectedWorker});
 await ctl('#roomCandidatesDiscard');await page.evaluate(()=>window.__multiWorkers.restore());
}
async function previewRecovery(){
 const before=await native();
 await page.evaluate(()=>{
  const original=window.fetch.bind(window);window.__multiLoss={lost:false,block:true,commands:[],receipts:[],restore:()=>{window.fetch=original;}};
  window.fetch=async(input,options)=>{
   let body;try{body=JSON.parse(options?.body||'null');}catch{}
   const loss=window.__multiLoss;
   if(body?.receipt){loss.receipts.push(body.receipt);if(body.receipt===loss.requestId&&loss.block)throw new TypeError('Injected unavailable receipt');}
   if(body?.cmd){
    loss.commands.push({cmd:body.cmd,requestId:body.requestId});
    if(!loss.lost&&/^line preview boundary \d+ /.test(body.cmd)){
     const response=await original(input,options);loss.result=await response.clone().json();loss.requestId=body.requestId;loss.lost=true;
     if(!response.ok||!loss.result.ok)throw Error('Expected successfully executed native preview');
     throw new TypeError('Injected executed preview reply loss');
    }
   }
   return original(input,options);
  };
 });
 await ctl('#refRoomReviewed');await page.locator('#refRoomConfirm').click();await wait(`connection.phase==='error'&&RoomCollectionWorkspace.busy`);
 await check('lost executed preview keeps real lease and prevents unsafe parking',await read(`(async()=>{let refused=false;try{await RoomCollectionWorkspace.parkCandidates();}catch(_){refused=true;}return refused&&!!RoomCollectionWorkspace.transactionLease&&__multiLoss.result.ok;})()`));
 await page.evaluate(()=>{window.__multiLoss.block=false;});await page.locator('#connectionRetry').click();
 await wait(`connection.phase==='ready'&&!RoomCollectionWorkspace.busy`);
 await check('receipt recovery retires stale batch without replacing original room',await native()===before&&(await session()).stale&&await read(`!RoomOutlineWorkspace.hasWork&&!RoomCollectionWorkspace.hasWork&&fe.draft.pts.length===0`));
 await check('recovery reads original receipt and never resends executed preview',await read(`__multiLoss.commands.filter(c=>c.requestId===__multiLoss.requestId).length===1&&__multiLoss.receipts.length===2`));
 await page.evaluate(()=>window.__multiLoss.restore());await ctl('#roomCandidatesDiscard');await ctl('#roomNew');await wait(`RoomCollectionWorkspace.candidateSnapshot()?.total===3`);await ctl('[data-room-candidate="1"]');
}
async function main(){
 run.browser='Browser plugin not available';run.runtimeBefore=await runtime();
 await check('fresh isolated exact checkout',run.runtimeBefore.fresh===true&&path.resolve(run.runtimeBefore.root)===ROOT);
 browser=await chromium.launch({executablePath:process.env.GEOMETRY_CHROME||'/usr/bin/chromium',headless:true,env:{...process.env,LANG:'C.UTF-8',LC_ALL:'C.UTF-8'},args:['--no-sandbox','--no-proxy-server']});
 context=await browser.newContext({viewport:{width:1440,height:1000},acceptDownloads:true});
 await context.addInitScript(()=>Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true}));
 await attachPage();await check('page title',/構形 Canvas/.test(await page.title()));
 current='setup';fs.writeFileSync(path.join(OUT,'multi.pdf'),multiPDF());
 await newProject();await importSource(path.join(OUT,'multi.pdf'));await calibrate(4000);
 await propose();await confirm();const aNative=await read(`api('boundary ${bid}')`);
 await ctl('#roomNew');await wait(`!!RoomCollectionWorkspace.roomForBoundary(${bid})`);
 await select('#roomNewMethod','candidates');await ctl('#roomNew');
 await wait(`RoomCollectionWorkspace.candidateSnapshot()?.total===3`);
 let s=await session();await check('three independent candidate regions, A exact duplicate suppressed',s.total===3&&s.candidates[0].existing&&s.candidates[1].status==='pending'&&s.candidates[2].status==='pending',s);
 const expectedMm=[[[640,640],[4560,640],[4560,3360],[640,3360]],[[5640,640],[10760,640],[10760,1760],[8760,1760],[8760,3360],[5640,3360]],[[1040,4440],[4960,4440],[4960,7360],[1040,7360]]];
 await check('all ordered candidate millimetres match independent PDF/calibration oracle',s.candidates.every((c,i)=>equal(c.points,expectedMm[i])));
 await shot('desktop-list');const old=await native();
 current='candidate-B';await ctl('[data-room-candidate="1"]');
 await check('B uses new-room intent and cannot accept without reviewed',await read(`RoomCollectionWorkspace.controller.intent.roomId===null&&$('refRoomConfirm').disabled`));
 await ctl('#refRoomReviewed');cancelNextPrompt=true;await ctl('#refRoomConfirm');
 await check('cancelled room naming retires the real intent and preserves pending candidate',await read(`!RoomCollectionWorkspace.hasWork&&!RoomOutlineWorkspace.hasWork&&fe.draft.pts.length===0`) && await native()===old && (await session()).candidates[1].status==='pending');
 await ctl('[data-room-candidate="1"]');
 const oldInput=await page.locator('#refRoomLength').elementHandle(),oldApply=await page.locator('#refRoomSetLength').elementHandle();
 await fill('#refRoomLength','1234');await fill('#refRoomVertices','unapplied B raw');
 await ctl('[data-room-candidate="2"]');const cBefore=await read('RoomOutlineWorkspace.snapshot()');
 await oldInput.evaluate(e=>{e.value='9999';e.dispatchEvent(new Event('input',{bubbles:true}));});await oldApply.evaluate(e=>e.click());
 await check('fault-injected detached B input/click cannot modify C',equal(await read('RoomOutlineWorkspace.snapshot()'),cBefore));
 await ctl('[data-room-candidate="1"]');
 await check('switch keeps B raw separate from C',await page.locator('#refRoomVertices').inputValue()==='unapplied B raw');
 await ctl('#roomCandidatesPark');await check('park releases true editor owners, keeps raw and native',await read(`!RoomCollectionWorkspace.hasWork&&!RoomOutlineWorkspace.hasWork&&fe.draft.pts.length===0`)&&await native()===old&&(await session()).candidates[1].rawInputs.refRoomVertices==='unapplied B raw');
 const file1=await save('parked-A');await check('save leaves parked raw', (await session()).parked&&(await session()).candidates[1].rawInputs.refRoomVertices==='unapplied B raw');
 for(const failure of ['cancel','write']){
  await page.evaluate(f=>{window.__pickerCalled=false;window.showSaveFilePicker=async()=>{window.__pickerCalled=true;if(f==='cancel')throw new DOMException('test cancelled','AbortError');return {name:'fault.gcanvas',createWritable:async()=>{throw Error('injected write failure');}};};},failure);
  const parked=await session(),before=await native();await ctl('#objectWorkspace .project-save');
  await wait(`!ReferenceWorkspace.busy&&window.__pickerCalled`);
  await check('picker '+failure+' preserves parked raw and formal state',equal(await session(),parked)&&await native()===before);
 }
 await page.evaluate(()=>window.showSaveFilePicker=undefined);
 await ctl('[data-room-candidate="1"]');s=await session();
 await fill('#refRoomVertices',s.candidates[1].points.map(p=>p.join(',')).join('\n'));await ctl('#refRoomApplyVertices');
 await ctl('#refRoomReviewed');await ctl('#refRoomConfirm');await wait(`$('roomConfirm')`);await page.keyboard.press('Escape');await wait(`!RoomCollectionWorkspace.hasWork`);
 await check('cancelled native preview leaves A and pending B intact',await native()===old&&(await session()).candidates[1].status==='pending');
 await ctl('[data-room-candidate="1"]');await previewRecovery();
 const beforeB=await historyValue('before-B-accept');
 await ctl('#refRoomReviewed');await ctl('#refRoomConfirm');await wait(`$('roomConfirm')`);
 await ctl('#roomConfirm');await wait(`!RoomCollectionWorkspace.hasWork&&!RoomOutlineWorkspace.hasWork`);
 s=await session();await check('B accepted, A preserved, C still available',s.candidates[1].status==='accepted'&&!s.stale&&s.candidates[2].status==='pending'&&(await attachment()).rooms.length===2&&equal(await read(`api('boundary ${bid}')`),aNative),s);
 const acceptedB=await historyValue('after-B-accept');
 await shot('desktop-accepted-B');
 current='mobile-C';await page.setViewportSize({width:390,height:844});await panel();await ctl('[data-room-candidate="2"]');
 await fill('#refRoomLength','3900');await page.locator('#refRoomLength').press('Enter');
 await check('keyboard applies dimension without accepting',await read(`!RoomOutlineWorkspace.snapshot().reviewed&&$('refRoomConfirm').disabled`)&&(await attachment()).rooms.length===2);
 await ctl('#roomCandidatesPark');await shot('mobile-parked');const saved=await save('A-B-pending-C');
 const archive=require(path.join(ROOT,'geometry-web/vendor/fflate/umd/index.js')).unzipSync(fs.readFileSync(saved));
 const manifest=JSON.parse(Buffer.from(archive['manifest.json']).toString());
 await check('ZIP contains exact accepted rooms only, one original source and no candidate session',equal(manifest.featureAttachments.records.find(r=>r.kind==='source-rooms').value,await attachment())&&manifest.sources.length===1&&!JSON.stringify(manifest).includes('candidateId')&&!JSON.stringify(manifest).includes('unapplied B raw'));
 const parkedC=await historyValue('after-C-park-and-save');
 await history('undo');const undoPark=await historyValue('undo-C-park');
 await history('undo');const undoB=await historyValue('undo-B-accept');
 await check('undo restores parked draft then atomically removes B without reviving old work',
  undoPark.rooms.rooms.length===2&&undoB.rooms.rooms.length===1&&
  restoredHistory(undoPark,acceptedB,parkedC)&&restoredHistory(undoB,beforeB,undoPark),
  {park:undoPark,acceptance:undoB});
 await history('redo');const redoB=await historyValue('redo-B-accept');
 await history('redo');const redoPark=await historyValue('redo-C-park');
 await check('redo restores B and parked C as separate complete history steps',
  redoB.rooms.rooms.length===2&&redoPark.rooms.rooms.length===2&&
  restoredHistory(redoB,acceptedB,undoB)&&restoredHistory(redoPark,parkedC,redoB),
  {acceptance:redoB,park:redoPark});
 await panel();await ctl('#roomCandidatesDiscard');await workerRaces();
 current='accept-C';await ctl('#roomNew');await wait(`RoomCollectionWorkspace.candidateSnapshot()?.total===3`);
 await ctl('[data-room-candidate="2"]');await ctl('#refRoomReviewed');await ctl('#refRoomConfirm');await wait(`$('roomConfirm')`);await ctl('#roomConfirm');
 await wait(`!RoomCollectionWorkspace.hasWork&&!RoomOutlineWorkspace.hasWork`);
 await check('accepting C after B creates a third independent room',(await attachment()).rooms.length===3&&(await session()).candidates.every(c=>c.status==='accepted'));
 const complete=await native(),completeAttachment=await attachment(),completeFile=await save('all-accepted');
 await context.close();context=await browser.newContext({viewport:{width:390,height:844},acceptDownloads:true});
 await context.addInitScript(()=>Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true}));await attachPage();await newProject();
 await ctl('#fileMenuBtn');const chooser=page.waitForEvent('filechooser');await ctl('#btnOpenProject');await(await chooser).setFiles(completeFile);
 await wait(`!ReferenceWorkspace.busy&&oc.faces.filter(f=>f.kind==='boundary').length===3`);
 await check('fresh profile UI Open restores exact native and typed room attachment',await native()===complete&&equal(await attachment(),completeAttachment)&&(await session())===null);
 await shot('mobile-fresh-open');
 await check('no page errors',errors.length===0,errors);
}
main().catch(async error=>{run.error=error.stack;console.error(error.stack);if(page){await page.screenshot({path:path.join(OUT,'failure.png')}).catch(()=>{});fs.writeFileSync(path.join(OUT,'failure-state.json'),JSON.stringify(await page.evaluate(()=>({text:document.body.innerText,session:RoomCollectionWorkspace.candidateSnapshot(),draft:RoomOutlineWorkspace.snapshot(),operation:ReferenceWorkspace.getModelOperationState()})).catch(()=>({})),null,2));}process.exitCode=1;}).finally(async()=>{run.runtimeAfter=await runtime();run.sourceAfter={head:gitHead(),hashes:Object.fromEntries(['geometry-web/room-collection-workspace.js','geometry-web/room-outline-workspace.js','geometry-web/room-outline.js','geometry-web/room-outline-worker.js'].map(f=>[f,fileHash(path.join(ROOT,f))]))};run.results=results;run.errors=errors;run.dialogs=dialogs;run.finishedAt=new Date().toISOString();fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify(run,null,2));await browser?.close();});
