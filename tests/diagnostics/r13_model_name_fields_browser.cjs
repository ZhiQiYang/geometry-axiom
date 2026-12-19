/* #550：既有模型來源名稱與建立後狀態文字，只換行、不截斷。
 * 真 App／原生橋接／Chromium；沿用 r13_library_card_layout_browser 的範例建立入口。
 * 本測具只驗 #smSourceSummary strong、#smStatus，不能冒充全 App 名稱驗收或 L4。
 * GEOMETRY_TEST_URL 必須指向隔離的 loopback 服務。R13_NAME_FIELDS_JSON 保存原量測；
 * BASE_SHORT_JSON 指向修前原件時，逐點核對兩個寬度的短名稱版面。
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const url = process.env.GEOMETRY_TEST_URL;
if (!url || !['127.0.0.1', 'localhost', '[::1]'].includes(new URL(url).hostname))
  throw Error('GEOMETRY_TEST_URL must name a dedicated loopback service');
const cases = [['short', '客廳'], ['ascii', 'M'.repeat(100)], ['cjk', '室'.repeat(100)], ['emoji', '🏠'.repeat(50)]];
const result = {schema: 'r13-model-name-fields-diagnostic/1', measurements: [], short: {}, failures: [], errors: [],
  shortComparison: {requested: !!process.env.BASE_SHORT_JSON, performed: false}};
let browser;
function check(name, value, detail) {
  console.log(`${value ? 'PASS' : 'FAIL'} ${name} ${JSON.stringify(detail)}`);
  if (!value) result.failures.push({name, detail});
}
async function ready(page) {
  await page.waitForFunction(() => typeof connection !== 'undefined' && connection.phase === 'ready' && !ReferenceWorkspace.busy && !oc.busy,
    null, {timeout: 60000});
}
async function settle(page) {
  await page.evaluate(async () => { await document.fonts.ready; await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))); });
}
async function create(page, name) {
  assert.equal(await page.evaluate(() => ReferenceWorkspace.getSpaceModels().length), 0, 'R13_NAME_FIXTURE_EMPTY');
  await page.evaluate(() => { void SpaceModelWorkspace.openExample(); });
  await page.waitForFunction(() => { const s = SpaceModelWorkspace.snapshot(); return s.resultSummary != null && !s.stale; }, null, {timeout: 60000});
  if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
  await page.locator('#smModelName').fill(name);
  await page.locator('#smConfirmFaces').check();
  await page.locator('#smCreate').click();
  await page.waitForFunction(() => !!SpaceModelWorkspace.snapshot().createdId, null, {timeout: 60000});
  await settle(page);
  return page.evaluate(() => SpaceModelWorkspace.snapshot().createdId);
}
async function measure(page, selector, containerSelector) {
  return page.evaluate(([selector, containerSelector]) => {
    const node = document.querySelector(selector), container = document.querySelector(containerSelector);
    if (!node || !container) throw Error('R13_NAME_MEASUREMENT_NODE_MISSING: ' + selector);
    const box = container.getBoundingClientRect(), style = getComputedStyle(node), cs = getComputedStyle(container);
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), rects = [];
    while (walker.nextNode()) {
      const range = document.createRange(); range.selectNodeContents(walker.currentNode);
      for (const r of range.getClientRects()) rects.push({left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height});
    }
    const geometry = r => [r.left, r.top, r.width, r.height].map(x => Math.round(x * 100) / 100);
    const clipping = [...new Set([node, container])].map(el => {
      const s = getComputedStyle(el), b = el.getBoundingClientRect();
      const top = b.top + parseFloat(s.borderTopWidth || 0), bottom = b.bottom - parseFloat(s.borderBottomWidth || 0);
      return {tag: el.tagName, overflowY: s.overflowY, scrollHeight: el.scrollHeight, clientHeight: el.clientHeight,
        verticalClip: ['hidden', 'clip'].includes(s.overflowY) &&
          (el.scrollHeight > el.clientHeight || rects.some(r => r.top < top - 0.5 || r.bottom > bottom + 0.5)),
        clip: s.clip, clipPath: s.clipPath, lineClamp: s.webkitLineClamp || s.lineClamp || 'none'};
    });
    return {selector, text: node.textContent, scrollWidth: container.scrollWidth, clientWidth: container.clientWidth,
      textRects: rects, left: box.left + parseFloat(cs.borderLeftWidth || 0), right: box.right - parseFloat(cs.borderRightWidth || 0),
      visible: !!node.getClientRects().length && style.visibility === 'visible' && style.display !== 'none',
      whiteSpace: style.whiteSpace, textOverflow: style.textOverflow, clipping,
      pseudo: ['::before', '::after'].map(p => getComputedStyle(node, p).content).filter(c => c && c !== 'none' && c !== 'normal'),
      shortGeometry: {text: node.textContent, node: geometry(node.getBoundingClientRect()), container: geometry(box),
        fragments: rects.map(geometry), display: style.display, font: style.font, lineHeight: style.lineHeight}};
  }, [selector, containerSelector]);
}
function verify(m, expected, width, kind, location) {
  const key = `R13_NAME_${location}_${width}_${kind}`;
  result.measurements.push({width, kind, location, ...m});
  check(key + '_FULL_TEXT', m.text === expected, {actual: m.text, expected});
  check(key + '_VISIBLE_TEXT', m.visible && m.textRects.some(r => r.width > 0 && r.height > 0), {visible: m.visible, fragments: m.textRects.length});
  check(key + '_NO_HORIZONTAL_OVERFLOW', m.scrollWidth <= m.clientWidth, {scrollWidth: m.scrollWidth, clientWidth: m.clientWidth});
  // Range 的浮點座標以 CSS 像素量測，容器邊界容許半個像素的四捨五入差。
  check(key + '_TEXT_WITHIN_CONTAINER', m.textRects.every(r => r.left >= m.left - 0.5 && r.right <= m.right + 0.5),
    {left: m.left, right: m.right, fragments: m.textRects});
  check(key + '_NO_TRUNCATION', m.whiteSpace !== 'nowrap' && m.textOverflow !== 'ellipsis' && m.pseudo.length === 0,
    {whiteSpace: m.whiteSpace, textOverflow: m.textOverflow, pseudo: m.pseudo});
  // 既有狀態列允許縱向捲動；hidden/clip、line-clamp 或裁切路徑不能冒充全文可讀。
  check(key + '_NO_VERTICAL_CLIP', m.clipping.every(x => !x.verticalClip && ['auto', ''].includes(x.clip) &&
    ['none', ''].includes(x.clipPath) && ['none', '0', ''].includes(x.lineClamp)), m.clipping);
  if (kind === 'short') result.short[`${width}/${location}`] = m.shortGeometry;
}
(async () => {
  try {
    browser = await chromium.launch(process.env.GEOMETRY_CHROME ? {executablePath: process.env.GEOMETRY_CHROME} : {});
    for (const [width, height] of [[1400, 900], [390, 844]]) {
      for (const [kind, name] of cases) {
        const context = await browser.newContext({viewport: {width, height}}), page = await context.newPage();
        try {
          page.on('pageerror', e => result.errors.push(`${width}/${kind}: ${e.message}`));
          await page.goto(url); await ready(page);
          const id = await create(page, name);
          const expected = `「${name}」已加入目前專案，尚未保存成檔案。請按「保存專案 .gcanvas」，之後可完整重開。`;
          verify(await measure(page, '#smStatus', '#smStatus'), expected, width, kind, 'STATUS');
          await page.evaluate(() => SpaceModelWorkspace.openLibrary());
          await page.locator(`[data-sm-open-model="${id}"]`).click();
          if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
          await settle(page);
          verify(await measure(page, '#smSourceSummary strong', '#smSourceSummary'), name, width, kind, 'SOURCE');
        } finally { await context.close(); }
      }
    }
    check('R13_NAME_NO_BROWSER_ERRORS', result.errors.length === 0, result.errors);
    if (process.env.BASE_SHORT_JSON) {
      const before = JSON.parse(fs.readFileSync(process.env.BASE_SHORT_JSON, 'utf8'));
      assert.equal(Object.keys(before.short || {}).length, 4, 'R13_NAME_SHORT_BASELINE_COMPLETE');
      assert.deepEqual(result.short, before.short, 'R13_NAME_SHORT_GEOMETRY_UNCHANGED');
      result.shortComparison.performed = true;
    }
    assert.deepEqual(result.failures, [], 'R13_NAME_FIELDS_LAYOUT');
    result.status = 'pass';
  } catch (error) {
    result.status = result.failures.length || error.code === 'ERR_ASSERTION' ? 'fail' : 'blocked'; result.error = error.stack;
    console.error(error.stack); process.exitCode = result.status === 'fail' ? 1 : 3;
  } finally {
    if (browser) await browser.close();
    if (process.env.R13_NAME_FIELDS_JSON) fs.writeFileSync(process.env.R13_NAME_FIELDS_JSON, JSON.stringify(result, null, 2) + '\n');
    console.log('R13_NAME_FIELDS_RESULT ' + JSON.stringify({status: result.status, measurements: result.measurements.length,
      failures: result.failures.length, browserErrors: result.errors.length, shortSnapshots: Object.keys(result.short).length,
      shortComparison: result.shortComparison}));
  }
})();
