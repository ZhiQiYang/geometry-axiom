'use strict';
/* D41a / I52a: the explanation (取值說明) of one saved-space value take.
 *
 * It is written only by the matching native confirm receipt, in the same
 * history step; the complete project saves it; an unknown explanation format
 * or an undeclared capability is refused on load. Local Node checks with the
 * real ReferenceWorkspace and project store; DOM, PDF and picker are fakes.
 */
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
const S=P.Features.SpaceFinishProvenance,clone=value=>JSON.parse(JSON.stringify(value));
const SCENE='boundary 2 outline 17,-23 137,-23 137,77 17,77 hole 37,-3 37,17 57,17 57,-3\nplacement 2 on boundary 2 origin 0 0 2770 u +x v +y\n';
const SOURCE={origin:[0,0,2800],U:'+X',V:'+Y',N:'+Z'},TARGET={origin:[0,0,2770],U:'+X',V:'+Y',N:'+Z'};
function native(change=null){
  const value={schema:'saved-space-finish-provenance/1',modelId:'opaque-saved-model',inputSha256:'b'.repeat(64),resultSha256:'c'.repeat(64),
    faceKey:{kind:'generated-face',placementId:902},sourceSha256:'a'.repeat(64),sourceFrame:clone(SOURCE),structureSide:1,retreat:30,targetFrame:clone(TARGET),
    targets:[{type:'boundary',id:2,definitionSha256:'d'.repeat(64)},{type:'placement',id:2,definitionSha256:'e'.repeat(64)},{type:'finish-surface',id:5,definitionSha256:'f'.repeat(64)}]};
  if(change)change(value);
  return value;
}
const preview=(token=41,change=null)=>({token,valid:true,revision:8,schema:'saved-space-finish-copy-preview/1',capability:S.CAPABILITY,provenance:native(change),violations:[]});
function manifest(records){
  return {format:P.FORMAT,projectId:'sfc-project',name:'一次取值',sceneHash:'0'.repeat(64),sources:[],faces:[],featureAttachments:{schema:P.Features.SCHEMA,records}};
}
async function packed(){
  const value=S.append(null,S.fromNative(native(),'sfc-project'));
  return P.pack(SCENE,manifest([P.Features.record(S.KIND,value)]),new Map(),zip);
}
function tamper(bytes,change){
  const entries=zip.unzipSync(bytes),m=JSON.parse(Buffer.from(entries['manifest.json']).toString('utf8'));
  change(m);entries['manifest.json']=Buffer.from(JSON.stringify(m));return zip.zipSync(entries);
}
// A second, independent reader whose explanation module has not declared the capability.
function undeclaredStore(){
  const names=['space-finish-provenance.js','feature-attachments.js','project-store.js'].map(name=>require.resolve('../geometry-web/'+name));
  const saved=names.map(name=>require.cache[name]);
  for(const name of names)delete require.cache[name];
  const real=require(names[0]);
  require.cache[names[0]]={id:names[0],filename:names[0],loaded:true,exports:Object.freeze({...real,DECLARED:false})};
  try{return require(names[2]);}
  finally{names.forEach((name,i)=>{if(saved[i])require.cache[name]=saved[i];else delete require.cache[name];});}
}

test('I52A_CAPABILITY_DECLARED_TOGETHER: the reader and the native operation declare saved-space-finish-copy/1 in the same change',()=>{
  assert.equal(S.CAPABILITY,'saved-space-finish-copy/1');
  assert.equal(S.DECLARED,true,'I52A_READER_DECLARES_CAPABILITY');
  const bridge=fs.readFileSync(path.join(__dirname,'../geometry-web/space_finish_copy_bridge.inc'),'utf8');
  assert.equal(bridge.match(/^#define SFC_CAPABILITY_DECLARED (\d)$/m)?.[1],'1','I52A_NATIVE_DECLARES_CAPABILITY');
});
test('I52A_PROVENANCE_RECORD_EXACT: every D41a field, typed targets and O_t=O_s-d*n are required',()=>{
  const record=S.fromNative(native(),'sfc-project');
  assert.deepEqual(Object.keys(record),['schema','projectScope','modelId','inputSha256','resultSha256','faceKey','sourceSha256','sourceFrame','structureSide','retreat','targetFrame','targets'],'I52A_RECORD_FIELDS');
  assert.equal(record.projectScope,'sfc-project','I52A_RECORD_PROJECT');
  assert.ok(S.fromNative(native(v=>{v.retreat=0;v.targetFrame=clone(SOURCE);}),'p'),'I52A_EXPLICIT_ZERO_COPLANAR');
  assert.ok(S.fromNative(native(v=>{v.structureSide=-1;v.targetFrame.origin=[0,0,2830];}),'p'),'I52A_NEGATIVE_SIDE');
  for(const [label,change] of [
    ['WRONG_DIRECTION',v=>{v.targetFrame.origin=[0,0,2830];}],['AXES',v=>{v.targetFrame={origin:[0,0,2770],U:'-X',V:'+Y',N:'-Z'};}],
    ['NEGATIVE_D',v=>{v.retreat=-30;v.targetFrame.origin=[0,0,2830];}],['FRACTION',v=>{v.retreat=12.5;}],['SIDE_ZERO',v=>{v.structureSide=0;}],
    ['MISSING_TARGET',v=>{v.targets.pop();}],['TARGET_ORDER',v=>{v.targets.reverse();}],['TARGET_ID_ZERO',v=>{v.targets[0].id=0;}],
    ['FACE_KIND',v=>{v.faceKey.kind='placement';}],['HASH',v=>{v.sourceSha256='A'.repeat(64);}],['EXTRA',v=>{v.note='x';}],['SCHEMA',v=>{v.schema='saved-space-finish-provenance/2';}]])
    assert.throws(()=>S.fromNative(native(change),'p'),/取值說明不合法/,'I52A_RECORD_REFUSED_'+label);
  assert.throws(()=>S.fromNative(native(),''),/取值說明不合法/,'I52A_RECORD_PROJECT_REQUIRED');
});
test('I52A_PROJECT_SAVES_PROVENANCE: the complete project keeps the explanation and requires the capability; the scene does not carry it',async()=>{
  const opened=await P.unpack(await packed(),zip);
  assert.ok(['geometry-canvas/19','geometry-canvas/20','geometry-canvas/21'].includes(opened.manifest.format),'I52A_PROJECT_FORMAT_19_OR_LATER');
  assert.ok(opened.manifest.requiredCapabilities.includes(S.CAPABILITY),'I52A_PROJECT_REQUIRES_CAPABILITY');
  const records=opened.manifest.featureAttachments.records.filter(record=>record.kind===S.KIND);
  assert.equal(records.length,1);
  assert.deepEqual(records[0].value,{schema:S.SCHEMA,records:[S.fromNative(native(),'sfc-project')]},'I52A_PROJECT_EXACT_EXPLANATION');
  assert.doesNotMatch(opened.scene,/opaque-saved-model|provenance|modelId/,'I52A_SCENE_HAS_NO_EXPLANATION');
});
test('I52A_UNKNOWN_PROVENANCE_FORMAT_REJECTED: a changed explanation version, field, capability or project format is refused on load',async()=>{
  const bytes=await packed(),record=m=>m.featureAttachments.records.find(r=>r.kind===S.KIND);
  for(const [label,change] of [
    ['SET_VERSION',m=>{record(m).schema='saved-space-finish-provenance-set/2';record(m).value.schema='saved-space-finish-provenance-set/2';}],
    ['VALUE_VERSION',m=>{record(m).value.schema='saved-space-finish-provenance-set/2';}],
    ['RECORD_VERSION',m=>{record(m).value.records[0].schema='saved-space-finish-provenance/2';}],
    ['RECORD_EXTRA_FIELD',m=>{record(m).value.records[0].followsModel=true;}],
    ['RECORD_WRONG_FRAME',m=>{record(m).value.records[0].targetFrame.origin[2]=2800;}],
    ['CAPABILITY_DROPPED',m=>{m.requiredCapabilities=m.requiredCapabilities.filter(c=>c!==S.CAPABILITY);}],
    ['CAPABILITY_VERSION',m=>{m.requiredCapabilities=m.requiredCapabilities.map(c=>c===S.CAPABILITY?'saved-space-finish-copy/2':c);}],
    ['OLD_FORMAT',m=>{m.format='geometry-canvas/18';}]])
    await assert.rejects(()=>P.unpack(tamper(bytes,change),zip),Error,'I52A_UNKNOWN_FORMAT_REFUSED_'+label);
  // The refusal names the explanation, not only a generic capability mismatch.
  await assert.rejects(()=>P.unpack(tamper(bytes,m=>{m.requiredCapabilities=m.requiredCapabilities.filter(c=>c!==S.CAPABILITY);}),zip),
    /空間面取值說明須使用第 19 版以上格式並保留 saved-space-finish-copy\/1 能力/,'I52A_EXPLANATION_WITHOUT_CAPABILITY_NAMED');
  const unrelated=await P.pack(SCENE,manifest([]),new Map(),zip);
  await assert.rejects(()=>P.unpack(tamper(unrelated,m=>{m.requiredCapabilities=[...(m.requiredCapabilities||[]),S.CAPABILITY];}),zip),Error,'I52A_CAPABILITY_WITHOUT_EXPLANATION_REFUSED');
});
test('I52A_UNDECLARED_READER_REFUSES: a reader without the declared capability neither opens nor saves an explanation',async()=>{
  const old=undeclaredStore(),bytes=await packed();
  assert.equal(old.Features.SpaceFinishProvenance.DECLARED,false);
  await assert.rejects(()=>old.unpack(bytes,zip),Error,'I52A_UNDECLARED_READER_REFUSES_PROJECT');
  const value=S.append(null,S.fromNative(native(),'sfc-project'));
  await assert.rejects(async()=>old.pack(SCENE,manifest([old.Features.record(S.KIND,value)]),new Map(),zip),Error,'I52A_UNDECLARED_WRITER_REFUSES');
});

async function workspace(){
  const f=await fixture();f.env.connection.session='sfc-session';
  const w=f.w,state=()=>({attachments:clone(w.context().featureAttachments||[]),undo:w.history.undo.length,redo:w.history.redo.length,revision:w.getProjectState().revision});
  return {f,w,state};
}
function confirm(w,token,result){
  const cmd='space-finish-copy-confirm '+token,stamp=w.beginTimberConfirmation(String(token),cmd);
  try{w.observe(cmd,result);}finally{w.finishAssemblyConfirmation(stamp,result);}
}
test('I52A_CONFIRM_ADDS_PROVENANCE_IN_SAME_HISTORY_STEP: prepare writes nothing; the matching receipt adds one undoable step with the explanation',async()=>{
  const {w,state}=await workspace(),before=state(),lease=w.beginTimberPreview('space-finish-copy');
  const record=w.prepareSpaceFinishCopy(lease,preview());
  assert.equal(record.projectScope,w.getProjectState().id,'I52A_PROJECT_SCOPE_IS_CURRENT_PROJECT');
  assert.deepEqual(state(),before,'I52A_PREPARE_ZERO_WRITE');
  assert.equal(w.readFeatureAttachment(S.KIND),null);
  confirm(w,41,{ok:true,history_changed:true,revision:9,transaction_id:'41',definition_sha256:'9'.repeat(64),provenance:native()});
  const after=state();
  assert.equal(after.undo,before.undo+1,'I52A_ONE_HISTORY_ENTRY');
  assert.deepEqual(w.readFeatureAttachment(S.KIND),{schema:S.SCHEMA,records:[record]},'I52A_EXPLANATION_WRITTEN_WITH_COMMIT');
  w.observe('line undo',{ok:true});
  assert.equal(w.readFeatureAttachment(S.KIND),null,'I52A_ONE_UNDO_REMOVES_EXPLANATION');
  assert.equal(w.history.undo.length,before.undo,'I52A_UNDO_SAME_STEP');
  w.observe('line redo',{ok:true});
  assert.deepEqual(w.readFeatureAttachment(S.KIND),{schema:S.SCHEMA,records:[record]},'I52A_REDO_RESTORES_EXPLANATION');
});
test('I52A_CANCEL_AND_REFUSAL_ZERO_WRITE: releasing the lease or a refused receipt leaves attachments and history unchanged',async()=>{
  const {w,state}=await workspace(),before=state();
  let lease=w.beginTimberPreview('space-finish-copy');w.prepareSpaceFinishCopy(lease,preview());w.finishTimberPreview(lease);
  assert.deepEqual(state(),before,'I52A_CANCEL_ZERO_WRITE');
  assert.throws(()=>w.beginTimberConfirmation('41','space-finish-copy-confirm 41'),/./,'I52A_CANCELLED_LEASE_CANNOT_CONFIRM');
  lease=w.beginTimberPreview('space-finish-copy');w.prepareSpaceFinishCopy(lease,preview(42));
  confirm(w,42,{ok:false,error:'STALE'});
  assert.deepEqual(state(),before,'I52A_REFUSED_RECEIPT_ZERO_WRITE');
  lease=w.beginTimberPreview('space-finish-copy');w.prepareSpaceFinishCopy(lease,preview(43));
  confirm(w,43,{ok:true,history_changed:false,transaction_id:'43',provenance:native()});
  assert.equal(w.readFeatureAttachment(S.KIND),null,'I52A_UNCHANGED_HISTORY_NO_EXPLANATION');
});
test('I52A_MISMATCHED_RECEIPT_REFUSED: a receipt for another token or explanation writes no attachment',async()=>{
  for(const [label,result] of [
    ['TOKEN',{ok:true,history_changed:true,transaction_id:'40',provenance:native()}],
    ['PROVENANCE',{ok:true,history_changed:true,transaction_id:'41',provenance:native(v=>{v.retreat=0;v.targetFrame=clone(SOURCE);})}],
    ['MISSING',{ok:true,history_changed:true,transaction_id:'41'}]]){
    const {w,state}=await workspace(),before=state(),lease=w.beginTimberPreview('space-finish-copy');w.prepareSpaceFinishCopy(lease,preview());
    assert.throws(()=>confirm(w,41,result),/一次取值候選不符/,'I52A_RECEIPT_MISMATCH_'+label);
    assert.deepEqual(state().attachments,before.attachments,'I52A_RECEIPT_MISMATCH_NO_ATTACHMENT_'+label);
    assert.equal(state().undo,before.undo,'I52A_RECEIPT_MISMATCH_NO_HISTORY_'+label);
  }
});
test('I52A_EXPLANATION_ONLY_FROM_RECEIPT: the attachment cannot be edited directly and an invalid candidate is not bound',async()=>{
  const {w,state}=await workspace(),before=state();
  assert.throws(()=>w.setFeatureAttachment(S.KIND,S.append(null,S.fromNative(native(),w.getProjectState().id))),/確認回執/,'I52A_NO_DIRECT_EDIT');
  const lease=w.beginTimberPreview('space-finish-copy');
  assert.throws(()=>w.prepareSpaceFinishCopy(lease,{...preview(),valid:false}),/./,'I52A_INVALID_CANDIDATE_NOT_BOUND');
  assert.throws(()=>w.prepareSpaceFinishCopy(lease,{...preview(),capability:null}),/./,'I52A_UNDECLARED_CANDIDATE_NOT_BOUND');
  assert.throws(()=>w.prepareSpaceFinishCopy(lease,preview(41,v=>{v.targetFrame.origin[2]=2830;})),/取值說明不合法/,'I52A_WRONG_FRAME_NOT_BOUND');
  assert.throws(()=>w.prepareSpaceFinishCopy(w.beginTimberPreview('pf6'),preview()),/./,'I52A_FOREIGN_LEASE_NOT_BOUND');
  assert.deepEqual(state(),before);
});

// ---- Review follow-ups (wh49rev2) ----
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
test('D1_EXPLANATION_RETREAT_BOUND_IS_D1: an explanation with d above 100000000 is refused; d=100000000 is accepted (公理層.md:94-96)',()=>{
  // Source z=2800, s=+1: O_t stays inside D1 for both, so only the d bound decides.
  const at=d=>native(v=>{v.retreat=d;v.targetFrame.origin=[0,0,2800-d];});
  assert.equal(S.fromNative(at(100000000),'p').retreat,100000000,'D1_EXPLANATION_LIMIT_ACCEPTED');
  assert.throws(()=>S.fromNative(at(100000001),'p'),/取值說明不合法/,'D1_EXPLANATION_ABOVE_LIMIT_REFUSED');
  // Source z=99000000: d=150000000 keeps O_t=-51000000 inside D1, so only the d bound refuses it.
  const far=native(v=>{v.sourceFrame.origin=[0,0,99000000];v.retreat=150000000;v.targetFrame.origin=[0,0,-51000000];});
  assert.throws(()=>S.fromNative(far,'p'),/取值說明不合法/,'D1_EXPLANATION_150M_REFUSED');
  assert.throws(()=>S.validate({schema:S.SCHEMA,records:[{schema:far.schema,projectScope:'p',...Object.fromEntries(Object.entries(far).filter(([k])=>k!=='schema'))}]}),
    /取值說明不合法/,'D1_EXPLANATION_ABOVE_LIMIT_REFUSED_ON_LOAD');
});
test('I52A_CAPACITY_MORE_THAN_MAX_EXPLANATIONS_REFUSED: the declared explanation capacity is reachable within the attachment budget; one more never yields a confirmable candidate and is refused on load (公理層.md:1889)',async()=>{
  // Worst case for nodes and bytes with ASCII ids: longest ids and D1-extreme coordinates.
  const widest=S.fromNative(native(v=>{v.modelId='m'.repeat(128);v.faceKey.placementId=4294967295;v.sourceFrame.origin=[-100000000,-100000000,0];
    v.retreat=100000000;v.targetFrame.origin=[-100000000,-100000000,-100000000];v.targets.forEach(t=>{t.id=4294967295;});}),'p'.repeat(256));
  const at=(n,record)=>({schema:S.SCHEMA,records:Array.from({length:n},()=>clone(record))});
  assert.equal(S.MAX_RECORDS,64,'I52A_CAPACITY_IS_64_EXPLANATIONS');
  assert.ok(P.Features.record(S.KIND,at(S.MAX_RECORDS,widest)),'I52A_CAPACITY_REACHABLE_WITHIN_ATTACHMENT_BUDGET');
  // That guarantee is for ASCII ids. The same ids in 3-byte UTF-8 exceed the generic attachment budget before 64;
  // the generic layer then refuses the set itself, so an over-budget set is still never stored.
  const wide={...clone(widest),modelId:'模'.repeat(128),projectScope:'專'.repeat(256)};
  assert.ok(S.validateRecord(wide),'I52A_NON_ASCII_LONGEST_IDS_ARE_LEGAL_RECORDS');
  assert.ok(P.Features.record(S.KIND,at(32,wide)),'I52A_NON_ASCII_HALF_SET_FITS');
  assert.throws(()=>P.Features.record(S.KIND,at(S.MAX_RECORDS,wide)),/功能附件超過容量上限/,'I52A_NON_ASCII_FULL_SET_REFUSED_BY_ATTACHMENT_BUDGET');
  // The exact boundary the capacity note states: 61 such records fit, the 62nd is refused by the generic budget.
  assert.ok(P.Features.record(S.KIND,at(61,wide)),'I52A_NON_ASCII_61_FIT');
  assert.throws(()=>P.Features.record(S.KIND,at(62,wide)),/功能附件超過容量上限/,'I52A_NON_ASCII_62ND_REFUSED_BY_ATTACHMENT_BUDGET');
  const record=S.fromNative(native(),'sfc-project'),full=at(S.MAX_RECORDS,record);
  assert.ok(S.validate(full),'I52A_MAX_EXPLANATIONS_ACCEPTED');
  assert.throws(()=>S.validate({...full,records:[...full.records,clone(record)]}),/容量/,'I52A_ONE_MORE_EXPLANATION_REFUSED');
  assert.throws(()=>S.append(full,record),/容量/,'I52A_APPEND_ONE_MORE_REFUSED');
  const {w,state}=await workspace();
  w.context().featureAttachments=[P.Features.record(S.KIND,full)];
  const before=state(),lease=w.beginTimberPreview('space-finish-copy');
  assert.throws(()=>w.prepareSpaceFinishCopy(lease,preview()),/容量/,'I52A_FULL_PREPARE_REFUSED');
  assert.deepEqual(state(),before,'I52A_FULL_ZERO_WRITE');
  assert.throws(()=>w.beginTimberConfirmation('41','space-finish-copy-confirm 41'),/./,'I52A_FULL_NOT_CONFIRMABLE');
});
test('D41A_SAVED_EXPLANATION_PRESENTED_AS_HISTORY: the saved explanation is shown read-only for the same typed number, never as in sync with the model (公理層.md:877)',async()=>{
  const value=S.append(null,S.fromNative(native(),'sfc-project')),models=[{id:'opaque-saved-model',input:{mode:'plan'}}];
  const html=options=>S.render(S.presentation(value,{boundaryId:2,finishId:5,...options}),esc);
  const present=html({models});
  assert.match(present,/data-pf-sfc-provenance/,'D41A_PRESENTATION_SECTION');
  assert.match(present,/取值說明（歷史，唯讀）/);
  assert.match(present,/保存模型 opaque-saved-model 的一版（輸入 bbbbbbbbbbbb…、結果 cccccccccccc…）、生成面 #902/,'D41A_PRESENTATION_MODEL_VERSION');
  assert.match(present,/沿 \+Z 的反方向退縮 30 mm（s＝\+1）/,'D41A_PRESENTATION_RETREAT');
  assert.match(present,/來源框架：原點 0、0、2800 mm；U \+X、V \+Y、N \+Z/,'D41A_PRESENTATION_SOURCE_FRAME');
  assert.match(present,/新面框架：原點 0、0、2770 mm；U \+X、V \+Y、N \+Z/,'D41A_PRESENTATION_TARGET_FRAME');
  assert.match(present,/邊界 #2、承載面 #2、完成面 #5/,'D41A_PRESENTATION_HISTORICAL_TARGETS');
  assert.match(present,/身分未證明/,'D41A_PRESENTATION_IDENTITY_UNPROVEN');
  assert.match(present,/不隨模型變動，也不表示目前與來源同步/,'D41A_PRESENTATION_NOT_IN_SYNC');
  assert.match(present,/目前專案仍有同 id 的保存模型，本說明不核對它是否仍為當時版本/,'D41A_PRESENTATION_MODEL_PRESENT_UNVERIFIED');
  assert.doesNotMatch(present,/<button|<input|<select|<textarea|<a /,'D41A_PRESENTATION_READ_ONLY');
  assert.equal(html({models:[{id:'opaque-saved-model',input:{mode:'plan',settings:{height:3100}},result:{changed:true}}]}),present,'D41A_PRESENTATION_IGNORES_MODEL_CONTENT');
  const deleted=html({models:[]});
  assert.match(deleted,/目前專案已沒有此保存模型/,'D41A_PRESENTATION_MODEL_DELETED');
  assert.equal(deleted.replace(/目前專案[^<]*/,''),present.replace(/目前專案[^<]*/,''),'D41A_PRESENTATION_SAME_HISTORY_WHEN_DELETED');
  assert.deepEqual(S.presentation(value,{boundaryId:3,finishId:5,models}),[],'D41A_PRESENTATION_OTHER_BOUNDARY');
  assert.deepEqual(S.presentation(value,{boundaryId:2,finishId:6,models}),[],'D41A_PRESENTATION_OTHER_FINISH');
  assert.deepEqual(S.presentation(null,{boundaryId:2,finishId:5,models}),[],'D41A_PRESENTATION_NO_ATTACHMENT');
  assert.equal(S.render([],esc),'');
  const zero=S.append(null,S.fromNative(native(v=>{v.retreat=0;v.targetFrame=clone(SOURCE);}),'sfc-project'));
  assert.match(S.render(S.presentation(zero,{boundaryId:2,finishId:5,models}),esc),/d＝0，與來源面共面/,'D41A_PRESENTATION_EXPLICIT_ZERO');
  // Save and reopen: the reopened explanation presents the same history.
  const opened=await P.unpack(await packed(),zip),reopened=opened.manifest.featureAttachments.records.find(r=>r.kind===S.KIND).value;
  assert.equal(S.render(S.presentation(reopened,{boundaryId:2,finishId:5,models:[]}),esc),deleted,'D41A_PRESENTATION_AFTER_REOPEN');
});
