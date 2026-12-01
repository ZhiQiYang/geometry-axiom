#!/usr/bin/env node
// X1 diagnostic adapter. Execute actual PDF/parser/calibration and material
// evaluators; this is not an App, Chromium or uninterrupted-flow receipt.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {parseArgs} from 'node:util';

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const {values} = parseArgs({options: {
  mode: {type: 'string'}, out: {type: 'string'}, references: {type: 'string'},
  surface: {type: 'string'},
}});
assert(['source', 'procurement'].includes(values.mode) && values.out,
  'usage: --mode source|procurement --out FILE [--references FILE --surface ID]');
const hash = data => createHash('sha256').update(data).digest('hex');
const plain = value => JSON.parse(JSON.stringify(value));
const output = {schema: 'x1-workflow-values/1', mode: values.mode,
  chromiumRun: false, node: process.version, files: {}};
function source(name) {
  const data = fs.readFileSync(path.join(root, name));
  output.files[name] = {bytes: data.length, sha256: hash(data)};
  return data;
}

if (values.mode === 'source') {
  // Standard language intrinsics required by the vendored PDF.js in Node 24.
  // There is no PDF operator, page, geometry, DOM or canvas substitute here.
  if (!Uint8Array.prototype.toHex) Object.defineProperty(Uint8Array.prototype, 'toHex', {
    value() {return Buffer.from(this.buffer, this.byteOffset, this.byteLength).toString('hex');},
  });
  for (const type of [Map, WeakMap]) if (!type.prototype.getOrInsertComputed) {
    Object.defineProperty(type.prototype, 'getOrInsertComputed', {
      value(key, compute) {if (this.has(key)) return this.get(key);
        const value = compute(key); this.set(key, value); return value;},
    });
  }
  const pdfjs = await import('../../geometry-web/vendor/pdfjs-dist/build/pdf.mjs');
  const R = require('../../geometry-web/room-outline.js');
  const P = require('../../geometry-web/project-store.js');
  const fixture = 'geometry-web/docs/fixtures/issue54-public-rooms.pdf';
  const pdf = source(fixture);
  for (const name of ['geometry-web/room-outline.js', 'geometry-web/project-store.js',
    'geometry-web/vendor/pdfjs-dist/build/pdf.mjs',
    'geometry-web/vendor/pdfjs-dist/build/pdf.worker.mjs']) source(name);
  const task = pdfjs.getDocument({data: new Uint8Array(pdf), useSystemFonts: true,
    disableFontFace: true, isEvalSupported: false});
  try {
    const document = await task.promise, page = await document.getPage(1);
    const viewport = page.getViewport({scale: 1}), operators = await page.getOperatorList();
    const obstacles = R.pdfObstacles(operators, pdfjs.OPS, viewport);
    const picked = R.region(obstacles, [60, 60], [0, 0, viewport.width, viewport.height]);
    assert(picked && picked.points, 'X1_PDF_ROOM_CANDIDATE: actual PDF must yield a room');
    output.pdf = {fixture, sha256: hash(pdf), pages: document.numPages, page: 1,
      width: viewport.width, height: viewport.height, transform: viewport.transform,
      operatorCount: operators.fnArray.length, obstacles: plain(obstacles), candidate: plain(picked)};
    const app = source('geometry-web/app.js').toString('utf8');
    const between = (start, end) => {
      const a = app.indexOf(start), b = app.indexOf(end, a + start.length);
      assert(a >= 0 && b > a && app.indexOf(start, a + 1) < 0, 'X1_APP_SOURCE_ANCHOR: ' + start);
      return app.slice(a, b);
    };
    const ul = {id: 'x1-public-page', sourceId: hash(pdf), page: 1,
      imgW: viewport.width, imgH: viewport.height, x: 0, y: 0, rot: 0, mmPerPx: 1};
    const points = [[30, 30], [230, 30]], metadataCalls = [];
    const context = vm.createContext({
      oc: {edit: {bid: 1}, underlays: {1: ul}}, fe: {ulCalib: {pts: points}},
      window: {}, feUnderlayEditable: () => true,
      ReferenceWorkspace: {calibrated: (...args) => metadataCalls.push(plain(args))},
      RoomOutlineWorkspace: {calibrated() {}}, drawFaceEditor() {}, renderFaceInspector() {},
      document: {getElementById: () => null}, toast: message => {throw Error(message);},
    });
    vm.runInContext(between('function feUlCenter(ul) {', 'function feUlMmToImg(ul, mx, my) {') +
      '\n' + between('function feUnderlayApplyScale(', 'function feUnderlayRemove('), context,
    {filename: 'actual-app-x1-calibration.js'});
    assert.equal(context.feUnderlayApplyScale(2000, 2000, 'mm'), true, 'X1_TWO_POINT_CALIBRATION');
    assert.equal(ul.mmPerPx, 10, 'X1_CALIBRATION_MM_SCALE');
    assert.deepEqual(metadataCalls, [[1, points, 2000, 2000, 'mm']], 'X1_CALIBRATION_METADATA_HANDOFF');
    const transformed = picked.points.map(point => context.feUlImgToMm(ul, ...point));
    const proposal = R.integerProposal(transformed);
    assert(proposal && proposal.points, 'X1_REVIEWED_INTEGER_PROPOSAL');
    assert.deepEqual(plain(proposal.points), [[320, 320], [2280, 320], [2280, 1480], [320, 1480]],
      'X1_PDF_TO_INTEGER_ROOM_EXACT');
    output.calibration = {points, knownDistanceMm: 2000, mmPerPx: ul.mmPerPx,
      execution: 'actual App functions in Node VM',
      substitutedPlumbing: ['editability gate', 'metadata storage callback', 'drawing/inspector DOM callbacks'],
      notValidated: ['browser file import', 'pointer input', 'ReferenceWorkspace persistence', 'UI review/confirmation']};
    output.reviewedRoom = plain(proposal);
    output.hostReaderCapabilities = P.readerCapabilities([], {cutting: true});
  } finally {await task.destroy();}
} else {
  assert(values.references && /^\d+$/.test(values.surface || ''), 'X1_PROCUREMENT_INPUTS_REQUIRED');
  const S = require('../../geometry-web/timber-schedule.js');
  const C = require('../../geometry-web/cutting-plan.js');
  source('geometry-web/timber-schedule.js'); source('geometry-web/cutting-plan.js');
  for (const name of ['geometry-web/cutting-settings.js', 'geometry-app/application.js',
    'geometry-templates/woodworking/frontend.js', 'geometry-templates/woodworking/cutting.js']) source(name);
  const referenceBytes = fs.readFileSync(values.references);
  const references = JSON.parse(referenceBytes), surface = Number(values.surface);
  assert(references.ok, 'X1_NATIVE_REFERENCES_OK');
  const schedule = S.derive(references, surface);
  assert(schedule.rows.length > 0, 'X1_NATIVE_TIMBERS_REACH_SCHEDULE');
  const settings = {kerf: 3, allowance: 0, minRemnant: 300,
    stockTypes: [{key: 1, name: 'X1 明示試料', section: [27, 33], material: null,
      length: 6000, endTrim: 5}], remnants: [], nextStockKey: 2, nextRemnantKey: 1};
  const plan = await C.evaluate(references, settings,
    {world: {kind: 'live'}, scopes: [{surface, ids: null}]});
  assert.equal(plan.status, 'COMPLETE', 'X1_CUTTING_COMPLETE_WITH_EXPLICIT_STOCK');
  const verify = C.verify(plan, schedule.rows.map(row => row.id));
  assert.equal(verify, true, 'X1_CUTTING_CONSERVATION_AND_MEMBER_COVERAGE');
  output.references = {sha256: hash(referenceBytes), sourceFingerprint: references.sourceFingerprint};
  output.schedule = schedule; output.settings = settings; output.plan = plan;
  output.procurement = plan.groups.map(group => ({section: group.stockType.section,
    newStockCount: group.newStockCount, stockCount: group.stocks.length}));
  output.claim = 'Actual native references consumed by actual schedule/cutting modules; local seam only.';
}
fs.mkdirSync(path.dirname(path.resolve(values.out)), {recursive: true});
fs.writeFileSync(values.out, JSON.stringify(output, null, 2) + '\n');
console.log(JSON.stringify({schema: output.schema, mode: values.mode,
  assertions: 'passed', chromiumRun: false, output: values.out}));
