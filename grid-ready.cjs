// Independent smoke checks. Run from the checkout root in the Linux CI runner:
// node --test ../audit/grid-ready.cjs
// This executes the entire shipped workspace script without source substitution.
// The DOM, project key and native read are doubles. This is not browser evidence.
'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const assert = require('node:assert/strict');
const filename = 'geometry-web/grid-system-workspace.js';
const source = fs.readFileSync(filename, 'utf8');
const tick = () => new Promise(resolve => setImmediate(resolve));
const command = id => 'grid-query binding '+id+' rect 0 0 2400 2400 mode sample limit 16';
const success = {ok:true, axes:{u:{lines:[{segments:[{a:[400,0], b:[400,2400]}]}]}}};
const refused = {ok:false, transport:true, sent:false, error:'場景尚未讀取完成'};
function node(tag) {
  return {tag, children:[], attrs:{},
    append(child){this.children.push(child);},
    setAttribute(key,value){this.attrs[key]=String(value);},
    addEventListener(){}};
}
const descendants = n => [n, ...n.children.flatMap(descendants)];
const lines = root => descendants(root).find(n=>n.attrs.class==='grid-binding-lines').children.filter(n=>n.tag==='line').length;
function harness(phase, reply = ()=>success) {
  const calls = [], state = {phase}, owner = {id:'grid-ready'};
  const fixture = {
    document:{body:node('body'), createElement:node, createElementNS:(ns,tag)=>node(tag)},
    window:{addEventListener(){}}, OC_W:280, OC_H:200, ocSeq:12,
    ReferenceWorkspace:{context:()=>owner, escape:String},
    GeometryProject:{Features:{gridSourceKey:s=>s.id}},
    oc:{gridBindings:[], gridSystems:[{id:31,name:'W2'}], bmap:{1:[{
      verts:[[0,0],[2400,0],[2400,2400],[0,2400]],
      vertices:[{index:0,key:1,uv:[0,0]}]}]}},
    apiRequest:async cmd=>{
      calls.push(cmd);
      if (state.phase && state.phase!=='ready') return refused;
      return reply(cmd);
    }
  };
  if (phase !== undefined) fixture.connection=state;
  vm.runInNewContext(source,fixture,{filename});
  const draw = (id=32)=>fixture.window.InfiniteGridWorkspace.cardBinding({
    id,system:31,boundary:1,vertexKey:1,cx:1,cy:1,cell:[0,0],applications:[],
    anchor:[{num:0,den:1},{num:0,den:1}]
  });
  return {draw,state,calls,fixture};
}
test('No request before ready. The same ocSeq samples once after recovery and keeps valid lines.',async()=>{
  const {state,calls,draw}=harness('loading');
  const initial=draw(); await tick();
  assert.deepEqual(calls,[],'GRID_SAMPLE_DURING_LOADING');
  assert.equal(lines(initial),0);
  assert.ok(descendants(initial).some(n=>n.tag==='path'));
  assert.ok(descendants(initial).some(n=>n.attrs['data-binding-vertex-key']==='1'));
  state.phase='error'; draw(); await tick(); assert.deepEqual(calls,[]);
  state.phase='ready'; const one=draw(), two=draw(); await tick();
  assert.deepEqual(calls,[command(32)]); assert.equal(lines(one),1); assert.equal(lines(two),1);
  state.phase='loading'; const cached=draw(); await tick();
  assert.equal(lines(cached),1); assert.deepEqual(calls,[command(32)]);
});
test('A queued query that loses readiness is neither sent nor retained as a completed sample.',async()=>{
  let unblock;
  const pending=new Promise(resolve=>{unblock=resolve;});
  const {state,calls,draw}=harness('ready',cmd=>cmd===command(32)?pending:success);
  draw(32); const queued=draw(33); await tick(); assert.deepEqual(calls,[command(32)]);
  state.phase='loading'; unblock(success); await tick();
  assert.deepEqual(calls,[command(32)],'GRID_SAMPLE_AFTER_DISCONNECT'); assert.equal(lines(queued),0);
  state.phase='ready'; const next=draw(33); await tick();
  assert.deepEqual(calls,[command(32),command(33)]); assert.equal(lines(next),1);
});
test('A transport refusal cannot poison a subsequent redraw of the same card.',async()=>{
  let count=0;
  const {calls,draw}=harness('ready',()=>++count===1?refused:success);
  const failed=draw(); await tick(); assert.equal(lines(failed),0);
  const recovered=draw(); await tick(); assert.equal(lines(recovered),1);
  assert.deepEqual(calls,[command(32),command(32)]);
});
test('Isolated workspace harnesses without a connection object can still sample.',async()=>{
  const {calls,draw}=harness(undefined); const card=draw(); await tick();
  assert.deepEqual(calls,[command(32)]); assert.equal(lines(card),1);
});
test('A changed ocSeq still suppresses an obsolete response.',async()=>{
  let unblock;
  const pending=new Promise(resolve=>{unblock=resolve;});
  const {calls,draw,fixture}=harness('ready',()=>pending);
  const stale=draw(); await tick(); fixture.ocSeq++; unblock(success); await tick();
  assert.equal(lines(stale),0); const current=draw(); await tick();
  assert.equal(lines(current),1); assert.deepEqual(calls,[command(32),command(32)]);
});
