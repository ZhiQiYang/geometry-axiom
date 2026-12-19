/* H6/S2 uses a real native-produced fixture, not a handwritten receipt. */
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),P=require('../geometry-web/project-store.js');
const zip=require('../geometry-web/vendor/fflate/umd/index.js'),clone=v=>JSON.parse(JSON.stringify(v));
const folder=fs.mkdtempSync(path.join(os.tmpdir(),'h6-s2-node-'));let fixture;
try{const target=path.join(folder,'fixture.json');const child=spawnSync(process.env.PYTHON||'python',['-B',path.join(root,'tests/test_r09b_carrier_store.py'),'--fixture-output',target],{cwd:root,encoding:'utf8',timeout:120000,env:{...process.env,PYTHONDONTWRITEBYTECODE:'1'}});
  assert.equal(child.status,0,'H6_S2_NATIVE_FIXTURE_ENVIRONMENT '+child.stdout+child.stderr);fixture=JSON.parse(fs.readFileSync(target,'utf8'));
}finally{fs.rmSync(folder,{recursive:true,force:true});}
const caps=['model-carrier-edit/1','source-reassociation/1'];
function formal(){const r=clone(fixture.record);assert.equal(r.schema,'geometry-saved-space-model/1','H6_S2_NODE_FORMAL_RECORD_REQUIRED');return r;}
function manifest(models){return {projectId:fixture.projectId,name:'載體保存',sources:[],faces:[],models};}
const pack=r=>P.pack(fixture.scene,manifest([r]),new Map(),zip);
test('H6 S2 existing ProjectStore admits formal records',()=>{const r=formal();assert.equal(P.validateSpaceModel(r),r,'H6_S2_NODE_FORMAL_READER');const inactive=clone(fixture.inactiveRecord);assert.equal(P.validateSpaceModel(inactive),inactive,'H6_S2_NODE_UNKNOWN_READER');});
test('H6 S2 ZIP preserves permanent carriers and complete evidence',async()=>{const r=formal(),o=await P.unpack(await pack(r),zip);assert.equal(o.manifest.format,'geometry-canvas/20','H6_S2_SHARED_FORMAT20');assert.deepEqual(o.manifest.models,[r],'H6_S2_ZIP_EXACT_RECORD');for(const c of caps)assert(o.manifest.requiredCapabilities.includes(c),'H6_S2_ZIP_REQUIRED_CAPS');});
test('H6 S2 roots cannot become a second binding list',()=>{const r=formal();r.sourceIdentity.roots[0].pin.id=3;assert.throws(()=>P.validateSpaceModel(r),undefined,'H6_S2_NODE_ROOT_CORRESPONDENCE');});
test('H6 S2 missing witnesses and unknown fields fail closed',()=>{for(const f of [r=>delete r.carrierHistory[0].sourceScene,r=>r.carrierHistory[0].schema='unknown/1',r=>r.carrierHistory[0].extra=true,r=>r.carrierHistory=[]]){const r=formal();f(r);assert.throws(()=>P.validateSpaceModel(r),undefined,'H6_S2_NODE_WITNESS_CLOSED');}});
test('H6 S2 complete before hash is verified',async()=>{const r=formal();r.carrierHistory[0].before.name+=' 改名';r.carrierHistory[0].after.name=r.carrierHistory[0].before.name;await assert.rejects(()=>P.validateSpaceModelHashes(r),undefined,'H6_S2_NODE_BEFORE_HASH');});
test('H6 S2 explicit format20 cannot repair stripped capabilities',async()=>{const m={...manifest([formal()]),format:'geometry-canvas/20',requiredCapabilities:[]};await assert.rejects(()=>P.pack(fixture.scene,m,new Map(),zip),undefined,'H6_S2_EXPLICIT_MISSING_CAPS');});
test('H6 S2 unchanged legacy open and save stay legacy',async()=>{const r=clone(fixture.legacy),o=await P.unpack(await pack(r),zip);assert.deepEqual(o.manifest.models,[r],'H6_S2_LEGACY_NO_METADATA');assert.equal(o.manifest.format,'geometry-canvas/2','H6_S2_LEGACY_FORMAT');assert(!o.manifest.requiredCapabilities?.some(c=>caps.includes(c)),'H6_S2_LEGACY_NO_NEW_CAPS');});
test('H6 S2 nested scenarios preserve format and capabilities',async()=>{
  const S=require('../geometry-web/scenario-snapshots.js'),leaf=await P.unpack(await pack(formal()),zip);
  const archive=S.create({project:P,featureAttachments:{validate:P.Features.validate,references:P.Features.sourceIds},verifyProject:async data=>{
    const child=spawnSync(process.env.PYTHON||'python',['-B',path.join(root,'geometry-web/scenario_verify.py'),'--bridge',process.env.GEOMETRY_TEST_BRIDGE,'--base',process.env.GEOMETRY_MODEL_BASE],{cwd:root,input:JSON.stringify(data),encoding:'utf8',timeout:90000});
    assert.equal(child.status,0,'H6_S2_NESTED_REAL_NATIVE '+child.stdout+child.stderr);return JSON.parse(child.stdout);
  }});
  await archive.capture(leaf,{scenarioId:'carrier-scenario',label:'完整載體'});
  const m={...manifest([fixture.legacy]),scenarioCatalog:{schema:S.SCHEMA,scenarios:archive.list()}};
  const opened=await P.unpack(await P.pack(fixture.scene,m,new Map(),zip),zip);
  assert.equal(opened.manifest.format,'geometry-canvas/20','H6_S2_NESTED_FORMAT');
  for(const c of caps)assert(opened.manifest.requiredCapabilities.includes(c),'H6_S2_NESTED_CAPS');
});
test('H6 S2 old schema cannot smuggle permanent carrier metadata',()=>{const r=clone(fixture.legacy);r.input.uses[0].carrierId='c:1';assert.throws(()=>P.validateSpaceModel(r),undefined,'H6_S2_LEGACY_SMUGGLING_REFUSED');});
test('H6 S2 current identity and highwater equal final after',()=>{for(const f of [r=>r.id='other',r=>r.carrierIdHighWater++,r=>r.input.uses.reverse()]){const r=formal();f(r);assert.throws(()=>P.validateSpaceModel(r),undefined,'H6_S2_NODE_CURRENT_MATCHES_HISTORY');}const r=formal();r.name='名稱可修改';P.validateSpaceModel(r);});
test('H6 S2 reader capabilities do not forge native capabilities',()=>{formal();for(const c of caps){assert(P.readerCapabilities([]).includes(c),'H6_S2_PROJECT_READER_CAPABILITY');assert(!P.nativeReaderCapabilities([]).includes(c),'H6_S2_NO_FAKE_NATIVE_CAPABILITY');}});
test('H6 S2 overcapacity history is never trimmed',()=>{const r=formal();r.carrierHistory=Array.from({length:65},()=>clone(r.carrierHistory[0]));assert.throws(()=>P.validateSpaceModel(r),undefined,'H6_S2_NODE_HISTORY_CAPACITY');});
