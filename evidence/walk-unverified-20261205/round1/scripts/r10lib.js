// R10 共用：改自 evidence/l4-cloud-20261114/scripts/walk_r10c.js。page.evaluate 只讀畫面、dump 與唯讀查詢。
const L = require('./lib.js');
const PDF = process.env.PDF || require('path').resolve(__dirname, '../../wt-walk/geometry-web/docs/fixtures/issue54-public-rooms.pdf');
const text = (p, sel) => p.$eval(sel, e => e.innerText.replace(/\s+\n/g, '\n').trim()).catch(() => null);
const links = p => p.$$eval('[data-evidence-id]', as => as.filter(a => a.tagName === 'ARTICLE').map(a => ({ id: a.dataset.evidenceId, status: a.querySelector('[data-evidence-status]')?.dataset.evidenceStatus,
  statusText: a.querySelector('[data-evidence-status]')?.innerText, title: a.querySelector('strong')?.innerText, text: a.innerText.replace(/\s+/g, ' ').slice(0, 600),
  reviewEnabled: (() => { const c = a.querySelector('[data-evidence-reviewed]'); return c ? !c.disabled : null; })(), reviewed: a.querySelector('[data-evidence-reviewed]')?.checked ?? null,
  rebind: !!a.querySelector('[data-evidence-rebind-target]'), rebindOptions: [...a.querySelectorAll('[data-evidence-rebind-target] option')].map(o => [o.value, o.textContent.trim()]),
  buttons: [...a.querySelectorAll('button')].map(b => b.textContent.trim()) })));
async function enterFace(p, id = 1) { await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Escape'); await p.keyboard.press('f'); await p.waitForTimeout(600);
  const bx = await p.locator(`.ocard[data-kind="boundary"][data-id="${id}"]`).boundingBox();
  await p.mouse.dblclick(bx.x + bx.width / 2, bx.y + bx.height / 2); await p.waitForTimeout(1500); await L.lesson(p); }
async function openRecords(p) { await p.click('[data-fi-tab="underlay"]'); await p.waitForTimeout(700);
  if (!(await p.$eval('#refRecordDetails', d => d.open).catch(() => true))) { await p.click('#refRecordDetails > summary'); } await p.waitForTimeout(1500); }
const toCanvas = async p => { await p.locator('button:visible', { hasText: '物件畫布' }).first().click().catch(() => {}); await p.waitForTimeout(800); };
async function importPdf(p) { await p.click('[data-fi-tab="underlay"]'); await p.waitForTimeout(700); await L.noPickers(p);
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 15000 }), p.click('#refImport')]);
  await fc.setFiles(PDF); await p.waitForTimeout(4000); await p.click('#refApply'); await p.waitForTimeout(3000); }
async function addEvidence(p, targetRe, obs, slot) {
  await p.click('[data-evidence-select]'); await p.waitForTimeout(300);
  const box = await p.$eval('#faceEditorSvg', (s, k) => { const svg = s.getBoundingClientRect(); const img = [...s.querySelectorAll('image')].map(i => i.getBoundingClientRect()).sort((a, c) => c.width * c.height - a.width * a.height)[0] || svg;
    const L = Math.max(img.left, svg.left), T = Math.max(img.top, svg.top), R = Math.min(img.right, svg.right), B = Math.min(img.bottom, svg.bottom - 60);
    return { x: L + (R - L) * (0.15 + 0.2 * k), y: T + (B - T) * (0.15 + 0.2 * k), w: (R - L) * 0.12, h: (B - T) * 0.12 }; }, slot);
  await p.mouse.move(box.x, box.y); await p.mouse.down(); await p.mouse.move(box.x + box.w / 2, box.y + box.h / 2, { steps: 4 }); await p.mouse.move(box.x + box.w, box.y + box.h, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(600);
  const targets = await p.$$eval('[data-evidence-target] option', os => os.map(o => [o.value, o.textContent.trim()]));
  const opt = targets.find(([, t]) => targetRe.test(t));
  if (!opt) return { targets, chosen: null };
  await p.selectOption('[data-evidence-target]', opt[0]);
  for (const [kind, o] of Object.entries(obs)) { await p.fill(`[data-evidence-input="${kind}-text"]`, o.text); await p.fill(`[data-evidence-input="${kind}-value"]`, o.value); await p.selectOption(`[data-evidence-input="${kind}-unit"]`, o.unit); }
  await p.click('[data-evidence-save]'); await p.waitForTimeout(2500);
  return { targets, chosen: opt, message: await text(p, '[data-evidence-message]') };
}
const review = async (p, id) => { await p.click(`[data-evidence-reviewed="${id}"]`); await p.waitForTimeout(1500); };
const newest = (before, after) => after.find(l => !before.some(b => b.id === l.id));
const scrollEv = async (p, id) => { await p.locator(`article[data-evidence-id="${id}"]`).scrollIntoViewIfNeeded().catch(() => {}); await p.waitForTimeout(300); };
async function cmd(p, line) { // 物件畫布「進階指令」列：逐行輸入
  if (!(await p.isVisible('#cmd').catch(() => false))) { await p.click('#cmdToggle'); await p.waitForTimeout(300); }
  await p.click('#cmd'); await p.keyboard.press('Control+A'); await p.keyboard.type(line); await p.keyboard.press('Enter'); await p.waitForTimeout(2500);
  let impact = null; const c = p.locator('.reference-impact[open] #impact-confirm');
  if (await c.isVisible().catch(() => false)) { impact = { enabled: await c.isEnabled(), text: await p.$eval('.reference-impact[open]', d => d.innerText.slice(0, 3000)).catch(() => null) }; }
  return impact;
}
module.exports = { PDF, text, links, enterFace, openRecords, toCanvas, importPdf, addEvidence, review, newest, scrollEv, cmd };
