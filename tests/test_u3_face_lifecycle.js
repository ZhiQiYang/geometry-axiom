'use strict';
// Exercise the actual face read loader and refresh/recovery entry points. Native
// replies are controlled only to expose unavailable data and ownership races.
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.U3_UI_ROOT || process.env.GEOMETRY_U3_UI_ROOT || path.join(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'geometry-web/app.js'), 'utf8');
const plain = value => JSON.parse(JSON.stringify(value));
const nativeHost = (id=7) => ({id,derived:true,readModel:'complete',sourceBoundaryId:1,fillId:4,finishId:3,
  components:[{outline:[[0,0],[80,0],[80,50],[0,50]],holes:[]}],
  measureEdges:[{key:[['e0',0,1]],component:0,hole:-1,edge:0,start:[0,0],end:[80,0],length:80},
    {key:[['e1',0,1]],component:0,hole:-1,edge:1,start:[80,0],end:[80,50],length:50},
    {key:[['e2',0,1]],component:0,hole:-1,edge:2,start:[80,50],end:[0,50],length:80},
    {key:[['e3',0,1]],component:0,hole:-1,edge:3,start:[0,50],end:[0,0],length:50}],
  timbers:[{id:21,role:'primary',length:1900,A:27,B:33,rect:[100,-1900,127,0],sourceRect:[731,19,758,1919]}]});
function section(start,end) {
  const a=app.indexOf(start), b=app.indexOf(end,a);
  assert.ok(a>=0 && b>a,'U3_LIFECYCLE_NATIVE_READ_MODEL_AVAILABLE');
  return app.slice(a,b);
}
function deferred() {
  let resolve; const promise=new Promise(done=>{resolve=done;});
  return {promise,resolve};
}
function fixture({readonly=true,read=async()=>({ok:true,surfaces:[nativeHost()]})}={}) {
  const reads=[], effects=[], draws=[], contextKey={id:'project'}, frame={};
  const oc={on:true,edit:{bid:1,contextId:'project',...(readonly?{readonly:true,derivedHost:7}:{})},
    focus:{t:'face',id:1},bmap:{1:[{verts:[[0,0],[80,0],[80,50],[0,50]]}]}};
  const oldHost=nativeHost();
  const fe={guidesLoadSeq:0,zoom:2,tool:'select',sel:{kind:'skeleton',id:21},timberSelection:new Set([21]),
    skeleton:{status:'ready',host:oldHost,members:[{...oldHost.timbers[0],host:7}]}};
  const connection={phase:'ready',session:'session',recovering:false};
  const ReferenceWorkspace={context:()=>contextKey,history:{frame},escape:String,
    recoverLoad:async()=>true,restoreSession:async()=>{},recoverExclusivePreview:async()=>{},sync(){effects.push('sync');}};
  const sandbox={console,oc,fe,connection,ReferenceWorkspace,window:{},Map,Set,JSON,
    GridRuleLines:{clear(){}},ReferenceVisibility:{prune(){}},
    feSid:()=>null, // There is no ordinary placement for this D3 source boundary.
    api:async command=>{reads.push(command);if(command==='surfaces')return read();
      if(command==='boundary 1')return {ok:true,loops:oc.bmap[1]};
      assert.fail('U3_LIFECYCLE_UNEXPECTED_NATIVE_REQUEST: '+command);},
    apiRequest:async command=>assert.fail('U3_LIFECYCLE_UNEXPECTED_WRITE_OR_REQUEST: '+command),
    returnDerivedSource:async()=>{effects.push('return-source');oc.edit={bid:1,contextId:'project'};},
    drawFaceEditor:()=>effects.push('draw-face'),renderFaceLayers:()=>effects.push('layers'),
    renderFaceInspector:()=>effects.push('inspector'),feAfterShapeChange:()=>effects.push('shape-change'),
    presentationCurrent:()=>{const edit=oc.edit,focus=oc.focus,history=ReferenceWorkspace.history.frame,session=connection.session;
      return ()=>oc.edit===edit&&oc.focus===focus&&ReferenceWorkspace.history.frame===history&&connection.session===session;},
    $:()=>({replaceChildren(){}}),el:(tag,attrs,parent)=>{const node={tag,attrs,parent};draws.push(node);return node;},
    feUpdateBackgroundGrid(){},feSyncOverlays(){},SKELETON_ROLE_ZH:{primary:'主支'},
    recoverApiResults:async()=>{},renderObjects:async()=>true,refreshSurfaces:async()=>{},
    showConnectionState(){},drawObjects(){},render:async()=>{},resetSceneFocus:()=>effects.push('reset-focus'),
    connectionFailed:message=>{connection.phase='error';effects.push('connection-failed:'+message);}};
  const context=vm.createContext(sandbox);
  vm.runInContext(section('/* U3 face read model','/* GEO-191:角材 A0'),context,{filename:'app.js:U3-face-read'});
  vm.runInContext(section('async function feAfterChange(','// Pin the presentation before guide preparation'),context,{filename:'app.js:feAfterChange'});
  vm.runInContext(section('async function recoverConnection()','$("connectionRetry")'),context,{filename:'app.js:recoverConnection'});
  return {context,oc,fe,connection,ReferenceWorkspace,reads,effects,draws};
}

test('U3_LIFECYCLE_SOURCE_WITHOUT_PLACEMENT: native skeleton remains visible on an unplaced source boundary',async()=>{
  const f=fixture({readonly:false});await f.context.feLoadGuides();
  assert.deepEqual(f.reads,['surfaces'],'U3_SOURCE_READ_DOES_NOT_REQUIRE_ORDINARY_PLACEMENT');
  assert.deepEqual(plain(f.fe.skeleton.members.map(m=>[m.id,m.host,m.length,m.A,m.B,m.rect])),
    [[21,7,1900,27,33,[731,19,758,1919]]],'U3_SOURCE_NATIVE_PROJECTION_WITHOUT_PLACEMENT');
  f.context.drawFaceSkeleton({});
  assert.equal(f.draws.filter(n=>n.attrs['data-face-skeleton-timber']!=null).length,1,'U3_SOURCE_UNPLACED_OVERLAY_DRAWN');
});

for(const replacement of ['navigation','history']) test('U3_LIFECYCLE_STALE_'+replacement.toUpperCase()+': late native replies cannot publish into a replacement owner',async()=>{
  for(const response of [{ok:true,surfaces:[nativeHost()]},{ok:false,error:'native temporarily unavailable'}]) {
    const delay=deferred(),f=fixture({read:()=>delay.promise});
    const pending=f.context.feLoadGuides();
    if(replacement==='navigation'){f.oc.edit={bid:2,contextId:'project'};f.oc.focus={t:'face',id:2};}
    else f.ReferenceWorkspace.history.frame={};
    // A replacement view has already published this distinct read result; an old
    // request must neither replace it nor mark it unavailable. No reload-sequence
    // bump is supplied, so navigation/history ownership must itself be checked.
    const published=f.fe.skeleton={status:'ready',host:null,members:[{id:99,rect:[2,3,4,5]}]};
    delay.resolve(response);await pending;
    assert.equal(f.fe.skeleton,published,'U3_STALE_'+replacement.toUpperCase()+'_DOES_NOT_PUBLISH');
    assert.deepEqual(f.reads,['surfaces'],'U3_STALE_OWNER_DOES_NOT_CONTINUE_NATIVE_READS');
    assert.deepEqual(f.effects,[],'U3_STALE_OWNER_DOES_NOT_NAVIGATE');
  }
});

test('U3_LIFECYCLE_LOADING: a pending read clears old geometry without declaring an empty native domain',async()=>{
  const delay=deferred(),f=fixture({read:()=>delay.promise});
  const pending=f.context.feLoadGuides();
  const during=plain(f.fe.skeleton);
  f.context.drawDerivedFaceEditor();
  const labels=f.draws.filter(n=>n.tag==='text').map(n=>n.textContent);
  delay.resolve({ok:true,surfaces:[nativeHost()]});await pending;
  assert.equal(during.host,null,'U3_LOADING_DROPS_OLD_HOST');
  assert.deepEqual(during.members,[],'U3_LOADING_DROPS_OLD_MEMBERS');
  assert.equal(during.status,'loading','U3_LOADING_STATUS_IS_EXPLICIT');
  assert.ok(!labels.includes('空有效範圍'),'U3_LOADING_IS_NOT_EMPTY_DOMAIN');
});

test('U3_LIFECYCLE_UNAVAILABLE: a failed native read clears stale geometry and keeps the host read-only',async()=>{
  const f=fixture({read:async()=>({ok:false,error:'native temporarily unavailable'})}),edit=f.oc.edit;
  await f.context.feLoadGuides();
  assert.equal(f.fe.skeleton.host,null,'U3_FAILED_READ_DROPS_OLD_HOST');
  assert.deepEqual(plain(f.fe.skeleton.members),[],'U3_FAILED_READ_DROPS_OLD_MEMBERS');
  assert.equal(f.fe.skeleton.status,'unavailable','U3_FAILED_READ_STATUS_UNAVAILABLE');
  assert.equal(f.oc.edit,edit,'U3_FAILED_READ_KEEPS_DERIVED_OWNER');
  assert.equal(f.context.feReadonly(),true,'U3_FAILED_READ_KEEPS_READONLY');
  assert.deepEqual(f.effects,[],'U3_FAILED_READ_DOES_NOT_NAVIGATE');
  f.context.drawDerivedFaceEditor();
  assert.ok(!f.draws.some(n=>n.tag==='text'&&n.textContent==='空有效範圍'),'U3_UNAVAILABLE_IS_NOT_EMPTY_DOMAIN');
});

test('U3_LIFECYCLE_REFRESH_UNAVAILABLE: history refresh must not interpret failed reads as host deletion',async()=>{
  const f=fixture({read:async()=>({ok:false,error:'native temporarily unavailable'})}),edit=f.oc.edit;
  await f.context.feAfterChange();
  assert.equal(f.effects.filter(x=>x==='return-source').length,0,'U3_UNAVAILABLE_HOST_DOES_NOT_NAVIGATE');
  assert.equal(f.oc.edit,edit,'U3_REFRESH_FAILURE_KEEPS_DERIVED_OWNER');
  assert.equal(f.context.feReadonly(),true,'U3_REFRESH_FAILURE_KEEPS_READONLY');
  assert.equal(f.fe.skeleton.status,'unavailable','U3_REFRESH_FAILURE_IS_UNAVAILABLE');
  assert.deepEqual(f.reads,['boundary 1','surfaces'],'U3_REFRESH_FAILURE_ONLY_READS');
});

test('U3_LIFECYCLE_REFRESH_GONE: successful absence returns to the source through the real refresh path',async()=>{
  const f=fixture({read:async()=>({ok:true,surfaces:[]})});
  await f.context.feAfterChange();
  assert.equal(f.effects.filter(x=>x==='return-source').length,1,'U3_CONFIRMED_GONE_HOST_RETURNS_TO_SOURCE');
  assert.equal(f.fe.skeleton.status,'ready','U3_SUCCESSFUL_ABSENCE_IS_READY');
  assert.equal(f.oc.edit.bid,1,'U3_GONE_HOST_PRESERVES_SOURCE_ID');
  assert.equal(f.context.feReadonly(),false,'U3_GONE_HOST_RETURNS_TO_EDITABLE_SOURCE');
});

test('U3_LIFECYCLE_EMPTY_HOST: a present native host with zero components is not a deleted host',async()=>{
  const host={...nativeHost(),components:[],measureEdges:[],timbers:[]},f=fixture({read:async()=>({ok:true,surfaces:[host]})});
  await f.context.feAfterChange();
  assert.equal(f.effects.filter(x=>x==='return-source').length,0,'U3_EMPTY_HOST_REMAINS_OPEN');
  assert.equal(f.fe.skeleton.host.id,7,'U3_EMPTY_HOST_TYPED_ID_REMAINS');
  assert.equal(f.fe.skeleton.status,'ready','U3_EMPTY_NATIVE_DOMAIN_IS_READY');
  assert.equal(f.context.feReadonly(),true,'U3_EMPTY_HOST_REMAINS_READONLY');
  f.context.drawDerivedFaceEditor();
  assert.ok(f.draws.some(n=>n.tag==='text'&&n.textContent==='空有效範圍'),'U3_EMPTY_HOST_EXPLICIT_NATIVE_EMPTY_MESSAGE');
});

test('U3_LIFECYCLE_RECOVERY_GONE: reconnect also returns a successfully removed host to its source',async()=>{
  const f=fixture({read:async()=>({ok:true,surfaces:[]})});
  await f.context.recoverConnection();
  assert.equal(f.connection.phase,'ready','U3_RECOVERY_HARNESS_COMPLETES');
  assert.equal(f.effects.filter(x=>x==='return-source').length,1,'U3_RECOVERY_GONE_HOST_RETURNS_TO_SOURCE');
  assert.equal(f.oc.edit.bid,1,'U3_RECOVERY_GONE_PRESERVES_SOURCE');
  assert.equal(f.context.feReadonly(),false,'U3_RECOVERY_GONE_RETURNS_TO_EDITABLE_SOURCE');
});

test('U3_LIFECYCLE_RECOVERY_UNAVAILABLE: reconnect cannot infer deletion from an unavailable read',async()=>{
  const f=fixture({read:async()=>({ok:false,error:'native temporarily unavailable'})}),edit=f.oc.edit;
  await f.context.recoverConnection();
  assert.equal(f.effects.filter(x=>x==='return-source').length,0,'U3_RECOVERY_UNAVAILABLE_DOES_NOT_NAVIGATE');
  assert.equal(f.oc.edit,edit,'U3_RECOVERY_FAILURE_KEEPS_DERIVED_OWNER');
  assert.equal(f.context.feReadonly(),true,'U3_RECOVERY_FAILURE_KEEPS_READONLY');
  assert.equal(f.fe.skeleton.status,'unavailable','U3_RECOVERY_FAILURE_IS_UNAVAILABLE');
});
