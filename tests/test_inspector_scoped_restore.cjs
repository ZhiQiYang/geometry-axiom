/* Inspector presentation contract. Runs the product functions in Node VM.
 * The DOM below is a small test double, not a browser or an App E2E.
 * Run --mode characterize on both versions; --mode scoped-regression is the
 * red-before/green-after scope and duplicate-id contract. Default: both.
 * D56 (公理層.md:1169-1176, LF): raw input is kept as typed. The axioms do not
 * say how an inspector redraws, focuses or guards ids; the rest is an
 * engineering choice. A same-pane duplicate id is a renderer defect: write
 * paths refuse it; a redraw skips only what needs the ambiguous id, keeps
 * every unique draft, does not throw, and shows the defect in the existing
 * field-error block and error toast. A redraw that keeps the pane's fields
 * re-arms the edge inputs it disarmed.
 * While any id in a pane is duplicated the pane sends no write, whichever id
 * the handler reads (the form can look normal and hold another value). An id
 * whose copies include one form control still names that control, so its
 * draft is written back. Two controls are contested: their contents are held,
 * shown until the user edits that field, and keep the pane closed.
 * These tests do not choose a draftRevision storage/equality policy.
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
// Product code outside the presentation section that a redraw runs before it
// rebuilds the pane.
const draftStart = app.indexOf('const faceProjectionDrafts = new WeakMap();');
const draftEnd = app.indexOf('function renderFaceLayers(', draftStart);
assert.ok(draftStart >= 0 && draftEnd > draftStart, 'product projection draft reader must be present');
const projectionDraftSource = app.slice(draftStart, draftEnd);
const outsideSection = app.slice(0, start) + app.slice(end);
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
  prepend(...nodes) { for (const n of nodes) n.parentElement = this; this.children.unshift(...nodes); }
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
      if (s.startsWith('.')) return String(this.className || '').split(/\s+/).includes(s.slice(1));
      const match = /^([a-z]*)?((?:(?::not\()?\[[\w-]+(?:="[^"]*")?\]\)?)*)$/.exec(s);
      assert.ok(match && s, 'unsupported DOM test selector: ' + s);
      if (match[1] && this.tagName !== match[1].toUpperCase()) return false;
      for (const attribute of match[2].matchAll(/(:not\()?\[([\w-]+)(?:="([^"]*)")?\]/g)) {
        const has = this.hasAttribute(attribute[2]) && (attribute[3] === undefined || this.getAttribute(attribute[2]) === attribute[3]);
        if (has === !!attribute[1]) return false;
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
  remove() { const p = this.parentElement; if (p) { p.children.splice(p.children.indexOf(this), 1); this.parentElement = null; } }
  removeAttribute(key) { if (key.startsWith('data-')) delete this.dataset[key.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase())]; else delete this.attrs[key]; }
  set innerHTML(html) { assert.equal(html, '', 'this double only empties a pane'); this.replaceChildren(); }
  get innerHTML() { return this.children.length ? '<children>' : ''; }
}

function harness() {
  const sideEffects = [];
  const doc = { nodeType: 9, activeElement: null };
  doc.body = new Element(doc, 'body'); doc.activeElement = doc.body;
  doc.getElementById = id => doc.body.querySelector('[id="' + id + '"]');
  doc.createElement = tag => new Element(doc, tag);
  doc.querySelector = selector => doc.body.querySelector(selector);
  doc.querySelectorAll = selector => doc.body.querySelectorAll(selector);
  // Capture-phase listeners on the document. The baseline registers none.
  const captured = [];
  doc.addEventListener = (type, fn, capture) => captured.push([type, fn, capture]);
  // Deliver an event as the browser does: document capture first, then the
  // target's own listeners unless a capture listener stopped it.
  const deliver = (type, target) => {
    const event = { type, target, prevented: false, stopped: false,
      preventDefault() { this.prevented = true; }, stopImmediatePropagation() { this.stopped = true; } };
    for (const [name, fn, capture] of captured) if (name === type && capture === true && !event.stopped) fn(event);
    if (!event.stopped) target.dispatchEvent(event);
    return event;
  };
  const record = name => (...args) => sideEffects.push([name, ...args]);
  const ReferenceWorkspace = {
    setFeatureAttachment: record('setFeatureAttachment'), sync: record('sync'),
    history: { undo: [], redo: [], push: record('history.push') }
  };
  const errors = [], toasts = [];
  const context = { document: doc, toast: (message, type = 'error') => toasts.push([message, type]), console: { ...console, error: (...args) => errors.push(args.join(' ')) }, GridRuleLines,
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
  return { doc, context, sideEffects, errors, toasts, pane, field, deliver, captured,
    // The baseline has no write gate: every write goes through. Answer that, so a
    // red test says 'this write was allowed', not 'the function is missing'.
    allowed: p => typeof context.inspectorWriteAllowed === 'function' ? context.inspectorWriteAllowed(p) : true,
    capture: (p, bid = p.dataset.bid) => context.inspectorState(p, bid),
    restore: (p, state) => context.restoreInspectorState(p, state),
    reapply: (p, state) => context.reapplyInspectorFocus(p, state),
    captureDirty: p => context.captureDirtyInputs(p),
    restoreDirty: (p, state) => context.restoreDirtyInputs(p, state),
    begin: (p, input) => context.beginEdgeSubmission(p, input),
    // The duplicate notice is shown after the redraw; flush it synchronously.
    notice: p => { if (typeof context.showInspectorDuplicates === 'function') context.showInspectorDuplicates(p);
      return p.querySelector('[data-inspector-duplicate]'); },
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
function noticeNames(h, p, id, values = []) {
  const note = h.notice(p);
  assert.ok(note, 'the duplicate is shown in its pane');
  assert.ok(h.errors.some(line => line.includes('INSPECTOR_DUPLICATE_ID') && line.includes(p.id) && line.includes(id)), 'the defect is logged');
  assert.equal(note.id, '', 'the notice has no id, so it can never become a draft or a duplicate');
  assert.equal(note.getAttribute('role'), 'alert');
  assert.equal(note.className, 'grid-field-error', 'the existing field-error block, not a new presentation');
  assert.ok(String(note.textContent).includes(id), 'notice names ' + id + ': ' + note.textContent);
  for (const value of values) assert.ok(String(note.textContent).includes('「' + value + '」'), 'notice keeps raw ' + value + ': ' + note.textContent);
}
// A refused lookup leaves both copies as they are: the notice names the id and claims no unwritten content.
const nothingLost = (h, p) => assert.ok(!String(h.notice(p).textContent).includes('沒有寫回'), 'a refused lookup lost nothing');
const savedIds = state => [...state.drafts.map(([key]) => key.id), ...state.details.map(([key]) => key.id), state.focus?.id].filter(Boolean);
for (const tag of ['input', 'details', 'button']) {
  regression('CAPTURE_SKIPS_ONLY_DUPLICATE_' + tag.toUpperCase() + '_IDS_AND_REPORTS_THEM', () => {
    const h = harness(), { p, f } = fixture(h), id = 'refDuplicate';
    const first = h.field(tag, id, 'first'), duplicate = h.field(tag, id, 'second');
    if (tag === 'input') { duplicate.hidden = true; duplicate.disabled = true; }
    p.append(first, duplicate); first.focus(); const before = image(p, h.doc);
    let state; assert.doesNotThrow(() => { state = h.capture(p); });
    assert.equal(image(p, h.doc), before, 'capture writes nothing');
    assert.ok(!savedIds(state).includes(id), 'neither copy supplies a draft, details state or focus');
    for (const name of ['tbA', 'refRoomLength', 'gridU', 'subgridN', 'placeOX', 'ulCalibLength'])
      assert.ok(state.drafts.some(([key, value]) => key.id === name && value === f[name].value), name + ' is still captured');
    assert.ok(state.details.some(([key]) => key.id === 'refDetails'), 'unique details are still captured');
    noticeNames(h, p, id, tag === 'input' ? ['first', 'second'] : []);
  });
}
regression('CAPTURE_SKIPS_CHILD_REUSING_ITS_PANE_ROOT_ID_AND_REPORTS_IT', () => {
  const h = harness(), { p } = fixture(h); p.append(h.field('input', p.id, 'child-value'));
  const before = image(p, h.doc); let state;
  assert.doesNotThrow(() => { state = h.capture(p); });
  assert.equal(image(p, h.doc), before); assert.ok(!savedIds(state).includes(p.id));
  assert.equal(state.drafts.length, 6); noticeNames(h, p, p.id);
  nothingLost(h, p); // not a draft field: an ordinary redraw would not have written it back either
});
regression('RESTORE_WRITES_UNIQUE_FIELDS_AND_LEAVES_DUPLICATE_TARGET_UNWRITTEN', () => {
  const h = harness(), { p, f } = fixture(h); p.dataset.tbRoleManual = 'true'; const state = h.capture(p);
  resetFields(f); p.dataset.tbRoleManual = 'false'; const second = h.field('input', 'refRoomLength', 'second'); p.append(second);
  assert.doesNotThrow(() => h.restore(p, state));
  assert.equal(f.refRoomLength.value, 'fresh-refRoomLength', 'first copy is not written');
  assert.equal(second.value, 'second', 'second copy is not written');
  for (const name of ['tbA', 'gridU', 'subgridN', 'placeOX', 'ulCalibLength']) assert.equal(f[name].value, 'typed-' + name);
  assert.equal(f.refDetails.open, true); assert.equal(p.dataset.tbRoleManual, 'true');
  noticeNames(h, p, 'refRoomLength', ['typed-refRoomLength']);
});
regression('RESTORE_LEAVES_DUPLICATE_DETAILS_UNWRITTEN_AND_RESTORES_THE_REST', () => {
  const h = harness(), { p, f } = fixture(h), state = h.capture(p); resetFields(f);
  const second = h.field('details', 'refDetails', ''); p.append(second);
  assert.doesNotThrow(() => h.restore(p, state));
  assert.equal(f.refDetails.open, false); assert.equal(second.open, false); assert.equal(f.otherDetails.open, true);
  assert.equal(f.tbA.value, 'typed-tbA'); noticeNames(h, p, 'refDetails');
});
regression('LATE_FOCUS_SKIPS_AMBIGUOUS_TARGET_WITHOUT_THROWING', () => {
  const h = harness(), { p, f } = fixture(h); f.refRoomLength.focus(); const state = h.capture(p);
  p.append(h.field('input', 'refRoomLength', 'second')); h.doc.activeElement = h.doc.body;
  assert.doesNotThrow(() => h.reapply(p, state));
  assert.ok(h.doc.activeElement === h.doc.body, 'ambiguous target cannot receive focus');
});
regression('DUPLICATE_REPORTS_IN_ONE_REDRAW_SHARE_ONE_NOTICE', () => {
  const h = harness(), { p, f } = fixture(h); const state = h.capture(p); resetFields(f);
  p.append(h.field('input', 'tbA', 'second'), h.field('details', 'refDetails', ''));
  h.restore(p, state); h.reapply(p, state);
  noticeNames(h, p, 'tbA', ['typed-tbA']); noticeNames(h, p, 'refDetails');
  assert.equal(p.querySelectorAll('[data-inspector-duplicate]').length, 1);
  assert.equal(h.notice(p), p.children[0], 'the notice leads the pane');
});
regression('REBUILD_THAT_REMOVED_AN_EMPTY_DUPLICATE_SHOWS_NO_STALE_NOTICE', () => {
  const h = harness(), { p } = fixture(h), stray = h.field('button', 'refDuplicate', '');
  p.append(h.field('button', 'refDuplicate', ''), stray); h.capture(p);
  p.children.splice(p.children.indexOf(stray), 1);
  assert.equal(h.notice(p), null, 'nothing was lost and the duplicate is gone');
  const typed = h.field('input', 'tbA', 'second'); p.append(typed); h.capture(p);
  p.children.splice(p.children.indexOf(typed), 1);
  assert.ok(h.notice(p), 'raw input that was not placed is still shown after the rebuild');
});
regression('CLEAN_REDRAW_REPORTS_NOTHING', () => {
  const h = harness(), { p, f } = fixture(h); const state = h.capture(p); resetFields(f); h.restore(p, state);
  assert.equal(h.notice(p), null); assert.deepEqual(h.toasts, []);
});
regression('DUPLICATE_IS_ANNOUNCED_BY_ONE_ERROR_TOAST_UNTIL_A_CLEAN_REDRAW', () => {
  const h = harness(), { p } = fixture(h), second = h.field('button', 'refDuplicate', ''); p.append(h.field('button', 'refDuplicate', ''), second);
  h.capture(p); const note = h.notice(p);
  assert.deepEqual(h.toasts, [[note.textContent, 'error']], 'the existing error toast carries the same text');
  // The rebuild removes the block; the same defect on the next redraw shows the block again, not a second toast.
  note.remove(); h.capture(p);
  assert.ok(h.notice(p), 'the block is shown again'); assert.equal(h.toasts.length, 1, 'the same defect is not toasted on every redraw');
  // A clean redraw ends it. If the defect comes back it is announced again.
  h.notice(p).remove(); second.remove();
  h.capture(p); assert.equal(h.notice(p), null); assert.equal(h.toasts.length, 1);
  p.append(second); h.capture(p); assert.ok(h.notice(p)); assert.equal(h.toasts.length, 2);
});
// B3. Only a form control can hold or take a value: a stray element with the
// same id does not make the user's field ambiguous.
function rebuilt(h, p, tag, id, value, data = {}) {
  const fresh = h.field(tag, id, value, data); h.notice(p)?.remove();
  for (const old of p.querySelectorAll('[id="' + id + '"]')) old.remove();
  p.append(fresh); return fresh;
}
for (const [when, strayAfterRebuild] of [['BEFORE_THE_REDRAW', false], ['MADE_BY_EVERY_REBUILD', true]]) {
  regression('DRAFT_IS_WRITTEN_BACK_WHEN_THE_OTHER_COPY_OF_ITS_ID_IS_NOT_A_CONTROL_' + when, () => {
    const h = harness(), { p, f } = fixture(h); f.placeOX.value = '2600';
    if (!strayAfterRebuild) p.append(h.field('span', 'placeOX', ''));
    const state = h.capture(p);
    assert.ok(state.drafts.some(([key, value]) => key.id === 'placeOX' && value === '2600'), 'the only control with this id supplies its draft');
    const fresh = rebuilt(h, p, 'input', 'placeOX', '0');
    if (strayAfterRebuild) p.append(h.field('span', 'placeOX', ''));
    h.restore(p, state);
    assert.equal(fresh.value, '2600', 'the typed value is written back, not replaced by the model value');
    if (strayAfterRebuild) { noticeNames(h, p, 'placeOX'); nothingLost(h, p); assert.equal(h.allowed(p), false, 'the defect is still there: no write'); }
    else { assert.equal(h.notice(p), null, 'the stray is gone and nothing was lost'); assert.equal(h.allowed(p), true); }
  });
}
regression('TWO_CONTROLS_WITH_ONE_ID_ARE_HELD_SHOWN_AND_CLOSE_THE_PANE_UNTIL_THE_USER_EDITS_THE_FIELD', () => {
  const h = harness(), { p, f } = fixture(h); f.tbA.value = '41';
  p.append(h.field('input', 'tbA', '999')); const state = h.capture(p);
  assert.ok(!savedIds(state).includes('tbA'), 'neither control supplies the draft');
  const fresh = rebuilt(h, p, 'input', 'tbA', '27'); h.restore(p, state);
  assert.equal(fresh.value, '27', 'neither candidate is written: the field shows what the rebuild produced');
  noticeNames(h, p, 'tbA', ['41', '999']);
  assert.equal(fresh.getAttribute('aria-invalid'), 'true', 'the field is marked as waiting for the user');
  assert.equal(h.allowed(p), false, 'the form cannot be sent with a value the user did not choose');
  assert.ok(h.errors.some(line => line.includes('INSPECTOR_WRITE_REFUSED') && line.includes(p.id)));
  assert.ok(h.toasts.at(-1)[0].includes('沒有送出') && h.toasts.at(-1)[0].includes('「41」') && h.toasts.at(-1)[1] === 'error', 'a refused write is announced');
  // Two clean redraws later the message, the mark and the refusal are still there.
  for (let i = 0; i < 2; i++) {
    const again = h.capture(p), next = rebuilt(h, p, 'input', 'tbA', '27'); h.restore(p, again);
    assert.equal(next.value, '27'); noticeNames(h, p, 'tbA', ['41', '999']);
    assert.equal(next.getAttribute('aria-invalid'), 'true'); assert.equal(h.allowed(p), false);
  }
  // The user handles it by editing that field: any other field does not count.
  const other = p.querySelector('[id="tbA"]'); f.gridU.value = '9'; h.deliver('input', f.gridU);
  assert.equal(h.allowed(p), false, 'editing another field does not confirm this one');
  // Removing a focused field with an uncommitted value fires `change` at it
  // while the pane is being rebuilt. That is the redraw, not the user.
  h.capture(p); h.deliver('change', other);
  const kept = rebuilt(h, p, 'input', 'tbA', '27'); h.restore(p, h.capture(p));
  noticeNames(h, p, 'tbA', ['41', '999']); assert.equal(kept.getAttribute('aria-invalid'), 'true');
  assert.equal(h.allowed(p), false, 'a change fired by the rebuild does not confirm the field');
  const typed = p.querySelector('[id="tbA"]'); typed.value = '41'; h.deliver('input', typed);
  assert.equal(h.notice(p), null, 'handled: the message goes'); assert.equal(typed.getAttribute('aria-invalid'), null);
  assert.equal(h.allowed(p), true); assert.equal(typed.value, '41');
});
regression('DRAFT_WHOSE_FIELD_CAME_BACK_CONTESTED_IS_HELD_AND_WRITTEN_BACK_WHEN_THE_FIELD_IS_ONE_CONTROL_AGAIN', () => {
  const h = harness(), { p, f } = fixture(h); f.tbA.value = '41'; const state = h.capture(p);
  const a = rebuilt(h, p, 'input', 'tbA', '27'), b = h.field('input', 'tbA', '27'); p.append(b); h.restore(p, state);
  assert.equal(a.value, '27'); assert.equal(b.value, '27', 'neither copy is written');
  noticeNames(h, p, 'tbA', ['41']); assert.equal(h.allowed(p), false);
  const again = h.capture(p), fresh = rebuilt(h, p, 'input', 'tbA', '27'); h.restore(p, again);
  assert.equal(fresh.value, '41', 'one candidate is the user\'s own draft: it goes back without asking');
  assert.equal(h.notice(p), null); assert.equal(h.allowed(p), true);
});
regression('HELD_VALUE_FOLLOWS_THE_SAME_RULES_AS_ITS_DRAFT_AND_LEAVES_WITH_ITS_FORM', () => {
  let h = harness(), { p, f } = fixture(h); p.append(h.field('input', 'placeOX', '999')); let state = h.capture(p);
  rebuilt(h, p, 'input', 'placeOX', '0'); p.dataset.placement = 'placed-b'; h.restore(p, state);
  assert.equal(h.notice(p), null, 'a model change replaces placement values, held or not'); assert.equal(h.allowed(p), true);
  h = harness(); ({ p, f } = fixture(h)); p.append(h.field('input', 'tbA', '999')); state = h.capture(p);
  rebuilt(h, p, 'input', 'tbA', '27'); h.restore(p, state); assert.equal(h.allowed(p), false);
  p.dataset.bid = '8'; assert.equal(h.allowed(p), true, 'another boundary does not inherit what was held');
  p.dataset.bid = '7'; assert.equal(h.allowed(p), true, 'and it does not come back');
  h = harness(); ({ p, f } = fixture(h)); p.append(h.field('input', 'tbA', '999')); state = h.capture(p);
  for (const old of p.querySelectorAll('[id="tbA"]')) old.remove();
  assert.equal(h.allowed(p), true, 'the form with that field is gone: nothing to wait for');
});
regression('DIRTY_EDGE_HELD_VALUE_WAITS_FOR_ITS_FIELD_AND_GOES_BACK_ONLY_WHEN_THE_MODEL_IS_UNCHANGED', () => {
  let h = harness(), { p, e } = edgeFixture(h); e.value = '4010'; let state = h.captureDirty(p);
  let a = rebuilt(h, p, 'input', e.id, '100', { edgeLen: '0' }), b = h.field('input', e.id, '100', { edgeLen: '0' }); p.append(b);
  h.restoreDirty(p, state); assert.equal(a.value, '100'); assert.equal(b.value, '100');
  noticeNames(h, p, e.id, ['4010']); assert.equal(h.allowed(p), false);
  state = h.captureDirty(p); let fresh = rebuilt(h, p, 'input', e.id, '100', { edgeLen: '0' }); h.restoreDirty(p, state);
  assert.equal(fresh.value, '4010', 'same model length: the typed length goes back'); assert.equal(h.allowed(p), true);
  h = harness(); ({ p, e } = edgeFixture(h)); e.value = '4010'; state = h.captureDirty(p);
  a = rebuilt(h, p, 'input', e.id, '100', { edgeLen: '0' }); p.append(h.field('input', e.id, '100', { edgeLen: '0' })); h.restoreDirty(p, state);
  state = h.captureDirty(p); fresh = rebuilt(h, p, 'input', e.id, '250', { edgeLen: '0' }); h.restoreDirty(p, state);
  assert.equal(fresh.value, '250', 'a changed model length replaces the held draft'); assert.equal(h.allowed(p), true);
  h = harness(); ({ p, e } = edgeFixture(h)); e.value = '4010'; p.append(h.field('input', e.id, '100', { edgeLen: '0' }));
  state = h.captureDirty(p); fresh = rebuilt(h, p, 'input', e.id, '100', { edgeLen: '0' }); h.restoreDirty(p, state);
  assert.equal(fresh.value, '100', 'two candidates: neither is written'); noticeNames(h, p, e.id, ['4010', '100']);
  assert.equal(fresh.getAttribute('aria-invalid'), 'true'); assert.equal(h.allowed(p), false);
});
// The write gate. Any duplicate id closes the pane, whether or not the
// handler would have looked that id up (B1: a display-only id; placeSubmit:
// a first-match query).
regression('WRITE_GATE_REFUSES_WHILE_ANY_ID_IN_THE_PANE_IS_DUPLICATED_AND_SAYS_SO', () => {
  const h = harness(), { p } = fixture(h);
  assert.equal(h.allowed(p), true); assert.deepEqual(h.toasts, []); assert.equal(h.notice(p), null);
  const stray = h.field('span', 'refGuideSourceFields', ''); p.append(h.field('div', 'refGuideSourceFields', ''), stray);
  assert.equal(h.allowed(p), false, 'a display-only id that no write path reads still closes the pane');
  const note = p.querySelector('[data-inspector-duplicate]');
  assert.ok(note && note === p.children[0] && note.textContent.includes('refGuideSourceFields'), 'the reason is shown in the pane');
  assert.equal(note.className, 'grid-field-error'); assert.equal(note.getAttribute('role'), 'alert');
  assert.deepEqual(h.toasts, [['這次操作沒有送出。' + note.textContent, 'error']], 'and announced by the existing error toast');
  assert.equal(h.allowed(p), false); assert.equal(h.toasts.length, 2, 'every refused write is announced');
  assert.ok(h.errors.some(line => line.includes('INSPECTOR_WRITE_REFUSED') && line.includes(p.id)));
  stray.remove(); assert.equal(h.allowed(p), true, 'the pane opens as soon as the duplicate is gone');
  h.notice(p); assert.equal(p.querySelector('[data-inspector-duplicate]'), null);
  const child = h.field('input', p.id, ''); p.append(child); assert.equal(h.allowed(p), false, 'a child reusing the pane id is a duplicate too');
  child.remove(); const other = fixture(h, 'inspectorContent'); other.p.append(h.field('span', 'tbA', ''));
  assert.equal(h.allowed(p), true, 'another pane\'s duplicate does not close this one'); assert.equal(h.allowed(other.p), false);
  assert.equal(h.allowed(null), true, 'no pane, no form to guard');
});
function gatedPane(h, id = 'faceInspectorContent') {
  const { p, f } = fixture(h, id), clicks = [];
  const add = (tag, name, attrs = {}) => { const e = h.field(tag, name, ''); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    e.addEventListener('click', () => clicks.push(name || tag)); p.append(e); return e; };
  return { p, f, clicks, add };
}
regression('CLICK_GATE_STOPS_EVERY_CLICK_THAT_MAY_SEND_A_WRITE_BEFORE_ITS_HANDLER_RUNS', () => {
  const h = harness(), { p, f, clicks, add } = gatedPane(h);
  assert.ok(h.captured.some(([type, , capture]) => type === 'click' && capture === true), 'the gate listens on the document in the capture phase');
  const submit = add('button', 'placeSubmit'), inner = h.field('span', '', ''); submit.append(inner);
  const link = add('a', 'refLink'), row = add('div', 'rowLike', { tabindex: '0' }), plain = add('div', 'plainRow');
  const file = add('input', 'ulFile', { type: 'file' }), push = add('input', 'pushButton', { type: 'button' });
  // Clean pane: nothing is stopped and nothing is said.
  for (const target of [submit, inner, link, row, plain, file, push]) { const event = h.deliver('click', target); assert.ok(!event.stopped && !event.prevented); }
  assert.deepEqual(clicks, ['placeSubmit', 'refLink', 'rowLike', 'plainRow', 'ulFile', 'pushButton']); assert.deepEqual(h.toasts, []);
  clicks.length = 0; p.append(h.field('span', 'refGuideExprLabel', ''), h.field('span', 'refGuideExprLabel', ''));
  for (const target of [submit, inner, link, row, file, push]) {
    const before = h.toasts.length, event = h.deliver('click', target);
    assert.ok(event.stopped && event.prevented, 'stopped before the handler: ' + (target.id || 'child of placeSubmit'));
    assert.equal(h.toasts.length, before + 1, 'and announced'); assert.ok(h.toasts.at(-1)[0].startsWith('這次操作沒有送出。'));
  }
  const quiet = h.toasts.length, event = h.deliver('click', plain);
  assert.ok(event.stopped && event.prevented, 'an element with a click handler of its own is stopped too');
  assert.equal(h.toasts.length, quiet, 'without a toast for a click on plain content'); assert.ok(p.querySelector('[data-inspector-duplicate]'));
  assert.deepEqual(clicks, [], 'no handler ran');
});
regression('CLICK_GATE_LEAVES_FORM_EDITING_AND_MOVING_INSIDE_THE_PANE_ALONE', () => {
  const h = harness(), { p, f, clicks, add } = gatedPane(h);
  const passive = [add('select', 'tbSide'), add('textarea', 'refRoomVertices'), add('summary', ''), add('label', ''),
    add('input', 'feCutStrip', { type: 'checkbox' }), add('input', 'tbB', { type: 'number' }), add('button', '', { 'data-component-tab': 'timber' }),
    add('button', 'inspEnter'), add('button', 'inspLocate')];
  const inLabel = h.field('span', '', ''); passive[3].append(inLabel);
  p.append(h.field('span', 'tbA', '')); const note = h.notice(p), toasts = h.toasts.length;
  assert.ok(note, 'the duplicate is shown in the pane');
  for (const target of [...passive, inLabel, note]) { const event = h.deliver('click', target); assert.ok(!event.stopped && !event.prevented, (target.id || target.tagName) + ' is not a write'); }
  assert.equal(clicks.length, passive.length); assert.equal(h.toasts.length, toasts, 'nothing was refused');
  // Outside an inspector pane the gate does not look at all.
  const outside = h.field('button', 'outsideButton', ''); outside.addEventListener('click', () => clicks.push('outside')); h.doc.body.append(outside);
  assert.ok(!h.deliver('click', outside).stopped); assert.equal(clicks.at(-1), 'outside');
  for (const id of ['inspectorContent', 'spaceInspectorContent']) {
    const g = gatedPane(h, id), b = g.add('button', 'paneButton'); g.p.append(h.field('span', 'paneButton', ''));
    assert.ok(h.deliver('click', b).stopped, id + ' is gated');
  }
});
regression('EDGE_LENGTH_CHANGE_IS_GATED_AND_KEEPS_WHAT_WAS_TYPED', () => {
  const h = harness(), { p, a } = edgePane(h), seen = []; a.addEventListener('change', () => seen.push('commit'));
  a.value = '4010'; assert.ok(!h.deliver('change', a).stopped); assert.deepEqual(seen, ['commit'], 'clean pane: the change reaches its handler');
  p.append(h.field('span', 'tbA', ''), h.field('span', 'tbA', ''));
  const event = h.deliver('change', a);
  assert.ok(event.stopped, 'an unrelated duplicate closes the edge-length commit as well'); assert.equal(seen.length, 1);
  assert.equal(a.value, '4010', 'the typed length stays in the field'); assert.ok(h.toasts.at(-1)[0].startsWith('這次操作沒有送出。'));
  const state = h.captureDirty(p); assert.ok(state.edits.some(edit => edit.key.id === a.id && edit.value === '4010'), 'and stays a dirty edit for the next redraw');
  a.dataset.edgeSuppress = '1'; const toasts = h.toasts.length;
  assert.ok(!h.deliver('change', a).stopped, 'a change fired by removing the field is the redraw, not a submission'); assert.equal(h.toasts.length, toasts);
  const other = h.field('input', 'tbB', '1'); other.addEventListener('change', () => seen.push('tbB')); p.append(other);
  assert.ok(!h.deliver('change', other).stopped, 'a field that only edits the form still gets its change'); assert.equal(seen.at(-1), 'tbB');
});
regression('HIDDEN_PANE_SHOWS_NO_NOTICE_AND_NO_TOAST', () => {
  const h = harness(), { p } = fixture(h); p.append(h.field('input', 'tbA', 'second'));
  h.capture(p); p.hidden = true;
  assert.equal(h.notice(p), null); assert.deepEqual(h.toasts, []);
  assert.ok(h.errors.some(line => line.includes('INSPECTOR_DUPLICATE_ID') && line.includes('tbA')), 'the defect is still logged');
});
regression('REDRAW_STEP_SKIPS_ONLY_THE_AMBIGUOUS_LOOKUP_AND_SHOWS_IT', () => {
  const h = harness(), p = h.pane(), step = h.context.inspectorStep, lookup = h.context.inspectorField;
  p.append(h.field('input', 'tbAnchor', 'first'), h.field('input', 'tbAnchor', 'second'), h.field('input', 'tbA', '40'));
  assert.equal(step(() => lookup(p, 'tbA').value), '40', 'a unique lookup is untouched');
  assert.equal(step(() => lookup(p, 'tbAnchor').value), null, 'an ambiguous id supplies nothing');
  assert.equal(step(() => lookup(p, 'tbAnchor').value, 'fallback'), 'fallback');
  noticeNames(h, p, 'tbAnchor'); nothingLost(h, p);
  assert.throws(() => step(() => { throw new TypeError('other defect'); }), error => error?.name === 'TypeError',
    'only the duplicate-id refusal is absorbed');
  assert.throws(() => step(() => lookup(h.doc, 'tbA')), error => /INSPECTOR_PANE_REQUIRED/.test(error?.message));
});
function projectionPane(h) {
  const p = h.pane(), edit = { bid: 7 };
  vm.runInContext('var oc = { edit: null };\n' + projectionDraftSource, h.context, { filename: appFile });
  h.context.oc.edit = edit;
  const editor = (checked, owner = edit) => {
    const e = h.field('section', 'faceProjectionEditor', ''), box = h.field('input', '', 'on', { itemType: 'timber', itemId: '3' });
    e._projectionEdit = owner; box.className = 'fe-ob-check'; box.checked = checked; e.append(box); p.append(e); return { e, box };
  };
  return { p, edit, editor, draft: () => h.context.feProjectionDraft() };
}
// B2. A stored draft is older than the screen as soon as the user ticks a box.
regression('PROJECTION_DRAFT_READS_THE_EDITOR_OF_THIS_EDIT_WHEN_A_STRAY_COPY_SHARES_ITS_ID', () => {
  const h = harness(), { p, editor, draft } = projectionPane(h);
  assert.equal(draft(), null, 'no editor, no draft');
  const { box } = editor(true);
  assert.equal(draft().checks.get('timber:3'), true, 'the unique editor supplies the draft');
  p.append(h.field('section', 'faceProjectionEditor', '')); box.checked = false; let read;
  assert.doesNotThrow(() => { read = draft(); }, 'a redraw must reach its rebuild to remove the duplicate');
  assert.equal(read.checks.get('timber:3'), false, 'what the user ticked last, not the draft stored before it');
  noticeNames(h, p, 'faceProjectionEditor');
});
regression('PROJECTION_DRAFT_USES_THE_STORED_ONE_ONLY_WHILE_NO_EDITOR_SHOWS_THIS_EDIT', () => {
  const h = harness(), { p, edit, editor, draft } = projectionPane(h);
  const first = editor(false), stored = draft(); assert.equal(stored.checks.get('timber:3'), false);
  first.e.remove(); const fresh = h.field('section', 'faceProjectionEditor', ''); p.append(fresh);
  assert.ok(draft() === stored, 'the rebuilt, still empty editor: the draft read before the rebuild');
  p.append(h.field('section', 'faceProjectionEditor', ''));
  assert.ok(draft() === stored, 'two empty copies made by a faulty rebuild: nothing on screen can be newer');
  h.context.oc.edit = { bid: 7 }; assert.equal(draft(), null, 'another edit of the same face does not inherit it');
  h.context.oc.edit = edit; editor(true, { bid: 9 });
  assert.ok(draft() === stored, 'an editor left by another edit is not read');
});
regression('PROJECTION_DRAFT_IS_UNREADABLE_WHEN_TWO_EDITORS_HOLD_THIS_EDIT', () => {
  const h = harness(), { p, editor, draft } = projectionPane(h);
  editor(false); const stored = draft(); editor(true);
  const read = draft();
  assert.ok(read && read !== stored && read.edit === undefined && !read.checks, 'neither copy and not the stored draft: the caller must not rebuild from it');
  assert.ok(read === vm.runInContext('FACE_PROJECTION_UNREADABLE', h.context)); noticeNames(h, p, 'faceProjectionEditor');
  assert.equal(h.allowed(p), false, 'and nothing can be applied meanwhile');
});
function edgePane(h) {
  const p = h.pane(), a = h.field('input', 'edgeLength0', '100', { edgeLen: '0' });
  const b = h.field('input', 'edgeLength1', '200', { edgeLen: '1', edgeSuppress: '1' });
  p.append(a, b); return { p, a, b };
}
regression('REDRAW_THAT_KEEPS_THE_PANE_REARMS_ONLY_THE_EDGE_INPUTS_IT_DISARMED', () => {
  const h = harness(), { p, a, b } = edgePane(h), seen = [];
  h.context.TimberEdit = { renderInspector: pane => { seen.push([pane === p, a.dataset.edgeSuppress]); return true; } };
  assert.equal(h.context.timberEditKeepsInspector(p), true);
  assert.deepEqual(seen, [[true, '1']], 'fields are disarmed while TimberEdit may replace them');
  assert.equal(a.dataset.edgeSuppress, undefined, 'a field left in the pane accepts changes again');
  assert.equal(b.dataset.edgeSuppress, '1', 'a field disarmed before this redraw is left as it was');
});
regression('REDRAW_THAT_REBUILDS_LEAVES_THE_REPLACED_EDGE_INPUTS_DISARMED', () => {
  const h = harness(), { p, a } = edgePane(h);
  h.context.TimberEdit = { renderInspector: () => false };
  assert.equal(h.context.timberEditKeepsInspector(p), false);
  assert.equal(a.dataset.edgeSuppress, '1', 'the rebuild that follows must not read its removal as a submission');
  delete a.dataset.edgeSuppress; delete h.context.TimberEdit;
  assert.equal(h.context.timberEditKeepsInspector(p), false); assert.equal(a.dataset.edgeSuppress, '1');
  delete a.dataset.edgeSuppress; const fresh = h.field('input', 'edgeLength0', '100', { edgeLen: '0' });
  h.context.TimberEdit = { renderInspector: pane => { pane.replaceChildren(fresh); return true; } };
  assert.equal(h.context.timberEditKeepsInspector(p), true);
  assert.equal(a.dataset.edgeSuppress, '1', 'a field TimberEdit replaced is gone and stays disarmed');
  assert.equal(fresh.dataset.edgeSuppress, undefined);
});
// Call sites outside the presentation section cannot run in this VM. These
// source pins keep CI red if a redraw or canvas lookup loses its step; the
// real-browser sweep (inspector_duplicate_guard_browser.cjs S1/S2) runs them.
function topLevelFunction(name) {
  const at = app.search(new RegExp('^(?:async )?function ' + name + '\\(', 'm'));
  assert.ok(at >= 0, 'product function ' + name + ' must be present');
  const rest = app.slice(at + 1), next = rest.search(/^(?:async )?function /m);
  return rest.slice(0, next < 0 ? rest.length : next);
}
regression('REDRAW_AND_CANVAS_LOOKUPS_OUTSIDE_THIS_SECTION_STOP_ONLY_THEIR_OWN_STEP', () => {
  for (const name of ['feProjectionDraft', 'feSyncObApply', 'feRenderProjection', 'drawFaceEditor', 'renderSpaceInspector', 'renderGridObjectInspector']) {
    const lines = topLevelFunction(name).split('\n').filter(line => /(?:faceInspectorField|\binspectorField)\(/.test(line));
    assert.ok(lines.length, name + ' still looks fields up');
    for (const line of lines)
      assert.ok(line.slice(0, line.search(/(?:faceInspectorField|\binspectorField)\(/)).includes('inspectorStep('), name + ': ' + line.trim().slice(0, 90));
  }
  const layers = topLevelFunction('renderFaceLayers');
  for (const id of ['faceTimberSchedule', 'faceProjectionEditor'])
    assert.ok(layers.includes("inspectorStep(()=>faceInspectorField('" + id + "'))"), 'renderFaceLayers clears ' + id + ' through a step');
  const face = topLevelFunction('renderFaceInspector');
  assert.ok(face.includes('if (guideCreate) inspectorStep(() => {'), 'guide source wiring is one step');
  assert.ok(/inspectorStep\(\(\) => \{\r?\n\s+if \(!saved \|\| [^\n]+\) feTimberSuggestForm\(\);/.test(face), 'timber suggestion is one step');
});
// A10. The main inspector empties its pane when nothing is selected, also
// when the pane still holds a duplicate. Runs the product function.
regression('MAIN_INSPECTOR_WITHOUT_A_SELECTION_EMPTIES_ITS_PANE_EVEN_WITH_A_DUPLICATE_INSIDE', () => {
  const h = harness(), p = h.pane('inspectorContent'), empty = h.field('div', 'inspectorEmpty', ''); empty.hidden = true; h.doc.body.append(empty);
  p.append(h.field('input', 'mainEdgeLength0', '100', { edgeLen: '0' }), h.field('button', 'inspDelete', ''), h.field('span', 'inspDelete', ''));
  vm.runInContext('var oc = { selection: [], sel: null, parameterCreating: false, gridSystemCreating: false };\nfunction syncCompositionLayout() {}\nf' +
    topLevelFunction('renderInspectorBody'), h.context, { filename: appFile });
  assert.doesNotThrow(() => h.context.renderInspectorBody());
  assert.equal(p.children.length, 0, 'no form of the deselected object is left'); assert.equal(p.hidden, true);
  assert.equal(empty.hidden, false, 'the empty state is shown'); assert.equal(p.dataset.redrawOwner, '');
  assert.equal(h.allowed(p), true, 'an emptied pane has nothing to refuse');
});
// Write paths outside the presentation section cannot run in this VM. These
// pins keep CI red if one loses its gate; the real-browser suite
// (inspector_duplicate_guard_browser.cjs W*) sends the writes.
regression('WRITE_PATHS_OUTSIDE_THIS_SECTION_ASK_THE_GATE_BEFORE_THEY_READ_THE_FORM', () => {
  const gate = 'if (!inspectorWriteAllowed($("faceInspectorContent"))) return';
  for (const [name, firstRead] of [['fePlaceTimberFromForm', 'faceInspectorField("tbA")'], ['feApplyProj', 'faceInspectorField("faceProjectionEditor")']]) {
    const body = topLevelFunction(name), at = body.indexOf(gate), read = body.indexOf(firstRead);
    assert.ok(at >= 0 && read > at, name + ' asks the gate before ' + firstRead);
    assert.ok(!/await /.test(body.slice(0, at)), name + ' asks before anything asynchronous');
  }
  const face = topLevelFunction('renderFaceInspector');
  const wiring = face.slice(face.indexOf('if (guideCreate) inspectorStep(() => {'), face.indexOf('GridEditor.bind(pane, bid, currentGrid, surf);'));
  const written = wiring.indexOf('if (!advanced) expr.value = ');
  assert.ok(written >= 0, 'the guide expression is written from the form');
  for (const id of ['refGuideSourceFields', 'refGuideExprLabel', 'refGuideSourceSummary', 'refGuideParameterLinks']) {
    const line = wiring.split('\n').find(text => text.includes('faceInspectorField("' + id + '")'));
    assert.ok(line && line.trim().startsWith('inspectorStep(() => {'), id + ' is presented in a step of its own');
    assert.ok(wiring.indexOf(line) > written, 'after the expression that Create sends has been written');
  }
  assert.ok(face.includes('projectionDraft === FACE_PROJECTION_UNREADABLE'), 'an unreadable projection editor is kept, not rebuilt');
});
regression('FACE_REDRAW_REACHES_TIMBER_EDIT_ONLY_THROUGH_THE_REARMING_STEP', () => {
  assert.equal(outsideSection.split('if (timberEditKeepsInspector(pane)) return;').length - 1, 1);
  assert.ok(!/TimberEdit\?\.renderInspector\(/.test(outsideSection), 'no redraw hands TimberEdit the pane without re-arming kept fields');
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
regression('DIRTY_EDGE_CAPTURE_SKIPS_DUPLICATE_IDS_AND_KEEPS_UNIQUE_EDITS', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123'; p.append(h.field('input', e.id, '456', { edgeLen: '1' }));
  const unique = h.field('input', 'edgeLength2', '300', { edgeLen: '2' }); unique.value = '0310'; p.append(unique);
  const before = image(p, h.doc); let state;
  assert.doesNotThrow(() => { state = h.captureDirty(p); });
  assert.equal(image(p, h.doc), before);
  assert.equal(JSON.stringify(state.edits.map(edit => [edit.key.id, edit.value])), JSON.stringify([['edgeLength2', '0310']]));
  noticeNames(h, p, e.id, ['123', '456']);
});
regression('DIRTY_EDGE_RESTORE_LEAVES_DUPLICATE_UNWRITTEN_AND_RESTORES_UNIQUE', () => {
  const h = harness(), { p, e } = edgeFixture(h); e.value = '123';
  const unique = h.field('input', 'edgeLength2', '300', { edgeLen: '2' }); unique.value = '0310'; p.append(unique);
  const state = h.captureDirty(p);
  const a = h.field('input', e.id, '100', { edgeLen: '0' }), b = h.field('input', e.id, '100', { edgeLen: '1' });
  const fresh = h.field('input', 'edgeLength2', '300', { edgeLen: '2' }); p.replaceChildren(a, b, fresh);
  assert.doesNotThrow(() => h.restoreDirty(p, state));
  assert.equal(a.value, '100'); assert.equal(b.value, '100'); assert.equal(fresh.value, '0310');
  noticeNames(h, p, e.id, ['123']);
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
  noticeNames(h, p, e.id); nothingLost(h, p);
});
regression('AMBIGUOUS_FIELD_LOOKUP_IS_REFUSED_AND_SHOWN', () => {
  const h = harness(), p = h.pane(); p.append(h.field('input', 'placeOX', 'first'), h.field('input', 'placeOX', 'second'));
  assert.throws(() => h.fieldLookup(p, 'placeOX'), error => duplicateError(error, p, 'placeOX'));
  noticeNames(h, p, 'placeOX'); nothingLost(h, p);
});
console.log(JSON.stringify({ suite: 'inspector-scoped-restore', mode, passed, failed,
  draftRevisionPolicy: 'not asserted; no durable draft lifecycle in this VM suite' }));
process.exitCode = failed ? 1 : 0;
