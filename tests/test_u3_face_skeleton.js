'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.U3_UI_ROOT || path.join(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'geometry-web/app.js'), 'utf8');
const plain = value => JSON.parse(JSON.stringify(value));
function load() {
  const a = app.indexOf('/* U3 face read model'), b = app.indexOf('async function feLoadGuides()', a);
  assert.ok(a >= 0 && b > a, 'U3_NATIVE_FACE_READ_MODEL_MISSING');
  const draws = [], context = vm.createContext({oc:{edit:null}, fe:{zoom:2,tool:'select',sel:null},
    ReferenceWorkspace:{escape:value=>String(value).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;')},
    SKELETON_ROLE_ZH:{primary:'主支',secondary:'副支',boundary:'邊界材'},
    el:(tag,attrs,parent)=>{const node={tag,attrs,parent};draws.push(node);return node;},
    Map, Set, JSON});
  vm.runInContext(app.slice(a,b),context); return {context,draws};
}
const host = (id=7,source=1) => ({id,derived:true,readModel:'complete',sourceBoundaryId:source,fillId:4,finishId:3,
  sourceVSign:-1,origin:[900,-300,80],u:[0,0,1],v:[0,-1,0],components:[],measureEdges:[],
  timbers:[{id:21,role:'primary',length:1900,A:27,B:33,rect:[100,-1900,127,0],sourceRect:[731,19,758,1919]}]});

test('U3_SOURCE_CONSUMES_NATIVE_PROJECTION_WITHOUT_FRAME_RECALCULATION',()=>{
  const {context}=load(), input=host();
  const view=context.faceSkeletonSnapshot([{id:1,boundary:1,origin:[1,2,3],u:[1,0,0],v:[0,0,1]},input],1);
  assert.deepEqual(plain(view.members.map(x=>x.rect)),[[731,19,758,1919]],'U3_SOURCE_RECT_IS_NATIVE_VALUE');
  assert.deepEqual(plain(view.members.map(x=>[x.id,x.host,x.fillId,x.finishId,x.sourceBoundaryId,x.length,x.A,x.B])),
    [[21,7,4,3,1,1900,27,33]],'U3_NATIVE_IDENTITY_AND_DIMENSIONS');
  assert.deepEqual(input.timbers[0].sourceRect,[731,19,758,1919],'U3_READ_MODEL_DOES_NOT_MUTATE_NATIVE');
});
test('U3_DERIVED_VIEW_SELECTS_TYPED_HOST_AND_UV',()=>{
  const {context}=load(), other=host(8,2), direct={id:7,boundary:1,timbers:[{id:99}]};
  const view=context.faceSkeletonSnapshot([direct,other,host()],1,7);
  assert.equal(view.host.id,7,'U3_DERIVED_HOST_TYPED_ID');
  assert.deepEqual(plain(view.members.map(x=>x.rect)),[[100,-1900,127,0]],'U3_DERIVED_RECT_IS_NATIVE_VALUE');
  assert.equal(context.faceSkeletonSnapshot([other],1,7).host,null,'U3_GONE_HOST_IS_NOT_OTHER_HOST');
  assert.deepEqual(plain(context.faceSkeletonSnapshot([],1).members),[],'U3_UNDO_REMOVES_OVERLAY');
});
test('U3_OVERLAY_DRAWS_PUBLISHED_RECT_AND_PRESERVES_LAYER_ORDER',()=>{
  const {context,draws}=load();context.fe.skeleton=context.faceSkeletonSnapshot([host(),host(8)],1);
  context.drawFaceSkeleton({name:'root'});
  const visuals=draws.filter(x=>x.attrs['data-face-skeleton-visual']!=null);
  assert.equal(visuals.length,2,'U3_ALL_HOST_MEMBERS_DRAWN');
  assert.deepEqual(plain(visuals.map(x=>[x.attrs.x,x.attrs.y,x.attrs.width,x.attrs.height])),
    [[731,19,27,1900],[731,19,27,1900]],'U3_DRAW_NATIVE_RECT_EXACT');
  const hits=draws.filter(x=>x.attrs['data-face-skeleton-timber']!=null);
  assert.equal(hits.length,2,'U3_EACH_NATIVE_MEMBER_HITTABLE');
  assert.ok(hits.every(x=>x.attrs['pointer-events']==='all'),'U3_SELECT_HIT_ENABLED');
  context.fe.tool='guide';draws.length=0;context.drawFaceSkeleton({name:'root'});
  assert.ok(draws.filter(x=>x.attrs['data-face-skeleton-timber']!=null).every(x=>x.attrs['pointer-events']==='none'),'U3_NONSELECT_DOES_NOT_STEAL_HIT');
});
test('U3_INSPECTOR_LENGTH_COMES_FROM_NATIVE_NOT_FOOTPRINT',()=>{
  const {context}=load();const member={...host().timbers[0],host:7,fillId:4,finishId:3,sourceBoundaryId:1,length:1777};
  const html=context.faceSkeletonDetailHTML(member);
  assert.match(html,/data-face-skeleton-length="1777">1777 mm</,'U3_INSPECTOR_NATIVE_LENGTH');
  assert.match(html,/data-face-skeleton-section="27x33">27 × 33 mm</,'U3_INSPECTOR_NATIVE_SECTION');
  assert.match(html,/data-face-skeleton-source="timber:21>placement:7>panel-fill:4>finish-surface:3>boundary:1"/,'U3_INSPECTOR_NATIVE_SOURCE_CHAIN');
  assert.doesNotMatch(html,/<input|data-fe-act="delete"|data-fe-act="edit"/,'U3_INSPECTOR_HAS_NO_EDIT_CONTROL');
});
test('U3_READONLY_OWNERSHIP_IS_EXPLICIT_AND_DOES_NOT_LEAK_TO_SOURCE',()=>{
  const {context}=load();context.oc.edit={bid:1,derivedHost:7,readonly:true};assert.equal(context.feReadonly(),true,'U3_DERIVED_READONLY_OWNER');
  context.oc.edit={bid:1};assert.equal(context.feReadonly(),false,'U3_SOURCE_REMAINS_EDITABLE');
});
test('U3_DERIVED_NATIVE_COMPONENTS_HOLES_AND_TYPED_EDGE_IDENTITY',()=>{
  const {context,draws}=load(), native=host();
  native.components=[{outline:[[0,0],[100,0],[100,80],[0,80]],holes:[[[20,20],[40,20],[40,40],[20,40]]]},
    {outline:[[200,0],[300,0],[300,80],[200,80]],holes:[]}];
  native.measureEdges=[{key:['e',0,0,1],component:0,hole:0,edge:1,start:[40,20],end:[40,40],length:20}];
  context.oc.edit={bid:1,derivedHost:7,readonly:true};context.fe.skeleton={host:native,members:[]};
  context.$=()=>({replaceChildren(){}});context.feUpdateBackgroundGrid=()=>{};context.feSyncOverlays=()=>{};
  context.drawDerivedFaceEditor();
  const paths=draws.filter(x=>x.attrs['data-derived-component']);
  assert.equal(paths.length,2,'U3_ALL_NATIVE_COMPONENTS_DRAWN');
  assert.equal(paths[0].attrs.d,'M0,0L100,0L100,80L0,80Z M20,20L40,20L40,40L20,40Z','U3_HOLE_NOT_REPLACED_BY_BBOX');
  assert.equal(paths[0].attrs['fill-rule'],'evenodd','U3_HOLE_IS_EMPTY');
  const edge=draws.find(x=>x.attrs['data-derived-edge']!=null);
  assert.equal(edge.attrs['data-derived-edge'],JSON.stringify(native.measureEdges[0].key),'U3_NATIVE_ARRAY_EDGE_KEY_ROUND_TRIP');
  assert.deepEqual(plain([edge.attrs.x1,edge.attrs.y1,edge.attrs.x2,edge.attrs.y2]),[40,20,40,40],'U3_NATIVE_EDGE_COORDINATES');
});
test('U3_EMPTY_NATIVE_HOST_HAS_NO_FAKE_RECTANGLE',()=>{
  const {context,draws}=load();context.oc.edit={bid:1,derivedHost:7,readonly:true};
  context.fe.skeleton={host:{...host(),components:[],timbers:[]},members:[]};
  context.$=()=>({replaceChildren(){}});context.feUpdateBackgroundGrid=()=>{};context.feSyncOverlays=()=>{};
  context.drawDerivedFaceEditor();
  assert.equal(draws.filter(x=>x.attrs['data-derived-component']||x.attrs['data-face-skeleton-timber']).length,0,'U3_EMPTY_HOST_NO_DRAWN_GEOMETRY');
  assert.ok(draws.some(x=>x.tag==='text'&&x.textContent==='空有效範圍'),'U3_EMPTY_HOST_EXPLICIT_MESSAGE');
});

// #527 P527-4: a successful reply whose host read model is incomplete or malformed
// is "unavailable", never an empty or partial "ready" view.
const edgeHost=()=>({...host(),components:[{outline:[[0,0],[80,0],[80,50],[0,50]],holes:[]}],
  measureEdges:[{key:[['e0',0,1]],component:0,hole:-1,edge:0,start:[0,0],end:[80,0],length:80},
    {key:[['e1',0,1]],component:0,hole:-1,edge:1,start:[80,0],end:[80,50],length:50},
    {key:[['e2',0,1]],component:0,hole:-1,edge:2,start:[80,50],end:[0,50],length:80},
    {key:[['e3',0,1]],component:0,hole:-1,edge:3,start:[0,50],end:[0,0],length:50}]});
test('U3_MALFORMED_SUCCESS_IS_UNAVAILABLE_NOT_EMPTY',()=>{
  const {context}=load();
  assert.equal(context.faceSkeletonSnapshot([edgeHost()],1,7).status,'ready','U3_WELL_FORMED_HOST_IS_READY');
  const broken={
    declaredUnverifiable:h=>{h.readModel='unverifiable';h.readError='edge-key';},
    missingTimbers:h=>{delete h.timbers;},
    missingComponents:h=>{delete h.components;},
    missingEdges:h=>{delete h.measureEdges;},
    nullKey:h=>{h.measureEdges[1].key=null;},
    duplicateKey:h=>{h.measureEdges[1].key=h.measureEdges[0].key;},
    undeclared:h=>{delete h.readModel;},
    fractionalRect:h=>{h.timbers[0].rect=[100.5,-1900,127,0];},
    duplicateTimber:h=>{h.timbers.push({...h.timbers[0]});},
    missingSourceChain:h=>{h.finishId=null;},
  };
  for(const [name,breakIt] of Object.entries(broken)){
    for(const hostId of [7,null]){
      const input=edgeHost();breakIt(input);
      const view=context.faceSkeletonSnapshot([input],1,hostId);
      assert.equal(view.status,'unavailable','U3_MALFORMED_SUCCESS_UNAVAILABLE:'+name+':'+hostId);
      assert.equal(view.host,null,'U3_MALFORMED_SUCCESS_NO_HOST:'+name+':'+hostId);
      assert.deepEqual(plain(view.members),[],'U3_MALFORMED_SUCCESS_NO_MEMBERS:'+name+':'+hostId);
    }
  }
  context.fe.skeleton={status:'unavailable',host:null,members:[]};
  assert.notEqual(context.faceSkeletonReadMessage(),'空有效範圍','U3_UNAVAILABLE_IS_NOT_EMPTY_DOMAIN');
});
