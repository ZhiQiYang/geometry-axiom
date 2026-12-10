'use strict';
/* Y6: shipped room, saved-height and timber-schedule consumers.
 * The DOM is a finite event seam, not a browser/layout claim. Formal state is
 * the SAME live native session used for boundary/reference reads, and the real
 * ContextHistory used by these consumers. The native observer compares World,
 * live undo/redo bytes and history metadata; both stacks are deliberately used.
 * Repair previews run the real space_modeling.preview with the C base adapter.
 * W08/W09 deliberately corrupt a transport receipt, not native geometry.
 */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {spawn,spawnSync}=require('node:child_process');
const {createInterface}=require('node:readline');
const {createDOM}=require('./_model_update_dom.js');
const ROOT=path.resolve(__dirname,'..'),SOURCE=path.resolve(process.env.GEOMETRY_Y6_SOURCE_ROOT||ROOT);
const P=require('../geometry-web/project-store.js');
const R=require('../geometry-web/room-outline.js');
const PolyDraft=require('../geometry-web/polydraft.js');
const Schedule=require(path.join(SOURCE,'geometry-web/timber-schedule.js'));
const copy=value=>JSON.parse(JSON.stringify(value));
globalThis.crypto||=require('node:crypto').webcrypto;
const sourceFile=name=>fs.readFileSync(path.join(SOURCE,'geometry-web',name),'utf8');
const selected=process.env.GEOMETRY_Y6_WORKFLOW_CASE;
function binaryInputs() {
  // Standard suite runners provide the registered bridge/model-base. Explicit
  // overrides use the same freshness oracle. The observer is cacheable but is
  // never accepted only because a file with its name happens to exist.
  const script=[
    'import hashlib,json,os',
    'from pathlib import Path',
    'from tests import binaries',
    'from tests.helpers.z4_history_bridge import build',
    'official=binaries.require_fresh("bridge",os.environ.get("GEOMETRY_TEST_BRIDGE") or binaries.BY_NAME["bridge"].path)',
    'observer=build()',
    'override=os.environ.get("GEOMETRY_Y6_HISTORY_BRIDGE")',
    'if override:',
    ' candidate=Path(override).resolve()',
    ' assert candidate.is_file(), "Y6_OBSERVER_OVERRIDE_MISSING"',
    ' assert hashlib.sha256(candidate.read_bytes()).digest()==hashlib.sha256(Path(observer).read_bytes()).digest(), "Y6_OBSERVER_OVERRIDE_NOT_CURRENT"',
    ' observer=str(candidate)',
    'base=os.environ.get("GEOMETRY_Y6_MODEL_BASE") or os.environ.get("GEOMETRY_TEST_MODEL_BASE") or os.environ.get("GEOMETRY_MODEL_BASE") or binaries.BY_NAME["model-base"].path',
    'base=binaries.require_fresh("model-base",base)',
    'paths={"official":official,"observer":observer,"base":base}',
    'print(json.dumps({"paths":paths,"sha256":{key:hashlib.sha256(Path(value).read_bytes()).hexdigest() for key,value in paths.items()}}))',
  ].join('\n');
  const result=spawnSync(process.env.PYTHON||'python',['-c',script],{cwd:ROOT,encoding:'utf8',timeout:150000,maxBuffer:2*1024*1024});
  assert.equal(result.status,0,'Y6_BINARY_FRESHNESS: '+result.stderr);
  const resolved=JSON.parse(result.stdout);
  console.log('Y6_BINARY_PROVENANCE '+JSON.stringify(resolved));
  return resolved.paths;
}
const binaryPaths=binaryInputs(),nativePath=binaryPaths.observer,basePath=binaryPaths.base;

function shipped(source,name,indent='  ') {
  const match=new RegExp('^'+indent+'(?:async )?function '+name+'\\(','m').exec(source);
  assert.ok(match,'Y6_PRODUCT_FUNCTION: '+name);
  const rest=source.slice(match.index),next=new RegExp('\\n'+indent+'(?:async )?function \\w+\\(').exec(rest);
  assert.ok(next,'Y6_PRODUCT_FUNCTION_END: '+name);
  return rest.slice(0,next.index);
}
class Native {
  constructor(binary) {
    assert.ok(binary&&fs.existsSync(binary),'Y6_NATIVE_OBSERVER_REQUIRED');
    // Same stack allowance as existing native suites; no shell is involved.
    const bootstrap='import os,resource,sys\ns,h=resource.getrlimit(resource.RLIMIT_STACK)\nresource.setrlimit(resource.RLIMIT_STACK,(max(s,16*1024*1024),h))\nos.execv(sys.argv[1],[sys.argv[1]])';
    this.process=process.platform==='win32'?spawn(binary,[],{cwd:ROOT}):spawn(process.env.PYTHON||'python',['-c',bootstrap,binary],{cwd:ROOT});
    this.errors='';this.waiting=[];this.receipts=[];
    this.process.stderr.on('data',data=>{this.errors+=data;});
    this.lines=createInterface({input:this.process.stdout});
    this.lines.on('line',line=>{
      const pending=this.waiting.shift();
      if(!pending)return;
      try{pending.resolve(JSON.parse(line));}catch(error){pending.reject(error);}
    });
    this.exited=new Promise(resolve=>this.process.once('exit',(code,signal)=>{
      for(const pending of this.waiting.splice(0))pending.reject(Error('Y6_BRIDGE_STOPPED: '+code+' '+signal+' '+this.errors));
      resolve({code,signal});
    }));
    this.process.on('error',error=>{for(const pending of this.waiting.splice(0))pending.reject(error);});
  }
  async command(command) {
    const reply=await new Promise((resolve,reject)=>{
      this.waiting.push({resolve,reject});this.process.stdin.write(command+'\n');
    });
    this.receipts.push({command,reply});return reply;
  }
  async close() {
    this.process.stdin.end();const result=await this.exited;this.lines.close();
    assert.equal(result.code,0,'Y6_BRIDGE_EXIT: '+this.errors);
  }
}
function historyBytes(history) {
  return Buffer.from(JSON.stringify({frame:history.frame,undo:history.undo,redo:history.redo,
    group:history.group,blockCoreRedo:history.blockCoreRedo,boundaryPreview:history.boundaryPreview??null},
  (_key,value)=>value instanceof Map?{map:[...value]}:value instanceof Set?{set:[...value]}:value));
}
async function workspace() {
  const native=new Native(nativePath);
  const history=new P.ContextHistory(()=>({id:'y6-project',models:[],sources:new Map(),groups:new Map(),featureAttachments:[]}));
  const context=()=>history.frame.context;
  const api=async command=>{
    const local=history.tryLocal(command);if(local)return local;
    const reply=await native.command(command);history.observe(command,reply,'y6-session');return reply;
  };
  const line=async text=>{
    let result=await api('line '+text);
    if(result.preview){assert.equal(result.preview.valid,true,'Y6_SETUP_PREVIEW');result=await api('line confirm '+result.preview.token);}
    assert.equal(result.ok,true,'Y6_SETUP: '+text+' '+JSON.stringify(result));return result;
  };
  assert.equal((await api('reset')).ok,true);
  await line('boundary 1 outline 0,0 4000,0 4000,3000 0,3000');
  await line('placement 0 on boundary 1 origin 0 0 2500 u +x v +y');
  await line('timber 0 27 33 role boundary');
  await line('place 0 on 0 at-face e0 +u +n');
  await line('spec y6_history 901');await line('spec y6_history 902');
  assert.equal((await api('line undo')).ok,true);
  await api('objects');
  const boundary=await api('boundary 1'),references=await api('references'),dump=await api('dump-deidentified');
  assert.ok(boundary.ok&&references.ok&&dump.ok,'Y6_REAL_NATIVE_SEED');
  assert.equal(references.timbers.length,1,'Y6_NATIVE_TIMBER_EXISTS');
  assert.ok(history.undo.length&&history.redo.length,'Y6_FRONTEND_HISTORY_NONEMPTY');
  const h={native,history,context,api,line,boundary,references,dump};
  h.pin=async()=>{
    const nativePin=await native.command('__z4_capture');
    assert.ok(nativePin.ok&&nativePin.undoCount>0&&nativePin.redoCount>0,'Y6_NATIVE_HISTORY_NONEMPTY');
    return {formal:historyBytes(history),dump:(await api('dump')).text,nativePin};
  };
  h.unchanged=async(before,id)=>{
    const report=await native.command('__z4_compare');
    assert.equal(report.ok,true,id+'_OBSERVER');
    for(const key of ['worldEqual','historyEqual','metadataEqual','revisionEqual','equal'])assert.equal(report[key],true,id+'_NATIVE_'+key);
    assert.deepEqual(historyBytes(history),before.formal,id+'_FORMAL_CONTEXT_HISTORY_BYTES');
    assert.equal((await api('dump')).text,before.dump,id+'_SCENE_BYTES');
  };
  return h;
}
function caseTest(id,fn) {
  if(selected&&selected!==id)return;
  test(id,{timeout:60000},async()=>{
    const h=await workspace();
    try{await fn(h);}finally{
      if(process.env.GEOMETRY_Y6_WORKFLOW_RECEIPTS){
        fs.mkdirSync(process.env.GEOMETRY_Y6_WORKFLOW_RECEIPTS,{recursive:true});
        fs.writeFileSync(path.join(process.env.GEOMETRY_Y6_WORKFLOW_RECEIPTS,id+'.json'),JSON.stringify(h.native.receipts,null,2)+'\n');
      }
      await h.native.close();
    }
  });
}
function diagnostic(text,id,parts,raw,code) {
  assert.match(text,/位置：/u,id+'_WHERE');
  assert.match(text,/\n原因：[^\n]+/u,id+'_WHY');
  assert.match(text,/\n修改：[^\n]+/u,id+'_REPAIR');
  for(const part of parts)assert.ok(text.includes(part),id+'_DETAIL: '+part);
  assert.ok(text.includes('診斷：')&&text.endsWith(raw),id+'_RAW_RETAINED');
  if(code)assert.ok(text.includes(code),id+'_CODE_RETAINED');
}
function roomHarness(h) {
  const {document,Element}=createDOM(),statuses=[];
  for(const id of ['faceInspectorContent','faceEditorViewport','faceDraftFinish']){const el=document.createElement('div');el.setAttribute('id',id);document.body.append(el);}
  const page={id:'page-1',sourceId:'source-1',page:1,imgW:4000,imgH:3000,crop:[0,0,4000,3000],mmPerPx:1,x:0,y:0,rot:0,
    calibration:{points:[[0,0],[100,0]],distanceMm:100,inputValue:100,inputUnit:'mm'}};
  h.context().sources.set(page.sourceId,{meta:{type:'image/png'}});
  h.context().groups.set('page-group',{pages:[page]});
  const oc={edit:{bid:1},bmap:{1:copy(h.boundary.loops)}},fe={tool:'select',zoom:1,draft:PolyDraft.createState()};
  let api;
  const pane=document.getElementById('faceInspectorContent');
  const W={history:h.history,escape:text=>String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
    assertEditable(){assert.equal(h.history.group,null);},context:h.context,active:()=>h.context().groups.get('page-group').pages[0],
    getProjectState:()=>({contextToken:h.context().id}),present(){},reconstructionState:()=>null,reconstructionStatusHTML:()=>''};
  function render(){if(!api)return;pane.innerHTML=api.paneHTML(1);api.bindPane(pane,1);}
  const sandbox={RoomOutline:R,GeometryProject:P,PolyDraft,ReferenceWorkspace:W,oc,fe,document,
    window:{addEventListener(){}},innerWidth:1200,structuredClone,setTimeout,clearTimeout,
    apiRequest:h.api,setStatus:text=>statuses.push(text),drawFaceEditor(){},renderFaceInspector:render,feSyncDraftMirror(){},feLenShow(){},
    feSetTool:tool=>{fe.tool=tool;},feUlImgToMm:(_page,x,y)=>[x,y],feUlMmToImg:(_page,x,y)=>[x,y],
    feSchedulePaint(){},closePanels(){},openPanel(){},
    feDraftTryClose:()=>assert.fail('Y6_UNEXPECTED_FORMAL_ROOM_COMMIT')};
  vm.createContext(sandbox);vm.runInContext(sourceFile('room-outline-workspace.js'),sandbox);
  api=sandbox.window.RoomOutlineWorkspace;render();
  const field=id=>{const element=pane.querySelector('#'+id);assert.ok(element,'Y6_ROOM_FIELD: '+id);return element;};
  return {api,page,oc,fe,pane,field,statuses,document,render,Element};
}
caseTest('Y6-W01',async h=>{
  const r=roomHarness(h);r.page.calibration=null;r.render();const before=await h.pin();
  r.api.start(1,r.pane);const text=r.statuses.at(-1);await h.unchanged(before,'Y6-W01');
  assert.equal(r.api.hasWork,false,'Y6-W01_REFUSAL');
  r.page.calibration={points:[[0,0],[100,0]],distanceMm:100,inputValue:100,inputUnit:'mm'};
  r.api.start(1,r.pane);assert.equal(r.api.isPicking(),true,'Y6-W01_RECOVERY');
  diagnostic(text,'Y6-W01',['房間輪廓','校準','實際距離'],'請先校準目前來源頁，再取得房間候選。');
});
caseTest('Y6-W02',async h=>{
  const r=roomHarness(h);r.field('refRoomMinWidth').value='1001';const before=await h.pin();
  r.api.start(1,r.pane);const text=r.statuses.at(-1);await h.unchanged(before,'Y6-W02');
  assert.equal(r.api.hasWork,false,'Y6-W02_REFUSAL');
  r.field('refRoomMinWidth').value='2';r.api.start(1,r.pane);assert.equal(r.api.isPicking(),true,'Y6-W02_RECOVERY');
  diagnostic(text,'Y6-W02',['線寬至少','最短線','1000','1000000','原圖 px'],'線寬與最短線須為正值。');
});
caseTest('Y6-W03',async h=>{
  const r=roomHarness(h);r.fe.draft.pts=[[0,0],[200,0],[200,100],[0,100]];const draft=JSON.stringify(r.fe.draft),before=await h.pin();
  r.api.start(1,r.pane);const text=r.statuses.at(-1);await h.unchanged(before,'Y6-W03');
  assert.equal(JSON.stringify(r.fe.draft),draft,'Y6-W03_DRAFT_RETAINED');
  r.api.cancel();r.api.start(1,r.pane);assert.equal(r.api.isPicking(),true,'Y6-W03_RECOVERY');
  diagnostic(text,'Y6-W03',['人工外環草稿','套用','取消','重新選房間'],'請先套用或取消人工外環草稿。');
});
caseTest('Y6-W04',async h=>{
  const r=roomHarness(h),points=[[0,0],[200,0],[200,100],[0,100]];
  r.api.loadCandidate(1,{id:'candidate-1',sourcePoints:points,points,method:'image-lines',warnings:[]});
  const candidate=JSON.stringify(r.api.snapshot());r.field('refRoomVertices').value='0,0\n200,0\n201,100\n0,100';
  const before=await h.pin();await r.field('refRoomApplyVertices').dispatch('click');const text=r.statuses.at(-1);
  await h.unchanged(before,'Y6-W04');assert.equal(JSON.stringify(r.api.snapshot()),candidate,'Y6-W04_CANDIDATE_RETAINED');
  r.field('refRoomVertices').value='0,0\n300,0\n300,100\n0,100';await r.field('refRoomApplyVertices').dispatch('click');
  r.field('refRoomReviewed').checked=true;await r.field('refRoomReviewed').dispatch('change');
  assert.ok(r.api.beforeCommit()?.reviewed,'Y6-W04_RECOVERY_CAN_CONFIRM');
  diagnostic(text,'Y6-W04',['候選頂點','4～256','水平或垂直','更新候選頂點'],'頂點須為整數 mm、至少四點且每邊正交，不能偷偷修整斜邊。');
});
function hostPreview(input) {
  assert.ok(basePath&&fs.existsSync(basePath),'Y6_MODEL_BASE_REQUIRED');
  const script='import json,sys\nsys.path.insert(0,sys.argv[1])\nimport space_modeling\nprint(json.dumps(space_modeling.preview(json.load(sys.stdin),base_executable=sys.argv[2]),ensure_ascii=False))';
  const result=spawnSync(process.env.PYTHON||'python',['-c',script,path.join(ROOT,'geometry-web'),basePath],
    {cwd:ROOT,input:JSON.stringify(input),encoding:'utf8',maxBuffer:16*1024*1024,timeout:30000});
  assert.equal(result.status,0,'Y6_REAL_HOST_PREVIEW: '+result.stderr);
  return JSON.parse(result.stdout);
}
async function spaceHarness(h) {
  const source=sourceFile('space-workspace.js'),{document,Element}=createDOM(),elements=new Map(),requests=[];
  Object.defineProperty(Element.prototype,'parentElement',{get(){return this.parentNode;}});Element.prototype.after=function(){};
  const $=id=>{if(!elements.has(id)){const el=document.createElement('div');el.setAttribute('id',id);el.options=[];document.body.append(el);elements.set(id,el);}return elements.get(id);};
  for(const [id,value]of Object.entries({smMode:'plan',smBottom:'0',smHeight:'2700',smThickness:'100',smFloor:'boundary',smCeiling:'boundary',smHoles:'none',smModelName:'Y6 空間',smEditHeight:'2700'}))$(id).value=value;
  $('smWallsEnabled').checked=false;$('smIncludeTimbers').checked=false;
  const surface=(await h.api('surfaces')).surfaces.find(row=>row.id===0),profile=await h.api('section-profile-read');
  const projection={kind:'space-boundary-plan',view:'top',region:'interior',wallSide:'outside'};
  const current={kind:'scene',context_id:h.context().id,boundary_id:1,placement_id:0,face_key:h.history.frame.ids.get(1),
    base_scene:h.dump.text,loops:copy(h.boundary.loops),frame:{origin:surface.origin,u:surface.u,v:surface.v},projection,
    timbers:[],profileRuns:[],profileRevision:profile.revision};
  const state={source:current,sequence:1,revision:1,previewRevision:-1,phase:'ready',input:null,result:null,editing:null,readonly:false,createdId:null,viewer:{}};
  const dialog={open:true,querySelectorAll:selector=>selector==='[data-sm-edge]:checked'?[0,1,2,3].map(id=>({dataset:{smEdge:String(id)}})):[],
    querySelector:selector=>$(selector.replace(/[^A-Za-z0-9]/g,''))};
  const W={history:h.history,context:h.context,getSpaceModels:()=>copy(h.context().models),getFaceProjection:()=>projection};
  const sandbox={state,$,dialog,document,window:{},ReferenceWorkspace:W,GeometryProject:P,copy,
    api:h.api,request:async(url,body)=>{assert.equal(url,'/model/space-preview');requests.push(copy(body));return hostPreview(body);},
    WorkspaceShell:{refresh(){}},syncLibraryActions(){},renderProjection(){},renderBoundarySummary(){},drawResult(){},
    esc:value=>String(value??''),requireTimberCapability:()=>assert.fail('Y6_UNSELECTED_TIMBER_CAPABILITY'),requireProfileRunCapability:()=>assert.fail('Y6_UNSELECTED_PROFILE_CAPABILITY')};
  vm.createContext(sandbox);
  const names=['message','contextId','sourceHistoryToken','sameSourceHistory','faceKey','assertSourceHistory','setTab','validProjection','currentProjection','needsProjection','updateActions',
    'profileReadRevision','checkProfileSource','assertPlanProjection','readInteger','makeInput','metric','wallRequirementMissing','assertWallRequirement','renderResult','preview','assertEditableRecord',
    // train 3 (#570 R13): shipped updateActions also refreshes the reconstruction entry controls.
    'syncReconstructionControls'];
  vm.runInContext(names.map(name=>shipped(source,name)).join('\n')+'\n$("smPreview").onclick=preview;',sandbox);
  current.history_token=sandbox.sourceHistoryToken();sandbox.updateActions();
  return {$,state,requests,sandbox,source:current,document};
}
async function assertPreviewRecovery(h,s,id) {
  await s.$('smPreview').onclick();
  assert.equal(s.state.phase,'preview',id+'_RECOVERY: '+s.$('smStatus').textContent);
  assert.equal(s.state.previewRevision,s.state.revision,id+'_CURRENT_PREVIEW');
  assert.equal(s.$('smPreview').disabled,false,id+'_PREVIEW_RETRY_ENABLED');
  s.$('smConfirmFaces').checked=true;s.sandbox.updateActions();
  assert.equal(s.$('smCreate').disabled,false,id+'_CAN_CONTINUE_AFTER_REVIEW');
  assert.ok(s.requests.length>0,id+'_REAL_HOST_REACHED');
}
caseTest('Y6-W05',async h=>{
  const s=await spaceHarness(h);s.$('smBottom').value='';const before=await h.pin();
  await s.$('smPreview').onclick();const text=s.$('smStatus').textContent;
  await h.unchanged(before,'Y6-W05');assert.equal(s.requests.length,0,'Y6-W05_REJECT_BEFORE_HOST');
  assert.equal(s.document.activeElement,s.$('smBottom'),'Y6-W05_FIELD_FOCUSED');
  s.$('smBottom').value='0';await assertPreviewRecovery(h,s,'Y6-W05');await h.unchanged(before,'Y6-W05_RECOVERY_READONLY');
  diagnostic(text,'Y6-W05',['牆底標高','整數 mm','圖面 z','更新預覽'],'請明確填寫牆底標高；若從 z=0 起請填 0。圖面 z 是位置，不能代替牆底。');
});
caseTest('Y6-W06',async h=>{
  const s=await spaceHarness(h);s.$('smHeight').value='0';const before=await h.pin();
  await s.$('smPreview').onclick();const text=s.$('smStatus').textContent;
  await h.unchanged(before,'Y6-W06');assert.equal(s.requests.length,0,'Y6-W06_REJECT_BEFORE_HOST');
  assert.equal(s.document.activeElement,s.$('smHeight'),'Y6-W06_FIELD_FOCUSED');
  s.$('smHeight').value='2700';await assertPreviewRecovery(h,s,'Y6-W06');await h.unchanged(before,'Y6-W06_RECOVERY_READONLY');
  diagnostic(text,'Y6-W06',['牆高','大於 0','整數 mm','更新預覽'],'請填寫牆高（大於 0 的整數 mm）。');
});
caseTest('Y6-W07',async h=>{
  const s=await spaceHarness(h),input=copy(s.sandbox.makeInput()),result=hostPreview(input);
  const record={id:'y6-height-model',name:'Y6 既有空間',created_at:'2026-11-28T00:00:00Z',
    source:{kind:'scene',boundary_id:1,placement_id:0,scene_hash:result.source_sha256},input,result};
  P.validateSpaceModel(record);h.history.changeModels([record]);
  s.state.editing={record:copy(record),context_id:h.context().id};s.state.readonly=true;
  // A real ContextHistory mutation after the edit began makes its captured
  // record stale. The rejection must preserve THIS latest record and history.
  h.history.changeModels([{...record,name:'Y6 已另行修改'}]);
  // Refill the native redo branch after the local edit so both observers still
  // cover a nonempty undo/redo history at the refusal boundary.
  await h.line('spec y6_height_history 1');await h.line('spec y6_height_history 2');await h.api('line undo');
  const before=await h.pin();await s.$('smPreview').onclick();const text=s.$('smStatus').textContent;
  await h.unchanged(before,'Y6-W07');assert.equal(s.requests.length,0,'Y6-W07_REJECT_BEFORE_HOST');
  s.state.editing={record:copy(h.context().models[0]),context_id:h.context().id};
  await assertPreviewRecovery(h,s,'Y6-W07');await h.unchanged(before,'Y6-W07_RECOVERY_READONLY');
  diagnostic(text,'Y6-W07',['已建立空間','修改牆高','原記錄','重新開啟','更新預覽'],'原模型已被修改、移除或復原。請重新開啟模型後再修改牆高。');
});
function scheduleHarness(h) {
  const source=sourceFile('app.js'),messages=[],downloads=[];
  const fe={timberReferenceData:copy(h.references),guidesLoadSeq:1,
    scheduleView:{surface:0,context:h.context(),ids:null,unit:'mm',order:'id'}};
  const sandbox={fe,oc:{edit:{bid:1}},ReferenceWorkspace:{context:h.context,getProjectState:()=>({revision:1})},
    TimberSchedule:Schedule,feSid:()=>0,apiRequest:h.api,toast:text=>messages.push(text),
    Blob,URL:{createObjectURL:()=> 'blob:y6-schedule',revokeObjectURL(){}},setTimeout:callback=>callback(),
    document:{createElement:()=>({click(){downloads.push(this.download);}})},feLoadGuides:async()=>{fe.timberReferenceData=await h.api('references');},renderFaceLayers(){}};
  vm.createContext(sandbox);
  const start=source.indexOf('function feTimberScheduleSnapshot()'),end=source.indexOf('const faceProjectionDrafts =',start);
  assert.ok(start>=0&&end>start,'Y6_SHIPPED_SCHEDULE_CONSUMERS');vm.runInContext(source.slice(start,end),sandbox);
  return {fe,messages,downloads,export:sandbox.feExportTimberSchedule,snapshot:sandbox.feTimberScheduleSnapshot};
}
for(const [id,code,raw,parts,breakReceipt]of [
  ['Y6-W08','REFERENCES_UNVERIFIED','無法核對原生角材來源，料單尚未就緒。',['角材料單','來源核對','重新開啟','載入'],s=>{s.fe.timberReferenceData.sourceFingerprint='transport-receipt-missing';}],
  ['Y6-W09','NOT_EVALUATED','角材 0 的正式完成尺寸尚未求值，未加入料單。',['角材 0','正式完成尺寸','放置','尺寸來源'],s=>{s.fe.timberReferenceData.timbers[0].geometry.length=0;}],
  ['Y6-W10','SELECTION_STALE','所選角材已移除或不在此來源範圍，請重新選定範圍。',['承載面 0','選取範圍','所選角材集合','重新選取'],s=>{s.fe.scheduleView.ids=[999];}],
])caseTest(id,async h=>{
  const s=scheduleHarness(h);breakReceipt(s);const before=await h.pin();
  assert.equal(await s.export(),false,id+'_REAL_EXPORT_REFUSED');const text=s.messages.at(-1);
  await h.unchanged(before,id);assert.equal(s.downloads.length,0,id+'_NO_PARTIAL_CSV');
  let error;try{s.snapshot();}catch(caught){error=caught;}assert.equal(error?.code,code,id+'_ORIGINAL_ERROR_CODE');
  s.fe.timberReferenceData=await h.api('references');s.fe.scheduleView.ids=[0];
  assert.equal(await s.export(),true,id+'_RECOVERY_EXPORT');assert.deepEqual(s.downloads,['timbers-surface-0.csv']);
  await h.unchanged(before,id+'_RECOVERY_READONLY');diagnostic(text,id==='Y6-W10'?id+'_SOURCE':id,parts,raw,code);
  if(id==='Y6-W10'){
    let hostError;try{Schedule.derive(h.references,0,[999]);}catch(error){hostError=error;}
    assert.equal(hostError?.code,code,id+'_HOST_CODE');
    diagnostic(hostError.message,id,parts,'所選角材已移除或不在此承載面，請重新選定範圍。',code);
    await h.unchanged(before,id+'_HOST_READONLY');
  }
});
