'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const P=require('../geometry-web/project-store.js'),S=require('../geometry-web/scenario-snapshots.js');
const zip=require('../geometry-web/vendor/fflate/umd/index.js');
const {fixture:workspace}=require('./fixtures/reference_workspace_vm.cjs');
const {fixture,nativeReply}=require('./fixtures/h6_native_project.cjs');
const STOP='H6_STOP_BEFORE_NATIVE_UPLOAD',caps=['model-carrier-edit/1','source-reassociation/1'];
const recordProject=(d,record=d.record)=>({projectId:d.projectId,name:'H6 冷開',sources:[],faces:[],models:[record]});
function integration(env){
  Object.assign(env,{GeometryProject:P,GeometryScenarioSnapshots:S,fflate:zip,structuredClone,TextEncoder,AbortSignal});
  vm.runInNewContext(fs.readFileSync(require.resolve('../geometry-web/scenario-integration.js'),'utf8'),env);
  env.ScenarioIntegration=env.window.ScenarioIntegration;return env.ScenarioIntegration;
}
async function archive(record){const d=fixture();return P.unpack(await P.pack(d.scene,recordProject(d,record||d.record),new Map(),zip),zip);}
test('H6_COLD_PROJECT_CAPABILITIES_REACH_FULL_NATIVE_REPLAY',async()=>{
  const data=await archive(),requests=[],env={window:{addEventListener(){}},fetch:async(route,request)=>{
    const sent=JSON.parse(request.body);requests.push(sent);const reply=nativeReply(route,sent);
    return {ok:true,status:200,json:async()=>reply};}};
  let receipt,error;try{receipt=await integration(env).verifyProject(data);}catch(e){error=e;}
  assert.equal(error,undefined,'H6_S2_PROJECT_CAPABILITY_REACHES_NATIVE_REPLAY');
  assert.equal(requests.length,1,'H6_S2_ONE_COMPLETE_PROJECT_REQUEST');
  for(const cap of caps){assert.ok(requests[0].manifest.requiredCapabilities.includes(cap),'H6_S2_CAPABILITY_NOT_STRIPPED:'+cap);assert.ok(!receipt.capabilities.includes(cap),'H6_S2_NOT_NATIVE_ADVERTISEMENT:'+cap);}
  assert.deepEqual(requests[0].manifest.models,data.manifest.models,'H6_S2_WITNESS_NOT_PROJECTED_AWAY');
});
async function openUntilUpload(record){
  const data=await archive(record),bytes=await P.pack(data.scene,data.manifest,data.sources,zip);
  const f=await workspace();f.env.window.confirm=()=>true;const calls=[];
  f.env.fetch=async(route,request)=>{
    calls.push({route,data:route.startsWith('/model/')||route==='/scenarios/verify-native'?JSON.parse(request.body):null});
    if(route==='/upload/prepare')throw new Error(STOP);
    assert.ok(['/model/verify','/model/space-replay','/scenarios/verify-native'].includes(route),'H6_COLD_UNEXPECTED_ROUTE:'+route);
    const reply=nativeReply(route,JSON.parse(request.body));return {ok:true,status:200,json:async()=>reply};
  };
  integration(f.env);const before=JSON.stringify(f.w.history.snapshot());let error;
  try{await f.w.importBytes(bytes,'H6 冷開.gcanvas');}catch(e){error=e;}
  return {f,calls,error,before,after:JSON.stringify(f.w.history.snapshot())};
}
test('H6_COLD_VALID_RECORD_REPLAYS_BEFORE_UPLOAD_WITH_LEGACY_GEOMETRY_INPUT',async()=>{
  const result=await openUntilUpload();
  assert.equal(result.error?.message,STOP,'H6_S2_VALID_COLD_OPEN_REACHES_UPLOAD');
  const full=result.calls.findIndex(c=>c.route==='/scenarios/verify-native'),upload=result.calls.findIndex(c=>c.route==='/upload/prepare');
  assert.ok(full>=0&&full<upload,'H6_S2_FULL_HISTORY_BEFORE_UPLOAD');
  const replay=result.calls.find(c=>c.route==='/model/space-replay');assert.ok(replay,'H6_S2_EXISTING_MODEL_REPLAY_RETAINED');
  assert.ok(replay.data.input.uses.every(row=>!Object.hasOwn(row,'carrierId')),'H6_S2_GEOMETRY_ONLY_INPUT_PROJECTION');
  assert.equal(result.after,result.before,'H6_S2_PRECOMMIT_HISTORY_UNCHANGED');
});
test('H6_COLD_FORGED_OLD_FACT_REFUSES_BEFORE_ANY_NATIVE_UPLOAD',async()=>{
  const record=fixture().record;record.carrierHistory[0].comparison[0].status='continuous';
  const result=await openUntilUpload(record);
  assert.ok(result.calls.some(c=>c.route==='/scenarios/verify-native'),'H6_S2_FORGERY_REACHED_FULL_WITNESS_CHECK');
  assert.ok(result.error&&result.error.message!==STOP,'H6_S2_FORGERY_EXPLICIT_REFUSAL');
  assert.equal(result.calls.filter(c=>c.route.startsWith('/upload')).length,0,'H6_S2_FORGERY_ZERO_UPLOAD');
  assert.equal(result.after,result.before,'H6_S2_FORGERY_ZERO_HISTORY');
});
