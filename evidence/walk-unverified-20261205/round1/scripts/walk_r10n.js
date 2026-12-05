// R10 未核對：390×844 窄畫面建立證據連結（邊界 #1）並核對。只用滑鼠與鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), E = require('./r10lib.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const W = 390, H = 844; const R = { steps: [], shots: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 900)); };
const shot = async (p, n) => R.shots.push(await L.shot(p, O, 'R10n-390-' + n));
const overflow = p => p.evaluate(() => ({ scrollW: document.scrollingElement.scrollWidth, innerW: innerWidth, overflowX: document.scrollingElement.scrollWidth > innerWidth }));
const rightOpen = p => p.evaluate(() => document.body.classList.contains('drawer-right-open'));
async function right(p, open) { if ((await rightOpen(p)) !== open && await p.isVisible('#workspaceToggleRight')) { await p.click('#workspaceToggleRight'); await p.waitForTimeout(500); } }
async function ctl(p, sel, fn = 'click', ...a) { await right(p, true); await p.locator(sel).scrollIntoViewIfNeeded().catch(() => {}); await p[fn](sel, ...a); await p.waitForTimeout(400); }
(async () => {
  const { b, p, errs } = await L.start({ w: W, h: H });
  await L.newProject(p);
  await p.click('#fileMenuBtn'); await p.waitForTimeout(200); await p.click('#exampleMenuBtn'); await p.waitForTimeout(200);
  p._accept = true; await p.click('#btnEx'); await p.waitForTimeout(1800); p._accept = false;
  await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300);
  await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p);
  await ctl(p, '[data-fi-tab="underlay"]'); await L.noPickers(p);
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 15000 }), ctl(p, '#refImport')]);
  await fc.setFiles(E.PDF); await p.waitForTimeout(4000); await ctl(p, '#refApply'); await p.waitForTimeout(2500);
  await right(p, true); if (!(await p.$eval('#refRecordDetails', d => d.open).catch(() => true))) await ctl(p, '#refRecordDetails > summary'); await p.waitForTimeout(1200);
  await shot(p, '1-records');
  const before = await E.links(p);
  await ctl(p, '[data-evidence-select]'); await p.waitForTimeout(500);
  R.panelOpenDuringSelect = await rightOpen(p);
  const box = await p.$eval('#faceEditorSvg', s => { const r = s.getBoundingClientRect(); return { x: r.left + r.width * 0.3, y: r.top + r.height * 0.3, w: r.width * 0.2, h: r.height * 0.15 }; });
  await p.mouse.move(box.x, box.y); await p.mouse.down(); await p.mouse.move(box.x + box.w / 2, box.y + box.h / 2, { steps: 4 }); await p.mouse.move(box.x + box.w, box.y + box.h, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(800);
  R.panelOpenAfterSelect = await rightOpen(p);
  await right(p, true); await p.locator('[data-evidence-target]').scrollIntoViewIfNeeded();
  const targets = await p.$$eval('[data-evidence-target] option', os => os.map(o => [o.value, o.textContent.trim()]));
  const opt = targets.find(([, t]) => /邊界 #1/.test(t));
  await p.selectOption('[data-evidence-target]', opt[0]);
  await p.click('[data-evidence-input="drawing-text"]'); await p.keyboard.type('圖面 外框 4000');
  await p.click('[data-evidence-input="drawing-value"]'); await p.keyboard.type('4000'); await p.selectOption('[data-evidence-input="drawing-unit"]', 'mm');
  step('form', { targets, overflow: await overflow(p), panelOpenDuringSelect: R.panelOpenDuringSelect, panelOpenAfterSelect: R.panelOpenAfterSelect }); await shot(p, '2-form');
  await ctl(p, '[data-evidence-save]'); await p.waitForTimeout(2500);
  const ev = E.newest(before, await E.links(p)); step('saved', { ev, overflow: await overflow(p) });
  await E.scrollEv(p, ev.id); await shot(p, '3-saved');
  await ctl(p, `[data-evidence-reviewed="${ev.id}"]`); await p.waitForTimeout(1500);
  const ev2 = (await E.links(p)).find(l => l.id === ev.id);
  R.evBox = await p.locator(`article[data-evidence-id="${ev.id}"]`).boundingBox();
  step('reviewed', { ev: ev2, overflow: await overflow(p), articleBox: R.evBox }); await E.scrollEv(p, ev.id); await shot(p, '4-reviewed');
  // 定位目標（窄畫面）
  if (await p.locator(`article[data-evidence-id="${ev.id}"] button`, { hasText: '定位原頁範圍' }).count()) { await p.locator(`article[data-evidence-id="${ev.id}"] button`, { hasText: '定位原頁範圍' }).first().click(); await p.waitForTimeout(1200); R.panelOpenAfterLocate = await rightOpen(p); await shot(p, '5-locate'); }
  R.errs = errs; L.writeJson(path.join(O, 'walk_r10n.result.json'), R); await b.close();
})().catch(e => { console.error('FATAL', e); L.writeJson(path.join(O, 'walk_r10n.result.json'), { ...R, fatal: String(e.stack || e) }); process.exit(1); });
