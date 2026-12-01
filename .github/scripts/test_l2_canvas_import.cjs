'use strict';
/* L2: synthetic repositories and original-shaped API/ZIP fixtures only.
 * These fixtures are never published as CI measurements or acceptance. */
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {spawnSync}=require('node:child_process');
const R=require('../../geometry-web/canvas_registry.js');
const encode=value=>JSON.stringify(value,null,2)+'\n';
const API='repos/ZhiQiYang/geometry-axiom';
function write(root,relative,value){
  const file=path.join(root,relative);fs.mkdirSync(path.dirname(file),{recursive:true});
  fs.writeFileSync(file,typeof value==='string'||Buffer.isBuffer(value)?value:encode(value));
}
function command(root,args){
  const result=spawnSync(args[0],args.slice(1),{cwd:root,encoding:'utf8'});
  assert.equal(result.status,0,'L2_CANVAS_FIXTURE_COMMAND '+result.stderr);return result.stdout.trim();
}
function files(root){
  const values={};
  const walk=directory=>{for(const entry of fs.readdirSync(directory,{withFileTypes:true})){
    if(entry.name==='.git')continue;
    const file=path.join(directory,entry.name);
    if(entry.isDirectory())walk(file);else values[path.relative(root,file)]=fs.readFileSync(file).toString('base64');
  }};
  walk(root);return values;
}
function fixture(ids=['P9001','P9002']){
  const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'l2-canvas-')),root=path.join(temporary,'repo');
  fs.mkdirSync(root);
  write(root,R.PLAN,{schema:'geometry-cdp-shards/1',shards:[{index:1,sections:['Setup','P88']},
    {index:2,sections:['P72','P353','P359']}],boundaries:[{after:'P88',before:'P72',localStorage:{}}]});
  write(root,R.GOLDEN,{schema:'geometry-cdp-sections/1',mode:'full',total:9,
    sections:{Setup:0,P88:2,P72:1,P353:4,P359:2}});
  const stage=path.join(temporary,'migration'),migration=R.migrate(root,{baseSha:'f'.repeat(40),outdir:stage});
  for(const relative of migration.files)write(root,relative,fs.readFileSync(path.join(stage,relative)));
  for(const relative of migration.deletes)fs.unlinkSync(path.join(root,relative));
  for(const id of ids){write(root,'geometry-web/canvas_sections/'+id+'.js','module.exports=async()=>{};\n');R.stageModule(root,id);}
  command(root,['git','init','--quiet']);command(root,['git','add','.']);
  command(root,['git','-c','user.name=L2 synthetic fixture','-c','user.email=l2@example.invalid','commit','--quiet','-m','synthetic fixture']);
  const head=command(root,['git','rev-parse','HEAD']),tree=command(root,['git','rev-parse','HEAD^{tree}']);
  const bin=path.join(temporary,'bin'),apiFile=path.join(temporary,'api.json'),responses={};
  fs.mkdirSync(bin);write(temporary,'api.json',responses);
  const stub='#!'+process.execPath+'\n'+
    "const fs=require('node:fs');const api=JSON.parse(fs.readFileSync(process.env.L2_CANVAS_FAKE_API));"+
    "if(process.argv[2]!=='api'||!Object.hasOwn(api,process.argv[3]))process.exit(77);"+
    "process.stdout.write(JSON.stringify(api[process.argv[3]]));\n";
  write(bin,'gh',stub);fs.chmodSync(path.join(bin,'gh'),0o755);
  const previous={PATH:process.env.PATH,L2_CANVAS_FAKE_API:process.env.L2_CANVAS_FAKE_API};
  process.env.PATH=bin+path.delimiter+process.env.PATH;process.env.L2_CANVAS_FAKE_API=apiFile;
  return {root,temporary,head,tree,responses,apiFile,ids,
    close(){for(const [key,value]of Object.entries(previous))if(value===undefined)delete process.env[key];else process.env[key]=value;
      fs.rmSync(temporary,{recursive:true,force:true});}};
}
function original(f,id,index,modify=()=>{}){
  const runId=100+index,artifactId=200+index,assertions=2+index;
  const result={schema:'geometry-cdp-result/1',completed:true,failedAssertions:0,skipped:[],sectionsFailed:false,
    unexpectedBrowserExceptions:0,scope:{mode:'partial',module:id,filters:['GEOMETRY_CANVAS_MODULE_ONLY'],modifiers:[]},
    goldenCompare:'not compared (partial mode)',sectionOrder:[id],sections:{[id]:assertions},passedAssertions:assertions,
    sectionElapsedMs:{[id]:10+index}};
  const manifest={schema:'geometry-canvas-section-measurement/1',execution_sha:f.head,head_sha:f.head,tree:f.tree,
    run_id:String(runId),run_attempt:'1',module:'geometry-web/canvas_sections/'+id+'.js',
    module_sha256:R.moduleSourceHash(f.root,'geometry-web/canvas_sections/'+id+'.js'),command:['node','geometry-web/cdp_test.js'],
    process_exit:0,runtime_fresh:true,runtime_version:'a'.repeat(64),capture_verified:true,acceptance:false};
  modify({manifest,result});
  const stdout='CDP_RESULT '+JSON.stringify(result)+'\n',stderr='';
  manifest.files={'stdout.log':R.sha(stdout),'stderr.log':R.sha(stderr)};
  const members={'manifest.json':encode(manifest),'stdout.log':stdout,'stderr.log':stderr};
  const artifactFile=path.join(f.temporary,'original-'+index+'.zip');
  const code='import sys,json,zipfile\nm=json.load(sys.stdin)\nwith zipfile.ZipFile(sys.argv[1],"w") as z:\n for k,v in m.items(): z.writestr(k,v)\n';
  const zip=spawnSync(process.env.PYTHON||'python3',['-c',code,artifactFile],{input:JSON.stringify(members),encoding:'utf8'});
  assert.equal(zip.status,0,'L2_CANVAS_FIXTURE_ZIP '+zip.stderr);
  f.responses[API+'/actions/artifacts/'+artifactId]={id:artifactId,expired:false,digest:'sha256:'+R.sha(fs.readFileSync(artifactFile)),
    workflow_run:{id:runId,head_sha:f.head}};
  f.responses[API+'/actions/runs/'+runId+'/attempts/1']={id:runId,run_attempt:1,path:'.github/workflows/canvas-section-measure.yml',
    status:'completed',conclusion:'success',head_sha:f.head,event:'workflow_dispatch'};
  fs.writeFileSync(f.apiFile,encode(f.responses));
  return {id,artifactId,artifactFile};
}
function requireBatch(){assert.equal(typeof R.importCosts,'function','L2_CANVAS_ATOMIC_BATCH_ENTRY');}
function requireMeasurement(){assert.equal(typeof R.loadForMeasurement,'function','L2_CANVAS_EXPLICIT_MEASUREMENT_ENTRY');}

test('L2_CANVAS_TWO_CANDIDATES_ONE_ATOMIC_IMPORT',()=>{
  requireBatch();const f=fixture();
  try{
    const legacy=R.legacyView(f.root,{allowCandidates:true});
    const first=original(f,'P9001',1),second=original(f,'P9002',2);
    const adopted=R.importCosts(f.root,[first,second]);
    assert.equal(adopted.length,2,'L2_CANVAS_IMPORTS_ALL');
    assert.deepEqual(adopted.map(x=>x.assertions),[3,4],'L2_CANVAS_COUNTS_FROM_ORIGINALS');
    assert.ok(adopted.every(x=>x.acceptance===false),'L2_CANVAS_MEASUREMENT_NOT_ACCEPTANCE');
    assert.equal(R.load(f.root).acceptance,true,'L2_CANVAS_FINAL_FULL_LOAD');
    assert.deepEqual(R.legacyView(f.root),legacy,'L2_CANVAS_LEGACY_PINS_UNCHANGED');
  }finally{f.close();}
});

test('L2_CANVAS_SECOND_FAILURE_WRITES_NOTHING',()=>{
  requireBatch();const f=fixture();
  try{
    const first=original(f,'P9001',1),second=original(f,'P9002',2,({result})=>{result.failedAssertions=1;});
    const before=files(f.root);
    assert.throws(()=>R.importCosts(f.root,[first,second]),/R386_CANVAS_COST_PARTIAL_RESULT/,'L2_CANVAS_TRUE_FAILURE_REJECTED');
    assert.deepEqual(files(f.root),before,'L2_CANVAS_FAILED_BATCH_ZERO_PAYLOAD_WRITE');
  }finally{f.close();}
});

test('L2_CANVAS_FINAL_VALIDATION_ROLLS_BACK_ALL_IMPORTS',()=>{
  requireBatch();const f=fixture(['P9001','P9002','P9003']);
  try{
    const first=original(f,'P9001',1),second=original(f,'P9002',2),before=files(f.root);
    assert.throws(()=>R.importCosts(f.root,[first,second]),/R386_CANVAS_COST_RECEIPT_REQUIRED/,'L2_CANVAS_INCOMPLETE_BATCH_REJECTED');
    assert.deepEqual(files(f.root),before,'L2_CANVAS_FINAL_FAILURE_ROLLBACK');
  }finally{f.close();}
});

test('L2_CANVAS_DUPLICATE_AND_MIXED_ORIGINALS_REJECTED',()=>{
  requireBatch();const f=fixture();
  try{
    const first=original(f,'P9001',1),second=original(f,'P9002',2),before=files(f.root);
    assert.throws(()=>R.importCosts(f.root,[first,first]),/L2_CANVAS_BATCH_DUPLICATE/,'L2_CANVAS_DUPLICATE_ID');
    f.responses[API+'/actions/artifacts/'+second.artifactId].workflow_run.id=999;
    fs.writeFileSync(f.apiFile,encode(f.responses));
    assert.throws(()=>R.importCosts(f.root,[first,second]),/R386_CANVAS_OFFICIAL_ARTIFACT_RUN/,'L2_CANVAS_MIXED_RUN');
    assert.deepEqual(files(f.root),before,'L2_CANVAS_BAD_IDENTITY_ZERO_WRITE');
  }finally{f.close();}
});

test('L2_CANVAS_EXECUTION_MUST_MATCH_REAL_CHECKOUT',()=>{
  requireBatch();const f=fixture(['P9001']);
  try{
    const first=original(f,'P9001',1,({manifest})=>{manifest.execution_sha=manifest.head_sha='b'.repeat(40);});
    f.responses[API+'/actions/runs/101/attempts/1'].head_sha='b'.repeat(40);
    f.responses[API+'/actions/artifacts/201'].workflow_run.head_sha='b'.repeat(40);
    fs.writeFileSync(f.apiFile,encode(f.responses));
    assert.throws(()=>R.importCosts(f.root,[first]),/L2_CANVAS_BATCH_HEAD/,'L2_CANVAS_UNMEASURED_HEAD_REJECTED');
  }finally{f.close();}
});

test('L2_CANVAS_STALE_SOURCE_ONLY_EXPLICIT_MEASUREMENT',()=>{
  requireBatch();requireMeasurement();const f=fixture(['P9001']);
  try{
    R.importCosts(f.root,[original(f,'P9001',1)]);
    write(f.root,'geometry-web/canvas_sections/P9001.js','module.exports=async()=>{ return 1; };\n');
    assert.throws(()=>R.load(f.root),/R386_CANVAS_COST_SOURCE/,'L2_CANVAS_FORMAL_STALE_STILL_RED');
    const before=files(f.root);let measuring;
    assert.doesNotThrow(()=>{measuring=R.loadForMeasurement(f.root,['P9001']);},'L2_CANVAS_NAMED_STALE_SOURCE_CAN_BE_REMEASURED');
    assert.equal(measuring.acceptance,false,'L2_CANVAS_STALE_MEASUREMENT_IS_NOT_ACCEPTANCE');
    assert.deepEqual(files(f.root),before,'L2_CANVAS_MEASUREMENT_DOES_NOT_REWRITE_HEAD');
    R.importCosts(f.root,[original(f,'P9001',2)]);
    assert.equal(R.load(f.root).acceptance,true,'L2_CANVAS_FRESH_REPLACEMENT_REQUIRED');
  }finally{f.close();}
});

test('L2_CANVAS_MEASUREMENT_CANNOT_IGNORE_ANOTHER_SECTION_OR_LEGACY_PIN',()=>{
  requireBatch();requireMeasurement();const f=fixture();
  try{
    R.importCosts(f.root,[original(f,'P9001',1),original(f,'P9002',2)]);
    write(f.root,'geometry-web/canvas_sections/P9002.js','module.exports=async()=>{ return 2; };\n');
    assert.throws(()=>R.loadForMeasurement(f.root,['P9001']),/R386_CANVAS_COST_SOURCE/,'L2_CANVAS_OTHER_STALE_REJECTED');
    const fragment=path.join(f.root,R.DIRECTORY,'P88.json'),row=JSON.parse(fs.readFileSync(fragment));row.assertions--;
    fs.writeFileSync(fragment,encode(row));
    assert.throws(()=>R.loadForMeasurement(f.root,['P9001','P9002']),/R386_CANVAS_COUNT_DRIFT/,'L2_CANVAS_MEASUREMENT_KEEP_LEGACY_PIN');
  }finally{f.close();}
});

test('L2_CANVAS_MEASUREMENT_CANNOT_IGNORE_CORRUPT_RECEIPT',()=>{
  requireBatch();requireMeasurement();const f=fixture(['P9001']);
  try{
    R.importCosts(f.root,[original(f,'P9001',1)]);
    const row=JSON.parse(fs.readFileSync(path.join(f.root,R.DIRECTORY,'P9001.json')));
    fs.appendFileSync(path.join(f.root,row.cost.receipt),' ');
    write(f.root,'geometry-web/canvas_sections/P9001.js','module.exports=async()=>{ return 3; };\n');
    assert.throws(()=>R.loadForMeasurement(f.root,['P9001']),/R386_CANVAS_COST_RECEIPT_HASH/,'L2_CANVAS_CORRUPT_IS_NOT_STALE');
  }finally{f.close();}
});

test('L2_CANVAS_MEASUREMENT_ENV_NEVER_RELAXES_FORMAL_LOAD',()=>{
  requireBatch();requireMeasurement();const f=fixture(['P9001']);
  const keys=['GEOMETRY_CANVAS_MEASURE_SECTION','GEOMETRY_CANVAS_MODULE_ONLY','GEOMETRY_CANVAS_MODULE'];
  const before=Object.fromEntries(keys.map(key=>[key,process.env[key]]));
  try{
    R.importCosts(f.root,[original(f,'P9001',1)]);
    write(f.root,'geometry-web/canvas_sections/P9001.js','module.exports=async()=>{ return 4; };\n');
    process.env.GEOMETRY_CANVAS_MEASURE_SECTION='P9001';process.env.GEOMETRY_CANVAS_MODULE_ONLY='1';process.env.GEOMETRY_CANVAS_MODULE='P9001';
    assert.equal(R.load(f.root,{allowCandidates:true}).acceptance,false,'L2_CANVAS_MEASUREMENT_REACHES_PARTIAL_DISPATCH');
    assert.throws(()=>R.load(f.root),/R386_CANVAS_COST_SOURCE/,'L2_CANVAS_ENV_NO_FORMAL_BYPASS');
    process.env.GEOMETRY_CANVAS_MODULE='P9002';
    assert.throws(()=>R.load(f.root,{allowCandidates:true}),/L2_CANVAS_MEASUREMENT_SCOPE/,'L2_CANVAS_ENV_SCOPE_BOUND');
  }finally{
    for(const [key,value]of Object.entries(before))if(value===undefined)delete process.env[key];else process.env[key]=value;
    f.close();
  }
});

test('L2_CANVAS_PLAN_LISTS_ONLY_PENDING_AND_STALE_SOURCES',()=>{
  requireBatch();assert.equal(typeof R.measurementPlan,'function','L2_CANVAS_MEASUREMENT_PLAN_ENTRY');
  const f=fixture();
  try{
    assert.deepEqual(R.measurementPlan(f.root).sections,[{id:'P9001',reason:'pending'},{id:'P9002',reason:'pending'}],
      'L2_CANVAS_PENDING_DISCOVERY');
    R.importCosts(f.root,[original(f,'P9001',1),original(f,'P9002',2)]);
    assert.deepEqual(R.measurementPlan(f.root).sections,[],'L2_CANVAS_FRESH_NOT_REMEASURED');
    write(f.root,'geometry-web/canvas_sections/P9002.js','module.exports=async()=>{ return 5; };\n');
    assert.deepEqual(R.measurementPlan(f.root).sections,[{id:'P9002',reason:'stale-source'}],'L2_CANVAS_STALE_DISCOVERY');
    const fragment=path.join(f.root,R.DIRECTORY,'P88.json'),row=JSON.parse(fs.readFileSync(fragment));row.assertions--;
    fs.writeFileSync(fragment,encode(row));
    assert.throws(()=>R.measurementPlan(f.root),/R386_CANVAS_COUNT_DRIFT/,'L2_CANVAS_PLAN_NOT_ERROR_SWALLOWING');
  }finally{f.close();}
});

test('L2_CANVAS_NEW_IMPORT_DESTINATION_REJECTS_SYMLINKS',()=>{
  requireBatch();const f=fixture(['P9001']);
  try{
    const first=original(f,'P9001',1),outside=path.join(f.temporary,'outside');fs.mkdirSync(outside);
    const destination=path.join(f.root,'geometry-web/canvas-registry/costs/P9001');
    fs.mkdirSync(path.dirname(destination),{recursive:true});fs.symlinkSync(outside,destination,'dir');
    assert.throws(()=>R.importCosts(f.root,[first]),/L2_CANVAS_IMPORT_DESTINATION/,'L2_CANVAS_WRITE_CANNOT_FOLLOW_SYMLINK');
    assert.deepEqual(fs.readdirSync(outside),[],'L2_CANVAS_OUTSIDE_UNCHANGED');
  }finally{f.close();}
});
