// R10 未核對：證據連到角材／邊界時的刪除重建。場景變更只經 UI（面內工具、浮動列、物件畫布進階指令列、檔案選單）。
// page.evaluate 只讀畫面、dump、fe.timbers（換算點擊位置）。
const L = require('./lib.js'), E = require('./r10lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1200)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R10d-' + n));
const dlgOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
async function settleDialog(p, tag) { if (await dlgOpen(p)) { const t = await p.$eval('.reference-impact[open]', d => d.innerText.slice(0, 2500)); const en = await p.isEnabled('.reference-impact[open] #impact-confirm'); step(tag + '-dialog', { text: t, confirmEnabled: en }); await shot(p, tag + '-dialog'); if (en) await p.click('.reference-impact[open] #impact-confirm'); else await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(1500); } }
const lines = async (p, re) => (await L.snap(p)).split('\n').filter(l => re.test(l));
async function selectTimberAt(p, id) {
  await p.click('[data-face-tool="select"]'); await p.waitForTimeout(400); await L.lesson(p);
  const t = await p.evaluate(i => { const t = fe.timbers.find(x => x.id === i); if (!t) return null; return t.dir.endsWith('v') ? [t.centerline, t.v + t.length / 2] : [t.u + t.length / 2, t.centerline]; }, id);
  if (!t) return false; const c = await L.pt(p, t[0], t[1]); await p.mouse.click(c.x, c.y); await p.waitForTimeout(900);
  return p.evaluate(i => fe.sel?.kind === 'timber' && fe.sel.id === i, id);
}
const toasts = p => p.evaluate(() => (window.__toasts || []).slice(-3));
const watchToasts = p => p.evaluate(() => { window.__toasts = []; new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.classList?.contains('toast')) window.__toasts.push(n.textContent.trim()); }))).observe(document.body, { childList: true, subtree: true }); });
const ev = async (p, id) => (await E.links(p)).find(l => l.id === id);
(async () => {
  let { b, p, errs } = await L.start(); await watchToasts(p);
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  R.start = await lines(p, /^(boundary|timber|place)/);
  // ---- T：角材 #1 ----
  await E.enterFace(p, 1); await E.importPdf(p);
  step('T1-select', { ok: await selectTimberAt(p, 1) });
  await E.openRecords(p);
  let before = await E.links(p);
  const add = await E.addEvidence(p, /角材 #1\b/, { drawing: { text: '圖面 主支1 2960', value: '2960', unit: 'mm' } }, 0);
  const eT = E.newest(before, await E.links(p)); step('T2-add', { add: { targets: add.targets, chosen: add.chosen, message: add.message }, ev: eT });
  await E.review(p, eT.id); step('T3-reviewed', { ev: await ev(p, eT.id) }); await E.scrollEv(p, eT.id); await shot(p, 'T3-reviewed');
  // 刪除角材 1：選取 → 浮動列「刪除」
  step('T4-select-again', { ok: await selectTimberAt(p, 1) });
  await p.locator('#feActionBar button').filter({ hasText: '刪除' }).first().click(); await p.waitForTimeout(1500); await settleDialog(p, 'T4-delete');
  step('T4-deleted', { timber: await lines(p, /^(timber|place) 1 /), toasts: await toasts(p) });
  await E.openRecords(p); step('T5-after-delete', { ev: await ev(p, eT.id) }); await E.scrollEv(p, eT.id); await shot(p, 'T5-after-delete');
  // 重建：面內角材工具沿參考線 1 放一支同截面主支
  await p.click('#faceInspectorTabs [data-fi-tab="components"]'); await p.waitForTimeout(400); await p.click('#faceComponentSwitch [data-component-tab="timber"]'); await p.waitForTimeout(400); await L.lesson(p);
  await U.pick(p, '#tbAnchor', 'at-line guide 1'); await U.pick(p, '#tbDir', '+v'); await U.type(p, '#tbA', 27); await U.type(p, '#tbB', 33); await U.pick(p, '#tbSide', '+n'); await U.pick(p, '#tbRole', 'primary');
  const pre = await lines(p, /^(timber|place) /);
  await p.click('#tbPlace'); await p.waitForTimeout(1500); await settleDialog(p, 'T6-place');
  const post = await lines(p, /^(timber|place) /); const added = post.filter(l => !pre.includes(l));
  step('T6-rebuilt-by-tool', { added, toasts: await toasts(p) });
  if (!added.includes('timber 1 27 33 role primary')) {
    // 工具配到別的 id：復原，改用物件畫布「進階指令」以同 id 重建
    await p.click('#faceUndoButton'); await p.waitForTimeout(1200);
    step('T6b-undo-tool', { timber: await lines(p, /^(timber|place) /) });
    await E.toCanvas(p);
    const i1 = await E.cmd(p, 'timber 1 27 33 role primary'); if (i1) await settleDialog(p, 'T6c-cmd1');
    const i2 = await E.cmd(p, 'place 1 on 1 at-line guide 1 +v +n'); if (i2) await settleDialog(p, 'T6c-cmd2');
    step('T6c-rebuilt-by-cmd', { timber: await lines(p, /^(timber|place) /), toasts: await toasts(p) });
    await E.enterFace(p, 1);
  }
  await E.openRecords(p); step('T7-after-rebuild', { ev: await ev(p, eT.id) }); await E.scrollEv(p, eT.id); await shot(p, 'T7-after-rebuild');
  // 明選重新關聯：先選角材 1，再開紀錄
  step('T8-select', { ok: await selectTimberAt(p, 1) }); await E.openRecords(p);
  let cur = await ev(p, eT.id); step('T8-rebind-options', { opts: cur.rebindOptions });
  const opt = cur.rebindOptions.find(([, t]) => /角材 #1\b/.test(t));
  if (opt) { await p.selectOption(`[data-evidence-rebind-target="${eT.id}"]`, opt[0]); await p.click(`[data-evidence-rebind="${eT.id}"]`); await p.waitForTimeout(2000); }
  step('T8-rebound', { ev: await ev(p, eT.id), msg: await E.text(p, '[data-evidence-message]') });
  await E.review(p, eT.id); step('T9-rereviewed', { ev: await ev(p, eT.id) }); await E.scrollEv(p, eT.id); await shot(p, 'T9-rereviewed');
  // ---- B：邊界 #2 ----
  await E.toCanvas(p);
  const b1 = await E.cmd(p, 'boundary 2 outline 5000,0 6000,0 6000,1000 5000,1000'); if (b1) await settleDialog(p, 'B1-cmd');
  step('B1-created', { b: await lines(p, /^boundary 2 /), toasts: await toasts(p) });
  await E.enterFace(p, 2); await E.importPdf(p); await E.openRecords(p);
  before = await E.links(p); step('B2-links-in-face2', { ids: before.map(l => [l.id, l.title, l.status]) });
  const addB = await E.addEvidence(p, /邊界 #2\b/, { drawing: { text: '圖面 邊界2 1000', value: '1000', unit: 'mm' } }, 1);
  const eB = E.newest(before, await E.links(p)); step('B2-add', { chosen: addB.chosen, targets: addB.targets, ev: eB });
  await E.review(p, eB.id); step('B3-reviewed', { ev: await ev(p, eB.id) }); await E.scrollEv(p, eB.id); await shot(p, 'B3-reviewed');
  // 刪除邊界 2：物件畫布選卡片 → Delete
  await E.toCanvas(p); await p.keyboard.press('f'); await p.waitForTimeout(500);
  await p.click('.ocard[data-kind="boundary"][data-id="2"]'); await p.waitForTimeout(500);
  await p.keyboard.press('Delete'); await p.waitForTimeout(1500); await settleDialog(p, 'B4-delete');
  step('B4-deleted', { b: await lines(p, /^boundary /), toasts: await toasts(p) }); await shot(p, 'B4-deleted');
  await E.enterFace(p, 1); await E.openRecords(p); step('B5-after-delete', { ev: await ev(p, eB.id), evT: (await ev(p, eT.id))?.status }); await E.scrollEv(p, eB.id); await shot(p, 'B5-after-delete');
  await E.toCanvas(p);
  const b6 = await E.cmd(p, 'boundary 2 outline 5000,0 6000,0 6000,1000 5000,1000'); if (b6) await settleDialog(p, 'B6-cmd');
  step('B6-rebuilt', { b: await lines(p, /^boundary /) });
  await E.enterFace(p, 1); await E.openRecords(p); step('B7-after-rebuild', { ev: await ev(p, eB.id) }); await E.scrollEv(p, eB.id); await shot(p, 'B7-after-rebuild');
  // 到面 2 明選重新關聯
  await E.toCanvas(p); await E.enterFace(p, 2); await p.click('[data-fi-tab="underlay"]'); await p.waitForTimeout(700);
  R.face2UnderlayAfterRebuild = await p.evaluate(() => !!document.querySelector('#faceEditorSvg image'));
  if (!R.face2UnderlayAfterRebuild) await E.importPdf(p);
  await E.openRecords(p); cur = await ev(p, eB.id); step('B8-rebind-options', { ev: cur });
  const optB = cur?.rebindOptions.find(([, t]) => /邊界 #2\b/.test(t));
  if (optB) { await p.selectOption(`[data-evidence-rebind-target="${eB.id}"]`, optB[0]); await p.click(`[data-evidence-rebind="${eB.id}"]`); await p.waitForTimeout(2000); }
  step('B8-rebound', { ev: await ev(p, eB.id), msg: await E.text(p, '[data-evidence-message]') });
  await E.review(p, eB.id); step('B9-rereviewed', { ev: await ev(p, eB.id) }); await E.scrollEv(p, eB.id); await shot(p, 'B9-rereviewed');
  // 另存 → 新瀏覽器冷開
  await E.toCanvas(p); R.saved = await L.saveProject(p, path.join(O, 'r10d.gcanvas'));
  R.sceneBefore = await L.snap(p); R.errsA = errs.slice(); await b.close();
  ({ b, p, errs } = await L.start());
  await L.newProject(p); await L.openProject(p, path.join(O, 'r10d.gcanvas')); await p.waitForTimeout(1500);
  R.coldSceneSame = (await L.snap(p)) === R.sceneBefore;
  await E.enterFace(p, 1); await p.click('[data-fi-tab="underlay"]'); await p.waitForTimeout(700); await E.openRecords(p);
  step('C-cold', { T: await ev(p, eT.id), B: await ev(p, eB.id), sceneSame: R.coldSceneSame }); await E.scrollEv(p, eB.id); await shot(p, 'C-cold');
  R.errsB = errs; L.writeJson(path.join(O, 'walk_r10d.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r10d.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
