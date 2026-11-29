'use strict';
// Execute the shipped R13 adapter. This DOM seam does not stand in for Chromium.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ROOT = path.resolve(__dirname, '..');
const source = fs.readFileSync(process.env.GEOMETRY_Y8_R13_UI_SOURCE ||
  path.join(ROOT, 'geometry-web/reconstruction-workspace.js'), 'utf8');
const R = require('../geometry-web/reconstruction-data.js');
const K = require('../geometry-core/reconstruction-values.js');
const clone = value => JSON.parse(JSON.stringify(value));

function fixture(width = 1400) {
  let context = {}, token = 'project-a', value = R.empty(), surface = null, blocked = false;
  const listeners = new Map(), elements = new Map(), writes = [], opens = [], tabs = [], panels = [];
  let focused = null, focusedElement = null, rebuildOnTab = false;
  function element(id) {
    if (elements.has(id)) return elements.get(id);
    const handlers = new Map();
    const e = {id, value:'', hidden:false, disabled:false, open:false, isConnected:true,
      dataset:{}, textContent:'', checked:false,
      addEventListener(name, fn) { handlers.set(name, fn); },
      dispatch(name, event = {}) { return handlers.get(name)?.({target:e, ...event}); },
      querySelector(selector) { return elements.get(selector.replace(/^#/, '')) || null; },
      querySelectorAll() { return []; }, contains() { return true; },
      closest(selector) { return selector === 'button' ? e : null; },
      focus() { focused = id; focusedElement=e; }, scrollIntoView() {},
      set innerHTML(text) { this.html = text; for (const m of text.matchAll(/id="([^"]+)"/g)) element(m[1]); },
      get innerHTML() { return this.html || ''; }};
    elements.set(id, e); return e;
  }
  const pane = element('faceInspectorContent'); pane.dataset.bid = '7';
  pane.innerHTML = '<details id="rdPanel"></details>';
  element('placeSubmit').dataset.bid = '7'; element('placeOX').value = '123';
  element('placeOY').value = '-456'; element('placeOZ').value = '789';
  element('placeU').value = '+x'; element('placeV').value = '+y';
  const host = {context:()=>context, getProjectState:()=>({contextToken:token}),
    getModelOperationState:()=>({blocked}), readFeatureAttachment:()=>clone(value),
    reconstructionEdit(action, expected) {
      assert.equal(expected, token); writes.push(clone(action)); value = R.edit(value, action); return clone(value);
    }};
  const w = {innerWidth:width, GeometryReconstructionValues:K,
    addEventListener:(name, fn)=>listeners.set(name, fn),
    SpaceModelWorkspace:{openReconstruction:async (...args)=>opens.push(args)}};
  const doc = {getElementById:id=>elements.get(id) || null};
  const ui = new Function('window', 'ReferenceWorkspace', 'GeometryReconstructionData',
    'document', 'feSurf', 'fiShowTab', 'openPanel', source + '\nreturn window.ReconstructionWorkspace;')(
      w, host, R, doc, ()=>surface, name=>{
        tabs.push(name);
        // The actual fiShowTab redraws the inspector when cancelling an
        // unfinished underlay calibration. Old input elements are detached.
        if(rebuildOnTab){const value=element('placeOX').value;elements.delete('placeOX');element('placeOX').value=value;}
      }, (side)=>panels.push(side));
  ui.bindPane(pane, 7);
  const click = id => element('rdPanel').dispatch('click', {target:element(id)});
  const input = (id, text) => { element(id).value=text; return element('rdPanel').dispatch('input', {target:element(id)}); };
  const change = (id, text) => { element(id).value=text; return element('rdPanel').dispatch('change', {target:element(id)}); };
  async function ready() {
    await click('rdAdd');
    change('rdBottomUnit', 'mm'); change('rdBottomBasis', 'world-z');
    input('rdBottomNote', '本案明確的世界 Z'); input('rdBottomRaw', '-20'); await click('rdConfirmBottom');
    change('rdHeightUnit', 'cm'); input('rdHeightRaw', '250.1'); await click('rdConfirmHeight');
    return value.records.at(-1).id;
  }
  return {ui, e:element, click, input, change, ready, writes, opens, tabs, panels,
    get value() { return clone(value); }, get focused() { return focused; },
    get focusedElement() { return focusedElement; }, rebuildWhenLeavingUnderlay() { rebuildOnTab=true; },
    snapshot:()=>JSON.stringify(value),
    place(id=19) { surface={id, boundary:7}; ui.bindPane(pane, 7); },
    seed(saved) { value=clone(saved); ui.bindPane(pane, 7); },
    switchContext() { context={}; token='project-b'; value=R.empty(); },
    block() { blocked=true; }, mismatchFace() { pane.dataset.bid='8'; element('placeSubmit').dataset.bid='8'; }};
}

test('Y8 R13 unplaced room reaches the existing placement form without a write', async () => {
  const f=fixture(), id=await f.ready(), before=f.snapshot(), count=f.writes.length;
  const origin=['placeOX','placeOY','placeOZ','placeU','placeV'].map(key=>f.e(key).value);
  await f.click('rdAdopt');
  assert.deepEqual(f.tabs, ['prop'], 'Y8_R13_UNPLACED_OPENS_PLACEMENT');
  assert.equal(f.focused, 'placeOX', 'Y8_R13_PLACEMENT_FOCUS');
  assert.deepEqual(f.opens, [], 'Y8_R13_NO_UNPLACED_MODEL');
  assert.equal(f.snapshot(), before, 'Y8_R13_NAVIGATION_ATTACHMENT_BYTES');
  assert.equal(f.writes.length, count, 'Y8_R13_NAVIGATION_ZERO_HISTORY');
  assert.equal(f.e('rdSelect').value, id, 'Y8_R13_NAVIGATION_KEEPS_RECORD');
  assert.deepEqual(['placeOX','placeOY','placeOZ','placeU','placeV'].map(key=>f.e(key).value), origin,
    'Y8_R13_NAVIGATION_NO_WORLD_FRAME_GUESS');
});

test('Y8 R13 mobile placement opens the existing right panel', async () => {
  const f=fixture(390); await f.ready(); await f.click('rdAdopt');
  assert.deepEqual(f.tabs, ['prop'], 'Y8_R13_MOBILE_PLACEMENT_TAB');
  assert.deepEqual(f.panels, ['right'], 'Y8_R13_MOBILE_PLACEMENT_VISIBLE');
  assert.equal(f.focused, 'placeOX', 'Y8_R13_MOBILE_PLACEMENT_FOCUS');
});

test('Y8 R13 explicit placement return keeps the selected record and confirmed values', async () => {
  const f=fixture(), first=await f.ready(); await f.ready(); f.change('rdSelect', first);
  const before=f.snapshot(); await f.click('rdAdopt');
  assert.deepEqual(f.tabs, ['prop'], 'Y8_R13_RETURN_STARTS_FROM_PLACEMENT');
  f.place(19);
  assert.equal(f.e('rdSelect').value, first, 'Y8_R13_RETURN_NOT_LAST_RECORD');
  assert.equal(f.snapshot(), before, 'Y8_R13_RETURN_INPUT_BYTES');
  assert.equal(f.e('rdAdopt').textContent, '明選這筆資料與目前面，帶入 3D', 'Y8_R13_PLACED_ACTION');
  await f.click('rdAdopt');
  assert.deepEqual(f.opens, [[first, 19]], 'Y8_R13_EXPLICIT_SAME_RECORD_NEW_PLACEMENT');
  assert.deepEqual(R.plan(f.value, first), R.plan(JSON.parse(before), first), 'Y8_R13_CONFIRMED_PLAN_UNCHANGED');
});

test('Y8 R13 already placed room retains the original adoption path', async () => {
  const f=fixture(), id=await f.ready(); f.place(31); const before=f.snapshot(), count=f.writes.length;
  await f.click('rdAdopt');
  assert.deepEqual(f.opens, [[id,31]], 'Y8_R13_PLACED_ENTRY_UNCHANGED');
  assert.deepEqual(f.tabs, [], 'Y8_R13_NO_UNNEEDED_PLACEMENT_NAVIGATION');
  assert.equal(f.snapshot(), before); assert.equal(f.writes.length,count);
});

test('Y8 R13 unconfirmed height cannot enter either placement handoff or 3D', async () => {
  const f=fixture(); await f.click('rdAdd'); const before=f.snapshot(), count=f.writes.length;
  await f.click('rdAdopt');
  assert.deepEqual(f.tabs, [], 'Y8_R13_UNCONFIRMED_NOT_HANDED_OFF');
  assert.deepEqual(f.opens, []); assert.equal(f.snapshot(),before); assert.equal(f.writes.length,count);
});

test('Y8 R13 stale face pane cannot navigate another room placement form', async () => {
  const f=fixture(); await f.ready(); f.mismatchFace(); const before=f.snapshot(), count=f.writes.length;
  await f.click('rdAdopt');
  assert.deepEqual(f.tabs, [], 'Y8_R13_PLACEMENT_FACE_OWNER');
  assert.deepEqual(f.opens, []); assert.equal(f.snapshot(),before); assert.equal(f.writes.length,count);
});

test('Y8 R13 previous project pane cannot navigate the next project', async () => {
  const f=fixture(); await f.ready(); f.switchContext(); const before=f.snapshot(), count=f.writes.length;
  await f.click('rdAdopt');
  assert.deepEqual(f.tabs, [], 'Y8_R13_PLACEMENT_PROJECT_OWNER');
  assert.deepEqual(f.opens, []); assert.equal(f.snapshot(),before); assert.equal(f.writes.length,count);
});

test('Y8 R13 outstanding operation still blocks handoff', async () => {
  const f=fixture(); await f.ready(); f.block(); const before=f.snapshot(), count=f.writes.length;
  await f.click('rdAdopt');
  assert.deepEqual(f.tabs, [], 'Y8_R13_PLACEMENT_BUSY_OWNER');
  assert.deepEqual(f.opens, []); assert.equal(f.snapshot(),before); assert.equal(f.writes.length,count);
});

test('Y8 R13 placement focus survives the existing inspector redraw on tab change', async () => {
  const f=fixture(); await f.ready(); const old=f.e('placeOX'), before=f.snapshot();
  f.rebuildWhenLeavingUnderlay(); await f.click('rdAdopt');
  assert.deepEqual(f.tabs, ['prop'], 'Y8_R13_REDRAW_REACHES_PLACEMENT');
  assert.notEqual(f.e('placeOX'),old, 'Y8_R13_REDRAW_REPLACED_CONTROL');
  assert.equal(f.focusedElement===f.e('placeOX'),true, 'Y8_R13_FOCUS_CURRENT_PLACEMENT_INPUT');
  assert.equal(f.snapshot(),before, 'Y8_R13_REDRAW_KEEPS_CONFIRMED_DATA');
});

// L518-1 / P468-1: a saved room height whose distance basis carries a legal
// note must reach the placement form without collect() inventing an edit.
test('Y8 R13 unplaced handoff keeps a saved distance basis note without a write', async () => {
  let saved=R.edit(R.empty(), {type:'create', kind:'room-height', name:'已保存房間'});
  const id=saved.records.at(-1).id;
  saved=R.edit(saved, {type:'edit', id, fields:{
    bottom:{raw:'-20', unit:'mm', basis:{kind:'world-z', note:'本案明確的世界 Z'}},
    height:{raw:'250.1', unit:'cm', basis:{kind:'distance', note:'原始量測備註'}}}});
  saved=R.edit(saved, {type:'confirm', id, field:'bottom'});
  saved=R.edit(saved, {type:'confirm', id, field:'height'});
  R.validate(saved);
  const f=fixture(); f.seed(saved); f.change('rdSelect', id);
  const before=f.snapshot(), count=f.writes.length, confirmation=clone(f.value.records[0].fields.height.confirmation);
  assert.notEqual(confirmation, null);
  await f.click('rdAdopt');
  assert.equal(f.writes.length, count, 'Y8_R13_NOTED_DISTANCE_ZERO_HISTORY');
  assert.equal(f.snapshot(), before, 'Y8_R13_NOTED_DISTANCE_ATTACHMENT_BYTES');
  assert.deepEqual(f.value.records[0].fields.height.confirmation, confirmation, 'Y8_R13_NOTED_DISTANCE_CONFIRMATION');
  assert.deepEqual(f.tabs, ['prop'], 'Y8_R13_NOTED_DISTANCE_REACHES_PLACEMENT');
});
