// R12 未核對：服務重啟後開檔。開 11-21b 證據裡（main 1b1c6674 另一個服務實例存的）r12.gcanvas，核對場景逐字、模型庫內容。page.evaluate 只讀。
const L = require('./lib.js');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const O = process.env.OUT, F = path.resolve(O, 'r12-from-evidence.gcanvas');
const R = { steps: [], shots: [] };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R12r-' + n));
const unzip = (f, n) => execFileSync('python3', ['-I', '-c', 'import sys,zipfile;sys.stdout.write(zipfile.ZipFile(sys.argv[1]).read(sys.argv[2]).decode())', f, n]).toString();
(async () => {
  const fileScene = unzip(F, 'world.scene');
  const { b, p, errs } = await L.start();
  const t0 = Date.now(); await L.openProject(p, F);
  let n = 0; for (let i = 0; i < 60 && !(n = await p.evaluate(() => ReferenceWorkspace.getSpaceModels().length)); i++) await p.waitForTimeout(1000);
  const dump = await L.snap(p);
  const models = await p.evaluate(() => ReferenceWorkspace.getSpaceModels().map(m => ({ id: m.id, schema: m.result?.schema, profileRuns: m.input?.profile_runs ?? null, profileVolume: m.result?.summary?.profile_material_volume_mm3 ?? null })));
  R.open = { waitedMs: Date.now() - t0, modelCount: n, models, sceneSameAsFile: dump.trim() === fileScene.trim(), status: await L.status(p), errs: errs.slice() };
  if (!R.open.sceneSameAsFile) { R.fileScene = fileScene; R.dump = dump; }
  console.log(JSON.stringify(R.open));
  await shot(p, '1-opened');
  await p.click('#btnSpaceModels').catch(() => {}); await p.waitForTimeout(1000); await shot(p, '2-model-library');
  R.libraryText = await p.evaluate(() => document.querySelector('#spaceModelsDialog, [data-space-models], dialog[open]')?.innerText.slice(0, 800) || null);
  await p.keyboard.press('Escape');
  const out = path.join(O, 'r12-resaved.gcanvas'); await L.saveProject(p, out);
  R.resavedSceneSame = unzip(out, 'world.scene').trim() === fileScene.trim();
  console.log('resaved scene same', R.resavedSceneSame);
  L.writeJson(path.join(O, 'walk_r12r.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r12r.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
