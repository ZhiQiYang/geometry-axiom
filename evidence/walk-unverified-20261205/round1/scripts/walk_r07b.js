// R07 未核對：暫停候選後不保存，關掉整個瀏覽器（同一 profile）再開。改自 evidence/l4-cloud-20261114/scripts/walk_r07r.js。
// page.evaluate 只讀畫面與 ReferenceWorkspace.getProjectInfo()／active(1)。
const { chromium } = require('playwright');
const L = require('./lib.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const PROFILE = path.join(O, 'profile'); const IMG = path.join(__dirname, 'two-room.png');
const URL_ = process.env.APP_URL || 'http://localhost:18871/';
const R = { shots: [] };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R07b-' + n));
const recovery = p => p.evaluate(() => { const i = ReferenceWorkspace.getProjectInfo(); return { state: i.recovery?.state, message: i.recovery?.message, name: i.name }; }).catch(e => 'ERR ' + e.message);
const text = (p, sel) => p.$eval(sel, e => e.innerText.replace(/\s+\n/g, '\n').trim()).catch(() => null);
async function launch() {
  const ctx = await chromium.launchPersistentContext(PROFILE, { executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'], viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1, acceptDownloads: true });
  const p = ctx.pages()[0] || await ctx.newPage(); const errs = [];
  p.on('pageerror', e => errs.push('PAGEERR ' + e)); p.on('dialog', d => { errs.push('DIALOG ' + d.message()); p._accept ? d.accept(p._promptText) : d.dismiss(); });
  await p.goto(URL_, { waitUntil: 'networkidle' }); await p.waitForTimeout(1500); await L.lesson(p);
  return { ctx, p, errs };
}
async function enterFace(p) {
  await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300);
  await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p);
  await p.click('[data-fi-tab="underlay"]'); await p.waitForTimeout(700);
}
async function clickImgPx(p, x, y) {
  const pt = await p.evaluate(([x, y]) => { const q = feUlImgToMm(ReferenceWorkspace.active(1), x, y), r = document.getElementById('faceEditorSvg').getBoundingClientRect(); return { x: r.left + fe.panX + q[0] * fe.zoom, y: r.top + fe.panY + q[1] * fe.zoom }; }, [x, y]);
  await p.mouse.click(pt.x, pt.y); await p.waitForTimeout(150);
}
(async () => {
  let { ctx, p, errs } = await launch();
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  await enterFace(p); await L.noPickers(p);
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 15000 }), p.click('#refImport')]);
  await fc.setFiles(IMG); await p.waitForTimeout(1500); await p.click('#refApply'); await p.waitForTimeout(1500);
  await p.click('#ulCalibStart'); await p.waitForTimeout(300); await clickImgPx(p, 30, 30); await clickImgPx(p, 290, 30);
  await p.fill('#ulCalibDist', '2600'); await p.click('#ulCalibApply'); await p.waitForTimeout(1000);
  await p.selectOption('#roomNewMethod', 'candidates'); await p.waitForTimeout(400);
  await p.click('#roomNew'); await p.waitForTimeout(3500); await p.click('#roomCandidatesPark'); await p.waitForTimeout(1500);
  R.parked = await text(p, '#roomCandidates'); R.candidatesBefore = await p.locator('[data-room-candidate]').count();
  R.mmPerPxBefore = await p.evaluate(() => ReferenceWorkspace.active(1)?.mmPerPx);
  await shot(p, '1-parked');
  await p.locator('button:visible', { hasText: '物件畫布' }).first().click(); await p.waitForTimeout(800);
  for (const t0 = Date.now(); Date.now() - t0 < 20000; await p.waitForTimeout(250)) { const x = await recovery(p); if (x?.state === 'ready') break; }
  R.recoveryBefore = await recovery(p); R.sceneBefore = await L.snap(p);
  R.statusBefore = await L.status(p);
  // 關掉整個瀏覽器（不保存）
  R.errsA = errs.slice(); await ctx.close();
  ({ ctx, p, errs } = await launch());
  R.states = [];
  for (const t0 = Date.now(); Date.now() - t0 < 10000; await p.waitForTimeout(200)) { const x = await recovery(p); const st = typeof x === 'object' ? x.state : String(x); if (R.states.at(-1)?.state !== st) R.states.push({ ms: Date.now() - t0, state: st, message: x?.message }); }
  R.recoveryAfter = await recovery(p); R.statusAfter = await L.status(p);
  R.sceneAfter = await L.snap(p); R.sceneSameAsBefore = R.sceneAfter === R.sceneBefore;
  await shot(p, '2-after-browser-restart');
  await enterFace(p);
  R.mmPerPxAfter = await p.evaluate(() => ReferenceWorkspace.active(1)?.mmPerPx ?? null).catch(() => null);
  R.candidatesAfter = await p.locator('[data-room-candidate]').count(); R.paneAfter = await text(p, '#roomCandidates');
  R.underlayAfter = await text(p, '[data-fi-pane="underlay"]').then(t => t && t.slice(0, 400));
  await shot(p, '3-face-after-restart');
  R.errsB = errs; await ctx.close();
  delete R.sceneBefore; L.writeJson(path.join(O, 'walk_r07b.result.json'), R); console.log(JSON.stringify(R, null, 1).slice(0, 4000));
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r07b.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
