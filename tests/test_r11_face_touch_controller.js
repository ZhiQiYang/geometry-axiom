/* R11 face slice: controlled-clock Node tests of the shipped touch controller
 * with two registered canvases (object canvas + face canvas). Events and DOM
 * ports are synthetic; this is not Chromium trusted input, hit-testing, OS
 * touch delivery or physical-device evidence (see canvas section P1164).
 */
'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.R11_FACE_TOUCH_SOURCE ||
  path.join(__dirname, '../geometry-web/touch-gestures.js'), 'utf8');

function fixture() {
  let now = 0, serial = 0;
  const pending = new Map(), listeners = new Map(), sheetNode = {id: 'sheet'};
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
      localPoint: (x, y) => ({x, y}), getCamera: () => ({zoom: 2, x: 4, y: 6}),
      setCamera(camera) { calls.cameras.push(JSON.parse(JSON.stringify(camera))); },
      onError(error) { throw error; }, ...extra};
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
  return {gestures: window.CanvasTouchGestures, adapter, emit, advance, sheetNode};
}

test('R11F_TWO_CANVASES_REGISTER: object and face canvases share one controller', () => {
  const f = fixture(), object = f.adapter('object', 'ocv'), face = f.adapter('face', 'fevp');
  f.gestures.attach(object);
  assert.doesNotThrow(() => f.gestures.attach(face), 'R11F_TWO_CANVASES_REGISTER');
  assert.throws(() => f.gestures.attach(f.adapter('again', 'fevp', {surface: face.surface})), /只能註冊一次/,
    'R11F_SAME_SURFACE_ONCE');
  assert.throws(() => f.gestures.attach(face), /只能註冊一次/, 'R11F_SAME_ADAPTER_ONCE');
});
test('R11F_DOWN_PICKS_ELIGIBLE_OWNER: a face DOWN opens only the face menu', () => {
  const f = fixture(), object = f.adapter('object', 'ocv'), face = f.adapter('face', 'fevp');
  f.gestures.attach(object); f.gestures.attach(face);
  f.emit('pointerdown', 1, 0, 0, {region: 'fevp'}); f.advance(500);
  assert.equal(face.calls.menu, 1, 'R11F_DOWN_PICKS_ELIGIBLE_OWNER');
  assert.equal(object.calls.down + object.calls.menu, 0, 'R11F_OTHER_CANVAS_UNTOUCHED');
  f.emit('pointerup', 1, 0, 0, {region: 'fevp'});
  f.emit('pointerdown', 1, 0, 0, {region: 'ocv'}); f.emit('pointerup', 1, 0, 0, {region: 'ocv'});
  assert.deepEqual([object.calls.begin, object.calls.end, face.calls.begin + face.calls.end], [1, 1, 0],
    'R11F_NEXT_SEQUENCE_NEW_OWNER');
});
test('R11F_NO_ELIGIBLE_OWNER: a DOWN outside every canvas is left to the page', () => {
  const f = fixture(), object = f.adapter('object', 'ocv'), face = f.adapter('face', 'fevp');
  f.gestures.attach(object); f.gestures.attach(face);
  let stopped = 0;
  f.emit('pointerdown', 1, 0, 0, {region: 'form', stopImmediatePropagation() { stopped++; }});
  f.advance(600);
  assert.equal(stopped + object.calls.down + face.calls.down + object.calls.menu + face.calls.menu, 0,
    'R11F_NO_ELIGIBLE_OWNER');
});
test('R11F_SECOND_FINGER_STAYS_WITH_OWNER: the face gesture retires its own single tool', () => {
  const f = fixture(), object = f.adapter('object', 'ocv'), face = f.adapter('face', 'fevp');
  f.gestures.attach(object); f.gestures.attach(face);
  f.emit('pointerdown', 1, 0, 0, {region: 'fevp'}); f.emit('pointermove', 1, 12, 0, {region: 'fevp'});
  assert.equal(face.calls.begin, 1);
  f.emit('pointerdown', 2, 40, 0, {region: 'fevp', isPrimary: false});
  assert.equal(face.calls.cancel, 1, 'R11F_SECOND_FINGER_STAYS_WITH_OWNER');
  f.emit('pointermove', 2, 52, 0, {region: 'fevp'});
  assert.equal(face.calls.cameras.length, 1, 'R11F_FACE_CAMERA');
  assert.equal(object.calls.cameras.length + object.calls.cancel + object.calls.down, 0, 'R11F_OBJECT_UNTOUCHED');
  f.emit('pointerup', 2, 52); f.emit('pointerup', 1, 12);
  assert.equal(face.calls.end, 0, 'R11F_NO_REPLAY_AFTER_MULTI');
});
test('R11F_ADAPTER_ZOOM_CLAMP: an adapter limit replaces the default clamp', () => {
  const f = fixture(), seen = [];
  const face = f.adapter('face', 'fevp', {getCamera: () => ({zoom: .01, x: 0, y: 0}),
    clampZoom: (zoom, from) => { seen.push([zoom, from]); return Math.max(Math.min(.02, from), Math.min(8, zoom)); }});
  f.gestures.attach(face);
  f.emit('pointerdown', 1, 0, 0, {region: 'fevp'}); f.emit('pointerdown', 2, 30, 0, {region: 'fevp', isPrimary: false});
  f.emit('pointermove', 2, 20, 0, {region: 'fevp'});
  assert.equal(seen.length, 1, 'R11F_ADAPTER_ZOOM_CLAMP');
  assert.equal(face.calls.cameras.at(-1).zoom, .01, 'R11F_OLD_ZOOM_NOT_LIFTED');
});
test('R11F_DEFAULT_ZOOM_CLAMP: an adapter without a limit keeps 0.02..8', () => {
  const f = fixture(), object = f.adapter('object', 'ocv', {getCamera: () => ({zoom: .03, x: 0, y: 0})});
  f.gestures.attach(object);
  f.emit('pointerdown', 1, 0, 0, {region: 'ocv'}); f.emit('pointerdown', 2, 30, 0, {region: 'ocv', isPrimary: false});
  f.emit('pointermove', 2, 10, 0, {region: 'ocv'});
  assert.equal(object.calls.cameras.at(-1).zoom, .02, 'R11F_DEFAULT_ZOOM_CLAMP');
});
test('R11F_OWN_SHEET_SCROLL: scrolling the owner sheet keeps its menu', () => {
  const f = fixture();
  const face = f.adapter('face', 'fevp', {sheet: () => ({contains: node => node === f.sheetNode})});
  f.gestures.attach(face);
  f.emit('pointerdown', 1, 0, 0, {region: 'fevp'}); f.advance(500);
  assert.equal(face.calls.menu, 1);
  f.emit('scroll', 0, 0, 0, {target: f.sheetNode});
  assert.equal(face.calls.cancel, 0, 'R11F_OWN_SHEET_SCROLL');
  f.emit('scroll', 0, 0, 0, {target: {id: 'page'}});
  assert.equal(face.calls.cancel, 1, 'R11F_OTHER_SCROLL_CANCELS');
});
