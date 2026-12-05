// R20：超過 8 個來源的篩選；390 px。只用滑鼠鍵盤；page.evaluate 只讀。W=寬 H=高
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const W = +(process.env.W || 1400), H = +(process.env.H || 900);
const O = path.resolve(__dirname, '..', 'r20f'); fs.mkdirSync(O, { recursive: true });
const tag = W <= 400 ? '390' : '1400';
const R = { w: W, steps: [] }; const step = (n, d) => { R.steps.push({ n, ...d }); console.log('STEP', n, JSON.stringify(d).slice(0, 900)); };
const shot = (p, n) => L.shot(p, O, `R20f-${tag}-${n}`);
const row = (p, i) => p.locator('#paramFields [data-param-field]').nth(i);
const foot = p => p.evaluate(() => ({ status: document.getElementById('paramStatus')?.innerText.trim(), result: document.getElementById('paramResult')?.innerText.replace(/\s+/g, ' ').trim().slice(0, 600), confirmDisabled: document.getElementById('paramConfirm')?.disabled }));
const params = p => p.evaluate(async () => (await apiRequest('objects')).parameters.map(x => ({ id: x.id, name: x.name, fields: x.card.fields.map(f => ({ id: f.id, name: f.name, type: f.type, value: f.value.num + (f.value.den === '1' ? '' : '/' + f.value.den) })) })));
const layout = p => p.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));
const chipsState = p => p.evaluate(() => { const refs = document.querySelector('.param-field.is-active .param-refs'); if (!refs) return null; const f = refs.querySelector('[data-ref-filter]'); const box = refs.querySelector('.param-chips'); const r = box.getBoundingClientRect();
  return { filter: f ? { visible: !!f.offsetParent, w: Math.round(f.getBoundingClientRect().width), right: Math.round(f.getBoundingClientRect().right) } : null, long: box.classList.contains('is-long'), boxH: Math.round(r.height), boxScrollH: box.scrollHeight, boxRight: Math.round(r.right),
    chips: [...box.querySelectorAll('.param-chip')].map(c => ({ t: c.innerText.replace(/\s+/g, ' '), hidden: c.hidden })) }; });
const typeInto = async (p, loc, v) => { await loc.click({ clickCount: 3 }); await p.keyboard.press('Control+A'); await p.keyboard.type(String(v)); await p.waitForTimeout(150); };
async function toCanvas(p) { const back = p.locator('button:visible', { hasText: /返回畫布|物件畫布/ }).first(); if (await back.count()) { await back.click().catch(() => {}); await p.waitForTimeout(800); } }
async function newCard(p) {
  await U.click(p, (await L.visible(p, '#btnCreateObject')) ? '#btnCreateObject' : '#mobileCreateObject', 400);
  await U.click(p, '#btnNewParameter', 1000); await L.lesson(p);
  if (await p.locator('#paramGridLessonClose').isVisible().catch(() => false)) await p.click('#paramGridLessonClose');
}
(async () => {
  const { b, p, errs } = await L.start({ w: W, h: H });
  await L.newProject(p);
  // 卡 A：8 欄 a1..a8（101..108）
  await newCard(p); await typeInto(p, p.locator('#paramName'), 'A');
  for (let i = 0; i < 8; i++) {
    if (i > 0) { await p.click('#paramAdd'); await p.waitForTimeout(300); }
    await typeInto(p, row(p, i).locator('[data-name]'), 'a' + (i + 1)); await typeInto(p, row(p, i).locator('[data-input]'), 101 + i);
  }
  await p.waitForTimeout(1200); const fA = await foot(p); step('cardA', { foot: fA, layout: await layout(p) }); await shot(p, '01-cardA');
  await p.click('#paramConfirm'); await p.waitForTimeout(1500); await toCanvas(p);
  // 卡 B：p 欄 → 8 個來源（A.a1..a8）
  await newCard(p); await typeInto(p, p.locator('#paramName'), 'B'); await typeInto(p, row(p, 0).locator('[data-name]'), 'p');
  await row(p, 0).locator('[data-input]').click(); await p.waitForTimeout(500);
  const c8 = await chipsState(p); step('B.p-8-sources', { chips: c8, layout: await layout(p) }); await shot(p, '02-eight-sources-no-filter');
  await p.locator('.param-field.is-active .param-chip', { hasText: 'A.a3' }).first().click(); await p.waitForTimeout(1200);
  step('B.p-chip-a3', { input: await row(p, 0).locator('[data-input]').inputValue(), foot: await foot(p) });
  // q 欄 → 9 個來源（A.a1..a8 + B.p）
  await p.click('#paramAdd'); await p.waitForTimeout(400); await typeInto(p, row(p, 1).locator('[data-name]'), 'q');
  await row(p, 1).locator('[data-input]').click(); await p.waitForTimeout(500);
  const c9 = await chipsState(p); step('B.q-9-sources', { chips: c9, layout: await layout(p) }); await shot(p, '03-nine-sources-filter');
  const filt = p.locator('.param-field.is-active [data-ref-filter]');
  await filt.click(); await p.keyboard.type('a7'); await p.waitForTimeout(400);
  const cA7 = await chipsState(p); step('filter-a7', { chips: cA7 }); await shot(p, '04-filter-a7');
  await filt.click({ clickCount: 3 }); await p.keyboard.press('Control+A'); await p.keyboard.type('zz'); await p.waitForTimeout(400);
  const cNone = await chipsState(p); step('filter-zz', { chips: cNone }); await shot(p, '05-filter-nomatch');
  await filt.click({ clickCount: 3 }); await p.keyboard.press('Control+A'); await p.keyboard.type('b.'); await p.waitForTimeout(400);
  const cB = await chipsState(p); step('filter-b.', { chips: cB });
  await filt.click({ clickCount: 3 }); await p.keyboard.press('Control+A'); await p.keyboard.type('A7'); await p.waitForTimeout(400);
  const cUpper = await chipsState(p); step('filter-A7-upper', { chips: cUpper });
  await p.locator('.param-field.is-active .param-chip:not([hidden])', { hasText: 'A.a7' }).first().click(); await p.waitForTimeout(1500);
  const qIn = await row(p, 1).locator('[data-input]').inputValue(); const fB = await foot(p);
  step('B.q-chip-a7', { input: qIn, foot: fB, layout: await layout(p) }); await shot(p, '06-q-inserted');
  const h0 = await p.evaluate(() => ReferenceWorkspace.history.undo.length);
  await p.locator('#paramConfirm').scrollIntoViewIfNeeded(); await p.click('#paramConfirm'); await p.waitForTimeout(1800);
  const h1 = await p.evaluate(() => ReferenceWorkspace.history.undo.length);
  step('B-confirmed', { oneHistory: h1 === h0 + 1, params: await params(p), layout: await layout(p) }); await shot(p, '07-confirmed');
  // 再開 A 改 a7 → 預覽要列出 B.q 受影響
  await toCanvas(p);
  await p.click('#btnZoom').catch(() => {}); await p.waitForTimeout(500);
  const box = await p.evaluate(() => { const e = document.querySelector('.ocard[data-kind="parameter"][data-id="1"]'); const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + Math.min(18, r.height / 2) }; });
  await p.mouse.click(box.x, box.y); await p.waitForTimeout(1000);
  if (!(await L.visible(p, '#paramFields'))) { const open = p.locator('button:visible', { hasText: /^開啟|編輯/ }).first(); if (await open.count()) { await open.click(); await p.waitForTimeout(1000); } }
  await typeInto(p, row(p, 6).locator('[data-input]'), 207); await p.keyboard.press('Tab'); await p.waitForTimeout(1500);
  const fEdit = await foot(p); step('A.a7-edit-preview', { foot: fEdit, layout: await layout(p) }); await shot(p, '08-a7-edit-preview');
  await p.locator('#paramConfirm').scrollIntoViewIfNeeded(); await p.click('#paramConfirm'); await p.waitForTimeout(1800);
  step('A.a7-confirmed', { params: await params(p) }); await shot(p, '09-a7-confirmed');
  R.errs = errs; L.writeJson(path.join(O, `walk_r20f-${tag}.result.json`), R); await b.close();
})().catch(e => { console.error(e); L.writeJson(path.join(O, `walk_r20f-${tag}.result.json`), { ...R, error: String(e.stack || e) }); process.exit(1); });
