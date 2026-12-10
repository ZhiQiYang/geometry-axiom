'use strict';
/* R13 shipped data owner + independent Python/Fraction oracle. Node only. */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const fs=require('node:fs');
const path=require('node:path');
const P=require('../geometry-web/project-store.js');
const clone=value=>structuredClone(value);
const ROOT=path.resolve(__dirname,'..');
const CONTRACT=require('./oracles/r13_e1_contract.json');
const stateCase=id=>CONTRACT.stateCases.find(row=>row.id===id).expected;
function owner(){
  assert.ok(P.Features.Reconstruction,'R13_REGISTERED_OWNER');
  return process.env.GEOMETRY_R13_DATA_SOURCE ? require(process.env.GEOMETRY_R13_DATA_SOURCE) : P.Features.Reconstruction;
}
function kernel(){
  owner();
  return require(process.env.GEOMETRY_R13_VALUES_SOURCE || '../geometry-core/reconstruction-values.js');
}
const basis=key=>({kind:key==='bottom'||key==='top'?'world-z':'distance',note:key==='bottom'||key==='top'?'本案世界 Z 基準，已人工核對':''});
function created(name='客廳') {const R=owner();return R.edit(R.empty(),{type:'create',name});}
function input(value,fields){
  return owner().edit(value,{type:'edit',id:value.records[0].id,
    fields:Object.fromEntries(Object.entries(fields).map(([key,raw])=>[key,{raw:String(raw),unit:'mm',basis:basis(key)}]))});
}
function confirm(value,field){return owner().edit(value,{type:'confirm',id:value.records[0].id,field});}
function ready(options={}) {
  let value=input(created(),{bottom:options.bottom??'0',height:options.height??'2700'});
  value=confirm(confirm(value,'bottom'),'height');
  if(options.wallThickness!==undefined){value=input(value,{wallThickness:options.wallThickness});value=confirm(value,'wallThickness');}
  return value;
}
function record(value){return value.records[0];}
function model(value,id='model-r13'){
  const plan=owner().plan(value,record(value).id);
  return {id,name:'明選高度模型',source:{kind:'scene',placement_id:1,boundary_id:1,scene_hash:'a'.repeat(64)},
    input:{mode:'plan',placement_id:1,base_scene:'boundary 1 outline 0,0 4000,0 4000,3000 0,3000\nplacement 1 on boundary 1 origin 0 0 0 u +x v +y\n',
      settings:{bottom:plan.bottom,height:plan.height,wall_thickness:plan.wallThickness,edges:[0,1,2,3],floor:'boundary',ceiling:'boundary',holes:'none'},obstacles:[]},
    result:{source_sha256:'a'.repeat(64),summary:{bottom:plan.bottom,top:plan.bottom+plan.height,volume_mm3:String(4000n*3000n*BigInt(plan.height))}}};
}
async function reviewed(){const R=owner(),value=ready(),saved=model(value);value.reviews.push(await R.makeReview(value,record(value).id,saved));return {R,value,saved,review:value.reviews[0]};}
const rejection=(fn,marker)=>assert.throws(fn,undefined,marker);

test('R13_OWNER finite attachment is registered without native geometry capability',()=>{
  const R=owner();assert.equal(R.KIND,'reconstruction-data');assert.equal(R.SCHEMA,'reconstruction-data/1');assert.equal(R.CAPABILITY,R.SCHEMA);
  const core=path.join(ROOT,'geometry-core/reconstruction-values.js');
  assert.ok(fs.existsSync(core)&&!fs.existsSync(path.join(ROOT,'geometry-web/reconstruction-values.js')),'R13_CORE_LOCATION');
  const runtime=process.env.GEOMETRY_R13_RUNTIME_SOURCE||path.join(ROOT,'geometry-web/runtime_version.py');
  const probe=spawnSync(process.env.PYTHON||'python3',['-B','-c',[
    'import base64,json,runpy,sys',
    'from pathlib import Path',
    'runtime=runpy.run_path(sys.argv[1]); root=Path(sys.argv[2])',
    "route='/kernel/reconstruction-values.js'; target=runtime['application_assets'](root).get(route)",
    "static=runtime['static_files'](root).get(route)",
    "result={'target':str(target.relative_to(root)) if target else None,'static':str(static.relative_to(root)) if static else None}",
    'if target is not None and static is not None:',
    " snapshot=runtime['RuntimeSnapshot'](root)",
    " result['assetBytes']=base64.b64encode(snapshot.assets[route]).decode('ascii')",
    " result['staticBytes']=base64.b64encode(snapshot.static[route]).decode('ascii')",
    'print(json.dumps(result))',
  ].join('\n'),runtime,ROOT],{cwd:ROOT,encoding:'utf8',maxBuffer:128*1024});
  assert.equal(probe.status,0,'R13_CORE_RUNTIME '+(probe.stderr||probe.error?.message||''));
  const publicAsset=JSON.parse(probe.stdout);
  assert.equal(publicAsset.target,'geometry-core/reconstruction-values.js','R13_CORE_ROUTE');
  assert.equal(publicAsset.static,'geometry-core/reconstruction-values.js','R13_CORE_STATIC_ROUTE');
  const expectedBytes=fs.readFileSync(core);
  assert.deepEqual(Buffer.from(publicAsset.assetBytes,'base64'),expectedBytes,'R13_CORE_ASSET_EXACT_BYTES');
  assert.deepEqual(Buffer.from(publicAsset.staticBytes,'base64'),expectedBytes,'R13_CORE_STATIC_EXACT_BYTES');
  const index=fs.readFileSync(path.join(ROOT,'geometry-web/index.html'),'utf8'),script='<script src="kernel/reconstruction-values.js"></script>';
  assert.equal(index.split(script).length,2,'R13_CORE_SCRIPT_ROUTE');
  assert.ok(index.indexOf(script)<index.indexOf('<script src="reconstruction-data.js"></script>'),'R13_CORE_SCRIPT_BEFORE_HOST');
  assert.ok(!index.includes('<script src="reconstruction-values.js"></script>'),'R13_CORE_NO_WEB_SCRIPT');
  const empty=R.empty();assert.deepEqual(empty,{schema:R.SCHEMA,nextId:1,nextRevision:1,records:[],reviews:[]});R.validate(empty);
  assert.ok(P.readerCapabilities([]).includes(R.CAPABILITY),'R13_READER_CAPABILITY');
  rejection(()=>P.sceneCapabilities('requires reconstruction-data/1\n'),'R13_PROJECT_ONLY_CAPABILITY');
});

test('R13_RAW incomplete observations retain their exact strings and do not become confirmations',()=>{
  const R=owner();let value=created('高度未量測');
  value=input(value,{bottom:'-',height:'尚未量測',top:'',wallThickness:'0.1'});
  assert.equal(record(value).fields.bottom.raw,'-','R13_RAW_UNCHANGED');
  assert.equal(record(value).fields.height.raw,'尚未量測');
  assert.equal(record(value).fields.wallThickness.raw,'0.1');
  for(const field of Object.values(record(value).fields))assert.equal(field.confirmation,null,'R13_RAW_NOT_CONFIRMATION');
  R.validate(value);rejection(()=>R.plan(value,record(value).id),'R13_NO_UNKNOWN_PLAN');
  assert.equal(record(created()).fields.height.raw,'','R13_NO_INITIAL_HEIGHT');
  assert.equal(record(created()).fields.wallThickness.raw,'','R13_NO_INITIAL_THICKNESS');
});

test('R13_DECIMAL exact mm and cm reject approximation, unsupported grammar and out-of-range values',()=>{
  const K=kernel();
  for(const [raw,unit,positive,expected] of [['0.1','cm',true,1],['27.0','cm',true,270],['-0.1','cm',false,-1],['10000000.0','cm',false,100000000],['-100000000','mm',false,-100000000]])
    assert.equal(K.decimal(raw,unit,positive),expected,'R13_EXACT_DECIMAL');
  for(const [raw,unit,positive] of [['0.01','cm',false],['1.1','mm',false],['1e3','mm',false],['1,000','mm',false],['1/2','cm',false],['','mm',false],['-','mm',false],['0','mm',true],['-1','mm',true],['100000001','mm',false],['-100000001','mm',false],['1','m',false],['9007199254740993','mm',false]])
    rejection(()=>K.decimal(raw,unit,positive),'R13_EXACT_REJECTION '+raw+' '+unit);
  assert.deepEqual(K.solve(0,2700,null),{index:2,value:2700});
  assert.deepEqual(K.solve(null,2700,2600),{index:0,value:-100});
  assert.deepEqual(K.solve(-100,null,2600),{index:1,value:2700});
  assert.equal(K.solve(null,null,2700),null);assert.equal(K.solve(0,2700,2700),null);
  rejection(()=>K.solve(100000000,1,null),'R13_SUM_RANGE');rejection(()=>K.solve(0,2700,2701),'R13_SUM_CONFLICT');
});

test('R13_ORACLE independent Fraction scan checks every generated observation and rejects altered witnesses',()=>{
  const run=spawnSync(process.env.PYTHON||'python3',[path.join(__dirname,'oracles/r13_height_oracle.py'),'--vectors'],{cwd:ROOT,encoding:'utf8',maxBuffer:4*1024*1024});
  assert.equal(run.status,0,run.stderr||run.error?.message);const scan=JSON.parse(run.stdout);
  assert.equal(scan.report.vectors,1734,'R13_ORACLE_EXACT_SCAN');assert.deepEqual(scan.report.violations,[]);
  assert.equal(scan.report.checkerMutation.rejected,1734,'R13_ORACLE_INDEPENDENT_NEGATIVE_CONTROL');
  assert.deepEqual(scan.report.checkerMutation.survived,[]);
  const R=owner();
  for(const row of scan.cases){
    let value=created();const id=record(value).id;
    const fields=Object.fromEntries(Object.entries(row.raw).map(([field,raw])=>[field,{raw,unit:row.unit,basis:basis(field)}]));
    value=R.edit(value,{type:'edit',id,fields});
    for(const field of ['bottom','height','top'].filter(field=>field!==row.missing))value=confirm(value,field);
    const before=clone(value),proposal=R.derivation(record(value));
    assert.equal(proposal?.field,row.missing,'R13_ORACLE_UNIQUE_FIELD');assert.equal(proposal?.value,row.expected,'R13_ORACLE_EXACT_VALUE');
    assert.deepEqual(value,before,'R13_DERIVATION_READ_ONLY');assert.equal(record(value).fields[row.missing].confirmation,null);
    value=R.edit(value,{type:'confirm-derived',id,field:row.missing});
    assert.equal(record(value).fields[row.missing].confirmation.value,row.expected,'R13_DERIVED_EXPLICIT_CONFIRM');
    const plan=R.plan(value,id);
    assert.equal(plan.bottom+plan.height,record(value).fields.top.confirmation.value,'R13_PLAN_COORDINATE_RELATION');
  }
});

test('R13_DERIVE an entered third field is never overwritten and only two direct confirmations can derive',()=>{
  const R=owner();const merelyEntered=input(created(),{bottom:'0',height:'2700',top:''});
  assert.equal(R.derivation(record(merelyEntered)),null,'R13_UNCONFIRMED_INPUT_NOT_DERIVED');
  rejection(()=>R.edit(merelyEntered,{type:'confirm-derived',id:record(merelyEntered).id,field:'top'}),'R13_DERIVATION_REQUIRES_DIRECT_CONFIRMATIONS');
  let value=ready();value=input(value,{top:'2701'});
  assert.equal(R.derivation(record(value)),null,'R13_ENTERED_THIRD_NOT_OVERWRITTEN');
  rejection(()=>R.plan(value,record(value).id),'R13_CONFLICT_BLOCKS_PLAN');assert.equal(record(value).fields.top.raw,'2701');
  value=input(ready(),{top:''});value=R.edit(value,{type:'confirm-derived',id:record(value).id,field:'top'});
  value=input(value,{height:''});assert.equal(R.derivation(record(value)),null,'R13_NO_DERIVED_CHAIN');
  rejection(()=>R.edit(value,{type:'confirm-derived',id:record(value).id,field:'height'}),'R13_NO_DERIVED_CHAIN_CONFIRM');
});

test('R13_DATUM observation confirmation is distinct from World Z adoption and derivation',()=>{
  const R=owner();let value=created();const id=record(value).id;
  value=R.edit(value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'unknown',note:''}}}});
  assert.doesNotThrow(()=>{value=confirm(value,'bottom');},'R13_UNKNOWN_BASIS_OBSERVATION_CONFIRMABLE');
  assert.equal(record(value).fields.bottom.confirmation.value,0,'R13_UNKNOWN_BASIS_OBSERVATION_CONFIRMABLE');
  value=confirm(input(value,{height:'2700'}),'height');
  rejection(()=>R.plan(value,id),'R13_DATUM_REQUIRED');
  let adoptable;try{R.plan(value,id);adoptable=true;}catch(_){adoptable=false;}
  assert.deepEqual({confirmed:record(value).fields.bottom.confirmation!==null,adoptable},stateCase('confirm-unknown-position'),'R13_E1_UNKNOWN_BASIS_STATE_TABLE');
  value=R.edit(value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'world-z',note:''}}}});
  assert.doesNotThrow(()=>{value=confirm(value,'bottom');assert.equal(R.plan(value,id).bottom,0);},'R13_TYPED_WORLD_BASIS_SUFFICIENT');
  assert.deepEqual({confirmed:record(value).fields.bottom.confirmation!==null,adoptable:R.plan(value,id).bottom===0},stateCase('confirm-world-position-empty-note'),'R13_E1_TYPED_BASIS_STATE_TABLE');
  rejection(()=>R.edit(value,{type:'confirm-derived',id,field:'top'}),'R13_DERIVED_DATUM_REQUIRED');
  value=input(value,{top:''});value=R.edit(value,{type:'confirm-derived',id,field:'top'});assert.equal(record(value).fields.top.confirmation.value,2700);
});

test('R13_E1_TABLE executable grammar table has an independent Fraction checker and a forged-expectation control',()=>{
  const K=kernel();assert.equal(CONTRACT.schema,'r13-e1-contract-oracle/2');assert.equal(CONTRACT.decimalCases.length,45,'R13_E1_TABLE_EXACT_ROWS');
  const run=spawnSync(process.env.PYTHON||'python3',[path.join(__dirname,'oracles/r13_height_oracle.py'),'--contract'],{cwd:ROOT,encoding:'utf8'});
  assert.equal(run.status,0,'R13_E1_TABLE_CHECKER '+run.stderr);const report=JSON.parse(run.stdout);
  assert.deepEqual(report.violations,[],'R13_E1_TABLE_ORACLE_VALID');
  assert.equal(report.checkerMutation.rejected,45,'R13_E1_TABLE_NEGATIVE_CONTROL');assert.deepEqual(report.checkerMutation.survived,[]);
  for(const row of CONTRACT.decimalCases){
    let observed;try{observed={accepted:true,value:K.decimal(row.raw,row.unit,row.positive)};}catch(error){observed={accepted:false,error:error.code};}
    assert.deepEqual(observed,row.expected,'R13_E1_DECIMAL_'+row.id);
    if(typeof row.raw==='string'){
      let value;assert.doesNotThrow(()=>{value=owner().edit(created(),{type:'edit',id:'rd-1',fields:{bottom:{raw:row.raw,unit:row.unit==='mm'||row.unit==='cm'?row.unit:null,basis:{kind:'unknown',note:''}}}});},'R13_E1_RAW_WITH_UNKNOWN_UNIT_'+row.id);
      assert.equal(record(value).fields.bottom.raw,row.raw,'R13_E1_INVALID_RAW_PRESERVED_'+row.id);
    }
  }
});

test('R13_E1_UNITS new fields require an explicit unit; the empty target of a derivation does not',()=>{
  const R=owner(),fresh=created(),expected=stateCase('create');
  for(const [key,field] of Object.entries(record(fresh).fields)){
    assert.equal(field.raw,expected.raw,'R13_E1_INITIAL_RAW');assert.equal(field.unit,expected.unit,'R13_E1_NO_IMPLICIT_MM');
    assert.equal(field.confirmation,expected.confirmation,'R13_E1_INITIAL_CONFIRMATION');
    assert.equal(field.basis.kind,key==='bottom'||key==='top'?expected.positionBasis:expected.distanceBasis,'R13_E1_INITIAL_BASIS');
  }
  let value=R.edit(fresh,{type:'edit',id:record(fresh).id,fields:{height:{raw:'2700'}}});
  assert.throws(()=>confirm(value,'height'),error=>error.code==='EXACT_DECIMAL_UNIT','R13_E1_UNIT_REQUIRED_FOR_CONFIRMATION');
  value=input(ready(),{top:''});value=R.edit(value,{type:'edit',id:record(value).id,fields:{top:{unit:null}}});
  const targetUnit=stateCase('derived-target-unit-unselected');
  // D51c: two direct confirmations derive the single blank field; the result is kept as integer mm, so no target unit is needed.
  let next=null;
  assert.doesNotThrow(()=>{next=R.edit(value,{type:'confirm-derived',id:record(value).id,field:'top'});},'R13_E1_DERIVED_UNIT_OPTIONAL');
  const derived=record(next).fields.top;
  assert.equal(derived.confirmation!==null,targetUnit.confirmed,'R13_E1_DERIVED_UNIT_OPTIONAL_CONFIRMED');
  assert.equal(derived.confirmation.kind,targetUnit.kind,'R13_E1_DERIVED_UNIT_OPTIONAL_KIND');
  assert.ok(Number.isInteger(derived.confirmation.value),'R13_E1_DERIVED_UNIT_OPTIONAL_INTEGER_MM');
  assert.equal(derived.confirmation.value,targetUnit.value,'R13_E1_DERIVED_UNIT_OPTIONAL_VALUE');
  assert.equal(derived.unit,targetUnit.unit,'R13_E1_DERIVED_UNIT_NOT_GUESSED');
  for(const row of CONTRACT.derivationBasisCases){
    let draft=created();const id=record(draft).id;
    draft=R.edit(draft,{type:'edit',id,fields:Object.fromEntries(Object.entries(row.raw).map(([key,raw])=>[key,{raw,unit:row.unit,basis:key===row.unknown?{kind:'unknown',note:'同名文字不能建立坐標轉換'}:basis(key)}]))});
    for(const field of ['bottom','height','top'].filter(key=>key!==row.missing))draft=confirm(draft,field);
    if(row.expected.accepted)assert.equal(R.derivation(record(draft)).value,row.expected.value,'R13_E1_DERIVATION_'+row.id);
    else assert.throws(()=>R.derivation(record(draft)),error=>error.code===row.expected.error,'R13_E1_DERIVATION_BASIS_'+row.id);
  }
});

test('R13_E1_SCOPE missing or unreviewed fields are explicit and confirmed top is only a human check',async()=>{
  const R=owner();let value=ready(),id=record(value).id,plan=R.plan(value,id),wanted=stateCase('bottom-height-only');
  assert.equal(plan.completeness,wanted.completeness,'R13_E1_SUBSET_NOT_FULL_REVIEW');
  assert.deepEqual(plan.checks,wanted.checks,'R13_E1_NO_INVENTED_TOP_CHECK');assert.deepEqual(plan.omitted,wanted.omitted,'R13_E1_MISSING_FIELDS_EXPLICIT');
  value=input(value,{top:'2700'});plan=R.plan(value,id);wanted=stateCase('top-known-unconfirmed-wall-empty');
  assert.equal(plan.completeness,wanted.completeness);assert.deepEqual(plan.omitted,wanted.omitted,'R13_E1_UNCONFIRMED_TOP_EXPLICIT');
  value=R.edit(value,{type:'edit',id,fields:{top:{basis:{kind:'unknown',note:'尚未確定是否同一零點'}}}});value=confirm(value,'top');plan=R.plan(value,id);
  wanted=stateCase('top-confirmed-unknown-basis');assert.deepEqual(plan.checks,wanted.checks);assert.deepEqual(plan.omitted,wanted.omitted,'R13_E1_UNKNOWN_TOP_BASIS_NOT_ADOPTED');
  value=input(value,{top:'2700',wallThickness:'137'});value=confirm(confirm(value,'top'),'wallThickness');plan=R.plan(value,id);wanted=stateCase('all-four-confirmed');
  assert.equal(plan.completeness,wanted.completeness,'R13_E1_ALL_CONFIRMATIONS_REQUIRED');assert.deepEqual(plan.omitted,wanted.omitted);
  assert.deepEqual(plan.checks.map(row=>row.field),wanted.checkFields,'R13_E1_TOP_CHECKED');assert.deepEqual(plan.fields.map(row=>row.field),wanted.supplyFields,'R13_E1_TOP_NOT_A_SETTING');
  const saved=model(value),review=await R.makeReview(value,id,saved);
  assert.equal(review.completeness,plan.completeness);assert.deepEqual(review.scope[0].omitted,[]);
  assert.equal(review.scope[0].checks[0].purpose,'human-review','R13_E1_TOP_ONLY_HUMAN_REVIEW');
  assert.equal(review.scope[0].checks[0].value,2700);assert.ok(!review.scope[0].uses.some(use=>use.field==='top'),'R13_E1_TOP_NEVER_SUPPLIES_SETTING');
  assert.ok(!Object.hasOwn(saved.input.settings,'top'),'R13_E1_PRODUCER_TOP_UNCHANGED');
  const bad=input(value,{top:'2701'});rejection(()=>R.plan(bad,id),'R13_E1_CONTRADICTORY_TOP_BLOCKED');
  // D51a / D51b / R58b: an observation that cannot be parsed has no value (D51c 公理層.md:1016); it is retained and
  // explicitly omitted, is not a third comparable value and cannot veto the confirmed bottom/height subset.
  // 字面合法但不可確認的值（2700.1、100000001…）有精確值，屬下方 B570-01 的矛盾組，不在這裡。
  for(const [raw,code] of [['?','EXACT_DECIMAL_LITERAL'],['非法頂高','EXACT_DECIMAL_LITERAL'],['2,700','EXACT_DECIMAL_LITERAL'],
      ['1e3','EXACT_DECIMAL_LITERAL'],['abc','EXACT_DECIMAL_LITERAL'],[' ','EXACT_DECIMAL_LITERAL']]){
    const invalid=input(value,{top:raw}),before=clone(invalid);let subset;
    assert.doesNotThrow(()=>{subset=R.plan(invalid,id);},'R13_549_15_INVALID_TOP_DEFINED_SUBSET '+raw);
    assert.deepEqual(invalid,before,'R13_549_15_RAW_AND_CONFIRMATIONS_UNCHANGED');
    assert.equal(subset.bottom,0);assert.equal(subset.height,2700);assert.equal(subset.wallThickness,137);
    assert.equal(subset.completeness,'defined-subset','R13_549_15_NOT_FULL_REVIEW');
    assert.deepEqual(subset.omitted,[{field:'top',reason:'invalid-value',detail:code}],'R13_549_15_INVALID_REASON');
    assert.deepEqual(subset.checks,[],'R13_549_15_INVALID_TOP_NOT_CHECKED');
    assert.ok(!subset.fields.some(field=>field.field==='top'),'R13_549_15_INVALID_TOP_NOT_ADOPTED');
    assert.throws(()=>confirm(invalid,'top'),error=>error.code===code,'R13_549_15_INVALID_TOP_CANNOT_CONFIRM');
    assert.equal(R.derivation(record(invalid)),null,'R13_549_15_ENTERED_INVALID_TOP_NOT_DERIVED_OVER');
    assert.throws(()=>R.edit(invalid,{type:'confirm-derived',id,field:'top'}),error=>error.code==='R13_NO_UNIQUE_DERIVATION','R13_549_15_INVALID_TOP_NOT_REPLACED_BY_DERIVATION');
    const savedSubset=model(invalid),receipt=await R.makeReview(invalid,id,savedSubset),withReview=clone(invalid);
    withReview.reviews.push(receipt);
    assert.deepEqual(await R.verifyReviews(withReview,[savedSubset]),withReview,'R13_549_15_REVIEW_REOPENS');
    assert.deepEqual(receipt.scope[0].snapshot,record(invalid),'R13_549_15_RAW_IN_REVIEW');
    assert.deepEqual(receipt.scope[0].omitted,subset.omitted,'R13_549_15_WRITER_READER_SAME_REASON');
    for(const reason of ['needs-review','missing-value']){
      const forged=clone(withReview);forged.reviews[0].scope[0].omitted[0].reason=reason;
      assert.throws(()=>R.validate(forged),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_549_15_INVALID_REASON_CANNOT_BE_HIDDEN');
    }
    const forged=clone(withReview),field=record(forged).fields.top;
    field.confirmation={kind:'direct',value:2700,revision:field.revision,input:{raw:field.raw,unit:field.unit,basis:clone(field.basis),source:clone(field.source)}};
    assert.throws(()=>R.validate(forged),error=>error.code===code,'R13_549_15_FORGED_INVALID_CONFIRMATION_REJECTED');
  }
  const unknownUnit=R.edit(input(value,{top:'2700'}),{type:'edit',id,fields:{top:{unit:null}}}),beforeUnknown=clone(unknownUnit);
  assert.deepEqual(R.plan(unknownUnit,id).omitted,[{field:'top',reason:'needs-review',detail:'unit-unconfirmed'}],'R13_549_15_UNIT_UNCONFIRMED_NOT_GUESSED');
  assert.throws(()=>confirm(unknownUnit,'top'),error=>error.code==='EXACT_DECIMAL_UNIT','R13_549_15_UNSELECTED_UNIT_CANNOT_CONFIRM');
  assert.deepEqual(unknownUnit,beforeUnknown,'R13_549_15_UNKNOWN_UNIT_RAW_PRESERVED');
  for(const raw of ['2699','2701']){
    const conflict=input(value,{top:raw}),before=clone(conflict);
    assert.throws(()=>R.plan(conflict,id),error=>error.code==='SUM_CONFLICT','R13_549_15_COMPARABLE_CONFLICT_BLOCKED');
    assert.deepEqual(conflict,before,'R13_549_15_CONFLICT_PRESERVES_ALL_VALUES');
  }
  // B570-01。D51c（公理層.md:1016）以精確十進位值換算：字面合法、單位已選的原字串有精確值，只是不可確認作幾何入值
  // （不是整數 mm，或超出 D1 範圍）。D51c（:1020）三個已提供值矛盾時保留三者、列出矛盾並阻擋相關採用；
  // I63a（:1931）只以精確值檢查相容性，不自定容差。所以它照樣參與「底高＋高度＝頂高」的精確比較：
  // 差 0.1 mm 與差 1 mm 同樣是矛盾，不能改列「非法值」放行。寫入端（plan、makeReview）與讀取端（validate、verifyReviews）一致。
  const topInput=(raw,unit,kind='world-z')=>R.edit(value,{type:'edit',id,fields:{top:{raw,unit,basis:{...basis('top'),kind}}}});
  const donor=input(value,{top:'?'}),savedDonor=model(donor),donorReceipt=await R.makeReview(donor,id,savedDonor);
  for(const [raw,unit,code] of [['2700.1','mm','EXACT_INTEGER_MM'],['270.05','cm','EXACT_INTEGER_MM'],['100000001','mm','EXACT_DOMAIN'],
      ['-0.5','mm','EXACT_INTEGER_MM'],['2699.9','mm','EXACT_INTEGER_MM'],['-100000001','mm','EXACT_DOMAIN'],
      // 浮點會把這個差當成 0（2700.00000000000000001 與 2700 是同一個 double）；精確值仍是矛盾。
      ['2700.00000000000000001','mm','EXACT_INTEGER_MM']]){
    const conflict=topInput(raw,unit),before=clone(conflict),tag=' '+raw+' '+unit;
    assert.throws(()=>R.plan(conflict,id),error=>error.code==='SUM_CONFLICT','R13_B570_01_EXACT_UNCONFIRMABLE_TOP_CONFLICT_BLOCKED'+tag);
    await assert.rejects(()=>R.makeReview(conflict,id,savedDonor),error=>error.code==='SUM_CONFLICT','R13_B570_01_WRITER_MAKES_NO_REVIEW'+tag);
    assert.deepEqual(conflict,before,'R13_B570_01_CONFLICT_PRESERVES_ALL_VALUES'+tag);
    assert.equal(record(conflict).fields.top.raw,raw,'R13_B570_01_RAW_NOT_ROUNDED'+tag);
    assert.throws(()=>confirm(conflict,'top'),error=>error.code===code,'R13_B570_01_UNCONFIRMABLE_TOP_STILL_CANNOT_CONFIRM'+tag);
    // 讀取端：修正前的寫入端對這筆資料產出的核對列（頂高列為非法值）不能開；它其實與另兩值矛盾。
    const filed=clone(conflict),scope=clone(donorReceipt.scope[0]);
    scope.snapshot=clone(record(conflict));scope.revision=scope.snapshot.revision;scope.omitted=[{field:'top',reason:'invalid-value',detail:code}];
    filed.reviews.push({...clone(donorReceipt),scope:[scope]});
    assert.throws(()=>R.validate(filed),error=>error.code==='SUM_CONFLICT','R13_B570_01_READER_REJECTS_CONFLICT_FILED_AS_INVALID'+tag);
    await assert.rejects(()=>R.verifyReviews(filed,[savedDonor]),error=>error.code==='SUM_CONFLICT','R13_B570_01_READER_DOES_NOT_OPEN_CONFLICT_FILED_AS_INVALID'+tag);
  }
  // 精確相等不是矛盾：小數寫法或 cm 只要精確等於底高＋高度，維持原行為（未確認列需複核；可確認為 2700）。
  for(const [raw,unit] of [['2700.0','mm'],['270.0','cm'],['+2700.000','mm'],['270','cm']]){
    const equal=topInput(raw,unit),tag=' '+raw+' '+unit;let subset;
    assert.doesNotThrow(()=>{subset=R.plan(equal,id);},'R13_B570_01_EXACT_EQUAL_TOP_NOT_CONFLICT'+tag);
    assert.deepEqual(subset.omitted,[{field:'top',reason:'needs-review',detail:'unconfirmed'}],'R13_B570_01_EXACT_EQUAL_TOP_STAYS_NEEDS_REVIEW'+tag);
    const checked=R.plan(confirm(equal,'top'),id);
    assert.deepEqual(checked.checks.map(row=>row.value),[2700],'R13_B570_01_EXACT_EQUAL_TOP_CONFIRMS_2700'+tag);
    assert.equal(checked.completeness,'selected-scope-reviewed','R13_B570_01_EXACT_EQUAL_TOP_FULL_SCOPE'+tag);
  }
  // 單位未選（R58 :2801 不假設為 mm）或基準未知（D51c :1018 不同基準不得相減；I63a :1931 相減的位置須可比較）時無從比較：
  // 同一個 2700.1 維持不擋，逐欄列出原因。
  assert.deepEqual(R.plan(topInput('2700.1',null),id).omitted,[{field:'top',reason:'needs-review',detail:'unit-unconfirmed'}],'R13_B570_01_UNIT_UNSELECTED_NOT_COMPARED');
  assert.deepEqual(R.plan(topInput('2700.1','mm','unknown'),id).omitted,[{field:'top',reason:'invalid-value',detail:'EXACT_INTEGER_MM'}],'R13_B570_01_UNKNOWN_BASIS_NOT_SUBTRACTED');
});

test('R13_E1_SCOPE_FORGERY review completeness, omitted reasons and top confirmation cannot be forged',async()=>{
  const R=owner();let value=ready(),id=record(value).id,saved=model(value);value.reviews.push(await R.makeReview(value,id,saved));
  assert.equal(value.reviews[0].completeness,'defined-subset','R13_E1_SCOPE_BASELINE_SUBSET');
  for(const mutate of [v=>v.reviews[0].completeness='selected-scope-reviewed',v=>v.reviews[0].scope[0].omitted.pop(),
    v=>v.reviews[0].scope[0].omitted[0].reason='needs-review',v=>v.reviews[0].scope[0].omitted[0].detail='unconfirmed',
    v=>v.reviews[0].scope[0].checks.push({field:'top',revision:record(v).revision,value:2700,purpose:'human-review',confirmationSha256:'a'.repeat(64)})]){
    const bad=clone(value);mutate(bad);await assert.rejects(async()=>{R.validate(bad);await R.verifyReviews(bad,[saved]);},undefined,'R13_E1_SCOPE_RECOMPUTED');
  }
  value=input(ready(),{top:'2700',wallThickness:'137'});value=confirm(confirm(value,'top'),'wallThickness');saved=model(value);value.reviews.push(await R.makeReview(value,id,saved));
  for(const mutate of [v=>v.reviews[0].scope[0].checks=[],v=>v.reviews[0].scope[0].checks[0].value++,
    v=>v.reviews[0].scope[0].checks[0].purpose='setting',v=>v.reviews[0].scope[0].checks[0].confirmationSha256='f'.repeat(64)]){
    const bad=clone(value);mutate(bad);await assert.rejects(async()=>{R.validate(bad);await R.verifyReviews(bad,[saved]);},undefined,'R13_E1_TOP_CHECK_RECOMPUTED');
  }
});

test('R13_REVISIONS rename and no-op preserve revisions; changed inputs clear only affected confirmations',()=>{
  const R=owner();let value=input(ready(),{top:''});value=R.edit(value,{type:'confirm-derived',id:record(value).id,field:'top'});
  const before=clone(value),id=record(value).id;
  value=R.edit(value,{type:'edit',id,name:'新的名稱'});assert.equal(value.nextRevision,before.nextRevision,'R13_RENAME_NO_REVISION');
  assert.equal(record(value).revision,record(before).revision);assert.deepEqual(record(value).fields,record(before).fields);
  const same=R.edit(value,{type:'edit',id,name:'新的名稱',fields:{height:{raw:'2700',unit:'mm',basis:basis('height')}}});
  assert.deepEqual(same,value,'R13_NOOP_NO_REVISION');
  value=input(value,{height:'2800'});assert.equal(record(value).fields.height.confirmation,null,'R13_INVALIDATE_CHANGED_CONFIRMATION');
  assert.equal(record(value).fields.top.confirmation,null,'R13_INVALIDATE_DEPENDENT_DERIVATION');
  assert.deepEqual(record(value).fields.bottom,record(before).fields.bottom,'R13_KEEP_UNCHANGED_FIELD');
  assert.ok(value.nextRevision>before.nextRevision);assert.equal(record(value).fields.height.revision,record(value).revision);
});

test('R13_FORGED_CONFIRMATION values, raw inputs, revisions and derivation evidence are revalidated',()=>{
  const R=owner();let value=input(ready(),{top:''});value=R.edit(value,{type:'confirm-derived',id:record(value).id,field:'top'});
  for(const mutate of [v=>record(v).fields.height.confirmation.value++,v=>record(v).fields.height.raw='2800',v=>record(v).fields.height.confirmation.revision++,
    v=>record(v).fields.height.confirmation.input.unit='cm',v=>record(v).fields.top.confirmation.value++,
    v=>record(v).fields.top.confirmation.inputs[0].revision++,v=>record(v).fields.top.confirmation.inputs[0].value++,
    v=>record(v).fields.top.confirmation.relation='sum/999']){
    const bad=clone(value);mutate(bad);rejection(()=>R.validate(bad),'R13_CONFIRMATION_RECOMPUTED');
  }
});

test('R13_PLAN copies only effective explicit values, keeps missing thickness null and never supplies a default',async()=>{
  const R=owner();let value=ready({bottom:'-100',height:'2700'}),plan=R.plan(value,record(value).id);
  assert.equal(plan.bottom,-100);assert.equal(plan.height,2700);assert.equal(plan.wallThickness,null,'R13_NULL_THICKNESS');
  assert.deepEqual(plan.fields.map(x=>x.field).sort(),['bottom','height']);
  for(const raw of ['', '-', '0', '0.1']){const bad=input(value,{height:raw});rejection(()=>R.plan(bad,record(bad).id),'R13_NO_DEFAULT_HEIGHT');}
  for(const [raw,reason,detail] of [['100','needs-review','unconfirmed'],['0','invalid-value','EXACT_DOMAIN'],
      ['-1','invalid-value','EXACT_DOMAIN'],['0.1','invalid-value','EXACT_INTEGER_MM'],['?','invalid-value','EXACT_DECIMAL_LITERAL']]){
    const pending=input(value,{wallThickness:raw}),before=clone(pending);let subset;
    assert.doesNotThrow(()=>{subset=R.plan(pending,record(pending).id);},'R13_549_16_PENDING_WALL_DEFINED_SUBSET '+raw);
    assert.deepEqual(pending,before,'R13_549_16_RAW_AND_CONFIRMATIONS_UNCHANGED');
    assert.equal(subset.wallThickness,null,'R13_549_16_PENDING_WALL_NOT_ADOPTED');
    assert.deepEqual(subset.fields.map(field=>field.field),['bottom','height'],'R13_549_16_ONLY_CONFIRMED_SUPPLY');
    assert.equal(subset.completeness,'defined-subset','R13_549_16_NOT_FULL_REVIEW');
    assert.deepEqual(subset.omitted,[{field:'top',reason:'missing-value',detail:'empty'},
      {field:'wallThickness',reason,detail}],'R13_549_16_PENDING_WALL_REASON');
    const savedSubset=model(pending),receipt=await R.makeReview(pending,record(pending).id,savedSubset),withReview=clone(pending);
    withReview.reviews.push(receipt);
    assert.deepEqual(await R.verifyReviews(withReview,[savedSubset]),withReview,'R13_549_16_REVIEW_REOPENS');
    assert.deepEqual(receipt.scope[0].snapshot,record(pending),'R13_549_16_RAW_IN_REVIEW');
    assert.deepEqual(receipt.scope[0].omitted,subset.omitted,'R13_549_16_WRITER_READER_SAME_REASON');
    const forged=clone(withReview);forged.reviews[0].scope[0].omitted.pop();
    assert.throws(()=>R.validate(forged),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_549_16_PENDING_WALL_CANNOT_DISAPPEAR');
    if(reason==='invalid-value'){
      assert.throws(()=>confirm(pending,'wallThickness'),error=>error.code===detail,'R13_549_16_INVALID_WALL_CANNOT_CONFIRM');
      const forged=clone(withReview),field=record(forged).fields.wallThickness;
      field.confirmation={kind:'direct',value:100,revision:field.revision,input:{raw:field.raw,unit:field.unit,basis:clone(field.basis),source:clone(field.source)}};
      assert.throws(()=>R.validate(forged),error=>error.code===detail,'R13_549_16_FORGED_INVALID_WALL_CONFIRMATION_REJECTED');
    }
  }
  const unknownUnit=R.edit(input(value,{wallThickness:'100'}),{type:'edit',id:record(value).id,fields:{wallThickness:{unit:null}}});
  assert.deepEqual(R.plan(unknownUnit,record(unknownUnit).id).omitted.at(-1),{field:'wallThickness',reason:'needs-review',detail:'unit-unconfirmed'},'R13_549_16_UNSELECTED_UNIT_NOT_GUESSED');
  assert.equal(R.plan(unknownUnit,record(unknownUnit).id).wallThickness,null,'R13_549_16_NO_IMPLICIT_WALL_UNIT');
  assert.throws(()=>confirm(unknownUnit,'wallThickness'),error=>error.code==='EXACT_DECIMAL_UNIT','R13_549_16_UNSELECTED_UNIT_CANNOT_CONFIRM');
  value=input(value,{wallThickness:'100'});
  value=confirm(value,'wallThickness');plan=R.plan(value,record(value).id);assert.equal(plan.wallThickness,100);
  assert.deepEqual(plan.fields.map(x=>x.field).sort(),['bottom','height','wallThickness']);
});

test('R13_SCHEMA closed shapes reject unknown versions, unsupported sources and runtime claims',()=>{
  const R=owner(),value=ready();
  for(const mutate of [v=>v.schema='reconstruction-data/2',v=>v.token='runtime-token',v=>record(v).kind='rc-column',
    v=>record(v).frame='second-editable-frame',v=>record(v).fields.height.extra=true,v=>record(v).fields.height.source={kind:'drawing'},
    v=>record(v).fields.height.basis={kind:'world-z',note:'distance is not a coordinate'},v=>v.nextRevision=record(v).fields.height.revision,
    v=>v.nextId=1,v=>v.records.push(clone(v.records[0]))]){
    const bad=clone(value);mutate(bad);rejection(()=>R.validate(bad),'R13_CLOSED_SCHEMA');
  }
});

test('R13_CAPACITY uses scalar and UTF-8 limits and rejects before changing the source value',()=>{
  const R=owner();let value=created();const id=record(value).id;
  value=input(value,{height:'😀'.repeat(64)});R.validate(value);assert.equal(record(value).fields.height.raw,'😀'.repeat(64),'R13_SCALAR_LIMIT');
  const exactLimits=R.edit(value,{type:'edit',id,name:'😀'.repeat(24),fields:{bottom:{basis:{kind:'unknown',note:'😀'.repeat(256)}}}});
  assert.equal(record(exactLimits).name,'😀'.repeat(24),'R13_UTF8_NAME_EXACT_LIMIT');
  assert.equal(record(exactLimits).fields.bottom.basis.note,'😀'.repeat(256),'R13_DATUM_SCALAR_EXACT_LIMIT');
  const before=clone(value);
  rejection(()=>input(value,{height:'😀'.repeat(65)}),'R13_RAW_CAPACITY');
  rejection(()=>input(value,{height:'\ud800'}),'R13_LONE_HIGH_SURROGATE_REJECTED');
  rejection(()=>input(value,{height:'\udc00'}),'R13_LONE_LOW_SURROGATE_REJECTED');
  rejection(()=>R.edit(value,{type:'edit',id,name:'😀'.repeat(25)}),'R13_UTF8_SUPPLEMENTARY_NAME_CAPACITY');
  rejection(()=>R.edit(value,{type:'edit',id,name:'測'.repeat(33)}),'R13_UTF8_NAME_CAPACITY');
  rejection(()=>R.edit(value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'world-z',note:'😀'.repeat(257)}}}}),'R13_DATUM_CAPACITY');
  assert.deepEqual(value,before,'R13_CAPACITY_ZERO_WRITE');
  let full=R.empty();for(let i=0;i<256;i++)full=R.edit(full,{type:'create',name:'R'+i});
  assert.equal(full.records.length,256);rejection(()=>R.edit(full,{type:'create',name:'overflow'}),'R13_RECORD_CAPACITY');
  const forged=clone(value);forged.reviews=Array(65).fill({});rejection(()=>R.validate(forged),'R13_REVIEW_CAPACITY');
});

test('R13_HIGHWATER undo branches preserve used identity and revision numbers without rewriting old content',()=>{
  const R=owner(),before=created(),later=input(before,{height:'2700'}),withSecond=R.edit(later,{type:'create',name:'第二間'});
  const restored=R.preserveHighwater(before,withSecond);
  assert.deepEqual(restored.records,before.records,'R13_RESTORE_ORIGINAL_CONTENT');
  assert.equal(restored.nextId,withSecond.nextId,'R13_ID_HIGHWATER');assert.equal(restored.nextRevision,withSecond.nextRevision,'R13_REVISION_HIGHWATER');
  const branch=R.edit(restored,{type:'create',name:'新分支'});assert.notEqual(branch.records.at(-1).id,withSecond.records.at(-1).id,'R13_NO_BRANCH_ID_REUSE');
  const changed=input(restored,{height:'2800'});assert.ok(record(changed).fields.height.revision>=withSecond.nextRevision,'R13_NO_BRANCH_REVISION_REUSE');
  assert.deepEqual(before,created(),'R13_PURE_TRANSITION');
});

test('R13_REVIEW binds the complete model and the fields actually used without changing geometry',async()=>{
  const {R,value,saved,review}=await reviewed(),before=clone(saved);
  assert.equal(review.modelId,saved.id);assert.equal(review.completeness,'defined-subset','R13_E1_SCOPE_BASELINE_SUBSET');assert.equal(review.scope.length,1);
  assert.equal(review.scope[0].recordId,record(value).id);assert.equal(R.reviewStatus(value,review),'current');
  assert.deepEqual(review.scope[0].uses.map(x=>x.field).sort(),['bottom','height']);
  const checked=await R.verifyReviews(value,[saved]);assert.deepEqual(checked,value);assert.deepEqual(saved,before,'R13_REVIEW_NO_GEOMETRY_WRITE');
  const bad=clone(saved);bad.input.settings.height=2800;await assert.rejects(()=>R.makeReview(value,record(value).id,bad),undefined,'R13_REVIEW_ACTUAL_SUPPLY');
});

test('R13_REVIEW_STALE affected input changes age the review; names and unrelated records do not',async()=>{
  const {R,value,saved,review}=await reviewed(),id=record(value).id;
  const renamed=R.edit(value,{type:'edit',id,name:'名稱更正'});assert.equal(R.reviewStatus(renamed,renamed.reviews[0]),'current','R13_RENAME_REVIEW_CURRENT');
  const added=R.edit(value,{type:'create',name:'無關房間'});assert.equal(R.reviewStatus(added,added.reviews[0]),'current','R13_UNRELATED_REVIEW_CURRENT');
  const changed=input(value,{height:'2800'});assert.equal(R.reviewStatus(changed,changed.reviews[0]),'stale','R13_CHANGED_REVIEW_STALE');
  const checked=await R.verifyReviews(changed,[saved]);assert.deepEqual(checked,changed,'R13_HISTORICAL_REVIEW_RETAINED');assert.deepEqual(review,value.reviews[0]);
});

test('R13_MISSING deletion keeps a sticky loss marker; same-looking data does not silently restore review',async()=>{
  const {R,value,saved}=await reviewed(),before=clone(saved);const deleted=R.edit(value,{type:'delete',id:record(value).id});
  assert.equal(deleted.reviews[0].scope[0].missing,true,'R13_DELETE_MISSING_SAME_STEP');assert.equal(R.reviewStatus(deleted,deleted.reviews[0]),'missing');
  assert.deepEqual({recordAbsent:deleted.records.length===0,missingMarker:deleted.reviews[0].scope[0].missing,modelUnchanged:JSON.stringify(saved)===JSON.stringify(before)},stateCase('delete-reviewed-record'),'R13_E1_DELETE_STATE_TABLE');
  const returned=clone(deleted);returned.records=clone(value.records);R.validate(returned);
  assert.equal(R.reviewStatus(returned,returned.reviews[0]),'missing','R13_MISSING_STICKY');
  const old=clone(deleted);old.reviews[0].scope[0].missing=false;const repaired=await R.verifyReviews(old,[saved]);
  assert.equal(repaired.reviews[0].scope[0].missing,true,'R13_ISOLATED_LOAD_MISSING_MARK');
  assert.equal(old.reviews[0].scope[0].missing,false,'R13_LOAD_CANDIDATE_ONLY');
});

test('R13_MODEL_WRITERS require explicit review release for changed models and remove review with deleted model',async()=>{
  const {R,value,saved}=await reviewed(),changed=clone(saved);changed.input.settings.height=2800;
  rejection(()=>R.reconcileModels(value,[saved],[changed],{releaseModelIds:[]}),'R13_MODEL_CHANGE_REQUIRES_RELEASE');
  const released=R.reconcileModels(value,[saved],[changed],{releaseModelIds:[saved.id]});assert.deepEqual(released.reviews,[],'R13_EXPLICIT_RELEASE');
  const removed=R.reconcileModels(value,[saved],[],{releaseModelIds:[]});assert.deepEqual(removed.reviews,[],'R13_MODEL_DELETE_REMOVES_REVIEW');
  assert.deepEqual(R.reconcileModels(value,[saved],[clone(saved)],{releaseModelIds:[]}),value,'R13_UNCHANGED_MODEL_KEEPS_REVIEW');
});

test('R13_REVIEW_FORGERY recomputes hashes, source, supply and retained confirmation evidence',async()=>{
  const {R,value,saved}=await reviewed();
  for(const mutate of [v=>v.reviews[0].sourceSha256='f'.repeat(64),v=>v.reviews[0].inputSha256='f'.repeat(64),
    v=>v.reviews[0].resultSha256='f'.repeat(64),v=>v.reviews[0].scope[0].uses[0].value++,
    v=>v.reviews[0].scope[0].uses[0].confirmationSha256='f'.repeat(64),v=>v.reviews[0].scope[0].snapshot.fields.height.confirmation.value++]){
    const bad=clone(value);mutate(bad);await assert.rejects(async()=>{R.validate(bad);await R.verifyReviews(bad,[saved]);},undefined,'R13_REVIEW_RECOMPUTED');
  }
  await assert.rejects(()=>R.verifyReviews(value,[]),undefined,'R13_REVIEW_MISSING_MODEL_REJECTED');
  for(const mutate of [m=>m.source.scene_hash='b'.repeat(64),m=>m.input.settings.ceiling='none',m=>m.result.summary.top++]){
    const bad=clone(saved);mutate(bad);await assert.rejects(()=>R.verifyReviews(value,[bad]),undefined,'R13_FULL_MODEL_PIN');
  }
});

test('R13_NATIVE confirmed plan values reach the actual native producer and verify against the independent solid oracle',()=>{
  const R=owner();assert.ok(process.env.GEOMETRY_MODEL_BASE,'R13_NATIVE_MODEL_BASE_REQUIRED');
  const oracle=spawnSync(process.env.PYTHON||'python3',[path.join(__dirname,'oracles/r13_height_oracle.py'),'--plan-cases'],{cwd:ROOT,encoding:'utf8'});
  assert.equal(oracle.status,0,'R13_NATIVE_ORACLE_EXECUTION '+oracle.stderr);
  const cases=JSON.parse(oracle.stdout).cases;assert.equal(cases.length,3,'R13_NATIVE_EXACT_CASES');
  const script=[
    'import sys,json,copy',
    'sys.path.insert(0,"geometry-web")',
    'import space_modeling as sm',
    'from modeling import ModelError,verify_package',
    'data=json.load(sys.stdin)',
    'result=sm.preview(data)',
    'for key in ("space","volume","clearance","walls"):',
    '    if result.get(key) is not None: verify_package(result[key])',
    'sm.replay_stored(data,result)',
    'bad=copy.deepcopy(result); bad["summary"]["top"]+=1',
    'rejected=None',
    'try: sm.replay_stored(data,bad)',
    'except ModelError as error: rejected=error.code',
    'vertices=sorted({v[2] for obj in result["volume"]["derived"]["objects"] for v in obj["vertices_mm"]})',
    'print(json.dumps({"summary":result["summary"],"verticesZ":vertices,"verified":True,"alteredResultRejected":rejected,"walls":result["walls"] is not None}))'
  ].join('\n');
  for(const row of cases){
    let value=created();const id=record(value).id;
    const fields=Object.fromEntries(Object.entries(row.fields).filter(([,field])=>field!==null).map(([key,field])=>[key,{...field,basis:basis(key)}]));
    value=R.edit(value,{type:'edit',id,fields});for(const key of Object.keys(fields))value=confirm(value,key);
    const plan=R.plan(value,id),expected=row.expected;
    assert.equal(plan.bottom,expected.bottom,'R13_NATIVE_INPUT_BOTTOM');assert.equal(plan.height,expected.height,'R13_NATIVE_INPUT_HEIGHT');
    assert.equal(plan.wallThickness,expected.wallThickness,'R13_NATIVE_INPUT_THICKNESS');
    const request={mode:'plan',base_scene:'surface 4313 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000\n',placement_id:4313,
      settings:{bottom:plan.bottom,height:plan.height,wall_thickness:plan.wallThickness,edges:[0,1,2,3],floor:'boundary',ceiling:'boundary',holes:'none'},obstacles:[]};
    const run=spawnSync(process.env.PYTHON||'python3',['-c',script],{cwd:ROOT,input:JSON.stringify(request),encoding:'utf8',maxBuffer:8*1024*1024});
    assert.equal(run.status,0,'R13_NATIVE_EXECUTION '+(run.stderr||run.error?.message));const actual=JSON.parse(run.stdout);
    assert.equal(actual.verified,true,'R13_NATIVE_PACKAGE_VERIFIED');assert.equal(actual.summary.bottom,expected.bottom,'R13_NATIVE_BOTTOM');
    assert.equal(actual.summary.top,expected.top,'R13_NATIVE_TOP');assert.equal(actual.summary.source_z,2500,'R13_NATIVE_SOURCE_Z_SEPARATE');
    assert.equal(actual.summary.volume_mm3,expected.volumeMm3,'R13_NATIVE_VOLUME');assert.deepEqual(actual.verticesZ,expected.verticesZ,'R13_NATIVE_WORLD_VERTEX_Z');
    assert.equal(actual.walls,expected.wallThickness!==null,'R13_NATIVE_OPTIONAL_WALLS');assert.equal(actual.alteredResultRejected,'SPACE_STORED_REPLAY','R13_NATIVE_NEGATIVE_CONTROL');
  }
});

test('R13_I63C_SCOPE model review scope holds 1 to 256 unique records, each adopted or explicitly omitted',async()=>{
  // I63c（公理層.md:1951）每筆明選資料範圍為 1 至 256 筆且無重複；D51b（:1004）範圍中每筆恰列為已採用，或明列未納入及原因；
  // D51b（:1006）同一欄位不得由兩筆紀錄宣稱供值；D51b（:1008）有未納入列只能是已定子集。決策包第 13 題 549-25。
  const R=owner();
  let value=ready({wallThickness:'120'});value=input(value,{top:'2700'});value=confirm(value,'top');
  const saved=model(value);value.reviews.push(await R.makeReview(value,record(value).id,saved));
  assert.equal(value.reviews[0].completeness,'selected-scope-reviewed','R13_I63C_SCOPE_FULL_BASE');
  let wide=clone(value);for(let i=0;i<255;i++)wide=R.edit(wide,{type:'create',name:'其他'+i});
  const others=wide.records.slice(1),reasons=['missing-value','invalid-value','needs-review','source-missing','not-selected'];
  const row=(rec,i)=>({recordId:rec.id,revision:rec.revision,reason:reasons[i%reasons.length],missing:false,disposition:'omitted'});
  const two=clone(wide);two.reviews[0].scope.push(row(others[0],4));two.reviews[0].completeness='defined-subset';
  assert.doesNotThrow(()=>R.validate(clone(two)),'R13_I63C_SCOPE_TWO_ACCEPTED');assert.deepEqual(R.validate(clone(two)),two);
  assert.deepEqual(await R.verifyReviews(two,[saved]),two,'R13_I63C_SCOPE_TWO_OPENS');
  assert.equal(R.reviewStatus(two,two.reviews[0]),'current','R13_I63C_SCOPE_TWO_CURRENT');
  const full=clone(wide);full.reviews[0].scope.push(...others.map(row));full.reviews[0].completeness='defined-subset';
  assert.equal(full.reviews[0].scope.length,256);
  assert.deepEqual(await R.verifyReviews(full,[saved]),full,'R13_I63C_SCOPE_256_OPENS');
  const overClaim=clone(two);overClaim.reviews[0].completeness='selected-scope-reviewed';
  rejection(()=>R.validate(overClaim),'R13_I63C_OMITTED_ROW_IS_SUBSET');
  let over=R.edit(clone(full),{type:'delete',id:others[0].id});over=R.edit(over,{type:'create',name:'補一筆'});
  over.reviews[0].scope.push(row(over.records.at(-1),4));assert.equal(over.reviews[0].scope.length,257);
  rejection(()=>R.validate(over),'R13_I63C_SCOPE_257_REJECTED');
  for(const mutate of [v=>v.reviews[0].scope.push(clone(v.reviews[0].scope[1])),
    v=>v.reviews[0].scope.push(row(record(v),4)),
    v=>v.reviews[0].scope[1].reason='guessed',v=>v.reviews[0].scope[1].extra=1,
    v=>v.reviews[0].scope[1].disposition='adopted',v=>v.reviews[0].scope[1].revision=v.nextRevision,
    v=>{v.reviews[0].scope=[];}])
  {const bad=clone(two);mutate(bad);rejection(()=>R.validate(bad),'R13_I63C_SCOPE_CLOSED_SHAPE');}
  let twin=R.edit(clone(value),{type:'create',name:'雙供值'});const twinId=twin.records[1].id;
  twin=owner().edit(twin,{type:'edit',id:twinId,fields:{bottom:{raw:'0',unit:'mm',basis:basis('bottom')},height:{raw:'2700',unit:'mm',basis:basis('height')}}});
  for(const field of ['bottom','height'])twin=owner().edit(twin,{type:'confirm',id:twinId,field});
  const second=(await R.makeReview(twin,twinId,{...saved,input:{...saved.input,settings:{...saved.input.settings,wall_thickness:null}}})).scope[0];
  const doubled=clone(twin);doubled.reviews[0].scope.push(second);doubled.reviews[0].completeness='defined-subset';
  rejection(()=>R.validate(doubled),'R13_I63C_ONE_SUPPLIER_PER_FIELD');
  const edited=R.edit(two,{type:'edit',id:others[0].id,fields:{height:{raw:'1',unit:'mm',basis:basis('height')}}});
  assert.equal(R.reviewStatus(edited,edited.reviews[0]),'stale','R13_I63C_OMITTED_ROW_STALE');
  const gone=R.edit(two,{type:'delete',id:others[0].id});
  assert.equal(gone.reviews[0].scope[1].missing,true,'R13_I63C_OMITTED_ROW_MISSING_MARK');assert.equal(R.reviewStatus(gone,gone.reviews[0]),'missing');
});

test('R13_I63C_ADOPTED_ROWS several adopted rows may split supply or only check the source',async()=>{
  // D51b（公理層.md:1006）已採用列記實際用途：模型設定的哪幾個欄位，或僅供人工核對來源；同一欄位不得由兩筆紀錄宣稱供值；
  // 僅核對來源的列不能把尚缺的必要輸入算成已納入。D51b（:1008）必要確認未完成只能是已定子集。
  // I63c（:1955）宣稱用途與保存模型矛盾時開啟前拒絕。決策包第 13 題 549-25。
  const R=owner(),sha=v=>require('node:crypto').createHash('sha256').update(R.canonical(v)).digest('hex');
  const fill=(value,id,fields)=>{
    if(!Object.keys(fields).length)return value;
    value=R.edit(value,{type:'edit',id,fields:Object.fromEntries(Object.entries(fields).map(([key,raw])=>[key,{raw:String(raw),unit:'mm',basis:basis(key)}]))});
    for(const field of Object.keys(fields))value=R.edit(value,{type:'confirm',id,field});return value;
  };
  const two=(first,second)=>{let v=R.edit(R.empty(),{type:'create',name:'甲'});v=R.edit(v,{type:'create',name:'乙'});return fill(fill(v,'rd-1',first),'rd-2',second);};
  const settings=wall=>({bottom:0,height:2700,wall_thickness:wall,edges:[0,1,2,3],floor:'boundary',ceiling:'boundary',holes:'none'});
  const modelOf=wall=>({id:'split-model',name:'分列供值',source:{kind:'scene',placement_id:1,boundary_id:1,scene_hash:'a'.repeat(64)},
    input:{mode:'plan',placement_id:1,base_scene:'',settings:settings(wall),obstacles:[]},result:{source_sha256:'a'.repeat(64),summary:{bottom:0,top:2700}}});
  // 模型三個指紋由寫入端對同一模型算出，再換上要測的列。
  const pinned=async model=>R.makeReview(fill(R.edit(R.empty(),{type:'create',name:'釘'}),'rd-1',{bottom:0,height:2700,wallThickness:model.input.settings.wall_thickness}),'rd-1',model);
  const saved=modelOf(120),base=await pinned(saved);
  const row=(value,id,uses,checks,omitted)=>{
    const snapshot=clone(value.records.find(item=>item.id===id)),pinOf=key=>sha(snapshot.fields[key].confirmation);
    const entry=key=>({field:key,revision:snapshot.fields[key].revision,value:snapshot.fields[key].confirmation.value});
    return {recordId:id,revision:snapshot.revision,snapshot,
      uses:uses.map(key=>({...entry(key),setting:{bottom:'bottom',height:'height',wallThickness:'wall_thickness'}[key],confirmationSha256:pinOf(key)})),
      checks:checks.map(key=>({...entry(key),purpose:'human-review',confirmationSha256:pinOf(key)})),
      omitted:omitted.map(field=>({field,reason:'missing-value',detail:'empty'})),missing:false,disposition:'adopted'};
  };
  const review=(value,rows,completeness='defined-subset')=>{const next=clone(value);next.reviews.push({...clone(base),completeness,scope:rows});return next;};
  // 甲供底高與高度，乙只供牆厚。
  const value=two({bottom:0,height:2700,top:2700},{wallThickness:120,top:2700});
  const split=review(value,[row(value,'rd-1',['bottom','height'],['top'],['wallThickness']),row(value,'rd-2',['wallThickness'],['top'],['bottom','height'])]);
  assert.doesNotThrow(()=>R.validate(clone(split)),'R13_I63C_SPLIT_SUPPLY_ACCEPTED');
  assert.deepEqual(await R.verifyReviews(split,[saved]),split,'R13_I63C_SPLIT_SUPPLY_OPENS');
  assert.equal(R.reviewStatus(split,split.reviews[0]),'current','R13_I63C_SPLIT_SUPPLY_CURRENT');
  {const bad=clone(split);bad.reviews[0].completeness='selected-scope-reviewed';rejection(()=>R.validate(bad),'R13_I63C_SPLIT_ROW_FIELDS_STAY_SUBSET');}
  {const wrong=modelOf(150),bad=clone(split);bad.reviews[0]={...await pinned(wrong),completeness:'defined-subset',scope:clone(split.reviews[0].scope)};
    await assert.rejects(()=>R.verifyReviews(bad,[wrong]),error=>error.code==='R13_MODEL_SUPPLY','R13_I63C_SPLIT_SUPPLY_MUST_EQUAL_MODEL');}
  // 底高、高度也可以分由兩列供值。
  const crossed=two({bottom:0,top:2700},{height:2700,wallThickness:120});
  const cross=review(crossed,[row(crossed,'rd-1',['bottom'],['top'],['height','wallThickness']),row(crossed,'rd-2',['height','wallThickness'],[],['bottom','top'])]);
  assert.deepEqual(await R.verifyReviews(cross,[saved]),cross,'R13_I63C_BOTTOM_HEIGHT_SPLIT_OPENS');
  // 僅核對來源的已採用列不供值；可以是 RC 紀錄，但 RC 列不能供模型值。
  const withRc=R.edit(clone(value),{type:'create',kind:'rc-column',name:'核對柱'}),rc=withRc.records[2];
  const rcRow=row(withRc,rc.id,[],[],['x','y','width','depth','bottom','top','height']);
  const checked=review(withRc,[...clone(split.reviews[0].scope),rcRow]);
  assert.deepEqual(await R.verifyReviews(checked,[saved]),checked,'R13_I63C_SOURCE_ONLY_ROW_OPENS');
  {const bad=clone(checked);bad.reviews[0].scope[2].uses=[{field:'height',revision:1,value:2700,setting:'height',confirmationSha256:'0'.repeat(64)}];
    assert.throws(()=>R.validate(bad),error=>error.code==='R13_ROOM_ONLY','R13_I63C_RC_ROW_DOES_NOT_SUPPLY');}
  // 只有僅核對來源的列：欄位全部已確認也不能把尚缺的底高與高度算成已納入。
  const full=two({bottom:0,height:2700,top:2700,wallThickness:120},{});
  const lone=review(full,[row(full,'rd-1',[],['bottom','top','height','wallThickness'],[])]);
  await assert.doesNotReject(async()=>{
    assert.deepEqual(await R.verifyReviews(lone,[saved]),lone,'R13_I63C_SOURCE_ONLY_ACCEPTED');
  },'R13_I63C_SOURCE_ONLY_ACCEPTED');
  {const bad=clone(lone);bad.reviews[0].completeness='selected-scope-reviewed';
    assert.throws(()=>R.validate(bad),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_SOURCE_ONLY_NOT_FULL_REVIEW');}
  {const whole=review(full,[row(full,'rd-1',['bottom','height','wallThickness'],['top'],[])],'selected-scope-reviewed');
    assert.deepEqual(await R.verifyReviews(whole,[saved]),whole,'R13_I63C_FULL_SUPPLY_STILL_REVIEWED');}
  // 已採用列的封閉形狀：供值欄位重複、次序顛倒、值不符、頂高冒充供值、未確認都拒絕。
  for(const mutate of [s=>s.uses.push(clone(s.uses[0])),s=>s.uses.reverse(),s=>{s.uses[0].value++;},
    s=>{const top=s.snapshot.fields.top;s.checks=[];s.uses.push({field:'top',revision:top.revision,value:top.confirmation.value,setting:'top',confirmationSha256:'0'.repeat(64)});},
    s=>{Object.assign(s.snapshot.fields.bottom,{raw:'',unit:null,confirmation:null});}]){
    const bad=clone(split);mutate(bad.reviews[0].scope[0]);rejection(()=>R.validate(bad),'R13_I63C_ADOPTED_ROW_CLOSED_SHAPE');
  }
  // 範圍內未納入列的紀錄不存在、檔內未標記時，開檔在隔離候選中補缺失標記（I63c:1957）。
  const ghost=clone(split);ghost.nextId=100;ghost.reviews[0].scope.push({recordId:'rd-99',revision:1,reason:'not-selected',missing:false,disposition:'omitted'});
  const marked=await R.verifyReviews(ghost,[saved]);
  assert.equal(marked.reviews[0].scope[2].missing,true,'R13_I63C_OMITTED_ROW_LOAD_MARK');assert.equal(ghost.reviews[0].scope[2].missing,false);
});

test('R13_I63C_ROW_RELATIONS every adopted row lists contradictions; only related supply is blocked',async()=>{
  // D51c（公理層.md:1020）三個已提供值矛盾時保留三者、列出矛盾並阻擋相關採用；D51c（:1016）原始字串可含尚未完成的內容。
  // D51b（:1004）需複核是未納入原因；D51b（:1008）必要核對未成立只能是已定子集；R58b（:2819）不能把困難資料移出換取全部已核對。
  // D51b（:1006）只比對宣稱供值的欄位；I63c（:1955）宣稱用途與保存模型矛盾時開啟前拒絕。決策包第 13 題 549-25。
  const R=owner(),sha=v=>require('node:crypto').createHash('sha256').update(R.canonical(v)).digest('hex');
  const axisBasis=key=>key==='x'?'world-x':key==='y'?'world-y':['bottom','top'].includes(key)?'world-z':'distance';
  const fill=(value,id,fields,confirmed=Object.keys(fields),bases={})=>{
    if(!Object.keys(fields).length)return value;
    value=R.edit(value,{type:'edit',id,fields:Object.fromEntries(Object.entries(fields).map(([key,raw])=>[key,{raw:String(raw),unit:'mm',basis:{kind:bases[key]||axisBasis(key),note:''}}]))});
    for(const field of confirmed)value=R.edit(value,{type:'confirm',id,field});return value;
  };
  const settings=wall=>({bottom:0,height:2700,wall_thickness:wall,edges:[0,1,2,3],floor:'boundary',ceiling:'boundary',holes:'none'});
  const modelOf=wall=>({id:'relation-model',name:'關係',source:{kind:'scene',placement_id:1,boundary_id:1,scene_hash:'a'.repeat(64)},
    input:{mode:'plan',placement_id:1,base_scene:'',settings:settings(wall),obstacles:[]},result:{source_sha256:'a'.repeat(64),summary:{bottom:0,top:2700}}});
  const pinned=async model=>R.makeReview(fill(R.edit(R.empty(),{type:'create',name:'釘'}),'rd-1',{bottom:0,height:2700,
    ...(model.input.settings.wall_thickness===null?{}:{wallThickness:model.input.settings.wall_thickness})}),'rd-1',model);
  const SET={bottom:'bottom',height:'height',wallThickness:'wall_thickness'};
  const miss=field=>({field,reason:'missing-value',detail:'empty'}),clash=field=>({field,reason:'needs-review',detail:'contradiction'}),
    pending=field=>({field,reason:'needs-review',detail:'unconfirmed'}),invalid=field=>({field,reason:'invalid-value',detail:'EXACT_DECIMAL_LITERAL'});
  const row=(value,id,uses,checks,omitted)=>{
    const snapshot=clone(value.records.find(item=>item.id===id)),pinOf=key=>sha(snapshot.fields[key].confirmation);
    const entry=key=>({field:key,revision:snapshot.fields[key].revision,value:snapshot.fields[key].confirmation.value});
    return {recordId:id,revision:snapshot.revision,snapshot,uses:uses.map(key=>({...entry(key),setting:SET[key],confirmationSha256:pinOf(key)})),
      checks:checks.map(key=>({...entry(key),purpose:'human-review',confirmationSha256:pinOf(key)})),omitted,missing:false,disposition:'adopted'};
  };
  const saved=modelOf(120),base=await pinned(saved);
  const review=(value,rows,completeness='defined-subset',pin=base)=>{const next=clone(value);next.reviews.push({...clone(pin),completeness,scope:rows});return next;};
  const two=(first,second,c1,c2)=>{let v=R.edit(R.empty(),{type:'create',name:'甲'});v=R.edit(v,{type:'create',name:'乙'});return fill(fill(v,'rd-1',first,c1),'rd-2',second,c2);};
  const opens=async(value,model,marker)=>{
    await assert.doesNotReject(async()=>{assert.deepEqual(await R.verifyReviews(value,[model]),value,marker);},marker);
    assert.equal(R.reviewStatus(value,value.reviews[0]),'current',marker);
  };
  // 1. 僅核對來源的列：底高＋高度≠頂高時三者保留在快照、逐欄列為需複核（矛盾），整份只能是已定子集。
  const clashed=two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,height:2700,top:9999,wallThickness:120});
  const listed=review(clashed,[row(clashed,'rd-1',['bottom','height','wallThickness'],['top'],[]),
    row(clashed,'rd-2',[],['wallThickness'],[clash('bottom'),clash('top'),clash('height')])]);
  await opens(listed,saved,'R13_I63C_SOURCE_ONLY_CONTRADICTION_LISTED');
  assert.deepEqual(listed.reviews[0].scope[1].snapshot.fields.top.confirmation.value,9999,'R13_I63C_CONTRADICTION_KEEPS_ALL_THREE');
  {const bad=clone(listed);bad.reviews[0].completeness='selected-scope-reviewed';
    assert.throws(()=>R.validate(bad),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_CONTRADICTION_NOT_REVIEWED');}
  {const hidden=review(clashed,[row(clashed,'rd-1',['bottom','height','wallThickness'],['top'],[]),row(clashed,'rd-2',[],['bottom','top','height','wallThickness'],[])],'selected-scope-reviewed');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_CONTRADICTION_NOT_CHECKED_AWAY');}
  // RC 列同樣列出矛盾。
  let rcValue=R.edit(clone(clashed),{type:'create',kind:'rc-column',name:'矛盾柱'});
  rcValue=fill(rcValue,'rd-3',{x:0,y:0,width:400,depth:400,bottom:0,height:2531,top:9999});
  const rcListed=review(rcValue,[row(rcValue,'rd-1',['bottom','height','wallThickness'],['top'],[]),row(rcValue,'rd-3',[],['x','y','width','depth'],[clash('bottom'),clash('top'),clash('height')])]);
  await opens(rcListed,saved,'R13_I63C_RC_SOURCE_ONLY_CONTRADICTION_LISTED');
  {const hidden=review(rcValue,[row(rcValue,'rd-1',['bottom','height','wallThickness'],['top'],[]),row(rcValue,'rd-3',[],['x','y','width','depth','bottom','top','height'],[])],'selected-scope-reviewed');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_RC_CONTRADICTION_NOT_CHECKED_AWAY');}
  // 2. 相關三值矛盾仍阻擋；未確認且無法解析的頂高保留並明列非法，不阻擋已確認的底高／高度子集。
  {const bad=review(clashed,[row(clashed,'rd-2',['bottom','height','wallThickness'],[],[clash('top')])]);
    assert.throws(()=>R.validate(bad),error=>error.code==='SUM_CONFLICT','R13_I63C_RELATED_SUPPLY_CONTRADICTION_BLOCKED');}
  {const odd=two({bottom:0,height:2700,top:'27OO'},{},['bottom','height']);
    const listed=review(odd,[row(odd,'rd-1',['bottom','height'],[],[invalid('top'),miss('wallThickness')])],'defined-subset',await pinned(modelOf(null)));
    assert.doesNotThrow(()=>R.validate(listed),'R13_549_15_READER_RETAINS_INVALID_TOP');
    await opens(listed,modelOf(null),'R13_549_15_READER_OPENS_DEFINED_SUBSET');
    assert.equal(listed.reviews[0].scope[0].snapshot.fields.top.raw,'27OO','R13_549_15_READER_PRESERVES_INVALID_RAW');
    const hidden=clone(listed);hidden.reviews[0].scope[0].omitted[0]=pending('top');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_549_15_READER_REJECTS_MISCLASSIFIED_INVALID');}
  // 3. 與供值無關的欄位不阻擋：只供牆厚的列，底高／高度／頂高矛盾或原字串未完成，逐欄列出即可；只供底高的列，牆厚未確認列為需複核。
  {const wallOnly=review(clashed,[row(clashed,'rd-1',['bottom','height'],['top','wallThickness'],[]),
      row(clashed,'rd-2',['wallThickness'],[],[clash('bottom'),clash('top'),clash('height')])]);
    await opens(wallOnly,saved,'R13_I63C_UNRELATED_CONTRADICTION_DOES_NOT_BLOCK_WALL');}
  {const draft=two({bottom:0,height:2700,top:2700},{bottom:'2,700',wallThickness:120},undefined,['wallThickness']);
    const wallOnly=review(draft,[row(draft,'rd-1',['bottom','height'],['top'],[miss('wallThickness')]),
      row(draft,'rd-2',['wallThickness'],[],[invalid('bottom'),miss('top'),miss('height')])]);
    await opens(wallOnly,saved,'R13_I63C_UNFINISHED_RAW_DOES_NOT_BLOCK_WALL');}
  {const nullModel=modelOf(null),pin=await pinned(nullModel),loose=two({bottom:0,wallThickness:120},{height:2700},['bottom'],['height']);
    const split=review(loose,[row(loose,'rd-1',['bottom'],[],[miss('top'),miss('height'),pending('wallThickness')]),
      row(loose,'rd-2',['height'],[],[miss('bottom'),miss('top'),miss('wallThickness')])],'defined-subset',pin);
    await opens(split,nullModel,'R13_I63C_UNCONFIRMED_WALL_DOES_NOT_BLOCK_BOTTOM');
    const forged=clone(split);forged.reviews[0].scope[0].snapshot.fields.wallThickness.confirmation=null;
    forged.reviews[0].scope[0].uses.push({field:'wallThickness',revision:forged.reviews[0].scope[0].snapshot.fields.wallThickness.revision,value:120,setting:'wall_thickness',confirmationSha256:'0'.repeat(64)});
    forged.reviews[0].scope[0].omitted=[miss('top'),miss('height')];
    assert.throws(()=>R.validate(forged),error=>error.code==='R13_PLAN_CONFIRMATION','R13_I63C_SUPPLIED_WALL_MUST_BE_CONFIRMED');}
  // 4. 跨列底高＋高度仍須在 D1 範圍。
  {const far=two({bottom:100000000},{height:1});
    const sum=review(far,[row(far,'rd-1',['bottom'],[],[miss('top'),miss('height'),miss('wallThickness')]),row(far,'rd-2',['height'],[],[miss('bottom'),miss('top'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(sum),error=>error.code==='EXACT_DOMAIN','R13_I63C_UNION_SUM_IN_RANGE');}
  // 5. 寫入→讀取往返：寫入端把基準未知的已確認頂高列為需複核，讀取端照樣重算、可以開。
  {let v=R.edit(R.empty(),{type:'create',name:'甲'});v=fill(v,'rd-1',{bottom:0,height:2700,top:2700},undefined,{top:'unknown'});
    const nullModel=modelOf(null),written=await R.makeReview(v,'rd-1',nullModel);
    assert.deepEqual(written.scope[0].omitted,[{field:'top',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')],'R13_I63C_WRITER_TOP_BASIS_OMITTED');
    const x=clone(v);x.reviews.push(written);await opens(x,nullModel,'R13_I63C_WRITER_READER_ROUND_TRIP_TOP_BASIS');}
  // 6. 寫讀一致（判斷 1）：只比對宣稱供值的欄位。紀錄沒有牆厚、模型牆厚 150：寫入端與讀取端都接受，牆厚列為缺值。
  {let v=R.edit(R.empty(),{type:'create',name:'甲'});v=fill(v,'rd-1',{bottom:0,height:2700,top:2700});
    const m150=modelOf(150),written=await R.makeReview(v,'rd-1',m150);
    assert.equal(written.completeness,'defined-subset','R13_I63C_WRITER_UNCLAIMED_WALL_IS_SUBSET');
    assert.deepEqual(written.scope[0].omitted,[miss('wallThickness')],'R13_I63C_WRITER_UNCLAIMED_WALL_LISTED');
    const x=clone(v);x.reviews.push(written);await opens(x,m150,'R13_I63C_WRITER_READER_AGREE_UNCLAIMED_WALL');
    // 紀錄牆厚已確認 120、模型 150：寫入端宣稱供值而拒絕；同一宣稱交給讀取端也拒絕。
    const w=fill(v,'rd-1',{wallThickness:120});
    await assert.rejects(()=>R.makeReview(w,'rd-1',m150),error=>error.code==='R13_MODEL_SUPPLY','R13_I63C_WRITER_CLAIMED_WALL_MUST_MATCH');
    const claim=review(w,[row(w,'rd-1',['bottom','height','wallThickness'],['top'],[])],'selected-scope-reviewed',await pinned(m150));
    await assert.rejects(()=>R.verifyReviews(claim,[m150]),error=>error.code==='R13_MODEL_SUPPLY','R13_I63C_READER_CLAIMED_WALL_MUST_MATCH');}
  // 7. 關係判斷的每條分支（驗證 549c 的撤回 W1–W3、V1–V3）。決策包第 13 題 549-25。
  // 7a. D51c（:1020）阻擋相關採用：只供高度、或只供底高的列，其底高＋高度≠頂高時整份拒絕，不能降級成逐欄矛盾。
  {const split=two({bottom:0,wallThickness:120},{bottom:0,height:2700,top:9999});
    const heightOnly=review(split,[row(split,'rd-1',['bottom','wallThickness'],[],[miss('top'),miss('height')]),
      row(split,'rd-2',['height'],[],[clash('bottom'),clash('top'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(heightOnly),error=>error.code==='SUM_CONFLICT','R13_I63C_HEIGHT_ONLY_SUPPLY_CONTRADICTION_BLOCKED');
    await assert.rejects(()=>R.verifyReviews(heightOnly,[saved]),error=>error.code==='SUM_CONFLICT','R13_I63C_HEIGHT_ONLY_SUPPLY_CONTRADICTION_NOT_OPENED');
    const flip=two({height:2700,wallThickness:120},{bottom:0,height:2700,top:9999});
    const bottomOnly=review(flip,[row(flip,'rd-1',['height','wallThickness'],[],[miss('bottom'),miss('top')]),
      row(flip,'rd-2',['bottom'],[],[clash('top'),clash('height'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(bottomOnly),error=>error.code==='SUM_CONFLICT','R13_I63C_BOTTOM_ONLY_SUPPLY_CONTRADICTION_BLOCKED');}
  // 7b. D51c（:1016）原始字串可含未完成內容：底高、頂高都是世界 Z 時，不能解析的原字串既不阻擋無關供值，也不算矛盾。
  {const draft=two({bottom:0,height:2700,top:2700},{bottom:'2,700',top:9999,wallThickness:120},undefined,['wallThickness']);
    const wallOnly=review(draft,[row(draft,'rd-1',['bottom','height'],['top'],[miss('wallThickness')]),
      row(draft,'rd-2',['wallThickness'],[],[invalid('bottom'),pending('top'),miss('height')])]);
    await opens(wallOnly,saved,'R13_I63C_UNPARSEABLE_WORLD_Z_DOES_NOT_BLOCK_WALL');
    const loose=two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,top:9999,height:'2,700'},undefined,['bottom','top']);
    const sourceOnly=review(loose,[row(loose,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(loose,'rd-2',[],['bottom','top'],[invalid('height'),miss('wallThickness')])]);
    await opens(sourceOnly,saved,'R13_I63C_UNPARSEABLE_IS_NOT_CONTRADICTION');
    {const bad=review(loose,[row(loose,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(loose,'rd-2',[],[],[clash('bottom'),clash('top'),clash('height'),miss('wallThickness')])]);
      assert.throws(()=>R.validate(bad),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_UNPARSEABLE_NOT_LISTED_AS_CONTRADICTION');}}
  // 7c. D51c（:1018）基準未知不得相減：頂高基準未知時，數值不合也不列矛盾，只列基準未確認。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,height:2700,top:2700,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{top:'unknown'});
    const listed=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],['bottom','height'],[{field:'top',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')])]);
    await opens(listed,saved,'R13_I63C_UNKNOWN_BASIS_NOT_SUBTRACTED');
    const forced=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],[],[clash('bottom'),clash('top'),clash('height'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(forced),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_UNKNOWN_BASIS_NOT_LISTED_AS_CONTRADICTION');}
  // 7d. 樑的關係是「樑頂＝樑底＋樑深」（D51c :1020）：僅核對來源的 RC 樑矛盾同樣逐欄列出，不能冒稱已核對。
  {let beam=R.edit(clone(clashed),{type:'create',kind:'rc-beam',name:'矛盾樑'});beam=R.edit(beam,{type:'edit',id:'rd-3',axis:'x'});
    beam=fill(beam,'rd-3',{start:0,end:3000,center:0,width:300,depth:600,bottom:2000,top:9999},undefined,{start:'world-x',end:'world-x',center:'world-y'});
    const listed=review(beam,[row(beam,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(beam,'rd-3',[],['start','end','center','width'],[clash('depth'),clash('bottom'),clash('top')])]);
    await opens(listed,saved,'R13_I63C_RC_BEAM_CONTRADICTION_LISTED');
    const hidden=review(beam,[row(beam,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(beam,'rd-3',[],['start','end','center','width','depth','bottom','top'],[])],'selected-scope-reviewed');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_RC_BEAM_CONTRADICTION_NOT_CHECKED_AWAY');}
  // 7e. D51c（:1020）「三個已提供值矛盾」不分方向：頂高小於底高＋高度也是矛盾，逐欄列出，不能冒稱已核對（D51b :1008）。驗證 549d 撤回 M1。
  {const low=two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,height:2700,top:1000,wallThickness:120});
    const listed=review(low,[row(low,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(low,'rd-2',[],['wallThickness'],[clash('bottom'),clash('top'),clash('height')])]);
    await opens(listed,saved,'R13_I63C_LOW_TOP_CONTRADICTION_LISTED');
    const wallOnly=review(low,[row(low,'rd-1',['bottom','height'],['top','wallThickness'],[]),
      row(low,'rd-2',['wallThickness'],[],[clash('bottom'),clash('top'),clash('height')])]);
    await opens(wallOnly,saved,'R13_I63C_LOW_TOP_CONTRADICTION_LISTED_ON_WALL_ROW');
    const hidden=review(low,[row(low,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(low,'rd-2',[],['bottom','top','height','wallThickness'],[])],'selected-scope-reviewed');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_LOW_TOP_CONTRADICTION_NOT_CHECKED_AWAY');}
  // 7f. D51c（:1018）基準未知不得相減：底高基準未知（頂高為世界 Z）時，同樣不列矛盾，只列底高基準未確認。驗證 549d 撤回 M3。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,height:2700,top:2700,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown'});
    const listed=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],['top','height'],[{field:'bottom',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')])]);
    await opens(listed,saved,'R13_I63C_UNKNOWN_BOTTOM_BASIS_NOT_SUBTRACTED');
    const forced=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],[],[clash('bottom'),clash('top'),clash('height'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(forced),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_UNKNOWN_BOTTOM_BASIS_NOT_LISTED_AS_CONTRADICTION');}
  // 以下 7g–7i 補驗證 fu549m 程式鏡頭撤回 A、C、D。決策包第 13 題 549-25。
  // 7g. D51c（:1018）基準尚未知時不得採用；I63a（:1931）相減的位置須可比較：底高、頂高基準都未知，兩者「同為未知」也不可相減，不列矛盾。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,height:2700,top:2700,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown',top:'unknown'});
    const unconfirmed=field=>({field,reason:'needs-review',detail:'world-basis-unconfirmed'});
    const listed=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],['height'],[unconfirmed('bottom'),unconfirmed('top'),miss('wallThickness')])]);
    await opens(listed,saved,'R13_I63C_BOTH_UNKNOWN_BASES_NOT_SUBTRACTED');
    const forced=review(value,[row(value,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(value,'rd-2',[],[],[clash('bottom'),clash('top'),clash('height'),miss('wallThickness')])]);
    assert.throws(()=>R.validate(forced),error=>error.code==='R13_REVIEW_COMPLETENESS','R13_I63C_BOTH_UNKNOWN_BASES_NOT_LISTED_AS_CONTRADICTION');}
  // 7h. D51c（:1016）可確認值為整數 mm，不能以誤差通過；（:1020）三個已提供值矛盾。差 1 mm（兩個方向）也是矛盾，逐欄列出，不能冒稱已核對（D51b :1008）。
  for(const top of [2701,2699]){
    const near=two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,height:2700,top,wallThickness:120});
    const listed=review(near,[row(near,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(near,'rd-2',[],['wallThickness'],[clash('bottom'),clash('top'),clash('height')])]);
    await opens(listed,saved,`R13_I63C_ONE_MM_CONTRADICTION_LISTED_${top}`);
    const hidden=review(near,[row(near,'rd-1',['bottom','height','wallThickness'],['top'],[]),
      row(near,'rd-2',[],['bottom','top','height','wallThickness'],[])],'selected-scope-reviewed');
    assert.throws(()=>R.validate(hidden),error=>error.code==='R13_REVIEW_COMPLETENESS',`R13_I63C_ONE_MM_CONTRADICTION_NOT_CHECKED_AWAY_${top}`);}
  // 7i. D51c（:1018）不同基準不得相減，供值列同樣適用：只供高度的列，底高基準未知（頂高為世界 Z）時不相減、不以 SUM_CONFLICT 整份拒絕；
  //     底高列為基準未確認，頂高僅人工核對。對照 7a（同一組數值、底高為世界 Z 時整份拒絕）。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown'});
    const heightOnly=review(value,[row(value,'rd-1',['bottom','wallThickness'],[],[miss('top'),miss('height')]),
      row(value,'rd-2',['height'],['top'],[{field:'bottom',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')])]);
    await opens(heightOnly,saved,'R13_I63C_HEIGHT_SUPPLY_UNKNOWN_BOTTOM_BASIS_NOT_SUBTRACTED');}
  // 以下 7j–7l 補驗證 fu549n 程式鏡頭撤回 X1、X3 與條文鏡頭 D3：relationCheck（供值列與寫入端）的頂高側與兩欄側。決策包第 13 題 549-25。
  // 7j. 7i 的對稱：只供高度的列，頂高基準未知（底高為世界 Z）時不相減、不以 SUM_CONFLICT 整份拒絕（D51c :1018）；
  //     頂高列為基準未確認，底高僅人工核對。對照 7a（同一組數值、頂高為世界 Z 時整份拒絕）。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{top:'unknown'});
    const heightOnly=review(value,[row(value,'rd-1',['bottom','wallThickness'],[],[miss('top'),miss('height')]),
      row(value,'rd-2',['height'],['bottom'],[{field:'top',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')])]);
    await opens(heightOnly,saved,'R13_I63C_HEIGHT_SUPPLY_UNKNOWN_TOP_BASIS_NOT_SUBTRACTED');}
  // 7k. 7i 的對稱：只供高度的列，底高、頂高基準都未知。D51c（:1018）基準尚未知不得採用；I63a（:1931）相減的位置須可比較：
  //     「同為未知」不是同一基準，不相減、不整份拒絕；兩欄都列基準未確認。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{bottom:0,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown',top:'unknown'});
    const unconfirmed=field=>({field,reason:'needs-review',detail:'world-basis-unconfirmed'});
    const heightOnly=review(value,[row(value,'rd-1',['bottom','wallThickness'],[],[miss('top'),miss('height')]),
      row(value,'rd-2',['height'],[],[unconfirmed('bottom'),unconfirmed('top'),miss('wallThickness')])]);
    await opens(heightOnly,saved,'R13_I63C_HEIGHT_SUPPLY_BOTH_UNKNOWN_BASES_NOT_SUBTRACTED');}
  // 7l. 寫入端（makeReview→planRecord）：頂高基準未知且數值不合（0＋2700≠9999）時不相減、可寫入，頂高列為基準未確認（D51c :1018）。
  //     既有第 5 段只用一致的數值。寫入結果拿回讀取端開檔（往返），且與讀取端應有的列逐項相同：數值不合時兩端輸出形狀一致。
  {let v=R.edit(R.empty(),{type:'create',name:'甲'});v=fill(v,'rd-1',{bottom:0,height:2700,top:9999},undefined,{top:'unknown'});
    const nullModel=modelOf(null),topUnknown={field:'top',reason:'needs-review',detail:'world-basis-unconfirmed'};
    let written;await assert.doesNotReject(async()=>{written=await R.makeReview(v,'rd-1',nullModel);},'R13_I63C_WRITER_UNKNOWN_TOP_MISMATCH_NOT_SUBTRACTED');
    assert.deepEqual(written.scope[0].omitted,[topUnknown,miss('wallThickness')],'R13_I63C_WRITER_UNKNOWN_TOP_MISMATCH_NOT_SUBTRACTED');
    const x=clone(v);x.reviews.push(written);await opens(x,nullModel,'R13_I63C_WRITER_READER_ROUND_TRIP_UNKNOWN_TOP_MISMATCH');
    assert.deepEqual(written.scope[0],row(v,'rd-1',['bottom','height'],[],[topUnknown,miss('wallThickness')]),'R13_I63C_WRITER_READER_SAME_ROW_UNKNOWN_TOP_MISMATCH');}
  // 以下 7m–7n 補驗證 fu549o 兩鏡頭的非阻擋項。決策包第 13 題 549-25。
  // 7m. 7a bottomOnly 形的對稱：只供底高的列，頂高基準未知（底高為世界 Z）且數值不合時不相減、不以 SUM_CONFLICT 整份拒絕（D51c :1018）；
  //     頂高列為基準未確認，高度僅人工核對。對照 7a（同一組數值、頂高為世界 Z 時整份拒絕）。
  {let value=R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'});
    value=fill(fill(value,'rd-1',{height:2700,wallThickness:120}),'rd-2',{bottom:0,height:2700,top:9999},undefined,{top:'unknown'});
    const bottomOnly=review(value,[row(value,'rd-1',['height','wallThickness'],[],[miss('bottom'),miss('top')]),
      row(value,'rd-2',['bottom'],['height'],[{field:'top',reason:'needs-review',detail:'world-basis-unconfirmed'},miss('wallThickness')])]);
    await opens(bottomOnly,saved,'R13_I63C_BOTTOM_SUPPLY_UNKNOWN_TOP_BASIS_NOT_SUBTRACTED');}
  // 7n. 寫入端兩欄基準都未知且數值不合：底高基準未知不得採用（D51c :1018），寫入端拒絕；錯誤碼須是基準錯誤，
  //     不能是 SUM_CONFLICT（那代表已把兩個基準未知的位置相減；I63a :1931 相減的位置須可比較）。
  {let v=R.edit(R.empty(),{type:'create',name:'甲'});v=fill(v,'rd-1',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown',top:'unknown'});
    await assert.rejects(()=>R.makeReview(v,'rd-1',modelOf(null)),error=>error.code==='R13_DATUM_ADOPTION','R13_I63C_WRITER_BOTH_UNKNOWN_MISMATCH_IS_BASIS_ERROR');}
  // 7o. 補驗證 fu549p 兩鏡頭非阻擋（撤回「寫入端守門只看頂高」新舊測試都綠）。7n 的另一側：寫入端只有底高基準未知（頂高為世界 Z）且數值不合。
  //     底高基準未知不得採用、不同基準不得相減（D51c :1018），寫入端拒絕，且不能是 SUM_CONFLICT（那代表已相減）。
  //     條文只規定「不得採用、不得相減」，不指定錯誤碼名；這裡沿用 7n 寫法釘現行的基準錯誤碼 R13_DATUM_ADOPTION。
  {let v=R.edit(R.empty(),{type:'create',name:'甲'});v=fill(v,'rd-1',{bottom:0,height:2700,top:9999},undefined,{bottom:'unknown'});
    await assert.rejects(()=>R.makeReview(v,'rd-1',modelOf(null)),error=>error.code==='R13_DATUM_ADOPTION','R13_I63C_WRITER_UNKNOWN_BOTTOM_MISMATCH_IS_BASIS_ERROR');}
  // 7p. B570-01。D51c（:1016）字面合法、單位已選的原字串有精確十進位值，不可確認（非整數 mm、超出 D1 範圍）也照樣是「已提供值」；
  //     I63a（:1931）只以精確值檢查相容性，不自定容差。讀取端與寫入端共用同一判斷（D51c :1020）：
  //     僅核對來源、只供牆厚的列逐欄列矛盾；供底高或高度的列整份拒絕。只把頂高列成非法值、放過另兩欄的核對列不能開。
  const unconfirmedTop=(value,id,raw,unit)=>R.edit(value,{type:'edit',id,fields:{top:{raw,unit,basis:{kind:'world-z',note:''}}}});
  for(const [raw,unit,code] of [['2700.1','mm','EXACT_INTEGER_MM'],['270.05','cm','EXACT_INTEGER_MM'],['100000001','mm','EXACT_DOMAIN'],['-0.5','mm','EXACT_INTEGER_MM']]){
    const near=unconfirmedTop(two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,height:2700,wallThickness:120}),'rd-2',raw,unit);
    const first=row(near,'rd-1',['bottom','height','wallThickness'],['top'],[]),filedTop={field:'top',reason:'invalid-value',detail:code},tag=' '+raw+' '+unit;
    await opens(review(near,[first,row(near,'rd-2',[],['wallThickness'],[clash('bottom'),clash('top'),clash('height')])]),saved,'R13_B570_01_SOURCE_ONLY_EXACT_CONTRADICTION_LISTED'+tag);
    assert.equal(near.records[1].fields.top.raw,raw,'R13_B570_01_SOURCE_ONLY_RAW_KEPT'+tag);
    assert.throws(()=>R.validate(review(near,[first,row(near,'rd-2',[],['bottom','height','wallThickness'],[filedTop])])),
      error=>error.code==='R13_REVIEW_COMPLETENESS','R13_B570_01_SOURCE_ONLY_CONFLICT_NOT_FILED_AS_INVALID'+tag);
    await opens(review(near,[row(near,'rd-1',['bottom','height'],['top','wallThickness'],[]),row(near,'rd-2',['wallThickness'],[],[clash('bottom'),clash('top'),clash('height')])]),
      saved,'R13_B570_01_WALL_ROW_EXACT_CONTRADICTION_LISTED'+tag);
    assert.throws(()=>R.validate(review(near,[row(near,'rd-2',['bottom','height','wallThickness'],[],[filedTop])])),
      error=>error.code==='SUM_CONFLICT','R13_B570_01_RELATED_SUPPLY_EXACT_CONTRADICTION_BLOCKED'+tag);
  }
  // 7q. 精確相等不是矛盾：未確認的高度 2700.5 與頂高 2700.5（底高 0）在精確值下相符，兩欄各自列非法值（不可確認），不列矛盾；
  //     改寫成矛盾的核對列反而不能開。小數值不是一律算矛盾。
  {let exact=two({bottom:0,height:2700,top:2700,wallThickness:120},{bottom:0,wallThickness:120});
    exact=R.edit(exact,{type:'edit',id:'rd-2',fields:{height:{raw:'2700.5',unit:'mm',basis:{kind:'distance',note:''}}}});exact=unconfirmedTop(exact,'rd-2','270.05','cm');
    const first=row(exact,'rd-1',['bottom','height','wallThickness'],['top'],[]),odd=field=>({field,reason:'invalid-value',detail:'EXACT_INTEGER_MM'});
    await opens(review(exact,[first,row(exact,'rd-2',[],['bottom','wallThickness'],[odd('top'),odd('height')])]),saved,'R13_B570_01_EXACT_EQUAL_FRACTIONS_NOT_CONTRADICTION');
    assert.throws(()=>R.validate(review(exact,[first,row(exact,'rd-2',[],['wallThickness'],[clash('bottom'),clash('top'),clash('height')])])),
      error=>error.code==='R13_REVIEW_COMPLETENESS','R13_B570_01_EXACT_EQUAL_FRACTIONS_NOT_LISTED_AS_CONTRADICTION');}
  // 7r. RC 柱、RC 樑走同一判斷：頂高／樑頂是字面合法的小數時，僅核對來源的列同樣逐欄列矛盾。
  {let column=R.edit(clone(clashed),{type:'create',kind:'rc-column',name:'小數柱'});
    column=unconfirmedTop(fill(column,'rd-3',{x:0,y:0,width:400,depth:400,bottom:0,height:2531}),'rd-3','2531.5','mm');
    const first=row(column,'rd-1',['bottom','height','wallThickness'],['top'],[]);
    await opens(review(column,[first,row(column,'rd-3',[],['x','y','width','depth'],[clash('bottom'),clash('top'),clash('height')])]),saved,'R13_B570_01_RC_COLUMN_EXACT_CONTRADICTION_LISTED');
    assert.throws(()=>R.validate(review(column,[first,row(column,'rd-3',[],['x','y','width','depth','bottom','height'],[{field:'top',reason:'invalid-value',detail:'EXACT_INTEGER_MM'}])])),
      error=>error.code==='R13_REVIEW_COMPLETENESS','R13_B570_01_RC_COLUMN_CONFLICT_NOT_FILED_AS_INVALID');
    let beam=R.edit(clone(clashed),{type:'create',kind:'rc-beam',name:'小數樑'});beam=R.edit(beam,{type:'edit',id:'rd-3',axis:'x'});
    beam=unconfirmedTop(fill(beam,'rd-3',{start:0,end:3000,center:0,width:300,depth:600,bottom:2000},undefined,{start:'world-x',end:'world-x',center:'world-y'}),'rd-3','260.05','cm');
    await opens(review(beam,[first,row(beam,'rd-3',[],['start','end','center','width'],[clash('depth'),clash('bottom'),clash('top')])]),saved,'R13_B570_01_RC_BEAM_EXACT_CONTRADICTION_LISTED');
    assert.throws(()=>R.validate(review(beam,[first,row(beam,'rd-3',[],['start','end','center','width','depth','bottom'],[{field:'top',reason:'invalid-value',detail:'EXACT_INTEGER_MM'}])])),
      error=>error.code==='R13_REVIEW_COMPLETENESS','R13_B570_01_RC_BEAM_CONFLICT_NOT_FILED_AS_INVALID');}
});
