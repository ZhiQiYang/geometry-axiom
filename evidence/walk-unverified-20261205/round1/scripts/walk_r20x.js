// R20 未核對：循環引用（欄位層級）、比例欄位。改自 evidence/l4-cloud-20261115/scripts/common.js。page.evaluate 只讀。
const L = require('./lib.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1500)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R20x-' + n));
const gotIt = async p => { const k = p.getByRole('button', { name: '知道了' }); for (let i = 0; i < 3; i++) if (await k.first().isVisible().catch(() => false)) await k.first().click().catch(() => {}); };
const row = (p, i) => p.locator('#paramFields [data-param-field]').nth(i);
const foot = p => p.evaluate(() => ({ status: document.getElementById('paramStatus')?.innerText.trim(), result: document.getElementById('paramResult')?.innerText.replace(/\s+/g, ' ').trim().slice(0, 900), confirmDisabled: document.getElementById('paramConfirm')?.disabled, errors: [...document.querySelectorAll('#paramFields .is-error, [data-error]')].map(e => e.innerText.replace(/\s+/g, ' ').slice(0, 200)) }));
const params = p => p.evaluate(async () => (await apiRequest('objects')).parameters.map(x => ({ id: x.id, name: x.name, fields: x.card.fields.map(f => ({ id: f.id, name: f.name, type: f.type, value: f.value.num + (f.value.den === '1' ? '' : '/' + f.value.den) + ' ' + (f.value.unit || '') })) })));
const hist = p => p.evaluate(() => ReferenceWorkspace.history.undo.length);
async function toCanvas(p) { const back = p.locator('button:visible', { hasText: /返回畫布|物件畫布/ }).first(); if (await back.count()) { await back.click().catch(() => {}); await p.waitForTimeout(800); } }
async function clickCard(p, id) {
  await p.click('#btnZoom').catch(() => {}); await p.waitForTimeout(500);
  const box = await p.evaluate(id => { const e = document.querySelector(`.ocard[data-kind="parameter"][data-id="${id}"]`); const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + Math.min(18, r.height / 2) }; }, id);
  await p.mouse.click(box.x, box.y); await p.waitForTimeout(900);
}
async function newCard(p) { await p.click('#btnCreateObject'); await p.waitForTimeout(300); await p.click('#btnNewParameter'); await p.waitForTimeout(1000); await gotIt(p); if (await p.locator('#paramGridLessonClose').isVisible().catch(() => false)) await p.click('#paramGridLessonClose'); }
async function setRef(p, i, chip, tail) {
  const inp = row(p, i).locator('[data-input]'); await inp.click(); await inp.fill(''); await p.waitForTimeout(200);
  const chips = await p.$$eval('.param-chip', es => es.filter(e => e.offsetParent).map(e => e.innerText.replace(/\s+/g, ' ')));
  R.chips = R.chips || []; R.chips.push({ row: i, want: chip, chips });
  if (chips.some(c => c.includes(chip))) await p.locator('.param-chip:visible', { hasText: chip }).first().click();
  else { const tok = { 'B.p': '=⟦B.p · #2:1⟧', 'A.x': '=⟦A.x · #1:1⟧' }[chip]; await inp.type(tok); R.chips.at(-1).typed = tok; }
  await p.waitForTimeout(300);
  if (tail) { await inp.press('End'); await inp.type(tail); } await p.waitForTimeout(1500);
  return inp.inputValue();
}
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p);
  // 卡 A：x 100、y 200
  await newCard(p); await p.fill('#paramName', 'A');
  await row(p, 0).locator('[data-name]').fill('x'); await row(p, 0).locator('[data-input]').fill('100');
  await p.click('#paramAdd'); await p.waitForTimeout(300); await row(p, 1).locator('[data-name]').fill('y'); await row(p, 1).locator('[data-input]').fill('200'); await p.waitForTimeout(1200);
  await p.click('#paramConfirm'); await p.waitForTimeout(1500); await toCanvas(p);
  // 卡 B：p = A.x*2、r（ratio）= -1/2
  await newCard(p); await p.fill('#paramName', 'B');
  await row(p, 0).locator('[data-name]').fill('p'); const bp = await setRef(p, 0, 'A.x', '*2');
  await p.click('#paramAdd'); await p.waitForTimeout(300); await row(p, 1).locator('[data-name]').fill('r');
  R.typeOptions = await row(p, 1).locator('[data-type] option').evaluateAll(os => os.map(o => [o.value, o.textContent.trim()]));
  await row(p, 1).locator('[data-type]').selectOption('ratio'); await row(p, 1).locator('[data-input]').fill('-1/2'); await p.waitForTimeout(1500);
  const fB = await foot(p); step('cardB-draft', { bp, foot: fB }); await shot(p, '01-cardB-ratio');
  if (!fB.confirmDisabled) { await p.click('#paramConfirm'); await p.waitForTimeout(1500); }
  await toCanvas(p); step('after-cards', { params: await params(p) });
  // 3. 比例欄位不能當網格長度來源：新網格的間距來源選單
  await p.click('#btnNewGridSystem'); await p.waitForTimeout(1200); await gotIt(p);
  R.gridCardOptions = await p.$$eval('#igCard option', os => os.map(o => o.textContent.trim()));
  R.gridStepSourceOptions = await p.$$eval('#igUStepSource option, #igVStepSource option', os => os.map(o => o.textContent.trim())).catch(() => null);
  R.gridSelectsWithParams = await p.$$eval('#igForm select, [id^=ig] select, select[id^=ig]', ss => ss.map(s => [s.id, [...s.options].map(o => o.textContent.trim()).filter(t => /B\.|A\./.test(t))]).filter(x => x[1].length));
  step('grid-sources', { card: R.gridCardOptions, stepSource: R.gridStepSourceOptions, withParams: R.gridSelectsWithParams }); await shot(p, '05-grid-source-options');
  const cv = await p.$$eval('#igCard option', os => os.find(o => o.textContent.includes('B（'))?.value); if (cv) { await p.selectOption('#igCard', cv); await p.waitForTimeout(500); R.cardBFieldOptionsU = await p.$$eval('#igCardU option', os => os.map(o => o.textContent.trim())); R.cardBFieldOptionsV = await p.$$eval('#igCardV option', os => os.map(o => o.textContent.trim())); step('grid-cardB-fields', { u: R.cardBFieldOptionsU, v: R.cardBFieldOptionsV }); await shot(p, '06-grid-cardB-fields'); }
  if (await p.locator('#igClose').isVisible().catch(() => false)) { await p.click('#igClose'); await p.waitForTimeout(900); }

  // 1. A.y = B.p（跨卡雙向但欄位無環）→ 應可套用
  await clickCard(p, 1); const ay = await setRef(p, 1, 'B.p', '');
  const f1 = await foot(p); step('A.y=B.p', { input: ay, foot: f1 }); await shot(p, '02-acyclic-cross');
  const h0 = await hist(p); if (!f1.confirmDisabled) { await p.click('#paramConfirm'); await p.waitForTimeout(1800); }
  step('A.y=B.p-confirmed', { oneHistory: (await hist(p)) === h0 + 1, params: await params(p) }); await toCanvas(p);
  // 2. A.x = B.p（A.x → B.p → A.x 成環）→ 應拒絕
  await clickCard(p, 1); const ax = await setRef(p, 0, 'B.p', '');
  const f2 = await foot(p); step('A.x=B.p-cycle', { input: ax, foot: f2 }); await shot(p, '03-cycle');
  const before = JSON.stringify(await params(p)); const h1 = await hist(p);
  if (!f2.confirmDisabled) { await p.click('#paramConfirm'); await p.waitForTimeout(1800); }
  step('cycle-after', { unchanged: JSON.stringify(await params(p)) === before, histSame: (await hist(p)) === h1 });
  // 單卡內自引用：A.x = A.x + 1
  const self = await setRef(p, 0, 'A.x', '+1'); const f3 = await foot(p); step('A.x=A.x+1', { input: self, foot: f3 }); await shot(p, '04-self-cycle');
  await toCanvas(p).catch(() => {});
  R.errs = errs; L.writeJson(path.join(O, 'walk_r20x.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r20x.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
