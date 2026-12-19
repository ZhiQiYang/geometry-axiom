/* UI-550 頂列專案名的逐寬守門。由 user_name_layout_browser.cjs 載入（NAME_LAYOUT_FIXTURES），不自己開 Chrome。
 *
 * 為什麼另外一支：名稱測具只量 1400 與 390 兩寬。頂列在 681～767 px 之間最擠，≤680 px 換成單行槽，
 * 這兩段的回歸（換行改變欄寬分配、單行槽變成捲動盒）在兩寬之外，所以這裡把寬度掃過一遍。
 *
 * 1400 的 context 逐寬掃 SWEEP；390 的 context 只量 390（真正以 390 載入）。
 * 名稱一律走真「檔案 → 專案名稱」改名；short 字族另外先量還沒改名的預設名稱。
 *
 * 對照組「單行樣式」：同一頁把名稱換成 UI-550 之前的單行省略樣式（LEGACY_STYLE，inline），其餘 CSS 不動。
 * 短名稱在每個寬度都必須跟對照組一模一樣，等於「換行規則不改變短名稱的頂列」。
 *
 * 對照組「整疊」：同一頁把每張樣式表換成 git 物件 STACK_BASELINE（整疊分支 claude/stack-1796909507 的 87842a961，
 * UI-550 其餘顯示面修正之前）裡的同名檔，逐寬量完再換回。單行樣式對照只蓋掉名稱自己的幾個屬性，
 * media 規則裡的數值（例如 561～680 px 的 max-width）改了它看不到；整疊對照量的是那份 CSS 實際排出來的 rect。
 * 取不到那個 commit（淺層 clone、物件不在本機）時記成「未查證」（測具 exit 2），不當成通過；
 * 先 `git fetch origin 87842a9619066504046dad5f89f035a035881f1a` 再跑。
 *
 * 不在 CI：integration-tests.yml 的 diagnostics 工作只跑 r13 兩支，沒有任何 user_name_layout 腳本；這一支要手動跑。動到頂列、project-ui.css 或 app.css 的名稱規則之後，
 * 對專用的本機服務（python geometry-web/serve.py <port>；沒有同目錄 web_bridge.exe 的環境要設 GEOMETRY_BRIDGE_EXECUTABLE）隱藏捲軸、顯示捲軸各跑一輪（常駐捲軸的回歸只有後者抓得到）：
 *   GEOMETRY_TEST_URL=http://127.0.0.1:<port>/ NAME_LAYOUT_FIXTURES=tests/diagnostics/user_name_layout_topbar.cjs \
 *     NAME_LAYOUT_MODULES=topbar node tests/diagnostics/user_name_layout_browser.cjs
 *   同一行前面加 NAME_LAYOUT_SHOW_SCROLLBARS=1 再跑一次。
 *
 * 每個寬度的斷言（detail 內含 rect、client／offset 尺寸、Tab 停點）：
 *   USER_NAME_TOPBAR_FULL_TEXT            textContent 與 title 都是完整名稱。
 *   USER_NAME_TOPBAR_NO_PAGE_OVERFLOW     頁面不出現水平捲動，名稱盒不超出包含塊左右、不超出頂列上下。
 *   USER_NAME_TOPBAR_NO_NEIGHBOR_OVERLAP  名稱畫到的範圍不蓋到保存狀態與任何頂列控制項。
 *   USER_NAME_TOPBAR_CONTROL_RECTS        頂列每個控制項與保存狀態的 rect 與對照組相同（長名稱也不得推擠控制項）。
 *   USER_NAME_TOPBAR_STACK_CONTROL_RECTS  同上，對照組換成整疊。
 *   USER_NAME_TOPBAR_STACK_RECTS          頂列「所有」元素（含名稱自己）的 rect 與整疊逐一相同：short 字族每個寬度；
 *                                         長名稱只在 ≤680 px（組合版面的單行省略與整疊相同；≥681 px 是刻意改成換行）。
 * short 字族（預設名稱、短名稱）再加：
 *   USER_NAME_TOPBAR_SHORT_RECTS          頂列「所有」元素（含名稱自己）的 rect 與對照組逐一相同。
 *   USER_NAME_TOPBAR_SHORT_NOT_SCROLLER   名稱盒不是有溢出的捲動盒，也沒有被捲軸佔寬（NAME_LAYOUT_SHOW_SCROLLBARS=1 才量得到佔寬）。
 *   USER_NAME_TOPBAR_SHORT_TAB_SEQUENCE   從頁首連按 Tab 走完一輪，序列與對照組相同，而且不停在名稱上（只在 TAB_WIDTHS 量）。
 *
 * 空內容專案的全文取得路徑（EMPTY_WIDTHS；改名之後量，夾具沒有建任何內容）。≤680 px 組合版面的頂列名稱是單行省略，
 * 觸控沒有 hover 看不到 title，所以把實際拿得到全文的路徑釘住：
 *   USER_NAME_TOPBAR_EMPTY_PROJECT_STATE          前提：專案沒有來源群組／空間模型／面投影／工程草稿。
 *   USER_NAME_TOPBAR_EMPTY_PROJECT_TITLE          頂列名稱的 textContent 與 title 是全文。
 *   USER_NAME_TOPBAR_EMPTY_PROJECT_RENAME_DEFAULT 「檔案 → 專案名稱」跳出的改名框預設值是全文；取消後名稱不變。
 *                                                 夾具是可編輯的分頁；唯讀分頁不開改名框，那一條在 geometry-web/ux_refinement_test.js。
 *   USER_NAME_TOPBAR_EMPTY_PROJECT_MENU_NAME_PIN  現況釘，不是規格：這種專案的檔案選單名稱列（#projectName）是空的
 *                                                 （reference-workspace.js 的 sync() 只在有上述四種內容時才填）。
 *                                                 日後選單改成一律顯示名稱，這一格要改成「是全文」，
 *                                                 BACKLOG 的 UI-550、需求帳與 project-ui.css 的註解一起更新。
 */
'use strict';

const {execFileSync} = require('node:child_process');
const path = require('node:path');

const SWEEP = [1400, 1101, 1100, 1024, 900, 768, 767, 740, 720, 700, 681, 680, 600, 561, 560, 480, 390];
const TAB_WIDTHS = new Set([1400, 1100, 768, 720, 700, 681, 680, 561, 560, 390]);
const MAX_TAB_STOPS = 120;
const NAME = '#projectBar [data-project-name]';
const LEGACY_STYLE = 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-height:none;width:auto';
// 名稱不得蓋到、也不得推擠的頂列元素。surfaces 的 project.topbar 也用同一份。
// 整疊對照：claude/stack-1796909507 的 head，UI-550 其餘顯示面修正的起點。
const STACK_BASELINE = '87842a9619066504046dad5f89f035a035881f1a';
const STACK_PARAM = 'ui550-stack-baseline';
// 長名稱在這個寬度以下（組合版面）與整疊一樣是單行省略，所有 rect 都要相同。
const STACK_ALL_RECTS_MAX_WIDTH = 680;
const EMPTY_WIDTHS = [680, 560, 390];
const REPO = path.resolve(__dirname, '../..');
const TOPBAR_NEIGHBORS = ['.topbar button', '.topbar select', '.topbar input', '.topbar a[href]', '#projectBar .main-project-status'];

async function settled(page) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
}

// legacy=true 時只在這次量測期間套用對照樣式，量完還原。
function topbarState(page, legacy) {
  return page.evaluate(({selector, neighbors, legacyStyle}) => {
    const name = document.querySelector(selector), saved = name.getAttribute('style');
    if (legacyStyle) name.setAttribute('style', (saved ? saved + ';' : '') + legacyStyle);
    const round = v => Math.round(v * 100) / 100;
    const box = n => { const r = n.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(round); };
    const shown = n => {
      for (let p = n; p; p = p.parentElement) {
        const s = getComputedStyle(p);
        if (p.hidden || s.display === 'none' || s.visibility === 'hidden' || s.visibility === 'collapse') return false;
      }
      return n.getClientRects().length > 0;
    };
    const label = n => n.id ? '#' + n.id : n.tagName.toLowerCase() + (typeof n.className === 'string' && n.className.trim() ? '.' + n.className.trim().split(/\s+/).join('.') : '');
    const s = getComputedStyle(name), scroll = v => v === 'auto' || v === 'scroll', px = v => parseFloat(v) || 0;
    const all = [...document.querySelectorAll('.topbar, .topbar *')].filter(shown);
    const controls = [...new Set(neighbors.flatMap(q => [...document.querySelectorAll(q)]))].filter(n => n !== name && !n.contains(name) && shown(n));
    // 左右以名稱的包含塊為界：一般是 #projectBar；≤560 px 名稱改成絕對定位，包含塊是它的 offsetParent。
    const nr = name.getBoundingClientRect(), bar = (s.position === 'absolute' ? name.offsetParent : document.querySelector('#projectBar')).getBoundingClientRect(),
      top = document.querySelector('.topbar').getBoundingClientRect();
    let paint = {left: nr.left, right: nr.right, top: nr.top, bottom: nr.bottom};
    if (s.overflowX === 'visible' || s.overflowY === 'visible') {
      const range = document.createRange(); range.selectNodeContents(name);
      for (const r of range.getClientRects()) paint = {left: Math.min(paint.left, r.left), right: Math.max(paint.right, r.right),
        top: Math.min(paint.top, r.top), bottom: Math.max(paint.bottom, r.bottom)};
    }
    const overlaps = [];
    for (const other of controls) {
      const r = other.getBoundingClientRect();
      const width = Math.min(paint.right, r.right) - Math.max(paint.left, r.left), height = Math.min(paint.bottom, r.bottom) - Math.max(paint.top, r.top);
      if (width > 0.5 && height > 0.5) overlaps.push({node: label(other), rect: box(other), overlap: [round(width), round(height)]});
    }
    const state = {
      text: name.textContent, title: name.getAttribute('title'), rect: box(name),
      offsetWidth: name.offsetWidth, clientWidth: name.clientWidth, scrollWidth: name.scrollWidth,
      offsetHeight: name.offsetHeight, clientHeight: name.clientHeight, scrollHeight: name.scrollHeight,
      style: [s.position, s.overflowX, s.overflowY, s.whiteSpace, s.textOverflow, s.maxHeight].join('|'),
      overflowingScroller: (scroll(s.overflowY) && name.scrollHeight > name.clientHeight) || (scroll(s.overflowX) && name.scrollWidth > name.clientWidth),
      scrollbar: [name.offsetWidth - name.clientWidth - px(s.borderLeftWidth) - px(s.borderRightWidth),
        name.offsetHeight - name.clientHeight - px(s.borderTopWidth) - px(s.borderBottomWidth)],
      outside: {left: round(Math.max(0, bar.left - nr.left)), right: round(Math.max(0, nr.right - bar.right)),
        top: round(Math.max(0, top.top - nr.top)), bottom: round(Math.max(0, nr.bottom - top.bottom))},
      pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      overlaps, rects: all.map(n => label(n) + ' ' + box(n).join(' ')), controls: controls.map(n => label(n) + ' ' + box(n).join(' '))
    };
    if (legacyStyle) { if (saved === null) name.removeAttribute('style'); else name.setAttribute('style', saved); }
    return state;
  }, {selector: NAME, neighbors: TOPBAR_NEIGHBORS, legacyStyle: legacy ? LEGACY_STYLE : null});
}

function setLegacy(page, on) {
  return page.evaluate(({selector, on, legacyStyle}) => {
    const name = document.querySelector(selector);
    if (on) name.setAttribute('style', legacyStyle); else name.removeAttribute('style');
  }, {selector: NAME, on, legacyStyle: LEGACY_STYLE});
}

function stackAvailable() {
  try { execFileSync('git', ['-C', REPO, 'cat-file', '-e', STACK_BASELINE + '^{commit}'], {stdio: 'ignore'}); return true; } catch { return false; }
}
// 整疊那個 commit 裡 geometry-web 底下的同名檔；那時還沒有這個檔就回 null（當成空樣式表）。
const stackFiles = new Map();
function stackFile(asset) {
  if (!stackFiles.has(asset)) {
    let body = null;
    try {
      body = execFileSync('git', ['-C', REPO, 'show', `${STACK_BASELINE}:geometry-web/${asset}`],
        {encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'ignore']});
    } catch { /* 整疊沒有這個檔 */ }
    stackFiles.set(asset, body);
  }
  return stackFiles.get(asset);
}
// 每張 <link rel=stylesheet> 的網址加上（或拿掉）STACK_PARAM，等全部載完。帶這個參數的請求由下面的 route 回整疊版本；
// 路徑不變，所以樣式表的順序與相對網址都跟原本一樣。回傳換完之後的樣式表網址。
const stackRouted = new WeakSet();
async function useStackCss(page, on) {
  if (!stackRouted.has(page)) {
    stackRouted.add(page);
    await page.route(url => url.searchParams.has(STACK_PARAM) && url.pathname.endsWith('.css'), async route => {
      const body = stackFile(decodeURIComponent(new URL(route.request().url()).pathname).replace(/^\/+/, ''));
      await route.fulfill({status: 200, contentType: 'text/css; charset=utf-8', body: body ?? ''});
    });
  }
  return page.evaluate(async ({param, on}) => {
    const links = [...document.querySelectorAll('link[rel~="stylesheet"]')];
    await Promise.all(links.map(link => new Promise((resolve, reject) => {
      const url = new URL(link.href);
      if (on) url.searchParams.set(param, '1'); else url.searchParams.delete(param);
      if (url.href === link.href) { resolve(); return; }
      link.addEventListener('load', resolve, {once: true});
      link.addEventListener('error', () => reject(Error('TOPBAR_STACK_CSS_LOAD ' + url.href)), {once: true});
      link.href = url.href;
    })));
    return links.map(link => link.href);
  }, {param: STACK_PARAM, on});
}
// 整疊 CSS 下逐寬量頂列。量完一定換回現行 CSS，並確認每張樣式表的網址都回到原樣。
async function stackStates(h, which, widths) {
  const {page, viewport} = h, states = new Map();
  const before = await page.evaluate(() => [...document.querySelectorAll('link[rel~="stylesheet"]')].map(link => link.href));
  let swapped = [], restored = [];
  try {
    swapped = await useStackCss(page, true);
    for (const width of widths) {
      await page.setViewportSize({width, height: viewport.height});
      await settled(page);
      states.set(width, await topbarState(page, false));
    }
  } finally {
    restored = await useStackCss(page, false);
    await settled(page);
  }
  const missing = swapped.map(href => decodeURIComponent(new URL(href).pathname).replace(/^\/+/, '')).filter(asset => stackFile(asset) === null);
  h.check(`USER_NAME_FIXTURE_TOPBAR_STACK_CSS_SWAPPED/${which}`, swapped.length > 0 && swapped.length === before.length &&
    swapped.every(href => new URL(href).searchParams.has(STACK_PARAM)) && missing.length < swapped.length, {before, swapped, missing});
  h.check(`USER_NAME_FIXTURE_TOPBAR_STACK_CSS_RESTORED/${which}`, JSON.stringify(restored) === JSON.stringify(before), {before, restored});
  h.info(`topbar/stack-baseline/${which}`, {commit: STACK_BASELINE, sheets: swapped.length, missing});
  return states;
}

// 連按 Tab 走完一整輪（回到第一站為止）。blur 不會重設瀏覽器的循序焦點起點，所以起點不固定：
// 把這一輪轉成從「body（離開頁面那一站）之後」開始，兩次量測才能逐站比較。同名元素以文件順序編號。
async function tabStops(page) {
  await page.evaluate(() => { document.activeElement?.blur?.(); });
  const stops = [];
  for (let i = 0; i < MAX_TAB_STOPS; i++) {
    await page.keyboard.press('Tab');
    const stop = await page.evaluate(selector => {
      const a = document.activeElement;
      if (!a || a === document.body) return 'body';
      const label = n => n.id ? '#' + n.id : n.tagName.toLowerCase() +
        (typeof n.className === 'string' && n.className.trim() ? '.' + n.className.trim().split(/\s+/).join('.') : '');
      const own = label(a), same = a.id ? [a] : [...document.querySelectorAll(a.tagName)].filter(n => label(n) === own);
      return (a.matches(selector) ? 'NAME:' : '') + own + (same.length > 1 ? '[' + same.indexOf(a) + ']' : '');
    }, NAME);
    if (stops.length && stop === stops[0]) break;
    stops.push(stop);
  }
  await page.evaluate(() => { document.activeElement?.blur?.(); });
  const start = stops.indexOf('body') + 1;
  return [...stops.slice(start), ...stops.slice(0, start)];
}

const differing = (a, b, control = '單行樣式') => a.length !== b.length ? [`count ${a.length} != ${b.length}（${control}）`] :
  a.map((row, i) => row === b[i] ? null : `${row}  （${control}：${b[i]}）`).filter(Boolean);

async function sweep(h, which, expected, widths, stack) {
  const {page, viewport} = h, short = h.family === 'short';
  for (const width of widths) {
    await page.setViewportSize({width, height: viewport.height});
    await settled(page);
    const state = await topbarState(page, false), legacy = await topbarState(page, true);
    const id = `${width}/${which}`;
    const detail = {width, which, utf16: state.text.length, rect: state.rect, legacyRect: legacy.rect,
      offsetWidth: state.offsetWidth, clientWidth: state.clientWidth, scrollWidth: state.scrollWidth,
      offsetHeight: state.offsetHeight, clientHeight: state.clientHeight, scrollHeight: state.scrollHeight,
      style: state.style, scrollbar: state.scrollbar, outside: state.outside, pageOverflow: state.pageOverflow,
      overlaps: state.overlaps, rectCount: state.rects.length, controlCount: state.controls.length};
    const results = {};
    results.FULL_TEXT = state.text === expected && state.title === expected;
    results.NO_PAGE_OVERFLOW = state.pageOverflow <= 0 && Object.values(state.outside).every(v => v <= 0.5);
    results.NO_NEIGHBOR_OVERLAP = state.controls.length > 0 && state.overlaps.length === 0;
    detail.changedControls = differing(state.controls, legacy.controls);
    results.CONTROL_RECTS = detail.changedControls.length === 0;
    const base = stack?.get(width);
    if (base) {
      detail.stackRect = base.rect;
      detail.stackChangedControls = differing(state.controls, base.controls, '整疊');
      results.STACK_CONTROL_RECTS = base.controls.length > 0 && detail.stackChangedControls.length === 0;
      if (short || width <= STACK_ALL_RECTS_MAX_WIDTH) {
        detail.stackChangedRects = differing(state.rects, base.rects, '整疊');
        results.STACK_RECTS = detail.stackChangedRects.length === 0;
      }
    }
    if (short) {
      detail.changedRects = differing(state.rects, legacy.rects);
      results.SHORT_RECTS = detail.changedRects.length === 0;
      results.SHORT_NOT_SCROLLER = !state.overflowingScroller && Math.max(...state.scrollbar) < 2;
      if (TAB_WIDTHS.has(width)) {
        const tabs = await tabStops(page);
        await setLegacy(page, true);
        let legacyTabs; try { legacyTabs = await tabStops(page); } finally { await setLegacy(page, false); }
        detail.tabStops = tabs; detail.legacyTabStops = legacyTabs;
        detail.nameStops = tabs.map((stop, i) => stop.startsWith('NAME:') ? i + 1 : 0).filter(Boolean);
        results.SHORT_TAB_SEQUENCE = tabs.length > 1 && detail.nameStops.length === 0 && JSON.stringify(tabs) === JSON.stringify(legacyTabs);
      }
    }
    for (const [key, pass] of Object.entries(results)) h.check(`USER_NAME_TOPBAR_${key}/${id}`, pass, detail);
    const failed = Object.entries(results).filter(([, pass]) => !pass).map(([key]) => key);
    console.log(`USER_NAME_TOPBAR ${failed.length ? 'FAIL' : 'PASS'} ${h.family}/${id} ` + JSON.stringify({failed, rect: state.rect,
      legacyRect: legacy.rect, stackRect: base?.rect, stackChangedRects: detail.stackChangedRects?.length,
      stackChangedControls: detail.stackChangedControls?.length, cw: state.clientWidth, ow: state.offsetWidth, ch: state.clientHeight, sh: state.scrollHeight,
      changedRects: detail.changedRects?.length, changedControls: detail.changedControls.length, overlaps: state.overlaps.length,
      tabStops: detail.tabStops?.length, nameStops: detail.nameStops}));
    h.info('topbar/' + id, detail);
  }
}

async function rename(h, name) {
  const {page} = h;
  await page.locator('#fileMenuBtn').click();
  const answered = new Promise(resolve => page.once('dialog', async d => { await d.accept(name); resolve(); }));
  await page.locator('#btnProjectName').click(); await answered;
  await page.waitForFunction(name => ReferenceWorkspace.context().name === name, name, {timeout: 30000});
  await page.evaluate(() => closeMenus());
  await page.waitForFunction(({selector, name}) => document.querySelector(selector).textContent === name + '.gcanvas', {selector: NAME, name}, {timeout: 30000});
}

// 空內容專案：頂列是省略號時，全文實際拿得到的路徑。改名框只讀預設值就取消，不改名。
async function emptyProject(h, which, name, widths) {
  const {page, viewport} = h, expected = name + '.gcanvas';
  for (const width of widths.filter(width => EMPTY_WIDTHS.includes(width))) {
    await page.setViewportSize({width, height: viewport.height});
    await settled(page);
    const content = await page.evaluate(() => {
      const c = ReferenceWorkspace.context();
      return {groups: c.groups.size, models: c.models.length, faceProjections: c.faceProjections.size, engineeringDrafts: c.engineeringDrafts?.length || 0};
    });
    await page.locator('#fileMenuBtn').click();
    const seen = await page.evaluate(selector => {
      const top = document.querySelector(selector), label = document.querySelector('#projectName'), s = getComputedStyle(top);
      return {text: top.textContent, title: top.getAttribute('title'), clientWidth: top.clientWidth, scrollWidth: top.scrollWidth,
        clientHeight: top.clientHeight, scrollHeight: top.scrollHeight, style: [s.whiteSpace, s.textOverflow, s.overflowX, s.overflowY].join('|'),
        menuName: label.textContent, menuItem: document.querySelector('#btnProjectName').textContent,
        menuItemShown: document.querySelector('#btnProjectName').getClientRects().length > 0};
    }, NAME);
    let timer;
    const asked = Promise.race([
      new Promise(resolve => page.once('dialog', async d => {
        const prompt = {type: d.type(), message: d.message(), defaultValue: d.defaultValue()};
        await d.dismiss(); resolve(prompt);
      })),
      new Promise((_, reject) => { timer = setTimeout(() => reject(Error('USER_NAME_TOPBAR_EMPTY_PROJECT_NO_RENAME_PROMPT')), 30000); })]);
    let prompt;
    try { await page.locator('#btnProjectName').click(); prompt = await asked; } finally { clearTimeout(timer); }
    await page.evaluate(() => closeMenus());
    const after = await page.evaluate(() => ReferenceWorkspace.context().name);
    const id = `${width}/${which}`;
    const detail = {width, which, utf16: name.length, content, prompt: {...prompt, defaultUtf16: prompt.defaultValue.length}, nameAfterCancel: after,
      topbar: {utf16: seen.text.length, titleUtf16: seen.title?.length ?? null, clientWidth: seen.clientWidth, scrollWidth: seen.scrollWidth,
        clientHeight: seen.clientHeight, scrollHeight: seen.scrollHeight, style: seen.style,
        clipped: seen.scrollWidth > seen.clientWidth || seen.scrollHeight > seen.clientHeight},
      menu: {name: seen.menuName, nameUtf16: seen.menuName.length, item: seen.menuItem, itemShown: seen.menuItemShown}};
    const results = {
      STATE: Object.values(content).every(count => count === 0),
      TITLE: seen.text === expected && seen.title === expected,
      RENAME_DEFAULT: seen.menuItemShown && prompt.type === 'prompt' && prompt.defaultValue === name && after === name,
      // 現況釘（見檔頭）：選單改成一律顯示名稱時，這裡改成 seen.menuName === name。
      MENU_NAME_PIN: seen.menuName === ''
    };
    for (const [key, pass] of Object.entries(results)) h.check(`USER_NAME_TOPBAR_EMPTY_PROJECT_${key}/${id}`, pass, detail);
    const failed = Object.entries(results).filter(([, pass]) => !pass).map(([key]) => key);
    console.log(`USER_NAME_TOPBAR_EMPTY ${failed.length ? 'FAIL' : 'PASS'} ${h.family}/${id} ` + JSON.stringify({failed, content,
      promptDefaultUtf16: prompt.defaultValue.length, titleUtf16: detail.topbar.titleUtf16, topbarClipped: detail.topbar.clipped,
      topbarClient: [seen.clientWidth, seen.clientHeight], topbarScroll: [seen.scrollWidth, seen.scrollHeight], menuNameUtf16: seen.menuName.length}));
    h.info('topbar/empty-project/' + id, detail);
  }
}

async function runFixtures(h) {
  const {page, viewport} = h;
  const widths = viewport.width === 1400 ? SWEEP : [viewport.width];
  const stack = stackAvailable();
  if (!stack) h.note('topbar/stack-baseline', 'TOPBAR_STACK_BASELINE_UNAVAILABLE',
    {commit: STACK_BASELINE, repo: REPO, fix: 'git fetch origin ' + STACK_BASELINE});
  try {
    if (h.family === 'short')
      await sweep(h, 'default', await page.locator(NAME).textContent(), widths, stack ? await stackStates(h, 'default', widths) : null);
    await page.setViewportSize(viewport); await settled(page);
    const name = h.name(200, 'utf16', {short: '版面專案'}), which = h.family === 'short' ? 'short' : 'max200';
    await rename(h, name);
    await sweep(h, which, name + '.gcanvas', widths, stack ? await stackStates(h, which, widths) : null);
    await emptyProject(h, which, name, widths);
  } finally {
    await page.setViewportSize(viewport);
  }
}

module.exports = {id: 'topbar', runFixtures, TOPBAR_NEIGHBORS, SWEEP, LEGACY_STYLE, STACK_BASELINE, EMPTY_WIDTHS};
