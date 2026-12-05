// R17 390×844：建立互頂組 → 選組員 → 整組刪除（預覽、取消、再預覽、確認、復原、重做）。只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const STEP = path.join(__dirname, 'r17-step.scene');
const VW = +(process.env.VW || 390), VH = +(process.env.VH || 844);
const R = { viewport: [VW, VH], steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1600)); };
const shot = (p, n) => L.shot(p, O, `R17n-${VW}-` + n);
const dialogText = p => p.evaluate(() => { const d = document.querySelector('.reference-impact[open]'); return d ? d.innerText.replace(/\n{2,}/g, '\n') : null; });
const dialogOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
const confirmState = p => p.evaluate(() => { const c = document.querySelector('.reference-impact[open] #impact-confirm'); if (!c) return null; const r = c.getBoundingClientRect(); return { disabled: c.disabled, text: c.textContent.trim(), box: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)], inView: r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight }; });
const overflow = p => p.evaluate(() => ({ scrollW: document.scrollingElement.scrollWidth, innerW: innerWidth, overflowX: document.scrollingElement.scrollWidth > innerWidth }));
const tl = s => s.split('\n').filter(l => /^(timber|place|boundary-pair)\b/.test(l));
const rightOpen = p => p.evaluate(() => document.body.classList.contains('drawer-right-open'));
async function right(p, open) { if ((await rightOpen(p)) !== open && await p.isVisible('#workspaceToggleRight')) { await p.click('#workspaceToggleRight'); await p.waitForTimeout(500); } }
async function ctl(p, sel, wait = 500) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await p.click(sel); await p.waitForTimeout(wait); }
async function pick(p, sel, v) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await U.pick(p, sel, v); }
async function type(p, sel, v) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await U.type(p, sel, v); }
async function waitDialog(p) { for (let i = 0; i < 40 && !(await dialogOpen(p)); i++) await p.waitForTimeout(250); await p.waitForTimeout(400); }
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
  await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300);
  await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p);
  step('entered', { overflow: await overflow(p), rightToggle: await p.isVisible('#workspaceToggleRight') });
  await ctl(p, '#faceInspectorTabs [data-fi-tab="components"]'); await ctl(p, '#faceComponentSwitch [data-component-tab="timber"]'); await L.lesson(p);
  await pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400); await L.lesson(p);
  for (const [n, a] of [[1, 'e0'], [2, 'e2']]) { await pick(p, `#tbPair${n}Anchor`, a); await type(p, `#tbPair${n}A`, 27); await type(p, `#tbPair${n}B`, 20); await pick(p, `#tbPair${n}Dir`, '+u'); await pick(p, `#tbPair${n}Side`, '+n'); }
  await ctl(p, '#tbPairPreview', 300); await waitDialog(p);
  step('pair-preview', { confirm: await confirmState(p), overflow: await overflow(p) });
  await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(1600);
  const pair = await U.checkpoint(p, L); step('pair-created', { timber: tl(pair.scene), overflow: await overflow(p) });
  await shot(p, '01-pair-created');
  // 選組員
  const at = await selectMember(p);
  await right(p, true);
  step('selected', { at, sel: await L.text(p, '#tbSelected'), hasSelDelete: await L.visible(p, '#tbSelDelete'), hasPairEdit: await L.visible(p, '#tbPairEdit'), overflow: await overflow(p) });
  await p.locator('#tbSelected').scrollIntoViewIfNeeded().catch(() => {});
  await shot(p, '02-member-selected');
  // 右欄「整組刪除…」→ 預覽 → 取消
  const delSel = (await L.visible(p, '#tbSelDelete')) ? '#tbSelDelete' : null;
  if (delSel) await ctl(p, delSel, 300); else { await ctl(p, '#tbPairEdit', 800); await ctl(p, '#tbPairDelete', 300); }
  await waitDialog(p);
  const d1 = { via: delSel || '#tbPairEdit→#tbPairDelete', open: await dialogOpen(p), text: await dialogText(p), confirm: await confirmState(p), overflow: await overflow(p) };
  d1.tables = await p.evaluate(() => [...document.querySelectorAll('.reference-impact[open] table')].map(t => { let a = t; const chain = []; while (a && a !== document.body) { const cs = getComputedStyle(a); chain.push({ tag: a.tagName, cls: a.className, sw: a.scrollWidth, cw: a.clientWidth, ox: cs.overflowX }); a = a.parentElement; if (chain.length > 4) break; } return chain; }));
  step('delete-preview', d1); await shot(p, '03-delete-preview');
  const afterPrev = await U.checkpoint(p, L); step('delete-preview-zero-write', { same: U.same(pair, afterPrev), diff: U.diff(pair, afterPrev) });
  await p.locator('.reference-impact[open] .impact-actions button:not(#impact-confirm)').scrollIntoViewIfNeeded().catch(() => {});
  await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900);
  const afterCancel = await U.checkpoint(p, L); step('delete-cancel', { same: U.same(pair, afterCancel), diff: U.diff(pair, afterCancel) });
  // 第二個入口：編輯互頂組 → 預覽整組刪除 → 確認
  await selectMember(p); await right(p, true);
  if (await L.visible(p, '#tbPairEdit')) { await ctl(p, '#tbPairEdit', 800); await ctl(p, '#tbPairDelete', 300); } else await ctl(p, '#tbSelDelete', 300);
  await waitDialog(p);
  const d2 = { open: await dialogOpen(p), text: await dialogText(p), confirm: await confirmState(p), overflow: await overflow(p) };
  step('delete-preview-2', { ...d2, sameText: d2.text === d1.text }); await shot(p, '04-delete-preview-2');
  await p.locator('.reference-impact[open] #impact-confirm').scrollIntoViewIfNeeded().catch(() => {});
  await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(1600);
  const del = await U.checkpoint(p, L); step('delete-confirmed', { timber: tl(del.scene), undoDelta: del.undo - pair.undo, overflow: await overflow(p) });
  await right(p, false); await shot(p, '05-deleted');
  await U.click(p, '#faceUndoButton', 1500); const u = await U.checkpoint(p, L); step('undo', { exact: u.sceneSha === pair.sceneSha, timber: tl(u.scene) }); await shot(p, '06-undo');
  await U.click(p, '#faceRedoButton', 1500); const r = await U.checkpoint(p, L); step('redo', { sameAsDeleted: r.sceneSha === del.sceneSha, timber: tl(r.scene) });
  R.errs = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(O + `/walk_r17n-${VW}.result.json`, R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + `/walk_r17n-${VW}.result.json`, { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
