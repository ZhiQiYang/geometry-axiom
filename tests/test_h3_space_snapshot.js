'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {spawnSync}=require('node:child_process');
const path=require('node:path');
const P=require('../geometry-web/project-store.js');
const ROOT=path.resolve(__dirname,'..');
// One immutable native producer result per process. Each adversary gets a new
// deep copy; the validator runs again after every change to that content.
let native;
function fixture(){
  if(!native)native=spawnSync('python3',['-B','tests/diagnostics/h3_snapshot_input.py'],
    {cwd:ROOT,encoding:'utf8',timeout:60000,maxBuffer:8*1024*1024});
  assert.equal(native.status,0,'H3_SNAPSHOT_NATIVE_INPUT: '+native.stderr);
  return JSON.parse(native.stdout);
}
function valid(){const d=fixture();assert.doesNotThrow(()=>P.validateSpaceModel(d.record),'H3_SNAPSHOT_TRUE_NATIVE_HOST_ACCEPTED');return d.record;}
function changeHex(scene,kind,edit){
  return scene.replace(new RegExp('(^'+kind+' (\\d+) definition-hex )([0-9a-f]+)$','m'),(_,prefix,id,hex)=>{
    const value=JSON.parse(Buffer.from(hex,'hex').toString('utf8'));edit(value);
    return prefix+Buffer.from(JSON.stringify(value)).toString('hex');
  });
}
test('H3_SNAPSHOT_NATIVE_DERIVED_PROVENANCE_SURVIVES_STORAGE',()=>{
  const r=valid();
  assert.equal(r.input.placement_id,8,'H3_SNAPSHOT_SOURCE_PLACEMENT');
  assert.equal(r.result.summary.timber_count,3,'H3_SNAPSHOT_THREE_REAL_MEMBERS');
  for(const mesh of r.result.timbers.derived.objects)for(const refs of mesh.face_sources)for(const ref of refs){
    assert.equal(ref.placement_id,10,'H3_SNAPSHOT_ACTUAL_HOST_NOT_SOURCE');
    assert.equal(ref.boundary_id,null,'H3_SNAPSHOT_DERIVED_HOST_HAS_NO_FAKE_BOUNDARY');
  }
});
test('H3_SNAPSHOT_CHANGED_FACE_HOST_IS_REJECTED_WITHOUT_CACHE',()=>{
  const r=valid();r.result.timbers.derived.objects[0].face_sources[0][0].placement_id=8;
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|放置面/,'H3_SNAPSHOT_FORGED_FACE_HOST_REJECTED');
});
test('H3_SNAPSHOT_CHANGED_NATIVE_BOUNDARY_IS_REJECTED',()=>{
  const r=valid();r.result.timbers.derived.objects[0].face_sources[0][0].boundary_id=8;
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|放置面/,'H3_SNAPSHOT_FAKE_DERIVED_BOUNDARY_REJECTED');
});
test('H3_SNAPSHOT_MISSING_FILL_CHAIN_IS_REJECTED',()=>{
  const r=valid();r.input.base_scene=r.input.base_scene.replace(/^panel-fill .*\n/m,'');
  assert.throws(()=>P.validateSpaceModel(r),/來源|鋪排|宿主/,'H3_SNAPSHOT_MISSING_FILL_REJECTED');
});
test('H3_SNAPSHOT_UNRELATED_FINISH_BOUNDARY_IS_REJECTED',()=>{
  const r=valid();for(const target of [r.input,r.result.timbers.definitions])
    target.base_scene=target.base_scene.replace('finish-surface 1 on boundary 8','finish-surface 1 on boundary 7');
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|邊界/,'H3_SNAPSHOT_UNRELATED_SOURCE_REJECTED');
});
test('H3_SNAPSHOT_CHANGED_DERIVED_FILL_ID_INVALIDATES_SCOPE',()=>{
  const r=valid();for(const target of [r.input,r.result.timbers.definitions])
    target.base_scene=changeHex(target.base_scene,'derived-placement',v=>{v.fillId=999;});
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|鋪排/,'H3_SNAPSHOT_CHANGED_FILL_ID_REJECTED');
});
test('H3_SNAPSHOT_CHANGED_PLACEMENT_DOES_NOT_REUSE_VALIDATION',()=>{
  const r=valid();r.result.timbers.definitions.base_scene=r.result.timbers.definitions.base_scene.replace('place 1 on 10','place 1 on 8');
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|放置面/,'H3_SNAPSHOT_CHANGED_PLACE_REJECTED');
});
test('H3_SNAPSHOT_LEGACY_PRODUCER_CANNOT_CLAIM_DERIVED_HOST',()=>{
  const r=valid();r.result.timbers.manifest.generator.name='geometry-axiom';
  assert.throws(()=>P.validateSpaceModel(r),/來源|宿主|產製/,'H3_SNAPSHOT_LEGACY_RELABEL_REJECTED');
});
test('H3_SNAPSHOT_NATIVE_EQUIVALENT_SOURCE_SURVIVES_STORAGE',()=>{
  const d=fixture();
  assert.deepEqual(d.equivalentRecords.map(item=>item.name),
    ['leading-zero-timber-id','repeated-timber-definition'],'H3_SNAPSHOT_EQUIVALENT_CASES');
  for(const {name,record} of d.equivalentRecords){
    assert.notEqual(record.input.base_scene,d.record.input.base_scene,'H3_SNAPSHOT_SOURCE_CHANGED: '+name);
    assert.deepEqual(record.result,d.record.result,'H3_SNAPSHOT_NATIVE_EQUIVALENT_RESULT: '+name);
    assert.doesNotThrow(()=>P.validateSpaceModel(record),'H3_SNAPSHOT_NATIVE_EQUIVALENT_SOURCE_ACCEPTED: '+name);
  }
});
