'use strict';

// H7：只驗程式化來源夾具；不冒充 Chromium 或產品驗收。
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {createHash} = require('node:crypto');
const generator = path.join(__dirname, 'stage2_fixture.cjs');
const exists = fs.existsSync(generator);
const fixture = exists ? require(generator) : null;
const ready = {skip: exists ? false : '尚未實作：H7_FIXTURE_GENERATOR_PRESENT'};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

test('H7_FIXTURE_GENERATOR_PRESENT', () => {
  assert.ok(exists, 'H7_FIXTURE_GENERATOR_PRESENT：需要可執行的 PDF／案例產生器');
});

test('H7_FIXTURE_FIVE_ROOMS_AND_REAL_OBSTACLES', ready, () => {
  const c = fixture.createCase();
  assert.equal(c.schema, 'stage2-house/1');
  assert.deepEqual(c.rooms.map(r => r.key), ['bedroom1', 'bedroom2', 'bedroom3', 'living', 'dining']);
  assert.deepEqual(c.rooms.map(r => r.outerLocalMm.length), [4, 4, 4, 6, 4]);
  assert.equal(c.rooms.filter(r => r.holes.length).length, 1);
  assert.equal(c.rooms.filter(r => r.columns.length).length, 1);
  assert.equal(c.rooms.filter(r => r.beams.length).length, 1);
  assert.equal(c.rooms.find(r => r.holes.length).key, c.rooms.find(r => r.columns.length).key);
  assert.deepEqual(c.rooms.find(r => r.key === 'bedroom3').holes[0].rectLocalMm, [200, 500, 500, 900]);
  assert.deepEqual(c.rooms.find(r => r.key === 'dining').beams[0].rectLocalMm, [0, 1600, 3740, 1700]);
  assert.equal(c.rooms.find(r => r.key === 'bedroom2').layout.pattern, 'stagger');
  assert.equal(c.rooms.find(r => r.key === 'bedroom2').layout.stagger.axis, 'u');
  assert.equal(c.rooms.find(r => r.key === 'bedroom2').layout.stagger.valueMm, 457);
  assert.ok(c.roomConstruction.includes('UI'));
  assert.equal(c.nativeScene, null, '不可用預製場景替換走查中的專案');
});

test('H7_FIXTURE_CALIBRATION_AND_VERTEX_MAPPING', ready, () => {
  const c = fixture.createCase();
  assert.equal(c.page.coordinates, 'pdfjs-top-left');
  const [a, b] = c.calibration.points;
  assert.equal(Math.hypot(b[0] - a[0], b[1] - a[1]) * c.page.mmPerUnit, c.calibration.distanceMm);
  assert.equal(c.calibration.distanceMm, 4000);
  for (const room of c.rooms) {
    assert.equal(room.polygonPlan.length, room.outerLocalMm.length);
    room.outerLocalMm.forEach((p, i) => {
      assert.deepEqual(room.polygonPlan[i], p.map((v, axis) => c.page.margin[axis] + (room.originMm[axis] + v) / c.page.mmPerUnit));
      room.polygonPlan[i].forEach((v, axis) => assert.ok(v > 0 && v < [c.page.width, c.page.height][axis]));
    });
  }
});

test('H7_FIXTURE_DIMENSIONS_ARE_EXPLICIT_TEST_INPUTS', ready, () => {
  const c = fixture.createCase();
  assert.equal(c.units, 'mm');
  assert.equal(c.sourceHead, '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf');
  assert.deepEqual(c.materials.panel, {width: 915, length: 1830, thickness: 6});
  assert.deepEqual(c.materials.timber, {width: 27, depth: 33});
  assert.equal(c.materials.gap, 2);
  assert.equal(c.materials.maxSecondarySpacing, 367);
  assert.equal(c.materials.thresholdMm, 8);
  assert.equal(c.finishZMm, 2500);
  assert.match(c.inputPolicy, /試驗輸入/);
  assert.match(c.inputPolicy, /不是.*預設/);
  assert.ok(c.sources.some(s => s.path === 'tests/r03_composition/cases.py'));
  assert.ok(c.sources.some(s => s.path === 'tests/r03_composition/beam_cases.py'));
  assert.ok(c.sources.some(s => s.path === '公理層.md' && s.clauses.includes('I52')));
  assert.ok(c.packages.H1 && c.packages.H2 && c.packages.H3 && c.packages.H4 && c.packages.H5 && c.packages.H6);
});

function inspectPdf(bytes) {
  assert.ok(Buffer.isBuffer(bytes), 'H7_FIXTURE_PDF_IS_BYTES');
  const text = bytes.toString('ascii');
  assert.match(text, /^%PDF-1\.4\n/);
  assert.match(text, /\/Count 1\b/);
  const xref = /startxref\n(\d+)\n%%EOF\n$/.exec(text);
  assert.ok(xref, 'H7_FIXTURE_PDF_XREF_PRESENT');
  const tail = text.slice(Number(xref[1]));
  assert.ok(tail.startsWith('xref\n'), 'H7_FIXTURE_PDF_XREF_OFFSET');
  const lines = tail.split('\n');
  const count = Number(lines[1].split(' ')[1]);
  assert.equal(count, 7, 'H7_FIXTURE_PDF_EXACT_OBJECTS');
  for (let i = 1; i < count; i++) {
    const offset = Number(lines[2 + i].slice(0, 10));
    assert.ok(text.slice(offset).startsWith(`${i} 0 obj\n`), 'H7_FIXTURE_PDF_OBJECT_OFFSET_' + i);
  }
  const stream = /<< \/Length (\d+) >>\nstream\n([\s\S]*?)endstream/.exec(text);
  assert.ok(stream, 'H7_FIXTURE_PDF_STREAM_PRESENT');
  assert.equal(Buffer.byteLength(stream[2], 'ascii'), Number(stream[1]), 'H7_FIXTURE_PDF_STREAM_LENGTH');
  for (const label of ['Bedroom 1', 'Bedroom 2', 'Bedroom 3', 'Living L', 'Dining', 'Maintenance', 'Column', 'Beam', '4000 mm']) assert.ok(stream[2].includes('(' + label + ')'), 'H7_FIXTURE_PDF_LABEL_' + label);
  return text;
}

test('H7_FIXTURE_PDF_IS_DETERMINISTIC_AND_COMPLETE', ready, () => {
  const a = fixture.createPdf(fixture.createCase());
  const b = fixture.createPdf(fixture.createCase());
  inspectPdf(a);
  assert.deepEqual(a, b);
  assert.ok(a.length < 16000, '只提交產生器，不需要大型二進位夾具');
  assert.ok(!a.includes(Buffer.from('/JavaScript')));
  assert.ok(!a.includes(Buffer.from('/EmbeddedFiles')));
});

test('H7_FIXTURE_PDF_NEGATIVE_CONTROL_NAMES_BROKEN_OFFSET', ready, () => {
  const good = fixture.createPdf(fixture.createCase()).toString('ascii');
  const broken = good.replace(/startxref\n\d+\n/, 'startxref\n0\n');
  assert.throws(() => inspectPdf(Buffer.from(broken, 'ascii')), /H7_FIXTURE_PDF_XREF_OFFSET/);
  assert.doesNotThrow(() => inspectPdf(Buffer.from(good, 'ascii')));
});

test('H7_FIXTURE_WRITES_ONLY_PDF_AND_INPUT_SPEC', ready, () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'h7-fixture-'));
  try {
    const result = fixture.writeFixture(directory);
    assert.deepEqual(fs.readdirSync(directory).sort(), ['house-stage2.json', 'house-stage2.pdf']);
    const pdf = fs.readFileSync(path.join(directory, 'house-stage2.pdf'));
    const json = fs.readFileSync(path.join(directory, 'house-stage2.json'));
    inspectPdf(pdf);
    assert.equal(result.pdf.bytes, pdf.length);
    assert.equal(result.pdf.sha256, sha(pdf));
    assert.equal(result.case.bytes, json.length);
    assert.equal(result.case.sha256, sha(json));
    assert.deepEqual(JSON.parse(json), fixture.createCase());
    assert.ok(json.at(-1) === 10 && !json.includes(13), 'JSON 為純 LF 且末尾有換行');
  } finally { fs.rmSync(directory, {recursive: true, force: true}); }
});

test('H7_FIXTURE_REJECTS_MISMATCHED_COORDINATES', ready, () => {
  const c = fixture.createCase();
  c.rooms[0].polygonPlan[1][0] += 1;
  assert.throws(() => fixture.createPdf(c), /H7_FIXTURE_COORDINATE_MATCH/);
});

test('H7_FIXTURE_REJECTS_OVERLAPPING_ROOM_LAYOUT', ready, () => {
  const c = fixture.createCase();
  c.rooms[1].originMm = c.rooms[0].originMm.slice();
  c.rooms[1].polygonPlan = c.rooms[0].polygonPlan.map(p => p.slice());
  assert.throws(() => fixture.createPdf(c), /H7_FIXTURE_ROOMS_DISJOINT/);
});

test('H7_FIXTURE_REJECTS_OUTSIDE_MAINTENANCE_OPENING', ready, () => {
  const c = fixture.createCase();
  c.rooms[2].holes[0].rectLocalMm = [3700, 500, 4000, 900];
  assert.throws(() => fixture.createPdf(c), /H7_FIXTURE_OBSTACLE_IN_ROOM/);
});
