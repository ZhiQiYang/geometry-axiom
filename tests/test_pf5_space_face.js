'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),test=require('node:test');
const web=path.join(__dirname,'../geometry-web'),file=path.join(web,'panel-fill-space-face.js');
const product=fs.existsSync(file)?require(file):null,clone=value=>JSON.parse(JSON.stringify(value));
function fixture(){
  const frame={origin:[17,-23,2800],U:'+X',V:'+Y',N:'+Z'},region={outline:[[0,0],[120,0],[120,100],[0,100]],holes:[[[20,20],[20,40],[40,40],[40,20]]]};
  const record={id:'model-opaque',name:'空間快照',source:{boundary_id:1},input:{mode:'plan'},result:{space:{schema:'native-verified-fixture'},summary:{generated_faces:[{placement_id:902,purpose:'boundary',label:'頂面'},{placement_id:903,purpose:'calculation-cap',label:'計算封口'}]}}};
  return {record,reply:{ok:true,hosts:[{placementId:902,frame,region}]}};
}
function renderFaces(){
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const start=source.indexOf('  function renderResult('),end=source.indexOf('  function drawResult(',start);
  assert.ok(start>=0&&end>start,'PF5_SPACE_REAL_RENDERER_EXTRACTED');
  const nodes=new Map();const node=id=>{if(!nodes.has(id))nodes.set(id,{options:[],dataset:{},after(){},replaceChildren(){}});return nodes.get(id);};
  const f=fixture(),state={input:{mode:'plan'},createdId:f.record.id,readonly:false,editing:null};
  const context={state,$:node,metric:()=>'',esc:String,drawResult(){},wallRequirementMissing:()=>false,
    dialog:{querySelector:()=>({append(){}})},PanelFillSpaceFace:product,window:{PanelFillSpaceFace:product}};
  vm.runInNewContext(source.slice(start,end)+'\nrenderResult(result);',{...context,result:{summary:{...f.record.result.summary,closed:true,face_count:2,bottom:0,top:2800},space:{}}});
  return node('smGeneratedFaces').innerHTML;
}
test('PF5_SPACE_CEILING_IS_ENTERABLE_FACE: the real saved-model renderer exposes the selected actual ceiling',()=>{
  const html=renderFaces();
  assert.match(html,/data-sm-finish-face="902"/,'PF5_SPACE_CEILING_ENTRY_REQUIRED');
  assert.doesNotMatch(html,/data-sm-finish-face="903"/,'PF5_SPACE_CALCULATION_CAP_HAS_NO_ENTRY');
});
// Decision package item 10 (H4-9 with 562-2): copying a saved-model face into a
// new D3/D4 and prefilling the model frame into the finish draft is not derivable
// before D41a lands. The existing entry stays visible only as a disabled scope
// statement, and no click path may reach the copy controller.
test('H4_9_SPACE_FACE_ENTRY_DISABLED_UNTIL_D41A: the existing entry is disabled and no click reaches the copy controller',()=>{
  const html=renderFaces();
  const button=html.match(/<button[^>]*data-sm-finish-face="902"[^>]*>([^<]*)<\/button>/);
  assert.ok(button,'H4_9_EXISTING_ENTRY_STILL_LOCATED');
  assert.match(button[0],/\sdisabled(\s|>|=)/,'H4_9_ENTRY_DISABLED');
  assert.match(button[1],/這一版未開放/,'H4_9_ENTRY_TEXT_IS_SCOPE');
  assert.match(button[0],/title="[^"]*D41a[^"]*決策包第 10 題[^"]*"/,'H4_9_SCOPE_CITES_DECISION');
  assert.doesNotMatch(html,/複製為獨立面/,'H4_9_NO_COPY_WORDING');
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const gate=source.match(/^\s*const SPACE_FACE_COPY_ENABLED=(true|false);/m);
  assert.ok(gate,'H4_9_SINGLE_NAMED_GATE');
  const start=source.indexOf("  $('smGeneratedFaces').addEventListener('click'"),end=source.indexOf("  dialog.addEventListener('close'",start);
  assert.ok(start>=0&&end>start,'H4_9_REAL_HANDLERS_EXTRACTED');
  const listeners=[],calls=[];const pane={addEventListener:(type,fn)=>listeners.push(['pane',fn])};
  const forced={disabled:false,dataset:{smFinishFace:'902'},closest:selector=>selector==='[data-sm-finish-face]'?forced:null};
  const controller={prepare:async id=>{calls.push(['prepare',id]);},copy:async()=>{calls.push(['copy']);},cancel:()=>calls.push(['cancel'])};
  vm.runInNewContext(gate[0]+'\n'+source.slice(start,end),{finishFacePane:pane,$:()=>({addEventListener:(type,fn)=>listeners.push(['faces',fn])}),
    finishFaceController:()=>{calls.push(['controller']);return controller;},message(){},Number});
  assert.equal(listeners.length,2,'H4_9_BOTH_LISTENERS_PRESENT');
  for(const [owner,listener] of listeners)listener({target:owner==='faces'?forced:{closest:selector=>selector==='[data-sm-finish-copy]'?{}:null}});
  assert.deepEqual(calls,[],'H4_9_FORCED_CLICK_DOES_NOT_REACH_COPY');
});
// 562-2 (decision package item 10): the saved-model frame may reach a finish draft
// only through s.spaceFace. Every producer of that value must sit behind the H4-9
// gate above; no other product file or caller may pass a model frame to the form.
test('H4_9_562_2_NO_OTHER_MODEL_FRAME_PREFILL_PATH: every spaceFace producer is behind the disabled H4-9 entry',()=>{
  const product=fs.readdirSync(web).filter(name=>name.endsWith('.js')&&!/test|^cdp_/.test(name));
  const users=product.filter(name=>/\bspaceFace\b/.test(fs.readFileSync(path.join(web,name),'utf8'))).sort();
  assert.deepEqual(users,['panel-fill-workspace.js','space-workspace.js'],'562_2_ONLY_TWO_FILES_CARRY_SPACE_FACE');
  const form=fs.readFileSync(path.join(web,'panel-fill-workspace.js'),'utf8');
  assert.deepEqual(form.match(/\bs\.spaceFace=[^;]*;/g),['s.spaceFace=clone(options.spaceFace);'],'562_2_FORM_ONLY_FROM_OPEN_OPTIONS');
  assert.deepEqual(form.match(/\bspaceFace:[^,}]*/g),['spaceFace:s.spaceFace?clone(s.spaceFace):null','spaceFace:bookmark.spaceFace'],'562_2_FORM_ONLY_CARRIES_ITS_OWN_VALUE');
  const space=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const literals=[...space.matchAll(/\bspaceFace:/g)].map(m=>m.index);
  const copyStart=space.indexOf('  async function openFinishFaceCopy('),copyEnd=space.indexOf('  function clearSnapshotNavigation(');
  assert.equal(literals.length,1,'562_2_ONE_SPACE_PRODUCER');
  assert.ok(literals[0]>copyStart&&literals[0]<copyEnd,'562_2_PRODUCER_IS_OPEN_FINISH_FACE_COPY');
  assert.deepEqual([...space.matchAll(/openFinishFaceCopy/g)].length,2,'562_2_COPY_OPENER_ONLY_WIRED_TO_CONTROLLER');
  assert.match(space,/openCopied:openFinishFaceCopy\}\);/,'562_2_COPY_OPENER_ONLY_AS_CONTROLLER_HOST');
  const handlerStart=space.indexOf("  $('smGeneratedFaces').addEventListener('click'"),handlerEnd=space.indexOf("  dialog.addEventListener('close'",handlerStart);
  const calls=[...space.matchAll(/(?<!function )finishFaceController\(\)/g)].map(m=>m.index);
  assert.ok(calls.length>0&&calls.every(at=>at>handlerStart&&at<handlerEnd),'562_2_CONTROLLER_ONLY_FROM_GATED_HANDLERS');
  assert.match(space,/^\s*const SPACE_FACE_COPY_ENABLED=false;/m,'562_2_GATE_CLOSED');
  for(const name of product.filter(name=>name!=='panel-fill-workspace.js')){
    const text=fs.readFileSync(path.join(web,name),'utf8');
    for(const call of text.match(/PanelFillWorkspace\.open\([^)]*\)/g)||[])
      assert.ok(name==='space-workspace.js'&&/spaceFace:source/.test(call)||!/,.*,/.test(call),'562_2_NO_OTHER_OPEN_WITH_OPTIONS '+name+': '+call);
  }
});
const withProduct=(name,fn)=>test(name,{skip:!product&&'PF5 space source module is absent in T; renderer assertion above is the product red'},fn);
withProduct('PF5_SPACE_EXACT_FRAME_AND_REGION: selected native face is copied without model-to-World identity inference',()=>{
  const f=fixture(),source=product.select(f.record,902,f.reply),command=product.surfaceCommand(source,{ok:true,surfaces:[71]});
  assert.equal(source.frame.origin[2],2800,'PF5_SPACE_EXACT_CEILING_HEIGHT');
  assert.deepEqual(source.frame,{origin:[17,-23,2800],U:'+X',V:'+Y',N:'+Z'},'PF5_SPACE_EXACT_NATIVE_FRAME');
  assert.deepEqual(source.region,f.reply.hosts[0].region,'PF5_SPACE_EXACT_NATIVE_REGION');
  assert.equal(command.id,71,'PF5_SPACE_NATIVE_FRESH_ID');
  assert.equal(command.command,'surface 71 origin 17 -23 2800 u +x v +y outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20','PF5_SPACE_ALL_LOOPS_IN_SINGLE_SURFACE');
  assert.equal(f.record.source.boundary_id,1,'PF5_SPACE_MODEL_SOURCE_NOT_REBOUND');
});
withProduct('PF5_SPACE_NATIVE_ZERO_PLACEMENT_ID_IS_LEGAL_BUT_SURFACE_ALLOCATION_MUST_BE_NONZERO',()=>{
  const f=fixture();f.record.result.summary.generated_faces[0].placement_id=0;f.reply.hosts[0].placementId=0;
  const source=product.select(f.record,0,f.reply);
  assert.equal(source.sourcePlacementId,0,'PF5_SPACE_ZERO_PLACEMENT_ID_RETAINED');
  assert.equal(product.surfaceCommand(source,{ok:true,surfaces:[71]}).id,71);
  assert.throws(()=>product.surfaceCommand(source,{ok:true,surfaces:[0]}),'PF5_SPACE_NATIVE_SURFACE_ZERO_IS_NOT_A_BOUNDARY_REFERENCE');
});
withProduct('PF5_SPACE_REJECTS_CAP_DUPLICATE_WRONG_FACE_AND_MALFORMED_NATIVE_VALUES',()=>{
  const f=fixture();for(const change of [
    x=>x.record.result.summary.generated_faces[0].purpose='calculation-cap',
    x=>x.record.result.summary.generated_faces.push(clone(x.record.result.summary.generated_faces[0])),
    x=>x.reply.hosts[0].placementId=901,
    x=>x.reply.hosts.push(clone(x.reply.hosts[0])),
    x=>x.reply.hosts[0].frame.N='-Z',
    x=>x.reply.hosts[0].frame.origin[2]=100000001,
    x=>x.reply.hosts[0].region.holes=null,
  ]){const changed=clone(f);change(changed);assert.throws(()=>product.select(changed.record,902,changed.reply),'PF5_SPACE_EXPLICIT_SOURCE_REQUIRED');}
  const source=product.select(f.record,902,f.reply);
  for(const allocation of [{ok:true,surfaces:[]},{ok:true,surfaces:[0]},{ok:true,surfaces:[1,2]},{ok:false,surfaces:[5]},{ok:true,boundary:9,placement:9}])assert.throws(()=>product.surfaceCommand(source,allocation),'PF5_SPACE_NO_CLIENT_ID_ALLOCATION');
});
function environment(){
  const f=fixture(),state={context:{},session:'service',phase:'ready',frame:{},view:{},navigation:5,undo:{},redo:null,group:null,projectId:'project',contextToken:'ctx',projectRevision:1,nativeRevision:8};
  const calls=[],e={record:f.record,state,calls,reply:f.reply,opened:0};
  e.host={getRecord:()=>e.record,getState:()=>({...state}),assertEditable(){if(state.phase!=='ready')throw Error('not ready');},
    readHosts:async()=>{calls.push('read');return clone(e.reply);},allocate:async()=>{calls.push('allocate');return {ok:true,surfaces:[71]};},
    mutate:async(command,op)=>{calls.push(['mutate',command]);assert.ok(op.current());state.group={dirty:false};assert.ok(op.beginTransaction());state.group.dirty=true;state.projectRevision++;state.nativeRevision++;assert.ok(op.transactionCurrent());state.group=null;return true;},
    openCopied:async(source,id)=>{calls.push(['open',id,source.frame]);e.opened++;return true;}};
  return e;
}
withProduct('PF5_SPACE_PREPARE_CANCEL_ZERO_WRITE_AND_COPY_ONE_EXPLICIT_HISTORY_OPERATION',async()=>{
  const e=environment(),entry=product.create(e.host),before=clone(e.record);
  await entry.prepare(902);assert.deepEqual(e.calls,['read'],'PF5_SPACE_SELECTION_ZERO_WORLD_WRITES');
  assert.equal(entry.cancel(),true);assert.deepEqual(e.calls,['read'],'PF5_SPACE_CANCEL_ZERO_WORLD_WRITES');
  await entry.prepare(902);const copied=await entry.copy();
  assert.equal(copied.id,71);assert.equal(e.calls.filter(c=>Array.isArray(c)&&c[0]==='mutate').length,1,'PF5_SPACE_ONE_SURFACE_TRANSACTION');
  assert.deepEqual(e.record,before,'PF5_SPACE_SAVED_MODEL_BYTES_UNCHANGED');
  assert.equal(e.opened,1);assert.equal(entry.snapshot().phase,'opened');
});
withProduct('PF5_SPACE_RECHECK_BEFORE_WRITE: changing the model during native id allocation dispatches zero mutation',async()=>{
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);
  e.host.allocate=async()=>{e.record.name='new model contents';return {ok:true,surfaces:[71]};};
  await assert.rejects(entry.copy(),/已改變/);
  assert.equal(e.calls.filter(c=>Array.isArray(c)&&c[0]==='mutate').length,0,'PF5_SPACE_CHANGED_SOURCE_ZERO_WRITE');
  assert.equal(e.opened,0);
});
withProduct('PF5_SPACE_STALE_ALLOCATION_NEVER_DISPATCHES_SURFACE',async()=>{
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);let dispatched=0;
  e.host.allocate=async()=>{e.record.name='new model contents';return {ok:true,surfaces:[71]};};
  e.host.mutate=async()=>{dispatched++;return false;};
  await entry.copy().catch(()=>{});
  assert.equal(dispatched,0,'PF5_SPACE_STALE_ALLOCATION_ZERO_DISPATCH');
});
withProduct('PF5_SPACE_CANCEL_OR_CONTEXT_CHANGE_DURING_VERIFIED_HOST_READ_NEVER_OPENS_STALE_FACE',async()=>{
  for(const mode of ['cancel','context','session','frame','nativeRevision']){
    const e=environment();let release;e.host.readHosts=()=>new Promise(resolve=>release=resolve);const entry=product.create(e.host),pending=entry.prepare(902);
    if(mode==='cancel')entry.cancel();else e.state[mode]=mode==='nativeRevision'?9:{};
    release(e.reply);await assert.rejects(pending,/已改變/,'PF5_SPACE_STALE_READ_REJECTED');assert.equal(e.opened,0);assert.deepEqual(e.calls,[]);
  }
});
withProduct('PF5_SPACE_COPY_FAILURE_DOES_NOT_OPEN_AND_UNKNOWN_RESULT_CANNOT_BE_RETRIED',async()=>{
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);let attempts=0;
  e.host.mutate=async()=>{attempts++;throw Error('transport unknown');};
  await assert.rejects(entry.copy(),/transport unknown/);assert.equal(entry.snapshot().uncertain,true);assert.equal(e.opened,0);
  await assert.rejects(entry.copy(),/禁止再次送出/);assert.equal(attempts,1,'PF5_SPACE_UNKNOWN_ZERO_REDISPATCH');
});
withProduct('PF5_SPACE_OPEN_RETRY_REUSES_COMMITTED_COPY_AND_NEVER_ALLOCATES_SECOND_COPY',async()=>{
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);e.host.openCopied=async()=>false;
  await assert.rejects(entry.copy(),/已建立/);e.host.openCopied=async()=>true;await entry.copy();
  assert.equal(e.calls.filter(c=>c==='allocate').length,1);assert.equal(e.calls.filter(c=>Array.isArray(c)&&c[0]==='mutate').length,1,'PF5_SPACE_RETRY_DOES_NOT_DUPLICATE');
});
withProduct('PF5_SPACE_TRANSACTION_OWNER: a changed view rolls back only its exact native history group',()=>{
  const e=environment(),op=product.operation(e.host,e.record);assert.ok(op.current());e.state.group={dirty:false};assert.ok(op.beginTransaction());
  e.state.group.dirty=true;e.state.projectRevision++;e.state.nativeRevision++;assert.ok(op.transactionCurrent());
  e.state.view={};assert.equal(op.transactionCurrent(),false);assert.equal(op.ownsNativeTransaction(),true);
  e.state.group={dirty:true};assert.equal(op.ownsNativeTransaction(),false,'PF5_SPACE_NO_FOREIGN_GROUP_ABORT');
});
withProduct('PF5_SPACE_FORM_PREFILL: the real finish selector keeps exact copied frame and leaves side and obstacles explicit',()=>{
  const code=fs.readFileSync(path.join(web,'panel-fill-workspace.js'),'utf8'),start=code.indexOf('  function selectFinish('),end=code.indexOf('  function selectFill(',start);
  assert.ok(start>=0&&end>start);
  const s={snapshot:{finishSurfaces:[]},ids:{finishSurface:7},spaceFace:{frame:fixture().reply.hosts[0].frame}};
  // 列車三已依決策包第 6 題第 2 項拿掉 axisWord／placementFrame（普通面不預填框架），只抽 selectFinish。
  assert.equal(code.indexOf('  const axisWord='),-1,'SPACE11_NO_ORDINARY_PLACEMENT_HELPERS');
  vm.runInNewContext(code.slice(start,end)+'\nselectFinish(s,"new");',{s,list:v=>Array.isArray(v)?v:[],A:{definition:r=>r},clone,finishRecords:s=>s.snapshot.finishSurfaces,selectFill(){}});
  assert.equal(s.draft.origin[2],'2800','PF5_SPACE_FORM_EXACT_CEILING_HEIGHT');
  assert.deepEqual(clone([s.draft.origin,s.draft.U,s.draft.V,s.draft.N]),[['17','-23','2800'],'+X','+Y','+Z'],'PF5_SPACE_FORM_COPIES_EXACT_FRAME');
  assert.equal(s.draft.side,'','PF5_SPACE_SIDE_HAS_NO_DEFAULT');assert.deepEqual(clone(s.draft.obstacles),[],'PF5_SPACE_NO_AUTO_OBSTACLE');
});
withProduct('PF5_SPACE_NAVIGATION_OWNS_EVERY_AWAIT: late render, focus or form reads cannot navigate a different session',async()=>{
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8'),start=code.indexOf('  async function openFinishFaceCopy('),end=code.indexOf('  function clearSnapshotNavigation(',start);
  assert.ok(start>=0&&end>start,'PF5_SPACE_REAL_NAVIGATION_EXTRACTED');
  for(const changeAt of ['none','render','focus','form']){
    const record=fixture().record,oc={navigationSequence:5,focus:null,edit:null},state={sequence:3},calls=[];
    const pin={context:{},session:'service',phase:'ready',frame:{},view:3,navigation:5,undo:{},redo:null,group:null,projectId:'p',contextToken:'c',projectRevision:4,nativeRevision:8};
    let opened=true;const snapshot=()=>({...pin,navigation:oc.navigationSequence,view:opened?3:null});
    const context={state,oc,finishFaceOperationState:snapshot,finishFaceRecord:()=>record,ReferenceWorkspace:{getSpaceModels:()=>[record]},
      renderObjects:async options=>{calls.push('render');assert.equal(options.persistPositions,false);assert.ok(options.current());if(changeAt==='render')pin.session='changed';},
      close:()=>{calls.push('close');opened=false;},enterFocus:async(type,id)=>{calls.push('focus');oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};if(changeAt==='focus')oc.navigationSequence++;},
      fiShowTab:()=>calls.push('tab'),PanelFillWorkspace:{open:async(id,trigger,third,fourth)=>{const options=fourth===undefined?third:fourth;if(fourth!==undefined)assert.equal(third,null);calls.push('form');assert.ok(options.isCurrent());if(changeAt==='form')pin.session='changed';return true;}},
      innerWidth:390,openPanel:()=>calls.push('drawer'),$:()=>null};
    vm.runInNewContext(code.slice(start,end)+'\nglobalThis.run=openFinishFaceCopy;',context);
    const result=await context.run({frame:fixture().reply.hosts[0].frame},71,{ownsPresentation:()=>opened&&pin.session==='service'});
    assert.equal(result,changeAt==='none','PF5_SPACE_STALE_NAVIGATION_REJECTED_'+changeAt);
    if(changeAt==='render')assert.deepEqual(calls,['render'],'PF5_SPACE_LATE_RENDER_ZERO_NAVIGATION');
    if(changeAt==='focus')assert.deepEqual(calls,['render','close','focus'],'PF5_SPACE_LATE_FOCUS_ZERO_FORM');
    if(changeAt==='form')assert.ok(!calls.includes('drawer'),'PF5_SPACE_LATE_FORM_ZERO_PRESENTATION');
  }
});

// Cross-check the existing source-return route and the native space-face route in the same workspace.
{
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const siblingRoot = path.resolve(__dirname, '..');
const root = fs.existsSync(path.join(siblingRoot,'geometry-web','panel-fill-workspace.js')) ? siblingRoot : process.env.TESTED_ROOT || process.cwd();
const source = name => fs.readFileSync(path.join(root, 'geometry-web', name), 'utf8');
const frame = {origin: [17, -23, 2800], U: '+X', V: '+Y', N: '+Z'};
const placement = {id: 71, boundary: 71, origin: frame.origin, u: [1,0,0], v: [0,1,0], normal: [0,0,1]};
const clone = value => JSON.parse(JSON.stringify(value));

function fixture({placements=[]}={}) {
  const record = {id: 'saved-model', label: '頂面'};
  const state = {sequence: 3};
  const oc = {focus: null, edit: null, navigationSequence: 5};
  const pin = {context: {}, projectId: 'project', contextToken: 'context', session: 'bridge',
    phase: 'ready', frame: {}, view: state.sequence, undo: {}, redo: null, group: null,
    projectRevision: 4, nativeRevision: 8};
  const sessions = [], requests = [], drawer = [];
  const hooks = {afterRead: null, afterSurfaces: null};
  const incarnations = new Map([[71, {id:'first'}]]);
  let modelVisible = true, returned, livePlacement = placement;
  const projectState = () => ({id:pin.projectId,contextToken:pin.contextToken});
  const api = {
    context: () => pin.context,
    getProjectState: projectState,
    getSpaceModels: () => [record],
    history: {frame:{ids:incarnations}}
  };
  class Session {
    constructor(boundaryId) {
      this.boundaryId=boundaryId;this.owner={...pin,incarnation:incarnations.get(boundaryId)};
      this.phase='loading';this.ids={finishSurface:1,panelFill:2,placement:3};
      this.snapshot={finishSurfaces:[],panelFills:[],derivedPlacements:[]};
      this.placements=clone(placements);this.sources={parameters:[]};this.objects={};this.contract={};sessions.push(this);
    }
    async read() { if(hooks.afterRead)await hooks.afterRead();this.phase='editing'; }
    close() { this.retired=true;return true; }
    invalidate(reason) {this.retired=true;this.phase='invalid';this.reason=reason;}
    assertCurrent() {assert.equal(this.owner.context,pin.context);}
    changed() {this.dirty=true;this.phase='editing';}
  }
  const window = {addEventListener(){},PanelFillAdapter:{clone,Session,canonical:JSON.stringify,
    definition: r => r || null,isCurrent: owner => owner.context===pin.context && owner.session===pin.session},
    EngineeringWorkspace:{open:async options=>{returned=options.onReturn;return true;}}};
  const common = {window,oc,ReferenceWorkspace:api,document:{querySelector:()=>null,getElementById:()=>null},
    connection:pin,innerWidth:390,fiShowTab(){},openPanel:name=>drawer.push(name),
    async apiRequest(cmd){requests.push(cmd);assert.equal(cmd,'surfaces');if(hooks.afterSurfaces)await hooks.afterSurfaces();return {ok:true,surfaces:[livePlacement]};}};
  const faceCode=source('panel-fill-workspace.js');
  // Expose only the private material button action so this Node case can use its real
  // callback. The owning bookmark and the open/suspend/resume functions remain private.
  const anchor='  return {open,render,close,';
  assert.equal(faceCode.split(anchor).length,2,'SPACE11_ORIGINAL_PANEL_PUBLIC_API');
  assert.match(faceCode,/if\(action==='sources'\)\{[\s\S]*?onReturn:\(\)=>resumeFromSource\(bookmark\)/,'SPACE11_EXISTING_MATERIAL_RETURN_CALLBACK');
  vm.runInNewContext(faceCode.replace(anchor,'globalThis.window.materialAction = () => act(active, "sources");\n  '+anchor),common);
  const panel=window.PanelFillWorkspace;
  const spaceCode=source('space-workspace.js');
  const start=spaceCode.indexOf('  async function openFinishFaceCopy(');
  const end=spaceCode.indexOf('  function clearSnapshotNavigation(',start);
  assert.ok(start>=0 && end>start,'SPACE11_ORIGINAL_SPACE_CALLER');
  const space={...common,state,PanelFillWorkspace:panel,$:()=>null,finishFaceRecord:()=>record,
    finishFaceOperationState:()=>({...pin,navigation:oc.navigationSequence}),
    renderObjects:async options=>{assert.ok(options.current());},
    close:()=>{modelVisible=false;},enterFocus:async(type,id)=>{oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};}};
  vm.runInNewContext(spaceCode.slice(start,end)+'\nglobalThis.openCopied=openFinishFaceCopy;',space);
  return {oc,pin,window,panel,sessions,requests,drawer,hooks,
    setPlacement:v=>{livePlacement=v;},returned:()=>returned(),
    copy:()=>space.openCopied({frame,sourcePlacementId:902},71,{ownsPresentation:()=>modelVisible})};
}

test('SPACE11_H4_CURRENT_COPY_REACHES_REAL_FORM',async()=>{
  const f=fixture();
  assert.equal(await f.copy(),true,'SPACE11_H4_CURRENT_COPY_REJECTED_AS_FOREIGN_CONTINUATION');
  assert.equal(f.panel.activeFor(71),true);assert.deepEqual(f.requests,['surfaces']);
  const s=f.sessions.at(-1);assert.deepEqual(clone(s.spaceFace.frame),frame,'SPACE11_H4_VALIDATED_NATIVE_FRAME');
  assert.deepEqual(clone(s.draft.origin),['17','-23','2800']);
  assert.deepEqual([s.draft.U,s.draft.V,s.draft.N,s.draft.side],['+X','+Y','+Z','']);
  assert.deepEqual(f.drawer,['right']);
});

test('SPACE11_SPACE_COPY_SURVIVES_MATERIAL_RETURN',async()=>{
  const f=fixture();
  assert.equal(await f.copy(),true);
  const before=f.sessions.at(-1);assert.ok(before.spaceFace,'SPACE11_COPY_HAS_SPACE_SOURCE');
  before.draft.name='副本未提交的草稿';await f.window.materialAction();
  assert.equal(f.panel.isOpen,false);
  const resumed=await f.returned();
  assert.ok(resumed,'SPACE11_COPY_RETURN_REOPENED');
  assert.equal(resumed.draft.name,'副本未提交的草稿');
  assert.ok(resumed.spaceFace,'SPACE11_COPY_RETURN_KEEPS_SPACE_SOURCE');
  assert.deepEqual(clone(resumed.spaceFace.frame),frame,'SPACE11_COPY_RETURN_KEEPS_SPACE_FRAME');
});

test('SPACE11_COPY_RETURN_REAUTHENTICATES_NATIVE_FRAME_BEFORE_RESTORING_DRAFT',async()=>{
  const f=fixture();
  assert.equal(await f.copy(),true);
  const first=f.sessions.at(-1),source=clone(first.spaceFace);
  first.draft.name='已變更的副本框架待核對';
  await f.window.materialAction();
  f.setPlacement({...placement,origin:[17,-23,2801]});
  assert.equal(await f.returned(),null,'SPACE11_CHANGED_NATIVE_COPY_CANNOT_RESUME');
  assert.deepEqual(f.requests,['surfaces','surfaces'],'SPACE11_COPY_RETURN_REREADS_NATIVE_PLACEMENT');
  const refused=f.sessions.at(-1);
  assert.equal(refused.phase,'invalid');
  assert.equal(refused.retired,true);
  assert.equal(refused.draft.name,'已變更的副本框架待核對');
  assert.match(refused.reason,/已複製面的原生框架已改變/);
  assert.ok(!refused.spaceFace,'SPACE11_CHANGED_NATIVE_COPY_NEVER_MARKED_VERIFIED');
  f.setPlacement(placement);
  const retried=await f.returned();
  assert.deepEqual(f.requests,['surfaces','surfaces','surfaces']);
  assert.deepEqual(clone(retried.spaceFace),source,'SPACE11_NATIVE_FRAME_RESTORATION_REOPENS_AUTHENTIC_COPY');
  assert.equal(retried.draft.name,first.draft.name);
  assert.equal(await f.returned(),null,'SPACE11_COPY_RETURN_BOOKMARK_CONSUMED_ONCE');
});

test('SPACE11_VALIDATED_COPY_DOES_NOT_QUERY_THE_ORDINARY_PLACEMENT_FALLBACK',async()=>{
  // Both paths have the same genuine frame values. Record which source supplies the draft.
  function observeOrdinaryPlacementReads(f){
    let reads=0;
    f.hooks.afterRead=()=>{
      const session=f.sessions.at(-1),placements=session.placements;
      Object.defineProperty(session,'placements',{get(){reads++;return placements;}});
    };
    return ()=>reads;
  }
  const copied=fixture({placements:[placement]}),copyReads=observeOrdinaryPlacementReads(copied);
  assert.equal(await copied.copy(),true);
  assert.equal(copyReads(),0,'SPACE11_AUTHENTICATED_COPY_BYPASSES_ORDINARY_FRAME_PREFILL');
  const ordinary=fixture({placements:[placement]}),ordinaryReads=observeOrdinaryPlacementReads(ordinary);
  ordinary.oc.focus={t:'face',id:71,placementId:71};
  assert.equal(await ordinary.panel.open(71,null),true);
  // 決策包第 6 題第 2 項（D41 公理層.md:853「沒有高度預設」）：普通面不讀放置、不預填框架。
  assert.equal(ordinaryReads(),0,'SPACE11_ORDINARY_FACE_HAS_NO_PLACEMENT_PREFILL');
  const draft=s=>[s.draft.origin,s.draft.U,s.draft.V,s.draft.N,s.draft.side];
  assert.deepEqual(clone(draft(copied.sessions.at(-1))),[['17','-23','2800'],'+X','+Y','+Z','']);
  assert.deepEqual(clone(draft(ordinary.sessions.at(-1))),[['','',''],'','','',''],'SPACE11_ORDINARY_FACE_FRAME_STAYS_EXPLICIT');
});

test('SPACE11_B183_GENUINE_BOOKMARK_SURVIVES_FOREIGN_CONTINUATION',async()=>{
  const f=fixture({placements:[placement]});f.oc.focus={t:'face',id:71,placementId:71};
  assert.equal(await f.panel.open(71,null),true);
  const draft=f.sessions.at(-1).draft;
  // 決策包第 6 題第 2 項：普通面的框架不預填；本測試只核對書籤續接。
  assert.deepEqual(clone(draft.origin),['','',''],'SPACE11_B183_ORDINARY_FACE_NO_FRAME_PREFILL');
  assert.deepEqual([draft.U,draft.V,draft.N,draft.side],['','','','']);
  f.sessions.at(-1).draft.name='未提交的原草稿';await f.window.materialAction();
  assert.equal(f.panel.isOpen,false);assert.equal(f.sessions.length,1);
  const impostor={boundaryId:71,spaceFace:{frame},isCurrent:()=>true};
  assert.equal(await f.panel.open(71,null,impostor),false,'SPACE11_FOREIGN_BOOKMARK_REJECTED');
  assert.equal(f.sessions.length,1,'SPACE11_FOREIGN_BOOKMARK_CANNOT_START_SESSION');
  const resumed=await f.returned();assert.equal(resumed,f.sessions.at(-1));assert.equal(f.sessions.length,2);
  assert.equal(resumed.draft.name,'未提交的原草稿','SPACE11_AUTHENTIC_RETURN_PRESERVES_DRAFT');
  assert.equal(f.panel.activeFor(71),true);assert.equal(resumed.phase,'editing');
  assert.equal(await f.returned(),null,'SPACE11_USED_BOOKMARK_CANNOT_REPLAY');
});

test('SPACE11_B183_STALE_SOURCE_RETURN_CANNOT_OPEN_ANOTHER_SESSION',async()=>{
  const f=fixture();f.oc.focus={t:'face',id:71};
  assert.equal(await f.panel.open(71,null),true);await f.window.materialAction();
  f.pin.session='different-bridge';await assert.rejects(f.returned(),/原專案或來源面已變更/);
  assert.equal(f.panel.isOpen,false);assert.equal(f.sessions.length,1);
});

test('SPACE11_H4_EXPIRED_WHILE_READING_CANNOT_ENTER_OR_OPEN_DRAWER',async()=>{
  for(const boundary of ['afterRead','afterSurfaces']) {
    const f=fixture();let observed=false;
    f.hooks[boundary]=()=>{observed=true;f.pin.session='different-bridge';};
    assert.equal(await f.copy(),false);assert.ok(observed,'SPACE11_REACHED_REAL_'+boundary);
    assert.equal(f.panel.isOpen,false,'SPACE11_EXPIRED_FORM_RETIRED');assert.deepEqual(f.drawer,[]);
    assert.deepEqual(f.requests,boundary==='afterRead'?[]:['surfaces']);
  }
});

test('SPACE11_H4_FOREIGN_NATIVE_FRAME_REFUSED_WITHOUT_DRAFT',async()=>{
  const f=fixture();f.setPlacement({...placement,origin:[17,-23,2801]});
  assert.equal(await f.copy(),false);assert.deepEqual(f.requests,['surfaces']);
  const s=f.sessions.at(-1);assert.equal(s.phase,'invalid');assert.match(s.reason,/原生框架已改變/);
  assert.ok(!s.draft && !s.spaceFace);assert.deepEqual(f.drawer,[]);
});
}
