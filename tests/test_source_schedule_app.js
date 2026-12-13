/* U1: execute the shipped App's schedule renderer and event handlers in a
 * finite DOM/transport harness. Native records are controlled input fixtures;
 * geometry, browser layout and Chromium execution are covered separately. */
'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {createDOM}=require('./_model_update_dom.js');
const ROOT=path.resolve(process.env.U1_TEST_SOURCE_ROOT||path.join(__dirname,'..'));
const Schedule=require(path.join(ROOT,'geometry-web/timber-schedule.js'));
const source=fs.readFileSync(path.join(ROOT,'geometry-web/app.js'),'utf8');
const plain=value=>JSON.parse(JSON.stringify(value));
function region(first,last) {
  const start=source.indexOf(first),end=source.indexOf(last,start+first.length);
  assert.ok(start>=0&&end>start,'U1_APP_SOURCE_REGION '+first);
  return source.slice(start,end);
}
const scheduleCode=region('function feTimberScheduleSnapshot()','const faceProjectionDrafts');
const renderCode=region('function renderFaceLayers(','/* 勾選狀態');
const tick=async()=>{for(let n=0;n<32;n++)await Promise.resolve();};
function refs() {
  const timber=(id,surface,L)=>({id,role:'primary',definition:{anchor:'at-line guide 1',selector:'auto'},
    geometry:{surface,length:L,A:27,B:33,dir:'+v',side:'+n',origin:[80,20,2900],axes:[[0,1,0],[-1,0,0],[0,0,1]]}});
  return {ok:true,sourceFingerprint:'a'.repeat(64),guides:[],engineeringSources:[],
    timbers:[timber(11,2,1197),timber(12,3,1200)],
    scheduleScopes:{schema:'native-timber-scopes/1',ok:true,scopes:[
      {surface:1,boundaryId:9,hosts:[{surface:1},{surface:2,fillId:5,finishId:6},{surface:3,fillId:7,finishId:8}]},
      {surface:2,boundaryId:null,hosts:[{surface:2}]},
      {surface:3,boundaryId:null,hosts:[{surface:3}]}]}};
}
function harness() {
  const dom=createDOM(),{Element,document}=dom;
  const dataName=name=>name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase());
  // Extend the existing finite shim only with DOM primitives used by App.
  // These helpers do not derive schedules, scopes, geometry or product results.
  Element.prototype.getAttribute=function(name) {
    if(name==='id')return this.id??null;
    if(name==='class')return this.className??this.attributes.class??null;
    if(name.startsWith('data-'))return this.dataset[dataName(name)]===undefined?null:String(this.dataset[dataName(name)]);
    return this.attributes[name]??null;
  };
  Element.prototype.hasAttribute=function(name){return this.getAttribute(name)!==null;};
  Element.prototype.removeAttribute=function(name){delete this.attributes[name];if(name.startsWith('data-'))delete this.dataset[dataName(name)];};
  Element.prototype.matches=function(selector) {
    if(selector.includes(','))return selector.split(',').some(part=>this.matches(part.trim()));
    if(selector.startsWith('#'))return this.id===selector.slice(1);
    if(selector.startsWith('.'))return String(this.className||this.attributes.class||'').split(/\s+/).includes(selector.slice(1));
    const tokens=[...selector.matchAll(/\[([^=\]]+)(?:=["']?([^\]"']*)["']?)?\]/g)];
    if(tokens.length)return tokens.every(([,name,value])=>this.hasAttribute(name)&&(value===undefined||this.getAttribute(name)===value));
    return this.tagName.toLowerCase()===selector;
  };
  Element.prototype.closest=function(selector){for(let at=this;at;at=at.parentNode)if(at.matches(selector))return at;return null;};
  Element.prototype.prepend=function(...nodes){for(const node of [...nodes].reverse()){node.remove();node.parentNode=this;this.children.unshift(node);}};
  Element.prototype.getBoundingClientRect=function(){return this.rect||{left:0,top:0,right:800,bottom:600,width:800,height:600};};
  Element.prototype.getBBox=function(){return this.box||{x:10,y:20,width:27,height:1197};};
  Element.prototype.getScreenCTM=function(){return {a:1,b:0,c:0,d:1,e:0,f:0};};
  const make=(tag,id)=>{const node=document.createElement(tag);if(id)node.id=id;document.body.append(node);return node;};
  for(const id of ['faceLayerList','faceLayerCount','faceEditorViewport','workspaceToggleRight','toggleRight','v3PickInfo'])make('div',id);
  // The schedule host is rendered inside the face inspector pane, which owns it.
  const faceInspector=make('div','faceInspectorContent'),scheduleHost=document.createElement('div');scheduleHost.id='faceTimberSchedule';faceInspector.append(scheduleHost);
  const viewport=document.getElementById('faceEditorViewport');viewport.clientWidth=800;viewport.clientHeight=600;
  const world=make('g','world'),overlay=make('g','overlay'),cv=make('svg','cv');
  const nativeElement=()=>{const node=document.createElement('polygon');node.dataset.ownerKind='timber';node.dataset.ownerId='11';
    node.rect={left:100,top:80,right:127,bottom:580,width:27,height:500};node.box={x:100,y:80,width:27,height:500};
    node.classList={add:name=>node.className=[node.className,name].filter(Boolean).join(' '),remove(){},toggle(){},contains:name=>String(node.className).split(' ').includes(name)};return node;};
  world.append(nativeElement());
  let context={id:'project-one'},contextToken='context-one',revision=1,nextRead=null,nextView=null,renderMissing=false;
  const references=refs(),history={frame:{id:'frame-one'},undo:[],redo:[],group:null};
  const calls={open:[],properties:[],selected:[],reads:[],navigation:[],downloads:[],blobs:[],toasts:[],edits:[],panels:[],tabs:[],transforms:0};
  const viewState={layers:['face'],hidden:[{kind:'timber',id:11}],snapshot:null,generation:0,readSequence:0};
  const env={document,console,Map,Set,WeakMap,JSON,Number,Object,Array,Math,Blob,structuredClone,innerWidth:1400,
    world,overlay,cv,view3:false,zoom:1,panX:0,panY:0,selected:null,tool:'view',
    oc:{edit:{bid:9},focus:{t:'face',id:9,placementId:1},bmap:{9:[]},busy:false,on:true,navigationSequence:1},
    fe:{timbers:[],guides:[],grids:[],obstacles:null,work:null,timberReferenceData:plain(references),timberSelection:new Set(),sel:null,
      scheduleView:null,guidesLoadSeq:1,zoom:1,panX:0,panY:0,skeleton:{members:[]}},
    connection:{phase:'ready',session:'session-one'},TimberSchedule:Schedule,
    ReferenceWorkspace:{context:()=>context,getProjectState:()=>({id:context.id,contextToken,revision}),history,
      getEvidenceState:()=>({nativeRevision:1,revision,contextToken,session:env.connection.session}),escape:String},
    $:id=>document.getElementById(id),faceInspectorField:id=>faceInspector.querySelector('#'+id),inspectorStep:step=>step(),icon:()=>'',feSid:()=>1,feSurf:()=>({id:1,boundary:9}),feProjectionDraft:()=>null,
    feReadonly:()=>false,feTimberLayerSub:()=>'',feTimberSelected:id=>env.fe.timberSelection.has(id),
    feSelectTimber:(id,additive)=>{calls.selected.push([id,!!additive]);env.fe.sel={kind:'timber',id};env.fe.timberSelection=new Set([id]);},
    feTimberRect:()=>[0,0,27,1197],feApplyZoom:()=>{calls.transforms++;},
    drawFaceEditor(){},fiShowTab(tab){calls.tabs.push(tab);env.fe.fiTab=tab;},openPanel(){},closePanels:()=>calls.panels.push('close'),setStatus(){},
    toast:text=>calls.toasts.push(String(text)),
    feDeleteTimber:id=>calls.edits.push(id),emitLine:line=>calls.edits.push(line),
    feLoadGuides:async()=>{env.fe.timberReferenceData=references;env.fe.guidesLoadSeq++;},
    apiRequest:async command=>{calls.reads.push(command);assert.equal(command,'references','U1_APP_READ_ONLY_PORT');
      if(nextRead){const held=nextRead;nextRead=null;return held.promise;}return references;},
    CuttingWorkspace:{open:options=>{calls.open.push(options);return {}; }},
    setTimeout:()=>1,clearTimeout(){},
    URL:{createObjectURL:blob=>{calls.blobs.push(blob);return 'blob:u1';},revokeObjectURL(){}},
    DraftGate:{ask:()=>true},
    async setView3(on){
      calls.navigation.push(on);env.view3=on;env.oc.on=!on;env.oc.edit=null;env.oc.focus=null;env.oc.navigationSequence++;
      if(nextView){const held=nextView;nextView=null;await held.promise;}
    },
    WorkspaceView:{state:()=>viewState,rootOK:root=>root?.kind==='timber'&&Number.isInteger(root.id),
      pin:()=>({context,revision}),current:pin=>pin.context===context&&pin.revision===revision,
      syncControls(){},invalidateDefinition(){},
      restore:async()=>{viewState.hidden=[];},read:async()=>viewState.snapshot},
    WorkspaceProperties:{show:async(target,current)=>{if(current&&!current())return false;calls.properties.push(plain(target));return true;}},
    async render(){
      const ops=renderMissing?[]:[{op:'begin',viewId:'bottom',tx:0,ty:0,owner:null},
        {op:'poly',p:[100,80,127,80,127,580,100,580],s:2,owner:{kind:'timber',id:11}},
        {op:'end',owner:null}];
      viewState.snapshot={ok:true,sourceFingerprint:references.sourceFingerprint,ops,layout:{w:800,h:600}};
      world.replaceChildren(...(renderMissing?[]:[nativeElement()]));env.layout=viewState.snapshot.layout;
    },
    fit:()=>({s:1,ox:0,oy:0}),transform:()=>({s:1,ox:0,oy:0}),applyTransform:()=>{calls.transforms++;},
    replay:(ops,target)=>{target.ops=plain(ops);},v3FilterOps:ops=>ops,v3FixText(){},
  };
  env.window=env;
  const oldCreate=document.createElement;
  document.createElement=tag=>{const node=oldCreate(tag);node.click=()=>{if(node.tagName==='A')calls.downloads.push({name:node.download,url:node.href});};return node;};
  document.querySelector=selector=>document.body.querySelector(selector);
  vm.createContext(env);vm.runInContext(scheduleCode+'\n'+renderCode,env,{filename:path.join(ROOT,'geometry-web/app.js')});
  async function fire(node,type,extra={}) {
    assert.ok(node,'U1_APP_CONTROL_PRESENT '+type);
    const event={type,target:node,currentTarget:node,shiftKey:false,preventDefault(){},stopPropagation(){this.stopped=true;},...extra};
    for(let at=node;at&&!event.stopped;at=at.parentNode){event.currentTarget=at;if(typeof at['on'+type]==='function')await at['on'+type](event);
      for(const handler of at.listeners.get(type)||[])await handler(event);}
    await tick();
  }
  return {env,calls,references,viewState,history,world,fire,
    render(){env.renderFaceLayers(null);},
    element:id=>document.getElementById(id),
    row:id=>document.querySelector(`[data-schedule-timber="${id}"]`),
    requiredRows(){this.render();assert.deepEqual(document.querySelectorAll('[data-schedule-timber]').map(n=>Number(n.dataset.scheduleTimber)),[11,12],
      'U1_APP_EMPTY_DIRECT_HOST_MUST_EXPOSE_DERIVED_ROWS');},
    defer(){let resolve;const promise=new Promise(done=>{resolve=done;});nextRead={promise};return {resolve};},
    replaceProject(){context={id:'project-two'};contextToken='context-two';revision++;},
    replaceContext(){context={...context};},
    replaceContextToken(){contextToken='context-two';},
    reconnect(){env.connection.session='session-two';},
    saveSettings(){revision++;history.undo.push({kind:'saved-cutting-settings'});},
    deferView(){let resolve;const promise=new Promise(done=>{resolve=done;});nextView={promise};return {resolve};},
    undo(){history.frame={id:'frame-after-undo'};contextToken='context-after-undo';revision++;},
    missingNativeRoot(){renderMissing=true;},
    async cutting(){const select=document.getElementById('timberScheduleOrder');select.value='cutting';await fire(select,'change');},
  };
}
test('U1_APP_EMPTY_DIRECT_HOST_SHOWS_DERIVED_ROWS_AND_EXISTING_CUTTING_ENTRY',async()=>{
  const h=harness();h.requiredRows();
  assert.equal(h.env.fe.timbers.length,0,'the test must retain the original empty source host');
  assert.ok(h.element('timberScheduleOrder').querySelectorAll('option').some(o=>o.value==='cutting'));
  assert.equal(h.element('timberScheduleCSV').disabled,false);
  assert.match(h.row(11).closest('.timber-schedule-row').textContent,/1197/);
  assert.match(h.row(11).closest('.timber-schedule-row').textContent,/承載面 2/);
  h.env.fe.skeleton.members=h.references.timbers.map(({id,geometry})=>({
    id,host:geometry.surface,length:geometry.length,
  }));
  h.render();
  const layers=h.element('faceLayerList');
  assert.deepEqual(layers.querySelectorAll('[data-face-skeleton-list-member]').map(row=>Number(row.dataset.faceSkeletonListMember)),
    [11,12],'H3_G2_READONLY_SKELETONS_KEEP_THEIR_IDS');
  const actions=()=>layers.querySelectorAll('button').map(button=>button.textContent);
  assert.ok(actions().some(label=>label.includes('面 9 的鋪排承載面上有 2 支角材')),
    'H3_G2_SOURCE_SCHEDULE_ACTION_WITH_READONLY_SKELETONS');
  const derivedAction=layers.querySelectorAll('button').find(button=>
    button.textContent==='面 9 的鋪排承載面上有 2 支角材 · 前往角材');
  await h.fire(derivedAction,'click');
  assert.deepEqual(h.calls.tabs,['timber'],'H3_G2_DERIVED_ACTION_OPENS_TIMBER_TAB');
  h.env.fe.timberReferenceData.timbers=[];
  h.render();
  assert.ok(!actions().some(label=>label.includes('沒有直屬角材')),
    'H3_G2_SKELETONS_DO_NOT_SHOW_AN_EMPTY_TIMBER_ACTION');
  h.env.fe.skeleton.members=[];
  h.render();
  assert.deepEqual(actions().filter(label=>label.includes('沒有直屬角材')),
    ['此承載面沒有直屬角材 · 設定並放置'],'H3_G2_EMPTY_SOURCE_AND_SKELETON_SHOW_PLACEMENT_ACTION');
});
test('U1_APP_CUTTING_EVENT_PASSES_NONEMPTY_ACTUAL_HOST_SCOPES',async()=>{
  const h=harness();h.requiredRows();await h.cutting();
  assert.equal(h.calls.open.length,1,'U1_APP_REAL_CUTTING_ENTRY');
  assert.deepEqual(plain(h.calls.open[0].scopes),[{surface:2,ids:[11]},{surface:3,ids:[12]}]);
  assert.equal(typeof h.calls.open[0].locate,'function','cutting piece rows retain actual-object navigation');
  assert.deepEqual(h.calls.reads,['references']);assert.equal(h.calls.edits.length,0);
});
test('U1_APP_CUTTING_ENTRY_REJECTS_CHANGED_NATIVE_FINGERPRINT',async()=>{
  const h=harness();h.requiredRows();h.references.sourceFingerprint='b'.repeat(64);await h.cutting();
  assert.equal(h.calls.open.length,0,'U1_APP_CUTTING_STALE_NO_OPEN');assert.ok(h.calls.toasts.length);
  assert.equal(h.calls.blobs.length,0);assert.equal(h.calls.edits.length,0);
});
test('U1_APP_DELAYED_CUTTING_READ_CANNOT_CROSS_PROJECT_OR_UNDO',async()=>{
  for(const change of ['replaceProject','undo']){
    const h=harness();h.requiredRows();const held=h.defer(),pending=h.cutting();await tick();
    assert.equal(h.calls.reads.length,1,'the real async read must be in flight');h[change]();held.resolve(h.references);await pending;await tick();
    assert.equal(h.calls.open.length,0,'U1_APP_CUTTING_LEASE '+change);assert.equal(h.calls.blobs.length,0);
  }
});
test('U1_APP_DERIVED_ROW_LOCATES_NATIVE_TYPED_ROOT_WITH_READONLY_PROPERTIES',async()=>{
  const h=harness();h.requiredRows();await h.fire(h.row(11),'click');
  assert.deepEqual(h.calls.navigation,[true],'derived locator uses the existing project projections');
  assert.deepEqual(h.calls.selected,[],'derived rows never pretend to be editable source-host members');
  assert.deepEqual(h.calls.properties,[{root:{kind:'timber',id:11},placementId:2,boundaryId:null,memberFace:null}]);
  assert.ok(h.viewState.layers.includes('timber'));assert.ok(!h.viewState.hidden.some(r=>r.kind==='timber'&&r.id===11));
  assert.ok(h.world.querySelector('[data-schedule-located="11"]'),'U1_APP_NATIVE_OWNER_HIGHLIGHT');
  assert.equal(h.calls.edits.length,0);
});
test('U1_APP_LOCATOR_REFUSES_MISSING_NATIVE_OWNER_INSTEAD_OF_GUESSING',async()=>{
  const h=harness();h.requiredRows();h.missingNativeRoot();await h.fire(h.row(11),'click');
  assert.equal(h.calls.properties.length,0,'U1_APP_MISSING_ROOT_NO_INSPECTOR');assert.equal(h.calls.selected.length,0);
  assert.ok(h.calls.toasts.length);assert.equal(h.calls.edits.length,0);
});
test('U1_APP_DELAYED_LOCATE_READ_CANNOT_NAVIGATE_AFTER_PROJECT_OR_UNDO',async()=>{
  for(const change of ['replaceProject','undo']){
    const h=harness();h.requiredRows();const held=h.defer(),pending=h.fire(h.row(11),'click');await tick();
    assert.equal(h.calls.reads.length,1,'the locator must recheck native provenance');h[change]();held.resolve(h.references);await pending;await tick();
    assert.equal(h.calls.navigation.length,0,'U1_APP_LOCATE_LEASE '+change);assert.equal(h.calls.properties.length,0);assert.equal(h.calls.selected.length,0);
  }
});
test('U1_APP_SOURCE_SCHEDULE_CSV_USES_NATIVE_LENGTH_AND_ACTUAL_HOST',async()=>{
  const h=harness();h.requiredRows();await h.fire(h.element('timberScheduleCSV'),'click');
  assert.equal(h.calls.blobs.length,1,'U1_APP_ONE_SCHEDULE_CSV');assert.equal(h.calls.downloads.length,1);
  const csv=await h.calls.blobs[0].text();assert.ok(csv.includes('"timber","11","2"'));
  assert.ok(csv.includes('"1197"'));assert.equal(h.calls.edits.length,0);
});
test('U1_APP_SCHEDULE_CSV_REJECTS_STALE_WORLD_WITH_ZERO_DOWNLOAD',async()=>{
  const h=harness();h.requiredRows();h.references.sourceFingerprint='b'.repeat(64);await h.fire(h.element('timberScheduleCSV'),'click');
  assert.equal(h.calls.blobs.length,0,'U1_APP_STALE_CSV_NO_BLOB');assert.equal(h.calls.downloads.length,0);assert.ok(h.calls.toasts.length);
});
test('U1_APP_DELAYED_SCHEDULE_CSV_REJECTS_PROJECT_UNDO_AND_SCOPE_CHANGE',async()=>{
  for(const change of ['replaceProject','undo','scope']){
    const h=harness();h.requiredRows();const held=h.defer(),pending=h.fire(h.element('timberScheduleCSV'),'click');await tick();
    assert.equal(h.calls.reads.length,1);
    if(change==='scope'){const select=h.element('timberScheduleScope');select.value='surface';await h.fire(select,'change');}else h[change]();
    held.resolve(h.references);await pending;await tick();assert.equal(h.calls.blobs.length,0,'U1_APP_CSV_LEASE '+change);
    assert.equal(h.calls.downloads.length,0);
  }
});
test('U1_APP_LOCATE_VIEW_SWITCH_CANNOT_ADOPT_NEWER_NAVIGATION',async()=>{
  const h=harness();h.requiredRows();const snapshot=h.env.feTimberScheduleSnapshot(),held=h.deferView();
  const pending=h.env.feLocateScheduleTimber(11,snapshot);await tick();
  assert.deepEqual(h.calls.navigation,[true],'the locator must be awaiting its actual view transition');
  const ownNavigation=h.env.oc.navigationSequence;
  // Another presentation navigation completes while the first setView3 is
  // awaiting its render/read. It returns to the same view and same model.
  h.env.oc.navigationSequence++;
  h.env.zoom=1.5;h.env.panX=92;h.env.panY=47;
  const newerCamera=[h.env.zoom,h.env.panX,h.env.panY],newerView=JSON.stringify(h.viewState);
  held.resolve();await pending;await tick();
  assert.equal(h.env.oc.navigationSequence,ownNavigation+1);
  assert.equal(h.calls.properties.length,0,'U1_APP_VIEW_AWAIT_MUST_NOT_ADOPT_NEW_OWNER');
  assert.equal(h.calls.transforms,0,'the old locator must not move the new camera');
  assert.deepEqual([h.env.zoom,h.env.panX,h.env.panY],newerCamera);
  assert.equal(JSON.stringify(h.viewState),newerView,'the old locator must not restore layers or hidden roots');
  assert.equal(h.world.querySelector('[data-schedule-located="11"]'),null);
});
async function assertRetiredCuttingCallback(change) {
  const h=harness();h.requiredRows();await h.cutting();
  assert.equal(h.calls.open.length,1);const callback=h.calls.open[0].locate;
  const piece={timberId:11,surface:2},plan={worldFingerprint:h.references.sourceFingerprint};
  const originalNative=JSON.stringify(h.references);h[change]();
  assert.equal(JSON.stringify(h.references),originalNative,'same IDs and fingerprint cannot prove project/session continuity');
  await callback(piece,plan);await tick();
  assert.equal(h.calls.navigation.length,0,'U1_APP_RETIRED_CUTTING_CALLBACK '+change);
  assert.equal(h.calls.properties.length,0);assert.equal(h.calls.selected.length,0);
  assert.equal(h.calls.transforms,0);assert.equal(h.calls.edits.length,0);
}
test('U1_APP_CUTTING_LOCATE_CALLBACK_REJECTS_REPLACED_CONTEXT',async()=>{
  await assertRetiredCuttingCallback('replaceContext');
});
test('U1_APP_CUTTING_LOCATE_CALLBACK_REJECTS_REPLACED_CONTEXT_TOKEN',async()=>{
  await assertRetiredCuttingCallback('replaceContextToken');
});
test('U1_APP_CUTTING_LOCATE_CALLBACK_REJECTS_RECONNECTED_SESSION',async()=>{
  await assertRetiredCuttingCallback('reconnect');
});
test('U1_APP_CUTTING_LOCATE_CALLBACK_ACCEPTS_SAME_PROJECT_SETTINGS_HISTORY',async()=>{
  const h=harness();h.requiredRows();await h.cutting();
  const callback=h.calls.open[0].locate,piece={timberId:11,surface:2},plan={worldFingerprint:h.references.sourceFingerprint};
  const original=h.env.ReferenceWorkspace.getProjectState(),frame=h.history.frame,undoCount=h.history.undo.length;
  h.saveSettings();assert.equal(h.history.frame,frame);assert.equal(h.history.undo.length,undoCount+1);
  assert.equal(h.env.ReferenceWorkspace.getProjectState().contextToken,original.contextToken);
  assert.notEqual(h.env.ReferenceWorkspace.getProjectState().revision,original.revision);
  await callback(piece,plan);await tick();
  assert.deepEqual(h.calls.navigation,[true],'same-project settings history must not retire valid geometry navigation');
  assert.deepEqual(h.calls.properties,[{root:{kind:'timber',id:11},placementId:2,boundaryId:null,memberFace:null}]);
  assert.equal(h.calls.edits.length,0);
});
test('U1_APP_NARROW_LOCATE_CLOSES_PANEL_WITHOUT_CHANGING_READONLY_TARGET',async()=>{
  const h=harness();h.env.innerWidth=390;h.requiredRows();await h.fire(h.row(11),'click');
  assert.deepEqual(h.calls.navigation,[true]);assert.deepEqual(h.calls.panels,['close'],'U1_APP_NARROW_PANEL_CLOSE');
  assert.deepEqual(h.calls.properties,[{root:{kind:'timber',id:11},placementId:2,boundaryId:null,memberFace:null}]);
  assert.ok(h.world.querySelector('[data-schedule-located="11"]'));
  assert.equal(h.calls.edits.length,0);
  // This only verifies the App's narrow-screen branch. Actual panel occlusion
  // and touchscreen layout require the real Chromium P5191 path.
});
