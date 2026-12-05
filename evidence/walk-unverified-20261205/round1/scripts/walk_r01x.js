// R01 未核對：兩張卡各有整卡網格只解除其中一份；解除後改卡（逐欄跟著變、直接值不變）。
// 改自 evidence/l4-cloud-20261121b/scripts/walk_r01.js 與 l4-cloud-20261115/scripts/common.js。page.evaluate 只讀。
const L = require('./lib.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1400)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R01x-' + n));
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
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p);
  await newCard(p, '板材', '(915,1830)'); await newCardGrid(p, '板材');
  await newCard(p, '牆板', '(600,1200)'); await newCardGrid(p, '牆板');
  const gids = await p.$$eval('.ocard[data-kind="grid-system"]', es => es.map(e => +e.dataset.id));
  step('setup', { gids, grids: await grids(p), params: await params(p), lines: await gridLines(p) }); await shot(p, '01-two-cards-two-grids');
  // 只解除網格 1（板材）→ 逐欄引用
  await openGrid(p, gids[0]); const imp1 = await unbind(p, 'parameter');
  step('unbind-grid1-parameter', { impact: imp1, grids: await grids(p), lines: await gridLines(p) }); await shot(p, '02-grid1-unbound');
  // 改卡 1：915 → 900，網格 1 應跟著變
  const e1 = await editCard(p, 1, 900, '03');
  step('edit-card1-900', { ...e1, grids: await grids(p), params: await params(p), lines: await gridLines(p) });
  // 網格 2 改為當下直接值，再改卡 2：600 → 650，網格 2 應不變
  await openGrid(p, gids[1]); const imp2 = await unbind(p, 'direct');
  step('unbind-grid2-direct', { impact: imp2, grids: await grids(p), lines: await gridLines(p) }); await shot(p, '04-grid2-direct');
  const e2 = await editCard(p, 2, 650, '05');
  step('edit-card2-650', { ...e2, grids: await grids(p), params: await params(p), lines: await gridLines(p) });
  await shot(p, '06-final');
  R.errs = errs; L.writeJson(path.join(O, 'walk_r01x.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r01x.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
