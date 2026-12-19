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
// 決策包第 6 題第 4 項：同源重開「替換範圍」條文推不出（D49 公理層.md:958、963 與
// I62 :1912 只定義請求形狀；I59(b) :1870 要求過期 id 回 SCOPE_STALE 並由使用者重選）。
// 本探針改驗 main 16f64b652 的累加：重開只加入新範圍，舊範圍保留可見，
// 過期 id 由 I59(b) 回 SCOPE_STALE，使用者明示移除後才 COMPLETE。
function reopen(session,next){for(const scope of next)session.addScope(scope);}
const stale=(session,id)=>session.scopes.map((s,i)=>[s,i]).filter(([s])=>Array.isArray(s.ids)&&s.ids.includes(id)).map(([,i])=>i);
function removeStale(session,id){for(const index of stale(session,id).reverse())session.removeScope(index);}
const hasStale=plan=>plan.diagnostics.some(d=>d.code==='SCOPE_STALE');
function harness(){
  let observed=data.before,context={id:'G2-project'};
  const downloads=[],host={state:()=>({context,contextToken:'G2-context',revision:observed.revision}),
    settings:()=>settings,references:async()=>observed.references,download:csv=>downloads.push(csv)};
  return {session:Workspace.createSession(host),host,downloads,
    select:next=>{observed=next;},newContext:()=>{context={id:'G2-other-project'};}};
}
async function main(){
  const immutable=JSON.stringify(data),h=harness(),session=h.session;
  assert.equal(typeof session.replaceSourceScopes,'undefined','G2_NO_SOURCE_REPLACEMENT_API');
  reopen(session,scopes(data.before));
  let plan=await session.calculate();assert.equal(plan.status,'COMPLETE','G2_INITIAL_COMPLETE');
  assert.deepEqual(ids(plan),expected(data.before),'G2_INITIAL_EXACT_IDS');
  assert.equal(await session.exportCSV(),true,'G2_INITIAL_EXPORT');
  h.select(data.deleted);
  await assert.rejects(session.exportCSV(),/已變更/,'G2_REVISION_STILL_BLOCKS_OLD_EXPORT');
  const kept=plain(session.scopes);reopen(session,scopes(data.deleted));
  assert.deepEqual(plain(session.scopes).slice(0,kept.length),kept,'G2_REOPEN_KEEPS_EARLIER_SCOPES');
  assert.ok(stale(session,data.removed).length>0,'G2_REOPEN_KEEPS_STALE_SCOPE_VISIBLE');
  plan=await session.calculate();
  assert.ok(hasStale(plan)&&plan.status!=='COMPLETE','G2_REOPEN_AFTER_DELETE_SCOPE_STALE '+JSON.stringify(plan.diagnostics));
  output('G2_REOPEN_AFTER_DELETE_SCOPE_STALE');
  removeStale(session,data.removed);plan=await session.calculate();
  assert.equal(plan.status,'COMPLETE','G2_EXPLICIT_RESELECT_COMPLETE '+JSON.stringify(plan.diagnostics));
  assert.deepEqual(ids(plan),expected(data.deleted),'G2_EXPLICIT_RESELECT_EXACT_IDS');
  output('G2_EXPLICIT_RESELECT_COMPLETE');
  h.select(data.added);reopen(session,scopes(data.added));plan=await session.calculate();
  assert.equal(plan.status,'COMPLETE','G2_REOPEN_AFTER_ADD_COMPLETE');
  assert.deepEqual(ids(plan),expected(data.added),'G2_REOPEN_AFTER_ADD_EXACT_IDS');
  assert.ok(ids(plan).includes(data.addedId)&&!ids(plan).includes(data.removed),'G2_NEW_MEMBER_NO_OLD_ID');
  output('G2_REOPEN_AFTER_ADD_COMPLETE');
  const exactPlan=JSON.stringify(plan),exactCSV=Plan.csv(plan),count=session.scopes.length;
  for(let i=0;i<34;i++)reopen(session,scopes(data.added));
  assert.equal(session.scopes.length,count,'G2_IDENTICAL_SCOPE_NOT_DUPLICATED');
  assert.equal(JSON.stringify(await session.calculate()),exactPlan,'G2_UNCHANGED_REOPEN_EXACT_PLAN');
  assert.equal(Plan.csv(session.plan),exactCSV,'G2_UNCHANGED_REOPEN_EXACT_CSV');
  output('G2_UNCHANGED_REOPEN_EXACT_PLAN_AND_CSV');

  const own=harness(),first=scopes(data.before),sid=first[0].surface;
  reopen(own.session,first);const manual={surface:sid,ids:[first[0].ids[0]]};own.session.addScope(manual);
  own.select(data.deleted);reopen(own.session,scopes(data.deleted));
  assert.ok(own.session.scopes.some(s=>JSON.stringify(s)===JSON.stringify(manual)),'G2_MANUAL_SCOPE_PRESERVED');
  output('G2_MANUAL_SCOPE_PRESERVED');
  own.session.removeScope(0);own.newContext();
  assert.deepEqual(own.session.scopes,[],'G2_CONTEXT_CLEARS_SCOPES');
  output('G2_CONTEXT_CLEARS_SCOPES');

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
  // sourceSurface is what the withdrawn #560 entry passed; main ignores it.
  const open=observed=>env.CuttingWorkspace.open({workspace,references:real.host.references,
    sourceSurface:1,scopes:scopes(observed)});
  let dialogSession=open(data.before);assert.equal((await dialogSession.calculate()).status,'COMPLETE');
  document.getElementById('cuttingDialog').close();await Promise.resolve();real.select(data.deleted);
  dialogSession=open(data.deleted);
  assert.ok(hasStale(await dialogSession.calculate()),'G2_DIALOG_REOPEN_REPORTS_SCOPE_STALE');
  removeStale(dialogSession,data.removed);
  assert.equal((await dialogSession.calculate()).status,'COMPLETE','G2_DIALOG_EXPLICIT_RESELECT_COMPLETE');
  assert.ok(later.every(l=>dialogSession.scopes.some(s=>JSON.stringify(s)===JSON.stringify(l)))&&stale(dialogSession,data.removed).length===0,
    'G2_DIALOG_SCOPES_ARE_CURRENT');
  output('G2_DIALOG_REOPEN_REPORTS_SCOPE_STALE');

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
  assert.equal('sourceSurface' in calls[0],false,'G2_APP_NO_SOURCE_OWNER');
  assert.deepEqual(plain(calls[0].scopes),later,'G2_APP_PASSES_EXACT_CURRENT_SCOPE');
  output('G2_APP_NO_SOURCE_OWNER');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
