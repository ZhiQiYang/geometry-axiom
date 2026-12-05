// R17 #419 第 8 步：互頂輸入與普通角材候選（R11 單支編輯）的隔離與取消交接。只用滑鼠與鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const STEP = path.join(__dirname, 'r17-step.scene');
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1200)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R17iso-' + n));
const dialogOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
async function waitDialog(p) { for (let i = 0; i < 40 && !(await dialogOpen(p)); i++) await p.waitForTimeout(250); await p.waitForTimeout(400); }
const tl = s => s.split('\n').filter(l => /^(timber|place|boundary-pair)\b/.test(l));
async function enterFace(p) { await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300); await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p); }
async function timberTab(p) { await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500); await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500); await L.lesson(p); }
const pairRaw = p => p.evaluate(() => [...document.querySelectorAll('#tbBoundaryPair input, #tbBoundaryPair select')].map(n => [n.id, n.value]));
async function rightClickTimber(p, x, y) {
  await U.click(p, '[data-face-tool="select"]', 500); await L.lesson(p);
  const c = await L.pt(p, x, y); await p.mouse.click(c.x, c.y); await p.waitForTimeout(600);
  await p.mouse.click(c.x, c.y, { button: 'right' }); await p.waitForTimeout(600);
  return p.evaluate(() => { const m = document.getElementById('feCtxMenu'); const n = m && document.querySelector('#feCtxMenu [data-fe-act=edit]');
    return { menuVisible: !!m && !m.hidden, edit: n ? { disabled: n.disabled || n.getAttribute('aria-disabled') === 'true', title: n.title || '', text: n.textContent.trim() } : null, menuText: m ? m.textContent.trim().replace(/\s+/g, ' ') : null }; });
}
(async () => {
  const { b, p, errs } = await L.start();
  await L.newProject(p); await L.openScene(p, STEP); await enterFace(p); await timberTab(p);
  // 普通角材：沿 e4 的邊框材
  await U.pick(p, '#tbAnchor', 'at-face e4'); await U.pick(p, '#tbDir', '+u'); await U.type(p, '#tbA', 27); await U.type(p, '#tbB', 20); await U.pick(p, '#tbSide', '+n'); await U.pick(p, '#tbRole', 'boundary');
  await p.click('#tbPlace'); await p.waitForTimeout(1500); if (await dialogOpen(p)) await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(1200);
  const s0 = await U.checkpoint(p, L); step('0-ordinary-placed', { timber: tl(s0.scene) });
  // 1. 互頂輸入未提交（只選第 1 條邊）時，右鍵普通角材 → 編輯
  await timberTab(p); await U.pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400); await L.lesson(p);
  await U.pick(p, '#tbPair1Anchor', 'e0'); await U.type(p, '#tbPair1A', 27);
  const raw0 = await pairRaw(p); const c0 = await U.checkpoint(p, L);
  const menu = await rightClickTimber(p, 500, 986); step('1-ctx-menu-while-pair-dirty', menu); await shot(p, '01-ctx-menu-pair-dirty');
  if (menu.edit && !menu.edit.disabled) { await p.click('#feCtxMenu [data-fe-act=edit]'); await p.waitForTimeout(1000); step('1b-clicked-edit', { r11: await L.visible(p, '#timberEditForm'), pair: await L.visible(p, '#tbBoundaryPair') }); }
  else { await p.keyboard.press('Escape'); await p.waitForTimeout(300); }
  await timberTab(p);
  const raw1 = await pairRaw(p); const c1 = await U.checkpoint(p, L);
  step('1c-after', { pairVisible: await L.visible(p, '#tbBoundaryPair'), rawSame: JSON.stringify(raw0) === JSON.stringify(raw1), r11Visible: await L.visible(p, '#timberEditForm'), zeroWrite: U.same(c0, c1), diff: U.diff(c0, c1), status: await L.text(p, '#tbPairStatus') });
  await shot(p, '02-pair-raw-kept');
  // 2. 取消互頂輸入 → 開普通角材 R11 編輯並預覽（候選未決）
  if (await L.visible(p, '#tbPairCancel')) await U.click(p, '#tbPairCancel', 800);
  const menu2 = await rightClickTimber(p, 500, 986); step('2-ctx-menu-after-pair-cancel', menu2);
  await p.click('#feCtxMenu [data-fe-act=edit]'); await p.waitForTimeout(1200);
  step('2a-r11-open', { r11: await L.visible(p, '#timberEditForm'), mode: await p.$eval('#timberEditForm', f => f.dataset.mode).catch(() => null) });
  if (await L.visible(p, '[data-timber-patch="B"]')) await U.click(p, '[data-timber-patch="B"]', 400);
  if (await L.visible(p, '#timberEditBMode')) await U.pick(p, '#timberEditBMode', 'direct');
  await U.type(p, '#timberEditBValue', 22);
  await p.click('#timberEditPreview'); for (let i = 0; i < 40 && !(await L.visible(p, '#timberEditConfirm')); i++) await p.waitForTimeout(250);
  await p.waitForTimeout(500);
  const c2 = await U.checkpoint(p, L);
  step('2b-r11-preview', { confirmVisible: await L.visible(p, '#timberEditConfirm'), modeSelectVisible: await L.visible(p, '#tbPlacementMode'), pairVisible: await L.visible(p, '#tbBoundaryPair'), zeroWrite: U.same(c0, c2), diff: U.diff(c0, c2), r11Text: (await L.text(p, '#timberEditForm') || '').slice(0, 800) });
  await shot(p, '03-r11-preview-pending');
  // 2c. R11 候選未決時，試著由右欄切回角材分頁找互頂入口
  await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500).catch(() => {});
  step('2c-pair-entry-while-r11', { modeSelectVisible: await L.visible(p, '#tbPlacementMode'), r11Visible: await L.visible(p, '#timberEditForm') });
  // 3. R11 明確取消 → 交還；再開互頂、預覽、取消
  await U.click(p, '#timberEditCancel', 1000);
  const c3 = await U.checkpoint(p, L); step('3-r11-cancel', { zeroWrite: U.same(c0, c3), diff: U.diff(c0, c3), r11Visible: await L.visible(p, '#timberEditForm') });
  await timberTab(p); await U.pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400);
  for (const n of [1, 2]) { await U.pick(p, `#tbPair${n}Anchor`, n === 1 ? 'e0' : 'e2'); await U.type(p, `#tbPair${n}A`, 27); await U.type(p, `#tbPair${n}B`, 20); await U.pick(p, `#tbPair${n}Dir`, '+u'); await U.pick(p, `#tbPair${n}Side`, '+n'); }
  await p.click('#tbPairPreview'); await waitDialog(p);
  const dlg = { open: await dialogOpen(p), title: await p.evaluate(() => document.querySelector('.reference-impact[open] h2, .reference-impact[open] h3')?.textContent || null), confirmDisabled: await p.evaluate(() => document.querySelector('.reference-impact[open] #impact-confirm')?.disabled ?? null) };
  step('3b-pair-preview-after-handoff', dlg); await shot(p, '04-pair-preview-after-handoff');
  if (dlg.open) { await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900); }
  const c4 = await U.checkpoint(p, L); step('3c-cancel', { zeroWrite: U.same(c0, c4) });
  R.errs = errs; L.writeJson(path.join(O, 'walk_r17_iso.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r17_iso.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
