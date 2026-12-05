// R01 過期候選被拒：瀏覽器 1 開著整組解除預覽，另一個獨立瀏覽器（另一個 profile）在同一服務改卡，瀏覽器 1 再按確認。
// 改自 evidence/l4-cloud-20261121b/scripts/walk_r01.js 與 l4-cloud-20261115/scripts/common.js。page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = require('path').resolve(__dirname, '..', 'r01s'); fs.mkdirSync(O, { recursive: true });
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1400)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R01s-' + n));
const gotIt = async p => { const k = p.getByRole('button', { name: '知道了' }); for (let i = 0; i < 3; i++) if (await k.first().isVisible().catch(() => false)) await k.first().click().catch(() => {}); };
const hist = p => p.evaluate(() => { const h = ReferenceWorkspace.history; return { undo: h.undo.length, redo: h.redo.length }; });
const grids = p => p.evaluate(async () => ((await apiRequest('objects')).gridSystems || []).map(g => ({ id: g.id, name: g.name, cardReference: g.cardReference ?? null, u: g.uDefinition, v: g.vDefinition })));
const gridLines = async p => (await L.snap(p)).split('\n').filter(l => /^(grid-system|grid-card|parameter|param)/.test(l));
const params = p => p.evaluate(async () => (await apiRequest('objects')).parameters.map(x => ({ id: x.id, name: x.name, fields: x.card.fields.map(f => ({ id: f.id, name: f.name, value: f.value.num + (f.value.den === '1' ? '' : '/' + f.value.den) + ' ' + f.value.unit })) })));
const foot = p => p.evaluate(() => ({ status: document.getElementById('paramStatus')?.innerText.trim(), result: document.getElementById('paramResult')?.innerText.replace(/\s+/g, ' ').trim().slice(0, 1500), confirmDisabled: document.getElementById('paramConfirm')?.disabled }));
const row = (p, i) => p.locator('#paramFields [data-param-field]').nth(i);
async function toCanvas(p) { const back = p.locator('button:visible', { hasText: /返回畫布|物件畫布/ }).first(); if (await back.count()) { await back.click().catch(() => {}); await p.waitForTimeout(800); } }
async function newCard(p, name, quick) {
  await p.click('#btnCreateObject'); await p.waitForTimeout(300); await p.click('#btnNewParameter'); await p.waitForTimeout(1000); await gotIt(p);
  if (await p.locator('#paramGridLessonClose').isVisible().catch(() => false)) await p.click('#paramGridLessonClose');
  await p.fill('#paramName', name); await p.fill('#paramQuick', quick); await p.press('#paramQuick', 'Enter'); await p.waitForTimeout(1200);
  await p.click('#paramConfirm'); await p.waitForTimeout(1500); await toCanvas(p);
}
async function newCardGrid(p, cardText) {
  await p.click('#btnNewGridSystem'); await p.waitForTimeout(1200); await gotIt(p);
  const opts = await p.$$eval('#igCard option', os => os.map(o => [o.value, o.textContent.trim()])); console.log('igCard', JSON.stringify(opts));
  const cv = (opts.find(([, t]) => t.includes(cardText)) || [])[0];
  await p.selectOption('#igCard', cv); await p.waitForTimeout(500);
  const f = await p.$$eval('#igCardU option', os => os.map(o => o.value).filter(Boolean));
  await p.selectOption('#igCardU', f[0]); await p.selectOption('#igCardV', f[1]); await p.waitForTimeout(300);
  await p.click('#igSaveSource'); await p.waitForSelector('.reference-impact[open] #impact-confirm', { timeout: 20000 });
  await p.click('#impact-confirm'); await p.waitForTimeout(2000);
  if (await p.locator('#igClose').isVisible().catch(() => false)) { await p.click('#igClose'); await p.waitForTimeout(900); }
}
async function clickCard(p, kind, id) {
  await p.click('#btnZoom').catch(() => {}); await p.waitForTimeout(500);
  const dis = p.locator('#ocSelectionSummary .guidance-dismiss'); if (await dis.isVisible().catch(() => false)) await dis.click();
  const box = await p.evaluate(([kind, id]) => { const e = document.querySelector(`.ocard[data-kind="${kind}"][data-id="${id}"]`); if (!e) return null; const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + Math.min(18, r.height / 2) }; }, [kind, id]);
  await p.mouse.click(box.x, box.y); await p.waitForTimeout(900);
}
async function openGrid(p, id) { await clickCard(p, 'grid-system', id); await p.click('#gridObjectOpen'); await p.waitForTimeout(1500); await gotIt(p); }
async function unbind(p, mode) {
  if (!(await p.evaluate(() => document.getElementById('igCardUnbind')?.open))) { await p.click('#igCardUnbind > summary'); await p.waitForTimeout(300); }
  await p.click(mode === 'parameter' ? '#igCardUnbindParameter' : '#igCardUnbindDirect');
  await p.waitForSelector('.reference-impact[open] #impact-confirm', { timeout: 20000 }); await p.waitForTimeout(500);
  const t = await p.locator('.reference-impact[open]').innerText(); await p.click('#impact-confirm'); await p.waitForTimeout(2500);
  if (await p.locator('#igClose').isVisible().catch(() => false)) { await p.click('#igClose'); await p.waitForTimeout(900); }
  return t.replace(/\s+/g, ' ').slice(0, 900);
}
async function editCard(p, id, value, tag) {
  await clickCard(p, 'parameter', id);
  await row(p, 0).locator('[data-input]').fill(String(value)); await p.waitForTimeout(1800);
  const f = await foot(p); await shot(p, tag + '-card-edit-preview');
  const h0 = await hist(p);
  if (!f.confirmDisabled) { await p.click('#paramConfirm'); await p.waitForTimeout(2000); }
  const h1 = await hist(p); await toCanvas(p);
  return { foot: f, oneHistory: h1.undo === h0.undo + 1 };
}

const igText = p => p.evaluate(() => ({ status: document.getElementById('igStatus')?.innerText.trim().slice(0, 300), note: document.getElementById('igDraftNote')?.innerText.trim().slice(0, 300), ruleReason: document.getElementById('igRuleReason')?.innerText.trim().slice(0, 200), state: document.getElementById('igStateText')?.innerText.trim(), impactOpen: !!document.querySelector('.reference-impact[open]') }));
const drafts = p => p.evaluate(() => { const g = ReferenceWorkspace.readGridDrafts(); return { n: g.drafts.length, orphans: g.orphans.length, ids: g.drafts.map(d => d.draftId + ':' + (d.target?.kind || '') + ':' + (d.ruleDraft ? 'rule' : 'raw')) }; });
const overflow = p => p.evaluate(() => ({ scrollW: document.scrollingElement.scrollWidth, innerW: innerWidth, overflowX: document.scrollingElement.scrollWidth > innerWidth }));
async function tryUnbind(p, mode) {
  if (!(await p.evaluate(() => document.getElementById('igCardUnbind')?.open))) { await p.locator('#igCardUnbind > summary').scrollIntoViewIfNeeded(); await p.click('#igCardUnbind > summary'); await p.waitForTimeout(300); }
  await p.locator(mode === 'parameter' ? '#igCardUnbindParameter' : '#igCardUnbindDirect').scrollIntoViewIfNeeded();
  await p.click(mode === 'parameter' ? '#igCardUnbindParameter' : '#igCardUnbindDirect'); await p.waitForTimeout(1500);
}

const impact = p => p.evaluate(() => { const d = document.querySelector('.reference-impact[open]'); return d ? { text: d.innerText.replace(/\s+/g, ' ').slice(0, 1500), confirmDisabled: document.getElementById('impact-confirm')?.disabled } : null; });
const banner = p => p.evaluate(() => [...document.querySelectorAll('[role=status],[role=alert]')].filter(e => e.offsetParent && e.textContent.trim()).map(e => (e.id || e.className || '-') + ': ' + e.textContent.trim().slice(0, 300)));
(async () => {
  const one = await L.start(); const p = one.p;
  await L.newProject(p);
  await newCard(p, '板材', '(915,1830)'); await newCardGrid(p, '板材');
  const gid = (await p.$$eval('.ocard[data-kind="grid-system"]', es => es.map(e => +e.dataset.id)))[0];
  const c0 = await U.checkpoint(p, L);
  step('setup', { gid, grids: await grids(p), params: await params(p), revision: c0.revision });
  // 1. 瀏覽器 1：開網格 → 解除整組引用 → 改為逐欄引用 → 預覽（不確認）
  await openGrid(p, gid);
  await p.click('#igCardUnbind > summary'); await p.waitForTimeout(300);
  await p.click('#igCardUnbindParameter'); await p.waitForSelector('.reference-impact[open] #impact-confirm', { timeout: 20000 }); await p.waitForTimeout(600);
  const i1 = await impact(p); const c1 = await U.checkpoint(p, L);
  step('b1-preview-open', { impact: i1, zero: U.same(c0, c1), diff: U.diff(c0, c1) }); await shot(p, '01-b1-unbind-preview');
  // 2. 瀏覽器 2（另一個 profile）：開同一服務
  const two = await L.start(); const q = two.p;
  const d0 = await U.checkpoint(q, L);
  step('b2-open', { banner: await banner(q), sceneSameAsB1: d0.scene === c1.scene, revision: d0.revision, params: await params(q), grids: await grids(q) }); await L.shot(q, O, 'R01s-02-b2-opened');
  // 3. 瀏覽器 2：點「板材」卡 → 寬 915 → 900 → 確認
  let e2 = null;
  try { e2 = await editCard(q, 1, 900, '03-b2'); } catch (e) { e2 = { error: String(e).slice(0, 400) }; }
  const d1 = await U.checkpoint(q, L);
  step('b2-edit', { edit: e2, banner: await banner(q), params: await params(q), grids: await grids(q), revision: d1.revision, changed: d1.scene !== d0.scene || d1.revision !== d0.revision }); await L.shot(q, O, 'R01s-03-b2-after-edit');
  // 4. 瀏覽器 1：還開著的預覽，按確認
  const before = { scene: await L.snap(p), rev: (await L.q(p, 'engineering-read')).revision, grids: await grids(p), params: await params(p), hist: await hist(p) };
  await L.shot(p, O, 'R01s-04-b1-before-confirm');
  const conf = await p.$eval('#impact-confirm', b => ({ exists: true, disabled: b.disabled })).catch(() => ({ exists: false }));
  if (conf.exists && !conf.disabled) { await p.click('#impact-confirm'); await p.waitForTimeout(3000); }
  const after = { scene: await L.snap(p), rev: (await L.q(p, 'engineering-read')).revision, grids: await grids(p), params: await params(p), hist: await hist(p) };
  step('b1-confirm', { confirmButton: conf, impactAfter: await impact(p), ig: await igText(p).catch(() => null), banner: await banner(p), sceneSame: before.scene === after.scene, rev: [before.rev, after.rev], gridsAfter: after.grids, paramsAfter: after.params, hist: [before.hist, after.hist] });
  await shot(p, '05-b1-after-confirm');
  if (await p.locator('.reference-impact[open]').count()) { const back = p.locator('.reference-impact[open] .impact-actions > button:not(#impact-confirm)').first(); if (await back.count()) { await back.click(); await p.waitForTimeout(1200); } }
  step('b1-final', { banner: await banner(p), ig: await igText(p).catch(() => null), grids: await grids(p) }); await shot(p, '06-b1-final');
  // 5. 瀏覽器 2 最終狀態
  step('b2-final', { grids: await grids(q), params: await params(q), banner: await banner(q) });
  R.errs = [one.errs, two.errs]; L.writeJson(path.join(O, 'walk_r01s.result.json'), R);
  await one.b.close(); await two.b.close();
})().catch(e => { console.error(e); L.writeJson(path.join(O, 'walk_r01s.result.json'), { ...R, error: String(e.stack || e) }); process.exit(1); });
