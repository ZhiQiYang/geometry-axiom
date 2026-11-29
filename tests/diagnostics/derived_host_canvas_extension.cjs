'use strict';
// P2055's authored assertion contract. This is not a Chrome count/cost receipt.
// Only historical judges receive this projection; formal coverage retains P2055.
const assert=require('node:assert/strict');
const SECTION='P2055',COUNT=106;
const clone=value=>JSON.parse(JSON.stringify(value));
function project(golden,plan){
  assert.equal(require('../../geometry-web/derived_host_workflow_test.js').ASSERTIONS.length,COUNT,'R205D_CANVAS_AUTHOR_COUNT');
  assert.equal(golden?.schema,'geometry-cdp-sections/1','R205D_CANVAS_GOLDEN_SCHEMA');
  assert.equal(golden.mode,'full','R205D_CANVAS_GOLDEN_MODE');
  assert.equal(golden.sections[SECTION],COUNT,'R205D_CANVAS_EXACT_COUNT');
  assert.equal(golden.total,Object.values(golden.sections).reduce((a,b)=>a+b,0),'R205D_CANVAS_EXACT_TOTAL');
  assert.equal(plan?.schema,'geometry-cdp-shards/1','R205D_CANVAS_PLAN_SCHEMA');
  assert.equal(plan.shards.length,2,'R205D_CANVAS_TWO_SHARDS');
  assert.deepEqual(plan.shards.map(s=>s.index),[1,2],'R205D_CANVAS_UNIT_IDS');
  assert.deepEqual(plan.shards.map(s=>s.sections.filter(id=>id===SECTION)),[[],[SECTION]],'R205D_CANVAS_EXACT_OWNER');
  const at=plan.shards[1].sections.indexOf(SECTION);
  assert.deepEqual(plan.shards[1].sections.slice(at-1,at+2),['P420',SECTION,'P1161'],'R205D_CANVAS_EXACT_NEIGHBORS');
  const projectedPlan=clone(plan),projectedGolden=clone(golden);
  projectedPlan.shards[1].sections.splice(at,1);
  delete projectedGolden.sections[SECTION];projectedGolden.total-=COUNT;
  return {plan:projectedPlan,golden:projectedGolden};
}
module.exports={SECTION,COUNT,project};
