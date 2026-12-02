'use strict';
/* Execute the actual entry promise with controlled callbacks, never Chromium. */
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const FILE=path.resolve(__dirname,'../../geometry-web/cdp_test.js');

async function entry({failure=null}={}){
  const source=fs.readFileSync(FILE,'utf8'),start=source.indexOf('(async()=>{await assertPortAvailable(PORT);');
  assert.ok(start>=0,'INFRA_CDP_ENTRY_SHAPE');
  const end=source.indexOf('})().catch(fatal);',start);
  assert.ok(end>=0,'INFRA_CDP_ENTRY_SHAPE');
  const expression=source.slice(start,end+'})().catch(fatal);'.length).trim().replace(/;$/,'');
  const calls={ports:0,raw:0,guard:0,main:0,finish:[],fatal:[],logs:[]};
  const child={on(){}};
  const context={PORT:9222,scope:{mode:'full'},chrome:null,startupGuard:null,
    assertPortAvailable:async()=>{calls.ports++;},
    startBrowser:()=>{calls.raw++;return child;},
    createStartupGuard:options=>{
      assert.equal(options.launch,context.startBrowser,'INFRA_CDP_STARTUP_LAUNCH_BOUND');
      assert.equal(typeof options.beforeRestart,'function','INFRA_CDP_STARTUP_PORT_BOUND');
      return {start(){calls.guard++;return child;}};
    },
    _log:value=>calls.logs.push(value),
    main:async()=>{calls.main++;if(failure)throw failure;},
    finishSectionDiagnostic:async error=>{calls.finish.push(error);},
    fatal:error=>calls.fatal.push(error)};
  await vm.runInNewContext(expression,context,{filename:FILE});
  return calls;
}

test('INFRA_CDP_STARTUP_GUARD_ENTRY',async()=>{
  const got=await entry();
  assert.equal(got.guard,1,'INFRA_CDP_STARTUP_GUARD_ENTRY');
  assert.equal(got.raw,0,'INFRA_CDP_NO_UNGUARDED_LAUNCH');
  assert.equal(got.ports,1);assert.equal(got.main,1);assert.equal(got.logs.length,1);
});
test('INFRA_CDP_FORMAL_RUN_CANNOT_USE_DIAGNOSTIC_COMPLETION',async()=>{
  const failure=Object.assign(Error('boundary'),{code:'J6_TARGET_BOUNDARY'}),got=await entry({failure});
  assert.deepEqual(got.finish,[]);assert.deepEqual(got.fatal,[failure],'INFRA_CDP_FORMAL_FAILURE_REQUIRED');
});
