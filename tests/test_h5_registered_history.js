'use strict';
// Author-local structure checks. Candidate counts are synthetic diagnostic
// values, never measurements, and the formal registry still refuses them.
const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path');
const registry=require('../geometry-web/canvas_registry.js');
const r16=require('./diagnostics/r16_canvas_extension.cjs');
const root=path.resolve(__dirname,'..');
const loaded=registry.load(root,{allowCandidates:true});
function input(){return structuredClone({baseline:loaded.baseline,golden:loaded.golden,
  plan:loaded.plan,extensions:loaded.extensions,drivers:loaded.drivers,assignment:loaded.assignment,
  countAmendments:loaded.countAmendments});}
function withPeer(count){
  const c=input(),row=structuredClone(c.extensions.find(r=>r.id==='P1231'));
  row.id='P99991';row.assertions=count;row.order={after:[],before:[]};
  c.extensions.push(row);c.golden.sections[row.id]=count;c.golden.total+=count;
  c.plan.shards[1].sections.splice(-1,0,row.id);c.assignment[row.id]=2;
  return c;
}
test('H5_HISTORY_FUTURE_FRAGMENT preserves independent frozen scope for zero and measured peers',()=>{
  for(const count of [0,7]){
    const c=withPeer(count),before=JSON.stringify(c),view=r16.registeredBeforeTouch(c);
    const keep=new Set([...c.baseline.ids,'P1162','P2052']);
    const sections=Object.fromEntries(Object.entries(c.golden.sections).filter(([id])=>keep.has(id)));
    // Historical scope also applies the reviewed R550 P420 count amendment (#579).
    assert.deepEqual(view.golden,registry.projectHistoricalCounts(c,{...c.golden,sections,total:Object.values(sections).reduce((a,b)=>a+b,0)}),'H5_HISTORY_EXACT_COUNTS');
    assert.deepEqual(view.plan.shards,c.plan.shards.map(s=>({...s,sections:s.sections.filter(id=>keep.has(id))})),'H5_HISTORY_EXACT_ORDER');
    assert.deepEqual(view.plan.boundaries,c.baseline.plan.boundaries,'H5_HISTORY_HANDOFF');
    assert.equal(JSON.stringify(c),before,'H5_HISTORY_INPUT_UNCHANGED');
  }
});
test('H5_HISTORY_OLD_REDS rejects count drift, duplicate owner, unknown rows and missing rows before projection',()=>{
  for(const [name,change,marker] of [
    ['peer-count',c=>{c.golden.sections.P99991--;c.golden.total--;},/R16_REGISTERED_COUNT/],
    ['duplicate-owner',c=>c.plan.shards[0].sections.push('P99991'),/R16_REGISTRY_EXACT_PARTITION/],
    ['unknown',c=>{c.golden.sections.P99990=1;c.golden.total++;},/R16_REGISTRY_EXACT_UNION/],
    ['missing',c=>{delete c.golden.sections.P99991;c.golden.total-=7;},/R16_REGISTRY_EXACT_UNION/],
    ['total',c=>c.golden.total++,/R16_REGISTRY_EXACT_TOTAL/]
  ]){const c=withPeer(7);change(c);assert.throws(()=>r16.registeredBeforeTouch(c),marker,'H5_HISTORY_OLD_RED_'+name);}
});
test('H5_HISTORY_LEGACY_COUNT rejects consistent-sum changes to frozen baseline counts',()=>{
  const c=withPeer(7);c.golden.sections.P88++;c.golden.total++;
  assert.throws(()=>r16.registeredBeforeTouch(c),/H5_HISTORY_LEGACY_COUNT:P88/,'H5_HISTORY_LEGACY_COUNT_GUARD');
});
test('H5_HISTORY_DISCARDED_OWNER rejects a future module moved to the wrong shard',()=>{
  const c=withPeer(7);c.plan.shards[1].sections.splice(c.plan.shards[1].sections.indexOf('P99991'),1);
  c.plan.shards[0].sections.push('P99991');c.plan.boundaries[0].after='P99991';
  assert.throws(()=>r16.registeredBeforeTouch(c),/H5_HISTORY_REGISTERED_OWNER:P99991/,'H5_HISTORY_DISCARDED_OWNER_GUARD');
});
test('H5_HISTORY_DISCARDED_SLOT rejects a future module inserted inside the legacy program',()=>{
  const c=withPeer(7),s=c.plan.shards[1].sections;s.splice(s.indexOf('P99991'),1);s.splice(2,0,'P99991');
  assert.throws(()=>r16.registeredBeforeTouch(c),/H5_HISTORY_REGISTERED_SLOT:P99991/,'H5_HISTORY_DISCARDED_SLOT_GUARD');
});
test('H5_HISTORY_HANDOFF rejects changed storage and a fabricated handoff tail',()=>{
  for(const change of [c=>c.plan.boundaries[0].localStorage.extra={kind:'exact',value:'changed'},c=>c.plan.boundaries[0].after='P99991']){
    const c=withPeer(7);change(c);
    assert.throws(()=>r16.registeredBeforeTouch(c),/H5_HISTORY_HANDOFF/,'H5_HISTORY_HANDOFF_GUARD');
  }
});
test('H5_HISTORY_LEGACY_ORDER rejects a swap even though union and ownership still match',()=>{
  const c=withPeer(7),s=c.plan.shards[0].sections;[s[0],s[1]]=[s[1],s[0]];
  assert.throws(()=>r16.registeredBeforeTouch(c),/H5_HISTORY_LEGACY_ORDER/,'H5_HISTORY_LEGACY_ORDER_GUARD');
});
