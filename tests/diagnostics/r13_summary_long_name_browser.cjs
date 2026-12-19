/* R13 模型核對摘要：長名稱不得水平溢出（BACKLOG「既有缺口」96 位元組不斷行名稱）。
 * I63a（公理層.md:1937）衝突要列出涉及欄位；名稱照全文顯示，不截斷，所以只能靠換行。
 * 真 App＋原生橋接＋Chromium。固定資料（範例模型、補資料紀錄、多列核對範圍）以程式準備：
 * App 目前只會產生單列範圍，多列範圍只能從專案檔載入，這裡直接放進目前專案的附件。
 * 量測只讀版面：summary 與所在捲動容器的 scrollWidth 不得大於 clientWidth。
 *
 * GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ node tests/diagnostics/r13_summary_long_name_browser.cjs
 * 選用 GEOMETRY_CHROME 指定 Chromium 執行檔。
 */
'use strict';
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const APP_URL = process.env.GEOMETRY_TEST_URL;
if (!APP_URL) throw Error('GEOMETRY_TEST_URL is required');
if (!['127.0.0.1', 'localhost', '[::1]'].includes(new URL(APP_URL).hostname)) throw Error('A dedicated loopback service is required');
// 每個名稱 96 位元組（reconstruction-data.js 的上限），沒有任何斷行點。
const LONG_A = 'A'.repeat(96), LONG_B = 'B'.repeat(96);

async function ready(page) {
  await page.waitForFunction(() => typeof connection !== 'undefined' && connection.phase === 'ready' && !ReferenceWorkspace.busy && !oc.busy, null, {timeout: 60000});
}
async function createExampleModel(page) {
  // 新頁面本身就是空白專案；不另開新專案。
  assert.equal(await page.evaluate(() => ReferenceWorkspace.getSpaceModels().length), 0);
  await page.evaluate(() => { void SpaceModelWorkspace.openExample(); });
  await page.waitForFunction(() => { const s = SpaceModelWorkspace.snapshot(); return s.resultSummary != null && !s.stale; }, null, {timeout: 60000});
  if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
  await page.locator('#smConfirmFaces').check();
  await page.locator('#smCreate').click();
  await page.waitForFunction(() => !!SpaceModelWorkspace.snapshot().createdId, null, {timeout: 60000});
  return page.evaluate(() => SpaceModelWorkspace.snapshot().createdId);
}
// 與 tests/test_r13_reconstruction_ui.js R13_I63C_ROW_RELATIONS 的 odd 情境同型：
// 房間高度供值列＋僅核對來源且矛盾的 RC 柱＋本次明選不納入的 RC 柱。
async function injectReview(page, modelId, names) {
  await page.evaluate(async ({modelId, names}) => {
    const R = GeometryReconstructionData, token = () => ReferenceWorkspace.getProjectState().contextToken;
    const edit = action => ReferenceWorkspace.reconstructionEdit(action, token());
    const basis = key => ({kind: ['bottom', 'top'].includes(key) ? 'world-z' : 'distance', note: ''});
    const fill = (id, raw) => {
      edit({type: 'edit', id, fields: Object.fromEntries(Object.entries(raw).map(([key, text]) => [key, {raw: String(text), unit: 'mm', basis: basis(key)}]))});
      for (const field of Object.keys(raw)) edit({type: 'confirm', id, field});
    };
    edit({type: 'create', kind: 'room-height', name: '客廳'}); fill('rd-1', {bottom: 0, height: 2531});
    edit({type: 'create', kind: 'rc-column', name: names.clash}); fill('rd-2', {bottom: 0, height: 2531, top: 9999});
    edit({type: 'create', kind: 'rc-column', name: names.omitted});
    const value = ReferenceWorkspace.readFeatureAttachment(R.KIND);
    const model = {id: modelId, source: {}, input: {mode: 'plan', base_scene: '', settings: {bottom: 0, height: 2531, wall_thickness: null}}, result: {}};
    const review = await R.makeReview(value, 'rd-1', model);
    const rc = value.records.find(item => item.id === 'rd-2'), skipped = value.records.find(item => item.id === 'rd-3');
    review.scope.push({recordId: rc.id, revision: rc.revision, snapshot: structuredClone(rc), uses: [], checks: [],
      omitted: [['x'], ['y'], ['width'], ['depth'], ['bottom', 1], ['top', 1], ['height', 1]].map(([field, clash]) => clash ? {field, reason: 'needs-review', detail: 'contradiction'} : {field, reason: 'missing-value', detail: 'empty'}),
      missing: false, disposition: 'adopted'});
    review.scope.push({recordId: skipped.id, revision: skipped.revision, reason: 'not-selected', missing: false, disposition: 'omitted'});
    review.completeness = 'defined-subset';
    value.reviews.push(review);
    const record = ReferenceWorkspace.context().featureAttachments.find(item => item.kind === R.KIND);
    record.value = value;
  }, {modelId, names});
}
const measure = (page, selector, container) => page.evaluate(([selector, container]) => {
  const node = document.querySelector(selector), box = node.closest(container), r = node.getBoundingClientRect(), b = box.getBoundingClientRect();
  return {text: node.textContent, visible: !!node.getClientRects().length, nodeScroll: node.scrollWidth, nodeClient: node.clientWidth,
    boxScroll: box.scrollWidth, boxClient: box.clientWidth, nodeRight: Math.round(r.right), boxRight: Math.round(b.right),
    docScroll: document.documentElement.scrollWidth, innerWidth};
}, [selector, container]);
function overflowPx(m, inline) {
  // <small> 是 inline，clientWidth 為 0；只量它所在的卡片與捲動容器。
  return Math.max(inline ? 0 : m.nodeScroll - m.nodeClient, m.boxScroll - m.boxClient, m.nodeRight - m.boxRight, 0);
}

(async () => {
  const browser = await chromium.launch(process.env.GEOMETRY_CHROME ? {executablePath: process.env.GEOMETRY_CHROME} : {});
  const failures = [], errors = [];
  try {
    for (const [width, height] of [[1400, 900], [390, 844]]) {
      const context = await browser.newContext({viewport: {width, height}});
      const page = await context.newPage();
      page.on('pageerror', error => errors.push(width + ' ' + error.message));
      await page.goto(APP_URL); await ready(page);
      const modelId = await createExampleModel(page);
      await injectReview(page, modelId, {clash: LONG_A, omitted: LONG_B});
      // 已開啟模型的設定欄（#smReconstructionSummary）。
      await page.evaluate(() => SpaceModelWorkspace.openLibrary());
      await page.locator(`[data-sm-open-model="${modelId}"]`).click();
      await page.waitForFunction(() => !document.querySelector('#smReconstructionSummary').hidden);
      if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
      const setup = await measure(page, '#smReconstructionSummary', '.sm-setup-scroll');
      // 模型庫卡片（[data-sm-reconstruction-model]）。
      await page.evaluate(() => SpaceModelWorkspace.openLibrary());
      await page.waitForFunction(id => { const n = document.querySelector(`[data-sm-reconstruction-model="${id}"]`); return n && !n.hidden; }, modelId);
      const card = await measure(page, `[data-sm-reconstruction-model="${modelId}"]`, '.sm-model-card');
      const library = await measure(page, `[data-sm-reconstruction-model="${modelId}"]`, '.sm-library-panel');
      for (const [name, m, inline] of [['setup summary', setup, false], ['library card', card, true], ['library panel', library, true]]) {
        const px = overflowPx(m, inline);
        console.log(`${width} ${name}: overflow ${px}px ${JSON.stringify({...m, text: undefined})}`);
        // 名稱照全文顯示（不截斷）：兩個 96 位元組名稱都要原樣出現在摘要。
        if (!m.text.includes(LONG_A) || !m.text.includes(LONG_B)) failures.push(`R13_SUMMARY_LONG_NAME_FULL_TEXT ${width} ${name}`);
        if (!m.visible) failures.push(`R13_SUMMARY_LONG_NAME_VISIBLE ${width} ${name}`);
        if (px > 0) failures.push(`R13_SUMMARY_LONG_NAME_NO_HORIZONTAL_OVERFLOW ${width} ${name} ${px}px`);
      }
      await context.close();
    }
    if (errors.length) failures.push('page errors: ' + errors.join(' | '));
    assert.deepEqual(failures, [], 'R13_SUMMARY_LONG_NAME_WRAPS');
    console.log('R13_SUMMARY_LONG_NAME_RESULT pass');
  } catch (error) {
    console.error(error.message); console.log('R13_SUMMARY_LONG_NAME_RESULT fail'); process.exitCode = 1;
  } finally { await browser.close(); }
})();
