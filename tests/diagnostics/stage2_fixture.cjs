'use strict';

// H7 的輸入產生器。只產 PDF 與明列試驗輸入，不產預製 gcanvas，
// 不執行 UI／bridge，不產骨架或預期材料量，也不把研究 oracle 當產品授權。
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const SOURCE_HEAD = '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf';
const clone = value => JSON.parse(JSON.stringify(value));
const rect = (width, height) => [[0, 0], [width, 0], [width, height], [0, height]];
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

function createCase() {
  const page = {width: 660, height: 440, coordinates: 'pdfjs-top-left', mmPerUnit: 20, margin: [30, 30]};
  const room = (key, label, pdfLabel, originMm, outerLocalMm = rect(3740, 3301)) => ({
    key, label, pdfLabel, originMm, outerLocalMm,
    polygonPlan: outerLocalMm.map(p => p.map((v, axis) => page.margin[axis] + (originMm[axis] + v) / page.mmPerUnit)),
    holes: [], columns: [], beams: [],
    layout: {pattern: 'straight', lengthAlong: 'v', corner: 'min-min'},
    packages: ['H1', 'H2', 'H3', 'H4', 'H5', 'H6'],
  });
  const rooms = [
    room('bedroom1', '臥房一', 'Bedroom 1', [0, 0]),
    room('bedroom2', '臥房二（交丁）', 'Bedroom 2', [4000, 0]),
    room('bedroom3', '臥房三（維修孔及柱）', 'Bedroom 3', [8000, 0]),
    room('living', 'L 形客廳', 'Living L', [0, 3700], [[0, 0], [3740, 0], [3740, 2000], [2500, 2000], [2500, 3301], [0, 3301]]),
    room('dining', '餐廳（單一直樑）', 'Dining', [4000, 3700]),
  ];
  rooms[1].layout = {pattern: 'stagger', lengthAlong: 'v', corner: 'min-min', stagger: {axis: 'u', valueMm: 457}};
  rooms[2].holes.push({key: 'maintenance', label: '維修孔', pdfLabel: 'Maintenance', rectLocalMm: [200, 500, 500, 900],
    usage: '普通無載重開口；不代替設備荷重或吊掛設計', package: 'H2'});
  rooms[2].columns.push({key: 'column', label: 'RC 柱', pdfLabel: 'Column', rectLocalMm: [1200, 600, 1650, 1050], bottomZMm: 0, topZMm: 3000, package: 'H2'});
  rooms[4].beams.push({key: 'beam', label: 'RC 樑', pdfLabel: 'Beam', rectLocalMm: [0, 1600, 3740, 1700], bottomZMm: 2400, topZMm: 2700, package: 'H4'});
  return {
    schema: 'stage2-house/1', sourceHead: SOURCE_HEAD, units: 'mm', page,
    title: '階段二：三房兩廳單一來源走查',
    inputPolicy: '全部尺寸均為明列試驗輸入；不是產品預設，也不是現場尺寸或施工建議。',
    roomConstruction: '從同一 PDF 經 UI 校準、手動描外環、核對並保存；後續只用本次操作的真實輸出。',
    nativeScene: null,
    calibration: {points: [[30, 405], [230, 405]], distanceMm: 4000},
    finishZMm: 2500, structureSide: 1, roomBottomZMm: 0, roomTopZMm: 3000,
    materials: {panel: {width: 915, length: 1830, thickness: 6}, timber: {width: 27, depth: 33}, gap: 2, maxSecondarySpacing: 367, thresholdMm: 8},
    rooms,
    packages: {
      H1: '第三面以後與整屋候選容量；上限必須由原生讀取，不在夾具預設通過。',
      H2: 'L 形、普通孔與柱的組合以及整屋整批；研究可構造不代表產品已支援。',
      H3: '同一支骨架在一般畫布、面內及 3D 的唯讀呈現與定位。',
      H4: '交丁／完成面與樑的層次、候選仲裁；既有完成面不可刪除後重建來繞路。',
      H5: '窄版操作可達、預覽表及拒絕訊息。',
      H6: '房間待補高度紀錄、來源身分與重開保存。',
    },
    sources: [
      {path: 'tests/r03_composition/cases.py', symbols: ['PARAMETERS', 'base_case', 'room', 'hole', 'column'], note: '矩形、L 形、孔柱與試驗工法值；研究案例，不是能力宣告。'},
      {path: 'tests/r03_composition/beam_cases.py', symbols: ['base_case', 'beam_case'], note: '完成面 z=2500、結構側 +N；樑在 z=2400..2700，兩層相交，須逐層扣除。'},
      {path: '公理層.md', clauses: ['D1', 'D3', 'D43', 'I2', 'I52', 'I53', 'R41', 'R42'], note: '交丁 u=457 為本例明設合法整數（非 917 的整數倍），不新增相位或材料政策。'},
    ],
  };
}

function requireCase(ok, marker) { if (!ok) throw new Error(marker); }
function bounds(points) { return [Math.min(...points.map(p => p[0])), Math.min(...points.map(p => p[1])), Math.max(...points.map(p => p[0])), Math.max(...points.map(p => p[1]))]; }
function isInside(p, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const a = polygon[j], b = polygon[i];
    if ((a[0] === b[0] && p[0] === a[0] && p[1] >= Math.min(a[1], b[1]) && p[1] <= Math.max(a[1], b[1])) ||
        (a[1] === b[1] && p[1] === a[1] && p[0] >= Math.min(a[0], b[0]) && p[0] <= Math.max(a[0], b[0]))) return true;
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}
function validateCase(c) {
  requireCase(c?.schema === 'stage2-house/1' && c.rooms?.length === 5, 'H7_FIXTURE_CASE_SCHEMA');
  const {page} = c;
  requireCase(page.coordinates === 'pdfjs-top-left' && page.mmPerUnit > 0, 'H7_FIXTURE_PAGE_BASIS');
  const boxes = [];
  for (const room of c.rooms) {
    requireCase(room.outerLocalMm.length === room.polygonPlan.length, 'H7_FIXTURE_COORDINATE_MATCH');
    room.outerLocalMm.forEach((p, i) => {
      requireCase(p.length === 2 && p.every(Number.isInteger), 'H7_FIXTURE_INTEGER_MM');
      const next = room.outerLocalMm[(i + 1) % room.outerLocalMm.length];
      requireCase((p[0] === next[0]) !== (p[1] === next[1]), 'H7_FIXTURE_ORTHOGONAL_OUTLINE');
      p.forEach((v, axis) => {
        const expected = page.margin[axis] + (room.originMm[axis] + v) / page.mmPerUnit;
        requireCase(room.polygonPlan[i][axis] === expected, 'H7_FIXTURE_COORDINATE_MATCH');
        requireCase(expected > 0 && expected < [page.width, page.height][axis], 'H7_FIXTURE_ON_PDF_PAGE');
      });
    });
    const box = bounds(room.outerLocalMm.map(p => p.map((v, axis) => room.originMm[axis] + v)));
    requireCase(boxes.every(b => box[2] <= b[0] || b[2] <= box[0] || box[3] <= b[1] || b[3] <= box[1]), 'H7_FIXTURE_ROOMS_DISJOINT');
    boxes.push(box);
    for (const obstacle of [...room.holes, ...room.columns, ...room.beams]) {
      const [x0, y0, x1, y1] = obstacle.rectLocalMm;
      requireCase(obstacle.rectLocalMm.every(Number.isInteger) && x0 < x1 && y0 < y1, 'H7_FIXTURE_OBSTACLE_RECT');
      const probes = [[x0,y0],[x1,y0],[x1,y1],[x0,y1],[(x0+x1)/2,y0],[x1,(y0+y1)/2],[(x0+x1)/2,y1],[x0,(y0+y1)/2]];
      requireCase(probes.every(p => isInside(p, room.outerLocalMm)), 'H7_FIXTURE_OBSTACLE_IN_ROOM');
    }
  }
  return true;
}

function createPdf(input = createCase()) {
  const c = clone(input);
  validateCase(c);
  const n = value => Number(value.toFixed(4)).toString();
  const pdfPoint = p => `${n(p[0])} ${n(c.page.height - p[1])}`;
  const textAt = (p, label, size = 9) => `BT /F1 ${size} Tf ${pdfPoint(p)} Td (${label.replace(/[()\\]/g, '\\$&')}) Tj ET`;
  const ring = points => points.map((p, i) => `${pdfPoint(p)} ${i ? 'l' : 'm'}`).join(' ') + ' h S';
  const stream = ['0 0 0 RG 0.5 w', textAt([30, 16], 'H7 / 3 bedrooms + 2 living spaces / explicit test inputs', 10)];
  for (const room of c.rooms) {
    const [left, top] = room.polygonPlan[0];
    stream.push('0 0 0 RG [] 0 d 0.5 w', ring(room.polygonPlan),
      textAt([left + 8, top + 16], room.pdfLabel), textAt([left + 8, top + (room.holes.length ? 150 : 27)], '3740 x 3301 mm', 8));
    if (room.key === 'living') stream.push(textAt([left + 12, top + 145], 'notch 1240 x 1301 mm', 8));
    if (room.layout.pattern === 'stagger') stream.push(textAt([left + 8, top + 40], 'u +457 mm', 8));
    for (const [kind, obstacles, colour] of [['holes', room.holes, '0.8 0 0'], ['columns', room.columns, '0 0.25 0.8'], ['beams', room.beams, '0.55 0 0.7']]) {
      for (const obstacle of obstacles) {
        const [x0, y0, x1, y1] = obstacle.rectLocalMm;
        const points = [[x0,y0],[x1,y0],[x1,y1],[x0,y1]].map(p => p.map((v, axis) => c.page.margin[axis] + (room.originMm[axis] + v) / c.page.mmPerUnit));
        stream.push(colour + ' RG 0.6 w ' + (kind === 'holes' ? '[2 2]' : '[]') + ' 0 d', ring(points), '0 0 0 rg',
          textAt([points[0][0], points[0][1] + (kind === 'beams' ? -4 : 7)], obstacle.pdfLabel, 7),
          textAt([points[0][0], points[3][1] + 9], `${x1-x0} x ${y1-y0} mm`, 6));
      }
    }
  }
  const [a, b] = c.calibration.points;
  stream.push('0 0 0 RG [] 0 d 0.6 w', `${pdfPoint(a)} m ${pdfPoint(b)} l S`,
    ...[a,b].map(p => `${pdfPoint([p[0],p[1]-3])} m ${pdfPoint([p[0],p[1]+3])} l S`),
    textAt([(a[0]+b[0])/2-20,a[1]-5], '4000 mm', 10),
    textAt([280, 405], 'Finish z=2500; room z=0..3000 mm', 8),
    textAt([280, 419], 'Beam z=2400..2700; column z=0..3000 mm', 8));
  const body = stream.join('\n') + '\n';
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${c.page.width} ${c.page.height}] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>`,
    `<< /Length ${Buffer.byteLength(body, 'ascii')} >>\nstream\n${body}endstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    '<< /Producer (geometry-axiom H7 input generator) /Title (H7 stage-two input plan) >>',
  ];
  let pdf = '%PDF-1.4\n';
  const offsets = [];
  objects.forEach((object, i) => { offsets.push(Buffer.byteLength(pdf, 'ascii')); pdf += `${i+1} 0 obj\n${object}\nendobj\n`; });
  const xref = Buffer.byteLength(pdf, 'ascii');
  pdf += `xref\n0 ${objects.length+1}\n0000000000 65535 f \n`;
  pdf += offsets.map(offset => String(offset).padStart(10, '0') + ' 00000 n \n').join('');
  pdf += `trailer\n<< /Size ${objects.length+1} /Root 1 0 R /Info 6 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(pdf, 'ascii');
}

function writeFixture(directory) {
  fs.mkdirSync(directory, {recursive: true});
  const spec = createCase(), pdf = createPdf(spec), json = Buffer.from(JSON.stringify(spec, null, 2) + '\n');
  fs.writeFileSync(path.join(directory, 'house-stage2.pdf'), pdf);
  fs.writeFileSync(path.join(directory, 'house-stage2.json'), json);
  return {pdf: {file: 'house-stage2.pdf', bytes: pdf.length, sha256: sha(pdf)}, case: {file: 'house-stage2.json', bytes: json.length, sha256: sha(json)}};
}

module.exports = {createCase, createPdf, validateCase, writeFixture};
if (require.main === module) {
  if (process.argv.length !== 4 || process.argv[2] !== '--out') throw new Error('用法：node tests/diagnostics/stage2_fixture.cjs --out <輸出目錄>');
  console.log(JSON.stringify(writeFixture(path.resolve(process.argv[3])), null, 2));
}
