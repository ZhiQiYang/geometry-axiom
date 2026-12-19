'use strict';
// 決策包 2026-12-05 第 9 題選 A：390 px 面內頂列維持 #560 的順序（檔案群在前，E2E-11）。
// 守門：左右面板開關、重做、全圖被推出首屏後，仍可經觸控橫滑或 Tab 到達並命中本身。
// DOM-CONTRACT「所有頂列按鈕必須在畫面寬度內可達」向來解讀為捲得到（r16_narrow_header.cjs）。
// Author diagnostic，不是已採入的 canvas 成本收據。需要獨立的 serve.py／bridge：
// GEOMETRY_TEST_URL=http://127.0.0.1:8799/ node tests/diagnostics/b183/narrow-toggle-reach-browser.cjs
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const TARGETS = ['faceRedoButton', 'workspaceFitButton', 'workspaceToggleLeft', 'workspaceToggleRight'];
const STRIP = '#objectWorkspace .object-workspace-actions';

// 在瀏覽器內量。hit：元素中心點落在視窗與動作列可視範圍內，且 elementFromPoint 命中元素本身（觸控要點得到）。
// part：元素在動作列內露出的部分，其中點命中元素本身（鍵盤取得焦點時，Chromium 對部分可見的元素不再捲動）。
const measure = ({ strip, ids }) => {
  const s = document.querySelector(strip), b = s.getBoundingClientRect(), out = {
    scrollLeft: s.scrollLeft, max: s.scrollWidth - s.clientWidth, strip: { left: b.left, right: b.right, y: b.top + b.height / 2 }, hit: {}, part: {},
  };
  for (const id of ids) {
    const e = document.getElementById(id), r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const inside = r.width > 0 && x >= 0 && x < innerWidth && x >= b.left && x <= b.right;
    const h = inside ? document.elementFromPoint(x, y) : null;
    out.hit[id] = !!h && e.contains(h);
    const left = Math.max(r.left, b.left, 0), right = Math.min(r.right, b.right, innerWidth), p = right - left >= 1 ? document.elementFromPoint((left + right) / 2, y) : null;
    out.part[id] = !!p && e.contains(p);
  }
  return out;
};

async function openFace(browser) {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
  const page = await context.newPage(), errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(process.env.GEOMETRY_TEST_URL);
  await page.waitForFunction(() => typeof api === 'function' && typeof enterFocus === 'function' && typeof oc !== 'undefined' &&
    typeof connection !== 'undefined' && connection.phase === 'ready');
  await page.evaluate(async () => {
    const reset = await api('reset'); if (!reset.ok) throw Error(JSON.stringify(reset));
    const made = await api('line boundary 1 outline 0,0 4000,0 4000,3000 0,3000'); if (!made.ok) throw Error(JSON.stringify(made));
    await enterFocus('face', 1);
  });
  await page.waitForFunction(() => oc.focus?.t === 'face' && !document.getElementById('faceWorkspaceLayout').hidden);
  await page.waitForTimeout(600);
  const cdp = await context.newCDPSession(page);
  return { context, page, cdp, errors, read: () => page.evaluate(measure, { strip: STRIP, ids: [...TARGETS, 'fileMenuBtn'] }) };
}

const results = [];
const check = (name, ok, evidence) => {
  results.push({ check: name, ok: !!ok, ...(ok ? {} : { evidence }) });
  console.log(JSON.stringify(results.at(-1)));
};

async function main() {
  assert.ok(process.env.GEOMETRY_TEST_URL, 'GEOMETRY_TEST_URL is required');
  const browser = await chromium.launch();
  try {
    // 1. 首屏：選項 A 的理由（檔案不被回報蓋住）仍成立；開關等確實在首屏外，否則本守門沒有意義。
    {
      const s = await openFace(browser), first = await s.read();
      check('B183_NARROW_390_FIRST_SCREEN_FILE', first.scrollLeft === 0 && first.hit.fileMenuBtn, first);
      check('B183_NARROW_390_STRIP_SCROLLS', first.max > 0, first);
      await s.context.close();
    }
    // 2. 觸控橫滑：每個目標都能由原始觸控事件捲進動作列並命中本身。
    for (const id of TARGETS) {
      const s = await openFace(browser), before = await s.read();
      const x = Math.round(before.strip.right - 10), y = Math.round(before.strip.y);
      let after = before;
      for (let swipe = 0; swipe < 4 && !after.hit[id]; swipe++) {
        await s.cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
        for (let i = 1; i <= 10; i++) await s.cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x - i * 20, y }] });
        await s.cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
        await s.page.waitForTimeout(400);
        after = await s.read();
      }
      check(`B183_NARROW_390_TOUCH_${id}`, after.hit[id] && (before.hit[id] || after.scrollLeft > before.scrollLeft), { before, after });
      check(`B183_NARROW_390_TOUCH_NO_EXCEPTION_${id}`, s.errors.length === 0, s.errors);
      await s.context.close();
    }
    // 3. Tab：從頁首起按 Tab，每個目標都會取得焦點，且取得焦點時在動作列內露出、露出部分命中本身。
    {
      const s = await openFace(browser), seen = {};
      await s.page.evaluate(() => document.activeElement?.blur());
      for (let i = 0; i < 40 && Object.keys(seen).length < TARGETS.length; i++) {
        await s.page.keyboard.press('Tab');
        await s.page.waitForTimeout(150);
        const active = await s.page.evaluate(() => document.activeElement?.id || '');
        if (TARGETS.includes(active) && !seen[active]) seen[active] = await s.read();
      }
      for (const id of TARGETS) check(`B183_NARROW_390_TAB_${id}`, !!seen[id] && seen[id].part[id], seen[id] || 'never focused');
      check('B183_NARROW_390_TAB_NO_EXCEPTION', s.errors.length === 0, s.errors);
      await s.context.close();
    }
  } finally {
    await browser.close();
  }
  const failed = results.filter(r => !r.ok).map(r => r.check);
  console.log(JSON.stringify({ browserExecuted: true, ok: failed.length === 0, width: 390, checks: results.length, failed }));
  if (failed.length) process.exitCode = 1;
}

if (require.main === module) main().catch(error => { console.error(error.stack); process.exitCode = 1; });
