'use strict';
// Read-only capacity analysis. Never write a unit receipt or grant a position.
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const root=process.cwd(),registry=path.resolve('geometry-web/canvas_registry.js'),R=require(registry);
const source=fs.readFileSync(registry,'utf8'),settings={};
const mod=require('node:module').createRequire(registry);
// Access the internal decoder on a separate in-memory copy. The real registry,
// original ZIPs and source pins are only read. No import or authorization step.
const {unitCapture,zipEntries}=new Function('require','module','__dirname',source+'\nreturn {unitCapture,zipEntries};')(mod,settings,path.dirname(registry));
const prior=require('./main-canvas-source-48471740858.json');
const artifacts=require('./main-canvas-artifacts-48471740858.json');
assert.equal(prior.status,'completed');assert.equal(prior.conclusion,'success');
assert.equal(prior.path,'.github/workflows/integration-tests.yml');
const current=R.load(root),units={};
for(const n of [1,2]){
  const artifact=artifacts.find(x=>x.name==='canvas-shard-'+n);
  const zip=path.join(__dirname,'prev-main-'+artifact.id+'.zip');
  assert.equal(artifact.digest,'sha256:'+R.sha(fs.readFileSync(zip)));
  assert.equal(artifact.workflow_run.id,prior.id);assert.equal(artifact.workflow_run.head_sha,prior.head_sha);
  const entries=zipEntries(zip,['manifest.json','plan.json','stdout.log','stderr.log','runtime.stdout','runtime.stderr']);
  const unit=unitCapture(entries,n,current.baseline);
  assert.equal(unit.headSha,prior.head_sha);assert.equal(unit.runId,String(prior.id));assert.equal(unit.attempt,String(prior.run_attempt));
  units[n]=unit;
}
const times=rows=>Object.fromEntries(rows.map(x=>[x.id,current.costs[x.id].milliseconds]));
const costs=times(current.extensions),drivers=times(current.drivers);
const original=R.solvePlacement(current.extensions,current.costs,units,Object.fromEntries(current.extensions.map(x=>[x.id,[2]])));
assert.deepEqual(original.assignment,current.assignment);
const scenarios=[];
// Hypotheses only. No choices in this loop can reach a real planner input file.
const ranked=Object.keys(costs).sort((a,b)=>costs[b]-costs[a]||a.localeCompare(b));
for(const count of [0,1,2,3,4,ranked.length]){
  const allowed=Object.fromEntries(ranked.map((x,i)=>[x,i<count?[1,2]:[2]]));
  const solved=R.solvePlacement(current.extensions,current.costs,units,allowed);
  const move=ranked.filter(x=>solved.assignment[x]===1);
  scenarios.push({hypotheticalMovable:count,firstSlot:move,algorithm:solved.algorithm,milliseconds:solved.milliseconds,
     fitsOriginalTimeout:solved.fitsOriginalTimeout});
}
const report={classification:'cost sensitivity only',acceptance:false,imported:false,units,drivers,costs,scenarios,
  exclusions:'The solver uses only original blocks and independent modules. Driver costs are separate. No current time guarantee, browser result, or slot proof.'};
console.log('READ_ONLY_CAPACITY '+JSON.stringify(report));
fs.writeFileSync(path.join(process.env.RUNNER_TEMP,'cost-sensitivity.json'),JSON.stringify(report,null,2));
