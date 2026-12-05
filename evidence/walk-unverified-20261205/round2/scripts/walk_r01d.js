// R01 未核對：有原始草稿或規則草稿時解除整組引用被擋；390 px 解除。
// 改自 evidence/l4-cloud-20261121b/scripts/walk_r01.js 與 l4-cloud-20261115/scripts/common.js。page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1400)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R01d-' + n));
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
(async () => {
  let { b, p, errs } = await L.start();
  if (!process.env.ONLY390) {
  await L.newProject(p);
  await newCard(p, '板材', '(915,1830)'); await newCardGrid(p, '板材');
  const gid = (await p.$$eval('.ocard[data-kind="grid-system"]', es => es.map(e => +e.dataset.id)))[0];
  await L.saveProject(p, O + '/r01-base.gcanvas');
  const cp0 = await U.checkpoint(p, L);
  step('setup', { gid, grids: await grids(p), drafts: await drafts(p) });
  // A 原始草稿：開網格 → 改名稱（不預覽）→ 嘗試解除
  await openGrid(p, gid);
  await U.type(p, '#igName', '板材網格（改名未確認）'); await p.waitForTimeout(800);
  step('raw-draft', { ...(await igText(p)), drafts: await drafts(p) });
  await tryUnbind(p, 'parameter');
  const a1 = await U.checkpoint(p, L);
  step('raw-draft-unbind', { ...(await igText(p)), zero: U.same(cp0, a1), diff: U.diff(cp0, a1), grids: await grids(p) });
  await shot(p, '01-raw-draft-unbind-blocked');
  await tryUnbind(p, 'direct');
  step('raw-draft-unbind-direct', { ...(await igText(p)) });
  // 對照：關掉編輯器（草稿保留）→ 改卡 915→900（World 修改不受草稿阻擋）→ 再開網格看草稿狀態
  await p.click('#igClose').catch(() => {}); await p.waitForTimeout(900);
  step('closed-with-draft', { drafts: await drafts(p) });
  const e1 = await editCard(p, 1, 900, '02');
  step('card-edit-with-draft', { ...e1, grids: await grids(p), drafts: await drafts(p) });
  await openGrid(p, gid);
  step('reopen-after-card-edit', { ...(await igText(p)), name: await p.$eval('#igName', e => e.value), drafts: await drafts(p) });
  await shot(p, '03-reopen-draft-after-card-edit');
  await tryUnbind(p, 'parameter');
  step('stale-draft-unbind', { ...(await igText(p)) });
  // 捨棄原始草稿 → 再解除 → 預覽開出 → 取消
  await p.locator('#igDiscardDraft').scrollIntoViewIfNeeded().catch(() => {});
  await p.click('#igDiscardDraft'); await p.waitForTimeout(500);
  if (await p.isVisible('#igDiscardConfirm')) { await p.click('#igDiscardConfirm'); await p.waitForTimeout(900); }
  step('discarded', { editorOpen: await p.evaluate(() => !!document.querySelector('dialog[open] #igName')), drafts: await drafts(p) });
  await openGrid(p, gid);
  step('reopened-after-discard', { ...(await igText(p)), name: await p.$eval('#igName', e => e.value), drafts: await drafts(p) });
  const c1 = await U.checkpoint(p, L);
  await tryUnbind(p, 'parameter');
  step('after-discard-unbind', { ...(await igText(p)) });
  await shot(p, '04-after-discard-unbind-preview');
  if (await p.isVisible('.reference-impact[open]')) { await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900); }
  const c2 = await U.checkpoint(p, L); step('after-discard-cancel', { zero: U.same(c1, c2), diff: U.diff(c1, c2) });
  // B 規則草稿：新增來源子規則 → 填名稱（不確認）→ 嘗試解除
  await p.locator('#igRuleAdd').scrollIntoViewIfNeeded(); await p.click('#igRuleAdd'); await p.waitForTimeout(600);
  await U.type(p, '#igRuleName', '未確認子規則'); await p.waitForTimeout(600);
  step('rule-draft', { ...(await igText(p)), drafts: await drafts(p) });
  await tryUnbind(p, 'parameter');
  const b1 = await U.checkpoint(p, L);
  step('rule-draft-unbind', { ...(await igText(p)), zero: U.same(c2, b1), diff: U.diff(c2, b1), grids: await grids(p) });
  await shot(p, '05-rule-draft-unbind-blocked');
  R.errsA = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  }
  // C 390 px：開 r01-base → 開網格 → 解除（逐欄）→ 預覽 → 取消 → 再預覽 → 確認 → 復原 → 重做
  ({ b, p, errs } = await L.start({ w: 390, h: 844 }));
  await L.newProject(p); await L.openProject(p, O + '/r01-base.gcanvas');
  const n0 = await U.checkpoint(p, L);
  const gid2 = (await p.$$eval('.ocard[data-kind="grid-system"]', es => es.map(e => +e.dataset.id)))[0];
  await clickCard(p, 'grid-system', gid2);
  step('n390-selected', { overflow: await overflow(p), openVisible: await L.visible(p, '#gridObjectOpen') });
  if (!(await L.visible(p, '#gridObjectOpen')) && await L.visible(p, '#toggleRight')) { await p.click('#toggleRight'); await p.waitForTimeout(600); }
  await p.locator('#gridObjectOpen').scrollIntoViewIfNeeded().catch(() => {});
  await p.click('#gridObjectOpen'); await p.waitForTimeout(1500); await gotIt(p);
  await shot(p, '06-390-grid-editor');
  await tryUnbind(p, 'parameter');
  step('n390-preview', { ...(await igText(p)), overflow: await overflow(p), impact: (await p.locator('.reference-impact[open]').innerText().catch(() => '')).replace(/\s+/g, ' ').slice(0, 700), confirmBox: await p.locator('.reference-impact[open] #impact-confirm').boundingBox().catch(() => null) });
  await shot(p, '07-390-unbind-preview');
  await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900);
  const n1 = await U.checkpoint(p, L); step('n390-cancel', { zero: U.same(n0, n1), diff: U.diff(n0, n1) });
  await tryUnbind(p, 'parameter');
  await p.locator('.reference-impact[open] #impact-confirm').scrollIntoViewIfNeeded().catch(() => {});
  await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(2500);
  const n2 = await U.checkpoint(p, L); step('n390-confirmed', { grids: await grids(p), undoDelta: n2.undo - n0.undo, overflow: await overflow(p), ...(await igText(p)) });
  await shot(p, '08-390-unbound');
  if (await p.locator('#igClose').isVisible().catch(() => false)) { await p.click('#igClose'); await p.waitForTimeout(900); }
  await U.click(p, '#btnUndo', 1800); const n3 = await U.checkpoint(p, L); step('n390-undo', { back: n3.sceneSha === n0.sceneSha, grids: await grids(p) });
  await U.click(p, '#btnRedo', 1800); const n4 = await U.checkpoint(p, L); step('n390-redo', { same: n4.sceneSha === n2.sceneSha, grids: await grids(p) });
  R.errsB = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(path.join(O, 'walk_r01d.result.json'), R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(path.join(O, 'walk_r01d.result.json'), { ...R, fatal: String(e.stack || e).slice(0, 800) }); process.exit(1); });
