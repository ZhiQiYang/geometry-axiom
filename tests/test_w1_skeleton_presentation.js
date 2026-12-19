/* W1/A2: execute the shipping app.js skeleton functions in a VM. This proves the
 * projection/inspector contract only; layout, hit testing and history are the
 * registered P5121/P5344 canvas sections' job. */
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
    between('function feTimberRect', '\n}\n') + '\n}\n' +
    between('document.addEventListener("toggle"', '\ndocument.addEventListener("click"');
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const calls = [], events = new Map();
  const context = vm.createContext({oc: {sel: null, selection: [], skeleton: null, skeletonPick: null, skeletonListOpen: false},
    ReferenceWorkspace: {escape: esc, context: () => ({id: 'w1-project'})}, Map, JSON, Math, calls,
    document: {addEventListener: (name, handler) => events.set(name, handler)},
    toast: m => calls.push(['toast', m]), deleteObject: async (k, i) => calls.push(['delete', k, i]),
    drawObjects: () => calls.push(['draw']), renderInspector: () => calls.push(['inspector']), $: () => null,
    // Stand-in for the shipping ocSetSelection effect: any selection change clears the pick.
    selectObject(kind, id) { calls.push(['select', kind, id]); context.oc.skeletonPick = null; context.oc.sel = {kind, id}; context.oc.selection = [context.oc.sel]; }});
  // This is the shipping state initializer and toggle listener, not a test-owned
  // second implementation of the disclosure state representation.
  vm.runInContext('oc.skeletonListOpen=' + between('  skeletonListOpen: ', ', /* W1/A2').slice('  skeletonListOpen: '.length) + ';\n' + source + '\nthis.api={buildConfirmedSkeleton,confirmedSkeletonHTML,skeletonPickFor,ocDeleteKey,ocCardClickSelect,...(typeof skeletonTechnicalHTML === "function" ? {skeletonTechnicalHTML, skeletonTechnicalOpen} : {})};', context);
  context.toggleSkeleton = (key, open) => events.get('toggle')({target: {
    matches: selector => selector === '#mainFaceTechnicalDetails',
    querySelector: () => ({dataset: {skeletonList: key}}), open
  }});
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

test('W1_UI_SOURCE_CARD_IGNORES_UNRELATED_PLACEMENTS_ON_SAME_BOUNDARY', () => {
  const {api} = load();
  // Decoys reference boundary 1 but are not the FinishSurface: translated, rotated and mirrored frames.
  const decoys = [{id: 5, boundary: 1, origin: [900, -400, 3100], u: [0, 1, 0], v: [-1, 0, 0]},
    {id: 6, boundary: 1, origin: [-50, 70, 2500], u: [-1, 0, 0], v: [0, 0, 1]}];
  for (const side of [1, -1]) {
    const v0 = side > 0 ? 100 : -1900, timbers = [timber(7, 2, 500, v0, '+v', 1800)];
    for (const surfs of [[...decoys, source, host(side)], [host(side), source, ...decoys], [host(side), ...decoys]]) {
      const s = api.buildConfirmedSkeleton(surfs, timbers);
      assert.deepEqual(plain(s.cards.get('boundary:1')), [{id: 7, rect: [455, 100, 500, 1900]}], 'W1_UI_SOURCE_RECT_FORMAL_CHAIN_ONLY');
    }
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
  // Decided for W1 (issue #205 7243931484): no generation-batch row in the inspector.
  assert.doesNotMatch(html, /生成批次|配方版本|data-skeleton-batch/, 'W1_UI_NO_BATCH_ROW');
  oc.sel = {kind: 'boundary', id: 9}; oc.selection = [oc.sel];
  assert.equal(api.skeletonPickFor('boundary', 1), null, 'W1_UI_PICK_CLEARED_WITH_SELECTION');
});

test('W1_UI_DELETE_ON_PICKED_MEMBER_DELETES_NOTHING', async () => {
  const context = load(), {api, oc, calls} = context;
  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800)]);
  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel]; oc.skeletonPick = {kind: 'boundary', id: 1, timber: 7};
  let prevented = 0;
  assert.equal(await api.ocDeleteKey({preventDefault: () => prevented++}), true, 'W1_UI_DELETE_HANDLED');
  assert.deepEqual(plain(calls.filter(c => c[0] === 'delete')), [], 'W1_UI_DELETE_READONLY_GUARD');
  assert.equal(prevented, 1, 'W1_UI_DELETE_READONLY_GUARD');
  oc.skeletonPick = null;
  await api.ocDeleteKey({preventDefault() {}});
  assert.deepEqual(plain(calls.filter(c => c[0] === 'delete')), [['delete', 'boundary', 1]], 'W1_UI_DELETE_UNPICKED_CARD_UNCHANGED');
});

test('W1_UI_CARD_CLICK_ON_MEMBER_PICKS_IT_AND_PLAIN_CLICK_CLEARS', () => {
  const context = load(), {api, oc} = context;
  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800)]);
  oc.ocFind = () => true;
  api.ocCardClickSelect({kind: 'boundary', id: 1, additive: false, skeleton: '7'});
  assert.deepEqual(plain(oc.skeletonPick), {kind: 'boundary', id: 1, timber: 7}, 'W1_UI_CLICK_RECORDS_PICK');
  assert.equal(api.skeletonPickFor('boundary', 1)?.id, 7, 'W1_UI_CLICK_RECORDS_PICK');
  api.ocCardClickSelect({kind: 'boundary', id: 1, additive: false, skeleton: null});
  assert.equal(oc.skeletonPick, null, 'W1_UI_PLAIN_CLICK_CLEARS_PICK');
  api.ocCardClickSelect({kind: 'boundary', id: 1, additive: true, skeleton: '7'});
  assert.equal(oc.skeletonPick, null, 'W1_UI_ADDITIVE_CLICK_NO_PICK');
});

test('W1_UI_MEMBER_LIST_KEEPS_OPEN_STATE', () => {
  const context = load(), {api, oc} = context;
  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800)]);
  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
  assert.equal(typeof api.skeletonTechnicalOpen, 'function', 'W1_UI_LIST_KEEPS_OPEN');
  assert.equal(api.skeletonTechnicalOpen(oc.sel), '', 'W1_UI_LIST_DEFAULT_CLOSED');
  context.toggleSkeleton('boundary:1', true);
  assert.equal(api.skeletonTechnicalOpen(oc.sel), ' open', 'W1_UI_LIST_KEEPS_OPEN');
  // Only a card that holds a skeleton list keeps 「詳細資料」 open; other cards are unchanged.
  assert.equal(api.skeletonTechnicalOpen({kind: 'boundary', id: 9}), '', 'W1_UI_OPEN_STATE_ONLY_WITH_SKELETON');
});

test('W1_UI_DECISION_A_COUNT_AND_LIST_INSIDE_TECHNICAL_DETAILS', () => {
  // D16 decision A (#512 7254126737): no separate resident skeleton block; the count and
  // member list are merged into the existing #mainFaceTechnicalDetails 「詳細資料」.
  const context = load(), {api, oc} = context;
  oc.skeleton = api.buildConfirmedSkeleton([source, host(1)], [timber(7, 2, 500, 100, '+v', 1800), timber(9, 2, 900, 100, '+v', 1800)]);
  oc.sel = {kind: 'boundary', id: 1}; oc.selection = [oc.sel];
  assert.equal(api.confirmedSkeletonHTML(oc.sel), '', 'W1_UI_NO_RESIDENT_SKELETON_BLOCK');
  assert.equal(typeof api.skeletonTechnicalHTML, 'function', 'W1_UI_COUNT_AND_MEMBERS_IN_TECHNICAL');
  const rows = api.skeletonTechnicalHTML(oc.sel);
  assert.match(rows, /data-skeleton-count="2">2 支（唯讀）</, 'W1_UI_COUNT_AND_MEMBERS_IN_TECHNICAL');
  assert.equal((rows.match(/data-skeleton-member="/g) || []).length, 2, 'W1_UI_COUNT_AND_MEMBERS_IN_TECHNICAL');
  assert.doesNotMatch(rows, /inspector-block|<details/, 'W1_UI_NO_SECOND_DISCLOSURE');
  // The shipping inspector composes those rows inside 「詳細資料」 and nowhere else.
  const open = app.indexOf('<details id="mainFaceTechnicalDetails"'), close = app.indexOf('</details>', open);
  const use = '"" : skeletonTechnicalHTML(sel)', call = app.indexOf(use);
  assert.ok(open >= 0 && call > open && call < close && app.indexOf(use, call + 1) < 0,
    'W1_UI_LIST_INSIDE_MAIN_TECHNICAL_DETAILS');
  oc.skeletonPick = {kind: 'boundary', id: 1, timber: 9};
  assert.match(api.confirmedSkeletonHTML(oc.sel), /data-skeleton-inspector="9"/, 'W1_UI_PICK_ADDS_TEMPORARY_DETAIL');
  assert.match(api.skeletonTechnicalHTML(oc.sel), /data-skeleton-member="9" aria-pressed="true"/, 'W1_UI_PICK_MARKED_IN_LIST');
});
