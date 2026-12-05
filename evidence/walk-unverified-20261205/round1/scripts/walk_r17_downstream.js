// R17 有下游時的整組刪除。只用滑鼠與鍵盤改場景；page.evaluate 只讀。
// VARIANT=ref   : 下游是一支「沿著 角材 t<id> 側面」(at-face t<id>) 的普通角材（明示引用組員）
// VARIANT=stop  : 下游是一支沿外輪廓邊 e5 的普通角材，端部由組員擋住（不明示引用組員）
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT, V = process.env.VARIANT || 'ref'; fs.mkdirSync(O, { recursive: true });
const STEP = path.join(__dirname, 'r17-step.scene');
const R = { variant: V, steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1500)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, `R17${V}-${n}`));
const dialogText = p => p.evaluate(() => { const d = document.querySelector('.reference-impact[open]'); return d ? d.innerText.replace(/\n{2,}/g, '\n') : null; });
const dialogOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
const confirmState = p => p.evaluate(() => { const c = document.querySelector('.reference-impact[open] #impact-confirm'); return c ? { disabled: c.disabled, text: c.textContent.trim() } : null; });
const tl = s => s.split('\n').filter(l => /^(timber|place|boundary-pair|requires)\b/.test(l));
async function enterFace(p) { await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300); await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p); }
async function timberTab(p) { await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500); await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500); await L.lesson(p); }
async function fillMember(p, n, { anchor, A = 27, B = 20, dir = '+u', side = '+n' }) { if (anchor) await U.pick(p, `#tbPair${n}Anchor`, anchor); await U.type(p, `#tbPair${n}A`, A); await U.type(p, `#tbPair${n}B`, B); await U.pick(p, `#tbPair${n}Dir`, dir); await U.pick(p, `#tbPair${n}Side`, side); }
async function waitDialog(p) { for (let i = 0; i < 40 && !(await dialogOpen(p)); i++) await p.waitForTimeout(250); await p.waitForTimeout(400); }
async function cancelDialog(p) { await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900); }
async function confirmDialog(p) { await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(1500); }
async function zoomAt(p, x, y, n) { let t = await L.pt(p, x, y); for (let i = 0; i < n; i++) { await p.mouse.move(t.x, t.y); await p.mouse.wheel(0, -400); await p.waitForTimeout(250); t = await L.pt(p, x, y); } return t; }
async function selectMember(p, x = 250, y = 13) {
  await U.click(p, '[data-face-tool="select"]', 500); await L.lesson(p);
  await p.keyboard.press('f'); await p.waitForTimeout(500); const c = await zoomAt(p, x, y, 3); await p.mouse.click(c.x, c.y); await p.waitForTimeout(900);
  if (!(await L.visible(p, '#tbPairEdit'))) await timberTab(p);
}
(async () => {
  const { b, p, errs, version } = await L.start(); R.browser = version;
  await p.evaluate(() => { window.__toasts = []; new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.classList?.contains('toast')) window.__toasts.push(n.textContent.trim()); }))).observe(document.body, { childList: true, subtree: true }); });
  await L.newProject(p); await L.openScene(p, STEP); await enterFace(p);
  // 建立互頂組（同 11-21 已核對的路徑）
  await timberTab(p); await U.pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400); await L.lesson(p);
  await fillMember(p, 1, { anchor: 'e0' }); await fillMember(p, 2, { anchor: 'e2' });
  await p.click('#tbPairPreview'); await waitDialog(p); await confirmDialog(p);
  const pair = await U.checkpoint(p, L); const ids = [...pair.scene.matchAll(/^timber (\d+) /mg)].map(x => +x[1]);
  step('pair-created', { timber: tl(pair.scene), ids });
  await shot(p, '01-pair-created');
  // 放下游：單支角材（DS="anchor:dir:A:role;..."，依序放）
  const specs = (process.env.DS || (V === 'ref' ? 'e4|+u|27|boundary;guide|v|1/2*edge:e1:u;guide1|+v|27|primary;t1|+u|13|secondary|through 300' : 'e4|+u|27|boundary;guide|v|1/2*edge:e1:u;guide1|+v|27|primary')).split(';').map(x => x.split('|'));
  let k = 0;
  for (const [anc, dir, A, role, sel] of specs) {
    k++;
    if (anc === 'guide') { // 參考線：構件 → 參考線 → 沿 v → 進階：完整引用式
      const before = await U.checkpoint(p, L);
      await U.click(p, '#faceComponentSwitch [data-component-tab="guide"]', 500); await L.lesson(p);
      await U.pick(p, '#refGuideAxis', dir); await U.pick(p, '#refGuideMode', 'advanced'); await p.waitForTimeout(300);
      await U.type(p, '#refGuideExpr', A); await shot(p, `02-guide${k}-form`);
      await p.click('#refGuideCreate'); await p.waitForTimeout(1500);
      if (await dialogOpen(p)) { if (!(await confirmState(p))?.disabled) await confirmDialog(p); else await cancelDialog(p); }
      const after = await U.checkpoint(p, L);
      step(`guide${k}`, { added: after.scene.split('\n').filter(l => !before.scene.split('\n').includes(l)), toasts: (await p.evaluate(() => window.__toasts)).slice(-2) });
      await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500);
      continue;
    }
    await U.pick(p, '#tbPlacementMode', 'single'); await p.waitForTimeout(400);
    await U.pick(p, '#tbAnchor', anc.startsWith('guide') ? `at-line guide ${anc.slice(5)}` : `at-face ${anc}`);
    if (sel) { await p.click('#tbNewSegmentDetails summary'); await U.type(p, '#tbSelector', sel); } await U.pick(p, '#tbDir', dir); await p.waitForTimeout(300);
    await U.type(p, '#tbA', A); await U.type(p, '#tbB', 20); await U.pick(p, '#tbSide', '+n');
    await U.pick(p, '#tbRole', role);
    await shot(p, `02-downstream${k}-form`);
    const before = await U.checkpoint(p, L);
    await p.click('#tbPlace'); await p.waitForTimeout(1500);
    if (await dialogOpen(p)) { step(`downstream${k}-preview`, { text: await dialogText(p), confirm: await confirmState(p) }); await shot(p, `03-downstream${k}-preview`); if (!(await confirmState(p))?.disabled) await confirmDialog(p); else await cancelDialog(p); }
    const after = await U.checkpoint(p, L);
    step(`downstream${k}-placed`, { spec: [anc, dir, A, role], added: tl(after.scene).filter(l => !tl(before.scene).includes(l)), toasts: (await p.evaluate(() => window.__toasts)).slice(-2), undoDelta: after.undo - before.undo });
    if (after.sceneSha === before.sceneSha) throw Error('downstream not placed ' + anc);
  }
  const ds = await U.checkpoint(p, L);
  step('downstream-placed', { timber: tl(ds.scene), undoDelta: ds.undo - pair.undo });
  await p.keyboard.press('f'); await p.waitForTimeout(400); await shot(p, '04-downstream-placed');
  if (ds.sceneSha === pair.sceneSha) { step('ABORT', { reason: 'downstream not placed' }); throw Error('downstream not placed'); }
  // 整組刪除：選組員 → 編輯互頂組 → 預覽整組刪除
  await selectMember(p);
  step('selected', { sel: await L.text(p, '#tbSelected') });
  await shot(p, '05-member-selected');
  await U.click(p, '#tbPairEdit', 800);
  await p.click('#tbPairDelete'); await waitDialog(p);
  const del = { open: await dialogOpen(p), text: await dialogText(p), confirm: await confirmState(p), status: await L.text(p, '#tbPairStatus') };
  step('delete-preview', del); await shot(p, '06-delete-preview');
  const afterPrev = await U.checkpoint(p, L);
  step('delete-preview-zero-write', { same: U.same(ds, afterPrev), diff: U.diff(ds, afterPrev) });
  if (del.open && del.confirm && !del.confirm.disabled && process.env.CONFIRM === '1') {
    await confirmDialog(p); const c = await U.checkpoint(p, L);
    step('delete-confirmed', { timber: tl(c.scene), undoDelta: c.undo - ds.undo, status: await L.status(p) }); await shot(p, '07-delete-confirmed');
    await U.click(p, '#faceUndoButton', 1200); const u = await U.checkpoint(p, L);
    step('undo', { exact: u.sceneSha === ds.sceneSha, timber: tl(u.scene) }); await shot(p, '08-undo');
  } else if (del.open) {
    await cancelDialog(p); const c = await U.checkpoint(p, L);
    step('delete-cancel', { same: U.same(ds, c), diff: U.diff(ds, c) }); await shot(p, '07-delete-cancelled');
  }
  // 另一入口：右欄「整組刪除…」
  await selectMember(p);
  if (await L.visible(p, '#tbSelDelete')) {
    await p.click('#tbSelDelete'); await waitDialog(p);
    const d2 = { open: await dialogOpen(p), text: await dialogText(p), confirm: await confirmState(p), status: await L.text(p, '#tbPairStatus') };
    step('sel-delete-preview', { ...d2, sameAsPairDelete: d2.text === del.text }); await shot(p, '09-seldelete-preview');
    if (d2.open) await cancelDialog(p);
    const c = await U.checkpoint(p, L); step('sel-delete-cancel', { same: U.same(ds, c) });
  }
  R.finalScene = (await U.checkpoint(p, L)).scene; R.errs = errs;
  L.writeJson(path.join(O, `walk_r17_${V}.result.json`), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, `walk_r17_${V}.result.json`), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
