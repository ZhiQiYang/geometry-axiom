/* R11 space/three-view slice: controlled-clock Node tests of the shipped touch
 * controller with a canvas that has no camera of its own (space plan, space
 * three-view). Events and DOM ports are synthetic; this is not Chromium trusted
 * input, hit-testing, OS touch delivery or physical-device evidence (see canvas
 * section P1165).
 */
'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.R11_SPACE_TOUCH_SOURCE ||
  path.join(__dirname, '../geometry-web/touch-gestures.js'), 'utf8');

function fixture() {
  let now = 0, serial = 0;
  const pending = new Map(), listeners = new Map();
  const schedule = (fn, delay) => { const id = ++serial; pending.set(id, {at: now + delay, fn}); return id; };
  const element = () => ({dataset: {}, classList: {add() {}}, style: {setProperty() {}}, setAttribute() {}, remove() {}});
  const window = {addEventListener(type, fn) {
    if (!listeners.has(type)) listeners.set(type, []); listeners.get(type).push(fn);
  }};
  const document = {body: {append() {}}, hidden: false, createElementNS: element,
    getElementById: () => null, addEventListener() {}};
  const context = vm.createContext({window, document, performance: {now: () => now},
    setTimeout: schedule, clearTimeout: id => pending.delete(id),
    requestAnimationFrame: fn => schedule(fn, 16), cancelAnimationFrame: id => pending.delete(id),
    MutationObserver: class {observe() {}}, CursorV2: {pressRing: () => '<circle/>'}, console});
  vm.runInContext(source, context, {filename: 'touch-gestures.production.js'});
  function adapter(name, region, extra = {}) {
    const capture = new Set(), calls = {down: 0, menu: 0, begin: 0, move: 0, end: 0, cancel: 0, close: 0, cameras: []};
    const value = {name, calls, surface: {hasPointerCapture: id => capture.has(id),
      setPointerCapture: id => capture.add(id), releasePointerCapture: id => capture.delete(id)},
      contains: event => event.region === region, eligible(event) { return this.contains(event); },
      captureDown() { calls.down++; return {menu: true}; }, current: () => true,
      closeMenu() { calls.close++; }, clearPresentation() {},
      openMenu() { calls.menu++; return true; }, beginSingle() { calls.begin++; return true; },
      moveSingle() { calls.move++; }, endSingle() { calls.end++; }, cancelSingle() { calls.cancel++; },
      localPoint: (x, y) => ({x, y}), onError(error) { throw error; }, ...extra};
    return value;
  }
  function emit(type, pointerId = 1, x = 0, y = 0, extra = {}) {
    const event = {type, pointerType: 'touch', pointerId, isPrimary: pointerId === 1,
      clientX: x, clientY: y, target: null, preventDefault() {}, stopImmediatePropagation() {}, ...extra};
    for (const fn of listeners.get(type) || []) fn(event);
  }
  function advance(target) {
    for (;;) {
      const first = [...pending].sort((a, b) => a[1].at - b[1].at || a[0] - b[0])[0];
      if (!first || first[1].at > target) break;
      pending.delete(first[0]); now = first[1].at; first[1].fn(now);
    }
    now = target;
  }
  return {gestures: window.CanvasTouchGestures, adapter, emit, advance};
}

test('R11S_NO_CAMERA_SECOND_FINGER_DRAINS: a canvas without a camera only retires its single tool', () => {
  const f = fixture(), plan = f.adapter('plan', 'plan');
  f.gestures.attach(plan);
  f.emit('pointerdown', 1, 0, 0, {region: 'plan'}); f.emit('pointermove', 1, 12, 0, {region: 'plan'});
  assert.equal(plan.calls.begin, 1);
  assert.doesNotThrow(() => f.emit('pointerdown', 2, 40, 0, {region: 'plan', isPrimary: false}),
    'R11S_NO_CAMERA_SECOND_FINGER_DRAINS');
  assert.equal(plan.calls.cancel, 1, 'R11S_SECOND_FINGER_CANCELS_SINGLE');
  f.emit('pointermove', 2, 80, 0, {region: 'plan'}); f.emit('pointermove', 1, 30, 0, {region: 'plan'});
  assert.equal(plan.calls.move, 1, 'R11S_NO_SINGLE_MOVE_AFTER_SECOND_FINGER');
  f.emit('pointerup', 2, 80); f.emit('pointerup', 1, 30);
  assert.deepEqual([plan.calls.end, plan.calls.begin, plan.calls.menu], [0, 1, 0], 'R11S_NO_REPLAY_AFTER_LIFT');
});
test('R11S_NO_CAMERA_PENDING_SECOND_FINGER: a two-finger tap opens no menu and replays nothing', () => {
  const f = fixture(), plan = f.adapter('plan', 'plan');
  f.gestures.attach(plan);
  f.emit('pointerdown', 1, 0, 0, {region: 'plan'});
  f.emit('pointerdown', 2, 60, 0, {region: 'plan', isPrimary: false});
  f.advance(800);
  f.emit('pointerup', 2, 60); f.emit('pointerup', 1, 0);
  assert.deepEqual([plan.calls.menu, plan.calls.begin, plan.calls.end, plan.calls.cancel], [0, 0, 0, 1],
    'R11S_NO_CAMERA_PENDING_SECOND_FINGER');
});
test('R11S_CAMERA_CANVAS_STILL_PINCHES: a canvas with a camera keeps the two-finger camera', () => {
  const f = fixture(), plan = f.adapter('plan', 'plan');
  const view = f.adapter('view', 'cv', {getCamera: () => ({zoom: 1, x: 0, y: 0}),
    setCamera(camera) { this.calls.cameras.push(JSON.parse(JSON.stringify(camera))); }});
  f.gestures.attach(plan); f.gestures.attach(view);
  f.emit('pointerdown', 1, 0, 0, {region: 'cv'}); f.emit('pointerdown', 2, 100, 0, {region: 'cv', isPrimary: false});
  f.emit('pointermove', 2, 150, 0, {region: 'cv'});
  assert.equal(view.calls.cameras.length, 1, 'R11S_CAMERA_CANVAS_STILL_PINCHES');
  assert.equal(view.calls.cameras.at(0).zoom, 1.5, 'R11S_PINCH_RATIO');
  assert.equal(plan.calls.down + plan.calls.cancel, 0, 'R11S_OTHER_CANVAS_UNTOUCHED');
});
