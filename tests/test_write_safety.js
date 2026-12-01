'use strict';
// H6 executes shipped save/export owners with controlled I/O, not Chromium.
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const WEB=path.resolve(__dirname,'../geometry-web');
const source=file=>fs.readFileSync(path.join(WEB,file),'utf8');
function between(text,begin,end){const a=text.indexOf(begin),b=text.indexOf(end,a+begin.length);assert.ok(a>=0&&b>a,'H6_PRODUCT_FRAGMENT_ANCHOR '+begin);return text.slice(a,b);}
const turn=()=>new Promise(resolve=>setImmediate(resolve));

for(const stage of ['create','write','close'])test('H6_PROJECT_'+stage.toUpperCase()+'_FAIL_CLOSED',async()=>{
 const f=await fixture(),fault=Error('controlled '+stage+' failure'),old=Uint8Array.of(7,0,9);let disk=old,staged,aborts=0;
 f.env.window.showSaveFilePicker=async()=>({createWritable:async()=>{
  if(stage==='create')throw fault;
  return {write:async bytes=>{staged=bytes.slice();if(stage==='write')throw fault;},
   close:async()=>{if(stage==='close')throw fault;disk=staged;},abort:async()=>{aborts++;staged=null;}};
 }});
 await assert.rejects(f.w.save(),error=>error===fault);
 assert.deepEqual(disk,old,'H6_PROJECT_OLD_FILE_UNCHANGED');
 assert.equal(aborts,stage==='create'?0:1,'H6_PROJECT_OWNED_WRITER_ABORTED');
 const state=f.w.getProjectState();assert.equal(state.saved,false);assert.equal(f.w.context().downloaded,false);
 assert.equal(f.w.busy,false);assert.equal(f.w.context().provenance.lastSavedAt,null);
 assert.ok(f.statuses.some(s=>/專案未保存/.test(s)),'H6_PROJECT_FAILURE_VISIBLE');
});
test('H6_PROJECT_ABORT_FAILURE_PRESERVES_PRIMARY_ERROR',async()=>{
 const f=await fixture(),fault=Error('write refused');
 f.env.window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async()=>{throw fault;},close:async()=>{},abort(){throw Error('abort refused');}})});
 await assert.rejects(f.w.save(),error=>error===fault,'H6_PROJECT_PRIMARY_ERROR');
 assert.equal(f.w.getProjectState().saved,false);
});
test('H6_PROJECT_ONLY_CLOSE_ACK_COMMITS_SAVED_STATE',async()=>{
 const f=await fixture();let finish,staged,disk=Uint8Array.of(4,2);const old=disk;
 const close=new Promise(resolve=>{finish=resolve;});
 f.env.window.showSaveFilePicker=async()=>({createWritable:async()=>({write:async bytes=>{staged=bytes.slice();},close:async()=>{await close;disk=staged;},abort:async()=>{}})});
 const saving=f.w.save();while(!staged)await turn();
 assert.equal(disk,old);assert.equal(f.w.getProjectState().saved,false);finish();await saving;
 assert.equal(disk,staged);assert.equal(f.w.getProjectState().saved,true);
});

function downloadEnv(stage){
 const revoked=[],timers=[],messages=[],fault=Error('controlled '+stage+' failure');let urls=0,clicks=0;
 const env={Blob:class extends Blob{constructor(...args){if(stage==='blob')throw fault;super(...args);}},
  URL:{createObjectURL(){if(stage==='url')throw fault;urls++;return 'blob:h6';},revokeObjectURL:url=>revoked.push(url)},
  document:{createElement(){if(stage==='element')throw fault;return {click(){if(stage==='click')throw fault;clicks++;},remove(){}};}},
  setTimeout:fn=>{timers.push(fn);return timers.length;},setStatus:s=>messages.push(s),toast:s=>messages.push(s),message:s=>messages.push(s),report:s=>messages.push(s)};
 return {env,revoked,messages,fault,get urls(){return urls;},get clicks(){return clicks;},release(){for(const fn of timers)fn();}};
}
for(const stage of ['blob','url','element','click'])test('H6_PROJECT_DOWNLOAD_'+stage.toUpperCase(),async()=>{
 const f=await fixture(),d=downloadEnv(stage),document={...f.env.document,...d.env.document};Object.assign(f.env,d.env,{document});delete f.env.window.showSaveFilePicker;
 await assert.rejects(f.w.save(),error=>error===d.fault);
 d.release();assert.equal(d.revoked.length,d.urls,'H6_PROJECT_DOWNLOAD_URL_RELEASED');
 assert.equal(f.w.getProjectState().saved,false);assert.equal(f.w.context().downloaded,false);
 assert.equal(f.w.context().provenance.lastDownloadAt,null);
 assert.ok(d.messages.some(s=>/專案未保存/.test(s)),'H6_PROJECT_DOWNLOAD_FAILURE_VISIBLE');
});

function sceneExporter(d,reply){const button={};Object.assign(d.env,{$:()=>button,api:async()=>reply});
 vm.runInNewContext(between(source('app.js'),'$("btnExport").onclick = async () => {','window.addEventListener("keydown", async e => {'),d.env);return button.onclick;}
for(const stage of ['blob','url','element','click'])test('H6_SCENE_DOWNLOAD_'+stage.toUpperCase(),async()=>{
 const d=downloadEnv(stage),invoke=sceneExporter(d,{ok:true,text:'placement 1\n'});
 await assert.doesNotReject(invoke,'H6_SCENE_DOWNLOAD_REPORTS_FAILURE');d.release();
 assert.ok(d.messages.some(s=>/匯出失敗/.test(s)),'H6_SCENE_FAILURE_VISIBLE');
 assert.equal(d.revoked.length,d.urls,'H6_SCENE_DOWNLOAD_URL_RELEASED');assert.equal(d.clicks,0);
});
test('H6_SCENE_DOWNLOAD_IS_NOT_DISK_ACK',async()=>{
 const d=downloadEnv('none');await sceneExporter(d,{ok:true,text:'placement 1\n'})();d.release();
 assert.equal(d.clicks,1);assert.ok(d.messages.some(s=>/下載/.test(s)&&/確認/.test(s)),'H6_SCENE_DOWNLOAD_NOT_SAVED');
 assert.equal(d.revoked.length,1);
});
test('H6_SCENE_NATIVE_IO_REFUSAL_NEVER_CREATES_BLOB',async()=>{
 const d=downloadEnv('none');await sceneExporter(d,{ok:false,code:'IO',error:''})();
 assert.equal(d.urls,0);assert.equal(d.clicks,0);assert.ok(d.messages.some(s=>/匯出失敗/.test(s)),'H6_SCENE_IO_FALLBACK_MESSAGE');
});
test('H6_SCENE_MISSING_TEXT_REFUSED',async()=>{
 const d=downloadEnv('none');await sceneExporter(d,{ok:true})();
 assert.equal(d.urls,0,'H6_SCENE_NO_UNDEFINED_OUTPUT');assert.equal(d.clicks,0);
 assert.ok(d.messages.some(s=>/匯出失敗/.test(s)),'H6_SCENE_MISSING_TEXT_MESSAGE');
});

function recoveryWriter(failCommit=false){
 const old={bytes:Uint8Array.of(3,1,4),updatedAt:'old'},records=new Map([['project',old]]);let aborted=0;
 const db={transaction(){let stopped=false,staged=new Map(records);const tx={error:null,
  objectStore:()=>({put(value,key){staged.set(key,value);return {result:key};}}),
  abort(){aborted++;stopped=true;queueMicrotask(()=>tx.onabort?.());}};
  setImmediate(()=>{if(stopped)return;if(failCommit){tx.error=Error('quota refused');tx.onabort?.();return;}
   records.clear();for(const [k,v] of staged)records.set(k,v);tx.oncomplete?.();});return tx;}};
 const env={recoveryDB:db};vm.runInNewContext(between(source('reference-workspace.js'),'  function recoveryStore(mode,operation) {','  const sceneFingerprint'),env);
 return {write:env.recoveryStore,records,old,get aborted(){return aborted;}};
}
test('H6_RECOVERY_OPERATION_FAILURE_ABORTS_TRANSACTION',async()=>{
 const r=recoveryWriter(),fault=Error('operation failed after staged put');
 await assert.rejects(r.write('readwrite',store=>{store.put({bytes:Uint8Array.of(9)},'project');throw fault;}),error=>error===fault);
 await turn();assert.equal(r.aborted,1,'H6_RECOVERY_ABORT_OWNED_TRANSACTION');
 assert.equal(r.records.get('project'),r.old,'H6_RECOVERY_OLD_BYTES_AFTER_OPERATION_FAILURE');
});
test('H6_RECOVERY_COMMIT_FAILURE_PRESERVES_PREVIOUS_RECORD',async()=>{
 const r=recoveryWriter(true);await assert.rejects(r.write('readwrite',store=>store.put({bytes:Uint8Array.of(9)},'project')),/quota refused/);
 assert.equal(r.records.get('project'),r.old,'H6_RECOVERY_OLD_BYTES_AFTER_COMMIT_FAILURE');
});
test('H6_RECOVERY_SUCCESS_PUBLISHES_ONE_COMPLETE_RECORD',async()=>{
 const r=recoveryWriter(),record={bytes:Uint8Array.of(8,6,7),updatedAt:'new'},pending=r.write('readwrite',store=>store.put(record,'project'));
 assert.equal(r.records.get('project'),r.old);await pending;assert.equal(r.records.get('project'),record);
});

const exportsUnderTest=[
 {name:'TIMBER_CSV',file:'app.js',begin:'async function feExportTimberSchedule() {',end:'const faceProjectionDrafts',call:'feExportTimberSchedule()',
  setup(env){const view={ids:[1],includeDerived:true,unit:'mm',order:'id'},context={},snapshot={sourceFingerprint:'pin',surface:1};
   Object.assign(env,{oc:{edit:{}},fe:{scheduleView:view,timberReferenceData:{},guidesLoadSeq:1},feTimberScheduleSnapshot:()=>snapshot,
    ReferenceWorkspace:{context:()=>context,getProjectState:()=>({revision:1})},apiRequest:async()=>({ok:true,sourceFingerprint:'pin'}),TimberSchedule:{csv:()=> 'id,length\n1,100\n'}});}},
 {name:'CUTTING_CSV',file:'cutting-workspace.js',begin:'   download:csv=>{',end:'\n  if(!activeSession)',call:'exportCutting("csv")',rejects:true,
  transform:fragment=>'const exportCutting='+fragment.trim().slice('download:'.length,-2)+';'},
 {name:'PARAMETER',file:'parameters.js',begin:'  function exportPackage(selected) {',end:'  function relations(',call:'exportPackage([])',extras:{cards:()=>[]}},
 {name:'ENGINEERING',file:'engineering-workspace.js',begin:'  async function exportPackage() {',end:'  return {configure,open,close',call:'exportPackage()',extras:{state:{snapshot:{materials:[],methods:[]}},packageRecords:x=>x,validatePackage:()=>{}}},
 {name:'SOURCE_CSV',file:'source-inspector-app.js',begin:'  function exportSnapshotCSV(',end:'  async function navigate(',call:'exportSnapshotCSV("csv",{modelId:"m"})',rejects:true},
 {name:'NOTES',file:'document-cases.js',begin:'    function exportNotes() {',end:'    function showCase(',call:'exportNotes()',extras:{bundle:{},currentNotes:()=>({}),serializeNotes:()=>'{"notes":[]}',downloads:new Set(),root:{append(){}}}},
 {name:'SPACE_MODEL',file:'space-workspace.js',begin:'  function exportModel(){',line:true,call:'exportModel()',extras:{state:{result:{space:{schema:'model/3'}}},$:id=>({value:id==='smExportKind'?'space':'room'})}},
 {name:'SECTION_MODEL',file:'section-profile-workspace.js',begin:'  async function exportModel(){',line:true,call:'exportModel()',rejects:true,
  extras:{model:{schema:'model/3'},modelPin:{generation:1,revision:1,scene:'scene',history:[],runId:1},state:{generation:1},live:()=>true,command:async name=>name==='section-profile-read'?{revision:1}:{text:'scene'},ReferenceWorkspace:{getModelOperationState:()=>[]}}}
];
for(const spec of exportsUnderTest)for(const stage of ['element','click'])test('H6_'+spec.name+'_'+stage.toUpperCase()+'_FAILURE',async()=>{
 const d=downloadEnv(stage),text=source(spec.file),begin=text.indexOf(spec.begin);assert.ok(begin>=0,'H6_EXPORT_ANCHOR');
 let fragment=spec.line?text.slice(begin,text.indexOf('\n',begin)):between(text,spec.begin,spec.end);if(spec.transform)fragment=spec.transform(fragment);
 Object.assign(d.env,spec.extras||{});d.env.el=()=>d.env.document.createElement('a');
 spec.setup?.(d.env);
 vm.runInNewContext(fragment+'\nglobalThis.invoke=()=>'+spec.call+';',d.env);
 if(spec.rejects)await assert.rejects(async()=>d.env.invoke(),error=>error===d.fault);
 else {await assert.doesNotReject(async()=>d.env.invoke(),'H6_EXPORT_FAILURE_REPORTED');assert.ok(d.messages.length,'H6_EXPORT_VISIBLE_FAILURE');}
 d.release();assert.equal(d.revoked.length,d.urls,'H6_EXPORT_OWNED_URL_RELEASED');assert.equal(d.clicks,0);
});

for(const stage of ['get','set','collect',''])test('H6_FEEDBACK_QUEUE_'+(stage||'SUCCESS').toUpperCase(),async()=>{
 const text=source('feedback.js'),original='[{"kind":"bug","note":"原件"}]';let stored=original,writes=0;
 const button={disabled:false},note={value:'保留這份尚未送出的回報'},msg={textContent:''};
 const env={busy:false,root:{querySelector:()=>button},note,msg,kind:'bug',
  collect:async()=>{if(stage==='collect')throw Error('controlled collect failure');return {kind:'bug',note:note.value,events:[]};},
  post:async()=>{throw Error('controlled server failure');},closePanel:()=>assert.fail('H6_FEEDBACK_FAILED_SEND_STAYS_OPEN'),
  notify:()=>assert.fail('H6_FEEDBACK_NO_SUCCESS_TOAST'),flushQueue:()=>assert.fail('H6_FEEDBACK_NO_FALSE_FLUSH'),
  localStorage:{getItem:()=>{if(stage==='get')throw Error('controlled storage denied');return stored;},
   setItem:(_key,value)=>{if(stage==='set')throw Error('controlled storage quota');stored=value;writes++;}}};
 const queue=between(text,'  const PENDING = "geometry-feedback-pending";','  async function flushQueue()');
 const send=between(text,'  async function send() {','  async function quickMark()');
 vm.runInNewContext(queue+send+'\nglobalThis.invoke=send;',env);await env.invoke();
 assert.equal(button.disabled,false);assert.equal(env.busy,false);assert.equal(note.value,'保留這份尚未送出的回報');
 assert.match(msg.textContent,/寫入失敗/,'H6_FEEDBACK_ERROR_VISIBLE');
 if(stage){assert.equal(stored,original,'H6_FEEDBACK_PREVIOUS_QUEUE_BYTES');assert.equal(writes,0);
  assert.doesNotMatch(msg.textContent,/已暫存/,'H6_FEEDBACK_NO_FALSE_STORAGE_ACK');assert.match(msg.textContent,/未能暫存/,'H6_FEEDBACK_STORAGE_FAILURE_VISIBLE');}
 else {assert.equal(writes,1);assert.match(msg.textContent,/已暫存/,'H6_FEEDBACK_STORAGE_ACK_AFTER_SET');assert.equal(JSON.parse(stored).length,2);}
});
