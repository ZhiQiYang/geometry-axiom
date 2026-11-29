'use strict';
// Synthetic historical-judge inputs, never measurement or acceptance evidence.
const test=require('node:test'),assert=require('node:assert/strict');
const extension=require('./derived_host_canvas_extension.cjs');
const r16=require('./r16_canvas_extension.cjs'),touch=require('./r433_canvas_touch_extension.cjs');
const r03a=require('./r03a_framing_canvas_extension.cjs'),tail=require('./train3_canvas_tail.cjs');
const clone=value=>JSON.parse(JSON.stringify(value));
function fixture(){
  const sections={P1:1,P205:25,P2052:r03a.COUNT,P353:1,P420:124,P2055:106,P1161:510,P1162:504,P1231:1,P359:1};
  return {golden:{schema:'geometry-cdp-sections/1',mode:'full',total:Object.values(sections).reduce((a,b)=>a+b,0),sections},
    plan:{schema:'geometry-cdp-shards/1',shards:[{index:1,sections:['P1']},{index:2,sections:['P205','P2052','P353','P420','P2055','P1161','P1162','P1231','P359']}],
      boundaries:[{after:'P1',localStorage:['kept']}],authoredFixture:true}};
}
function historical(value){
  const a=r16.beforeTouch(value.golden,value.plan),b=touch.project(a.golden,a.plan);
  r03a.projectGolden(b.golden);tail.checkPlan(r03a.projectPlan(b.plan));
}
test('R205D_CANVAS_HISTORICAL_TAIL_REALLY_REJECTS_UNPROJECTED_SECTION',()=>{
  assert.throws(()=>historical(fixture()),/TRAIN3_CANVAS_TAIL/);
});
test('R205D_CANVAS_EXACT_PROJECTION_PRESERVES_EVERY_OLD_VALUE',()=>{
  const input=fixture(),before=clone(input),got=extension.project(input.golden,input.plan);
  const expected=clone(input);expected.plan.shards[1].sections.splice(4,1);
  delete expected.golden.sections.P2055;expected.golden.total-=106;
  assert.deepEqual(got,expected);assert.deepEqual(input,before);historical(got);
});
test('R205D_CANVAS_WRONG_COUNT_IS_REJECTED',()=>{
  for(const count of [0,105,107]){const f=fixture();f.golden.total+=count-106;f.golden.sections.P2055=count;
    assert.throws(()=>extension.project(f.golden,f.plan),/R205D_CANVAS_EXACT_COUNT/);}
});
test('R205D_CANVAS_MISSING_DUPLICATE_OR_WRONG_OWNER_IS_REJECTED',()=>{
  for(const mode of ['missing','duplicate','wrong']){const f=fixture();
    if(mode!=='duplicate')f.plan.shards[1].sections.splice(4,1);
    if(mode!=='missing')f.plan.shards[0].sections.push('P2055');
    assert.throws(()=>extension.project(f.golden,f.plan),/R205D_CANVAS_EXACT_OWNER/);}
  const wrongId=fixture();wrongId.plan.shards[1].index=3;
  assert.throws(()=>extension.project(wrongId.golden,wrongId.plan),/R205D_CANVAS_UNIT_IDS/);
});
test('R205D_CANVAS_WRONG_NEIGHBORS_ARE_REJECTED',()=>{
  const f=fixture();f.plan.shards[1].sections.splice(4,1);f.plan.shards[1].sections.splice(5,0,'P2055');
  assert.throws(()=>extension.project(f.golden,f.plan),/R205D_CANVAS_EXACT_NEIGHBORS/);
});
test('R205D_CANVAS_TOTAL_DRIFT_IS_REJECTED',()=>{
  const f=fixture();f.golden.total++;
  assert.throws(()=>extension.project(f.golden,f.plan),/R205D_CANVAS_EXACT_TOTAL/);
});
