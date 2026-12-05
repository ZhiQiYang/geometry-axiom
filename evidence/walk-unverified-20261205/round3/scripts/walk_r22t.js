// R22 未核對：其他影像類型（TYPE=png|jpg|webp|gif）選房間、復原後右欄狀態。改自前一輪 walk_r22n.js。
// 只用滑鼠與鍵盤；page.evaluate 只讀畫面、dump、唯讀狀態與座標換算。右欄用「檢查器」按鈕開關。
const L = require('./lib.js');
const fs = require('fs'), path = require('path');
const TYPE = process.env.TYPE || 'png'; const O = path.resolve(__dirname, '..', 'r22t'); fs.mkdirSync(O, { recursive: true });
const PDF = process.env.SRC ? path.resolve(process.env.SRC) : path.resolve(__dirname, 'img/room.' + TYPE);
const W = +(process.env.W || 1400), H = +(process.env.H || 900);
const R = { viewport: [W, H], steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 800)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, `R22t-${TYPE}-${W}-` + n));
const text = (p, sel) => p.$eval(sel, e => e.innerText.replace(/\s+\n/g, '\n').trim()).catch(() => null);
const outline = p => p.evaluate(async () => ((await apiRequest('dump')).text.match(/^boundary 1 [^\n]*/m) || [null])[0]);
const overflow = p => p.evaluate(() => ({ scrollW: document.scrollingElement.scrollWidth, innerW: innerWidth, overflowX: document.scrollingElement.scrollWidth > innerWidth }));
const rightOpen = p => p.evaluate(() => document.body.classList.contains('drawer-right-open'));
async function right(p, open) { if ((await rightOpen(p)) !== open && await p.isVisible('#workspaceToggleRight')) { await p.click('#workspaceToggleRight'); await p.waitForTimeout(500); } }
async function clickSrc(p, x, y) {
  await right(p, false);
  const pt = await p.evaluate(([x, y]) => { const q = feUlImgToMm(ReferenceWorkspace.active(1), x, y), svg = document.getElementById('faceEditorSvg'), root = document.getElementById('faceEditorRoot'), s = svg.createSVGPoint(); s.x = q[0]; s.y = q[1]; const r = s.matrixTransform(root.getScreenCTM()); return { x: r.x, y: r.y }; }, [x, y]);
  await p.mouse.click(pt.x, pt.y); await p.waitForTimeout(250); return pt;
}
async function ctl(p, sel, fn = 'click') { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await p[fn](sel); await p.waitForTimeout(400); }
(async () => {
  const { b, p, errs } = await L.start({ w: W, h: H });
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  R.outlineBefore = await outline(p);
  // 進入面 1（窄畫面：卡片的「進入」）
  { const bx = await p.locator('.ocard[data-kind="boundary"][data-id="1"]').first().boundingBox(); await p.mouse.dblclick(bx.x + 20, bx.y + 20); await p.waitForTimeout(1500); await L.lesson(p); }
  step('entered', { overflow: await overflow(p), rightToggle: await p.isVisible('#workspaceToggleRight') }); await shot(p, '0-entered');
  await ctl(p, '[data-fi-tab="underlay"]');
  await L.noPickers(p);
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 15000 }), ctl(p, '#refImport')]);
  await fc.setFiles(PDF); await p.waitForTimeout(4000);
  R.importForm = await text(p, '#faceInspector') ; await shot(p, '0b-import-form');
  await ctl(p, '#refApply'); await p.waitForTimeout(2500);
  R.source = await p.evaluate(() => { const a = ReferenceWorkspace.active(1); const s = a && ReferenceWorkspace.context().sources.get(a.sourceId); return a ? { type: s?.meta.type, name: s?.meta.name, page: a.page, size: a.pageSize || null } : null; });
  await shot(p, '1-pdf-applied');
  await ctl(p, '#ulCalibStart'); const c1 = await clickSrc(p, 30, 30), c2 = await clickSrc(p, 230, 30);
  await right(p, true); await p.locator('#ulCalibDist').scrollIntoViewIfNeeded(); await p.click('#ulCalibDist', { clickCount: 3 }); await p.keyboard.type('2000'); await ctl(p, '#ulCalibApply'); await p.waitForTimeout(1200);
  R.mmPerUnit = await p.evaluate(() => ReferenceWorkspace.active(1)?.mmPerPx); step('calibrated', { mmPerUnit: R.mmPerUnit, clicks: [c1, c2] });
  if (await p.isVisible('#refFit')) await ctl(p, '#refFit');
  await right(p, true);
  if (!(await p.$eval('#refOutlineDetails', d => d.open).catch(() => true))) await ctl(p, '#refOutlineDetails > summary');
  await ctl(p, '#refRoomPick'); const c3 = await clickSrc(p, 70, 70);
  await p.waitForTimeout(1500); await right(p, true);
  await p.waitForSelector('#refRoomCandidate', { timeout: 20000 }).catch(() => {});
  R.candidate = await text(p, '#refRoomCandidate'); R.vertices = await p.$eval('#refRoomVertices', e => e.value).catch(() => null);
  await p.locator('#refRoomCandidate').scrollIntoViewIfNeeded().catch(() => {});
  step('candidate', { candidate: (R.candidate || '').slice(0, 400), vertices: R.vertices, overflow: await overflow(p), clicked: c3 }); await shot(p, '2-candidate');
  // 候選面板文字是否被裁切（元素寬度大於可視寬度）
  R.clipped = await p.evaluate(() => [...document.querySelectorAll('#refRoomCandidate *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible').map(e => e.tagName + '#' + e.id + '.' + e.className).slice(0, 10));
  await ctl(p, '#refRoomReviewed', 'check'); await ctl(p, '#refRoomConfirm'); await p.waitForTimeout(2000);
  const impact = p.locator('dialog.reference-impact[open]');
  if (await impact.count()) { R.impactOverflow = await overflow(p); R.impactConfirmBox = await p.locator('dialog.reference-impact[open] #impact-confirm').boundingBox(); await shot(p, '3-impact');
    R.outlineWhileImpact = await outline(p); await impact.getByRole('button', { name: '確認套用' }).click(); await p.waitForTimeout(2500); }
  R.outlineAfter = await outline(p); R.reconstruction = await p.evaluate(() => ReferenceWorkspace.reconstructionState(1)).catch(() => null);
  step('confirmed', { before: R.outlineBefore, whileImpact: R.outlineWhileImpact, after: R.outlineAfter, reconstruction: R.reconstruction, overflow: await overflow(p) }); await shot(p, '4-confirmed');
  await right(p, false);
  const panel = async () => ({ roomStatus: await text(p, '#refRoomStatus'), recon: await p.evaluate(() => ReferenceWorkspace.reconstructionState(1)).catch(() => null), sourceCard: await text(p, '.reference-source'), reconHtml: await p.evaluate(() => (document.querySelector('#refOutlineDetails')?.innerText || '').replace(/\s+/g, ' ').slice(0, 600)) });
  R.panelConfirmed = await panel();
  if (await p.isVisible('#faceUndoButton')) { await p.click('#faceUndoButton'); await p.waitForTimeout(1800); R.afterUndo = await outline(p); R.panelUndo = await panel(); await right(p, true); await p.locator('#refOutlineDetails').scrollIntoViewIfNeeded().catch(() => {}); await shot(p, '4b-undo'); await right(p, false);
    await p.click('#faceRedoButton'); await p.waitForTimeout(1800); R.afterRedo = await outline(p); R.panelRedo = await panel(); }
  else R.undoButtonVisible = false;
  step('undo-redo', { undoBack: R.afterUndo === R.outlineBefore, redoBack: R.afterRedo === R.outlineAfter, panelConfirmed: R.panelConfirmed, panelUndo: R.panelUndo, panelRedo: R.panelRedo }); await shot(p, '5-redo');
  R.errs = errs; L.writeJson(path.join(O, `walk_r22t-${TYPE}-${W}.result.json`), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, `walk_r22t-${TYPE}-${W}.result.json`), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
