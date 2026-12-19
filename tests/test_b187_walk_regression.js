'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const J = require('./diagnostics/b187/helpers/judge.js');
const P = require('./diagnostics/b187/helpers/pointer.js');
const {observation, pointer, canvasPointer} = require('./diagnostics/b187/helpers/positive_observation.js');
const check = (record, code) => J.judge(record).find(row => row.code === code).pass;

for (const width of [1400, 390]) test(`R187_JUDGE_POSITIVE_${width}_SYNTHETIC_NOT_BROWSER`, () => {
  const rows = J.judge(observation(width)); assert.equal(J.complete(rows), true, JSON.stringify(rows));
  assert.deepEqual(rows.map(row => row.code), J.MARKERS);
  for (const change of [r => {delete r.beforeOpen;}, r => {r.beforeOpen.undo++;},
    r => {r.cold.hist.undo--;}, r => {r.cold.hist.undo++;}, r => {r.cold.hist.redo++;}]) {
    const record = observation(width); change(record); assert.equal(check(record, J.MARKERS[0]), false);
  }
});
for (const [name, marker, mutate] of J.NEGATIVE_CONTROLS) test(`R187_NEGATIVE_${name}`, () => {
  const record = observation(); assert.equal(J.complete(J.judge(record)), true, 'control requires all-green baseline');
  assert.equal(check(record, marker), true); mutate(record); assert.equal(check(record, marker), false, marker);
});
test('R187_JUDGE_ABSENT_RECORD_NEVER_PASSES', () => {
  for (const record of [null, {}, {schema: 'b187-browser-regression/1'}]) {
    const rows = J.judge(record); assert.equal(rows.length, J.MARKERS.length);
    assert.equal(rows.every(row => row.pass === false), true); assert.equal(J.complete(rows), false);
  }
});
test('R187_JUDGE_COMPLETENESS_REJECTS_MISSING_DUPLICATE_OR_TRUTHY', () => {
  const rows = J.judge(observation());
  assert.equal(J.complete(rows.slice(1)), false); assert.equal(J.complete([...rows.slice(1), rows[1]]), false);
  assert.equal(J.complete([...rows, {code: 'UNKNOWN', pass: true}]), false);
  assert.equal(J.complete(rows.map(row => ({...row, pass: 'true'}))), false);
});
test('R187_NEGATIVE_CONTROLS_REQUIRE_GREEN_BASELINE', () => {
  const controls = J.negativeControls(observation()); assert.equal(controls.length, J.MARKERS.length);
  assert.equal(controls.every(c => c.targetFailed && c.kind === 'judge-observation-corruption'), true);
  const record = observation(); record.d.before.pending = false;
  assert.throws(() => J.negativeControls(record), /R187_NEGATIVE_REQUIRES_ALL_GREEN_BASELINE/);
});
test('R187_UNDO_AND_REDO_REQUIRE_EXACT_BYTES_AND_HISTORY', () => {
  for (const [key, marker] of [['undone', J.MARKERS[3]], ['redone', J.MARKERS[4]]]) {
    for (const change of [s => {s.scene += ' ';}, s => {s.hist.undo++;}, s => {s.hist.redo++;}]) {
      const record = observation(); change(record.a[key]); assert.equal(check(record, marker), false);
    }
  }
});
test('R187_HOST_UI_MISSING_HIDDEN_OR_OTHER_SIZE_FAILS', () => {
  for (const mutation of [r => {delete r.b.ui.cardText;}, r => {r.b.ui.cardVisible = false;},
    r => {r.b.ui.inspectorVisible = false;}, r => {r.b.ui.inspectorText = '1960 × 1 mm';},
    r => {r.b.host.bbox = [0, 0, 1960, 1160];}, r => {r.b.nativeDerivedPlacement.derived.components = [];}]) {
    const record = observation(); mutation(record); assert.equal(check(record, J.MARKERS[5]), false);
  }
});
test('R187_X_REQUIRES_NATIVE_FILL_HOST_TIMBER_CHAIN_WITHOUT_DOUBLE_COUNT', () => {
  for (const mutation of [r => {r.c.nativeUses[0].slot = 'unrelated';}, r => {r.c.host.fillId = 9;},
    r => {r.c.nativeUses.push(structuredClone(r.c.nativeUses[0]));}, r => {r.c.timbers[0].geometry.surface = 3;},
    r => {r.c.ui.rows[0].visible = false;}, r => {r.c.ui.cardText = '1 個欄位 · 15 處使用';},
    r => {r.c.ui.rows[0].target = 'placement:9';}, r => {r.c.timbers[0].id = r.c.timbers[1].id;}]) {
    const record = observation(); mutation(record); assert.equal(check(record, J.MARKERS[6]), false);
  }
});
test('R187_D_REQUIRES_REAL_DIRTY_SAME_HOST_AND_REJECTION', () => {
  for (const mutation of [r => {r.d.before.pending = false;}, r => {r.d.before.focus = {t: 'face', id: 1};},
    r => {r.d.before.selection = [{kind: 'parameter', id: 1}];}, r => {r.d.before.form = [];},
    r => {r.d.rejectionText = '';}, r => {r.d.before.form[0].value = '27';}, r => {r.d.before.tool = 'pan';},
    r => {r.d.before.toastTexts = [...r.d.after.toastTexts];}, r => {r.d.before.on = false;}]) {
    const record = observation(); mutation(record); assert.equal(check(record, J.MARKERS[7]), false);
  }
});
test('R187_D_EVERY_PROTECTED_STATE_COMPONENT_IS_CHECKED', () => {
  for (const mutation of [r => {r.d.after.selection = [];}, r => {r.d.after.skeletonPick = {timber: 9};},
    r => {r.d.after.inspectorHTML += 'changed';}, r => {r.d.after.form[0].value = '29';},
    r => {r.d.after.pending = false;}, r => {r.d.after.world.scene += ' ';}, r => {r.d.after.world.revision += '1';},
    r => {r.d.observer.mutations.push({type: 'childList'});}, r => {r.d.observer.rootUnchanged = false;}]) {
    const record = observation(); mutation(record); assert.equal(check(record, J.MARKERS[7]), false);
  }
});
test('R187_POINTER_HTML_REQUIRES_VISIBLE_HIT_TRUSTED_ORDER_AND_COORDINATES', () => {
  assert.equal(P.passed(pointer()), true);
  for (const mutation of [p => {p.target.hit = false;}, p => {p.target.inView = false;}, p => {p.target.disabled = true;},
    p => {p.events[1].trusted = false;}, p => {p.events[2].onTarget = false;}, p => {p.events[2].x += 2;}, p => {p.events.reverse();}]) {
    const proof = pointer(); mutation(proof); assert.equal(P.passed(proof), false);
  }
});
test('R187_POINTER_CANVAS_REQUIRES_EXACT_CAPTURE_OWNER_AND_POINTER', () => {
  assert.equal(P.passedCanvas(canvasPointer()), true); assert.equal(P.passedCanvas(pointer()), false);
  for (const mutation of [p => {p.target.hit = false;}, p => {p.events[0].onTarget = false;},
    p => {p.events[1].captureOwner = false;}, p => {p.events[2].captured = false;}, p => {p.events[2].pointerId = 2;},
    p => {p.events[3].trusted = false;}, p => {p.events.splice(1, 1);}, p => {p.events[2].x += 3;}]) {
    const proof = canvasPointer(); mutation(proof); assert.equal(P.passedCanvas(proof), false);
  }
});
test('R187_SOURCE_ARCHIVES_MATCH_FIXED_547_BYTES', () => {
  for (const width of [1400, 390]) {
    const bytes = fs.readFileSync(path.join(__dirname, 'diagnostics/b187/fixtures', `flow-A-${width}.gcanvas`));
    assert.equal(bytes.length, J.FIXTURES[width].bytes); assert.equal(J.sha(bytes), J.FIXTURES[width].sha256);
    assert.equal(bytes.subarray(0, 4).toString('hex'), '504b0304');
  }
});
