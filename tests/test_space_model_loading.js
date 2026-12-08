'use strict';
// #548 / 18-8 D07. Execute the shipped ReferenceWorkspace closure, real
// ContextHistory/package reader and shipped library renderer/listener. Only
// transport, browser storage and the finite DOM are seams. No native replay,
// browser layout or 2.5-second performance claim is made by these Node tests.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {webcrypto} = require('node:crypto');
const P = require('../geometry-web/project-store.js');
const zip = require('../geometry-web/vendor/fflate/umd/index.js');
const capabilities = require('./fixtures/native_available_capabilities.json');
const {createDOM} = require('./_model_update_dom.js');
const ROOT = path.resolve(__dirname, '..');
const refSource = fs.readFileSync(path.join(ROOT, 'geometry-web/reference-workspace.js'), 'utf8');
const spaceSource = fs.readFileSync(path.join(ROOT, 'geometry-web/space-workspace.js'), 'utf8');
const clone = value => JSON.parse(JSON.stringify(value));
const hash = 'a'.repeat(64);
const deferred = () => {let resolve, reject; const promise = new Promise((a,b) => {resolve=a;reject=b;}); return {promise,resolve,reject};};

function model(id='cold-model') {
  const pkg = {
    manifest:{schema:'geometry-model-package/1',profile:'orthogonal-model/1',axiom_revision:'revision',axiom_sha256:hash,
      generator:{name:'fixture',version:'1'},capabilities:['composite-space/1'],units:'mm',
      coordinate_system:{handedness:'right',up:'+Z'},source_sha256:hash,geometry_sha256:hash},
    definitions:{base_scene:'boundary 1 outline 0,0 100,0 100,100 0,100\n',extensions:[]},
    request:{roots:[{kind:'composite_space',id:2}],role:'enclosure',target:'surface-set',allow_partial:false},
    derived:{status:'COMPLETE',objects:[{root:{kind:'composite_space',id:2},member_path:[],role:'enclosure',status:'COMPLETE',
      representation:'mesh',closure:'open',component:0,vertices_mm:[[0,0,0],[100,0,0],[0,100,0]],triangles:[[0,1,2]],
      face_sources:[[]],boundary_shells:[{id:0,role:'open',triangles:[0]}],volume_mm3:null}]},diagnostics:[]};
  return {id,name:'冷開模型',created_at:'2026-12-02T00:00:00.000Z',source:{kind:'example',placement_id:1,boundary_id:1,scene_hash:hash},
    input:{mode:'faces',base_scene:pkg.definitions.base_scene,uses:[{placement_id:1,orientation:1,purpose:'boundary'}],obstacles:[]},
    result:{ok:true,schema:'geometry-space-preview/1',space:pkg,volume:null,clearance:null,walls:null,source_sha256:hash,diagnostics:[],
      summary:{source_placement:null,source_z:null,bottom:null,top:null,generated_faces:[],missing:['開放空間'],face_count:1,
        closed:false,volume_mm3:null,clearance_mm3:null,wall_volume_mm3:null,wall_diagnostics:[]}}};
}
async function archive(models=[model()]) {
  return P.pack('', {format:P.FORMAT,projectId:'cold-project',name:'冷開專案',sceneHash:hash,sources:[],faces:[],models}, new Map(), zip);
}
async function record(bytes) {
  return {version:1,session:'a'.repeat(32),bytes,sceneHash:await P.sha(new TextEncoder().encode('')),
    project:{saved:true,dirty:false,downloaded:false,provenance:{kind:'file',label:'冷開專案',openedAt:null,lastSavedAt:null,lastDownloadAt:null}}};
}
function between(source, start, end) {
  const at=source.indexOf(start), last=source.indexOf(end,at+start.length);
  assert.ok(at>=0 && last>at && source.indexOf(start,at+1)===-1, 'D07_SOURCE_ANCHOR '+start);
  return source.slice(at,last);
}

function harness({saved=null,verifyGate=null,failVerify=false,locks=true,dbGate=null,connecting=false,storageFailure=false}={}) {
  const events=[],calls=[],frames=[],listeners=new Map(),storage=new Map([['geometry-canvas-recovery-tab-v1','cold-tab']]);
  const verificationEntered=deferred(), databaseEntered=deferred();
  const connectionSlots={connectionTitle:{textContent:'正在讀取場景'},connectionMessage:{textContent:'連線完成後即可編輯。'}};
  const window={
    addEventListener(type,fn){const xs=listeners.get(type)||[];xs.push(fn);listeners.set(type,xs);},
    dispatchEvent(event){events.push(event.type);for(const fn of listeners.get(event.type)||[])fn(event);},
    confirm:()=>false,sessionStorage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value)},
  };
  const writes=[];
  const db={transaction(){
    const tx={objectStore:()=>({get:key=>({result:key==='cold-tab'?saved:undefined}),count:()=>({result:0}),
      put(value,key){writes.push({key,value});if(storageFailure)tx.error=new Error('D07 controlled storage write failure');return {result:key};}})};
    queueMicrotask(()=>tx.error?tx.onerror?.():tx.oncomplete?.());return tx;
  }};
  const env={GeometryProject:P,crypto:webcrypto,structuredClone,fflate:zip,TextEncoder,TextDecoder,AbortSignal,Uint8Array,Map,Set,console,
    requestAnimationFrame:fn=>{frames.push(fn);return frames.length;},setTimeout:()=>1,clearTimeout(){},BroadcastChannel:undefined,navigator:undefined,
    CustomEvent:class{constructor(type){this.type=type;}},window,
    document:{getElementById:id=>connectionSlots[id]||(id==='sceneMenuLabel'?{textContent:''}:null),querySelectorAll:()=>[]},
    oc:{busy:false},fe:{feats:{}},connection:{phase:connecting?'loading':'ready',session:'a'.repeat(32)},
    api:async cmd=>{calls.push(cmd);return {ok:true,text:''};},resetSceneFocus(){},refreshActive:async()=>{},setStatus(){},sceneMenuDisplay:x=>x,curScene:{},
    ScenarioIntegration:{verifyProject:async()=>{}},
    indexedDB:{open(){
      const request={result:db};databaseEntered.resolve();
      Promise.resolve(dbGate?.promise).then(()=>request.onsuccess?.());return request;
    }},
    fetch:async (url,opts)=>{
      calls.push(url);const body=['/upload','/upload/prepare'].includes(url)?opts.body:JSON.parse(opts.body);
      if(url==='/model/verify'){
        verificationEntered.resolve();if(verifyGate)await verifyGate.promise;
        if(failVerify)throw new Error('D07 controlled verification failure');
        return {ok:true,json:async()=>body};
      }
      if(url==='/model/space-replay')return {ok:true,json:async()=>body.result};
      return {ok:true,json:async()=>url==='/upload/prepare'?{ok:true,token:1,capabilities,required_capabilities:[],final_objects:{boundaries:[],placements:[]}}:{ok:true,path:'loaded'}};
    },
  };
  if(locks)env.navigator={locks:{request:(_name,_options,callback)=>callback({name:'test-lock'})}};
  // Both production modules use the same JS realm, as in the browser. A VM
  // with a host-required P would reject its model JSON prototypes before the
  // real storage write, masking the checkpoint-failure regression below.
  const workspace=new Function(...Object.keys(env),refSource+'\nreturn ReferenceWorkspace;')(...Object.values(env));
  const {document,Element}=createDOM();
  const originalMatches=Element.prototype.matches;
  Element.prototype.matches=function(selector){return selector.startsWith('.')?String(this.getAttribute('class')||'').split(/\s+/).includes(selector.slice(1)):originalMatches.call(this,selector);};
  Element.prototype.closest=function(selector){for(let at=this;at;at=at.parentNode)if(at.matches(selector))return at;return null;};
  Element.prototype.insertAdjacentHTML=function(position,html){assert.equal(position,'beforeend');const part=document.createElement('div');part.innerHTML=html;this.append(...part.children);};
  const $=id=>{let node=document.getElementById(id);if(!node){node=document.createElement('div');node.setAttribute('id',id);document.body.append(node);}return node;};
  const SectionProfileWorkspace={runCount:0,libraryMarkup:()=>'<article class="sm-model-card"><button data-sp-open-run="7" data-sp-profile="3">拉伸件</button></article>'};
  window.SectionProfileWorkspace=SectionProfileWorkspace;
  let invalidations=0;
  const seam={$,ReferenceWorkspace:workspace,window,SectionProfileWorkspace,WorkspaceShell:{historyBusy:()=>false},dialog:{},oc:env.oc,
    esc:value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
    metric:String,wallRequirementMissing:()=>false,libraryActionAllowed:()=>false,close(){},toast(){},invalidateLiveSource:()=>invalidations++};
  const start=spaceSource.includes('  let libraryReadSignature =')?'  let libraryReadSignature =':'  function sectionProfileLibraryList() {';
  const listener=spaceSource.split('\n').find(line=>line.includes('window.addEventListener("project-info-changed",'));
  assert.ok(listener,'D07_SHIPPED_PROJECT_INFO_LISTENER');
  const code=between(spaceSource,start,'  function openLibrary(')+'\n'+listener+
    '\nwindow.addEventListener("space-models-changed",libraryList);'+
    '\nwindow.addEventListener("section-profile-library-changed",sectionProfileLibraryList);'+
    '\nreturn {render:libraryList};';
  const ui=new Function(...Object.keys(seam),code)(...Object.values(seam));
  ui.render();
  const flush=()=>{let count=0;while(frames.length){assert.ok(count++<20,'D07_PRESENTATION_SETTLES');frames.shift()();}};
  const known=(models=[model('existing')])=>{workspace.context().provenance={kind:'file',label:'目前專案'};workspace.context().models=clone(models);workspace.sync();flush();};
  return {workspace,window,$,ui,calls,events,env,connectionSlots,writes,verificationEntered,databaseEntered,flush,known,
    read:()=>workspace.getModelReadState?.()||{phase:'ready',message:''},get invalidations(){return invalidations;}};
}

function loading(h,label) {
  assert.equal(h.$('spaceModelCount').textContent,'載入中',label+' BADGE');
  assert.equal(h.$('smModelCount').textContent,'載入中',label+' LIBRARY_BADGE');
  assert.match(h.$('smLibraryList').textContent,/正在載入 3D 模型/,label+' EXPLANATION');
  assert.doesNotMatch(h.$('smLibraryList').textContent,/還沒有建立空間/,label+' NO_FALSE_EMPTY');
  assert.equal(h.$('smLibraryList').getAttribute('aria-busy'),'true',label+' BUSY');
  assert.equal(h.$('smLibraryList').querySelector('[data-sm-library-trial]'),null,label+' NO_EMPTY_CTA');
}

test('D07_INITIAL_UNKNOWN: cold startup does not announce a zero model project',async()=>{
  const h=harness(),before=JSON.stringify(await h.workspace.manifest(h.workspace.context(),''));
  loading(h,'D07_INITIAL_UNKNOWN');
  assert.equal(h.read().phase,'loading','D07_INITIAL_UNKNOWN STATE');
  h.ui.render();assert.equal(JSON.stringify(await h.workspace.manifest(h.workspace.context(),'')),before,'D07_PRESENTATION_READONLY');
  const index=fs.readFileSync(path.join(ROOT,'geometry-web/index.html'),'utf8');
  assert.match(index,/<span id="spaceModelCount"[^>]*>載入中<\/span>/,'D07_INITIAL_HTML_UNKNOWN');
});

test('D07_RECOVERY_DELAY: saved models remain loading through real package verification and adopt atomically',async()=>{
  const verifyGate=deferred(),models=[model(),model('second')];
  const h=harness({saved:await record(await archive(models)),verifyGate});
  const before=h.workspace.context(),task=h.workspace.restoreSession();await h.verificationEntered.promise;
  loading(h,'D07_RECOVERY_DELAY');
  assert.match(h.$('smLibraryList').textContent,/正在驗證空間模型/,'D07_RECOVERY_STAGE');
  assert.equal(h.workspace.context(),before,'D07_NO_PARTIAL_CONTEXT');
  assert.deepEqual(clone(h.workspace.getSpaceModels()),[],'D07_NO_PARTIAL_MODELS');
  await h.workspace.restoreSession();assert.equal(h.calls.filter(x=>x==='/model/verify').length,1,'D07_RESTORE_REENTRY');
  h.window.SectionProfileWorkspace.runCount=1;
  h.window.dispatchEvent({type:'section-profile-library-changed'});loading(h,'D07_LATE_PROFILE_STILL_LOADING');
  verifyGate.resolve();assert.equal((await task).state,'restored');h.flush();
  assert.notEqual(h.workspace.context(),before,'D07_ATOMIC_NEW_CONTEXT');
  assert.deepEqual(clone(h.workspace.getSpaceModels()),models,'D07_EXACT_SAVED_MODELS');
  assert.equal(h.$('spaceModelCount').textContent,'3','D07_RECOVERY_READY_COUNT');
  assert.equal(h.$('smLibraryList').getAttribute('aria-busy'),'false');
  assert.doesNotMatch(h.$('smLibraryList').textContent,/正在載入|還沒有建立空間/);
  assert.ok(h.calls.every(x=>!x.startsWith('/upload')),'D07_RECOVERY_DOES_NOT_REPLACE_WORLD');
});

test('D07_RECOVERY_FAILURE: unreadable saved models are unavailable, never an empty project',async()=>{
  const h=harness({saved:await record(await archive()),failVerify:true}),before=h.workspace.context();
  assert.equal((await h.workspace.restoreSession()).state,'unavailable');h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'未載回','D07_RECOVERY_FAILURE_BADGE');
  assert.match(h.$('smLibraryList').textContent,/3D 模型尚未載回/,'D07_RECOVERY_FAILURE_MESSAGE');
  assert.doesNotMatch(h.$('smLibraryList').textContent,/還沒有建立空間/,'D07_RECOVERY_FAILURE_NOT_EMPTY');
  assert.equal(h.$('smLibraryList').getAttribute('aria-busy'),'false');
  assert.equal(h.workspace.context(),before);assert.equal(h.workspace.getSpaceModels().length,0);
  assert.ok(h.calls.every(x=>!x.startsWith('/upload')),'D07_FAILURE_NO_WORLD_WRITE');
});

test('D07_VISIBLE_STATUS: cold recovery names model loading in the existing connection notice, preserving connection errors',async()=>{
  const verifyGate=deferred(),h=harness({saved:await record(await archive()),verifyGate,connecting:true});
  const task=h.workspace.restoreSession();await h.verificationEntered.promise;
  assert.match(h.connectionSlots.connectionTitle.textContent,/正在載入 3D 模型/,'D07_VISIBLE_LOADING_NOTICE');
  assert.match(h.connectionSlots.connectionMessage.textContent,/正在驗證空間模型/,'D07_VISIBLE_LOADING_STAGE');
  h.env.connection.phase='error';h.connectionSlots.connectionTitle.textContent='無法連線，編輯已暫停';
  h.connectionSlots.connectionMessage.textContent='原有連線錯誤';h.workspace.present();
  assert.equal(h.connectionSlots.connectionMessage.textContent,'原有連線錯誤','D07_DO_NOT_HIDE_CONNECTION_ERROR');
  verifyGate.resolve();await task;h.flush();
  assert.equal(h.connectionSlots.connectionTitle.textContent,'無法連線，編輯已暫停');
});

test('D07_RECOVERY_EMPTY: a completed empty recovery can show the existing empty-project action',async()=>{
  const gate=deferred(),h=harness({dbGate:gate});const task=h.workspace.restoreSession();await h.databaseEntered.promise;
  loading(h,'D07_EMPTY_PENDING');gate.resolve();assert.equal((await task).state,'empty');h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'0','D07_EMPTY_READY_COUNT');
  assert.match(h.$('smLibraryList').textContent,/還沒有建立空間/,'D07_EMPTY_READY_TEXT');
  assert.ok(h.$('smLibraryList').querySelector('[data-sm-library-trial]'),'D07_EMPTY_READY_ACTION');
});

test('D07_OPEN_DELAY: open waits for all verified models and rejects a concurrent open',async()=>{
  const verifyGate=deferred(),models=[model(),model('second')],h=harness({verifyGate});h.known();
  const before=h.workspace.context(),old=clone(h.workspace.getSpaceModels()),task=h.workspace.importBytes(await archive(models));
  await h.verificationEntered.promise;loading(h,'D07_OPEN_DELAY');
  assert.equal(h.workspace.context(),before);assert.deepEqual(clone(h.workspace.getSpaceModels()),old);
  await assert.rejects(h.workspace.openProject(()=>assert.fail('D07_SECOND_READER_MUST_NOT_RUN')),/先完成目前/);
  verifyGate.resolve();await task;h.flush();
  assert.deepEqual(clone(h.workspace.getSpaceModels()),models,'D07_OPEN_EXACT_MODELS');
  assert.equal(h.$('spaceModelCount').textContent,'2','D07_OPEN_READY_COUNT');
  assert.equal(h.read().phase,'ready');
});

test('D07_OPEN_FAILURE: a rejected read preserves existing models and clears only its loading presentation',async()=>{
  const gate=deferred(),h=harness();h.known();
  const before=h.workspace.context(),snapshot=JSON.stringify(h.workspace.history.snapshot());
  const task=h.workspace.openProject(()=>gate.promise);const rejected=assert.rejects(task,/D07 read failed/);
  loading(h,'D07_OPEN_FAILURE_PENDING');gate.reject(new Error('D07 read failed'));await rejected;h.flush();
  assert.equal(h.workspace.context(),before);assert.equal(JSON.stringify(h.workspace.history.snapshot()),snapshot);
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_FAILURE_OLD_COUNT');
  assert.equal(h.$('smLibraryList').querySelectorAll('[data-sm-open-model]').length,1);
  assert.equal(h.read().phase,'ready');
});

test('D07_STALE_CONTEXT: late verification cannot present or adopt data over a new project',async()=>{
  const verifyGate=deferred(),h=harness({verifyGate});h.known();
  const task=h.workspace.importBytes(await archive());const rejected=assert.rejects(task,/目前工程已有變更/);
  await h.verificationEntered.promise;loading(h,'D07_STALE_CONTEXT_PENDING');
  h.workspace.history.observe('loadfile newer.scene',{ok:true});h.known([model('new-one'),model('new-two')]);
  const newer=h.workspace.context(),snapshot=JSON.stringify(h.workspace.history.snapshot());
  assert.equal(h.$('spaceModelCount').textContent,'2','D07_NEW_CONTEXT_SUPPRESSES_OLD_PROGRESS');
  verifyGate.resolve();await rejected;h.flush();
  assert.equal(h.workspace.context(),newer);assert.equal(JSON.stringify(h.workspace.history.snapshot()),snapshot);
  assert.equal(h.$('spaceModelCount').textContent,'2','D07_NEW_CONTEXT_SURVIVES_LATE_REPLY');
});

test('D07_STALE_FRAME: undo-style frame replacement invalidates a read without changing project identity',async()=>{
  const gate=deferred(),h=harness();h.known();const original=h.workspace.context();
  const task=h.workspace.openProject(()=>gate.promise);const rejected=assert.rejects(task,/目前工程已有變更/);
  loading(h,'D07_STALE_FRAME_PENDING');
  h.workspace.history.restore(h.workspace.history.snapshot());h.workspace.sync();h.flush();
  assert.equal(h.workspace.context(),original);
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_NEW_FRAME_SUPPRESSES_OLD_PROGRESS');
  gate.resolve(await archive());await rejected;h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'1');
});

test('D07_OWNER_CLEANUP: an older open finally cannot clear the newer recovery loading token',async()=>{
  const readGate=deferred(),verifyGate=deferred();
  const h=harness({saved:await record(await archive()),verifyGate});
  const opening=h.workspace.openProject(()=>readGate.promise),rejected=assert.rejects(opening,/old read failed/);
  const recovering=h.workspace.restoreSession();await h.verificationEntered.promise;
  readGate.reject(new Error('old read failed'));await rejected;h.flush();
  loading(h,'D07_OWNER_CLEANUP');
  assert.match(h.$('smLibraryList').textContent,/正在驗證空間模型/,'D07_OWNER_KEEPS_ITS_STAGE');
  verifyGate.resolve();assert.equal((await recovering).state,'restored');h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_OWNER_RECOVERY_FINISHES');
});

test('D07_SAVE_BUSY: saving an already known project does not pretend its models are loading',async()=>{
  const gate=deferred(),h=harness();h.known();h.window.showSaveFilePicker=()=>gate.promise;
  const task=h.workspace.save();
  assert.equal(h.workspace.busy,true);
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_SAVE_KEEP_MODEL_COUNT');
  assert.equal(h.read().phase,'ready');
  gate.reject(Object.assign(new Error('cancelled'),{name:'AbortError'}));await task;h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'1');
});

test('D07_READONLY: unavailable browser recovery is explained and does not overwrite saved-model cards',async()=>{
  const h=harness({locks:false});await h.workspace.restoreSession();h.flush();
  assert.equal(h.$('spaceModelCount').textContent,'未載回','D07_READONLY_UNKNOWN_COUNT');
  assert.doesNotMatch(h.$('smLibraryList').textContent,/還沒有建立空間/);
  // A current known project must not inherit a previous recovery warning.
  h.known();assert.equal(h.$('spaceModelCount').textContent,'1','D07_KNOWN_PROJECT_NOT_RECOVERY_FAILURE');
  const card=h.$('smLibraryList').querySelector('[data-sm-open-model]');
  h.window.dispatchEvent({type:'project-info-changed'});
  assert.equal(h.$('smLibraryList').querySelector('[data-sm-open-model]'),card,'D07_UNCHANGED_STATUS_PRESERVES_CARD');
  assert.ok(h.invalidations>0,'D07_EXISTING_SOURCE_INVALIDATION_RETAINED');
});

test('D07_PERSIST_FAILURE: a failed checkpoint does not relabel already confirmed model availability',async()=>{
  const h=harness({storageFailure:true});
  assert.equal((await h.workspace.restoreSession()).state,'empty');h.flush();
  const context=h.workspace.context(),created=model();
  h.workspace.addSpaceModel(created);h.flush();
  assert.equal(context.provenance.kind,'server','D07_PERSIST_ORIGINAL_SERVER_CONTEXT');
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_PERSIST_KNOWN_MODEL_BEFORE_WRITE');
  const before=JSON.stringify(h.workspace.history.snapshot()),undo=h.workspace.history.undo.length;
  await h.workspace.persistSession();h.flush();
  assert.equal(h.writes.length,1,'D07_PERSIST_REACHED_REAL_STORAGE_WRITE');
  assert.deepEqual((await P.unpack(h.writes[0].value.bytes,zip)).manifest.models,[created],'D07_PERSIST_COMPLETE_ARCHIVE');
  assert.equal(h.workspace.getProjectInfo().recovery.state,'unavailable','D07_PERSIST_FAILURE_STILL_REPORTED');
  assert.match(h.workspace.getProjectInfo().recovery.message,/D07 controlled storage write failure/,'D07_PERSIST_EXACT_STORAGE_FAILURE');
  assert.equal(h.workspace.context(),context);assert.equal(h.workspace.history.undo.length,undo);
  assert.equal(JSON.stringify(h.workspace.history.snapshot()),before,'D07_PERSIST_FAILURE_PRESERVES_MODEL_AND_HISTORY');
  assert.equal(h.read().phase,'ready','D07_PERSIST_FAILURE_KNOWN_MODELS_READY');
  assert.equal(h.$('spaceModelCount').textContent,'1','D07_PERSIST_FAILURE_KNOWN_MODEL_COUNT');
  assert.equal(h.$('smLibraryList').querySelectorAll('[data-sm-open-model]').length,1);
  assert.doesNotMatch(h.$('smLibraryList').textContent,/尚未載回|正在載入|還沒有建立空間/,'D07_PERSIST_FAILURE_NOT_A_READ_FAILURE');
});
