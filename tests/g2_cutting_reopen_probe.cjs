'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const Schedule=require('../geometry-web/timber-supports.js')(require('../geometry-web/timber-schedule.js'));
const Settings=require('../geometry-web/cutting-settings.js');
const Plan=require('../geometry-web/cutting-plan.js');
const Workspace=require('../geometry-web/cutting-workspace.js');
const {createDOM}=require('./_model_update_dom.js');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const plain=value=>JSON.parse(JSON.stringify(value));
const settings={...Settings.empty(),kerf:3,allowance:0,minRemnant:100,
  stockTypes:[{key:1,name:'明選 3000 mm 原材',section:[27,33],material:null,length:3000,endTrim:0}],nextStockKey:2};
const scopes=observed=>Schedule.cuttingScopes(Schedule.deriveSource(observed.references,1));
const ids=plan=>plan.groups.flatMap(g=>g.stocks.flatMap(s=>s.pieces.map(p=>p.timberId))).sort((a,b)=>a-b);
const expected=observed=>observed.references.timbers.map(t=>t.id).sort((a,b)=>a-b);
const output=marker=>console.log('PASS '+marker);
function replace(session,source,next){
  // Baseline takes the shipping append path: SCOPE_STALE is the failure,
  // never a missing new method or an import/setup error.
  if(typeof session.replaceSourceScopes==='function')session.replaceSourceScopes(source,next);
  else for(const scope of next)session.addScope(scope);
}
function harness(){
  let observed=data.before,context={id:'G2-project'};
  const downloads=[],host={state:()=>({context,contextToken:'G2-context',revision:observed.revision}),
    settings:()=>settings,references:async()=>observed.references,download:csv=>downloads.push(csv)};
  return {session:Workspace.createSession(host),host,downloads,
    select:next=>{observed=next;},newContext:()=>{context={id:'G2-other-project'};}};
}
async function main(){
  const immutable=JSON.stringify(data),h=harness(),session=h.session;
  replace(session,1,scopes(data.before));
  let plan=await session.calculate();assert.equal(plan.status,'COMPLETE','G2_INITIAL_COMPLETE');
  assert.deepEqual(ids(plan),expected(data.before),'G2_INITIAL_EXACT_IDS');
  assert.equal(await session.exportCSV(),true,'G2_INITIAL_EXPORT');
  h.select(data.deleted);
  await assert.rejects(session.exportCSV(),/已變更/,'G2_REVISION_STILL_BLOCKS_OLD_EXPORT');
  replace(session,1,scopes(data.deleted));
  plan=await session.calculate();
  assert.equal(plan.status,'COMPLETE','G2_REOPEN_AFTER_DELETE_COMPLETE '+JSON.stringify(plan.diagnostics));
  assert.deepEqual(ids(plan),expected(data.deleted),'G2_REOPEN_AFTER_DELETE_EXACT_IDS');
  output('G2_REOPEN_AFTER_DELETE_COMPLETE');
  h.select(data.added);replace(session,1,scopes(data.added));plan=await session.calculate();
  assert.equal(plan.status,'COMPLETE','G2_REOPEN_AFTER_ADD_COMPLETE');
  assert.deepEqual(ids(plan),expected(data.added),'G2_REOPEN_AFTER_ADD_EXACT_IDS');
  assert.ok(ids(plan).includes(data.addedId)&&!ids(plan).includes(data.removed),'G2_NEW_MEMBER_NO_OLD_ID');
  output('G2_REOPEN_AFTER_ADD_COMPLETE');
  const exactPlan=JSON.stringify(plan),exactCSV=Plan.csv(plan);
  for(let i=0;i<34;i++)replace(session,1,scopes(data.added));
  assert.equal(JSON.stringify(await session.calculate()),exactPlan,'G2_UNCHANGED_REOPEN_EXACT_PLAN');
  assert.equal(Plan.csv(session.plan),exactCSV,'G2_UNCHANGED_REOPEN_EXACT_CSV');
  output('G2_UNCHANGED_REOPEN_EXACT_PLAN_AND_CSV');

  const own=harness(),first=scopes(data.before),later=scopes(data.deleted),sid=first[0].surface;
  replace(own.session,1,first);
  const manual={surface:sid,ids:[first[0].ids[0]]};own.session.addScope(manual);
  own.select(data.deleted);replace(own.session,1,later);
  assert.ok(own.session.scopes.some(s=>JSON.stringify(s)===JSON.stringify(manual)),
    'G2_MANUAL_SCOPE_SAME_HOST_PRESERVED');
  assert.equal((await own.session.calculate()).status,'COMPLETE','G2_MANUAL_VALID_SCOPE_COMPLETE');
  output('G2_MANUAL_SCOPE_SAME_HOST_PRESERVED');
  const shared=harness();replace(shared.session,1,first);
  shared.session.addScope(first[0]); // Same shape, now also manually owned.
  shared.select(data.deleted);replace(shared.session,1,later);
  assert.ok(shared.session.scopes.some(s=>s.ids.includes(data.removed)),
    'G2_IDENTICAL_MANUAL_SCOPE_OWNERSHIP_PRESERVED');
  assert.ok((await shared.session.calculate()).diagnostics.some(d=>d.code==='SCOPE_STALE'),
    'G2_STALE_MANUAL_SCOPE_STILL_REQUIRES_EXPLICIT_RESELECTION');
  output('G2_STALE_MANUAL_SCOPE_STILL_REQUIRES_EXPLICIT_RESELECTION');
  const other=harness();replace(other.session,1,first);replace(other.session,21,first);
  other.select(data.deleted);replace(other.session,1,later);
  assert.ok(other.session.scopes.some(s=>s.ids.includes(data.removed)),
    'G2_OTHER_SOURCE_IDENTICAL_SCOPE_PRESERVED');
  replace(other.session,21,later);
  assert.equal((await other.session.calculate()).status,'COMPLETE','G2_BOTH_SOURCES_RESELECTED_COMPLETE');
  assert.deepEqual(other.session.scopes,later,'G2_IDENTICAL_OWNED_SCOPES_DEDUPLICATED');
  other.session.removeScope(0);assert.deepEqual(other.session.scopes,[],'G2_REMOVE_ALL_OWNERS_OF_VISIBLE_SCOPE');
  replace(other.session,1,later);other.newContext();
  assert.deepEqual(other.session.scopes,[],'G2_CONTEXT_CLEARS_SCOPES_AND_OWNERS');
  output('G2_OTHER_SOURCE_SCOPE_AND_CONTEXT_ISOLATION');

  await dialogAndEntry();
  assert.equal(JSON.stringify(data),immutable,'G2_NATIVE_REFERENCES_UNCHANGED');
  output('G2_NATIVE_REFERENCES_UNCHANGED');
}

async function dialogAndEntry(){
  const later=scopes(data.deleted);
  const {document,Element}=createDOM(),append=Element.prototype.append;
  document.createTextNode=text=>{const node=new Element('#text');node.textContent=text;return node;};
  Element.prototype.append=function(...items){return append.apply(this,items.map(item=>typeof item==='string'?document.createTextNode(item):item));};
  const env={CuttingSettings:Settings,CuttingPlan:Plan,document,Blob,URL,setTimeout:()=>1,console};
  vm.runInNewContext(fs.readFileSync(require.resolve('../geometry-web/cutting-workspace.js'),'utf8'),env);
  const real=harness(),workspace={getProjectState:()=>real.host.state(),context:()=>real.host.state().context,
    readFeatureAttachment:()=>settings};
  const open=observed=>env.CuttingWorkspace.open({workspace,references:real.host.references,
    sourceSurface:1,scopes:scopes(observed)});
  let dialogSession=open(data.before);assert.equal((await dialogSession.calculate()).status,'COMPLETE');
  document.getElementById('cuttingDialog').close();await Promise.resolve();real.select(data.deleted);
  dialogSession=open(data.deleted);
  assert.equal((await dialogSession.calculate()).status,'COMPLETE','G2_DIALOG_OPEN_REPLACES_SOURCE_SCOPES');
  assert.deepEqual(plain(dialogSession.scopes),later,'G2_DIALOG_SCOPES_ARE_CURRENT');
  output('G2_DIALOG_OPEN_REPLACES_SOURCE_SCOPES');

  // Run the actual App entry and observe its options, not a text-pattern test.
  const app=fs.readFileSync(require.resolve('../geometry-web/app.js'),'utf8');
  const begin=app.indexOf('async function feOpenScheduleCutting()'),end=app.indexOf('async function feLocateScheduleTimber(',begin);
  assert.ok(begin>=0&&end>begin,'G2_APP_ENTRY_REGION');
  const calls=[],appEnv={oc:{edit:{}},fe:{scheduleView:{ids:null,includeDerived:true}},
    feTimberScheduleSnapshot:()=>Schedule.deriveSource(data.deleted.references,1),feScheduleModelGuard:()=>()=>true,
    apiRequest:async()=>data.deleted.references,TimberSchedule:Schedule,
    ReferenceWorkspace:{context:()=>real.host.state().context,getProjectState:()=>real.host.state()},
    connection:{session:'G2',phase:'ready'},CuttingWorkspace:{open:options=>calls.push(options)},toast:message=>{throw Error(message);}};
  vm.runInNewContext(app.slice(begin,end),appEnv);
  assert.equal(await appEnv.feOpenScheduleCutting(),true,'G2_APP_FRESH_OPEN');
  assert.equal(calls[0].sourceSurface,1,'G2_APP_PASSES_SOURCE_SURFACE_OWNER');
  assert.deepEqual(plain(calls[0].scopes),later,'G2_APP_PASSES_EXACT_CURRENT_SCOPE');
  output('G2_APP_PASSES_SOURCE_SURFACE_OWNER');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
