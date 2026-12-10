'use strict';
// Execute production reference metadata and context-menu adapters. DOM/PDF are VM fakes.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const P=require('../geometry-web/project-store.js');
const root=process.env.GEOMETRY_U3_REFERENCE_ROOT || path.resolve(__dirname,'..');
const readonlyText=/唯讀|僅供查看/;
const deferred=()=>{let resolve;const promise=new Promise(done=>{resolve=done;});return {promise,resolve};};
const loops=[{verts:[[0,0],[1000,0],[1000,800],[0,800]],fixity:[0,0,0,0]}];
function focus(f,readonly=true) {
  f.env.oc.focus={t:'face',id:1,...(readonly?{derivedHost:9}:{})};
  f.env.oc.edit={bid:1,...(readonly?{readonly:true,derivedHost:9}:{})};
  f.env.oc.bmap[1]=structuredClone(loops);
}
function state(f) {
  const c=f.w.context();
  return JSON.stringify({groups:[...c.groups].map(([id,g])=>[id,{activePageId:g.activePageId,pages:g.pages.map(({src,...p})=>p)}]),
    sources:[...c.sources].map(([id,s])=>[id,s.meta]),reviews:[...c.reconstructionReviews],projections:[...c.faceProjections],
    ids:[...f.w.history.frame.ids],dirty:c.dirty,revision:f.w.getProjectState().revision,
    undo:f.w.history.undo.length,redo:f.w.history.redo.length});
}
function nextPage(f) {return {...structuredClone(f.w.active(1)),id:'u3-page',page:2};}

test('U3_REFERENCE_PICKER_READONLY: derived workspace cannot import or open an editable source dialog',async()=>{
  const f=await fixture();focus(f);let picked=0;f.element('referenceFile').click=()=>picked++;
  const before=state(f);
  assert.throws(()=>f.w.chooseFile(1),readonlyText);
  await assert.rejects(f.w.openSource(f.source,1),readonlyText);
  assert.equal(picked,0);assert.notEqual(f.element('referenceDialog').open,true);
  assert.equal(state(f),before);
});

test('U3_REFERENCE_METADATA_READONLY: reference changes refuse before source metadata, history or identity writes',async()=>{
  const mutations=[
    f=>f.w.addPage(1,nextPage(f)),
    f=>f.w.remove(1),
    f=>f.w.calibrated(1,[[0,0],[10,0]],100),
    f=>f.w.changed(1,true),
    f=>f.w.group(2,true),
    f=>f.w.markReconstructionReviewed(1),
    f=>f.w.setFaceProjection(1,0,null),
    f=>f.w.adoptLegacy(1,{src:'data:image/png;base64,legacy',imgW:100,imgH:80,mmPerPx:10,x:0,y:0,rot:0,opacity:.5,locked:false})
  ];
  for(const mutate of mutations) {
    const f=await fixture();f.w.active(1).calibration={points:[[0,0],[10,0]],distanceMm:100,inputValue:100,inputUnit:'mm'};
    focus(f);const before=state(f);
    assert.throws(()=>mutate(f),readonlyText);assert.equal(state(f),before);
  }
  const f=await fixture();focus(f);const before=state(f);
  await assert.rejects(f.w.selectPage(1,'page-2'),readonlyText);assert.equal(state(f),before);
});

test('U3_REFERENCE_STALE_RECORD_HANDLERS: detached source-record buttons cannot write through the shared source id',async()=>{
  const f=await fixture();focus(f,false);const callbacks=new Map();
  const values={refRecordValue:'123',refRecordLabel:'fixture',refRecordUnit:'mm',refRecordLocation:'room',refRecordDatum:''};
  const remove={dataset:{refRemoveRecord:'old'},addEventListener:(_,fn)=>callbacks.set('remove',fn)};
  const pane={querySelector:selector=>selector==='#refRecordAdd'?{addEventListener:(_,fn)=>callbacks.set('add',fn)}:
    Object.hasOwn(values,selector.slice(1))?{value:values[selector.slice(1)]}:null,
    querySelectorAll:()=>[remove]};
  f.w.active(1).records=[{id:'old',label:'before',value:100,unit:'mm',location:'room',datum:''}];
  f.w.bindPane(pane,1);focus(f);const before=state(f);
  await callbacks.get('add')();await callbacks.get('remove')();
  assert.equal(state(f),before);assert.ok(f.statuses.filter(message=>readonlyText.test(message)).length>=2);
});

test('U3_REFERENCE_LATE_PAGE: a render started on the source cannot switch its active page after entering derived read-only',async()=>{
  const f=await fixture(),gate=deferred();focus(f,false);f.pageGates.set(2,gate);
  const selecting=f.w.selectPage(1,'page-2');focus(f);const before=state(f);
  gate.resolve();await assert.rejects(selecting,readonlyText);
  assert.equal(f.w.group(1).activePageId,'page-1');assert.equal(state(f),before);
});

test('U3_REFERENCE_STALE_IMPORT_APPLY: an already-open source dialog cannot add a page after derived entry',async()=>{
  const f=await fixture();focus(f,false);f.w.init();
  f.env.feSetTool=()=>{};f.env.fiShowTab=()=>{};f.env.loopsBBox=()=>[0,0,1000,800];
  await f.w.openSource(f.source,1);assert.equal(f.element('refApply').disabled,false);
  focus(f);const before=state(f);await f.element('refApply').onclick();
  assert.equal(state(f),before);assert.ok(f.statuses.some(message=>readonlyText.test(message)));
});

test('U3_REFERENCE_HISTORY_SAVE_CONTROL: derived inspection retains source reads, local UndoRedo and complete project saving',async()=>{
  const f=await fixture();focus(f,false);
  f.w.active(1).calibration={points:[[0,0],[10,0]],distanceMm:100,inputValue:100,inputUnit:'mm'};
  f.w.markReconstructionReviewed(1);assert.equal(f.w.reconstructionState(1),'confirmed');
  focus(f);assert.equal(f.w.active(1).id,'page-1');assert.doesNotThrow(()=>f.w.assertEditable());
  assert.equal(f.w.tryLocalHistory('line undo').ok,true);assert.equal(f.w.reconstructionState(1),'unreviewed');
  assert.equal(f.w.tryLocalHistory('line redo').ok,true);assert.equal(f.w.reconstructionState(1),'confirmed');
  f.writeGate.resolve();await f.w.save();assert.equal(f.writes.length,1);assert.equal(f.closes,1);
  const saved=await P.unpack(f.writes[0],require('../geometry-web/vendor/fflate/umd/index.js'));
  assert.equal(saved.manifest.faces[0].pages.length,3);assert.match(saved.scene,/boundary 1 outline/);
});

function canvasFixture({derived=true}={}) {
  let adapter;const opens=[],object={id:9,kind:'placement',derived};
  const node=()=>({hidden:false,classList:{contains:()=>false},addEventListener(){},append(){},contains:()=>false});
  const nodes=new Map(['canvasCtxMenu','canvasViewport','canvasOfflineView'].map(id=>[id,node()]));
  const shell={create:value=>{adapter=value;return {hide(){},open(){},isOpen:false};}};
  const context={},frame={ids:new Map()},oc={on:true,focus:null,tool:'select',drawTool:null,busy:false,selection:[],sel:null};
  const sandbox={console,oc,view3:false,ocObjectOpening:false,connection:{phase:'ready',session:'s'},ContextMenuShell:shell,
    window:{ContextMenuShell:shell,addEventListener(){}},
    document:{getElementById:id=>nodes.get(id),body:{append(){}},addEventListener(){}},
    ReferenceWorkspace:{assertEditable(){},assertAssemblyIdle(){},escape:String,context:()=>context,
      history:{frame,undo:[],redo:[]},getProjectState:()=>({id:'p',contextToken:'t',revision:1}),getEvidenceState:()=>({nativeRevision:1})},
    ocFind:()=>object,placementKindName:()=>derived?'派生承載面':'自帶矩形面',connectionCanvasView:()=>false,
    openCanvasObject:async(kind,id)=>opens.push([kind,id]),icon:()=>'',innerWidth:1400};
  vm.runInNewContext(fs.readFileSync(path.join(root,'geometry-web/canvas-context-menu.js'),'utf8'),sandbox);
  return {adapter,oc,connection:sandbox.connection,opens};
}

test('U3_CANVAS_DERIVED_ENTRY: context menu opens the same read-only placement route as the card',async()=>{
  const f=canvasFixture(),target={kind:'placement',id:9},entry=f.adapter.model(target).tiles.find(item=>item.act==='open');
  assert.equal(entry.reason,'');assert.equal(entry.level,'nav');assert.match(entry.label,/唯讀/);
  await f.adapter.execute(entry,null,{target});assert.deepEqual(f.opens,[['placement',9]]);
});

test('U3_CANVAS_DERIVED_GATES: navigation still blocks busy/disconnected states and ordinary placements',()=>{
  const target={kind:'placement',id:9};
  const ordinary=canvasFixture({derived:false});assert.match(ordinary.adapter.model(target).tiles[0].reason,/沒有可直接編輯的邊界/);
  const f=canvasFixture();f.oc.busy=true;assert.notEqual(f.adapter.model(target).tiles[0].reason,'');
  f.oc.busy=false;f.connection.phase='error';assert.notEqual(f.adapter.model(target).tiles[0].reason,'');
  f.connection.phase='ready';f.oc.drawTool='rect';assert.notEqual(f.adapter.model(target).tiles[0].reason,'');
});
