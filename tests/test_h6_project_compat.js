'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
const old=require('./h6_legacy_reader.cjs').reader,{fixture}=require('./fixtures/h6_native_project.cjs');
const R=P.Features.Reconstruction,clone=structuredClone;
const manifest=(data,models=[],records=[])=>({projectId:data.projectId,name:'H6 相容',sources:[],faces:[],models,
  ...(records.length?{featureAttachments:{schema:P.Features.SCHEMA,records}}:{})});
const attachment=kind=>P.Features.record(R.KIND,R.edit(R.empty(),{type:'create',kind,name:'資料'}));
function sameEntries(actual,expected,label){
  const a=zip.unzipSync(actual),b=zip.unzipSync(expected);assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort(),label+':MEMBERS');
  for(const k of Object.keys(b))assert.deepEqual(Buffer.from(a[k]),Buffer.from(b[k]),label+':'+k);
}
for(const [kind,format,cap] of [['room-height','geometry-canvas/21','reconstruction-data/1'],['rc-column','geometry-canvas/22','reconstruction-rc-data/1']]){
  test('H6_MATRIX_R13_'+kind+'_VERSION_AND_OLD_READER_REFUSAL',async()=>{
    const bytes=await P.pack('reset\n',manifest({projectId:'h6-r13'},[],[attachment(kind)]),new Map(),zip);
    const opened=await P.unpack(bytes,zip);assert.equal(opened.manifest.format,format,'H6_R13_VERSION:'+kind);
    assert.ok(opened.manifest.requiredCapabilities.includes(cap),'H6_R13_REQUIRED_CAPABILITY:'+kind);
    await assert.rejects(()=>old.unpack(bytes,zip),{message:'專案版本不支援，請使用相容版本開啟。'},'H6_R13_OLD_READER_EXPLICIT_REFUSAL:'+kind);
    sameEntries(await P.pack(opened.scene,opened.manifest,opened.sources,zip),bytes,'H6_R13_OWN_REOPEN_EXACT:'+kind);
  });
}
test('H6_MATRIX_R13_UNUSED_OLD_ARCHIVE_UNCHANGED',async()=>{
  const bytes=await old.pack('reset\n',{projectId:'h6-old',name:'未用補資料',sources:[],faces:[]},new Map(),zip);
  const opened=await P.unpack(bytes,zip);assert.equal(opened.manifest.format,'geometry-canvas/1','H6_R13_UNUSED_NO_UPGRADE');
  assert.equal(opened.manifest.featureAttachments,undefined,'H6_R13_UNUSED_NO_ATTACHMENT');
  sameEntries(await P.pack(opened.scene,opened.manifest,opened.sources,zip),bytes,'H6_R13_UNUSED_OLD_BYTES');
});
test('H6_MATRIX_R09_UNUSED_OLD_MODEL_UNCHANGED',async()=>{
  const d=fixture(),bytes=await old.pack(d.scene,manifest(d,[d.legacy]),new Map(),zip);
  const opened=await P.unpack(bytes,zip);assert.equal(opened.manifest.format,'geometry-canvas/2','H6_R09_UNUSED_NO_UPGRADE');
  assert.deepEqual(opened.manifest.models,[d.legacy],'H6_R09_NO_SILENT_MIGRATION');
  sameEntries(await P.pack(opened.scene,opened.manifest,opened.sources,zip),bytes,'H6_R09_UNUSED_OLD_BYTES');
});
test('H6_MATRIX_R09_FORMAL_VERSION_CAPABILITIES_AND_OLD_REFUSAL',async()=>{
  const d=fixture(),bytes=await P.pack(d.scene,manifest(d,[d.record]),new Map(),zip),opened=await P.unpack(bytes,zip);
  assert.equal(opened.manifest.format,'geometry-canvas/20','H6_S2_VERSION20');
  for(const cap of ['model-carrier-edit/1','source-reassociation/1']){
    assert.ok(opened.manifest.requiredCapabilities.includes(cap),'H6_S2_REQUIRED:'+cap);
    assert.ok(!P.nativeReaderCapabilities([]).includes(cap),'H6_S2_NOT_NATIVE:'+cap);
  }
  await assert.rejects(()=>old.unpack(bytes,zip),{message:'專案需要尚未支援的能力。'},'H6_S2_OLD_READER_EXPLICIT_REFUSAL');
  sameEntries(await P.pack(opened.scene,opened.manifest,opened.sources,zip),bytes,'H6_S2_OWN_REOPEN_EXACT');
});
for(const [kind,format] of [['room-height','geometry-canvas/21'],['rc-column','geometry-canvas/22']]){
  test('H6_MATRIX_S2_AND_R13_'+kind+'_COEXIST',async()=>{
    const d=fixture();let bytes,error;
    try{bytes=await P.pack(d.scene,manifest(d,[d.record],[attachment(kind)]),new Map(),zip);}catch(e){error=e;}
    assert.equal(error,undefined,'H6_S2_R13_COEXIST:'+kind);
    const opened=await P.unpack(bytes,zip);assert.equal(opened.manifest.format,format,'H6_COMBINED_MAX_VERSION');
    assert.deepEqual(opened.manifest.models,[d.record],'H6_COMBINED_CARRIER_HISTORY_EXACT');
    for(const cap of ['model-carrier-edit/1','source-reassociation/1',R.CAPABILITY])assert.ok(opened.manifest.requiredCapabilities.includes(cap),'H6_COMBINED_CAPABILITY:'+cap);
    sameEntries(await P.pack(opened.scene,opened.manifest,opened.sources,zip),bytes,'H6_COMBINED_REOPEN_EXACT');
    const bad=clone(opened.manifest);bad.requiredCapabilities=bad.requiredCapabilities.filter(c=>c!=='model-carrier-edit/1');
    await assert.rejects(()=>P.pack(opened.scene,bad,opened.sources,zip),undefined,'H6_COMBINED_NO_CAPABILITY_REPAIR');
  });
}
test('H6_MATRIX_CAPACITY_KEEPS_CONTAINER_VERSION_AND_OLD_BYTES',async()=>{
  for(const count of [16,17,128]){
    const scene=fs.readFileSync(path.join(__dirname,'fixtures/h6-capacity-'+count+'.scene'),'utf8');
    const m={projectId:'h6-capacity',name:'容量',sources:[],faces:[]};
    const bytes=await P.pack(scene,m,new Map(),zip),opened=await P.unpack(bytes,zip);
    assert.equal(opened.manifest.format,'geometry-canvas/1','H6_CAPACITY_CONTAINER_VERSION:'+count);
    assert.equal(opened.manifest.requiredCapabilities,undefined,'H6_CAPACITY_CONTAINER_NO_NEW_CAPABILITY:'+count);
    assert.equal(opened.scene,scene,'H6_CAPACITY_NATIVE_SCENE_BYTES:'+count);
    if(count===16){const original=await old.pack(scene,m,new Map(),zip);sameEntries(bytes,original,'H6_CAPACITY_OLD_PROJECT_BYTES');}
  }
});
