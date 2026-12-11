'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const Schedule=require('../geometry-web/timber-schedule.js');
const Plan=require('../geometry-web/cutting-plan.js');
const Settings=require('../geometry-web/cutting-settings.js');
const Workspace=require('../geometry-web/cutting-workspace.js');
const fs=require('node:fs'),vm=require('node:vm');
const {createDOM}=require('./_model_update_dom.js');

const timber=(id,surface,L)=>({id,role:'primary',definition:{anchor:'at-line guide 1',selector:'auto'},
  geometry:{surface,length:L,A:27,B:33,dir:'+v',side:'+n',origin:[80,20,2900],axes:[[0,1,0],[-1,0,0],[0,0,1]]}});
function references(){return {ok:true,sourceFingerprint:'a'.repeat(64),engineeringSources:[],
  capabilities:['engineering-source-terminals/1'],
  timbers:[timber(10,1,500),timber(11,2,1200),timber(12,3,1200),timber(13,4,700)],
  scheduleScopes:{schema:'native-timber-scopes/1',ok:true,scopes:[
    {surface:1,boundaryId:9,hosts:[{surface:1},{surface:2,fillId:5,finishId:6},{surface:3,fillId:7,finishId:8}]},
    {surface:2,boundaryId:null,hosts:[{surface:2}]},
    {surface:3,boundaryId:null,hosts:[{surface:3}]},
    {surface:4,boundaryId:10,hosts:[{surface:4}]}]}};}
// On T-only, exercise the shipping single-host reader: the failure is the
// observed missing demand, not an import failure or a missing-function error.
const source=(r,s,ids=null)=>(Schedule.deriveSource||Schedule.derive)(r,s,ids);
function settings(){return {...Settings.empty(),kerf:3,allowance:0,minRemnant:100,nextStockKey:2,
  stockTypes:[{key:1,name:'明選原材',section:[27,33],material:null,length:3000,endTrim:0}]};}

test('U1_SOURCE_FACE_ZERO_KEEPS_DERIVED_DEMAND',()=>{
  const r=references();r.timbers=r.timbers.filter(t=>t.geometry.surface!==1);
  const s=source(r,1);assert.deepEqual(s.ids,[11,12],'source face has no direct timbers but two real derived members');
  assert.deepEqual(s.rows.map(row=>row.surface),[2,3],'actual hosts must not be rewritten as source face');
});
test('U1_SOURCE_UNION_IS_EXPLICIT_AND_PRESERVES_SINGLE_HOST_API',()=>{
  const r=references(),s=source(r,1);
  assert.deepEqual(s.ids,[10,11,12]);assert.deepEqual(Schedule.derive(r,1).ids,[10]);
  assert.deepEqual(s.hosts.map(h=>h.surface),[1,2,3]);assert.equal(s.boundaryId,9);
  assert.deepEqual(source(r,2).ids,[11]);assert.deepEqual(source(r,4).ids,[13]);
  assert.deepEqual(source(r,1,[12,10]).ids,[10,12]);assert.throws(()=>source(r,1,[13]),{code:'SELECTION_STALE'});
  // The browser installs the support reader on top of the host-exact schedule.
  const browserSchedule=require('../geometry-web/timber-supports.js')(Schedule);
  const endpoint=(row,at,edgeIndex)=>({status:'exact',at,crossRange:[0,27],relation:{
    kind:'outline-edge',source:{kind:'placement',id:row.surface},edgeIndex,holeIndex:null,
    surface:row.surface,localFace:null,normalWorld:null,owner:null,
    stop:{axis:'v',at,range:[0,27],fixity:'fixed'}}});
  r.timberSupports={schema:'native-timber-supports/1',sourceFingerprint:r.sourceFingerprint,
    entries:r.timbers.map(t=>({id:t.id,surface:t.geometry.surface,owner:null,
      start:endpoint(t.geometry,0,0),finish:endpoint(t.geometry,t.geometry.length,2)}))};
  for(const [surface,ids] of [[1,null],[1,[12,10]],[2,null]]){
    const aggregate=browserSchedule.deriveSource(r,surface,ids);
    const hostRows=aggregate.ids.map(id=>{
      const actual=r.timbers.find(t=>t.id===id).geometry.surface;
      return browserSchedule.derive(r,actual,[id]).rows[0];
    });
    assert.deepEqual(aggregate.rows,hostRows,'U1_SOURCE_UNION_PRESERVES_NATIVE_SUPPORT_ROWS');
    assert.equal(aggregate.supportSourceFingerprint,r.sourceFingerprint,'U1_SOURCE_UNION_SUPPORT_RECEIPT');
  }
  // Exercise the source-face reader installed in the App, not only the
  // host-exact support test. Each malformed key is otherwise well typed.
  const nativeEndpoint=r.timberSupports.entries.find(e=>e.id===11).start;
  nativeEndpoint.relation={...nativeEndpoint.relation,kind:'derived-edge',
    edgeKey:[['e0',0,1]]};
  delete nativeEndpoint.relation.edgeIndex;delete nativeEndpoint.relation.holeIndex;
  assert.deepEqual(browserSchedule.deriveSource(r,1).rows.find(row=>row.id===11).supports.start,
    nativeEndpoint,'G2_F3_SOURCE_VALID_DERIVED_EDGE_PRESERVED');
  for(const edgeKey of [[['e0',0,1],['e0',0,1]],[['e0',0,2],['e0',1,2]]]){
    const malformed=structuredClone(r);
    malformed.timberSupports.entries.find(e=>e.id===11).start.relation.edgeKey=edgeKey;
    const before=JSON.stringify(malformed);
    assert.throws(()=>browserSchedule.deriveSource(malformed,1),/支撐衍生邊身分無法核對/,
      'G2_F3_SOURCE_REJECTS_DUPLICATE_EDGE_SOURCE '+JSON.stringify(edgeKey));
    assert.equal(JSON.stringify(malformed),before,'G2_F3_SOURCE_REJECTION_ZERO_WRITE');
  }
  r.timberSupports.sourceFingerprint='b'.repeat(64);
  assert.throws(()=>browserSchedule.deriveSource(r,1),/支撐來源版本不一致/,
    'U1_SOURCE_UNION_REJECTS_STALE_NATIVE_SUPPORTS');
});
test('U1_SOURCE_CAPABILITY_FAILS_CLOSED_WITHOUT_ORPHAN_FALLBACK',()=>{
  for(const change of [r=>delete r.scheduleScopes,r=>r.scheduleScopes.ok=false,
    r=>r.scheduleScopes.schema='native-timber-scopes/999',r=>r.scheduleScopes.scopes=[]]){
    const r=references();change(r);assert.throws(()=>source(r,1),{code:'SOURCE_SCOPE_UNVERIFIED'});
  }
});
test('U1_SOURCE_REJECTS_AMBIGUOUS_HOSTS_AND_SCOPE_IDENTITIES',()=>{
  for(const change of [r=>r.scheduleScopes.scopes.push(r.scheduleScopes.scopes[0]),
    r=>r.scheduleScopes.scopes[0].hosts.push({surface:2,fillId:5,finishId:6}),
    r=>r.scheduleScopes.scopes[0].hosts.shift(),
    r=>delete r.scheduleScopes.scopes[0].hosts[1].fillId,
    r=>r.scheduleScopes.scopes[0].hosts[1].surface='2']){
    const r=references();change(r);assert.throws(()=>source(r,1),{code:'SOURCE_SCOPE_UNVERIFIED'});
  }
});
test('U1_SOURCE_NATIVE_VALUES_AND_CSV_KEEP_ACTUAL_IDENTITIES',()=>{
  const r=references();r.timbers[1].geometry.length=1197;r.timbers[2].geometry.B=35;
  const before=JSON.stringify(r),s=source(r,1);
  assert.deepEqual(s.rows.map(t=>[t.id,t.surface,t.L,t.A,t.B]),[[10,1,500,27,33],[11,2,1197,27,33],[12,3,1200,27,35]]);
  assert.equal(JSON.stringify(r),before);assert.ok(Schedule.csv(s).includes('"timber","11","2"'));
  assert.ok(Schedule.csv(s).includes('"1197"'));assert.equal(s.sourceFingerprint,r.sourceFingerprint);
});
test('U1_SOURCE_SELECTION_ZERO_ID_AND_INVALID_GEOMETRY',()=>{
  const r=references();r.timbers.unshift(timber(0,2,100));assert.deepEqual(source(r,1,[0]).ids,[0]);
  r.timbers[0].geometry.length=0;assert.throws(()=>source(r,1),{code:'NOT_EVALUATED'});
});
test('U1_CUTTING_SCOPES_EXCLUDE_EMPTY_SOURCE_AND_PRESERVE_I59',async()=>{
  const r=references();r.timbers=r.timbers.filter(t=>t.geometry.surface!==1);
  const s=source(r,1);assert.equal(s.rows.length,2,'U1_SOURCE_FACE_ZERO_KEEPS_DERIVED_DEMAND');
  assert.equal(typeof Schedule.cuttingScopes,'function','U1_EXPLICIT_CUTTING_SCOPES');
  const scopes=Schedule.cuttingScopes(s);assert.deepEqual(scopes,[{surface:2,ids:[11]},{surface:3,ids:[12]}]);
  const plan=await Plan.evaluate(r,settings(),{world:{kind:'live'},scopes});
  assert.equal(plan.status,'COMPLETE');assert.equal(plan.groups[0].newStockCount,1);
  assert.deepEqual(plan.groups.flatMap(g=>g.stocks.flatMap(s=>s.pieces.map(p=>p.timberId))).sort((a,b)=>a-b),[11,12]);
  Plan.verify(plan,[11,12]);assert.ok(Plan.csv(plan).includes('"11","2","1200"'));
  const bad=await Plan.evaluate(r,settings(),{world:{kind:'live'},scopes:[{surface:1,ids:null},...scopes]});
  assert.ok(bad.diagnostics.some(d=>d.code==='SCOPE_EMPTY'),'do not weaken I59 to hide empty scopes');
});
test('U1_CUTTING_SNAPSHOT_REJECTS_DUPLICATE_MEMBERS_AND_EMPTY_SELECTION',()=>{
  assert.equal(typeof Schedule.cuttingScopes,'function','U1_EXPLICIT_CUTTING_SCOPES');
  const s=source(references(),1);s.rows.push(s.rows[0]);assert.throws(()=>Schedule.cuttingScopes(s),{code:'SOURCE_SCOPE_UNVERIFIED'});
  assert.throws(()=>Schedule.cuttingScopes(source(references(),1,[])),{code:'SCOPE_EMPTY'});
});
test('U1_CUTTING_SESSION_REAL_SCOPE_EXPORT_AND_STALE_WORLD',async()=>{
  const r=references(),s=source(r,1);assert.equal(s.rows.length,3,'U1_SOURCE_UNION');
  const state={context:'one',contextToken:'one',revision:1},downloads=[];
  const session=Workspace.createSession({state:()=>state,settings,references:async()=>r,download:csv=>downloads.push(csv)});
  for(const scope of Schedule.cuttingScopes(s))session.addScope(scope);
  const p=await session.calculate();assert.equal(p.status,'COMPLETE');assert.equal(p.groups[0].newStockCount,1);
  assert.equal(await session.exportCSV(),true);assert.equal(downloads.length,1);
  r.sourceFingerprint='b'.repeat(64);await assert.rejects(session.exportCSV(),/世界已變更/);assert.equal(downloads.length,1);
});

// Exercise real dialog row closures. This finite DOM has no layout or browser
// claims; it observes whether retired rows can still invoke the locator.
function dialogFixture(){
  const {document,Element}=createDOM(),append=Element.prototype.append;
  document.createTextNode=text=>{const node=new Element('#text');node.textContent=text;return node;};
  Element.prototype.append=function(...items){return append.apply(this,items.map(item=>typeof item==='string'?document.createTextNode(item):item));};
  const env={CuttingSettings:Settings,CuttingPlan:Plan,document,Blob,URL,setTimeout:()=>1,console};
  vm.runInNewContext(fs.readFileSync(require.resolve('../geometry-web/cutting-workspace.js'),'utf8'),env);
  const state={contextToken:'one',revision:1},context={},locations=[],r=references();
  const workspace={getProjectState:()=>({...state}),context:()=>context,readFeatureAttachment:settings};
  const open=(scopes=[{surface:2,ids:[11]}])=>{
    const session=env.CuttingWorkspace.open({workspace,references:async()=>r,
      scope:{surface:2,ids:[11]},scopes,locate:(piece,plan)=>locations.push({piece,plan})});
    const dialog=document.getElementById('cuttingDialog');
    return {session,dialog};
  };
  return {state,locations,open,async planned(){
    const current=open(),plan=await current.session.calculate();
    assert.equal(plan.status,'COMPLETE');current.dialog.querySelector('#cuttingOrder').onchange();
    const row=current.dialog.querySelectorAll('tr').find(row=>row.dataset.cuttingTimber===11);
    assert.ok(row,'real product must render the native member row');
    return {...current,plan,row};
  }};
}
test('U1_CUTTING_REOPEN_KEEP_IDENTICAL_SCOPES_IDEMPOTENT',async()=>{
  const h=dialogFixture(),scopes=[{surface:2,ids:[11]},{surface:3,ids:[12]}];
  const first=h.open(scopes);
  const before=await first.session.calculate();
  assert.equal(before.status,'COMPLETE');
  first.dialog.close();
  await Promise.resolve();

  for(let i=0;i<33;i++){
    const current=h.open(scopes);
    assert.deepEqual(JSON.parse(JSON.stringify(current.session.scopes)),scopes,
      'U1_CUTTING_REOPEN_KEEP_IDENTICAL_SCOPES_IDEMPOTENT');
    current.dialog.close();
    await Promise.resolve();
  }

  const reopened=h.open(scopes);
  const plan=await reopened.session.calculate();
  assert.deepEqual(plan,before,'U1_CUTTING_REOPEN_PRESERVES_EXACT_PLAN');
  reopened.dialog.close();
  await Promise.resolve();

  const added=h.open([{surface:4,ids:[13]},{surface:2,ids:null}]);
  assert.deepEqual(JSON.parse(JSON.stringify(added.session.scopes)),
    [...scopes,{surface:4,ids:[13]},{surface:2,ids:null}],
    'U1_CUTTING_DISTINCT_SCOPE_STILL_ACCUMULATES');
  assert.equal((await added.session.calculate()).status,'COMPLETE');
});
test('U1_CUTTING_DIALOG_CURRENT_ROW_LOCATES_THE_PLAN_MEMBER',async()=>{
  const h=dialogFixture(),{row,plan}=await h.planned();row.onclick();
  assert.equal(h.locations.length,1);assert.equal(h.locations[0].piece.timberId,11);
  assert.equal(h.locations[0].piece.surface,2);assert.equal(h.locations[0].plan,plan);
});
for(const change of ['replaced-dialog','closed-dialog','invalidated-plan','changed-context-token'])
  test('U1_CUTTING_DIALOG_RETIRED_ROW_REJECTS_'+change,async()=>{
    const h=dialogFixture(),{row,dialog,session}=await h.planned();
    if(change==='replaced-dialog')h.open();
    if(change==='closed-dialog'){dialog.close();await Promise.resolve();}
    if(change==='invalidated-plan')session.invalidate();
    if(change==='changed-context-token')h.state.contextToken='two';
    row.onclick();await Promise.resolve();
    assert.equal(h.locations.length,0,'U1_CUTTING_RETIRED_DIALOG_MUST_NOT_LOCATE '+change);
  });

test('X7_CSV_REPEAT_ESCAPE_WORK preserves exact cells and reads the current rows on each export',()=>{
  const snapshot=source(references(),1);
  const label=' =木材,"主"\r\n樑β';
  for(const row of snapshot.rows) row.anchor=label;

  // Observe scans of one repeated, formula-prefixed cell in an isolated realm.
  // Neither the process clock nor the actual timed X7 benchmark is instrumented.
  const realm=vm.createContext({label,snapshot});
  vm.runInContext(`
    globalThis.scans=0;
    const originalRegexTest=RegExp.prototype.test;
    RegExp.prototype.test=function(value) {
      if(value===label) ++globalThis.scans;
      return originalRegexTest.call(this,value);
    };
  `,realm);
  const filename=require.resolve('../geometry-web/timber-schedule.js');
  vm.runInContext(fs.readFileSync(filename,'utf8'),realm,{filename});
  const run=()=>vm.runInContext('TimberSchedule.csv(snapshot)',realm);
  const first=run(), scans=realm.scans;
  const quoted='"\' =木材,""主""\r\n樑β"';
  assert.equal(first.split(quoted).length-1,3,'one escaped cell per real timber');
  assert.ok(first.startsWith('\ufeff"kind","timber_id",')&&first.endsWith('\r\n'));
  const row=snapshot.rows[0];
  row.anchor=null;
  row.role='黍,樑"乙"';
  row.L=0;
  row.origin=[0,-2.5,3];
  row.selector='\t+角材';
  const second=run();
  assert.equal(second.split(quoted).length-1,2);
  assert.ok(second.includes('"timber","10","1","黍,樑""乙""","27","33","0"'));
  assert.ok(second.includes(',"","\'\t+角材","[0,-2.5,3]",'));
  assert.ok(scans<=1,`X7_CSV_REPEAT_ESCAPE_WORK: ${scans} scans of the same cell during one export`);
});
