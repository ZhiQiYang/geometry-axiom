// R04 未核對：512 支場景的復原／重做歷史與另存冷開。場景來自 evidence/l4-cloud-20261113/scenes/single-0512.scene。
// 只用 UI（檔案選單、面內選取與浮動列刪除、面內復原／重做）；page.evaluate 只讀 dump、fe.timbers（換算點擊位置）。
const L = require('./lib.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; const SCENE = path.join(O, 'single-0512.scene');
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 600)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R04x-' + n));
const count = s => (s.match(/^timber /mg) || []).length;
(async () => {
  let { b, p, errs } = await L.start();
  await L.newProject(p);
  let t = Date.now(); await L.openScene(p, SCENE);
  let s0 = await L.snap(p); for (let i = 0; i < 30 && count(s0) < 512; i++) { await p.waitForTimeout(1000); s0 = await L.snap(p); }
  step('opened', { ms: Date.now() - t, timbers: count(s0) });
  await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300);
  await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1000); t = Date.now(); for (let i = 0; i < 240 && !(await p.evaluate(() => (fe.timbers || []).length)); i++) await p.waitForTimeout(250);
  step('face-loaded', { ms: Date.now() - t, feTimbers: await p.evaluate(() => (fe.timbers || []).length) }); await L.lesson(p);
  await shot(p, '1-face-512');
  // 選一支角材（取 fe.timbers 裡最後一支的中點）→ 浮動列「刪除」
  await p.click('[data-face-tool="select"]'); await p.waitForTimeout(400); await L.lesson(p);
  const target = await p.evaluate(() => { const t = fe.timbers[fe.timbers.length - 1]; return { id: t.id, pt: t.dir.endsWith('v') ? [t.centerline, t.v + t.length / 2] : [t.u + t.length / 2, t.centerline] }; });
  const c = await L.pt(p, target.pt[0], target.pt[1]); await p.mouse.click(c.x, c.y); await p.waitForTimeout(1200);
  step('selected', { target, sel: await p.evaluate(() => fe.sel) });
  t = Date.now(); await p.locator('#feActionBar button').filter({ hasText: '刪除' }).first().click();
  for (let i = 0; i < 60 && !(await p.evaluate(() => !!document.querySelector('.reference-impact[open]'))); i++) await p.waitForTimeout(250);
  const dlgMs = Date.now() - t; await shot(p, '2-delete-preview');
  t = Date.now(); await p.click('.reference-impact[open] #impact-confirm'); let s1 = await L.snap(p); for (let i = 0; i < 60 && count(s1) !== 511; i++) { await p.waitForTimeout(250); s1 = await L.snap(p); }
  step('deleted', { previewMs: dlgMs, confirmMs: Date.now() - t, timbers: count(s1) });
  t = Date.now(); await p.click('#faceUndoButton'); let s2 = await L.snap(p); for (let i = 0; i < 60 && count(s2) !== 512; i++) { await p.waitForTimeout(250); s2 = await L.snap(p); }
  step('undo', { ms: Date.now() - t, timbers: count(s2), exact: s2 === s0 }); fs.writeFileSync(path.join(O, 'dump-0-opened.scene'), s0); fs.writeFileSync(path.join(O, 'dump-1-deleted.scene'), s1); fs.writeFileSync(path.join(O, 'dump-2-undo.scene'), s2);
  t = Date.now(); await p.click('#faceRedoButton'); let s3 = await L.snap(p); for (let i = 0; i < 60 && count(s3) !== 511; i++) { await p.waitForTimeout(250); s3 = await L.snap(p); }
  step('redo', { ms: Date.now() - t, timbers: count(s3), exact: s3 === s1 });
  await p.click('#faceUndoButton'); let s4 = await L.snap(p); for (let i = 0; i < 60 && count(s4) !== 512; i++) { await p.waitForTimeout(250); s4 = await L.snap(p); }
  step('undo-again', { timbers: count(s4), exact: s4 === s0 }); await shot(p, '3-after-undo');
  await p.locator('button:visible', { hasText: '物件畫布' }).first().click(); await p.waitForTimeout(800);
  const file = path.join(O, 'r04-512.gcanvas'); t = Date.now(); await L.saveProject(p, file); step('saved', { ms: Date.now() - t, bytes: fs.statSync(file).size });
  R.errsA = errs.slice(); await b.close();
  ({ b, p, errs } = await L.start());
  t = Date.now(); await L.openProject(p, file);
  let s5 = await L.snap(p); for (let i = 0; i < 60 && count(s5) < 512; i++) { await p.waitForTimeout(500); s5 = await L.snap(p); }
  step('cold-open', { ms: Date.now() - t, timbers: count(s5), exact: s5 === s4, status: await L.status(p) }); await shot(p, '4-cold-open');
  R.errsB = errs; L.writeJson(path.join(O, 'walk_r04x.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r04x.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
