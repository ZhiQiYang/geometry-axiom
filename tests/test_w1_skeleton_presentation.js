/* W1/A2: execute the shipping app.js skeleton functions in a VM. This proves the
 * projection/inspector contract only; layout, hit testing and history are the
 * real-Chromium diagnostic's job (tests/diagnostics/w1_skeleton_browser.cjs). */
'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.W1_UI_ROOT || path.join(__dirname, '..');
const app = fs.readFileSync(path.join(root, 'geometry-web', 'app.js'), 'utf8');
function between(start, end) {
  const a = app.indexOf(start), b = app.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, 'W1_UI_SHIPPING_FUNCTION ' + start);
  return app.slice(a, b);
}
function load() {
  const source = between('function emptyConfirmedSkeleton', 'function pickConfirmedSkeleton') + '\n' +
    between('function feTimberRect', '\n}\n') + '\n}\n';
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const context = vm.createContext({oc: {sel: null, selection: [], skeleton: null, skeletonPick: null}, ReferenceWorkspace: {escape: esc}, Map, JSON, Math});
  vm.runInContext(source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor};', context);
  return context;
}
const plain = v => JSON.parse(JSON.stringify(v));
// Source face 1 on z=2500; derived host 2 (R41 board back) at t=6 below, U kept, V = s*V.
const source = {id: 1, boundary: 1, origin: [0, 0, 2500], u: [1, 0, 0], v: [0, 1, 0]};
const host = side => ({id: 2, boundary: 0, origin: [0, 0, 2500 - 6 * side], u: [1, 0, 0], v: [0, side, 0], derived: true,
  fillId: 1, finishId: 1, sourceBoundaryId: 1, sourceVSign: side, components: []});
const timber = (id, surface, u, v, dir, L) => ({id, role: 'primary', geometry: {surface, u, v, dir, side: '+n', length: L, A: 45, B: 30}});

test('W1_UI_SKELETON_PROJECTS_TO_HOST_AND_SOURCE_CARDS', () => {
  const {api} = load();
  for (const side of [1, -1]) {
    const v0 = side > 0 ? 100 : -1900;
    const s = api.buildConfirmedSkeleton([source, host(side)], [timber(7, 2, 500, v0, '+v', 1800), timber(8, 1, 0, 0, '+u', 100)]);
    assert.deepEqual(plain([...s.timbers.keys()]), [7], 'W1_UI_ONLY_DERIVED_HOST_TIMBERS');
    const onHost = s.cards.get('placement:2'), onSource = s.cards.get('boundary:1');
    assert.deepEqual(plain(onHost), [{id: 7, rect: [455, v0, 500, v0 + 1800]}], 'W1_UI_HOST_UV_FOOTPRINT');
    // R41: source (u, v) = board-back (u, s*v); the source card must stay inside 0..2000.
    assert.deepEqual(plain(onSource), [{id: 7, rect: [455, 100, 500, 1900]}], 'W1_UI_SOURCE_R41_SIDE');
  }
});

test('W1_UI_INSPECTOR_READS_NATIVE_LENGTH_SECTION_AND_CHAIN', () => {
  const context = load(), {api, oc} = context;
  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800)]);
  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
  assert.doesNotMatch(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector/, 'W1_UI_NO_PICK_NO_DETAIL');
  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 7};
  const html = api.confirmedSkeletonHTML(oc.sel);
  assert.match(html, /data-skeleton-length="1800">1800 mm</, 'W1_UI_INSPECTOR_LENGTH');
  assert.match(html, /data-skeleton-section="45x30">45 × 30 mm</, 'W1_UI_INSPECTOR_SECTION');
  assert.match(html, /data-skeleton-source="timber:7>placement:2>panel-fill:1>finish-surface:1>boundary:1"/, 'W1_UI_INSPECTOR_SOURCE_CHAIN');
  assert.match(html, /data-skeleton-batch="unconfirmed">未確認</, 'W1_UI_BATCH_UNCONFIRMED_NOT_FT2');
  oc.sel = {kind: 'boundary', id: 9}; oc.selection = [oc.sel];
  assert.equal(api.skeletonPickFor('boundary', 1), null, 'W1_UI_PICK_CLEARED_WITH_SELECTION');
});
