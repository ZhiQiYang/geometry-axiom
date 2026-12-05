// R12「來源在預覽途中改變」：瀏覽器 1 開著「採用現行來源」預覽，另一個獨立瀏覽器（另一個 profile）在同一服務改拉伸件長度，瀏覽器 1 再確認。
// helper 改自 evidence/l4-cloud-20261121b/scripts/walk_r12.js；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js'); const fs = require('fs'), path = require('path');
const S = path.resolve(__dirname, '..'), O = path.join(S, 'r12s'); fs.mkdirSync(O, { recursive: true });
const R = { steps: [] }; const step = (n, d) => { R.steps.push({ n, ...d }); console.log('STEP', n, JSON.stringify(d).slice(0, 1200)); };
const gotIt = L.lesson;
const idle = p => p.waitForFunction(() => connection.phase === 'ready' && !ReferenceWorkspace.busy && !oc.busy, null, { timeout: 30000 });
const hist = p => p.evaluate(() => ({ undo: ReferenceWorkspace.history.undo.length, redo: ReferenceWorkspace.history.redo.length }));
const state = async p => ({ world: await L.snap(p), models: await p.evaluate(() => JSON.stringify(ReferenceWorkspace.getSpaceModels())), hist: await hist(p) });
const sameState = (a, b) => a.world === b.world && a.models === b.models && JSON.stringify(a.hist) === JSON.stringify(b.hist);
const muUi = p => p.evaluate(() => { const q = id => document.getElementById(id); return { phase: ModelUpdateApp.snapshot().phase, profiles: [...document.querySelectorAll('[data-mu-profile-run]')].map(e => ({ id: Number(e.dataset.muProfileRun), checked: e.checked })), status: (q('muStatus')?.textContent || '').trim().slice(0, 400), review: q('muDiff')?.textContent.replace(/\s+/g, ' ').trim().slice(0, 700), applyDisabled: q('muApply')?.disabled }; });
const runLen = p => p.evaluate(async () => (await apiRequest('section-profile-read')).state.runs.map(x => [x.value.id, x.length ?? x.value.length?.value]));
async function backToCanvas(p) { if (await p.evaluate(() => !!document.getElementById('smWorkspace')?.open)) { await p.click('#smClose'); await p.waitForTimeout(600); } if (await p.evaluate(() => !!oc.edit)) await p.click('#workspaceBackButton'); await idle(p); await p.waitForTimeout(300); }
async function openLibrary(p) { await backToCanvas(p); await p.click('#btnSpaceModels'); await p.waitForTimeout(800); }
(async () => {
  const one = await L.start(); const p = one.p;
  await L.newProject(p); await L.openProject(p, path.join(S, 'ev/r12.gcanvas'));
  for (let i = 0; i < 60 && !(await p.evaluate(() => ReferenceWorkspace.getSpaceModels().length)); i++) await p.waitForTimeout(1000);
  const mid = await p.evaluate(() => ReferenceWorkspace.getSpaceModels()[0]?.id);
  step('opened', { mid, runs: await runLen(p), hist: await hist(p) });
  // 1. 瀏覽器 1：模型庫 → 修改 → 採用現行來源… → 明選放置 1、四邊、角材 0、拉伸件 0 → 預覽
  await openLibrary(p); await p.click(`[data-sm-edit-height="${mid}"]`); await p.waitForTimeout(800); await p.click('#smCurrentSourceUpdate');
  await p.waitForFunction(() => ModelUpdateApp.snapshot().phase === 'selecting', null, { timeout: 30000 });
  await U.pick(p, '#muPlacement', '1');
  await p.waitForFunction(() => !document.getElementById('muChoices').disabled && document.querySelectorAll('[data-mu-edge]').length === 4, null, { timeout: 30000 });
  for (const e of [0, 1, 2, 3]) await U.check(p, `[data-mu-edge="${e}"]`, true);
  await U.check(p, '[data-mu-timber="0"]', true); await U.check(p, '[data-mu-profile-run="0"]', true);
  const b0 = await state(p);
  await p.click('#muPreview'); await p.waitForFunction(() => ModelUpdateApp.snapshot().phase === 'review', null, { timeout: 60000 }); await p.waitForTimeout(400);
  const b1 = await state(p); step('b1-review', { zero: sameState(b0, b1), ui: await muUi(p) }); await L.shot(p, O, 'R12s-01-b1-review');
  // 2. 瀏覽器 2：建立物件 → 斷面 → 拉伸件 0 → 長度 2000 → 1500 → 預覽 → 確認
  const two = await L.start(); const q = two.p;
  step('b2-open', { sameWorld: (await L.snap(q)) === b1.world, runs: await runLen(q) });
  await q.click('#btnCreateObject'); await q.waitForTimeout(300); await q.click('#btnNewSectionProfile');
  await q.waitForFunction(() => document.getElementById('sectionProfileWorkspace').open, null, { timeout: 20000 }); await gotIt(q);
  await q.click('[data-sp-run="0"]'); await q.waitForTimeout(400); await U.type(q, '#spLengthValue', 1500);
  await q.click('#spPreview'); await q.waitForFunction(() => !document.getElementById('spImpact').hidden && !document.getElementById('spConfirm').disabled, null, { timeout: 30000 });
  await q.click('#spConfirm'); await q.waitForFunction(() => !document.getElementById('spClose').disabled && document.getElementById('spPreview').disabled && !ReferenceWorkspace.busy, null, { timeout: 30000 });
  step('b2-edited', { runs: await runLen(q) }); await L.shot(q, O, 'R12s-02-b2-run0-1500');
  // 3. 瀏覽器 1：仍開著的預覽 → 勾核對 → 套用
  const c0 = await state(p);
  await U.check(p, '#muConfirmed', true); const applyDisabled = await p.$eval('#muApply', b => b.disabled);
  if (!applyDisabled) { await p.click('#muApply'); await p.waitForTimeout(4000); }
  const c1 = await state(p); const ui = await muUi(p).catch(e => String(e));
  step('b1-apply', { applyDisabled, ui, worldSame: c0.world === c1.world, modelsSame: c0.models === c1.models, hist: [c0.hist, c1.hist], status: await L.status(p) });
  await L.shot(p, O, 'R12s-03-b1-after-apply');
  const m = await p.evaluate(() => ReferenceWorkspace.getSpaceModels().map(m => ({ id: m.id, runs: m.input?.profile_runs, vol: m.result?.summary?.profile_material_volume_mm3 })));
  step('b1-models', { models: m });
  R.errs = [one.errs, two.errs]; L.writeJson(path.join(O, 'walk_r12s.result.json'), R); await one.b.close(); await two.b.close();
})().catch(e => { console.error(e); L.writeJson(path.join(O, 'walk_r12s.result.json'), { ...R, error: String(e.stack || e) }); process.exit(1); });
