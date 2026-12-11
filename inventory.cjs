// 用法：node enum_canvas.cjs <repo 根> <輸出 todo 檔>；只讀，不改 repo
'use strict';
const path = require('path'), fs = require('fs'), { spawnSync } = require('child_process');
const root = path.resolve(process.argv[2]), R = require(path.join(root, 'geometry-web/canvas_registry.js'));
const zipManifest = zip => JSON.parse(spawnSync('python', ['-I', '-c',
  'import sys,zipfile\nz=zipfile.ZipFile(sys.argv[1])\nn=[i.filename for i in z.infolist() if i.filename.split("/")[-1]=="manifest.json"]\nprint(z.read(n[0]).decode() if len(n)==1 else "null")',
  zip], { encoding: 'utf8' }).stdout || 'null');
const groups = { 'A 候選(candidate, cost null)': [], 'B 非候選卻沒有成本收據': [], 'C 成本收據來源過期(R386_CANVAS_COST_SOURCE)': [], 'D 無法判定': [] };
for (const file of fs.readdirSync(path.join(root, R.DIRECTORY)).filter(f => f.endsWith('.json')).sort()) {
  const row = JSON.parse(fs.readFileSync(path.join(root, R.DIRECTORY, file), 'utf8')), kind = row.execution.kind;
  if (kind === 'legacy') continue;
  try {
    if (!row.cost) { groups[row.provenance.kind === 'candidate' ? 'A 候選(candidate, cost null)' : 'B 非候選卻沒有成本收據'].push(row.id); continue; }
    const receipt = JSON.parse(fs.readFileSync(path.join(root, row.cost.receipt), 'utf8'));
    const m = zipManifest(path.join(root, receipt.artifact.path));
    let same;
    if (kind === 'driver') { const id = R.driverIdentity(root, row.id); same = m.driver_sha256 === id.sha256 && m.dispatch_sha256 === id.dispatchSha256; }
    else same = m.module_sha256 === R.sourceClosure(root, [row.execution.module], { strict: true }).sha256;
    if (!same) groups['C 成本收據來源過期(R386_CANVAS_COST_SOURCE)'].push(row.id + ' (' + kind + ')');
    if (row.unit === 'auto' && !row.balance) groups['D 無法判定'].push(row.id + ' unit=auto 但沒有 slot proof');
  } catch (error) { groups['D 無法判定'].push(row.id + ' ' + String(error.message).slice(0, 120)); }
}
for (const [title, items] of Object.entries(groups)) { console.log('## ' + title + ': ' + items.length); for (const i of items) console.log('  ' + i); }
const todo = [...new Set(Object.values(groups).flat().map(i => i.split(' ')[0]))].sort();
fs.writeFileSync(process.argv[3], todo.join('\n') + '\n');
console.log('canvas 待量測: ' + todo.length);
