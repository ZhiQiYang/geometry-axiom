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
 * 每個寬度的斷言（detail 內含 rect、client／offset 尺寸、Tab 停點）：
 *   USER_NAME_TOPBAR_FULL_TEXT            textContent 與 title 都是完整名稱。
 *   USER_NAME_TOPBAR_NO_PAGE_OVERFLOW     頁面不出現水平捲動，名稱盒不超出包含塊左右、不超出頂列上下。
 *   USER_NAME_TOPBAR_NO_NEIGHBOR_OVERLAP  名稱畫到的範圍不蓋到保存狀態與任何頂列控制項。
 *   USER_NAME_TOPBAR_CONTROL_RECTS        頂列每個控制項與保存狀態的 rect 與對照組相同（長名稱也不得推擠控制項）。
 * short 字族（預設名稱、短名稱）再加：
 *   USER_NAME_TOPBAR_SHORT_RECTS          頂列「所有」元素（含名稱自己）的 rect 與對照組逐一相同。
 *   USER_NAME_TOPBAR_SHORT_NOT_SCROLLER   名稱盒不是有溢出的捲動盒，也沒有被捲軸佔寬（NAME_LAYOUT_SHOW_SCROLLBARS=1 才量得到佔寬）。
 *   USER_NAME_TOPBAR_SHORT_TAB_SEQUENCE   從頁首連按 Tab 走完一輪，序列與對照組相同，而且不停在名稱上（只在 TAB_WIDTHS 量）。
 */
'use strict';

const SWEEP = [1400, 1101, 1100, 1024, 900, 768, 767, 740, 720, 700, 681, 680, 600, 561, 560, 480, 390];
const TAB_WIDTHS = new Set([1400, 1100, 768, 720, 700, 681, 680, 561, 560, 390]);
const MAX_TAB_STOPS = 120;
const NAME = '#projectBar [data-project-name]';
const LEGACY_STYLE = 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-height:none;width:auto';
// 名稱不得蓋到、也不得推擠的頂列元素。surfaces 的 project.topbar 也用同一份。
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

const differing = (a, b) => a.length !== b.length ? [`count ${a.length} != ${b.length}`] :
  a.map((row, i) => row === b[i] ? null : `${row}  （單行樣式：${b[i]}）`).filter(Boolean);

async function sweep(h, which, expected, widths) {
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
      legacyRect: legacy.rect, cw: state.clientWidth, ow: state.offsetWidth, ch: state.clientHeight, sh: state.scrollHeight,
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

async function runFixtures(h) {
  const {page, viewport} = h;
  const widths = viewport.width === 1400 ? SWEEP : [viewport.width];
  try {
    if (h.family === 'short') await sweep(h, 'default', await page.locator(NAME).textContent(), widths);
    await page.setViewportSize(viewport); await settled(page);
    const name = h.name(200, 'utf16', {short: '版面專案'});
    await rename(h, name);
    await sweep(h, h.family === 'short' ? 'short' : 'max200', name + '.gcanvas', widths);
  } finally {
    await page.setViewportSize(viewport);
  }
}

module.exports = {id: 'topbar', runFixtures, TOPBAR_NEIGHBORS, SWEEP, LEGACY_STYLE};
