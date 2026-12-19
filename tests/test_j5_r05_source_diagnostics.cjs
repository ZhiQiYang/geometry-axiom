/* J5: the ten S1 cases from PR #472 are copied byte-for-byte below. */
/* Actual native fixtures; mocked DOM/async delivery tests do not claim browser coverage. */
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const S=require(process.env.GEOMETRY_SOURCE_INSPECTOR_JS||'../geometry-web/source-inspector.js');
const P=require('../geometry-web/project-store.js');
const T=require('../geometry-web/timber-supports.js')(require('../geometry-web/timber-schedule.js'));
const fixtures=require('./fixtures/model_snapshot_schedule.json'),clone=x=>JSON.parse(JSON.stringify(x));
const sample=()=>clone(fixtures.ordinary[0]),tick=()=>new Promise(r=>setImmediate(r));
const graph=data=>S.index(data),live=e=>{const g=clone(e.snapshot);g.live=true;delete g.timberReferences;return g;};
const result=(e,current=live(e))=>({baseline:graph(e.snapshot),packageBaseline:graph(e.packageSnapshot),packageSourceSha:e.record.result.source_sha256,graph:graph(current),context:{id:'snapshot-project'}});
const derive=(e,current)=>S.deriveModelSchedule(e.record,result(e,current),T,P);
const gate=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};};
const until=async predicate=>{for(let n=0;n<200&&!predicate();n++)await new Promise(r=>setTimeout(r,1));assert.ok(predicate(),'asynchronous native snapshot cycle must finish');};

// 真 bridge／ordinary-plan producer：來源、重建與逐 byte 比對命令見
// fixtures/r05_source_checks.provenance.md。
const sourceFixtures=require('./fixtures/r05_source_checks.json');
const sourceSample=()=>clone(sourceFixtures.single);
const checks=(e,current=e.live)=>{
  const schedule=derive(e,current);
  assert.ok(schedule.sourceChecks,'R05_F4B_SOURCE_CHECKS_PRESENT');
  return schedule.sourceChecks;
};
const localStatuses=row=>row.localIncarnationComparison.map(x=>[x.kind,x.id,x.status]);

test('R05_F4B_NATIVE_DIAGNOSTIC_ROWS: native two-root checks are readonly, not physical identity',()=>{
  const e=sourceSample(),before=JSON.stringify(e),s=derive(e,e.live),c=checks(e);
  assert.equal(c.purpose,'source-diagnostics','R05_F4B_DIAGNOSTIC_ONLY');
  assert.equal(c.scopeProof,'unverified','R05_F4B_SCOPE_NOT_INVENTED');
  assert.equal(c.physicalSameness,'unverified','R05_F4B_NO_PHYSICAL_IDENTITY');
  assert.equal(c.rows.length,1,'R05_F4B_ONE_CHECK_PER_ROW');
  const r=c.rows[0];assert.deepEqual(r.timberRoot,{kind:'timber',id:0});
  assert.deepEqual(r.placementRoot,{kind:'placement',id:0});
  assert.deepEqual(localStatuses(r),[['timber',0,'same-mark'],['placement',0,'same-mark']],'R05_F4B_LOCAL_TWO_ROOTS');
  assert.equal(r.definition,'consistent','R05_F4B_ROOT_DEFINITION');
  assert.equal(r.effectiveValues,'consistent','R05_F4B_ROOT_VALUE');
  assert.equal(r.exactSupport,'consistent','R05_F4B_EXACT_SUPPORT');
  assert.equal(r.sourceContent.contentStatus,'consistent','R05_F4B_SOURCE_CLOSURE');
  assert.equal(JSON.stringify(e),before,'R05_F4B_READONLY');
  const plain=clone(s);delete plain.sourceChecks;
  assert.equal(S.modelScheduleCSV(s,T),S.modelScheduleCSV(plain,T),'R05_F4B_CSV_BYTES_UNCHANGED');
});
test('R05_F4B_EQUAL_DISTINCT_ROOTS: two ordinary timbers stay two diagnostics and two rows',()=>{
  const e=clone(sourceFixtures.independent),s=derive(e,e.live),c=checks(e);
  assert.deepEqual(s.rows.map(r=>[r.id,r.A,r.B,r.L]),[[0,27,33,4000],[4,27,33,4000]]);
  assert.deepEqual(c.rows.map(r=>r.timberRoot.id),[0,4],'R05_F4B_NO_DIMENSION_DEDUP');
  assert.notEqual(c.rows[0].localIncarnationComparison[0].saved,c.rows[1].localIncarnationComparison[0].saved);
  assert.equal(c.rows[1].localIncarnationComparison[1].status,'same-mark');
});
test('R05_F4B_OLD_MODEL_UNKNOWN: no retroactive pins and historical CSV remains usable',()=>{
  const e=sample(),s=derive(e),c=checks(e,live(e));
  assert.equal(s.rows.length,1);assert.equal(s.identityContinuity,'unknown');
  assert.deepEqual(localStatuses(c.rows[0]),[['timber',0,'unknown'],['placement',0,'unknown']],'R05_F4B_NO_BACKFILLED_PIN');
  assert.equal(c.rows[0].definition,'consistent');assert.ok(S.modelScheduleCSV(s,T).includes('"4000"'));
});
test('R05_F4B_LOCAL_IDENTITY: activation, placement and same-id recreation are separate checks',()=>{
  const e=sourceSample(),off=clone(e.live);off.identityLedger.active=false;
  assert.deepEqual(localStatuses(checks(e,off).rows[0]),[['timber',0,'inactive'],['placement',0,'inactive']],'R05_F4B_ACTIVE_LEDGER_REQUIRED');
  const moved=clone(e.live);moved.nodes.find(n=>n.key==='placement:0').incarnation='f'.repeat(32)+':1';
  assert.deepEqual(localStatuses(checks(e,moved).rows[0]),[['timber',0,'same-mark'],['placement',0,'replaced']],'R05_F4B_PLACEMENT_PIN_REQUIRED');
  const recreated=checks(e,sourceFixtures.recreated.live).rows[0];
  assert.equal(recreated.localIncarnationComparison[0].status,'replaced','R05_F4B_RECREATE_NOT_CONTINUOUS');
  assert.equal(recreated.definition,'consistent');assert.equal(recreated.effectiveValues,'consistent');
});
test('R05_F4B_SEPARATE_AXES: real same-value source change cannot pass definition checks',()=>{
  const e=sourceSample(),r=checks(e,sourceFixtures.sameValueDifferentSource.live).rows[0];
  assert.equal(r.localIncarnationComparison[0].status,'same-mark');
  assert.equal(r.definition,'changed','R05_F4B_DEFINITION_NOT_VALUE');
  assert.equal(r.effectiveValues,'consistent','R05_F4B_VALUE_INDEPENDENT');
  assert.equal(r.sourceContent.contentStatus,'changed','R05_F4B_CLOSURE_CHANGE');
  const changed=clone(e.live);changed.nodes.find(n=>n.key==='timber:0').valueFingerprint='a'.repeat(64);
  const valueOnly=checks(e,changed).rows[0];assert.equal(valueOnly.definition,'consistent');
  assert.equal(valueOnly.effectiveValues,'changed','R05_F4B_VALUE_NOT_DEFINITION');
});
test('R05_F4B_TYPED_SOURCE_CLOSURE: referenced closure is checked beyond the two roots',()=>{
  const e=sourceSample(),changed=clone(e.live);changed.nodes.find(n=>n.key==='boundary:1').definitionFingerprint='b'.repeat(64);
  const r=checks(e,changed).rows[0];assert.equal(r.definition,'consistent');assert.equal(r.effectiveValues,'consistent');
  assert.equal(r.sourceContent.contentStatus,'changed','R05_F4B_CLOSURE_NOT_ROOT_ONLY');
  const edges=clone(e.live);edges.edges.find(x=>x.from==='timber:0').field='altered-field';
  assert.equal(checks(e,edges).rows[0].sourceContent.contentStatus,'changed','R05_F4B_TYPED_EDGE_CHECKED');
});
test('R05_F4B_SUPPORT_AXIS: exact native endpoint changes do not hide behind opaque pins',()=>{
  const e=sourceSample(),changed=clone(e.live);changed.timberSupports.entries[0].start.relation.edgeIndex=2;
  const r=checks(e,changed).rows[0];assert.equal(r.definition,'consistent');assert.equal(r.effectiveValues,'consistent');
  assert.equal(r.exactSupport,'changed','R05_F4B_SUPPORT_NOT_ROOT_HASH');
  const unknown=clone(e.live);unknown.timberSupports.entries[0].start={status:'unknown',relation:null};
  assert.equal(checks(e,unknown).rows[0].exactSupport,'unchecked','R05_F4B_UNKNOWN_SUPPORT_NOT_EQUAL');
  const reordered=clone(e.live);reordered.timberSupports.entries[0].start.relation.source={id:1,kind:'boundary'};
  assert.equal(checks(e,reordered).rows[0].exactSupport,'consistent','R05_F4B_SUPPORT_KEY_ORDER_IRRELEVANT');
});
test('R05_F4B_INCOMPLETE_READ: incomplete or missing facts never certify equal source',()=>{
  const e=sourceSample(),partial=clone(e.live);partial.complete=false;
  const r=checks(e,partial).rows[0];
  for(const field of ['definition','effectiveValues','exactSupport'])assert.equal(r[field],'unchecked','R05_F4B_COMPLETE_NATIVE_REQUIRED:'+field);
  const missing=clone(partial);missing.nodes=missing.nodes.filter(n=>n.key!=='timber:0');
  const m=checks(e,missing).rows[0];assert.equal(m.definition,'missing','R05_F4B_MISSING_ROOT');
  assert.equal(m.effectiveValues,'missing');assert.equal(m.localIncarnationComparison[0].status,'unknown','R05_F4B_PARTIAL_NOT_ABSENT');
  const completeMissing=clone(e.live);completeMissing.nodes=completeMissing.nodes.filter(n=>n.key!=='timber:0');
  completeMissing.timberSupports.entries=[];
  assert.equal(checks(e,completeMissing).rows[0].localIncarnationComparison[0].status,'absent','R05_F4B_ABSENT_REQUIRES_COMPLETE_READ');

  // 模擬兩端均為角材面的回覆形狀（不是新原生夾具）。先確認有根時一致，
  // 再只移除 live placement；兩端支承及其目標角材仍在。
  const faces=clone(sourceFixtures.independent);
  for(const entry of faces.snapshot.timberSupports.entries){
    for(const [end,face,normal] of [['start','START',1],['finish','END',-1]]){
      const {surface,stop}=entry[end].relation;
      entry[end].relation={kind:'timber-face',source:{kind:'timber',id:entry.id===0?4:0},
        localFace:face,normalWorld:[normal,0,0],owner:null,surface,stop};
    }
  }
  faces.snapshot.timberReferences.timberSupports=clone(faces.snapshot.timberSupports);
  const withoutPlacement=faces.live;
  withoutPlacement.timberSupports=clone(faces.snapshot.timberSupports);
  assert.equal(withoutPlacement.complete,true);
  assert.equal(checks(faces,withoutPlacement).rows[0].exactSupport,'consistent');
  withoutPlacement.nodes=withoutPlacement.nodes.filter(n=>n.key!=='placement:0');
  const row=checks(faces,withoutPlacement).rows[0];
  assert.equal(row.definition,'missing');
  assert.equal(row.exactSupport,'unchecked','R05_F4B_EXACT_SUPPORT_REQUIRES_PLACEMENT');
});
test('R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED: a present key whose node kind/id differs is not a typed root',()=>{
  // P472-1：沿用上一測的兩端角材面回覆形狀（明示反事實，不是新原生夾具）。
  // baseline 與 live 都涵蓋：placement 根錯 id／錯 kind／缺根都不得判一致。
  const faces=clone(sourceFixtures.independent);
  for(const entry of faces.snapshot.timberSupports.entries){
    for(const [end,face,normal] of [['start','START',1],['finish','END',-1]]){
      const {surface,stop}=entry[end].relation;
      entry[end].relation={kind:'timber-face',source:{kind:'timber',id:entry.id===0?4:0},
        localFace:face,normalWorld:[normal,0,0],owner:null,surface,stop};
    }
  }
  faces.snapshot.timberReferences.timberSupports=clone(faces.snapshot.timberSupports);
  faces.live.timberSupports=clone(faces.snapshot.timberSupports);
  const variant=(side,mode)=>{
    const e=clone(faces),data=side==='baseline'?e.snapshot:e.live;
    for(const rootKey of ['placement:0','timber:0']){
      const node=data.nodes.find(n=>n.key===rootKey);
      if(mode==='wrong-id:'+rootKey)node.id='99';
      if(mode==='wrong-kind:'+rootKey)node.kind=rootKey==='placement:0'?'beam':'placement';
      if(mode==='numeric-id:'+rootKey)node.id=0;
      if(mode==='wrong-key:'+rootKey)node.key=rootKey.replace(':0',':99');
      if(mode==='absent:'+rootKey)data.nodes=data.nodes.filter(n=>n.key!==rootKey);
    }
    return checks(e,e.live).rows[0];
  };
  const valid=variant('live','valid');
  for(const field of ['definition','effectiveValues','exactSupport'])assert.equal(valid[field],'consistent','R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED:valid:'+field);
  assert.equal(valid.sourceContent.contentStatus,'consistent','R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED:valid:sourceContent');
  // 兩端的角材根身分矛盾維持整張拒絕，不降級成可供計量的局部料單。
  for(const side of ['baseline','live'])for(const mode of ['wrong-id','wrong-kind','numeric-id','wrong-key','absent'])
    assert.throws(()=>variant(side,mode+':timber:0'),/角材/,'R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED:'+side+':'+mode+':timber:0:rejected');
  for(const side of ['baseline','live'])for(const rootKey of ['placement:0'])
    for(const mode of ['wrong-id','wrong-kind','numeric-id','wrong-key','absent']){
      const r=variant(side,mode+':'+rootKey),label='R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED:'+side+':'+mode+':'+rootKey;
      assert.equal(r.definition,'missing',label+':definition');
      assert.equal(r.effectiveValues,'missing',label+':effectiveValues');
      assert.equal(r.exactSupport,'unchecked',label+':exactSupport');
      assert.notEqual(r.sourceContent.contentStatus,'consistent',label+':sourceContent');
      if(!['absent','wrong-key'].includes(mode)){
        assert.equal(r.sourceContent.status,'unknown',label+':typedSourceStatus');
        assert.equal(r.sourceContent.contentStatus,'unchecked',label+':typedSourceContent');
        assert.deepEqual(r.sourceContent.changes,[{key:rootKey,kind:'identity-unknown'}],label+':typedSourceIdentity');
      }
    }
});
test('R05_F4B_NO_MERGE_AUTHORITY: repeated saved representations remain independent',()=>{
  const a=sourceSample(),b=clone(a);b.record.id='separate-saved-view';b.record.name='Another view';
  const x=derive(a,a.live),y=derive(b,b.live);checks(a);checks(b);
  assert.equal(x.rows.length+y.rows.length,2,'R05_F4B_REPRESENTATIONS_NOT_AUTO_MERGED');
  for(const s of [x,y]){assert.equal(s.sourceChecks.physicalSameness,'unverified');
    assert.equal(Object.hasOwn(s,'itemKey'),false);assert.equal(Object.hasOwn(s,'takeoffSet'),false);}
});

// These cases exercise the real product API. Mutated graph nodes are explicit
// counterfactual responses, never labelled as newly generated native fixtures.
function diagnosticFaceSample(){
  const e=clone(sourceFixtures.independent);
  for(const entry of e.snapshot.timberSupports.entries){
    for(const [end,face,normal] of [['start','START',1],['finish','END',-1]]){
      const {surface,stop}=entry[end].relation;
      entry[end].relation={kind:'timber-face',source:{kind:'timber',id:entry.id===0?4:0},
        localFace:face,normalWorld:[normal,0,0],owner:null,surface,stop};
    }
  }
  e.snapshot.timberReferences.timberSupports=clone(e.snapshot.timberSupports);
  e.live.timberSupports=clone(e.snapshot.timberSupports);
  return e;
}

test('J5_R05_LOCAL_TYPED_ROOT: malformed baseline/current roots never certify the same mark',()=>{
  const good=diagnosticFaceSample();
  assert.equal(checks(good).rows[0].localIncarnationComparison[1].status,'same-mark','J5_R05_TYPED_POSITIVE_CONTROL');
  for(const side of ['baseline','live'])for(const mode of ['wrong-id','wrong-kind','numeric-id','wrong-key','absent']){
    const e=clone(good),data=side==='baseline'?e.snapshot:e.live;
    const node=data.nodes.find(n=>n.key==='placement:0');
    if(mode==='wrong-id')node.id='99';
    if(mode==='wrong-kind')node.kind='beam';
    if(mode==='numeric-id')node.id=0;
    if(mode==='wrong-key')node.key='placement:99';
    if(mode==='absent')data.nodes=data.nodes.filter(n=>n.key!=='placement:0');
    const label='J5_R05_LOCAL_TYPED_ROOT:'+side+':'+mode;
    const before=JSON.stringify(e),s=derive(e,e.live),r=checks(e).rows[0];
    // R57(3): a complete current read with a genuinely absent key is absent.
    // Missing baseline evidence or a self-contradictory current node is unknown.
    const expected=side==='live'&&mode==='absent'?'absent':'unknown';
    assert.equal(r.localIncarnationComparison[1].status,expected,label);
    assert.equal(r.definition,'missing',label+':definition');
    assert.equal(r.effectiveValues,'missing',label+':values');
    assert.equal(r.exactSupport,'unchecked',label+':support');
    if(side==='live')assert.notEqual(s.identityContinuity,'proved',label+':summary');
    assert.equal(JSON.stringify(e),before,label+':readonly');
  }
});

test('J5_R05_LEDGER_TYPED_GRAPH: true native nodes must match key/kind/string-id before continuous',()=>{
  const L=require('../geometry-web/identity-ledger.js'),e=diagnosticFaceSample();
  const select=rows=>rows.find(r=>r.kind==='placement'&&r.id===0);
  assert.equal(select(L.judgeRoots(e.record.sourceIdentity,graph(e.live))).status,'continuous','J5_R05_LEDGER_POSITIVE');
  for(const mode of ['wrong-id','wrong-kind','numeric-id','wrong-key']){
    const current=clone(e.live),node=current.nodes.find(n=>n.key==='placement:0');
    // The ledger receives the graph directly here, before support parsing.
    if(mode==='wrong-id')node.id='99';
    if(mode==='wrong-kind')node.kind='beam';
    if(mode==='numeric-id')node.id=0;
    if(mode==='wrong-key')node.key='placement:99';
    const native={data:current,nodes:new Map(current.nodes.map(n=>[n.key,n]))};
    assert.equal(select(L.judgeRoots(e.record.sourceIdentity,native)).status,'unknown','J5_R05_LEDGER_TYPED_GRAPH:'+mode);
  }
  for(const field of ['complete','live'])for(const missing of [false,true]){
    const current=clone(e.live);current[field]=false;
    if(missing)current.nodes=current.nodes.filter(n=>n.key!=='placement:0');
    const marker='J5_R05_LEDGER_NATIVE_READ:'+field+':'+(missing?'missing':'present');
    assert.equal(select(L.judgeRoots(e.record.sourceIdentity,graph(current))).status,'unknown',marker);
    assert.equal(derive(e,current).identityContinuity,'unknown',marker+':summary');
    assert.equal(checks(e,current).rows[0].localIncarnationComparison[1].status,'unknown',marker+':local');
  }
  const absent=clone(e.live);absent.nodes=absent.nodes.filter(n=>n.key!=='placement:0');
  assert.equal(select(L.judgeRoots(e.record.sourceIdentity,{data:absent,nodes:new Map(absent.nodes.map(n=>[n.key,n]))})).status,'absent','J5_R05_R57_ABSENT');
});

test('J5_R05_FIXTURE_ORIGINAL_BYTES: the historical native fixture is unchanged',()=>{
  const raw=fs.readFileSync(require.resolve('./fixtures/r05_source_checks.json'));
  assert.equal(raw.length,79573,'J5_R05_FIXTURE_BYTES');
  assert.equal(require('node:crypto').createHash('sha256').update(raw).digest('hex'),
    'b0aad00d5aa04091f548a469e662b07b702254e16b8d50530ac3d88d21e47bc4','J5_R05_FIXTURE_SHA256');
});

// These are explicit invalid native responses, not regenerated native fixtures.
// A read failure is different from R57's valid, manually selectable unknown.
function sourceReadFault(mode){
  const data=clone(sourceFixtures.single.live),node=data.nodes.find(n=>n.key==='placement:0');
  if(mode==='wrong-kind')node.kind='boundary';
  if(mode==='wrong-id')node.id='99';
  if(mode==='numeric-id')node.id=0;
  if(mode==='wrong-key')node.key='placement:99';
  if(mode==='incomplete')data.complete=false;
  if(mode==='not-live')data.live=false;
  return {data,nodes:new Map(data.nodes.map(n=>[n.key,n]))};
}
const readFaultModes=['wrong-kind','wrong-id','numeric-id','wrong-key','incomplete','not-live'];
const placementIdentity=()=>({schema:'model-source-identity/1',roots:[clone(sourceFixtures.single.record.sourceIdentity.roots.find(r=>r.kind==='placement'))]});

test('R05_S1_INVALID_READ_CANNOT_PREVIEW: unreadable roots cannot use the manual unknown path',()=>{
  const L=require('../geometry-web/identity-ledger.js'),identity=placementIdentity();
  const valid=L.judgeRoots(identity,sourceReadFault('valid'));
  assert.equal(valid[0].status,'continuous');
  assert.equal(L.previewAllowed(valid),true,'R05_S1_VALID_CONTINUOUS_PREVIEW');
  const legacy=clone(identity);legacy.roots[0].incarnation=null;
  const unknown=L.judgeRoots(legacy,sourceReadFault('valid'));
  assert.equal(unknown[0].status,'unknown');
  assert.equal(L.previewAllowed(unknown),true,'R05_S1_LEGACY_UNKNOWN_STILL_MANUAL');
  const missing=sourceReadFault('valid');missing.nodes.delete('placement:0');
  const absent=L.judgeRoots(identity,missing);
  assert.equal(absent[0].status,'absent');
  assert.equal(L.previewAllowed(absent),false,'R05_S1_ABSENT_REQUIRES_DECISION');
  for(const decision of ['retarget','remove'])assert.equal(L.previewAllowed(absent.map(r=>({...r,decision}))),true,'R05_S1_VALID_ABSENT_DECISION:'+decision);
  for(const mode of readFaultModes)for(const mark of ['same','replaced','conflict']){
    const current=sourceReadFault(mode),node=current.data.nodes.find(n=>n.id==='0'&&n.key.startsWith('placement:'))||current.data.nodes.find(n=>n.key==='placement:0');
    if(mark==='replaced')node.incarnation='f'.repeat(32)+':1';
    if(mark==='conflict')current.nodes.set('placement:88',{key:'placement:88',kind:'placement',id:'88',incarnation:identity.roots[0].incarnation});
    const before=JSON.stringify([identity,current.data]),judged=L.judgeRoots(identity,current);
    assert.equal(judged[0].status,'unknown','R05_S1_FAULT_IS_NOT_A_SIXTH_STATUS:'+mode+':'+mark);
    for(const decision of [undefined,'retarget','remove']){
      const roots=judged.map(r=>({...r,...(decision?{decision}:{})}));
      assert.equal(L.previewAllowed(roots),false,'R05_S1_INVALID_READ_PREVIEW:'+mode+':'+mark+':'+decision);
    }
    assert.equal(JSON.stringify([identity,current.data]),before,'R05_S1_PREVIEW_CHECK_READONLY');
  }
});

test('R05_S1_INVALID_READ_CANNOT_CONFIRM: unchanged unknown marks cannot hide a late read fault',()=>{
  const L=require('../geometry-web/identity-ledger.js'),legacy=placementIdentity();
  legacy.roots[0].incarnation=null;
  const reviewed=L.judgeRoots(legacy,sourceReadFault('valid'));
  assert.equal(reviewed[0].status,'unknown');
  assert.deepEqual(L.confirmIdentity(reviewed,L.judgeRoots(legacy,sourceReadFault('valid'))),{ok:true},'R05_S1_VALID_UNKNOWN_CONFIRM');
  for(const mode of readFaultModes){
    const current=sourceReadFault(mode),before=JSON.stringify([legacy,current.data]),late=L.judgeRoots(legacy,current);
    assert.equal(late[0].status,'unknown');
    assert.equal(late[0].currentIncarnation,mode==='wrong-key'?null:reviewed[0].currentIncarnation,'R05_S1_OBSERVED_MARK_LATE_FAULT:'+mode);
    assert.equal(L.confirmIdentity(reviewed,late).ok,false,'R05_S1_INVALID_READ_CONFIRM:'+mode);
    assert.equal(L.confirmIdentity(late,reviewed).ok,false,'R05_S1_INVALID_REVIEW_CANNOT_CONFIRM:'+mode);
    assert.equal(L.confirmIdentity(late,late).ok,false,'R05_S1_MATCHING_FAULTS_CANNOT_CONFIRM:'+mode);
    assert.equal(JSON.stringify([legacy,current.data]),before,'R05_S1_CONFIRM_CHECK_READONLY');
  }
});

test('R05_S1_READ_FAULT_MESSAGE: invalid reads request another read, not retarget or remove',async()=>{
  const L=require('../geometry-web/identity-ledger.js');
  const source=fs.readFileSync(require.resolve('../geometry-web/model-update-app.js'),'utf8');
  const start=source.indexOf('  function createController(current) {');
  const end=source.indexOf('  function ensureDialog() {',start);
  assert.ok(start>=0&&end>start,'R05_S1_SHIPPED_CONTROLLER_PRESENT');
  const controller=source.slice(start,end);
  function harness(mode){
    const graph=sourceReadFault(['legacy','absent'].includes(mode)?'valid':mode),identity=placementIdentity();
    if(mode==='legacy')identity.roots[0].incarnation=null;
    if(mode==='absent'){
      graph.nodes.delete('placement:0');
      graph.data.nodes=graph.data.nodes.filter(n=>n.key!=='placement:0');
    }
    const current={ledgerActive:true,before:{sourceIdentity:identity}};
    const unexpected=()=>assert.fail('R05_S1_UNEXPECTED_PRODUCER_OR_COMMIT');
    const env={IdentityLedger:L,current,ModelUpdate:{create:options=>options},
      hostState:()=>({}),record:()=>null,readIdentityGraph:async()=>graph,
      withDecisions:roots=>roots,readPinnedSource:unexpected,fetch:unexpected,
      ReferenceWorkspace:{updateSpaceModel:unexpected},
      GeometryProject:{validateSpaceModel:unexpected,sha:unexpected}};
    return {current,hooks:vm.runInNewContext(controller+'\ncreateController(current);',env)};
  }
  const next={input:{mode:'plan',placement_id:0},source:{boundary_id:0}},fault=harness('wrong-kind');
  await assert.rejects(fault.hooks.inspectIdentity(next),error=>{
    assert.match(error.message,/來源讀取.*重新.*檢查/,'R05_S1_READ_FAULT_MESSAGE_REQUESTS_REREAD');
    assert.doesNotMatch(error.message,/移除|改指/,'R05_S1_READ_FAULT_MESSAGE_NO_INVALID_DECISION');
    return true;
  });
  assert.equal(fault.current.builtIdentity,undefined,'R05_S1_READ_FAULT_NO_NEW_PIN');
  const absent=harness('absent');
  await assert.rejects(absent.hooks.inspectIdentity(next),/有來源已不存在、已重建或衝突。請明確移除或改指後再預覽。/,'R05_S1_VALID_ABSENT_MESSAGE_RETAINED');
  assert.equal(absent.current.builtIdentity,undefined);
  const legacy=harness('legacy'),value=await legacy.hooks.inspectIdentity(next);
  assert.equal(value.schema,'geometry-model-update-candidate/2');
  assert.equal(legacy.current.builtIdentity.roots[0].incarnation,sourceReadFault('valid').nodes.get('placement:0').incarnation,'R05_S1_VALID_UNKNOWN_STILL_MANUAL');
});
