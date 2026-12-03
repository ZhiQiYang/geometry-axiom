'use strict';
// L6：有界啟動、原輸出與來源綁定；只啟動合成 Node 子行程，不跑 Chromium。
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm');
const {EventEmitter}=require('node:events'),{spawn}=require('node:child_process'),{createRequire}=require('node:module');
const ROOT=path.resolve(__dirname,'../..'),HELPER=path.join(__dirname,'l6_chrome_startup.cjs');
const implementation=fs.existsSync(HELPER)?require(HELPER):null;
function api(marker){assert.ok(implementation,marker+': startup guard is required');return implementation;}
function fakeChild(pid,autoClose=true){
  const child=new EventEmitter();Object.assign(child,{pid,exitCode:null,signalCode:null,signals:[]});
  child.stdout=new EventEmitter();child.stderr=new EventEmitter();
  child.finish=(code=1)=>{child.exitCode=code;child.emit('close',code,null);};
  child.kill=signal=>{child.signals.push(signal);if(autoClose)child.finish();return true;};
  return child;
}
function scenario(lib,{autoClose=true,beforeRestart=async()=>{}}={}){
  const children=[],order=[];
  const guard=lib.createStartupGuard({launch:attempt=>{
    const child=fakeChild(100+attempt,autoClose);children.push(child);order.push('start-'+attempt);
    child.once('close',()=>order.push('close-'+attempt));return child;
  },beforeRestart:async()=>{order.push('port');await beforeRestart();}});
  guard.start();return {guard,children,order};
}
function realLaunch(code,children,order){
  return attempt=>{
    order.push('start-'+attempt);
    const child=spawn(process.execPath,['-e',typeof code==='function'?code(attempt):code],{stdio:['ignore','pipe','pipe']});
    child.output=[];child.errors=[];
    child.ready=new Promise(resolve=>child.stdout.once('data',resolve));
    child.stdout.on('data',chunk=>child.output.push(Buffer.from(chunk)));
    child.stderr.on('data',chunk=>child.errors.push(Buffer.from(chunk)));
    child.closed=new Promise(resolve=>child.once('close',(status,signal)=>{order.push('close-'+attempt);resolve({status,signal});}));
    children.push(child);return child;
  };
}
async function cleanup(lib,children){for(const child of children)lib.stopBrowser(child,'SIGKILL');await Promise.all(children.map(child=>child.closed));}

test('L6_CHROME_BOUNDED_RETRY_KEEPS_ORIGINAL_POLLS',async()=>{
  const lib=api('L6_CHROME_BOUNDED_RETRY_KEEPS_ORIGINAL_POLLS');
  assert.deepEqual([lib.MAX_POLLS,lib.MAX_ATTEMPTS,lib.FIRST_ATTEMPT_POLLS],[120,2,60]);
  const {guard,children,order}=scenario(lib);
  for(let i=0;i<120;i++)await guard.poll();
  assert.equal(children.length,2,'L6_CHROME_BOUNDED_RETRY_KEEPS_ORIGINAL_POLLS');
  assert.deepEqual(order,['start-1','close-1','port','start-2']);
  await assert.rejects(guard.poll(),/POLLS_EXHAUSTED/,'L6_CHROME_BOUNDED_RETRY_KEEPS_ORIGINAL_POLLS');
});
test('L6_CHROME_EARLY_EXIT_RETRY_RECHECKS_PORT',async()=>{
  const lib=api('L6_CHROME_EARLY_EXIT_RETRY_RECHECKS_PORT'),{guard,children,order}=scenario(lib);
  children[0].finish(1);await guard.poll();
  assert.equal(children.length,2,'L6_CHROME_EARLY_EXIT_RETRY_RECHECKS_PORT');
  assert.deepEqual(order,['start-1','close-1','port','start-2']);
  children[1].finish(1);await assert.rejects(guard.poll(),/EXIT_WITHOUT_CDP/);assert.equal(children.length,2);
});
test('L6_CHROME_CLEANUP_SPENDS_THE_SAME_POLLS',async()=>{
  const lib=api('L6_CHROME_CLEANUP_SPENDS_THE_SAME_POLLS'),{guard,children}=scenario(lib,{autoClose:false});
  for(let i=0;i<119;i++)await guard.poll();
  assert.equal(children.length,1);assert.equal(guard.waiting(),true);
  assert.deepEqual(children[0].signals,['SIGTERM','SIGKILL'],'L6_CHROME_CLEANUP_SPENDS_THE_SAME_POLLS');
  children[0].finish();
  await assert.rejects(guard.poll(),/NO_POLLS_FOR_RETRY/,'L6_CHROME_CLEANUP_SPENDS_THE_SAME_POLLS');
  assert.equal(children.length,1);
});
test('L6_CHROME_CDP_ENDPOINT_PERMANENTLY_CLOSES_RETRY',async()=>{
  const lib=api('L6_CHROME_CDP_ENDPOINT_PERMANENTLY_CLOSES_RETRY');
  for(const boundary of [{endpoint:'ws://127.0.0.1:9222/devtools/browser/one'},{websocketStarted:true}]){
    const {guard,children}=scenario(lib);await guard.poll(boundary);children[0].finish(1);
    await assert.rejects(guard.poll(),/EXIT_AFTER_STARTUP_BOUNDARY/,'L6_CHROME_CDP_ENDPOINT_PERMANENTLY_CLOSES_RETRY');
    assert.equal(children.length,1);
  }
});
test('L6_CHROME_FIRST_SECTION_FAILURE_CANNOT_RETRY_GREEN',async()=>{
  const lib=api('L6_CHROME_FIRST_SECTION_FAILURE_CANNOT_RETRY_GREEN'),{guard,children}=scenario(lib);
  children[0].finish(1);
  await assert.rejects(guard.poll({sectionStarted:true}),/EXIT_AFTER_STARTUP_BOUNDARY/,'L6_CHROME_FIRST_SECTION_FAILURE_CANNOT_RETRY_GREEN');
  await assert.rejects(guard.poll(),/EXIT_AFTER_STARTUP_BOUNDARY/);assert.equal(children.length,1);
});
test('L6_CHROME_UNKNOWN_PORT_ERROR_IS_FATAL',async()=>{
  const lib=api('L6_CHROME_UNKNOWN_PORT_ERROR_IS_FATAL'),failure=Error('L6 unknown port error');let checks=0;
  const {guard,children}=scenario(lib,{beforeRestart:async()=>{checks++;throw failure;}});children[0].finish();
  await assert.rejects(guard.poll(),error=>error===failure);
  await assert.rejects(guard.poll(),error=>error===failure);
  assert.equal(checks,1,'L6_CHROME_UNKNOWN_PORT_ERROR_IS_FATAL');assert.equal(children.length,1);
});
test('L6_CHROME_START_CANNOT_RESET_POLLS',async()=>{
  const lib=api('L6_CHROME_START_CANNOT_RESET_POLLS'),{guard,children}=scenario(lib);
  assert.throws(()=>guard.start(),/ALREADY_STARTED/);
  for(let i=0;i<120;i++)await guard.poll();
  assert.throws(()=>guard.start(),/ALREADY_STARTED/);
  await assert.rejects(guard.poll(),/POLLS_EXHAUSTED/,'L6_CHROME_START_CANNOT_RESET_POLLS');assert.equal(children.length,2);
});
test('L6_CHROME_RAW_PIPES_CLOSE_BEFORE_NEXT_PROCESS',{timeout:5000},async()=>{
  const lib=api('L6_CHROME_RAW_PIPES_CLOSE_BEFORE_NEXT_PROCESS'),children=[],order=[];
  const guard=lib.createStartupGuard({launch:realLaunch("process.stdout.write(Buffer.from([0,255,10]));process.stderr.write('original stderr\\n');setInterval(()=>{},1000);",children,order)});
  try{
    const first=guard.start();await first.ready;
    for(let i=0;i<60;i++)await guard.poll();
    assert.equal(children.length,1,'L6_CHROME_RAW_PIPES_CLOSE_BEFORE_NEXT_PROCESS');
    assert.equal(guard.waiting(),true,'L6_CHROME_RAW_PIPES_CLOSE_BEFORE_NEXT_PROCESS');
    await first.closed;await guard.poll();
    assert.equal(children.length,2);assert.ok(order.indexOf('close-1')<order.indexOf('start-2'),'L6_CHROME_RAW_PIPES_CLOSE_BEFORE_NEXT_PROCESS');
    assert.deepEqual(Buffer.concat(first.output),Buffer.from([0,255,10]));
    assert.equal(Buffer.concat(first.errors).toString(),'original stderr\n');
  }finally{await cleanup(lib,children);}
});
test('L6_CHROME_REAL_FIRST_SECTION_FAILURE_IS_FINAL',{timeout:5000},async()=>{
  const lib=api('L6_CHROME_REAL_FIRST_SECTION_FAILURE_IS_FINAL'),children=[],order=[];
  const guard=lib.createStartupGuard({launch:realLaunch(attempt=>attempt===1?
    "process.stdout.write('=== P_FIRST ===\\nFAIL L6_FIRST_SECTION_NEGATIVE_CONTROL\\n');process.exitCode=1;":
    "process.stdout.write('PASS: must never replace first failure\\n');",children,order)});
  try{
    const first=guard.start(),status=await first.closed;
    assert.equal(status.status,1);assert.match(Buffer.concat(first.output).toString(),/=== P_FIRST ===\nFAIL/);
    await assert.rejects(guard.poll({sectionStarted:true}),/EXIT_AFTER_STARTUP_BOUNDARY/,'L6_CHROME_REAL_FIRST_SECTION_FAILURE_IS_FINAL');
    assert.equal(children.length,1,'L6_CHROME_REAL_FIRST_SECTION_FAILURE_IS_FINAL');
  }finally{await cleanup(lib,children);}
});
test('L6_CHROME_CANNOT_STOP_AN_UNOWNED_PROCESS',()=>{
  const lib=api('L6_CHROME_CANNOT_STOP_AN_UNOWNED_PROCESS'),child=fakeChild(999);
  assert.throws(()=>lib.stopBrowser(child,'SIGTERM'),/UNOWNED_CHILD/,'L6_CHROME_CANNOT_STOP_AN_UNOWNED_PROCESS');assert.deepEqual(child.signals,[]);
});

test('L6_CHROME_HELPER_BYTES_INVALIDATE_REAL_PLAN_WITH_SAME_MTIME',()=>{
  api('L6_CHROME_HELPER_BYTES_INVALIDATE_REAL_PLAN_WITH_SAME_MTIME');
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'l6-source-plan-'));
  const relative='tests/diagnostics/l6_chrome_startup.cjs',helperFile=path.join(ROOT,'tests/helpers/canvas_shards.js');
  const actualRegistry=require(path.join(ROOT,'geometry-web/canvas_registry.js'));
  const legacyPlan=JSON.parse(fs.readFileSync(path.join(ROOT,actualRegistry.ARCHIVE_PLAN),'utf8'));
  const legacyGolden=JSON.parse(fs.readFileSync(path.join(ROOT,actualRegistry.ARCHIVE_GOLDEN),'utf8'));
  const write=(name,raw)=>{const file=path.join(root,name);fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,raw);};
  try{
    for(const name of [relative,'tests/helpers/canvas_shards.js','geometry-web/cdp_floor.js','geometry-web/canvas_shards.js','geometry-web/canvas_registry.js'])write(name,fs.readFileSync(path.join(ROOT,name)));
    write('geometry-web/cdp_test.js',"require('../tests/diagnostics/l6_chrome_startup.cjs');\n");
    write('.github/scripts/canvas_evidence.py','# synthetic fixture\n');write('.github/workflows/integration-tests.yml','name: synthetic fixture\n');
    const current={plan:legacyPlan,golden:legacyGolden,sourceFiles:[],planSha256:actualRegistry.sha(actualRegistry.encode(legacyPlan)),goldenSha256:actualRegistry.sha(actualRegistry.encode(legacyGolden))};
    const atFile=createRequire(helperFile),moduleObject={exports:{}};
    vm.runInNewContext(fs.readFileSync(helperFile,'utf8'),{require:name=>name==='../../geometry-web/canvas_registry.js'?{load:()=>current,sourceClosure:actualRegistry.sourceClosure}:atFile(name),module:moduleObject,exports:moduleObject.exports,__dirname:path.dirname(helperFile),process},{filename:helperFile});
    const load=moduleObject.exports.loadPlan,file=path.join(root,relative),raw=fs.readFileSync(file),stamp=new Date('2000-01-01Z');
    fs.utimesSync(file,stamp,stamp);const before=load(root),status=fs.statSync(file);
    const changed=Buffer.from(raw.toString().replace('const MAX_ATTEMPTS = 2;','const MAX_ATTEMPTS = 1;'));
    assert.notDeepEqual(changed,raw);assert.equal(changed.length,raw.length);
    fs.writeFileSync(file,changed);fs.utimesSync(file,stamp,stamp);
    assert.equal(fs.statSync(file).size,status.size);assert.equal(fs.statSync(file).mtimeMs,status.mtimeMs);
    const after=load(root);assert.notEqual(after.sha256,before.sha256,'L6_CHROME_HELPER_BYTES_INVALIDATE_REAL_PLAN_WITH_SAME_MTIME');
    assert.notEqual(after.sourceHashes[relative],before.sourceHashes[relative]);
    fs.writeFileSync(file,raw);fs.utimesSync(file,stamp,stamp);assert.equal(load(root).sha256,before.sha256);
  }finally{fs.rmSync(root,{recursive:true,force:true});}
});
test('L6_CHROME_HARNESS_KEEPS_RAW_BYTES_AND_ALL_TIMERS',()=>{
  api('L6_CHROME_HARNESS_KEEPS_RAW_BYTES_AND_ALL_TIMERS');
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/cdp_test.js'),'utf8');
  const connect=source.slice(source.indexOf('async function connect()'),source.indexOf('\nfunction send('));
  assert.match(connect,/for \(let i = 0; i < 120; \+\+i\)/);
  assert.match(connect,/await delay\(250\)/);assert.match(connect,/await sleep\(250\)/);
  assert.equal((connect.match(/AbortSignal\.timeout\(3000\)/g)||[]).length,2);
  assert.match(connect,/sectionOrder\.length>0\|\|passN\+failN>0/);
  assert.match(connect,/websocketStarted:Boolean\(ws\)/);
  assert.equal((source.match(/await main\(\);/g)||[]).length,1);
  const fn=source.slice(source.indexOf('function startBrowser('),source.indexOf('\n\nconst delay'));
  const child=fakeChild(314),logs=[],context={PROFILE:'/tmp/l6-profile',fs,path,os,scope:{},CHROME:'test-only',PORT:9222,EXTRA_FLAGS:[],
    spawn:()=>child,_log:value=>logs.push(value),process,chrome:null,browserEndpoint:null,browserStartupOutput:'',fatal:()=>assert.fail('unexpected fatal')};
  const start=vm.runInNewContext('('+fn+')',context);context.chrome=start(7);
  const out=Buffer.from([0,255,10]),err=Buffer.from('DevTools listening on ws://127.0.0.1:9222/devtools/browser/test\n');
  child.stdout.emit('data',out);child.stderr.emit('data',err);child.finish();
  for(const [tag,raw] of [['STDOUT',out],['STDERR',err]]){
    const line=logs.find(value=>value.startsWith('CHROME_STARTUP_'+tag+' '));
    assert.ok(line,'L6_CHROME_HARNESS_KEEPS_RAW_BYTES_AND_ALL_TIMERS');
    const row=JSON.parse(line.slice(line.indexOf(' ')+1));assert.equal(row.attempt,7);assert.equal(row.pid,314);
    assert.deepEqual(Buffer.from(row.rawBase64,'base64'),raw);assert.ok(row.utc&&row.monotonicNs);
  }
  assert.equal(context.browserEndpoint,'ws://127.0.0.1:9222/devtools/browser/test');
  assert.ok(logs.some(value=>value.startsWith('CHROME_STARTUP_CLOSE ')));
});


