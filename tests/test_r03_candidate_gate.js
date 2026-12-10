'use strict';
// Real registry, archive, original cost bytes and source closures. Negative
// fixtures alter only this diagnostic's read-only fs view, never disk records.
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {loadCandidateGate}=require(process.env.GEOMETRY_R2054_GATE_HELPER||'./diagnostics/r03_preview_length_candidate_gate.cjs');
const root=path.resolve(__dirname,'..'),registry=require('../geometry-web/canvas_registry.js');
const complete=registry.load(root,{allowCandidates:true});
const only=process.env.GEOMETRY_R2054_GATE_CASE,cases=new Map();
const fragment=id=>'geometry-web/cdp_sections.d/'+id+'.json';
const encode=value=>Buffer.from(JSON.stringify(value,null,2)+'\n');
const reads=['existsSync','lstatSync','realpathSync','readFileSync','readdirSync'];
function rawView(changes){
  const buffers=new Map(Object.entries(changes).map(([file,raw])=>[path.join(root,file),Buffer.from(raw)]));
  const exemplar=path.join(root,'geometry-web/canvas_sections/P2054.js');
  return Object.freeze({
    existsSync:file=>buffers.has(String(file))||fs.existsSync(file),
    lstatSync:file=>buffers.has(String(file))&&!fs.existsSync(file)?fs.lstatSync(exemplar):fs.lstatSync(file),
    realpathSync:file=>buffers.has(String(file))&&!fs.existsSync(file)?String(file):fs.realpathSync(file),
    readFileSync(file,options){
      if(!buffers.has(String(file)))return fs.readFileSync(file,options);
      const raw=Buffer.from(buffers.get(String(file))),encoding=typeof options==='string'?options:options?.encoding;
      return encoding?raw.toString(encoding):raw;
    },
    readdirSync(directory,options){
      assert.equal(options,undefined,'R2054_FIXTURE_ORIGINAL_DIRECTORY_CALL');
      const names=fs.readdirSync(directory);
      for(const file of buffers.keys())if(path.dirname(file)===String(directory)&&!names.includes(path.basename(file)))names.push(path.basename(file));
      return names;
    }
  });
}
// f95d0cbcc adopted P2054 (ci-capture with a cost receipt). The diagnostic
// isolates pending peers only while P2054 is a candidate, so the candidate
// cases below restore P2054's original 1ced3f4ac declaration in their
// read-only view; R2054_OWN_GATE_WITH_PENDING_PEER also pins the adopted path.
const ownFile=fragment('P2054'),ownRow=JSON.parse(fs.readFileSync(path.join(root,ownFile),'utf8'));
const ownCandidate={[ownFile]:encode({...ownRow,assertions:0,provenance:{kind:'candidate'},cost:null})};
const view=changes=>rawView({...ownCandidate,...changes});
function pendingPeer(id='P00000',overrides={}){
  assert.ok(!complete.fragments.some(row=>row.id===id),'R2054_FIXTURE_NEW_PEER');
  const row={schema:'geometry-canvas-section/1',id,assertions:0,unit:2,order:{after:[],before:[]},
    execution:{kind:'module',module:'geometry-web/canvas_sections/'+id+'.js',export:'default'},
    provenance:{kind:'candidate'},cost:null,balance:null,...overrides};
  return {[fragment(id)]:encode(row),[row.execution.module]:Buffer.from("'use strict';module.exports=async()=>{};\n")};
}
const measured=complete.extensions.find(row=>row.assertions>0&&row.cost!==null&&row.provenance.kind==='ci-capture');
assert.ok(measured,'R2054_FIXTURE_REAL_MEASURED_PEER');
cases.set('R2054_OWN_GATE_WITH_PENDING_PEER',()=>{
  for(const id of ['P00000','P99999'])assert.throws(
    ()=>loadCandidateGate(root,{fileSystem:view(pendingPeer(id))}),
    /R386_CANVAS_COST_RECEIPT_REQUIRED: P2054/,'R2054_OWN_GATE_WITH_PENDING_PEER');
  assert.equal(complete.extensions.find(row=>row.id==='P2054')?.provenance.kind,'ci-capture','R2054_OWN_ADOPTED');
  assert.throws(()=>loadCandidateGate(root,{fileSystem:rawView(pendingPeer('P00000'))}),
    /R386_CANVAS_COST_RECEIPT_REQUIRED: P00000$/,'R2054_ADOPTED_OWN_GATE_DOES_NOT_ISOLATE');
});
cases.set('R2054_COUNTED_PEER_WITHOUT_COST',()=>{
  assert.throws(()=>loadCandidateGate(root,{fileSystem:view(pendingPeer('P00000',{assertions:3}))}),
    /R386_CANVAS_COST_RECEIPT_REQUIRED: P00000/,'R2054_COUNTED_PEER_WITHOUT_COST');
});
cases.set('R2054_ADOPTED_PEER_WITHOUT_COST',()=>{
  for(const assertions of [measured.assertions,0]){
    const changed={...structuredClone(measured),assertions,cost:null};
    assert.throws(()=>loadCandidateGate(root,{fileSystem:view({[fragment(changed.id)]:encode(changed)})}),
      new RegExp('R386_CANVAS_COST_RECEIPT_REQUIRED: '+changed.id+'$'),'R2054_ADOPTED_PEER_WITHOUT_COST');
  }
});
cases.set('R2054_PENDING_PEER_SOURCE_STILL_CHECKED',()=>{
  const changes=pendingPeer();changes['geometry-web/canvas_sections/P00000.js']=Buffer.from('module.exports=async()=>Reflect.get({},"x");\n');
  assert.throws(()=>loadCandidateGate(root,{fileSystem:view(changes)}),
    /R386_CANVAS_REFLECTIVE_MODULE_LOADER: geometry-web\/canvas_sections\/P00000.js Reflect/,
    'R2054_PENDING_PEER_SOURCE_STILL_CHECKED');
});
cases.set('R2054_STALE_PEER_STILL_CHECKED',()=>{
  const source=measured.execution.module,raw=fs.readFileSync(path.join(root,source));
  assert.throws(()=>loadCandidateGate(root,{fileSystem:view({[source]:Buffer.concat([raw,Buffer.from('\n// diagnostic stale source\n')])})}),
    /R386_CANVAS_COST_SOURCE/,'R2054_STALE_PEER_STILL_CHECKED');
});
cases.set('R2054_LEGACY_DRIFT_STILL_CHECKED',()=>{
  const id=complete.baseline.ids.at(-1),changed=structuredClone(complete.fragments.find(row=>row.id===id));changed.assertions++;
  assert.throws(()=>loadCandidateGate(root,{fileSystem:view({[fragment(id)]:encode(changed)})}),
    new RegExp('R386_CANVAS_COUNT_DRIFT: '+id+'$'),'R2054_LEGACY_DRIFT_STILL_CHECKED');
});
cases.set('R2054_CANDIDATE_VIEW_IS_READ_ONLY',()=>{
  const files=[...complete.sourceFiles,'geometry-web/canvas_registry.js'];
  const snapshot=()=>files.map(file=>[file,crypto.createHash('sha256').update(fs.readFileSync(path.join(root,file))).digest('hex')]);
  const before=snapshot(),methods=reads.map(name=>fs[name]),registryLoad=registry.load;
  try{loadCandidateGate(root,{fileSystem:view(pendingPeer())});}catch(error){
    assert.equal(error.code,'R386_CANVAS_COST_RECEIPT_REQUIRED','R2054_CANDIDATE_VIEW_IS_READ_ONLY');
  }
  assert.deepEqual(snapshot(),before,'R2054_CANDIDATE_VIEW_IS_READ_ONLY');
  assert.deepEqual(reads.map(name=>fs[name]),methods,'R2054_GLOBAL_FS_UNCHANGED');
  assert.equal(registry.load,registryLoad,'R2054_PRODUCTION_LOADER_UNCHANGED');
  assert.equal(fs.existsSync(path.join(root,'geometry-web/cdp_sections.d/P00000.json')),false,'R2054_NO_FIXTURE_DISK_FRAGMENT');
  assert.equal(fs.existsSync(path.join(root,'geometry-web/canvas_sections/P00000.js')),false,'R2054_NO_FIXTURE_DISK_MODULE');
});
if(only&&!cases.has(only))throw Error('Unknown exact diagnostic: '+only);
for(const [name,body] of cases)if(!only||only===name)test(name,body);
