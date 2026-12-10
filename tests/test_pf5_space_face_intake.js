/* One direct intake case supplements the original 13 tests unchanged.
 * T fails in the real renderer before requiring the new module, so missing
 * product code is a named assertion, never a skipped test or import error.
 */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),test=require('node:test');
const web=path.join(__dirname,'../geometry-web'),clone=value=>JSON.parse(JSON.stringify(value));
function fixture(){
  const frame={origin:[17,-23,2800],U:'+X',V:'+Y',N:'+Z'};
  const region={outline:[[0,0],[120,0],[120,100],[0,100]],holes:[[[20,20],[20,40],[40,40],[40,20]]]};
  const record={id:'model-opaque',name:'明選真頂面',source:{boundary_id:1},input:{mode:'plan'},result:{space:{schema:'native-verified-fixture'},summary:{generated_faces:[{placement_id:902,purpose:'boundary',label:'頂面'},{placement_id:903,purpose:'calculation-cap',label:'計算封口'}]}}};
  return {record,reply:{ok:true,hosts:[{placementId:902,frame,region}]}};
}
function excerpt(file,first,last){
  const code=fs.readFileSync(path.join(web,file),'utf8'),start=code.indexOf(first),end=code.indexOf(last,start);
  assert.ok(start>=0&&end>start,'PF5_INTAKE_REAL_PRODUCT_FUNCTION');return code.slice(start,end);
}
function environment(){
  const f=fixture(),state={context:{},session:'service',phase:'ready',frame:{},view:{},navigation:5,undo:{},redo:null,group:null,projectId:'project',contextToken:'context',projectRevision:1,nativeRevision:8};
  const calls=[],e={record:f.record,state,calls,reply:f.reply};
  e.host={getRecord:()=>e.record,getState:()=>({...state}),assertEditable(){assert.equal(state.phase,'ready');},
    readHosts:async()=>{calls.push('read');return clone(e.reply);},allocate:async()=>{calls.push('allocate');return {ok:true,surfaces:[71]};},
    mutate:async(command,op)=>{assert.ok(op.current());state.group={dirty:false};assert.ok(op.beginTransaction());
      calls.push(['surface',command]);state.group.dirty=true;state.projectRevision++;state.nativeRevision++;
      assert.ok(op.transactionCurrent());state.group=null;return true;},
    openCopied:async(source,id)=>{calls.push(['open',id,source.frame]);return true;}};
  return e;
}

test('PF5_INTAKE_CEILING_COPY_EXACT_FRAME_AND_SINGLE_TRANSACTION',async()=>{
  const f=fixture(),nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,{options:[],dataset:{},after(){},replaceChildren(){}});return nodes.get(id);};
  const state={input:{mode:'plan'},createdId:f.record.id,readonly:false,editing:null};
  const context={state,$:node,metric:()=>'',esc:String,drawResult(){},wallRequirementMissing:()=>false,
    dialog:{querySelector:()=>({append(){}})},PanelFillSpaceFace:null,window:{PanelFillSpaceFace:null},
    result:{summary:{...f.record.result.summary,closed:true,face_count:2,bottom:0,top:2800},space:{}}};
  vm.runInNewContext(excerpt('space-workspace.js','  function renderResult(','  function drawResult(')+'\nrenderResult(result);',context);
  const html=node('smGeneratedFaces').innerHTML;
  assert.match(html,/data-sm-finish-face="902"/,'PF5_INTAKE_CEILING_ENTRY');
  assert.doesNotMatch(html,/data-sm-finish-face="903"/,'PF5_INTAKE_CALCULATION_CAP_REJECTED');

  const product=require(path.join(web,'panel-fill-space-face.js'));
  const source=product.select(f.record,902,f.reply);
  assert.deepEqual(source.frame,{origin:[17,-23,2800],U:'+X',V:'+Y',N:'+Z'},'PF5_INTAKE_EXACT_NATIVE_FRAME');
  const expected='surface 71 origin 17 -23 2800 u +x v +y outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20';
  assert.equal(product.surfaceCommand(source,{ok:true,surfaces:[71]}).command,expected,'PF5_INTAKE_ALL_NATIVE_HOLES');
  const zero=clone(f);zero.record.result.summary.generated_faces[0].placement_id=0;zero.reply.hosts[0].placementId=0;
  assert.equal(product.select(zero.record,0,zero.reply).sourcePlacementId,0,'PF5_INTAKE_ZERO_PLACEMENT_LEGAL');
  assert.throws(()=>product.surfaceCommand(source,{ok:true,surfaces:[0]}),'PF5_INTAKE_SURFACE_ZERO_NOT_BOUNDARY');

  const e=environment(),entry=product.create(e.host),before=clone(e.record);
  await entry.prepare(902);assert.deepEqual(e.calls,['read'],'PF5_INTAKE_SELECTION_ZERO_WRITE');
  assert.equal(entry.cancel(),true);assert.deepEqual(e.calls,['read'],'PF5_INTAKE_CANCEL_ZERO_WRITE');
  await entry.prepare(902);const copied=await entry.copy();
  assert.equal(copied.id,71,'PF5_INTAKE_FRESH_SURFACE_ID');
  assert.deepEqual(e.calls.filter(call=>Array.isArray(call)&&call[0]==='surface'),[['surface',expected]],'PF5_INTAKE_ONE_SURFACE_TRANSACTION');
  assert.deepEqual(e.record,before,'PF5_INTAKE_MODEL_NOT_REBOUND');
  assert.deepEqual(e.calls.filter(call=>Array.isArray(call)&&call[0]==='open'),[['open',71,source.frame]],'PF5_INTAKE_OPEN_EXACT_COPY');

  const stale=environment(),staleEntry=product.create(stale.host);await staleEntry.prepare(902);let dispatched=0;
  stale.host.allocate=async()=>{stale.record.name='changed after selection';return {ok:true,surfaces:[71]};};
  stale.host.mutate=async()=>{dispatched++;return false;};
  await staleEntry.copy().catch(()=>{});
  assert.equal(dispatched,0,'PF5_INTAKE_RECHECK_BEFORE_WRITE');

  const s={snapshot:{finishSurfaces:[]},ids:{finishSurface:7},spaceFace:{frame:source.frame}};
  // 列車三已依決策包第 6 題第 2 項拿掉普通面的放置預填 helper；這裡只核對停用中的 spaceFace 值。
  assert.equal(fs.readFileSync(path.join(web,'panel-fill-workspace.js'),'utf8').indexOf('  const axisWord='),-1,'PF5_INTAKE_NO_ORDINARY_PLACEMENT_HELPERS');
  vm.runInNewContext(excerpt('panel-fill-workspace.js','  function selectFinish(','  function selectFill(')+'\nselectFinish(s,"new");',
    {s,list:v=>Array.isArray(v)?v:[],A:{definition:value=>value},clone,finishRecords:value=>value.snapshot.finishSurfaces,selectFill(){}});
  assert.deepEqual(clone([s.draft.origin,s.draft.U,s.draft.V,s.draft.N]),[['17','-23','2800'],'+X','+Y','+Z'],'PF5_INTAKE_FORM_EXACT_FRAME');
  assert.equal(s.draft.side,'','PF5_INTAKE_SIDE_EXPLICIT');assert.deepEqual(clone(s.draft.obstacles),[],'PF5_INTAKE_OBSTACLES_EXPLICIT');

  const navigation=excerpt('space-workspace.js','  async function openFinishFaceCopy(','  function clearSnapshotNavigation(');
  for(const changeAt of ['none','render','focus','form']){
    const record=fixture().record,oc={navigationSequence:5,focus:null,edit:null},state={sequence:3},calls=[];
    const pin={context:{},session:'service',phase:'ready',frame:{},view:3,navigation:5,undo:{},redo:null,group:null,projectId:'p',contextToken:'c',projectRevision:4,nativeRevision:8};
    let opened=true;const snapshot=()=>({...pin,navigation:oc.navigationSequence,view:opened?3:null});
    const context={state,oc,finishFaceOperationState:snapshot,finishFaceRecord:()=>record,ReferenceWorkspace:{getSpaceModels:()=>[record]},
      renderObjects:async options=>{calls.push('render');assert.equal(options.persistPositions,false);assert.ok(options.current());if(changeAt==='render')pin.session='changed';},
      close:()=>{calls.push('close');opened=false;},enterFocus:async(type,id)=>{calls.push('focus');oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};if(changeAt==='focus')oc.navigationSequence++;},
      fiShowTab:()=>calls.push('tab'),PanelFillWorkspace:{open:async(id,trigger,third,fourth)=>{const options=fourth===undefined?third:fourth;if(fourth!==undefined)assert.equal(third,null);calls.push('form');assert.ok(options.isCurrent());if(changeAt==='form')pin.session='changed';return true;}},
      innerWidth:390,openPanel:()=>calls.push('drawer'),$:()=>null};
    vm.runInNewContext(navigation+'\nglobalThis.run=openFinishFaceCopy;',context);
    const result=await context.run({frame:source.frame},71,{ownsPresentation:()=>opened&&pin.session==='service'});
    assert.equal(result,changeAt==='none','PF5_INTAKE_NAVIGATION_SESSION');
    if(changeAt==='render')assert.deepEqual(calls,['render'],'PF5_INTAKE_LATE_RENDER_ZERO_NAVIGATION');
    if(changeAt==='focus')assert.deepEqual(calls,['render','close','focus'],'PF5_INTAKE_LATE_FOCUS_ZERO_FORM');
    if(changeAt==='form')assert.ok(!calls.includes('drawer'),'PF5_INTAKE_LATE_FORM_ZERO_PRESENTATION');
  }
});
