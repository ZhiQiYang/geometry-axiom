/* G2-4: execute the shipping disclosure and pointerdown paths. Browser layout
 * is covered separately by the registered P5344 module; these are not DOM mocks
 * offered as evidence that a real pointer can reach a rendered element. */
'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.W1_UI_ROOT || path.join(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'geometry-web', 'app.js'), 'utf8');
function between(start, end) {
  const a = app.indexOf(start), b = app.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, 'G2_W1_SHIPPING_FUNCTION ' + start);
  return app.slice(a, b);
}
function harness() {
  const events = new Map(), project = {id: 'project-a'};
  const context = vm.createContext({Map, JSON, Math, performance: {now: () => 1},
    oc: {on: true, tool: 'select', selection: [], sel: null, skeletonPick: null,
      skeleton: {cards: new Map([['boundary:1', [{id: 7}]], ['placement:2', [{id: 7}]]]),
        timbers: new Map([[7, {id: 7}]])}},
    ReferenceWorkspace: {context: () => project},
    document: {addEventListener: (name, handler) => events.set(name, handler)},
    ocv: {getBoundingClientRect: () => ({left: 0, top: 0, right: 300, bottom: 200})},
    ocToCanvas: e => ({x: e.clientX, y: e.clientY}), canvasCardClickEligible: () => true,
    selectObject(kind, id) { context.oc.sel = {kind, id}; context.oc.selection = [context.oc.sel]; context.oc.skeletonPick = null; },
    drawObjects() {}, renderInspector() {}, $: () => null
  });
  vm.runInContext('oc.skeletonListOpen=' + between('  skeletonListOpen: ', ', /* W1/A2').slice('  skeletonListOpen: '.length) + ';\n' +
    between('function emptyConfirmedSkeleton', 'function pickConfirmedSkeleton') + '\n' +
    between('document.addEventListener("toggle"', '\ndocument.addEventListener("click"') + '\n' +
    between('function ocPointerDown', '\nocv.addEventListener("pointerdown"') + '\n' +
    'this.api={skeletonTechnicalOpen,ocPointerDown,ocCardClickSelect};', context);
  const toggle = (key, open) => events.get('toggle')({target: {
    matches: selector => selector === '#mainFaceTechnicalDetails',
    querySelector: () => ({dataset: {skeletonList: key}}), open
  }});
  return {context, project, toggle};
}

test('G2_W1_DISCLOSURE_OPEN_STATE_BELONGS_TO_EACH_CARD', () => {
  const {context: {api}, toggle} = harness(), source = {kind: 'boundary', id: 1}, host = {kind: 'placement', id: 2};
  assert.equal(api.skeletonTechnicalOpen(source), '', 'G2_W1_SOURCE_DEFAULT_CLOSED');
  assert.equal(api.skeletonTechnicalOpen(host), '', 'G2_W1_HOST_DEFAULT_CLOSED');
  toggle('boundary:1', true);
  assert.equal(api.skeletonTechnicalOpen(source), ' open', 'G2_W1_SOURCE_KEEPS_OPEN');
  assert.equal(api.skeletonTechnicalOpen(host), '', 'G2_W1_OTHER_CARD_STAYS_CLOSED');
  toggle('placement:2', true); toggle('boundary:1', false);
  assert.equal(api.skeletonTechnicalOpen(source), '', 'G2_W1_SOURCE_CLOSE_IS_LOCAL');
  assert.equal(api.skeletonTechnicalOpen(host), ' open', 'G2_W1_OTHER_CARD_KEEPS_OPEN');
});

test('G2_W1_DISCLOSURE_CONTEXT_ISOLATES_REUSED_TYPED_IDS', () => {
  const {context: {api}, project, toggle} = harness(), source = {kind: 'boundary', id: 1};
  toggle('boundary:1', true);
  project.id = 'project-b';
  assert.equal(api.skeletonTechnicalOpen(source), '', 'G2_W1_NEW_PROJECT_DEFAULT_CLOSED');
  toggle('boundary:1', false);
  project.id = 'project-a';
  assert.equal(api.skeletonTechnicalOpen(source), ' open', 'G2_W1_RETURN_PROJECT_REMEMBERS_CARD');
});

test('G2_W1_TOGGLE_RECORDS_THE_RENDERED_CARD_NOT_NEW_SELECTION', () => {
  const {context: {api, oc}, toggle} = harness();
  oc.sel = {kind: 'placement', id: 2}; oc.selection = [oc.sel];
  toggle('boundary:1', true);
  assert.equal(api.skeletonTechnicalOpen({kind: 'boundary', id: 1}), ' open', 'G2_W1_TOGGLE_USES_DOM_OWNER');
  assert.equal(api.skeletonTechnicalOpen(oc.sel), '', 'G2_W1_TOGGLE_CANNOT_OPEN_NEW_SELECTION');
});

test('G2_W1_POINTERDOWN_RETAINS_MEMBER_THROUGH_CARD_SELECTION', () => {
  const {context: {api, oc}} = harness();
  const card = {dataset: {kind: 'boundary', id: '1'}}, hit = {dataset: {skeletonTimber: '7'}};
  const target = {closest: selector => selector === '.ocard' ? card : selector === '[data-skeleton-timber]' ? hit : null};
  api.ocPointerDown({button: 0, pointerId: 1, pointerType: 'mouse', clientX: 30, clientY: 40, target, shiftKey: false},
    {capturePointer: false, time: 10});
  assert.equal(oc.card.skeleton, '7', 'G2_W1_POINTERDOWN_RECORDS_MEMBER');
  api.ocCardClickSelect(oc.card);
  assert.equal(JSON.stringify(oc.skeletonPick), JSON.stringify({kind: 'boundary', id: 1, timber: 7}),
    'G2_W1_POINTERDOWN_REACHES_READONLY_PICK');
});

// This is a Node control-flow check, not browser evidence: run P5121's actual
// wait wrapper and assertion statements with scripted wait/read outcomes. The
// checker is the same shipping cdp_helpers factory used by the canvas runner.
const p5121 = fs.readFileSync(path.join(root, 'geometry-web/canvas_sections/P5121.js'), 'utf8');
const {makeCheck} = require('../geometry-web/cdp_helpers');
function canvasSlice(start, end) {
  const a = p5121.indexOf(start), b = p5121.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, 'G2_P5121_STATEMENT ' + start);
  return p5121.slice(a, b);
}
function canvasPath(kind, error) {
  const waits = [], checks = [], calls = [];
  const want = {id: 7, length: 105}, host = {id: 10, fillId: 1, finishId: 1};
  const got = {id: 7, mm: 105, text: '105 mm', visible: true, noBatch: true, readonly: true,
    source: 'timber:7>placement:10>panel-fill:1>finish-surface:1>boundary:1'};
  const context = vm.createContext({JSON, String, Error, width: 390, spot: {id: 7},
    inspector: '#inspectorContent [data-skeleton-inspector]', expected: {rows: [want], host},
    call: async () => got,
    key: async (...args) => calls.push(['key', ...args]),
    dump: async () => {calls.push(['dump']); return {scene: 'unchanged', undo: 2, redo: 0};},
    waitForUI: async (expression, timeout) => {waits.push({expression, timeout}); if (error) throw error;},
    check: makeCheck({prefix: 'P5121 ', throwOnFail: true, log: (...args) => checks.push(args)})});
  const statement = kind === 'pick'
    ? canvasSlice('      const picked=await observed', '      const before=await dump();')
    : canvasSlice('      const before=await dump();', "      const d='#mainFaceTechnicalDetails'");
  const promise = vm.runInContext('(async()=>{' + canvasSlice('  const wait=expression', '  const frame=') + statement + '})()', context);
  return {promise, waits, checks, calls};
}

test('G2_P5121_POINTER_TIMEOUT_REPORTS_EXISTING_NAMED_ASSERTION', async () => {
  const green = canvasPath('pick'); await green.promise;
  assert.equal(green.checks[0][1], '✓', 'G2_P5121_PICK_SUCCESS_UNCHANGED');
  const red = canvasPath('pick', Error('UI condition timed out at P5121: selected inspector'));
  await assert.rejects(red.promise, /P5121 assertion failed: W1_PICK_EXACT_LENGTH_FORMAL_SOURCE_READONLY 390/,
    'G2_P5121_POINTER_TIMEOUT_IS_NAMED');
  assert.equal(red.checks[0][0], 'P5121 W1_PICK_EXACT_LENGTH_FORMAL_SOURCE_READONLY 390');
  assert.equal(red.checks[0][1], '✗');
  assert.equal(red.waits[0].timeout, 15000, 'G2_P5121_PICK_TIMEOUT_UNCHANGED');
});

test('G2_P5121_DELETE_TIMEOUT_REPORTS_EXISTING_NAMED_ASSERTION', async () => {
  const green = canvasPath('delete'); await green.promise;
  assert.equal(green.checks[0][1], '✓', 'G2_P5121_DELETE_SUCCESS_UNCHANGED');
  assert.equal(green.calls.filter(row => row[0] === 'dump').length, 2);
  const red = canvasPath('delete', Error('UI condition timed out at P5121: Delete remains busy'));
  await assert.rejects(red.promise, /P5121 assertion failed: W1_DELETE_CANNOT_WRITE 390/,
    'G2_P5121_DELETE_TIMEOUT_IS_NAMED');
  assert.equal(red.checks[0][0], 'P5121 W1_DELETE_CANNOT_WRITE 390');
  assert.equal(red.checks[0][1], '✗');
  assert.equal(red.waits[0].timeout, 15000, 'G2_P5121_DELETE_TIMEOUT_UNCHANGED');
  assert.equal(red.calls.filter(row => row[0] === 'dump').length, 1, 'G2_P5121_BUSY_DOES_NOT_ISSUE_ANOTHER_READ');
});

test('G2_P5121_TRANSPORT_FAILURE_REMAINS_HARD_ERROR', async () => {
  const error = Error('CDP Runtime.evaluate failed: disconnected');
  for (const kind of ['pick', 'delete']) {
    const result = canvasPath(kind, error);
    await assert.rejects(result.promise, received => received === error, 'G2_P5121_TRANSPORT_NOT_HIDDEN');
    assert.equal(result.checks.length, 0, 'G2_P5121_TRANSPORT_NOT_RELABELED_AS_PRODUCT');
  }
});
