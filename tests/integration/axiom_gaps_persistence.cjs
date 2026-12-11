'use strict';
// Behavioral regressions for main 16f64b652. Expectations below come from
// 公理層.md, not from product results. All modules are the actual product modules.
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const Cutting = require('../../geometry-web/cutting-plan.js');
const Settings = require('../../geometry-web/cutting-settings.js');
const Project = require('../../geometry-web/project-store.js');
const Ledger = require('../../geometry-web/identity-ledger.js');
const Drafts = require('../../geometry-web/room-candidate-draft.js');
const SourcePlanes = require('../../geometry-web/source-plane.js');
const zip = require('../../geometry-web/vendor/fflate/umd/index.js');
globalThis.crypto ||= crypto.webcrypto;

const hash = 'a'.repeat(64);
const mark = '0123456789abcdef0123456789abcdef:7';
const clone = structuredClone;
const stock = () => ({key: 1, name: '測試原材', section: [27, 33], material: null, length: 3000, endTrim: 0});
const settings = () => ({kerf: 3, allowance: 0, minRemnant: 100, stockTypes: [stock()], remnants: [], nextStockKey: 2, nextRemnantKey: 1});
const refs = (lengths = [500]) => ({ok: true, sourceFingerprint: hash,
  timbers: lengths.map((length, index) => ({id: index + 1, role: 'primary', geometry: {
    surface: 1, A: 27, B: 33, length, dir: '+v', side: '+n', origin: [0, 0, 0],
    axes: [[0, 1, 0], [1, 0, 0], [0, 0, 1]],
  }})), engineeringSources: []});
const request = {world: {kind: 'live'}, scopes: [{surface: 1, ids: null}]};
const evaluate = (r, s) => Cutting.evaluate(r, s, request);
const manifest = value => ({format: Project.FORMAT, projectId: 'axiom-gaps', name: '條文守門', sceneHash: hash, sources: [], faces: [],
  featureAttachments: {schema: Project.Features.SCHEMA, records: [Project.Features.record(Settings.KIND, value)]}});

test('GAP_P01 D47: a third section dimension cannot enter saved cutting settings', async () => {
  const invalid = settings(); invalid.stockTypes[0].section = [27, 33, 40];
  const before = JSON.stringify(invalid);
  await assert.rejects(async () => Project.pack('', manifest(invalid), new Map(), zip),
    /STOCK_INVALID/, 'D47 requires exactly the rectangular pair (A,B)');
  assert.equal(JSON.stringify(invalid), before, 'rejection must not trim the third dimension');
});

test('GAP_P02 D48: negative remnant head trim cannot inflate usable physical stock', async () => {
  const invalid = settings();
  invalid.remnants = [{key: 1, stockType: 1, length: 800, headTrim: -1, tailTrim: 0}];
  invalid.nextRemnantKey = 2;
  const before = JSON.stringify(invalid);
  await assert.rejects(async () => Project.pack('', manifest(invalid), new Map(), zip),
    /REMNANT_INVALID/, 'D48 requires h >= 0 even when R-h-t remains positive');
  assert.equal(JSON.stringify(invalid), before);
});

test('GAP_P03 I59: A and B from different versions of one material remain mixed', async () => {
  const r = refs(), s = settings();
  const material = {id: 'wood', version: 7, fingerprint: 'b'.repeat(64)};
  s.stockTypes[0].material = material;
  r.engineeringSources = [
    {target: {kind: 'timber', id: 1, field: 'A'}, terminal: {kind: 'material', ...material}, path: '顯示文字不得參與解析'},
    {target: {kind: 'timber', id: 1, field: 'B'}, terminal: {kind: 'material', ...material, version: 8}, path: '同名'},
  ];
  const plan = await evaluate(r, s);
  assert.equal(plan.status, 'INCOMPLETE', 'I59(d) compares material id, version AND fingerprint');
  assert.deepEqual(plan.diagnostics.map(item => item.code), ['MATERIAL_MIXED']);
  assert.deepEqual(plan.groups, [], 'mixed material cannot yield a partial procurement result');
});

test('GAP_P04 I60: an impossible cut count makes a COMPLETE plan nonexportable', async () => {
  const plan = await evaluate(refs([500]), settings());
  assert.equal(plan.status, 'COMPLETE');
  // [0,500] from an untrimmed 3000 mm bar requires exactly one separation cut.
  assert.equal(plan.groups[0].stocks[0].cuts, 1);
  const corrupted = clone(plan); corrupted.groups[0].stocks[0].cuts = 0;
  assert.throws(() => Cutting.csv(corrupted), /CONSERVATION/,
    'I60 requires cut-count self-validation before any CSV is returned');
  assert.equal(plan.groups[0].stocks[0].cuts, 1);
});

test('GAP_P05 R48: equal usable remnants are consumed by ascending key regardless of declaration order', async () => {
  const s = settings();
  s.remnants = [
    {key: 9, stockType: 1, length: 1000, headTrim: 0, tailTrim: 0},
    {key: 2, stockType: 1, length: 1100, headTrim: 60, tailTrim: 40},
  ];
  s.nextRemnantKey = 10;
  const first = await evaluate(refs([700]), s);
  const reversed = clone(s); reversed.remnants.reverse();
  const second = await evaluate(refs([700]), reversed);
  assert.equal(first.status, 'COMPLETE');
  assert.deepEqual(first.groups[0].stocks.map(item => item.label), ['R2'], 'both U=1000; key 2 must precede key 9');
  assert.deepEqual(first.groups[0].stocks[0].pieces.map(item => [item.start, item.end]), [[60, 760]]);
  assert.deepEqual(first.groups[0].unusedRemnants, [9]);
  assert.deepEqual(first, second, 'identical declarations in a different array order give the same plan');
});

test('GAP_P06 D59: uppercase allocation segments cannot be persisted as valid source identity', () => {
  const input = {mode: 'faces', uses: [{placement_id: 3}], obstacles: []};
  const good = {schema: Ledger.SCHEMA, roots: [{role: 'use', kind: 'placement', id: 3, incarnation: mark}]};
  assert.equal(Ledger.validateSourceIdentity(good, input), true);
  const invalid = clone(good); invalid.roots[0].incarnation = mark.toUpperCase();
  assert.throws(() => Ledger.validateSourceIdentity(invalid, input), /不合法/,
    'D59 requires a 32-character lowercase hexadecimal allocation segment');
});

test('GAP_P07 D59: the last uint64 serial is valid and the next is invalid', () => {
  const input = {mode: 'faces', uses: [{placement_id: 3}], obstacles: []};
  const identity = serial => ({schema: Ledger.SCHEMA, roots: [{role: 'use', kind: 'placement', id: 3,
    incarnation: '0123456789abcdef0123456789abcdef:' + serial}]});
  assert.doesNotThrow(() => assert.equal(Ledger.validateSourceIdentity(identity('18446744073709551615'), input), true), '2^64-1 is included');
  assert.throws(() => Ledger.validateSourceIdentity(identity('18446744073709551616'), input), /不合法/);
});

test('GAP_P08 D62: a beam source pin cannot identify a same-number column root', () => {
  const input = {mode: 'faces', uses: [{placement_id: 3}], obstacles: [{kind: 'column', id: 7}]};
  const identity = {schema: Ledger.SCHEMA, roots: [
    {role: 'use', kind: 'placement', id: 3, incarnation: mark},
    {role: 'obstacle', kind: 'column', id: 7, incarnation: 'fedcba9876543210fedcba9876543210:8'},
  ]};
  assert.equal(Ledger.validateSourceIdentity(identity, input), true);
  const wrongKind = clone(identity); wrongKind.roots[1].kind = 'beam';
  assert.throws(() => Ledger.validateSourceIdentity(wrongKind, input), /根集合不一致/,
    'D62/D59 keys include kind; the shared RC numeric id is insufficient');
});

const page = () => ({id: 'candidate-page', sourceId: hash, page: 1, imgW: 120, imgH: 90,
  mmPerPx: 10, x: 0, y: 0, rot: 0,
  calibration: {points: [[0, 0], [10, 0]], distanceMm: 100, inputValue: 100, inputUnit: 'mm'}});
// A collection has one shared basis; retirement must remain sticky across later changes.
const sourceRooms = () => ({schema: SourcePlanes.SCHEMA,
  planes: [
    {id: 'plane-a', sourceId: hash, page: 1, coordinateSpace: 'pdf-page-viewport/1', pageSize: [120, 90], calibration: null,
      alignment: {x: 0, y: 0, mmPerPx: 10, rotation: 0}, basisRevision: 1},
    {id: 'plane-b', sourceId: hash, page: 2, coordinateSpace: 'pdf-page-viewport/1', pageSize: [120, 90], calibration: null,
      alignment: {x: 0, y: 0, mmPerPx: 10, rotation: 0}, basisRevision: 1},
  ],
  collections: [{id: 'collection-a', planeId: 'plane-a', roomIds: ['retired', 'live-a']},
    {id: 'collection-b', planeId: 'plane-b', roomIds: ['live-b']}],
  rooms: [
    {id: 'retired', name: '已失去關聯的房間', boundaryRef: {kind: 'boundary', id: 11, associationPin: hash}, acceptedBasisRevision: 1, reviewState: 'needs-reassociation'},
    {id: 'live-a', name: '同來源房間', boundaryRef: {kind: 'boundary', id: 12, associationPin: hash}, acceptedBasisRevision: 1, reviewState: 'confirmed'},
    {id: 'live-b', name: '另一來源房間', boundaryRef: {kind: 'boundary', id: 21, associationPin: hash}, acceptedBasisRevision: 1, reviewState: 'confirmed'},
  ]});

test('GAP_P09 D52: basis change preserves retired identities and only marks its own collection', () => {
  const value = sourceRooms(), before = clone(value);
  assert.equal(SourcePlanes.validate(value), value);
  const changed = SourcePlanes.changeBasis(value, 'plane-a', null, {...value.planes[0].alignment, x: 50});
  assert.deepEqual(changed.rooms.map(room => room.reviewState), ['needs-reassociation', 'needs-review', 'confirmed'],
    'D52 excludes a room that already requires reassociation, and excludes other collections');
  assert.deepEqual(changed.planes.map(plane => plane.basisRevision), [2, 1]);
  assert.deepEqual(changed.rooms.map(room => room.boundaryRef), before.rooms.map(room => room.boundaryRef));
  assert.deepEqual(value, before, 'the candidate basis change must not mutate the committed attachment');
});

test('GAP_P10 I63: later same-number geometry changes cannot revive an unassociated room', () => {
  const value = sourceRooms(), before = clone(value);
  const changed = SourcePlanes.boundaryChanged(value, 11);
  assert.equal(changed.rooms[0].reviewState, 'needs-reassociation',
    'I63 forbids treating a previously unassociated D3 id as a live associated room');
  assert.deepEqual(changed, before, 'unrelated rooms and retained references must remain unchanged');
  assert.deepEqual(value, before);
  const liveChanged = SourcePlanes.boundaryChanged(value, 12);
  assert.deepEqual(liveChanged.rooms.map(room => room.reviewState), ['needs-reassociation', 'needs-review', 'confirmed']);
});

test('GAP_P11 R51: rotating the anchored page changes the prescribed digest', () => {
  const original = page(), rotated = {...original, rot: 90};
  const expected = crypto.createHash('sha256').update(JSON.stringify([
    rotated.id, rotated.sourceId, rotated.page, rotated.imgW, rotated.imgH, rotated.mmPerPx,
    rotated.x, rotated.y, 90, [rotated.calibration.points, 100, 100, 'mm'],
  ])).digest('hex');
  assert.equal(Drafts.pagePin(rotated), expected, 'R51 fixes the array and includes rot');
  assert.notEqual(Drafts.pagePin(rotated), Drafts.pagePin(original));
});
