'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.H3_UI_ROOT || path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'geometry-web/app.js'), 'utf8');
const plain = x => JSON.parse(JSON.stringify(x));
function span(first, last) {
  const a = source.indexOf(first), b = source.indexOf(last, a + first.length);
  assert.ok(a >= 0 && b > a, 'H3_SHIPPING_CODE_PRESENT:' + first);
  return source.slice(a, b);
}
function harness() {
  const listeners = new Map(), writes = [], notices = [], nodes = new Map();
  const listen = surface => (event, fn) => listeners.set(surface + ':' + event, fn);
  const node = id => {
    if (!nodes.has(id)) nodes.set(id, {hidden:true, dataset:{}, replaceChildren(){}, classList:{contains:()=>false},
      addEventListener:listen(id), querySelector:()=>null});
    return nodes.get(id);
  };
  const ctx = vm.createContext({Map, Set, JSON, Math, Number, performance:{now:()=>100},
    oc:{on:true,focus:null,selection:[],sel:null,skeleton:null,skeletonPick:null,skeletonListOpen:new Map(),
      tool:'select',busy:false,drawTool:null,spacePan:false}, fe:{}, view3:false,
    ocCardClick:null,ocConsumedClick:null,ocObjectOpening:false,pendingSlot:null,
    ReferenceWorkspace:{escape:String,context:()=>({id:'project-A'})},
    $:node, document:{addEventListener:listen('document'),querySelector:()=>null,body:{classList:{contains:()=>false}}},
    window:{addEventListener:listen('window')},
    ocv:{addEventListener:listen('viewport'),setPointerCapture(){},hasPointerCapture:()=>false,
      getBoundingClientRect:()=>({left:0,top:0,right:500,bottom:500})},
    toast:text=>notices.push(text),deleteObject:async(kind,id)=>writes.push([kind,id]),
    drawObjects(){},renderInspector(){},canvasCardClickEligible:()=>true,
    ocToCanvas:e=>({x:e.clientX,y:e.clientY}),finishCanvasMarquee:()=>false,
    selectObject(kind,id){ctx.oc.skeletonPick=null;ctx.oc.sel={kind,id};ctx.oc.selection=[ctx.oc.sel];},
    hoverPickScheduler:{cancel(){}},clearCanvasSelections(){ctx.oc.selection=[];ctx.oc.sel=null;},
    GridEditor:{clear(){}},ReferenceVisibility:{clear(){}},closePanels(){},fiShowTab(){},
    PolyDraft:{createState:()=>({})},feSyncDraftMirror(){}});
  if(source.includes('function faceDerivedHostVerified('))
    vm.runInContext(span('function faceDerivedEdgeKey(', 'async function feReturnIfDerivedGone(') +
      span('function faceDerivedHostVerified(', 'function faceSkeletonSnapshot('),ctx);
  vm.runInContext(span('function emptyConfirmedSkeleton', 'function faceCard(') +
    span('function feTimberRect', '\n}\n') + '\n}\n' +
    span('function ocPointerDown(', 'function ocPointerMove(') +
    span('async function ocPointerUp(', 'function drawRectPreview(') +
    span('window.addEventListener("keydown", async e => {', 'window.addEventListener("keyup",') +
    span('function resetSceneFocus()', 'async function loadScene('), ctx);
  return {ctx,listeners,writes,notices};
}
const member = id => ({id,role:'primary',length:1777,A:27,B:33,rect:[10,-1800,37,-23],sourceRect:[710,23,737,1800]});
const host = (id=7,bid=1) => ({id,derived:true,sourceBoundaryId:bid,fillId:id+10,finishId:id+20,
  sourceVSign:-1,readModel:'complete',components:[],measureEdges:[],timbers:[member(id+100)]});
const refs = h => h.timbers.map(t=>({id:t.id,role:t.role,geometry:{surface:h.id,u:10,v:-1800,dir:'+v',side:'+n',length:999,A:99,B:88}}));
function select(ctx,id=1){ctx.oc.sel={kind:'boundary',id};ctx.oc.selection=[ctx.oc.sel];}
function toggle(listeners,id,open){listeners.get('document:toggle')({target:{open,matches:()=>true,
  querySelector:()=>({dataset:{skeletonList:'boundary:'+id}})}});}

test('H3_CARD_AND_FACE_USE_THE_SAME_NATIVE_RECTANGLES',()=>{
  const {ctx}=harness(),h=host();
  const views=ctx.buildConfirmedSkeleton([h],refs(h));
  assert.deepEqual(plain(views.cards.get('boundary:1')),[{id:107,rect:[710,23,737,1800]}],'H3_CARD_NATIVE_SOURCE_RECT');
  assert.deepEqual(plain(views.cards.get('placement:7')),[{id:107,rect:[10,-1800,37,-23]}],'H3_CARD_NATIVE_HOST_RECT');
  assert.deepEqual(plain([views.timbers.get(107).length,views.timbers.get(107).A,views.timbers.get(107).B]),
    [1777,27,33],'H3_CARD_NATIVE_DIMENSIONS_OVERRIDE_OLD_REFERENCE_SHAPE');
  h.timbers[0].sourceRect=[17,90,44,1867];
  assert.deepEqual(plain(ctx.buildConfirmedSkeleton([h],refs(h)).cards.get('boundary:1')[0].rect),
    [17,90,44,1867],'H3_NATIVE_REPLY_CHANGE_MOVES_CARD');
});
test('H3_DECLARED_UNVERIFIABLE_HOST_NEVER_FALLS_BACK_TO_GUESSED_GEOMETRY',()=>{
  const {ctx}=harness(),h=host();
  for(const change of [x=>{x.readModel='unverifiable';},x=>{delete x.timbers;},x=>{x.timbers[0].sourceRect[1]=1.25;}]){
    const broken=structuredClone(h);change(broken);
    assert.equal(ctx.buildConfirmedSkeleton([broken],refs(h)).timbers.size,0,'H3_CARD_BAD_NATIVE_MODEL_OMITTED');
  }
});
test('H3_CARD_AND_FACE_REJECT_THE_SAME_INCOMPLETE_NATIVE_HOST',()=>{
  const {ctx}=harness();
  for(const mutate of [
    h=>{delete h.components;},h=>{delete h.measureEdges;},
    h=>{h.timbers[0].length=0;},h=>{h.timbers[0].A=-1;},
    h=>{h.timbers[0].rect=[5,10,5,90];},h=>{h.timbers[0].sourceRect=[5,90,30,10];}
  ]){
    const h=host();mutate(h);
    assert.equal(ctx.buildConfirmedSkeleton([h],refs(h)).timbers.size,0,'H3_CARD_COMPLETE_NATIVE_CONTRACT');
    assert.equal(ctx.faceDerivedHostVerified(h),false,'H3_FACE_COMPLETE_NATIVE_CONTRACT');
  }
  const polygon=[[0,0],[80,0],[80,50],[0,50]];
  const complete={...host(),components:[{outline:polygon,holes:[]}],measureEdges:polygon.map((p,i)=>({
    key:[['e'+i,0,1]],component:0,hole:-1,edge:i,start:p,end:polygon[(i+1)%4],length:i%2===0?80:50}))};
  assert.equal(ctx.faceDerivedHostVerified(complete),true,'H3_COMPLETE_EDGE_SET_ACCEPTED');
  for(const mutate of [
    h=>{h.measureEdges.pop();},h=>{h.measureEdges[1].edge=0;},
    h=>{h.measureEdges[1]={...h.measureEdges[0],key:[["e1",0,1]]};},
    h=>{h.measureEdges[0].component=1;},h=>{h.measureEdges[0].hole=0;},
    h=>{h.measureEdges[0].edge=4;},h=>{h.measureEdges[0].length=-80;},
    h=>{h.measureEdges[0].start=[1,0];},h=>{h.measureEdges[0].end=[81,0];},
    h=>{h.measureEdges[0].key=[];},h=>{h.measureEdges[0].key='e0';},
    h=>{h.measureEdges[0].key=[['e0',1,1]];}
  ]){
    const h=structuredClone(complete);mutate(h);
    assert.equal(ctx.buildConfirmedSkeleton([h],refs(h)).timbers.size,0,'H3_CARD_COMPLETE_EDGE_SET');
    assert.equal(ctx.faceDerivedHostVerified(h),false,'H3_FACE_COMPLETE_EDGE_SET');
  }
});
test('H3_DETAILS_OPEN_STATE_BELONGS_TO_EACH_CARD_AND_CLEARS_ON_NEW_SCENE',()=>{
  const {ctx,listeners}=harness(),a=host(),b=host(8,2);
  ctx.oc.skeleton=ctx.buildConfirmedSkeleton([a,b],[...refs(a),...refs(b)]);
  select(ctx);toggle(listeners,1,true);
  assert.equal(ctx.skeletonTechnicalOpen(ctx.oc.sel),' open','H3_CARD_A_KEEPS_OPEN');
  select(ctx,2);
  assert.equal(ctx.skeletonTechnicalOpen(ctx.oc.sel),'','H3_CARD_B_DOES_NOT_INHERIT_A_OPEN');
  toggle(listeners,2,true);toggle(listeners,1,false);
  assert.equal(ctx.skeletonTechnicalOpen(ctx.oc.sel),' open','H3_STALE_TOGGLE_A_DOES_NOT_CLOSE_B');
  select(ctx,1);
  assert.equal(ctx.skeletonTechnicalOpen(ctx.oc.sel),'','H3_CARD_A_REMEMBERS_ITS_OWN_CLOSE');
  ctx.resetSceneFocus();select(ctx,2);
  assert.equal(ctx.skeletonTechnicalOpen(ctx.oc.sel),'','H3_NEW_SCENE_DOES_NOT_REUSE_SAME_ID_DISCLOSURE');
});
test('H3_POINTERDOWN_UP_AND_WINDOW_DELETE_USE_SHIPPING_EVENT_WIRING',async()=>{
  const {ctx,listeners,writes,notices}=harness(),h=host();
  ctx.oc.skeleton=ctx.buildConfirmedSkeleton([h],refs(h));
  const card={dataset:{kind:'boundary',id:'1'}},hit={dataset:{skeletonTimber:'107'}};
  const target={tagName:'rect',closest:selector=>selector==='.ocard'?card:selector==='[data-skeleton-timber]'?hit:null};
  const event={button:0,clientX:20,clientY:40,pointerId:3,pointerType:'mouse',target,preventDefault(){}};
  listeners.get('viewport:pointerdown')(event);
  assert.equal(ctx.oc.card?.skeleton,'107','H3_POINTERDOWN_RECORDS_TIMBER_HIT');
  await listeners.get('viewport:pointerup')(event);
  assert.equal(ctx.oc.skeletonPick?.timber,107,'H3_POINTERUP_SELECTS_HIT_MEMBER');
  let prevented=0;
  for(const key of ['Delete','Backspace'])await listeners.get('window:keydown')({...event,key,preventDefault(){prevented++;}});
  assert.deepEqual(writes,[],'H3_DELETE_EVENT_ZERO_WRITE');
  assert.equal(prevented,2,'H3_DELETE_EVENT_PREVENTS_DEFAULT');
  assert.equal(notices.length,2,'H3_DELETE_EVENT_EXPLAINS_READONLY');
});

test('H3_DRAFT_GATE_REFUSAL_CANNOT_REPLACE_SKELETON_PICK',()=>{
  const {ctx}=harness(), presentation=[], questions=[];
  const before={kind:'boundary',id:1,timber:107};
  ctx.oc.sel={kind:'boundary',id:1};ctx.oc.selection=[ctx.oc.sel];
  ctx.oc.skeletonPick=before;ctx.oc.navigationSequence=43;
  ctx.window.DraftGate={ask:options=>{questions.push(plain(options));return false;}};
  ctx.drawObjects=()=>presentation.push('draw');
  ctx.renderInspector=()=>presentation.push('inspector');
  // Both selection functions are the shipping functions. The user's draft
  // decision is the sole boundary double; it returns the real refusal value.
  vm.runInContext(span('function ocSetSelection(', 'function feSetTimberSelection('),ctx);
  ctx.ocCardClickSelect({kind:'boundary',id:1,additive:false,skeleton:'108'});
  assert.equal(ctx.oc.skeletonPick,before,'H3_DRAFT_REFUSAL_PRESERVES_PICK');
  assert.deepEqual(presentation,[],'H3_DRAFT_REFUSAL_ZERO_PRESENTATION');
  assert.equal(ctx.oc.navigationSequence,43,'H3_DRAFT_REFUSAL_PRESERVES_NAVIGATION');
  assert.deepEqual(questions,[{selection:[{kind:'boundary',id:1}]}],'H3_DRAFT_REFUSAL_REACHES_SHIPPING_GATE');
});
