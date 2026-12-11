'use strict';
// Only process transport and DOM are seams. All fixture geometry, saved-history
// replay and model packages are produced/checked by the actual native programs.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawnSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..'),cache=new Map();
let current;
function fixture(){
  if(current)return structuredClone(current);
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'h6-project-'));
  try{
    const target=path.join(dir,'fixture.json');
    const run=spawnSync(process.env.PYTHON||'python3',['-B','tests/test_r09b_carrier_store.py','--fixture-output',target],{cwd:ROOT,env:process.env,encoding:'utf8',timeout:120000});
    assert.equal(run.status,0,'H6_FIXTURE_NATIVE_ENVIRONMENT '+run.stdout+run.stderr+(run.error?.message||''));
    current=JSON.parse(fs.readFileSync(target,'utf8'));return structuredClone(current);
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
}
function nativeReply(route,data){
  const key=route+'\n'+JSON.stringify(data);if(cache.has(key))return structuredClone(cache.get(key));
  assert.ok(process.env.GEOMETRY_MODEL_BASE&&process.env.GEOMETRY_TEST_BRIDGE,'H6_NATIVE_BINARIES_REQUIRED');
  const script=[
    'import sys,os,json',
    'sys.path[:0]=["geometry-web","geometry-core"]',
    'import space_modeling,scenario_verify',
    'from modeling import ModelError,verify_package',
    'request=json.load(sys.stdin)',
    'native={"base_executable":os.environ["GEOMETRY_MODEL_BASE"],"bridge_executable":os.environ["GEOMETRY_TEST_BRIDGE"]}',
    'try:',
    '    route,data=request["route"],request["data"]',
    '    if route=="/scenarios/verify-native": result=scenario_verify.verify_project(data,**native)',
    '    elif route=="/model/verify": result=verify_package(data,base_executable=native["base_executable"])',
    '    elif route=="/model/space-replay": result=space_modeling.replay_stored(data["input"],data["result"],base_executable=native["base_executable"])',
    '    else: raise AssertionError("H6_UNEXPECTED_NATIVE_ROUTE")',
    'except ModelError as error: result={"ok":False,"message":error.message,"code":error.code,"status":error.status}',
    'print(json.dumps(result,ensure_ascii=False))'
  ].join('\n');
  const run=spawnSync(process.env.PYTHON||'python3',['-B','-c',script],{cwd:ROOT,env:process.env,input:JSON.stringify({route,data}),encoding:'utf8',timeout:60000,maxBuffer:16*1024*1024});
  assert.equal(run.status,0,'H6_NATIVE_REPLAY_ENVIRONMENT '+run.stdout+run.stderr+(run.error?.message||''));
  const reply=JSON.parse(run.stdout);cache.set(key,reply);return structuredClone(reply);
}
module.exports={fixture,nativeReply};
