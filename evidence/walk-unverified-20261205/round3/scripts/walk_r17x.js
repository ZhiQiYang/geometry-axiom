// R17：有下游的整組刪除（VARIANT=ref，下游明示引用組員 → 拒絕）與「受影響對象刪後仍合法」（VARIANT=legal，只有對牆邊框材）。
// VW=390 時右欄用「檢查器」開關。只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const V = process.env.VARIANT || 'ref', VW = +(process.env.VW || 390), VH = +(process.env.VH || 844);
const O = path.resolve(__dirname, '..', 'r17x'); fs.mkdirSync(O, { recursive: true });
const STEP = path.join(__dirname, 'r17-step.scene');
const R = { variant: V, viewport: [VW, VH], steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1400)); };
const shot = (p, n) => L.shot(p, O, `R17x-${V}-${VW}-` + n);
const dialogText = p => p.evaluate(() => { const d = document.querySelector('.reference-impact[open]'); return d ? d.innerText.replace(/\n{2,}/g, '\n') : null; });
const dialogOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
const confirmState = p => p.evaluate(() => { const c = document.querySelector('.reference-impact[open] #impact-confirm'); if (!c) return null; const r = c.getBoundingClientRect(); return { disabled: c.disabled, text: c.textContent.trim(), box: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }; });
const overflow = p => p.evaluate(() => ({ scrollW: document.scrollingElement.scrollWidth, innerW: innerWidth, overflowX: document.scrollingElement.scrollWidth > innerWidth }));
const tl = s => s.split('\n').filter(l => /^(timber|place|boundary-pair|guide)\b/.test(l));
const rightOpen = p => p.evaluate(() => document.body.classList.contains('drawer-right-open'));
async function right(p, open) { if ((await rightOpen(p)) !== open && await p.isVisible('#workspaceToggleRight')) { await p.click('#workspaceToggleRight'); await p.waitForTimeout(500); } }
async function ctl(p, sel, wait = 500) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await p.click(sel); await p.waitForTimeout(wait); }
async function pick(p, sel, v) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await U.pick(p, sel, v); }
async function type(p, sel, v) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await U.type(p, sel, v); }
async function waitDialog(p) { for (let i = 0; i < 40 && !(await dialogOpen(p)); i++) await p.waitForTimeout(250); await p.waitForTimeout(400); }
async function dlgClick(p, sel) { await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await p.click(sel); await p.waitForTimeout(1500); }
const CANCEL = '.reference-impact[open] .impact-actions button:not(#impact-confirm)', CONFIRM = '.reference-impact[open] #impact-confirm';
async function selectMember(p, x = 250, y = 13) {
  await right(p, false);
  if (await L.visible(p, '[data-face-tool="select"]')) { await U.click(p, '[data-face-tool="select"]', 400); await L.lesson(p); }
  await p.keyboard.press('f'); await p.waitForTimeout(500);
  let t = await L.pt(p, x, y); for (let i = 0; i < 3; i++) { await p.mouse.move(t.x, t.y); await p.mouse.wheel(0, -400); await p.waitForTimeout(250); t = await L.pt(p, x, y); }
  await p.mouse.click(t.x, t.y); await p.waitForTimeout(900); return t;
}
(async () => {
  const { b, p, errs, version } = await L.start({ w: VW, h: VH }); R.browser = version;
  await L.newProject(p); await L.openScene(p, STEP);
  if (VW <= 400) { await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300); await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); }
  else { const bx = await p.locator('.ocard[data-kind="boundary"][data-id="1"]').first().boundingBox(); await p.mouse.dblclick(bx.x + 20, bx.y + 20); }
  await p.waitForTimeout(1500); await L.lesson(p);
  await ctl(p, '#faceInspectorTabs [data-fi-tab="components"]'); await ctl(p, '#faceComponentSwitch [data-component-tab="timber"]'); await L.lesson(p);
  await pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400); await L.lesson(p);
  for (const [n, a] of [[1, 'e0'], [2, 'e2']]) { await pick(p, `#tbPair${n}Anchor`, a); await type(p, `#tbPair${n}A`, 27); await type(p, `#tbPair${n}B`, 20); await pick(p, `#tbPair${n}Dir`, '+u'); await pick(p, `#tbPair${n}Side`, '+n'); }
  await ctl(p, '#tbPairPreview', 300); await waitDialog(p); await dlgClick(p, CONFIRM);
  const pair = await U.checkpoint(p, L); step('pair-created', { timber: tl(pair.scene), overflow: await overflow(p) });
  // 下游
  const specs = (V === 'ref' ? 'e4|+u|27|boundary;guide|v|1/2*edge:e1:u;guide1|+v|27|primary;t1|+u|13|secondary|through 300' : 'e4|+u|27|boundary').split(';').map(x => x.split('|'));
  let k = 0;
  for (const [anc, dir, A, role, sel] of specs) {
    k++; const before = await U.checkpoint(p, L);
    if (anc === 'guide') {
      await ctl(p, '#faceComponentSwitch [data-component-tab="guide"]'); await L.lesson(p);
      await pick(p, '#refGuideAxis', dir); await pick(p, '#refGuideMode', 'advanced'); await p.waitForTimeout(300);
      await type(p, '#refGuideExpr', A); await ctl(p, '#refGuideCreate', 1500);
      if (await dialogOpen(p)) { if (!(await confirmState(p))?.disabled) await dlgClick(p, CONFIRM); else await dlgClick(p, CANCEL); }
      await ctl(p, '#faceComponentSwitch [data-component-tab="timber"]');
    } else {
      await pick(p, '#tbPlacementMode', 'single'); await p.waitForTimeout(400);
      await pick(p, '#tbAnchor', anc.startsWith('guide') ? `at-line guide ${anc.slice(5)}` : `at-face ${anc}`);
      if (sel) { await ctl(p, '#tbNewSegmentDetails summary'); await type(p, '#tbSelector', sel); }
      await pick(p, '#tbDir', dir); await p.waitForTimeout(300);
      await type(p, '#tbA', A); await type(p, '#tbB', 20); await pick(p, '#tbSide', '+n'); await pick(p, '#tbRole', role);
      await ctl(p, '#tbPlace', 1500);
      if (await dialogOpen(p)) { if (!(await confirmState(p))?.disabled) await dlgClick(p, CONFIRM); else await dlgClick(p, CANCEL); }
    }
    const after = await U.checkpoint(p, L);
    step(`downstream${k}`, { spec: [anc, dir, A, role, sel], added: tl(after.scene).filter(l => !tl(before.scene).includes(l)), undoDelta: after.undo - before.undo });
    if (after.sceneSha === before.sceneSha) throw Error('downstream not placed ' + anc);
  }
  const ds = await U.checkpoint(p, L); step('downstream-placed', { timber: tl(ds.scene), overflow: await overflow(p) });
  await right(p, false); await p.keyboard.press('f'); await p.waitForTimeout(400); await shot(p, '01-downstream-placed');
  // 整組刪除：選組員 → 右欄「整組刪除…」（或 編輯互頂組 → 預覽整組刪除）
  const at = await selectMember(p); await right(p, true);
  step('selected', { at, sel: await L.text(p, '#tbSelected'), overflow: await overflow(p) });
  if (await L.visible(p, '#tbSelDelete')) await ctl(p, '#tbSelDelete', 300); else { await ctl(p, '#tbPairEdit', 800); await ctl(p, '#tbPairDelete', 300); }
  await waitDialog(p);
  const d1 = { open: await dialogOpen(p), text: await dialogText(p), confirm: await confirmState(p), overflow: await overflow(p) };
  d1.tableWrap = await p.evaluate(() => [...document.querySelectorAll('.reference-impact[open] .impact-table-wrap')].map(w => ({ sw: w.scrollWidth, cw: w.clientWidth, ox: getComputedStyle(w).overflowX })));
  step('delete-preview', d1); await shot(p, '02-delete-preview');
  await p.locator('.reference-impact[open] .impact-violation, .reference-impact[open] table').last().scrollIntoViewIfNeeded().catch(() => {}); await shot(p, '03-delete-preview-scrolled');
  const ap = await U.checkpoint(p, L); step('preview-zero-write', { same: U.same(ds, ap), diff: U.diff(ds, ap) });
  await dlgClick(p, CANCEL); const ac = await U.checkpoint(p, L); step('cancel-zero-write', { same: U.same(ds, ac), diff: U.diff(ds, ac) });
  if (d1.confirm && !d1.confirm.disabled) {
    await selectMember(p); await right(p, true);
    if (await L.visible(p, '#tbPairEdit')) { await ctl(p, '#tbPairEdit', 800); await ctl(p, '#tbPairDelete', 300); } else await ctl(p, '#tbSelDelete', 300);
    await waitDialog(p); const d2 = await dialogText(p);
    await dlgClick(p, CONFIRM); const del = await U.checkpoint(p, L);
    step('delete-confirmed', { sameText: d2 === d1.text, timber: tl(del.scene), undoDelta: del.undo - ds.undo, overflow: await overflow(p) });
    await right(p, false); await shot(p, '04-deleted');
    await U.click(p, '#faceUndoButton', 1500); const u = await U.checkpoint(p, L); step('undo', { exact: u.sceneSha === ds.sceneSha, timber: tl(u.scene) }); await shot(p, '05-undo');
    await U.click(p, '#faceRedoButton', 1500); const r = await U.checkpoint(p, L); step('redo', { sameAsDeleted: r.sceneSha === del.sceneSha, timber: tl(r.scene) });
  }
  R.errs = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(path.join(O, `walk_r17x-${V}-${VW}.result.json`), R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(path.join(O, `walk_r17x-${V}-${VW}.result.json`), { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
