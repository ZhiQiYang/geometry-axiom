/* R03 derived host: observed P2055 count/cost enters only through the existing
 * official artifact importer. No count, timing or legacy byte is synthesized.
 * --stage creates an unaccepted candidate; --import-cost ID ORIGINAL.zip is
 * run by grokbot/local Claude after Canvas section measurement succeeds. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const R=require('./canvas_registry.js'),ROOT=path.resolve(__dirname,'..'),ID='P2055';
const LEGACY=['geometry-web/canvas-registry/legacy.canvas_shards.json','geometry-web/canvas-registry/legacy.cdp_sections.golden.json'];
function projectGolden(golden){const sections={...golden.sections},own=sections[ID]||0;delete sections[ID];return {...golden,total:golden.total-own,sections};}
function main(args=process.argv.slice(2)){
  assert.ok(args.length===1&&args[0]==='--stage'||args.length===3&&args[0]==='--import-cost','Use --stage or --import-cost ARTIFACT_ID ORIGINAL.zip');
  const frozen=new Map(LEGACY.map(file=>[file,fs.readFileSync(path.join(ROOT,file))]));
  const before=R.load(ROOT,{allowCandidates:true}),oldGolden=projectGolden(before.golden),oldOrders=before.plan.shards.map(unit=>unit.sections.filter(id=>id!==ID));
  const identity=R.driverIdentity(ROOT,ID);let result;
  if(args[0]==='--stage'){
    const existing=before.drivers.find(row=>row.id===ID);
    result=existing?{id:ID,alreadyStaged:true,acceptance:false}:R.stageDriver(ROOT,ID);
  }else result=R.importCost(ROOT,{id:ID,artifactId:args[1],artifactFile:path.resolve(args[2])});
  for(const [file,bytes] of frozen)assert.equal(fs.readFileSync(path.join(ROOT,file)).equals(bytes),true,'R03_DERIVED_LEGACY_BYTES '+file);
  const after=R.load(ROOT,{allowCandidates:true});
  assert.deepEqual(projectGolden(after.golden),oldGolden,'R03_DERIVED_LEGACY_COUNTS');
  assert.deepEqual(after.plan.shards.map(unit=>unit.sections.filter(id=>id!==ID)),oldOrders,'R03_DERIVED_LEGACY_ORDER');
  assert.deepEqual(R.driverIdentity(ROOT,ID),identity,'R03_DERIVED_SOURCE_STABLE');
  const section=after.drivers.find(row=>row.id===ID);
  console.log(JSON.stringify({schema:'derived-host-golden-adoption/1',result,driverSha256:identity.sha256,section,
    acceptance:false,next:args[0]==='--stage'?'Canvas section measurement: P2055; obtain official original ZIP, then --import-cost ID ORIGINAL.zip':'Run current merged canvas shards 1/2 and 2/2 plus complete coverage; import is not acceptance.'},null,2));
}
if(require.main===module)try{main();}catch(error){console.error(error.stack);process.exitCode=1;}
module.exports={projectGolden};
