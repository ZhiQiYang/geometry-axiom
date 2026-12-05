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
  vm.runInNewContext(code.slice(start,end)+'\nselectFinish(s,"new");',{s,A:{definition:r=>r},clone,finishRecords:s=>s.snapshot.finishSurfaces,selectFill(){}});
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
      fiShowTab:()=>calls.push('tab'),PanelFillWorkspace:{open:async(id,trigger,options)=>{calls.push('form');assert.ok(options.isCurrent());if(changeAt==='form')pin.session='changed';return true;}},
      innerWidth:390,openPanel:()=>calls.push('drawer'),$:()=>null};
    vm.runInNewContext(code.slice(start,end)+'\nglobalThis.run=openFinishFaceCopy;',context);
    const result=await context.run({frame:fixture().reply.hosts[0].frame},71,{ownsPresentation:()=>opened&&pin.session==='service'});
    assert.equal(result,changeAt==='none','PF5_SPACE_STALE_NAVIGATION_REJECTED_'+changeAt);
    if(changeAt==='render')assert.deepEqual(calls,['render'],'PF5_SPACE_LATE_RENDER_ZERO_NAVIGATION');
    if(changeAt==='focus')assert.deepEqual(calls,['render','close','focus'],'PF5_SPACE_LATE_FOCUS_ZERO_FORM');
    if(changeAt==='form')assert.ok(!calls.includes('drawer'),'PF5_SPACE_LATE_FORM_ZERO_PRESENTATION');
  }
});
