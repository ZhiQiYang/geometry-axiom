'use strict';

// B18-7(d): run the shipping gate, selection/card functions and the complete
// BoundaryPairWorkspace module. The DOM, rendering and read-only transport are
// boundaries; neither selectObject nor DraftGate.ask is replaced by a stub.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '../..');
const app = fs.readFileSync(path.join(root, 'geometry-web/app.js'), 'utf8');
const pair = fs.readFileSync(path.join(root, 'geometry-web/boundary-pair-workspace.js'), 'utf8');
const plain = value => JSON.parse(JSON.stringify(value));

function span(start, end) {
  const a = app.indexOf(start), b = app.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, 'B187_D_SHIPPING_SOURCE_SPAN ' + start);
  return app.slice(a, b);
}

class Element {
  constructor(id, tag = 'DIV') {
    this.id = id; this.tagName = tag; this.value = ''; this.dataset = {};
    this.listeners = new Map(); this.children = []; this.hidden = false;
    this.classList = {toggle() {}}; this._html = '';
  }
  addEventListener(type, handler) { this.listeners.set(type, handler); }
  dispatch(type) { return this.listeners.get(type)?.({target: this}); }
  setAttribute(name, value) { this[name] = String(value); }
  closest(selector) { return selector === '[data-boundary-pair-member]' ? this.row : null; }
  querySelectorAll(selector) {
    return this.children.filter(node => selector.split(',').includes(node.tagName.toLowerCase()));
  }
  querySelector() { return null; }
  set innerHTML(value) { this._html = value; this.onHTML?.(value); }
  get innerHTML() { return this._html; }
}

async function fixture({pick = null, dirty = true} = {}) {
  const nodes = new Map(), effects = [], messages = [], requests = [];
  const add = (id, tag) => { const node = new Element(id, tag); nodes.set(id, node); return node; };
  const pairRoot = add('tbBoundaryPair'), mode = add('tbPlacementMode', 'SELECT');
  add('tbSinglePlacement');
  // The pair form is owned by the face inspector pane; lookups go through it.
  add('faceInspectorContent').querySelector = selector => /^#[\w-]+$/.test(selector) ? nodes.get(selector.slice(1)) || null : null;
  const inspector = add('inspectorContent'); inspector.innerHTML = '<p>current inspector</p>';
  inspector.querySelector = () => ({scrollIntoView: () => effects.push('scroll')});
  const attrs = tag => Object.fromEntries([...tag.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]]));
  // Only the controls used by the shipping two-row form are modeled. Values
  // and event bindings come from its actual HTML and renderPair(), not a draft
  // surrogate. Re-rendering therefore exposes the real private form values.
  pairRoot.onHTML = html => {
    pairRoot.children = [];
    let row = null;
    for (const token of html.matchAll(/<fieldset\b[^>]*>|<(input|button|p)\b[^>]*>|<select\b[^>]*>[\s\S]*?<\/select>/g)) {
      const text = token[0], a = attrs(text.split('>')[0]);
      if (text.startsWith('<fieldset')) { row = {dataset: {boundaryPairMember: a['data-boundary-pair-member']}}; continue; }
      if (!a.id) continue;
      const tag = /^<(\w+)/.exec(text)[1].toUpperCase(), node = add(a.id, tag);
      node.row = row; node.dataset.field = a['data-field'];
      if (tag === 'SELECT') {
        const options = [...text.matchAll(/<option\b([^>]*)>/g)];
        const selected = options.find(m => /\bselected\b/.test(m[1])) || options[0];
        node.value = selected ? attrs(selected[1]).value : '';
      } else node.value = a.value || '';
      pairRoot.children.push(node);
    }
  };
  const history = {frame: 31, undo: ['unchanged'], redo: [], group: null};
  const project = {revision: '91', editDrafts: [{raw: 'unsubmitted input'}]};
  const context = {id: 'b187-d-project'};
  const oc = {sel: {kind: 'boundary', id: 1}, selection: [{kind: 'boundary', id: 1}],
    skeletonPick: pick, navigationSequence: 43, parameterCreating: false, gridSystemCreating: false,
    edit: {bid: 1}, focus: {t: 'face', id: 1}, bmap: {1: [{fixity: [1, 1]}]},
    surfs: [{id: 11, outerEdges: [{edge: 0, axis: 'u'}, {edge: 1, axis: 'v'}]}]};
  const ctx = vm.createContext({oc, fe: {sel: null, timberSelection: new Set(), tool: 'select'},
    window: {addEventListener() {}}, document: {getElementById: id => nodes.get(id) || null},
    $: id => nodes.get(id) || null, innerWidth: 1200, Map, Set, JSON, Math, AbortSignal,
    ReferenceWorkspace: {escape: value => String(value), context: () => context, history,
      getProjectState: () => project, assertEditable() {}},
    GeometryApplication: {woodworking: {section: {A: 45, B: 30}}},
    connection: {session: 'b187-d-session', phase: 'ready'}, pageRuntimeVersion: 'test-boundary',
    feSid: bid => bid === 1 ? 11 : null, ocFind: (kind, id) => kind === 'boundary' && id === 1,
    oroot: {querySelectorAll: () => []},
    timberDirectionName: direction => direction, timberSideOptions: () => [['+n', '+n'], ['-n', '-n']],
    toast: message => messages.push(message),
    drawObjects: () => effects.push('objects'), drawFaceEditor: () => effects.push('face'),
    renderInspector: () => { effects.push('inspector'); inspector.innerHTML = JSON.stringify(oc.skeletonPick); },
    updateEdgeLabels: () => effects.push('edges'), renderObjectList: () => effects.push('list'),
    drawMinimap: () => effects.push('minimap'), renderSelectionSummary: () => effects.push('summary'),
    checkApiSession() {},
    fetch: async (url, options) => {
      requests.push({url, body: JSON.parse(options.body)});
      assert.equal(url, '/boundary-pair/read', 'B187_D_NO_UNEXPECTED_NATIVE_WRITE');
      return {ok: true, headers: {get: () => 'b187-d-session'}, json: async () => ({
        ok: true, schema: 'boundary-pair-read-result/1', boundaryId: 1, revision: '91',
        contextKey: 'a'.repeat(64), groups: []})};
    }});
  ctx.feSetTool = tool => { ctx.fe.tool = tool; };
  ctx.renderFaceInspector = () => { effects.push('face-inspector'); ctx.window.BoundaryPairWorkspace.afterInspectorRender(); };
  vm.runInContext(span('window.DraftGate =', 'function placeStudioLesson('), ctx, {filename: 'app.js:DraftGate'});
  vm.runInContext(span('function ocSetSelection(', 'function feSetTimberSelection('), ctx, {filename: 'app.js:selection'});
  vm.runInContext(span('function ocCardClickSelect(', 'function pickConfirmedSkeleton('), ctx, {filename: 'app.js:card-click'});
  vm.runInContext(pair, ctx, {filename: 'boundary-pair-workspace.js'});
  const workspace = ctx.window.BoundaryPairWorkspace;
  workspace.afterInspectorRender();
  mode.value = 'boundary-pair'; await mode.onchange();
  assert.equal(workspace.active(1), true, 'B187_D_REAL_PAIR_FORM_OPENED');
  if (dirty) {
    nodes.get('tbPair1A').value = '61'; nodes.get('tbPair1A').dispatch('input');
    nodes.get('tbPair2B').value = '37'; nodes.get('tbPair2B').dispatch('input');
  }
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(Boolean(workspace.hasWork), dirty, 'B187_D_REAL_INPUT_DERIVES_GATE_STATE');
  effects.length = 0;
  const fields = () => Object.fromEntries([...nodes].filter(([id]) => /^tbPair[12](?:Anchor|A|B|Dir|Side)$/.test(id))
    .map(([id, node]) => [id, node.value]));
  const snapshot = () => plain({selection: oc.selection, sel: oc.sel, skeletonPick: oc.skeletonPick,
    navigationSequence: oc.navigationSequence, edit: oc.edit, focus: oc.focus, tool: ctx.fe.tool,
    inspector: inspector.innerHTML, fields: fields(), hasWork: workspace.hasWork, project, history, requests});
  return {ctx, oc, workspace, effects, messages, nodes, fields, snapshot,
    click: ({additive = false, skeleton = '108'} = {}) => ctx.ocCardClickSelect({kind: 'boundary', id: 1, additive, skeleton}),
    rerenderDraft: () => workspace.afterInspectorRender(),
    cancel: async () => { await nodes.get('tbPairCancel').onclick(); }};
}

module.exports = {fixture, plain};
