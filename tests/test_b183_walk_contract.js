'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { passed, clickWithProof } = require('./diagnostics/b183/scripts/pointer_probe.js');
const Lesson = require('./diagnostics/b183/scripts/lesson_probe.js');
const root = path.join(__dirname, 'diagnostics/b183/scripts');

function sample() {
  return { target: { inView: true, hit: true, disabled: false, x: 80, y: 75 },
    events: ['pointerdown', 'pointerup', 'click'].map(type => ({ type, trusted: true, onTarget: true, x: 80, y: 75 })) };
}

test('B183_POINTER_REQUIRES_TRUSTED_COMPLETE_TARGET_SEQUENCE', () => {
  assert.equal(passed(sample()), true);
  for (const type of ['pointerdown', 'pointerup', 'click']) {
    const probe = sample(); probe.events = probe.events.filter(event => event.type !== type);
    assert.equal(passed(probe), false, `B183_POINTER_MISSING_${type}`);
    const untrusted = sample(); untrusted.events.find(event => event.type === type).trusted = false;
    assert.equal(passed(untrusted), false, `B183_POINTER_SYNTHETIC_${type}`);
  }
  const reversed = sample(); reversed.events.reverse();
  assert.equal(passed(reversed), false, 'B183_POINTER_EVENT_ORDER');
});

test('B183_POINTER_EXISTENCE_OR_HIT_TEST_ALONE_NEVER_PASSES', () => {
  const probe = sample(); probe.events = [];
  assert.equal(passed(probe), false, 'B183_POINTER_NO_EVENTS');
  assert.equal(passed(null), false);
  assert.equal(passed({ target: null, events: [] }), false);
  for (const key of ['hit', 'inView']) {
    const covered = sample(); covered.target[key] = false;
    assert.equal(passed(covered), false, `B183_POINTER_${key}`);
  }
  const disabled = sample(); disabled.target.disabled = true;
  assert.equal(passed(disabled), false, 'B183_POINTER_DISABLED');
});

test('B183_POINTER_RELEASE_OR_CLICK_ON_OVERLAY_REJECTED', () => {
  for (const index of [0, 1, 2]) {
    const wrongTarget = sample(); wrongTarget.events[index].onTarget = false;
    assert.equal(passed(wrongTarget), false, 'B183_POINTER_ACTUAL_TARGET');
    const wrongPosition = sample(); wrongPosition.events[index].y += 100;
    assert.equal(passed(wrongPosition), false, 'B183_POINTER_ACTUAL_COORDINATE');
  }
});

function session({ target = sample().target, events = sample().events, failAt = null } = {}) {
  let reads = 0;
  const sent = [];
  return { sent, get reads() { return reads; },
    p: { evaluate: async () => ++reads === 1 ? target : events },
    cdp: { send: async (method, payload) => { sent.push({ method, payload }); if (payload.type === failAt) throw Error('transport failed'); } } };
}

test('B183_POINTER_DISPATCHES_REAL_CDP_AT_UNADJUSTED_CENTER', async () => {
  const s = session(); const result = await clickWithProof(s, '#target');
  assert.equal(result.pass, true);
  assert.deepEqual(s.sent.map(call => [call.method, call.payload.type, call.payload.x, call.payload.y]), [
    ['Input.dispatchMouseEvent', 'mouseMoved', 80, 75],
    ['Input.dispatchMouseEvent', 'mousePressed', 80, 75],
    ['Input.dispatchMouseEvent', 'mouseReleased', 80, 75]
  ], 'B183_POINTER_CDP_SEQUENCE');
  assert.equal(s.reads, 2, 'B183_POINTER_CLEANUP');
});

test('B183_POINTER_COVERED_STILL_MEASURES_EVENTS_WITHOUT_FORCING_TARGET', async () => {
  const probe = sample(); probe.target.hit = false; probe.events.forEach(event => { event.onTarget = false; });
  const s = session(probe); const result = await clickWithProof(s, '#covered');
  assert.equal(s.sent.length, 3, 'B183_POINTER_COVERED_REAL_INPUT');
  assert.equal(result.pass, false, 'B183_POINTER_COVERED_FAIL');
  const outside = session({ target: { ...sample().target, inView: false } });
  assert.equal((await clickWithProof(outside, '#outside')).pass, false);
  assert.equal(outside.sent.length, 0, 'B183_POINTER_NO_CLAMP_TO_DIFFERENT_CONTROL');
});

test('B183_POINTER_TRANSPORT_FAILURE_IS_ERROR_WITH_CLEANUP', async () => {
  const s = session({ failAt: 'mousePressed' });
  await assert.rejects(() => clickWithProof(s, '#target'), /transport failed/);
  assert.equal(s.reads, 2, 'B183_POINTER_ERROR_CLEANUP');
  const missing = session({ target: null });
  assert.equal((await clickWithProof(missing, '#missing')).pass, false);
  assert.equal(missing.sent.length, 0);
});

test('B183_SIX_OBSERVATIONS_ARE_MANDATORY_CHECKS', () => {
  const source = fs.readFileSync(path.join(root, 'walk_flow.js'), 'utf8');
  const codes = ['S5_FINISH_FRAME_FROM_FACE_PLACEMENT', 'S5_MATERIAL_RETURNS_TO_FINISH_FORM',
    'S5_THRESHOLD_RETURN_KEEPS_DRAFT', 'S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON',
    'SAVE_A_FILE_MENU_CLICKABLE_IN_FACE', 'B0_CARD_ENTER_BUTTON_CLICKABLE'];
  for (const code of codes) {
    assert.doesNotMatch(source, new RegExp(`observe\\('${code}'`), 'B183_NO_OBSERVATION_ONLY_ESCAPE');
    assert.equal(source.split(`'${code}'`).length - 1, 2, 'B183_REQUIRED_AND_EXECUTED_MARKER ' + code);
  }
  assert.match(source, /R\.required\.every\(check => check\.pass\)/, 'B183_REQUIRED_COUNTS_AFFECT_EXIT');
  assert.match(source, /checks\.length === 1 && checks\[0\]\.pass === true/, 'B183_MISSING_OR_DUPLICATE_REJECTED');
  assert.match(source, /\['0', '0', '3000', '\+X', '\+Y', '\+Z', ''\]/, 'B183_D41_SIDE_STAYS_UNSELECTED');
});

test('B183_POINTER_INSTRUMENTATION_NEVER_EXECUTES_PRODUCT_ACTIONS', () => {
  const source = fs.readFileSync(path.join(root, 'pointer_probe.js'), 'utf8');
  assert.doesNotMatch(source, /\.(?:click|dispatchEvent|scrollIntoView)\s*\(/, 'B183_NO_SYNTHETIC_ACTION');
  assert.doesNotMatch(source, /\.style\s*(?:\.|\[|=)|\.hidden\s*=|apiRequest\s*\(/, 'B183_NO_TEST_PRODUCT_MUTATION');
  assert.match(source, /event\.isTrusted/, 'B183_TRUSTED_BROWSER_EVENT');
  assert.match(source, /document\.elementFromPoint/, 'B183_ACTUAL_HIT_TARGET');
});

function reading() {
  return { samples: [
    { ready: true, frame: '1', expected: [0, 1, 2], visible: [0, 1], scrollTop: 0, clientHeight: 100, atStart: true, atEnd: false },
    { ready: true, frame: '1', expected: [0, 1, 2], visible: [1, 2], scrollTop: 80, clientHeight: 100, atStart: false, atEnd: true }
  ], wheels: [{ pass: true }] };
}

function lessonProof() {
  return { initial: reading(), close: { pass: true }, closed: { collapsed: true, openControlVisible: true },
    reopen: { pass: true }, reopened: reading(), restore: { pass: true }, final: { ready: true, atStart: true } };
}

test('B183_LESSON_ALL_TEXT_REACHABLE：完整閱讀需要連續捲動、全部文字命中及起訖位置', async () => {
  assert.equal(Lesson.readPassed(reading()), true);
  const failures = [
    r => { r.samples[1].visible = [1]; },
    r => { r.samples[0].expected = []; },
    r => { r.samples[0].atStart = false; },
    r => { r.samples[1].atEnd = false; },
    r => { r.samples[1].ready = false; },
    r => { r.samples[1].scrollTop = 130; },
    r => { r.samples[1].frame = '2'; },
    r => { r.samples[1].expected = [0, 1, 3]; },
    r => { r.samples[0].clientHeight = 0; },
    r => { r.wheels[0].pass = false; },
    r => { r.samples = []; }
  ];
  for (const [index, corrupt] of failures.entries()) {
    const r = reading(); corrupt(r);
    assert.equal(Lesson.readPassed(r), false, 'B183_LESSON_INCOMPLETE_READING_' + index);
  }
  assert.equal(Lesson.readPassed(null), false);
  for (const options of [{}, { missing: true }, { hidden: true }, { stageHidden: true }, { covered: true }]) {
    const snapshot = await Lesson.inspect(lessonDOM(options));
    const result = Lesson.readPassed({ samples: snapshot ? [snapshot] : [], wheels: [] });
    assert.equal(result, Object.keys(options).length === 0, 'B183_LESSON_DOM_VISIBILITY ' + JSON.stringify(options));
  }
});

test('B183_LESSON_CLOSE_REOPEN_REQUIRED：關閉、再開與重新閱讀不能被初次可見替代', () => {
  assert.equal(Lesson.passed(lessonProof()), true);
  const failures = [
    p => { p.initial = null; }, p => { p.close.pass = false; },
    p => { p.closed.collapsed = false; }, p => { p.closed.openControlVisible = false; },
    p => { p.reopen.pass = false; }, p => { delete p.reopen; }, p => { p.reopened = null; },
    p => { p.restore.pass = false; }, p => { p.final.ready = false; }, p => { p.final.atStart = false; }
  ];
  for (const [index, corrupt] of failures.entries()) {
    const p = lessonProof(); corrupt(p);
    assert.equal(Lesson.passed(p), false, 'B183_LESSON_INCOMPLETE_CYCLE_' + index);
  }
  assert.equal(Lesson.passed(null), false);
  const target = { x: 80, y: 75 }, event = { trusted: true, onTarget: true, x: 80, y: 75, deltaY: 80 };
  assert.equal(Lesson.wheelPassed(target, 80, [event]), true);
  for (const corrupt of [{ trusted: false }, { onTarget: false }, { x: 95 }, { y: 95 }, { deltaY: -80 }]) {
    assert.equal(Lesson.wheelPassed(target, 80, [{ ...event, ...corrupt }]), false,
      'B183_LESSON_REJECT_NONTRUSTED_OR_WRONG_WHEEL ' + JSON.stringify(corrupt));
  }
  assert.equal(Lesson.wheelPassed(target, 80, []), false, 'B183_LESSON_MISSING_WHEEL');
});

function lessonDOM(options) {
  const rect = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
  const canvas = { getBoundingClientRect: () => rect(0, 96, 390, 300) };
  const text = { hidden: false, textContent: '寬', getBoundingClientRect: () => rect(40, 130, 80, 16) };
  const stage = { hidden: !!options.stageHidden, getBoundingClientRect: () => rect(21, 113, 348, 180), querySelectorAll: () => [text] };
  const open = { hidden: true, getBoundingClientRect: () => rect(20, 120, 80, 44) };
  const lesson = { hidden: !!options.hidden, isConnected: true, parentElement: canvas,
    classList: { contains: name => ['is-canvas', 'is-open'].includes(name) }, dataset: { frame: '1' },
    clientLeft: 1, clientTop: 1, clientWidth: 364, clientHeight: 238, scrollWidth: 364, scrollHeight: 238, scrollTop: 0,
    getBoundingClientRect: () => rect(12, 104, 366, 240), contains: node => [lesson, stage, text, open].includes(node) };
  const nodes = { paramGridLesson: options.missing ? null : lesson, canvasViewport: canvas,
    paramGridLessonStage: stage, paramGridLessonOpen: open };
  const context = { innerWidth: 390, innerHeight: 844,
    document: { getElementById: id => nodes[id], elementFromPoint: () => options.covered ? {} : stage },
    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' }) };
  return { p: { evaluate: async fn => vm.runInNewContext('(' + fn.toString() + ')()', context) } };
}

/* Executes the real browser evaluator against explicit DOM/CDP doubles.
 * This tests rejection logic and the dispatched method, not browser layout. */
function domSession(options = {}) {
  const sent = [], listeners = new Map();
  const node = { hidden: !!options.hidden, disabled: false, textContent: '進入', id: 'target', tagName: 'g',
    getBoundingClientRect: () => ({ left: 40, top: 40, width: 80, height: 40 }),
    closest: () => options.ancestorHidden || options.ancestorInert ? {} : null,
    contains: target => target === node };
  const overlay = { id: 'fbButton', tagName: 'button' };
  const context = { innerWidth: 390, innerHeight: 844,
    document: { querySelector: () => options.missing ? null : node,
      elementFromPoint: () => options.covered ? overlay : node },
    getComputedStyle: () => ({ display: options.display || 'block', visibility: options.visibility || 'visible', opacity: options.opacity ?? '1' }),
    window: { addEventListener: (type, listener) => listeners.set(type, listener),
      removeEventListener: type => listeners.delete(type) } };
  return { sent, listeners,
    p: { evaluate: async (fn, arg) => { context.argument = arg; return vm.runInNewContext('(' + fn.toString() + ')(argument)', context); } },
    cdp: { send: async (method, payload) => {
      sent.push({ method, payload });
      const types = payload.type === 'mousePressed' ? ['pointerdown'] : payload.type === 'mouseReleased' ? ['pointerup', 'click'] : [];
      for (const type of types) listeners.get(type)?.({ type, isTrusted: options.trusted !== false,
        target: options.covered ? overlay : node, clientX: payload.x, clientY: payload.y });
    } } };
}

test('B183_CARD_ENTER_MISSING_HIDDEN_REJECTED：真正DOM探針拒絕不存在、隱藏或不可互動的卡片進入鈕', async () => {
  for (const options of [{ missing: true }, { hidden: true }, { ancestorHidden: true }, { ancestorInert: true },
    { display: 'none' }, { visibility: 'hidden' }, { opacity: '0' }]) {
    const s = domSession(options), result = await clickWithProof(s, '.ocard .card-enter');
    assert.equal(result.pass, false, 'B183_CARD_ENTER_MISSING_HIDDEN_REJECTED ' + JSON.stringify(options));
    assert.equal(s.sent.length, 0, 'B183_CARD_ENTER_NO_INPUT_FOR_HIDDEN_TARGET');
    assert.equal(s.listeners.size, 0, 'B183_CARD_ENTER_PROBE_CLEANUP');
  }
  const positive = domSession();
  assert.equal((await clickWithProof(positive, '.ocard .card-enter')).pass, true);
  const synthetic = domSession({ trusted: false });
  assert.equal((await clickWithProof(synthetic, '.ocard .card-enter')).pass, false);
});

test('B183_FILE_INITIAL_HIT_NO_SCROLL_RESCUE：初次檔案鈕被回報攔截必須保留否', async () => {
  const covered = domSession({ covered: true });
  const initial = await clickWithProof(covered, '#fileMenuBtn');
  assert.equal(initial.pass, false, 'B183_FILE_INITIAL_COVERED');
  assert.deepEqual(covered.sent.map(call => call.payload.type), ['mouseMoved', 'mousePressed', 'mouseReleased']);
  assert.equal((await clickWithProof(domSession(), '#fileMenuBtn')).pass, true, '後續可點的對照');
  assert.equal(initial.pass, false, 'B183_FILE_RETRY_NEVER_REWRITES_INITIAL_RESULT');
  const source = fs.readFileSync(path.join(root, 'walk_flow.js'), 'utf8');
  const start = source.indexOf("await step('SAVE_A'");
  const verdict = source.indexOf("ok('SAVE_A_FILE_MENU_CLICKABLE_IN_FACE'", start);
  const beforeVerdict = source.slice(start, verdict);
  assert.ok(start >= 0 && verdict > start);
  assert.match(beforeVerdict, /Pointer\.clickWithProof\(S, '#fileMenuBtn'\)/);
  assert.doesNotMatch(beforeVerdict, /scroll|saveProject\(|L\.click\(/, 'B183_FILE_NO_REVEAL_BEFORE_INITIAL_VERDICT');
  assert.ok(source.indexOf('rec.saved = await saveProject', verdict) > verdict);
});

test('B183_LESSON_PROBE_USES_REAL_INPUT：圖解測具僅以CDP操作，E10原marker承擔新增條件', () => {
  const source = fs.readFileSync(path.join(root, 'lesson_probe.js'), 'utf8');
  assert.match(source, /type: 'mouseWheel'/, 'B183_LESSON_REAL_WHEEL');
  assert.match(source, /event\.isTrusted/, 'B183_LESSON_TRUSTED_WHEEL');
  assert.match(source, /document\.elementFromPoint/, 'B183_LESSON_POSITIVE_TEXT_HIT');
  assert.match(source, /Pointer\.clickWithProof\(S, '#paramGridLessonClose'\)/);
  assert.match(source, /Pointer\.clickWithProof\(S, '#paramGridLessonOpen'\)/);
  assert.doesNotMatch(source, /\.(?:click|dispatchEvent|scrollIntoView)\s*\(/);
  assert.doesNotMatch(source, /\.(?:scrollTop|hidden)\s*=(?!=)|\.style\s*(?:\.|\[|=)|apiRequest\s*\(/);
  const walk = fs.readFileSync(path.join(root, 'walk_flow.js'), 'utf8');
  assert.match(walk, /ok\('S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON', rec\.param\.lessonReading\.pass &&/);
  assert.equal(walk.split("ok('S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON'").length - 1, 1);
});
