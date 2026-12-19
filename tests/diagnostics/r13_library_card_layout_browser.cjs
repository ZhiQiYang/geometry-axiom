/* 空間建模「模型庫」卡片版面（BACKLOG「模型庫卡片：模型名稱溢出與摘要並排」）。
 * (1) 模型名稱 <h3>：#smModelName maxlength=100，可為 100 字元不斷行字串；全文顯示、不截斷，
 *     卡片與模型庫面板不得因此水平溢出。
 * (2) 日期／來源 <small> 與核對摘要 <small>（I63a，公理層.md:1937）不得擠在同一行；
 *     只靠版面分開，不得用 ::before／::after 加文字。
 * 另輸出短名稱的版面量測（各節點 getClientRects），供 base／head 比對：
 *   R13_CARD_LAYOUT_DUMP=<檔案> 時寫出 JSON。日期字串會隨執行時刻變長變短，量測前把它換成固定字串。
 * 真 App＋原生橋接＋Chromium。範例模型真建立；補資料紀錄用 reconstructionEdit 真動作；
 * 多列核對範圍直接放進目前專案附件（App 目前只會產生單列範圍，同 r13_summary_long_name_browser.cjs）。
 *
 * GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ node tests/diagnostics/r13_library_card_layout_browser.cjs
 * 選用 GEOMETRY_CHROME 指定 Chromium 執行檔。
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('playwright');
const APP_URL = process.env.GEOMETRY_TEST_URL;
if (!APP_URL) throw Error('GEOMETRY_TEST_URL is required');
if (!['127.0.0.1', 'localhost', '[::1]'].includes(new URL(APP_URL).hostname)) throw Error('A dedicated loopback service is required');
const LONG_MODEL = 'M'.repeat(100);          // #smModelName 的 maxlength
const FIXED_DATE = '2026/1/1 上午10:00:00 · 來源範例';

async function ready(page) {
  await page.waitForFunction(() => typeof connection !== 'undefined' && connection.phase === 'ready' && !ReferenceWorkspace.busy && !oc.busy, null, {timeout: 60000});
}
async function createExampleModel(page, name) {
  assert.equal(await page.evaluate(() => ReferenceWorkspace.getSpaceModels().length), 0);
  await page.evaluate(() => { void SpaceModelWorkspace.openExample(); });
  await page.waitForFunction(() => { const s = SpaceModelWorkspace.snapshot(); return s.resultSummary != null && !s.stale; }, null, {timeout: 60000});
  if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
  if (name != null) await page.locator('#smModelName').fill(name);
  await page.locator('#smConfirmFaces').check();
  await page.locator('#smCreate').click();
  await page.waitForFunction(() => !!SpaceModelWorkspace.snapshot().createdId, null, {timeout: 60000});
  return page.evaluate(() => SpaceModelWorkspace.snapshot().createdId);
}
// 與 r13_summary_long_name_browser.cjs 同一情境：房間高度供值列＋矛盾 RC 柱＋本次不納入的 RC 柱。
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
async function openLibrary(page, modelId, withSummary) {
  await page.evaluate(() => SpaceModelWorkspace.openLibrary());
  await page.waitForFunction(([id, withSummary]) => {
    const n = document.querySelector(`[data-sm-reconstruction-model="${id}"]`); return n && n.hidden === !withSummary;
  }, [modelId, withSummary]);
}
// 卡片量測：名稱、日期／來源、核對摘要的位置與兩層容器的捲動寬度。
const measureCard = (page, modelId) => page.evaluate(id => {
  const summary = document.querySelector(`[data-sm-reconstruction-model="${id}"]`), card = summary.closest('.sm-model-card');
  const panel = card.closest('.sm-library-panel'), title = card.querySelector('h3');
  const date = [...card.querySelectorAll('small')].find(node => !node.hasAttribute('data-sm-reconstruction-model'));
  const rects = node => [...node.getClientRects()].map(r => ({top: r.top, bottom: r.bottom, left: r.left, right: r.right}));
  const pseudo = node => ['::before', '::after'].map(p => getComputedStyle(node, p).content).filter(c => c && c !== 'none' && c !== 'normal');
  return {title: title.textContent, titleScroll: title.scrollWidth, titleClient: title.clientWidth, titleRight: Math.round(title.getBoundingClientRect().right),
    cardScroll: card.scrollWidth, cardClient: card.clientWidth, cardRight: Math.round(card.getBoundingClientRect().right),
    panelScroll: panel.scrollWidth, panelClient: panel.clientWidth,
    dateRects: rects(date), summaryRects: rects(summary), pseudo: [...pseudo(date), ...pseudo(summary)]};
}, modelId);
// 短名稱版面傾印：模型庫卡片與設定欄相關節點的 getClientRects（四捨五入到 0.01 px）。
const dumpLayout = (page, scope) => page.evaluate(([scope, fixedDate]) => {
  const root = document.querySelector(scope), out = [];
  for (const small of root.querySelectorAll('.sm-model-card small:not([data-sm-reconstruction-model])')) small.textContent = fixedDate;
  const nodes = root.querySelectorAll('.sm-model-card, .sm-model-card *, #smPreviewTitle, #smSourceSummary, #smSourceSummary *, #smReconstructionSummary');
  for (const node of nodes) {
    const tag = node.id ? '#' + node.id : node.tagName.toLowerCase() + (node.className && typeof node.className === 'string' ? '.' + node.className.split(' ')[0] : '')
      + (node.hasAttribute('data-sm-reconstruction-model') ? '[summary]' : '');
    out.push({node: tag, display: getComputedStyle(node).display, text: node.children.length ? undefined : node.textContent,
      rects: [...node.getClientRects()].map(r => [r.left, r.top, r.width, r.height].map(v => Math.round(v * 100) / 100))});
  }
  return out;
}, [scope, FIXED_DATE]);
function cardFailures(width, label, m, failures) {
  const overflow = Math.max(m.cardScroll - m.cardClient, m.panelScroll - m.panelClient, m.titleRight - m.cardRight, 0);
  console.log(`${width} ${label}: overflow ${overflow}px ${JSON.stringify({...m, title: m.title.length + ' chars', dateRects: undefined, summaryRects: undefined})}`);
  if (overflow > 0) failures.push(`R13_CARD_MODEL_NAME_NO_HORIZONTAL_OVERFLOW ${width} ${label} ${overflow}px`);
  // 不截斷：名稱節點本身也不得把多出的字藏在 clientWidth 之外（例如 ellipsis）。
  if (m.titleScroll > m.titleClient) failures.push(`R13_CARD_MODEL_NAME_NOT_CLIPPED ${width} ${label} ${m.titleScroll - m.titleClient}px`);
}
function separationFailures(width, label, m, failures) {
  const dateBottom = Math.max(...m.dateRects.map(r => r.bottom)), summaryTop = Math.min(...m.summaryRects.map(r => r.top));
  console.log(`${width} ${label}: date bottom ${dateBottom.toFixed(2)} summary top ${summaryTop.toFixed(2)} summary left ${m.summaryRects[0].left.toFixed(2)} date left ${m.dateRects[0].left.toFixed(2)}`);
  // 摘要要另起一行：第一個行框不得與日期／來源的最後一個行框重疊，且從行首（與日期同一左緣）開始。
  if (summaryTop < dateBottom - 0.5) failures.push(`R13_CARD_SUMMARY_OWN_LINE ${width} ${label} overlap ${(dateBottom - summaryTop).toFixed(2)}px`);
  if (Math.abs(m.summaryRects[0].left - m.dateRects[0].left) > 0.5) failures.push(`R13_CARD_SUMMARY_LINE_START ${width} ${label} ${(m.summaryRects[0].left - m.dateRects[0].left).toFixed(2)}px`);
  if (m.pseudo.length) failures.push(`R13_CARD_NO_ADDED_TEXT ${width} ${label} ${JSON.stringify(m.pseudo)}`);
}

(async () => {
  const browser = await chromium.launch(process.env.GEOMETRY_CHROME ? {executablePath: process.env.GEOMETRY_CHROME} : {});
  const failures = [], errors = [], dump = {};
  try {
    for (const [width, height] of [[1400, 900], [390, 844]]) {
      // 短名稱：預設模型名稱（範例名＋「空間」），紀錄名稱「柱甲」「柱乙」。
      {
        const context = await browser.newContext({viewport: {width, height}});
        const page = await context.newPage();
        page.on('pageerror', error => errors.push(width + ' short ' + error.message));
        await page.goto(APP_URL); await ready(page);
        const modelId = await createExampleModel(page, null);
        await openLibrary(page, modelId, false);
        dump[`${width} short no-summary`] = await dumpLayout(page, '.sm-library-panel');
        await injectReview(page, modelId, {clash: '柱甲', omitted: '柱乙'});
        await page.locator(`[data-sm-open-model="${modelId}"]`).click();
        await page.waitForFunction(() => !document.querySelector('#smReconstructionSummary').hidden);
        if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
        dump[`${width} short setup`] = await dumpLayout(page, '#smMain');
        await openLibrary(page, modelId, true);
        const m = await measureCard(page, modelId);
        cardFailures(width, 'short card', m, failures);
        separationFailures(width, 'short card', m, failures);
        dump[`${width} short summary`] = await dumpLayout(page, '.sm-library-panel');
        await context.close();
      }
      // 長名稱：100 個 M 的模型名稱。
      {
        const context = await browser.newContext({viewport: {width, height}});
        const page = await context.newPage();
        page.on('pageerror', error => errors.push(width + ' long ' + error.message));
        await page.goto(APP_URL); await ready(page);
        const modelId = await createExampleModel(page, LONG_MODEL);
        await openLibrary(page, modelId, false);
        const before = await measureCard(page, modelId);
        if (before.title !== LONG_MODEL) failures.push(`R13_CARD_MODEL_NAME_FULL_TEXT ${width} ${JSON.stringify(before.title)}`);
        cardFailures(width, 'long name, no summary', before, failures);
        await injectReview(page, modelId, {clash: '柱甲', omitted: '柱乙'});
        await openLibrary(page, modelId, true);
        const after = await measureCard(page, modelId);
        cardFailures(width, 'long name, summary', after, failures);
        separationFailures(width, 'long name, summary', after, failures);
        await context.close();
      }
    }
    if (process.env.R13_CARD_LAYOUT_DUMP) fs.writeFileSync(process.env.R13_CARD_LAYOUT_DUMP, JSON.stringify(dump, null, 1));
    if (errors.length) failures.push('page errors: ' + errors.join(' | '));
    assert.deepEqual(failures, [], 'R13_CARD_LAYOUT');
    console.log('R13_CARD_LAYOUT_RESULT pass');
  } catch (error) {
    console.error(error.message); console.log('R13_CARD_LAYOUT_RESULT fail'); process.exitCode = 1;
  } finally { await browser.close(); }
})();
