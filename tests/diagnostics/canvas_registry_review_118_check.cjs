'use strict';
/* Issue #118 留言 7254832113（canvas_registry.js 靜態審查）的回歸測試（只有 T）。
 * 每一條 test 對應審查一項，紅在具名 marker 上；全部是隔離暫存 root 裡的合成
 * 測具：ZIP、收據、gh 回應都在這裡造出來，從不是 CI 收據，也不寫進 repo。
 * 需要碰內部函式的（第 3、5 項）用 Node VM 重新包一份 canvas_registry.js 原文，
 * 只替換已有獨立測試的收據驗證器，不改被測的組合邏輯。
 * 本檔刻意不登錄進 tests/registry_migrate.py 的 self-test（它要求
 * canvas_registry_contract_check.cjs 恰好 1 條 test）；修正 PR 再接上。 */
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),vm=require('node:vm');
const crypto=require('node:crypto'),nodeModule=require('node:module');
const {spawnSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
const API_FILE=path.join(ROOT,'geometry-web/canvas_registry.js');
const R=require(API_FILE);
const BASE='f'.repeat(40),SHA_A='a'.repeat(40),TREE='b'.repeat(40);
const sha=raw=>crypto.createHash('sha256').update(raw).digest('hex');
const encode=value=>JSON.stringify(value,null,2)+'\n';
const write=(root,relative,value)=>{
  const target=path.join(root,relative);fs.mkdirSync(path.dirname(target),{recursive:true});
  fs.writeFileSync(target,Buffer.isBuffer(value)||typeof value==='string'?value:encode(value));
};
const zipWrite=(file,members)=>{
  const code='import sys,json,zipfile,base64\nm=json.load(sys.stdin)\nwith zipfile.ZipFile(sys.argv[1],"w") as z:\n for n in sorted(m): z.writestr(n,base64.b64decode(m[n]))';
  const run=spawnSync(process.env.PYTHON||'python3',['-c',code,file],{input:JSON.stringify(Object.fromEntries(Object.entries(members).map(([k,v])=>[k,Buffer.from(v).toString('base64')])))});
  assert.equal(run.status,0,String(run.stderr));
};
const tempRoots=[];
test.after(()=>{for(const root of tempRoots)fs.rmSync(root,{recursive:true,force:true});});
/* Legacy registry with P205→P353 in unit 2 (the P2052 anchor). */
function legacyRoot(){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'r118-canvas-'));tempRoots.push(root);
  write(root,'geometry-web/canvas_shards.json',{schema:'geometry-cdp-shards/1',shards:[
    {index:1,sections:['Setup','P88']},{index:2,sections:['P72','P205','P353','P359']}],
    boundaries:[{after:'P88',before:'P72',localStorage:{}}]});
  write(root,'geometry-web/cdp_sections.golden.json',{schema:'geometry-cdp-sections/1',mode:'full',total:34,
    sections:{Setup:0,P88:2,P72:1,P205:25,P353:4,P359:2}});
  const migrated=R.migrate(root,{baseSha:BASE,outdir:path.join(root,'.stage')});
  for(const relative of migrated.files)write(root,relative,fs.readFileSync(path.join(root,'.stage',relative)));
  for(const relative of migrated.deletes)fs.unlinkSync(path.join(root,relative));
  fs.rmSync(path.join(root,'.stage'),{recursive:true});
  R.load(root);return root;
}
const moduleFile=id=>'geometry-web/canvas_sections/'+id+'.js';
function stage(root,id){write(root,moduleFile(id),'module.exports=async()=>{};\n');R.stageModule(root,id);}
/* Synthetic module measurement ZIP in the producer's shape
 * (.github/scripts/canvas_section_measure.py run()). */
function measurementZip(root,id,file,{assertions=3,milliseconds=1234.5,attempt='1',runtime=true,mutate=()=>{}}={}){
  const result={schema:'geometry-cdp-result/1',completed:true,passedAssertions:assertions,failedAssertions:0,skipped:[],
    sections:{[id]:assertions},sectionOrder:[id],sectionElapsedMs:{[id]:milliseconds},unexpectedBrowserExceptions:0,
    scope:{mode:'partial',module:id,filters:['GEOMETRY_CANVAS_MODULE_ONLY'],modifiers:[]},goldenCompare:'not compared (partial mode)'};
  const members={'stdout.log':Buffer.from('=== '+id+'. synthetic ===\nCDP_RESULT '+JSON.stringify(result)+'\n'),'stderr.log':Buffer.alloc(0)};
  const runtimeStdout=Buffer.from(JSON.stringify({schema:'geometry-runtime/1',version:'c'.repeat(64),fresh:true,root:'/x',pid:41,session:'s'})+'\n');
  const files={'stdout.log':sha(members['stdout.log']),'stderr.log':sha(members['stderr.log']),
    'runtime.stdout':sha(runtimeStdout),'runtime.stderr':sha(Buffer.alloc(0))};
  if(runtime){members['runtime.stdout']=runtimeStdout;members['runtime.stderr']=Buffer.alloc(0);}
  const manifest={schema:'geometry-canvas-section-measurement/1',execution_sha:SHA_A,head_sha:SHA_A,tree:TREE,run_id:'7',run_attempt:attempt,
    module:moduleFile(id),module_sha256:R.moduleSourceHash(root,moduleFile(id)),command:['node','geometry-web/cdp_test.js'],process_exit:0,
    runtime_fresh:true,runtime_version:'c'.repeat(64),capture_verified:true,acceptance:false,files};
  const state={manifest,members};mutate(state);
  state.members['manifest.json']=Buffer.from(encode(state.manifest));
  fs.mkdirSync(path.dirname(file),{recursive:true});zipWrite(file,state.members);
  return {raw:fs.readFileSync(file),measured:{assertions,milliseconds,runId:'7',attempt,executionSha:SHA_A,headSha:SHA_A}};
}
/* Writes the cost receipt + fragment exactly as importCost would (L1088-1095). */
function admit(root,id,options={}){
  const artifactId=options.artifactId||'11',directory='geometry-web/canvas-registry/costs/'+id+'/'+artifactId;
  const {raw,measured}=measurementZip(root,id,path.join(root,directory,'artifact.zip'),options);
  const receipt={schema:'geometry-canvas-section-cost/1',artifact:{id:Number(artifactId),
    url:'https://api.github.com/repos/ZhiQiYang/geometry-axiom/actions/artifacts/'+artifactId,path:directory+'/artifact.zip',sha256:sha(raw),runId:'7'},measured};
  const receiptRaw=encode(receipt);write(root,directory+'/receipt.json',receiptRaw);
  const fragment=R.DIRECTORY+'/'+id+'.json',row=JSON.parse(fs.readFileSync(path.join(root,fragment),'utf8'));
  write(root,fragment,{...row,assertions:measured.assertions,provenance:{kind:'ci-capture',executionSha:SHA_A,headSha:SHA_A,runId:'7',attempt:measured.attempt},
    cost:{receipt:directory+'/receipt.json',sha256:sha(Buffer.from(receiptRaw))}});
  return {fragment,receipt:directory+'/receipt.json'};
}
/* Isolated `gh api` double: answers only the two endpoints importCost queries. */
function withGh(responses,body){
  const bin=fs.mkdtempSync(path.join(os.tmpdir(),'r118-gh-'));tempRoots.push(bin);
  fs.writeFileSync(path.join(bin,'responses.json'),JSON.stringify(responses));
  fs.writeFileSync(path.join(bin,'gh'),'#!'+process.execPath+'\nconst r=require('+JSON.stringify(path.join(bin,'responses.json'))+
    ');const e=process.argv[3];if(process.argv[2]!=="api"||!r[e]){process.stderr.write("no stub "+e);process.exit(1);}process.stdout.write(JSON.stringify(r[e]));\n',{mode:0o755});
  const previous=process.env.PATH;process.env.PATH=bin+path.delimiter+previous;
  try{return body();}finally{process.env.PATH=previous;}
}
const officialFor=(artifactId,raw)=>({
  ['repos/ZhiQiYang/geometry-axiom/actions/artifacts/'+artifactId]:{id:Number(artifactId),expired:false,digest:'sha256:'+sha(raw),workflow_run:{id:7}},
  'repos/ZhiQiYang/geometry-axiom/actions/runs/7/attempts/1':{id:7,run_attempt:1,path:'.github/workflows/canvas-section-measure.yml',
    status:'completed',conclusion:'success',head_sha:SHA_A,event:'workflow_dispatch'}});
function tree(root){
  const out={};const walk=relative=>{for(const name of fs.readdirSync(path.join(root,relative)).sort()){
    const child=relative?relative+'/'+name:name,stat=fs.lstatSync(path.join(root,child));
    if(stat.isDirectory())walk(child);else out[child]=sha(fs.readFileSync(path.join(root,child)));}};
  walk('');return out;
}
/* Node VM copy of canvas_registry.js with named internal bindings replaceable. */
function internals(){
  const source=fs.readFileSync(API_FILE,'utf8'),names=['readUnitCosts','readSlotProof','verifyCost','verifyDriverRow','sourceClosure'];
  const wrapped='(function(exports,require,module,__filename,__dirname){'+source+'\n;module.exports.__stub=(name,fn)=>{switch(name){'+
    names.map(name=>'case '+JSON.stringify(name)+':'+name+'=fn;break;').join('')+'default:throw Error("unknown stub "+name);}};\n})';
  const module={exports:{}};
  vm.runInThisContext(wrapped,{filename:API_FILE+'#vm'})(module.exports,nodeModule.createRequire(API_FILE),module,API_FILE,path.dirname(API_FILE));
  return module.exports;
}

test('#118-1 R386_CANVAS_IMPORT_COST_REJECTION_ZERO_WRITE: import-cost 被最後的嚴格 load 拒絕時不得留下任何寫入',()=>{
  // 對照：只有 A 一個候選時，同一份合成原件與 gh 替身可以正常匯入（測具本身合法）。
  const control=legacyRoot();stage(control,'P1001');
  const outside=fs.mkdtempSync(path.join(os.tmpdir(),'r118-artifact-'));tempRoots.push(outside);
  const controlZip=path.join(outside,'control.zip'),{raw:controlRaw}=measurementZip(control,'P1001',controlZip);
  const imported=withGh(officialFor('21',controlRaw),()=>R.importCost(control,{id:'P1001',artifactFile:controlZip,artifactId:'21'}));
  assert.equal(imported.assertions,3,'R118_1_CONTROL_IMPORT_ACCEPTED');
  // 觸發：A、B 兩個候選，B 仍 cost:null；對 A 執行 import-cost。
  const root=legacyRoot();stage(root,'P1001');stage(root,'P1002');
  const zip=path.join(outside,'a.zip'),{raw}=measurementZip(root,'P1001',zip);
  const before=tree(root);
  assert.throws(()=>withGh(officialFor('22',raw),()=>R.importCost(root,{id:'P1001',artifactFile:zip,artifactId:'22'})),
    /R386_CANVAS_COST_RECEIPT_REQUIRED/,'R118_1_IMPORT_COST_REJECTED');
  assert.deepEqual(tree(root),before,'R386_CANVAS_IMPORT_COST_REJECTION_ZERO_WRITE');
});

test('#118-2 R386_CANVAS_COST_PROVENANCE_MUST_MATCH_RECEIPT: 片段的採證身分要等於收據 measured',()=>{
  const root=legacyRoot();stage(root,'P1001');const {fragment}=admit(root,'P1001');
  R.load(root);// 對照：一致時合法
  const original=fs.readFileSync(path.join(root,fragment));
  const cases={
    attempt:row=>({...row,provenance:{...row.provenance,attempt:'2'}}),
    runId:row=>({...row,provenance:{...row.provenance,runId:'8'}}),
    executionSha:row=>({...row,provenance:{...row.provenance,executionSha:'d'.repeat(40)}}),
    candidateWithReceipt:row=>({...row,provenance:{kind:'candidate'}}),
    unknownKind:row=>({...row,provenance:{...row.provenance,kind:'hand-typed'}})};
  const accepted=[];
  for(const [name,change] of Object.entries(cases)){
    write(root,fragment,change(JSON.parse(original)));
    try{R.load(root);accepted.push(name);}catch(error){assert.match(String(error.message),/^R386_CANVAS_/,name+' named');}
    fs.writeFileSync(path.join(root,fragment),original);
  }
  R.load(root);
  assert.deepEqual(accepted,[],'R386_CANVAS_COST_PROVENANCE_MUST_MATCH_RECEIPT');
});

test('#118-3 R386_CANVAS_BALANCE_INCLUDES_REVIEWED_DRIVER_COST: 自動分片容量要算進固定 driver 的已量測成本',()=>{
  const I=internals(),root=legacyRoot(),entry=R.DRIVER_SECTIONS.P2052;
  // 只替換已有獨立測試的收據驗證器；成本數字是純合成測具（P2052 用 main 收據記載的毫秒數）。
  const DRIVER_MS=14490.263519,UNIT2_MS=2090000;
  I.__stub('readUnitCosts',()=>({1:{milliseconds:1000},2:{milliseconds:UNIT2_MS}}));
  I.__stub('readSlotProof',()=>({}));
  I.__stub('verifyDriverRow',()=>({files:{}}));
  I.__stub('verifyCost',(_root,row)=>({milliseconds:row.id==='P2052'?DRIVER_MS:10}));
  write(root,moduleFile('P1001'),'module.exports=async()=>{};\n');
  const provenance={kind:'ci-capture',executionSha:SHA_A,headSha:SHA_A,runId:'7',attempt:'1'},cost={receipt:'synthetic',sha256:'0'.repeat(64)};
  write(root,R.DIRECTORY+'/P1001.json',{schema:R.SCHEMA,id:'P1001',assertions:3,unit:'auto',order:{after:[],before:[]},
    execution:{kind:'module',module:moduleFile('P1001'),export:'default'},provenance,cost,balance:{receipt:'synthetic',sha256:'0'.repeat(64)}});
  const withoutDriver=I.load(root);// 對照：無 driver 時 unit 2 = 2090000 ms，合於 35 分鐘
  assert.equal(withoutDriver.planning.fitsOriginalTimeout,true,'R118_3_CONTROL_FITS');
  write(root,R.DIRECTORY+'/P2052.json',{schema:R.SCHEMA,id:'P2052',assertions:28,unit:entry.unit,
    order:{anchor:{after:entry.after,before:entry.before}},execution:{kind:'driver',driver:entry.driver,flag:entry.flag},provenance,cost});
  let registry=null,error=null;try{registry=I.load(root);}catch(caught){error=caught;}
  const unit2=registry?registry.plan.shards[1].sections:null;
  if(registry)assert.ok(unit2.includes('P2052')&&!unit2.includes('P1001'),'R118_3_DRIVER_IN_UNIT2_MODULE_MOVED');
  assert.ok(error&&/R386_CANVAS_ORIGINAL_TIMEOUT_CAPACITY/.test(error.message),
    'R386_CANVAS_BALANCE_INCLUDES_REVIEWED_DRIVER_COST: unit 2 real load '+(UNIT2_MS+DRIVER_MS)+' ms > 2100000 ms, planner reported '+
    JSON.stringify(registry&&registry.planning.milliseconds)+' fits='+(registry&&registry.planning.fitsOriginalTimeout));
});

test('#118-4 R386_CANVAS_MODULE_RUNTIME_RAW_VERIFIED: 一般 module 量測原件的 runtime 探測要被重驗',()=>{
  const root=legacyRoot();stage(root,'P1001');
  const accepted=[];
  const variants={
    runtimeFilesMissing:{runtime:false},
    runtimeDigestMismatch:{mutate:state=>{state.manifest.files['runtime.stdout']='0'.repeat(64);}},
    runtimeVersionMismatch:{mutate:state=>{state.members['runtime.stdout']=Buffer.from(JSON.stringify({schema:'geometry-runtime/1',version:'d'.repeat(64),fresh:true,root:'/x',pid:41,session:'s'})+'\n');
      state.manifest.files['runtime.stdout']=sha(state.members['runtime.stdout']);}},
    runtimeNotFresh:{mutate:state=>{state.members['runtime.stdout']=Buffer.from(JSON.stringify({schema:'geometry-runtime/1',version:'c'.repeat(64),fresh:false,root:'/x',pid:41,session:'s'})+'\n');
      state.manifest.files['runtime.stdout']=sha(state.members['runtime.stdout']);}}};
  admit(root,'P1001');R.load(root);// 對照：完整原件合法
  for(const [name,options] of Object.entries(variants)){
    admit(root,'P1001',{artifactId:'3'+Object.keys(variants).indexOf(name),...options});
    try{R.load(root);accepted.push(name);}catch(error){assert.match(String(error.message),/^R386_CANVAS_COST_/,name+' named');}
  }
  assert.deepEqual(accepted,[],'R386_CANVAS_MODULE_RUNTIME_RAW_VERIFIED');
});

test('#118-5 對照（否證為獨立缺陷）：兩槽證明本來就不覆蓋聯合配置，改依賴宣告沒有新增缺口',()=>{
  // 事實：slotIdentity 不含片段 order；只改依賴宣告，舊證明身分不變（審查所述屬實）。
  const I=internals(),root=legacyRoot();
  I.__stub('sourceClosure',(_root,seeds)=>({files:{},sha256:sha(JSON.stringify(seeds))}));
  stage(root,'P1001');stage(root,'P1002');
  const before=I.slotIdentity(root,'P1001');
  const fragment=path.join(root,R.DIRECTORY+'/P1001.json'),row=JSON.parse(fs.readFileSync(fragment,'utf8'));
  write(root,R.DIRECTORY+'/P1001.json',{...row,order:{after:['P1002'],before:[]}});
  R.load(root,{allowCandidates:true});
  assert.deepEqual(I.slotIdentity(root,'P1001'),before,'R118_5_SLOT_IDENTITY_EXCLUDES_ORDER');
  // 但沒有任何依賴時，solver 也會把兩個各自證明的 module 放進同一 unit：
  // 每份證明只測「自己一個」在某槽，聯合配置從來不在單一證明的範圍內；
  // 這是逐 module 證明可組合的既有設計前提，由合併後完整 full／兩片實跑把關。
  const units={1:{milliseconds:100},2:{milliseconds:1000}},rows=[{id:'P1',order:{after:[],before:[]}},{id:'P2',order:{after:[],before:[]}}];
  const solved=R.solvePlacement(rows,{P1:{milliseconds:10},P2:{milliseconds:10}},units,{P1:[1,2],P2:[1,2]});
  assert.deepEqual(solved.assignment,{P1:1,P2:1},'R118_5_INDEPENDENT_PROOFS_ALREADY_COMPOSED');
});

test('#118-6 R386_CANVAS_CLI_UNKNOWN_OPTION_REJECTED: 拼錯的 --verify-ci 不得以 exit 0 回報',()=>{
  const root=legacyRoot();
  const cli=(...args)=>spawnSync(process.execPath,[API_FILE,'check','--root',root,...args],{encoding:'utf8'});
  const correct=cli('--verify-ci');// 對照：正確旗標會做（此處為空集合的）官方來源核對
  assert.equal(correct.status,0,correct.stderr);assert.ok(Object.hasOwn(JSON.parse(correct.stdout),'ciSources'),'R118_6_CONTROL_VERIFY_CI_RUNS');
  const typo=cli('--verify-cl','true');
  assert.ok(!(typo.status===0&&!Object.hasOwn(JSON.parse(typo.stdout||'{}'),'ciSources')),
    'R386_CANVAS_CLI_UNKNOWN_OPTION_REJECTED: exit '+typo.status+' stdout keys '+JSON.stringify(Object.keys(JSON.parse(typo.stdout||'{}'))));
});

test('#118-7 R386_CANVAS_SLOT_ORIGINAL_FAILURE_PRESERVED: module 原始失敗不得被 slot 清理錯誤覆蓋',async()=>{
  let calls=0;
  const helpers={eval_:async()=>{calls++;return calls===1?{local:{},session:{}}:calls===2?true:{local:{leaked:'1'},session:{}};}};
  let caught=null;
  try{await R.runSlotIsolation(helpers,async()=>{throw Error('R118_ORIGINAL_MODULE_FAILURE');});}catch(error){caught=error;}
  assert.ok(caught,'R118_7_REJECTED');
  const text=[caught.message,caught.cause?.message,...(caught.errors||[]).map(item=>item?.message)].filter(Boolean).join(' | ');
  assert.match(text,/R386_CANVAS_SLOT_STATE_RESTORE/,'R118_7_CLEANUP_FAILURE_REPORTED');
  assert.match(text,/R118_ORIGINAL_MODULE_FAILURE/,'R386_CANVAS_SLOT_ORIGINAL_FAILURE_PRESERVED: got '+text);
});
