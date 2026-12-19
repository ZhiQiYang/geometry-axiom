'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const H3 = require('../geometry-web/h3_space_flow_test.js');
const W = require('./diagnostics/h3_walk_flow.cjs');
const source = fs.readFileSync(path.join(__dirname, 'fixtures/h3_stage1_walk_flow.js'), 'utf8');
const clone = value => JSON.parse(JSON.stringify(value));
function fullAssertions(text) {
  const acorn={},parser=process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'];
  vm.runInNewContext(parser,{exports:acorn,module:{exports:acorn}});
  const calls=[];
  function visit(node){
    if(!node||typeof node!=='object')return;
    if(node.type==='CallExpression'&&node.callee?.type==='Identifier'&&node.callee.name==='ok'&&typeof node.arguments[0]?.value==='string')
      calls.push({id:node.arguments[0].value,call:text.slice(node.start,node.end)});
    for(const value of Object.values(node))if(Array.isArray(value))value.forEach(visit);else if(value&&typeof value==='object')visit(value);
  }
  visit(acorn.parse(text,{ecmaVersion:'latest',sourceType:'script'}));return calls;
}
const row = {id: 7, length: 100, A: 27, B: 33, origin: [10, 20, 2500],
  axes: [[0, 1, 0], [-1, 0, 0], [0, 0, 1]],
  worldBounds: {min: [-17, 20, 2500], max: [10, 120, 2533]}};
function record() {
  const vertices = [[10,20,2500],[10,20,2533],[-17,20,2500],[-17,20,2533],
    [10,120,2500],[10,120,2533],[-17,120,2500],[-17,120,2533]];
  const triangles = [[0,1,3],[0,3,2],[4,6,7],[4,7,5],[0,4,5],[0,5,1],
    [2,3,7],[2,7,6],[0,2,6],[0,6,4],[1,5,7],[1,7,3]];
  return {id:'space-1',input:{mode:'plan',placement_id:1,settings:{edges:[0,1,2,3]},timbers:[{kind:'timber',id:7}]},result:{timbers:{derived:{objects:[
    {root:{kind:'timber',id:7},vertices_mm:vertices,triangles,volume_mm3:'89100'}
  ]}}}};
}
test('H3_WALK_RETAINS_ALL_41_ORIGINAL_ASSERTION_IDS_AND_EXPRESSIONS', () => {
  assert.equal(W.hash(Buffer.from(source)), W.SOURCE_SHA256, 'H3_REAL_PR547_SOURCE_PIN');
  const extended = W.extend(source), ids = W.literalChecks(source);
  assert.equal(ids.length,41,'H3_ORIGINAL_41');
  assert.deepEqual(W.literalChecks(extended),ids,'H3_ORIGINAL_IDS_ORDER');
  assert.deepEqual(fullAssertions(extended),fullAssertions(source),'H3_EVERY_COMPLETE_ASSERTION_EXPRESSION_BYTE_EQUAL');
  for (const line of source.split('\n').filter(line => /\bok\('/.test(line)))
    assert.ok(extended.includes(line),'H3_ORIGINAL_ASSERTION_LINE '+line);
  assert.ok(extended.includes('H3Walk.runS9('),'H3_S9_FORMAL_CALL');
  assert.ok(extended.includes('H3Walk.runCold('),'H3_COLD_FORMAL_CALL');
  assert.ok(!extended.includes("observe('S9_"),'H3_S9_NOT_OBSERVATION');
});
test('H3_WALK_CHANGED_SOURCE_INVALIDATES_PIN_AND_DUPLICATE_ANCHOR_REFUSED', () => {
  assert.throws(()=>W.extend(source.replace('S1_PDF_PAGE1_ON_NEW_TRACE_FACE','S1_CHANGED')),/H3_WALK_SOURCE_SHA256_MISMATCH/);
  assert.throws(()=>W.extend(source+'\n'),/H3_WALK_SOURCE_SHA256_MISMATCH/);
  assert.throws(()=>W.replaceOnce('a a','a','b'),/H3_WALK_UNIQUE_ANCHOR_REQUIRED/);
});
test('H3_WALK_SKIPPED_OR_TIMED_OUT_S9_EMITS_BOTH_NAMED_FAILURES_ONCE', async () => {
  const report={checks:[]},check=(code,pass,evidence)=>report.checks.push({code,pass,evidence});
  W.ensureS9(report,check);W.ensureS9(report,check);
  assert.deepEqual(report.checks.map(row=>[row.code,row.pass]),W.S9.map(id=>[id,false]));
  const failures=[],before=[{id:'old',input:{mode:'plan',timbers:[]}}];
  await H3.runSpaceChecks({read:async()=>before,state:async()=>({scene:'native',undo:0,redo:0}),
    openBuild:async()=>{throw Error('UI timeout');},check:(code,pass)=>failures.push({code,pass})},before,[row]);
  assert.deepEqual(failures.filter(item=>W.S9.includes(item.code)).map(item=>[item.code,item.pass]),W.S9.map(id=>[id,false]));
});
test('H3_WALK_ACCEPTANCE_REQUIRES_EXPLICIT_UPDATE_CANCEL_HISTORY_AND_VIEWER', async () => {
  const after=record(),before=clone(after);before.input.timbers=[];before.result={};
  const recordsBefore=[before],recordsAfter=[after],checks=[],clicks=[];
  let records=recordsBefore,undo=4;
  const driver={
    read:async expression=>{
      if(expression==='ReferenceWorkspace.getSpaceModels()')return clone(records);
      if(expression.includes('disabled:document.querySelector'))return {disabled:false,ids:[7]};
      if(expression.includes('querySelectorAll("[data-mu-timber]"'))return [7];
      if(expression.includes('querySelectorAll("[data-mu-edge]"'))return [0,1,2,3];
      if(expression==='SpaceModelWorkspace.snapshot()')return {viewer:{width:700,height:500,labels:['角材結構'],triangleCount:12}};
      throw Error('H3_UNEXPECTED_READ '+expression);
    },
    state:async()=>({scene:'unchanged native world',undo,redo:0}),openBuild:async()=>{},wait:async()=>{},
    checkbox:async()=>{},choose:async()=>{},shot:async()=>{},
    click:async selector=>{clicks.push(selector);if(selector==='#muApply'){records=recordsAfter;undo=5;}},
    undo:async()=>{records=recordsBefore;undo=4;},redo:async()=>{records=recordsAfter;undo=5;},
    check:(code,pass)=>checks.push({code,pass})
  };
  const result=await H3.runSpaceChecks(driver,recordsBefore,[row]);
  assert.equal(result.error,null,'H3_FULL_PATH_EXECUTED');
  assert.deepEqual(checks.map(row=>row.code),[
    'H3_D63_OLD_ZERO_TIMBER_SNAPSHOT_UNCHANGED','H3_REBUILD_SELECTION_CANCEL_ZERO_WRITE',
    'H3_CURRENT_SOURCE_PREVIEW_ZERO_WRITE','H3_CURRENT_SOURCE_CANCEL_ZERO_WRITE','H3_UPDATE_SAME_ID_ONE_HISTORY',
    'H3_MODEL_EVERY_NATIVE_VERTEX_BOUNDS_LENGTH_VOLUME','H3_SAVED_MODEL_VIEWER_PAINTS_ALL_TIMBERS',
    'H3_UPDATE_UNDO_RESTORES_WHOLE_OLD_RECORD','H3_UPDATE_REDO_RESTORES_WHOLE_NEW_RECORD',
    'H3_REENTER_WORKSPACE_KEEPS_SAME_NATIVE_GEOMETRY',...W.S9
  ],'H3_ALL_NEW_ASSERTIONS_PRESENT');
  assert.ok(checks.every(row=>row.pass),'H3_FULL_PATH_CHECKS');
  assert.equal(clicks.filter(selector=>selector==='#muPreview').length,2,'H3_CANCEL_THEN_NEW_PREVIEW');
  assert.equal(clicks.filter(selector=>selector==='#muApply').length,1,'H3_ONLY_ONE_EXPLICIT_COMMIT');
});
test('H3_MESH_EIGHT_NATIVE_CORNERS_BOUNDS_LENGTH_AND_VOLUME_EXACT', () => {
  assert.equal(H3.geometryFacts([row],record()).pass,true,'H3_EXACT_NATIVE_GEOMETRY');
  const mirrored={...row,origin:[10,120,2500],axes:[[0,-1,0],[-1,0,0],[0,0,1]]};
  assert.equal(H3.geometryFacts([mirrored],record()).pass,true,'H3_REFLECTED_NATIVE_AXES');
});
// R29 (公理層.md 2412/2413/2416): one request shares one cut grid. Member 2
// crosses member 1's x range, so member 1 is cut at x=40 and x=50 and member 2
// at y=0 and y=10. Each has 16 surface points and 14 rectangles, so 28
// triangles, counted by hand. A per-box 8/12 mesh breaks R29.
test('H3_MESH_R29_SHARED_GRID_ACROSS_SELECTED_MEMBERS', () => {
  const first={id:1,length:100,A:10,B:10,origin:[0,0,0],axes:[[1,0,0],[0,1,0],[0,0,1]],worldBounds:{min:[0,0,0],max:[100,10,10]}};
  const second={id:2,length:50,A:10,B:10,origin:[40,-20,0],axes:[[0,1,0],[1,0,0],[0,0,1]],worldBounds:{min:[40,-20,0],max:[50,30,10]}};
  const grid=(xs,ys,zs)=>xs.flatMap(x=>ys.flatMap(y=>zs.map(z=>[x,y,z])));
  const mesh=(id,vertices,count)=>({root:{kind:'timber',id},vertices_mm:vertices,triangles:Array.from({length:count},(_,i)=>[0,1+i%(vertices.length-2),2+i%(vertices.length-2)]),volume_mm3:'10000'});
  const build=objects=>({id:'space-2',input:{mode:'plan',placement_id:1,settings:{edges:[0,1,2,3]},timbers:[{kind:'timber',id:1},{kind:'timber',id:2}]},
    result:{timbers:{derived:{objects}}}});
  const shared=build([mesh(1,grid([0,40,50,100],[0,10],[0,10]),28),mesh(2,grid([40,50],[-20,0,10,30],[0,10]),28)]);
  shared.result.timbers.derived.objects[1].volume_mm3='5000';
  assert.equal(H3.geometryFacts([first,second],shared).pass,true,'H3_R29_SHARED_GRID_ACCEPTED');
  const perBox=build([mesh(1,grid([0,100],[0,10],[0,10]),12),mesh(2,grid([40,50],[-20,30],[0,10]),12)]);
  perBox.result.timbers.derived.objects[1].volume_mm3='5000';
  const facts=H3.geometryFacts([first,second],perBox);
  assert.equal(facts.pass,false,'H3_R29_PER_BOX_GRID_REJECTED');
  assert.deepEqual(facts.members.map(m=>[m.exactVertices,m.triangleIndices]),[[false,false],[false,false]]);
});
test('H3_CHANGED_GEOMETRY_IDS_BOUNDS_AND_INCLUSION_ARE_NEVER_REUSED', () => {
  const shortened={...row,length:99};
  assert.equal(H3.geometryFacts([shortened],record()).pass,false,'H3_NATIVE_LENGTH_CHANGED');
  const bounds=clone(row);bounds.worldBounds.min[0]--;
  assert.equal(H3.geometryFacts([bounds],record()).pass,false,'H3_NATIVE_BOUNDS_CHANGED');
  for(const mutation of [r=>r.input.timbers.pop(),r=>r.result.timbers.derived.objects.push(clone(r.result.timbers.derived.objects[0])),
    r=>r.result.timbers.derived.objects[0].vertices_mm[0][0]++,r=>r.result.timbers.derived.objects[0].volume_mm3++,
    r=>r.result.timbers.derived.objects[0].root.id++,r=>r.result.timbers.derived.objects[0].triangles.pop()]){
    const changed=record();mutation(changed);assert.equal(H3.geometryFacts([row],changed).pass,false,'H3_CHANGED_MODEL_REJECTED');
  }
});

// The walk checker records failures without throwing. Exercise failures after
// candidate discovery as well as after the first successful viewer inspection.
function failingAcceptance(options = {}) {
  const after = record(), before = clone(after);
  if (!options.nonemptyOld) { before.input.timbers = []; before.result = {}; }
  const recordsBefore = [before], recordsAfter = [after], checks = [];
  let records = recordsBefore, undo = 4, views = 0;
  const driver = {
    read: async expression => {
      if (expression === 'ReferenceWorkspace.getSpaceModels()') return clone(records);
      if (expression.includes('disabled:document.querySelector')) return {disabled: false, ids: [7]};
      if (expression.includes('querySelectorAll("[data-mu-timber]"')) return [7];
      if (expression.includes('querySelectorAll("[data-mu-edge]"')) return [0, 1, 2, 3];
      if (expression === 'SpaceModelWorkspace.snapshot()') {
        views++;
        return {viewer: {width: options.failedReentry && views > 1 ? 0 : 700,
          height: 500, labels: ['角材結構'], triangleCount: 12}};
      }
      throw Error('H3_UNEXPECTED_NEGATIVE_READ ' + expression);
    },
    state: async () => ({scene: 'unchanged native world', undo, redo: 0}),
    openBuild: async () => {}, wait: async () => {}, checkbox: async () => {},
    choose: async () => {}, shot: async () => {},
    click: async selector => {
      if (selector === '#muApply') { records = recordsAfter; undo = options.extraHistory ? 6 : 5; }
    },
    undo: async () => {
      if (options.lateError) throw Error('H3_UI_WAIT undo timed out after visible native geometry');
      records = recordsBefore; undo = 4;
    },
    redo: async () => { records = recordsAfter; undo = options.extraHistory ? 6 : 5; },
    check: (code, pass) => checks.push({code, pass})
  };
  return {driver, recordsBefore, checks};
}

for (const [name, options, failure] of [
  ['NONTHROWING_HISTORY_FAILURE', {extraHistory: true}, 'H3_UPDATE_SAME_ID_ONE_HISTORY'],
  ['FALSE_D63_PRECONDITION', {nonemptyOld: true}, 'H3_D63_OLD_ZERO_TIMBER_SNAPSHOT_UNCHANGED'],
  ['LATE_CONTROL_TIMEOUT', {lateError: true}, 'H3_SPACE_EXPLICIT_UPDATE_PATH'],
  ['FAILED_REENTRY', {failedReentry: true}, 'H3_REENTER_WORKSPACE_KEEPS_SAME_NATIVE_GEOMETRY']
]) test('H3_WALK_' + name + '_FAILS_BOTH_S9', async () => {
  const fixture = failingAcceptance(options);
  await H3.runSpaceChecks(fixture.driver, fixture.recordsBefore, [row]);
  assert.equal(fixture.checks.find(check => check.code === failure)?.pass, false,
    'H3_NEGATIVE_CONTROL_REACHED_' + failure);
  assert.deepEqual(fixture.checks.filter(check => W.S9.includes(check.code)),
    W.S9.map(code => ({code, pass: false})), 'H3_NO_FALSE_GREEN_AFTER_' + failure);
});

function coldContext(t, fixture) {
  const directory = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'h3-walk-contract-'));
  t.after(() => fs.rmSync(directory, {recursive: true, force: true}));
  const checks = [];
  return {O: directory, TAG: '1400', checks,
    S: {p: {evaluate: fixture.driver.read}},
    L: {
      checkpoint: fixture.driver.state, visible: async () => false,
      click: async (_session, selector) => {
        if (selector === '#faceUndoButton') return fixture.driver.undo();
        if (selector === '#faceRedoButton') return fixture.driver.redo();
        return fixture.driver.click(selector);
      },
      check: async (_session, selector, value) => fixture.driver.checkbox(selector, value),
      pick: async (_session, selector, value) => fixture.driver.choose(selector, value)
    },
    waitFor: async () => true, enterFace: async () => {}, openFaceSettings: async () => {},
    ensureRight: async () => {}, shot: async () => {},
    ok: (code, pass) => checks.push({code, pass})
  };
}

test('H3_COLD_REJECTS_LATE_FAILED_S9_DESPITE_VALID_RECORD_AND_GEOMETRY', async t => {
  const fixture = failingAcceptance({lateError: true});
  const failed = await H3.runSpaceChecks(fixture.driver, fixture.recordsBefore, [row]);
  assert.ok(failed.record, 'H3_FAILED_FLOW_REACHED_UPDATED_RECORD');
  assert.match(failed.error, /H3_UI_WAIT/, 'H3_FAILED_FLOW_HAS_LATE_ERROR');
  const context = coldContext(t, fixture);
  fs.writeFileSync(path.join(context.O, 'h3-space-1400.json'), JSON.stringify(failed));
  await assert.rejects(async () => {
    try { await W.runCold(context); }
    finally { t.diagnostic('H3_FAILED_S9_COLD_OBSERVED ' + JSON.stringify(context.checks)); }
  }, /H3_COLD_S9_SUCCESS_REQUIRED/,
    'H3_COLD_MUST_NOT_ACCEPT_FAILED_S9_RECORD');
  assert.deepEqual(context.checks, [{code: 'H3_COLD_S9_SUCCESS_REQUIRED', pass: false}],
    'H3_COLD_FAILS_BEFORE_MODEL_OR_VIEWER_SUCCESS');
});

test('H3_FAILED_S9_REMOVES_OLD_SIDECAR_AND_WRITES_NO_NEW_SUCCESS_RECORD', async t => {
  const fixture = failingAcceptance({extraHistory: true}), context = coldContext(t, fixture);
  const filename = path.join(context.O, 'h3-space-1400.json');
  fs.writeFileSync(filename, JSON.stringify({record: record(), native: [row], pass: true, error: null}));
  const result = await W.runS9(context, fixture.recordsBefore, [row]);
  assert.equal(context.checks.find(check => check.code === 'H3_UPDATE_SAME_ID_ONE_HISTORY')?.pass,
    false, 'H3_SIDECAR_TEST_REACHES_NONTHROWING_FAILURE');
  assert.equal(fs.existsSync(filename), false, 'H3_FAILED_S9_CANNOT_LEAVE_STALE_SUCCESS_SIDECAR');
  assert.equal(result.pass, false, 'H3_FAILED_RESULT_EXPLICITLY_REJECTED');
});

test('H3_SUCCESSFUL_S9_SIDECAR_REOPENS_WITH_ALL_COLD_CHECKS', async t => {
  const fixture = failingAcceptance(), context = coldContext(t, fixture);
  const result = await W.runS9(context, fixture.recordsBefore, [row]);
  assert.equal(result.pass, true, 'H3_SUCCESS_RESULT_EXPLICIT');
  const saved = JSON.parse(fs.readFileSync(path.join(context.O, 'h3-space-1400.json'), 'utf8'));
  assert.deepEqual(saved, result, 'H3_SIDECAR_ONLY_CURRENT_SUCCESS_RESULT');
  context.checks.length = 0;
  await W.runCold(context);
  assert.deepEqual(context.checks, [
    'H3_COLD_S9_SUCCESS_REQUIRED', 'H3_COLD_OPEN_WHOLE_UPDATED_RECORD',
    'H3_COLD_OPEN_NATIVE_GEOMETRY_AND_VISIBLE_VIEWER', 'H3_COLD_OPEN_INSPECTION_ZERO_WRITE'
  ].map(code => ({code, pass: true})), 'H3_ALL_COLD_GUARDS_AND_GEOMETRY_EXECUTE');
});

test('H3_COLD_MISSING_OR_INCOMPLETE_SUCCESS_SIDECAR_FAILS_NAMED_GUARD', async t => {
  const context = coldContext(t, failingAcceptance()), filename = path.join(context.O, 'h3-space-1400.json');
  for (const payload of [null, '{broken', {record: record(), native: [row], error: null},
    {record: record(), native: [row], pass: false, error: null},
    {record: record(), native: [row], pass: true, error: 'late error'},
    {record: null, native: [row], pass: true, error: null},
    {record: record(), native: [], pass: true, error: null}]) {
    fs.rmSync(filename, {force: true});
    if (payload !== null) fs.writeFileSync(filename, typeof payload === 'string' ? payload : JSON.stringify(payload));
    context.checks.length = 0;
    await assert.rejects(W.runCold(context), /H3_COLD_S9_SUCCESS_REQUIRED/,
      'H3_MISSING_OR_INCOMPLETE_SIDECAR_REJECTED');
    assert.deepEqual(context.checks, [{code: 'H3_COLD_S9_SUCCESS_REQUIRED', pass: false}],
      'H3_MISSING_OR_INCOMPLETE_SIDECAR_NAMED_FAIL');
  }
});

function finishPhaseB(report, context) {
  const lines = W.extend(source).split('\n').filter(line => line.includes('H3Walk.ensureS9('));
  assert.equal(lines.length, 1, 'H3_ONE_FORMAL_PHASE_B_FINALIZER');
  vm.runInNewContext(lines[0], {
    PHASE: 'B', H3Walk: W, R: report, ok: context.ok, O: context.O, TAG: context.TAG
  });
}

test('H3_WALK_PHASE_B_SKIPPED_S9_REMOVES_STALE_SUCCESS_SIDECAR', async t => {
  const context = coldContext(t, failingAcceptance());
  const filename = path.join(context.O, 'h3-space-1400.json');
  const otherWidth = path.join(context.O, 'h3-space-390.json');
  const previous = JSON.stringify({record: record(), native: [row], pass: true, error: null});
  fs.writeFileSync(filename, previous);
  fs.writeFileSync(otherWidth, previous);
  const report = {checks: context.checks, fatal: 'earlier phase B step failed before S9'};
  finishPhaseB(report, context);
  finishPhaseB(report, context);
  assert.deepEqual(context.checks, W.S9.map(code => ({code, pass: false})),
    'H3_SKIPPED_FINALIZER_RECORDS_BOTH_FAILURES_ONCE');
  assert.equal(fs.existsSync(filename), false,
    'H3_SKIPPED_S9_CANNOT_LEAVE_STALE_SUCCESS_SIDECAR');
  assert.equal(fs.readFileSync(otherWidth, 'utf8'), previous,
    'H3_SIDECAR_CLEANUP_IS_SCOPED_TO_CURRENT_WIDTH');
  await assert.rejects(W.runCold(context), /H3_COLD_S9_SUCCESS_REQUIRED/,
    'H3_SKIPPED_S9_CANNOT_BE_REUSED_BY_COLD_PHASE');
  assert.deepEqual(context.checks.at(-1), {code: 'H3_COLD_S9_SUCCESS_REQUIRED', pass: false},
    'H3_SKIPPED_COLD_PHASE_FAILS_BEFORE_MODEL_VIEWER');
});

test('H3_WALK_FAILED_S9_REMOVES_SIDECAR_BUT_COMPLETE_SUCCESS_PRESERVES_IT', async t => {
  for (const states of [[false, false], [true, false], [true], [true, true, false]]) {
    const context = coldContext(t, failingAcceptance());
    context.checks.push(...states.map((pass, index) => ({code: W.S9[index % 2], pass})));
    const filename = path.join(context.O, 'h3-space-1400.json');
    fs.writeFileSync(filename, JSON.stringify({record: record(), native: [row], pass: true, error: null}));
    W.ensureS9({checks: context.checks}, context.ok, {O: context.O, TAG: context.TAG});
    assert.equal(fs.existsSync(filename), false,
      'H3_FAILED_S9_FINALIZER_CANNOT_LEAVE_STALE_SUCCESS_SIDECAR ' + JSON.stringify(states));
    assert.ok(W.S9.every(code => context.checks.some(check => check.code === code)),
      'H3_FINALIZER_RETAINS_BOTH_SEMANTIC_RESULTS');
  }
  const fixture = failingAcceptance(), context = coldContext(t, fixture);
  const result = await W.runS9(context, fixture.recordsBefore, [row]);
  assert.equal(result.pass, true, 'H3_FINALIZER_POSITIVE_RUN_REACHED_SUCCESS');
  const filename = path.join(context.O, 'h3-space-1400.json');
  const current = fs.readFileSync(filename, 'utf8'), checks = clone(context.checks);
  finishPhaseB({checks: context.checks}, context);
  assert.equal(fs.readFileSync(filename, 'utf8'), current,
    'H3_SUCCESSFUL_S9_FINALIZER_PRESERVES_CURRENT_SIDECAR');
  assert.deepEqual(context.checks, checks, 'H3_SUCCESSFUL_S9_FINALIZER_ADDS_NO_FAILURE');
});
