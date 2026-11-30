'use strict';
// Execute the shipped FaceProjection closure. The finite DOM models queued
// native close delivery; pointer, keyboard and browser task ordering need CDP.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(process.env.GEOMETRY_PROJECTION_SOURCE ||
  path.join(__dirname, '../geometry-web/app.js'), 'utf8');
const start = source.indexOf('window.FaceProjection = (() => {');
const end = source.indexOf('\n})();', start);
assert.ok(start >= 0 && end > start, 'production FaceProjection closure exists');
const projectionSource = source.slice(start, end + '\n})();'.length);
const plain = value => JSON.parse(JSON.stringify(value));
const definition = view => ({kind: 'space-boundary-plan', view, region: 'interior', wallSide: 'outside'});

function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
}

function harness() {
  const elements = new Map(), queuedCloses = [], definitions = new Map(), writes = [], calls = [];
  const pendingReads = [], notices = [], windowListeners = new Map();
  let contextId = 'original-project';
  const surfaces = [1, 2].map(id => ({id, boundary: id, origin: [0, 0, 2500], u: [1, 0, 0], v: [0, 1, 0]}));
  const loops = [{verts: [[0, 0], [4000, 0], [4000, 3000], [0, 3000]]}];
  class Element {
    constructor(tag = 'div') {
      this.tagName = tag.toUpperCase(); this.listeners = new Map(); this.open = false;
      this.value = ''; this.checked = false; this.disabled = false; this.hidden = false;
      this.textContent = ''; this.classList = {toggle() {}};
    }
    set innerHTML(text) {
      this.html = text;
      for (const match of text.matchAll(/<([a-z]+)[^>]*\bid="([^"]+)"/g)) {
        const item = new Element(match[1]); item.id = match[2]; elements.set(item.id, item);
      }
      if (this.tagName === 'SELECT') this.value = /<option value="([^"]*)"/.exec(text)?.[1] || '';
    }
    get innerHTML() { return this.html || ''; }
    setAttribute() {}
    addEventListener(type, listener) {
      const list = this.listeners.get(type) || []; list.push(listener); this.listeners.set(type, list);
    }
    dispatch(type) {
      const event = {type, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }};
      for (const listener of this.listeners.get(type) || []) listener(event);
      return event;
    }
    showModal() { this.open = true; }
    close() {
      if (!this.open) return;
      this.open = false;
      // HTMLDialogElement.close() closes now and queues the close event later.
      queuedCloses.push(() => this.dispatch('close'));
    }
    escape() { if (!this.dispatch('cancel').defaultPrevented) this.close(); }
  }
  const document = {
    getElementById: id => elements.get(id), createElement: tag => new Element(tag), addEventListener() {},
    body: {appendChild: element => elements.set(element.id, element)},
  };
  const history = {frame: {ids: new Map([[1, 'face-one'], [2, 'face-two']])}, undo: []};
  const reference = {
    context: () => ({id: contextId}), history,
    getFaceProjection: (bid, pid) => definitions.get(`${bid}/${pid}`) || null,
    setFaceProjection: (bid, pid, value) => {
      writes.push({bid, pid, value: plain(value)});
      if (value) definitions.set(`${bid}/${pid}`, plain(value)); else definitions.delete(`${bid}/${pid}`);
    },
  };
  const window = {addEventListener: (type, listener) => windowListeners.set(type, listener)};
  const sandbox = {
    window, document, ReferenceWorkspace: reference, oc: {surfs: surfaces},
    toast: message => notices.push(message),
    api: async command => {
      calls.push(command);
      const hold = pendingReads.find(item => item.command === command && !item.used);
      if (hold) { hold.used = true; hold.entered.resolve(); await hold.release.promise; }
      if (command === 'surfaces') return {ok: true, surfaces: plain(surfaces)};
      if (/^boundary [12]$/.test(command)) return {ok: true, loops: plain(loops)};
      throw Error(`unexpected source read: ${command}`);
    },
  };
  vm.runInNewContext(projectionSource, sandbox, {filename: 'FaceProjection.production.js'});
  const element = id => { assert.ok(elements.has(id), `element ${id} exists`); return elements.get(id); };
  return {
    open: (id = 1) => window.FaceProjection.open(id, id), element, writes, calls, notices,
    get queuedCloseCount() { return queuedCloses.length; },
    flushClose() { assert.ok(queuedCloses.length > 0, 'a real close invocation queued an event'); queuedCloses.shift()(); },
    flushAllCloses() { while (queuedCloses.length) queuedCloses.shift()(); },
    click(id) { const control = element(id); assert.equal(control.disabled, false, `${id} is enabled`); return control.onclick(); },
    change(id, value) { const control = element(id); assert.equal(control.disabled, false, `${id} is enabled`); control.value = value; control.onchange(); },
    selectPlan(view) {
      this.change('fpPurpose', 'space-boundary-plan'); this.change('fpView', view);
      element('fpInterior').checked = true; element('fpInterior').onchange();
    },
    saved(id = 1) { return plain(reference.getFaceProjection(id, id)); },
    seed(view) { definitions.set('1/1', definition(view)); },
    escape() { element('fpDialog').escape(); },
    replaceProject() { contextId = 'replacement-project'; },
    changeSource() { loops[0].verts[1][0] = 4100; },
    hold(command = 'surfaces') {
      const item = {command, entered: deferred(), release: deferred(), used: false}; pendingReads.push(item);
      return {entered: item.entered.promise, release: () => item.release.resolve()};
    },
  };
}

async function closeFirst(h, action) {
  if (action === 'clear') h.seed('bottom');
  await h.open();
  if (action === 'save') { h.selectPlan('bottom'); await h.click('fpApply'); }
  else if (action === 'clear') { h.change('fpPurpose', 'general'); await h.click('fpApply'); }
  else { h.selectPlan('bottom'); await h.click('fpCancel'); }
  assert.equal(h.element('fpDialog').open, false);
  assert.equal(h.queuedCloseCount, 1);
  assert.deepEqual(h.saved(), action === 'save' ? definition('bottom') : null);
}

for (const action of ['cancel', 'save', 'clear']) {
  for (const arrival of ['during-source-read', 'after-reopen']) {
    test(`old ${action} close delivered ${arrival} cannot retire the next projection session`, async () => {
      const h = harness(); await closeFirst(h, action);
      if (arrival === 'during-source-read') {
        const hold = h.hold(), opening = h.open(); await hold.entered;
        assert.equal(h.element('fpDialog').open, false, 'new open is still waiting on its real source port');
        h.flushClose(); hold.release(); await opening;
      } else { await h.open(); h.flushClose(); }
      assert.equal(h.element('fpDialog').open, true, 'the newer open survives the older close');
      h.selectPlan('top');
      assert.equal(h.element('fpApply').disabled, false, 'the newer session remains editable');
      await h.click('fpApply');
      assert.equal(h.element('fpDialog').open, false, 'the newer apply closes its own dialog');
      assert.deepEqual(h.saved(), definition('top'), 'the newer definition is actually committed');
      h.flushAllCloses();
    });
  }
}

for (const action of ['cancel', 'close-button', 'escape']) {
  test(`${action} discards only the uncommitted projection draft`, async () => {
    const h = harness(); h.seed('top'); await h.open(); h.selectPlan('bottom');
    if (action === 'escape') h.escape(); else await h.click(action === 'cancel' ? 'fpCancel' : 'fpClose');
    assert.equal(h.element('fpDialog').open, false); h.flushAllCloses();
    assert.deepEqual(h.saved(), definition('top')); assert.equal(h.writes.length, 0);
    await h.open(); assert.equal(h.element('fpView').value, 'top');
  });
}

test('Escape invalidates an in-flight apply before its delayed close event is delivered', async () => {
  const h = harness(); h.seed('top'); await h.open(); h.selectPlan('bottom');
  const hold = h.hold(), applying = h.click('fpApply'); await hold.entered;
  h.escape(); assert.equal(h.element('fpDialog').open, false); assert.equal(h.queuedCloseCount, 1);
  hold.release(); await applying;
  assert.deepEqual(h.saved(), definition('top'), 'a canceled source reply cannot commit the draft');
  assert.equal(h.writes.length, 0); h.flushAllCloses();
});

test('a newer open rejects the previous open source reply', async () => {
  const h = harness(), hold = h.hold(), first = h.open(1); await hold.entered;
  await h.open(2); hold.release(); await first;
  assert.match(h.element('fpTitle').textContent, /^面 2 /);
  h.selectPlan('bottom'); await h.click('fpApply');
  assert.deepEqual(h.saved(2), definition('bottom')); assert.equal(h.saved(1), null);
});

test('closing the old visible session cannot cancel a newer pending open', async () => {
  const h = harness(); await h.open(1);
  const hold = h.hold(), opening = h.open(2); await hold.entered;
  await h.click('fpCancel'); h.flushClose(); hold.release(); await opening;
  assert.equal(h.element('fpDialog').open, true, 'only the closing generation is retired');
  assert.match(h.element('fpTitle').textContent, /^面 2 /);
  h.selectPlan('bottom'); await h.click('fpApply');
  assert.deepEqual(h.saved(2), definition('bottom')); assert.equal(h.saved(1), null);
});

test('a replaced project rejects an old open source reply', async () => {
  const h = harness(), hold = h.hold(), opening = h.open(); await hold.entered;
  h.replaceProject(); hold.release(); await opening;
  assert.equal(h.element('fpDialog').open, false); assert.equal(h.writes.length, 0);
});

test('a changed source still rejects apply and keeps the saved definition', async () => {
  const h = harness(); h.seed('top'); await h.open(); h.selectPlan('bottom');
  const hold = h.hold(), applying = h.click('fpApply'); await hold.entered;
  h.changeSource(); hold.release(); await applying;
  assert.deepEqual(h.saved(), definition('top')); assert.equal(h.writes.length, 0);
  assert.equal(h.element('fpDialog').open, true); assert.equal(h.element('fpApply').disabled, true);
  assert.match(h.element('fpMessage').textContent, /來源面、放置或定義已變更/);
});

// #118 comment 7253022857 (app.js first quarter). Each case names the review
// item and asserts only the identity contract, not one particular repair.
function originalSpan(start, end) {
  const first = source.indexOf(start), last = source.indexOf(end, first + start.length);
  assert.ok(first >= 0 && first === source.lastIndexOf(start), `unique original app anchor: ${start}`);
  assert.ok(last > first, `original app anchor after ${start}: ${end}`);
  return source.slice(first, last);
}

test('R118_Q1_STALE_FACE_PLACEMENT_ID_MUST_NOT_REBIND: a vanished placement cannot open as its sibling', async () => {
  const elements = new Map(), writes = [];
  // Boundary 1 had placements 11 and 12; 12 is gone before its settings open.
  const surfaces = [{id: 11, boundary: 1, origin: [0, 0, 0], u: [1, 0, 0], v: [0, 1, 0]}];
  class Element {
    constructor(tag = 'div') { this.tagName = tag.toUpperCase(); this.value = ''; this.checked = false; this.disabled = false; this.hidden = false; this.textContent = ''; this.classList = {toggle() {}}; }
    set innerHTML(text) {
      this.html = text;
      for (const match of text.matchAll(/<([a-z]+)[^>]*\bid="([^"]+)"/g)) { const item = new Element(match[1]); item.id = match[2]; elements.set(item.id, item); }
      if (this.tagName === 'SELECT') this.value = /<option value="([^"]*)"/.exec(text)?.[1] || '';
    }
    get innerHTML() { return this.html || ''; }
    setAttribute() {} addEventListener() {} showModal() { this.open = true; } close() { this.open = false; }
  }
  const window = {addEventListener() {}};
  vm.runInNewContext(projectionSource, {
    window, oc: {surfs: surfaces}, toast() {},
    document: {getElementById: id => elements.get(id), createElement: tag => new Element(tag), addEventListener() {}, body: {appendChild: element => elements.set(element.id, element)}},
    ReferenceWorkspace: {context: () => ({id: 'project'}), history: {frame: {ids: new Map([[1, 'face-one']])}, undo: []},
      getFaceProjection: () => null, setFaceProjection: (bid, pid, value) => writes.push({bid, pid, value})},
    api: async command => command === 'surfaces' ? {ok: true, surfaces: plain(surfaces)} : {ok: true, loops: [{verts: [[0, 0], [10, 0], [10, 10], [0, 10]]}]},
  }, {filename: 'FaceProjection.production.js'});
  await window.FaceProjection.open(1, 12);
  for (const [id, value] of [['fpPurpose', 'space-boundary-plan'], ['fpView', 'top']]) { elements.get(id).value = value; elements.get(id).onchange(); }
  elements.get('fpInterior').checked = true; elements.get('fpInterior').onchange();
  const rebound = elements.get('fpPlacement').value === '11' && !elements.get('fpApply').disabled;
  if (!rebound) { await elements.get('fpApply').onclick(); await elements.get('fpApplyBuild').onclick(); }
  assert.ok(!rebound && writes.length === 0,
    `R118_Q1_STALE_FACE_PLACEMENT_ID_MUST_NOT_REBIND: requested placement 12 opened as placement ${elements.get('fpPlacement').value} with apply ${elements.get('fpApply').disabled ? 'disabled' : 'enabled'}`);
});

test('R118_Q1_WORK_SURFACE_REFRESH_MUST_NOT_REBIND: a vanished work surface is not replaced by the first one', async () => {
  class Select {
    constructor() { this.options = []; this.index = -1; }
    get value() { return this.index < 0 ? '' : this.options[this.index].value; }
    set value(text) { this.index = this.options.findIndex(option => option.value === String(text)); }
    set textContent(text) { this.options = []; this.index = -1; }
    appendChild(option) { option.value = String(option.value); this.options.push(option); if (this.index < 0) this.index = 0; }
  }
  const sel = new Select(), replies = [];
  const context = {
    $: id => ({workSurf: sel, newZ: {value: '0'}})[id], tool: 'rect', workSurfaces: [],
    document: {createElement: () => ({})}, syncV3PlaneControls() {}, enterEdit() {},
    api: async command => { assert.equal(command, 'surfaces'); return replies.shift(); },
  };
  vm.createContext(context);
  vm.runInContext(originalSpan('function curSurf() {', '/* 工作面的 uv 映射') +
    originalSpan('async function refreshSurfaces(current = presentationCurrent()) {', 'function syncV3PlaneControls() {'), context);
  const A = {id: 11, boundary: 11, origin: [0, 0, 0], u: [1, 0, 0], v: [0, 1, 0]};
  const B = {id: 12, boundary: 12, origin: [0, 0, 3000], u: [1, 0, 0], v: [0, 1, 0]};
  replies.push({ok: true, surfaces: [A, B]}, {ok: true, surfaces: [A]});
  await context.refreshSurfaces(() => true); sel.value = '12';
  assert.equal(context.curSurf().id, 12, 'precondition: surface 12 is the selected work surface');
  await context.refreshSurfaces(() => true); // undo/load/redeclare removed 12
  const after = context.curSurf();
  assert.ok(!(after && !after.isNew && after.id !== 12),
    `R118_Q1_WORK_SURFACE_REFRESH_MUST_NOT_REBIND: vanished surface 12 silently became surface ${after?.id}`);
});

test('R118_Q1_BLANK_NEW_SURFACE_Z_MUST_NOT_DEFAULT_TO_ZERO: a cleared height is not drawn at z=0', async () => {
  const fields = {workSurf: {value: 'new'}, newZ: {value: '0'}}, emitted = [], statuses = [];
  const context = {
    $: id => fields[id], workSurfaces: [], canvasGesture: null, AXIS_WORD: {'1,0,0': 'x', '0,1,0': 'y'},
    setStatus: text => statuses.push(text), emitLine: async line => { emitted.push(line); return true; },
    api: async command => { assert.equal(command, 'newid'); return {ok: true, surfaces: [7]}; },
  };
  vm.createContext(context);
  vm.runInContext(originalSpan('function curSurf() {', '/* 工作面的 uv 映射') +
    originalSpan('function vertsStr(pts) {', 'function fixityStr(fx) {') +
    originalSpan('async function emitNewSurface(', '/* 邊界面整體重宣告'), context);
  const outline = [[0, 0], [1000, 0], [1000, 800], [0, 800]];
  await context.emitNewSurface(outline, () => true, context.curSurf());
  assert.match(emitted[0] || '', /^surface 7 origin 0 0 0 /, 'control: an explicit 0 still creates z=0');
  emitted.length = 0; fields.newZ.value = ''; // the user cleared the height field (or badInput)
  await context.emitNewSurface(outline, () => true, context.curSurf());
  assert.equal(emitted.length, 0,
    `R118_Q1_BLANK_NEW_SURFACE_Z_MUST_NOT_DEFAULT_TO_ZERO: blank height emitted ${emitted[0]}`);
});
