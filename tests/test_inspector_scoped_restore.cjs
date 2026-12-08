/* Inspector presentation contract. Runs the product functions in Node VM.
 * The DOM below is a small test double, not a browser or an App E2E.
 * Run --mode characterize on both versions; --mode scoped-regression is the
 * red-before/green-after scope and duplicate-id contract. Default: both.
 * D53/I65: raw strings must not be corrupted and redraw is not a persistence
 * event. These tests do not choose a draftRevision storage/equality policy.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const args = process.argv.slice(2);
const valueAfter = flag => args.includes(flag) ? args[args.indexOf(flag) + 1] : null;
const mode = valueAfter('--mode') || 'all';
assert.ok(['all', 'characterize', 'scoped-regression'].includes(mode), 'unknown --mode');
const appFile = path.resolve(valueAfter('--app') || path.join(__dirname, '../geometry-web/app.js'));
const app = fs.readFileSync(appFile, 'utf8');
const start = app.indexOf('/* Rebuild only the presentation:');
const end = app.indexOf('/* DrawStyle', start);
assert.ok(start >= 0 && end > start, 'product inspector presentation section must be present');
const product = app.slice(start, end);
const legacyLookup = app.match(/^const \$ = [^\r\n]+;/m)?.[0];
assert.ok(legacyLookup, 'baseline global lookup definition must be present');
const GridRuleLines = require(path.join(path.dirname(appFile), 'grid-rule-lines.js'));
let passed = 0, failed = 0;

// Attribute/id selection, value assignment, focus and containment are the only
// DOM capabilities needed here. Unsupported selectors fail instead of guessing.
class Element {
  constructor(doc, tag = 'div', id = '', value = '') {
    this.ownerDocument = doc; this.tagName = tag.toUpperCase(); this.nodeType = 1; this.id = id;
    this.dataset = {}; this.children = []; this.parentElement = null;
    this.attrs = {}; this._value = value; this.defaultValue = value;
    this.scrollTop = 0; this.open = false; this.hidden = false; this.disabled = false;
    this.checked = false; this.options = []; this.listeners = new Map();
    this.selectionStart = null; this.selectionEnd = null; this.selectionDirection = 'none';
  }
  append(...nodes) { for (const n of nodes) { n.parentElement = this; this.children.push(n); } }
  replaceChildren(...nodes) { for (const n of this.children) n.parentElement = null; this.children = []; this.append(...nodes); }
  contains(node) { return node === this || this.children.some(n => n.contains(node)); }
  getAttribute(key) {
    if (key === 'id') return this.id || null;
    if (key.startsWith('data-')) return this.dataset[key.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] ?? null;
    return this.attrs[key] ?? null;
  }
  hasAttribute(key) { return this.getAttribute(key) !== null; }
  setAttribute(key, value) {
    if (key === 'id') this.id = String(value);
    else if (key.startsWith('data-')) this.dataset[key.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = String(value);
    else this.attrs[key] = String(value);
  }
  matches(selector) {
    return selector.split(',').some(part => {
      const s = part.trim();
      if (s.startsWith('#')) return this.id === s.slice(1);
      const match = /^([a-z]*)?((?:\[[\w-]+(?:="[^"]*")?\])*)$/.exec(s);
      assert.ok(match && s, 'unsupported DOM test selector: ' + s);
      if (match[1] && this.tagName !== match[1].toUpperCase()) return false;
      for (const attribute of match[2].matchAll(/\[([\w-]+)(?:="([^"]*)")?\]/g)) {
        if (!this.hasAttribute(attribute[1])) return false;
        if (attribute[2] !== undefined && this.getAttribute(attribute[1]) !== attribute[2]) return false;
      }
      return true;
    });
  }
  querySelectorAll(selector) {
    const result = [];
    for (const n of this.children) { if (n.matches(selector)) result.push(n); result.push(...n.querySelectorAll(selector)); }
    return result;
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest(selector) { return this.matches(selector) ? this : this.parentElement?.closest(selector) || null; }
  get value() { return this._value; }
  set value(value) {
    const text = String(value);
    this._value = this.tagName === 'SELECT' && !this.options.some(o => o.value === text) ? '' : text;
    if (this.tagName === 'INPUT' && this.selectionStart !== null) this.selectionStart = this.selectionEnd = this._value.length;
  }
  get selectedOptions() { return this.tagName === 'SELECT' ? this.options.filter(o => o.value === this.value) : undefined; }
  add(option) { this.options.push(option); }
  getClientRects() { return this.hidden || this.parentElement?.hidden ? [] : [{}]; }
  focus(options) {
    if (this.disabled || !this.getClientRects().length) return;
    this.lastFocusOptions = options; this.ownerDocument.activeElement = this;
  }
  setSelectionRange(start, end, direction = 'none') { this.selectionStart = start; this.selectionEnd = end; this.selectionDirection = direction; }
  addEventListener(name, fn) { this.listeners.set(name, [...this.listeners.get(name) || [], fn]); }
  dispatchEvent(event) { for (const fn of this.listeners.get(event.type) || []) fn(event); return true; }
}

function harness() {
  const sideEffects = [];
  const doc = { nodeType: 9, activeElement: null };
  doc.body = new Element(doc, 'body'); doc.activeElement = doc.body;
  doc.getElementById = id => doc.body.querySelector('[id="' + id + '"]');
  doc.querySelector = selector => doc.body.querySelector(selector);
  doc.querySelectorAll = selector => doc.body.querySelectorAll(selector);
  const record = name => (...args) => sideEffects.push([name, ...args]);
  const ReferenceWorkspace = {
    setFeatureAttachment: record('setFeatureAttachment'), sync: record('sync'),
    history: { undo: [], redo: [], push: record('history.push') }
  };
  const context = { document: doc, console, GridRuleLines,
    Option: function(text, value) { this.textContent = text; this.text = text; this.value = value; this.disabled = false; },
    ReferenceWorkspace, api: record('api'), apiRequest: record('apiRequest'),
    fetch: record('fetch'), localStorage: { setItem: record('localStorage.setItem') },
    sessionStorage: { setItem: record('sessionStorage.setItem') },
    CSS: { escape: value => String(value) }, structuredClone,
  };
  context.window = context;
  vm.createContext(context);
  vm.runInContext(legacyLookup + '\nglobalThis.legacyInspectorLookup = $;\n' + product, context, { filename: appFile });
  const field = (tag, id, value, data = {}) => {
    const e = new Element(doc, tag, id, value); Object.assign(e.dataset, data); return e;
  };
  const pane = (id = 'faceInspectorContent', bid = '7') => {
    const parent = new Element(doc, 'aside'); const p = field('div', id, '');
    Object.assign(p.dataset, { bid: String(bid), redrawOwner: 'boundary:' + bid,
      placement: 'placed-a', referencePage: 'page-a', calibrationPoints: 'points-a', gridIdentity: 'grid-a' });
    parent.append(p); doc.body.append(parent); return p;
  };
  return { doc, context, sideEffects, pane, field,
    capture: (p, bid = p.dataset.bid) => context.inspectorState(p, bid),
    restore: (p, state) => context.restoreInspectorState(p, state),
    reapply: (p, state) => context.reapplyInspectorFocus(p, state),
    captureDirty: p => context.captureDirtyInputs(p),
    restoreDirty: (p, state) => context.restoreDirtyInputs(p, state),
    begin: (p, input) => context.beginEdgeSubmission(p, input),
    finish: (submitted, rejected = false) => context.finishEdgeSubmission(submitted, rejected),
    // The new API is absent in the baseline. Execute the baseline's actual $
    // definition in that case so red means wrong ownership, not a missing API.
    fieldLookup: (root, id) => typeof context.inspectorField === 'function'
      ? context.inspectorField(root, id) : context.legacyInspectorLookup(id) };
}
function image(pane, doc) {
  return JSON.stringify({ dataset: pane.dataset, scroll: pane.parentElement.scrollTop, ownScroll: pane.scrollTop,
    fields: pane.querySelectorAll('[id]').map(e => [e.id, e.value, e.checked, e.open, { ...e.dataset }]),
    active: doc.activeElement?.id || '' });
}
function fixture(h, id = 'faceInspectorContent') {
  const p = h.pane(id), f = {};
  for (const name of ['tbA', 'refRoomLength', 'gridU', 'subgridN', 'placeOX', 'ulCalibLength']) {
    f[name] = h.field('input', name, 'typed-' + name); p.append(f[name]);
  }
  f.refDetails = h.field('details', 'refDetails', ''); f.refDetails.open = true;
  f.otherDetails = h.field('details', 'otherDetails', ''); f.otherDetails.open = true;
  p.append(f.refDetails, f.otherDetails);
  return { p, f };
}
function resetFields(f) { for (const e of Object.values(f)) { e.value = 'fresh-' + e.id; e.open = false; } }
function check(group, name, body) {
  if (mode !== 'all' && mode !== group) return;
  try { body(); passed++; console.log('PASS ' + group + ' ' + name); }
  catch (error) { failed++; console.log('FAIL ' + group + ' ' + name + '\n' + error.name + ': ' + error.message); }
}
const characteristic = (name, body) => check('characterize', name, body);
const regression = (name, body) => check('scoped-regression', name, body);

characteristic('CAPTURE_REQUIRES_CURRENT_BOUNDARY', () => {
  const h = harness(), p = h.pane(); p.append(h.field('input', 'refRoomLength', '1234'));
  assert.equal(h.capture(p, 8), null); assert.ok(h.capture(p, 7));
});
characteristic('NULL_SNAPSHOT_DOES_NOT_TOUCH_PRESENTATION', () => {
  const h = harness(), { p } = fixture(h); const before = image(p, h.doc);
  h.restore(p, null); h.reapply(p, null); assert.equal(image(p, h.doc), before);
});
characteristic('RAW_VALUES_KEEP_ORIGINAL_STRINGS_AND_FILTER_EXCEPTIONS', () => {
  const h = harness(), { p, f } = fixture(h);
  f.refRoomLength.value = '001234.00';
  const excluded = [h.field('input', 'refRoomEdgeLength0', '111', { roomEdgeLength: '0' }),
    h.field('textarea', 'refRoomVertices', 'a\nb'), h.field('input', 'unrelatedField', '42')];
  p.append(...excluded); const state = h.capture(p); resetFields(f);
  for (const e of excluded) e.value = 'new-source';
  h.restore(p, state);
  assert.equal(f.refRoomLength.value, '001234.00');
  for (const name of ['tbA', 'gridU', 'subgridN', 'placeOX', 'ulCalibLength']) assert.equal(f[name].value, 'typed-' + name);
  for (const e of excluded) assert.equal(e.value, 'new-source', e.id + ' stays with its existing owner');
});
characteristic('CHECKED_STATE_REMAINS_OWNED_BY_RENDERER', () => {
  const h = harness(), p = h.pane(), e = h.field('input', 'refRoomReviewed', 'on');
  e.checked = true; p.append(e); const state = h.capture(p); e.checked = false; h.restore(p, state);
  assert.equal(e.checked, false, 'this refactor does not introduce checked persistence');
});
characteristic('MODEL_PLACEMENT_CHANGE_REPLACES_PLACEMENT_DRAFT', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p);
  resetFields(f); p.dataset.placement = 'placed-b'; h.restore(p, state);
  assert.equal(f.placeOX.value, 'fresh-placeOX'); assert.equal(f.tbA.value, 'typed-tbA');
});
characteristic('FIRST_PLACEMENT_REPLACES_TIMBER_DRAFT', () => {
  const h = harness(), { p, f } = fixture(h); p.dataset.placement = 'null'; const state = h.capture(p);
  resetFields(f); p.dataset.placement = 'placed-b'; h.restore(p, state);
  assert.equal(f.tbA.value, 'fresh-tbA'); assert.equal(f.placeOX.value, 'fresh-placeOX');
});
characteristic('REFERENCE_PAGE_CHANGE_REPLACES_REFERENCE_AND_CALIBRATION', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p);
  resetFields(f); p.dataset.referencePage = 'page-b'; h.restore(p, state);
  assert.equal(f.refRoomLength.value, 'fresh-refRoomLength'); assert.equal(f.ulCalibLength.value, 'fresh-ulCalibLength');
  assert.equal(f.refDetails.open, false); assert.equal(f.otherDetails.open, true); assert.equal(f.gridU.value, 'typed-gridU');
});
characteristic('CALIBRATION_POINT_CHANGE_REPLACES_ONLY_CALIBRATION_DRAFT', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p);
  resetFields(f); p.dataset.calibrationPoints = 'points-b'; h.restore(p, state);
  assert.equal(f.ulCalibLength.value, 'fresh-ulCalibLength'); assert.equal(f.refRoomLength.value, 'typed-refRoomLength');
});
characteristic('GRID_IDENTITY_CHANGE_REPLACES_GRID_AND_SUBGRID_DRAFTS', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p);
  resetFields(f); p.dataset.gridIdentity = 'grid-b'; h.restore(p, state);
  assert.equal(f.gridU.value, 'fresh-gridU'); assert.equal(f.subgridN.value, 'fresh-subgridN');
  assert.equal(f.refRoomLength.value, 'typed-refRoomLength');
});
characteristic('MANUAL_FLAGS_KEEP_VALUES_AND_FALSE_DEFAULTS', () => {
  const h = harness(), p = h.pane(); Object.assign(p.dataset, { tbRoleManual: 'true', tbDirManual: 'false' });
  const state = h.capture(p); p.dataset.tbRoleManual = 'false'; p.dataset.tbSectionManual = 'true'; h.restore(p, state);
  assert.equal(p.dataset.tbRoleManual, 'true'); assert.equal(p.dataset.tbDirManual, 'false'); assert.equal(p.dataset.tbSectionManual, 'false');
});
characteristic('DETAILS_FOCUS_AND_BOTH_SCROLL_POSITIONS_SURVIVE_REBUILD', () => {
  const h = harness(), { p, f } = fixture(h); p.parentElement.scrollTop = 271; p.scrollTop = 83; f.refRoomLength.focus();
  const state = h.capture(p), fresh = h.field('input', 'refRoomLength', 'fresh');
  const details = h.field('details', 'refDetails', ''); p.replaceChildren(fresh, details); h.doc.activeElement = h.doc.body;
  p.parentElement.scrollTop = 0; p.scrollTop = 0; h.restore(p, state);
  assert.ok(h.doc.activeElement === fresh, 'focus returns to the rebuilt field'); assert.equal(fresh.lastFocusOptions.preventScroll, true);
  assert.equal(p.parentElement.scrollTop, 271); assert.equal(p.scrollTop, 83); assert.equal(details.open, true);
});
characteristic('FOCUS_OUTSIDE_PANE_IS_NOT_CAPTURED_OR_STOLEN', () => {
  const h = harness(), { p } = fixture(h), outside = h.field('button', 'outside', ''); h.doc.body.append(outside); outside.focus();
  const state = h.capture(p); h.restore(p, state); h.reapply(p, state); assert.ok(h.doc.activeElement === outside, 'external focus is left alone');
});
characteristic('LATE_VISIBILITY_REAPPLIES_CAPTURED_FOCUS', () => {
  const h = harness(), { p, f } = fixture(h); f.refRoomLength.focus(); const state = h.capture(p);
  const fresh = h.field('input', 'refRoomLength', 'fresh'); fresh.hidden = true; p.replaceChildren(fresh); h.doc.activeElement = h.doc.body;
  h.restore(p, state); assert.ok(h.doc.activeElement === h.doc.body, 'hidden field cannot take focus');
  fresh.hidden = false; h.reapply(p, state); assert.ok(h.doc.activeElement === fresh, 'late visibility restores focus');
});
characteristic('LATE_FOCUS_DOES_NOT_STEAL_ANOTHER_CONTROL_OR_TARGET_DISABLED_FIELD', () => {
  const h = harness(), { p, f } = fixture(h); f.refRoomLength.focus(); const state = h.capture(p);
  f.tbA.focus(); h.reapply(p, state); assert.ok(h.doc.activeElement === f.tbA, 'another control in the pane keeps focus');
  h.doc.activeElement = h.doc.body; f.refRoomLength.disabled = true; h.reapply(p, state); assert.ok(h.doc.activeElement === h.doc.body, 'disabled field cannot take focus');
  f.refRoomLength.disabled = false; f.refRoomLength.hidden = true; h.reapply(p, state); assert.ok(h.doc.activeElement === h.doc.body, 'hidden field cannot take focus');
});
characteristic('MISSING_FIELDS_ARE_NOT_RECREATED', () => {
  const h = harness(), { p } = fixture(h), state = h.capture(p); p.replaceChildren(); h.restore(p, state); h.reapply(p, state);
  assert.equal(p.children.length, 0);
});
characteristic('NATIVE_ROLLBACK_RETAINS_UNAVAILABLE_TYPED_REFERENCE', () => {
  const h = harness(), p = h.pane(), value = 'at-line rule 3 2 1 0 0 u 0';
  const select = h.field('select', 'tbAnchor', value); select.add(new h.context.Option('原子線', value)); p.append(select);
  const state = h.capture(p), replacement = h.field('select', 'tbAnchor', ''); p.replaceChildren(replacement); h.restore(p, state);
  assert.equal(replacement.value, value); assert.equal(replacement.options.length, 1);
  assert.equal(replacement.options[0].textContent, '原子線（等待原生核對）'); assert.equal(replacement.options[0].disabled, true);
});
characteristic('TWO_PANES_WITH_SAME_ID_RESTORE_INDEPENDENTLY', () => {
  const h = harness(), main = h.pane('inspectorContent'), face = h.pane('faceInspectorContent');
  const a = h.field('input', 'placeOX', '123'), b = h.field('input', 'placeOX', '456'); main.append(a); face.append(b);
  const sa = h.capture(main), sb = h.capture(face); a.value = '1'; b.value = '2'; h.restore(face, sb); h.restore(main, sa);
  assert.equal(a.value, '123'); assert.equal(b.value, '456');
});
characteristic('REDRAW_HAS_NO_PERSISTENCE_HISTORY_OR_INPUT_EVENT_SIDE_EFFECT', () => {
  const h = harness(), { p, f } = fixture(h);
  for (const e of Object.values(f)) for (const type of ['input', 'change']) e.addEventListener(type, () => h.sideEffects.push(type));
  const state = h.capture(p); h.restore(p, state); h.reapply(p, state);
  assert.deepEqual(h.sideEffects, []); assert.deepEqual(h.context.ReferenceWorkspace.history.undo, []);
  assert.deepEqual(h.context.ReferenceWorkspace.history.redo, []);
});

regression('CROSS_PANE_RESTORE_CANNOT_WRITE_DRAFTS_FLAGS_DETAILS_SCROLL_OR_FOCUS', () => {
  const h = harness(), a = fixture(h, 'inspectorContent'), b = fixture(h, 'faceInspectorContent');
  a.p.dataset.tbRoleManual = 'true'; a.p.parentElement.scrollTop = 500; a.p.scrollTop = 80; a.f.refRoomLength.focus();
  const state = h.capture(a.p); resetFields(b.f); b.p.parentElement.scrollTop = 19; b.p.scrollTop = 23; h.doc.activeElement = h.doc.body;
  const before = image(b.p, h.doc); h.restore(b.p, state); assert.equal(image(b.p, h.doc), before);
});
regression('SAME_PANE_DIFFERENT_BOUNDARY_REJECTS_OLD_SNAPSHOT', () => {
  const h = harness(), { p, f } = fixture(h); f.refRoomLength.focus(); const state = h.capture(p);
  p.dataset.bid = '8'; resetFields(f); h.doc.activeElement = h.doc.body; const before = image(p, h.doc);
  h.restore(p, state); h.reapply(p, state); assert.equal(image(p, h.doc), before);
});
regression('LATE_FOCUS_CANNOT_CROSS_PANE', () => {
  const h = harness(), a = fixture(h, 'inspectorContent'), b = fixture(h, 'faceInspectorContent');
  a.f.refRoomLength.focus(); const state = h.capture(a.p); h.doc.activeElement = h.doc.body;
  h.reapply(b.p, state); assert.ok(h.doc.activeElement === h.doc.body, 'late focus must not cross panes');
});
function duplicateError(error, pane, id) {
  return error instanceof Error || error?.name === 'Error'
    ? String(error.message).includes(pane.id) && String(error.message).includes(id) : false;
}
for (const tag of ['input', 'details', 'button']) {
  regression('CAPTURE_REJECTS_DUPLICATE_' + tag.toUpperCase() + '_IDS', () => {
    const h = harness(), { p } = fixture(h), id = 'refDuplicate';
    const duplicate = h.field(tag, id, 'second');
    if (tag === 'input') { duplicate.hidden = true; duplicate.disabled = true; }
    p.append(h.field(tag, id, 'first'), duplicate); const before = image(p, h.doc);
    assert.throws(() => h.capture(p), error => duplicateError(error, p, id));
    assert.equal(image(p, h.doc), before);
  });
}
regression('CAPTURE_REJECTS_CHILD_REUSING_ITS_PANE_ROOT_ID', () => {
  const h = harness(), { p } = fixture(h); p.append(h.field('input', p.id, 'child-value'));
  const before = image(p, h.doc);
  assert.throws(() => h.capture(p), error => duplicateError(error, p, p.id));
  assert.equal(image(p, h.doc), before);
});
regression('RESTORE_PREFLIGHT_REJECTS_DUPLICATE_TARGET_WITHOUT_PARTIAL_WRITE', () => {
  const h = harness(), { p, f } = fixture(h); p.dataset.tbRoleManual = 'true'; const state = h.capture(p);
  resetFields(f); p.dataset.tbRoleManual = 'false'; p.append(h.field('input', 'refRoomLength', 'second'));
  const before = image(p, h.doc);
  assert.throws(() => h.restore(p, state), error => duplicateError(error, p, 'refRoomLength'));
  assert.equal(image(p, h.doc), before, 'validation precedes flags and every field write');
});
regression('RESTORE_PREFLIGHT_REJECTS_DUPLICATE_DETAILS_WITHOUT_PARTIAL_WRITE', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p); resetFields(f);
  p.append(h.field('details', 'refDetails', '')); const before = image(p, h.doc);
  assert.throws(() => h.restore(p, state), error => duplicateError(error, p, 'refDetails'));
  assert.equal(image(p, h.doc), before);
});
regression('LATE_FOCUS_REJECTS_AMBIGUOUS_TARGET_WITHOUT_MOVING_FOCUS', () => {
  const h = harness(), { p, f } = fixture(h); f.refRoomLength.focus(); const state = h.capture(p);
  p.append(h.field('input', 'refRoomLength', 'second')); h.doc.activeElement = h.doc.body;
  assert.throws(() => h.reapply(p, state), error => duplicateError(error, p, 'refRoomLength'));
  assert.ok(h.doc.activeElement === h.doc.body, 'ambiguous target cannot receive focus');
});

function edgeFixture(h, paneId = 'faceInspectorContent', defaultValue = '100') {
  const p = h.pane(paneId), e = h.field('input', 'edgeLength0', defaultValue, { edgeLen: '0' });
  p.append(e); return { p, e };
}
characteristic('DIRTY_EDGE_REBUILD_PRESERVES_TYPED_VALUE_AND_FOCUS', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '00123'; e.focus(); const state = h.captureDirty(p);
  const fresh = h.field('input', e.id, '100', { edgeLen: '0' }); p.replaceChildren(fresh); h.doc.activeElement = h.doc.body;
  h.restoreDirty(p, state); assert.equal(fresh.value, '00123'); assert.ok(h.doc.activeElement === fresh, 'dirty edge regains focus');
});
characteristic('DIRTY_EDGE_MODEL_CHANGE_WINS_AND_CLEAN_FIELDS_ARE_NOT_DIRTY', () => {
  const h = harness(), { p, e } = edgeFixture(h); const clean = h.captureDirty(p); e.value = '999'; h.restoreDirty(p, clean);
  assert.equal(e.value, '999', 'clean field creates no saved edit');
  e.value = '123'; const dirty = h.captureDirty(p); const fresh = h.field('input', e.id, '200', { edgeLen: '0' });
  p.replaceChildren(fresh); h.restoreDirty(p, dirty); assert.equal(fresh.value, '200', 'changed model length replaces old draft');
});
characteristic('DIRTY_EDGE_NEW_KEYSTROKE_DURING_COMMIT_SURVIVES_APPLIED_PENDING', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '120'; h.begin(p, e); e.value = '130'; e.dataset.edgeRevision = 'later';
  const state = h.captureDirty(p), fresh = h.field('input', e.id, '120', { edgeLen: '0' }); p.replaceChildren(fresh);
  h.restoreDirty(p, state); assert.equal(fresh.value, '130'); assert.equal(fresh.dataset.edgePending, '120');
  assert.equal(fresh.dataset.edgeRevision, 'later'); assert.ok(fresh.dataset.edgeSubmission, 'in-flight identity travels with the dirty field');
});
characteristic('EDGE_FINISH_FOLLOWS_REBUILT_FIELD_WITH_SAME_OWNER_AND_SUBMISSION', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '120'; const token = h.begin(p, e), state = h.captureDirty(p);
  const fresh = h.field('input', e.id, '100', { edgeLen: '0' }); p.replaceChildren(fresh); h.restoreDirty(p, state);
  assert.equal(h.finish(token, true), true); assert.equal(fresh.value, '100');
  assert.equal(fresh.dataset.edgePending, undefined); assert.equal(fresh.dataset.edgeSubmission, undefined);
});
characteristic('EDGE_FINISH_REJECTION_DOES_NOT_ERASE_NEWER_TYPING', () => {
  const h = harness(), { p, e } = edgeFixture(h); h.context.trackEdgeInput(e);
  e.value = '120'; e.dispatchEvent({ type: 'input' }); const token = h.begin(p, e);
  e.value = '130'; e.dispatchEvent({ type: 'input' }); assert.equal(h.finish(token, true), true); assert.equal(e.value, '130');
});
characteristic('EDGE_FINISH_REJECTS_CHANGED_OWNER_AND_NEWER_SUBMISSION', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '120'; const old = h.begin(p, e);
  e.value = '130'; const current = h.begin(p, e); const before = image(p, h.doc);
  assert.equal(h.finish(old, true), false); assert.equal(image(p, h.doc), before, 'late earlier rejection must not erase a newer submission');
  p.dataset.redrawOwner = 'boundary:8'; assert.equal(h.finish(current, true), false); assert.equal(e.value, '130');
});
characteristic('EDGE_SUBMISSIONS_WITH_SAME_IDS_IN_TWO_PANES_STAY_INDEPENDENT', () => {
  const h = harness(), a = edgeFixture(h, 'inspectorContent'), b = edgeFixture(h, 'faceInspectorContent');
  a.e.value = '120'; b.e.value = '230'; const ta = h.begin(a.p, a.e), tb = h.begin(b.p, b.e);
  assert.equal(h.finish(tb, true), true); assert.equal(b.e.value, '100'); assert.equal(a.e.value, '120');
  assert.equal(h.finish(ta, false), true); assert.equal(a.e.value, '120');
});
characteristic('MAIN_DIRTY_AND_SUBMISSION_WORK_WITHOUT_BID_DATASET', () => {
  const h = harness(), { p, e } = edgeFixture(h, 'inspectorContent'); delete p.dataset.bid;
  e.value = '120'; const token = h.begin(p, e), state = h.captureDirty(p);
  const fresh = h.field('input', e.id, '100', { edgeLen: '0' }); p.replaceChildren(fresh);
  h.restoreDirty(p, state); assert.equal(fresh.value, '120'); assert.equal(h.finish(token, false), true);
  assert.equal(fresh.dataset.edgeSubmission, undefined); assert.equal(p.dataset.bid, undefined);
});
characteristic('INSPECTOR_FIELD_RETURNS_NULL_FOR_ABSENT_FIELD', () => {
  const h = harness(), p = h.pane(); assert.equal(h.fieldLookup(p, 'field-not-present'), null);
});
regression('INSPECTOR_FIELD_CANNOT_SELECT_SAME_ID_FROM_ANOTHER_PANE', () => {
  const h = harness(), a = h.pane('inspectorContent'), b = h.pane('faceInspectorContent');
  const first = h.field('input', 'placeOX', 'first'), second = h.field('input', 'placeOX', 'second');
  a.append(first); b.append(second);
  assert.ok(h.fieldLookup(b, 'placeOX') === second, 'explicit pane must select its own field');
  b.replaceChildren(); assert.equal(h.fieldLookup(b, 'placeOX'), null, 'missing local field must not fall back to another pane');
});
regression('INSPECTOR_FIELD_REJECTS_AMBIGUOUS_LOCAL_ID', () => {
  const h = harness(), p = h.pane(); p.append(h.field('input', 'placeOX', 'first'), h.field('input', 'placeOX', 'second'));
  assert.throws(() => h.fieldLookup(p, 'placeOX'), error => duplicateError(error, p, 'placeOX'));
});
regression('INSPECTOR_FIELD_REJECTS_CHILD_REUSING_ITS_PANE_ROOT_ID', () => {
  const h = harness(), p = h.pane(); p.append(h.field('input', p.id, 'child-value'));
  assert.throws(() => h.fieldLookup(p, p.id), error => duplicateError(error, p, p.id));
});
regression('INSPECTOR_FIELD_REJECTS_DOCUMENT_AS_A_PANE', () => {
  const h = harness(), p = h.pane(); p.append(h.field('input', 'placeOX', '123'));
  for (const root of [h.doc, { ...h.doc }]) {
    assert.throws(() => h.fieldLookup(root, 'placeOX'), error => error?.name === 'Error',
      'neither the current document nor another Document is a pane scope');
  }
});
regression('DIRTY_EDGE_SNAPSHOT_CANNOT_CROSS_PANES_WITH_SAME_REDRAW_OWNER', () => {
  const h = harness(), a = edgeFixture(h, 'inspectorContent'), b = edgeFixture(h, 'faceInspectorContent');
  a.e.value = '123'; a.e.focus(); const state = h.captureDirty(a.p); h.doc.activeElement = h.doc.body; const before = image(b.p, h.doc);
  h.restoreDirty(b.p, state); assert.equal(image(b.p, h.doc), before);
});
regression('DIRTY_EDGE_SNAPSHOT_REJECTS_CHANGED_BOUNDARY_EVEN_IF_OWNER_STRING_MATCHES', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; const state = h.captureDirty(p);
  p.dataset.bid = '8'; e.value = '100'; const before = image(p, h.doc); h.restoreDirty(p, state); assert.equal(image(p, h.doc), before);
});
regression('DIRTY_EDGE_CAPTURE_REJECTS_DUPLICATE_IDS', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; p.append(h.field('input', e.id, '456', { edgeLen: '1' }));
  assert.throws(() => h.captureDirty(p), error => duplicateError(error, p, e.id));
});
regression('DIRTY_EDGE_RESTORE_PREFLIGHT_REJECTS_DUPLICATES_WITHOUT_WRITES', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; const state = h.captureDirty(p); e.value = '100';
  p.append(h.field('input', e.id, '100', { edgeLen: '1' })); const before = image(p, h.doc);
  assert.throws(() => h.restoreDirty(p, state), error => duplicateError(error, p, e.id)); assert.equal(image(p, h.doc), before);
});
regression('EDGE_SUBMISSION_REJECTS_INPUT_OWNED_BY_ANOTHER_PANE', () => {
  const h = harness(), a = edgeFixture(h, 'inspectorContent'), b = edgeFixture(h, 'faceInspectorContent');
  b.e.value = '123'; const before = JSON.stringify(b.e.dataset); let token = null, rejected = false;
  try { token = h.begin(a.p, b.e); } catch (error) { rejected = error?.name === 'Error'; }
  assert.ok(rejected || !token, 'foreign input cannot receive an accepted submission token');
  assert.equal(JSON.stringify(b.e.dataset), before, 'rejection precedes writing pending value, revision or submission id');
});
regression('EDGE_FINISH_REJECTS_CHANGED_BOUNDARY_EVEN_IF_OWNER_STRING_MATCHES', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; const token = h.begin(p, e);
  p.dataset.bid = '8'; const before = image(p, h.doc), dataset = JSON.stringify(e.dataset);
  assert.equal(h.finish(token, true), false); assert.equal(image(p, h.doc), before); assert.equal(JSON.stringify(e.dataset), dataset);
});
regression('EDGE_FINISH_REJECTS_DUPLICATE_TARGET_WITHOUT_WRITES', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; const token = h.begin(p, e);
  p.append(h.field('input', e.id, '456', { edgeLen: '1' })); const before = image(p, h.doc), dataset = JSON.stringify(e.dataset);
  assert.throws(() => h.finish(token, true), error => duplicateError(error, p, e.id));
  assert.equal(image(p, h.doc), before); assert.equal(JSON.stringify(e.dataset), dataset);
});
console.log(JSON.stringify({ suite: 'inspector-scoped-restore', mode, passed, failed,
  draftRevisionPolicy: 'not asserted; no durable draft lifecycle in this VM suite' }));
process.exitCode = failed ? 1 : 0;
