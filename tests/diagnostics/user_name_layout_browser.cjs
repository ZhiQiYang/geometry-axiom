/* 使用者命名文字：真 App／原生橋接／Chromium 的水平溢出診斷。
 * 基底為 972a9675deef2a8eda12f9626878e45646cfd606，保留先前卡片與摘要修正。
 * 兩種 viewport、short / ASCII / CJK / emoji，各模組各自使用全新 context。
 * 空間模型由真 UI 建立；200 UTF-16 名稱經真 .gcanvas pack / import 驗證。
 * 多列重建核對附件的 fixture 與 r13_summary_long_name_browser.cjs 相同：
 * 紀錄走 reconstructionEdit，App 尚不產生的多列 review scope 明示注入附件。
 *
 * GEOMETRY_TEST_URL=http://127.0.0.1:18856/ node tests/diagnostics/user_name_layout_browser.cjs
 * LAYOUT_OUT_JSON=/path/raw.json       每個量測、短名 rect、失敗與未查證項目。
 * 所有 Range rect 都在瀏覽器內檢查；最多保留前後各128個樣本，另存全量count/extrema。
 * 報告中超過4096 UTF-16的字串以SHA256/長度/前後樣本記錄；斷言仍比較完整原字串。
 * BASE_SHORT_JSON=/path/base.json     讀前一份 raw.json 的 short，自動逐點 deepEqual。
 * NAME_LAYOUT_FIXTURES=/a.cjs,/b.cjs   模組匯出 function 或 {id,run}/{runFixtures}。
 * NAME_LAYOUT_CSS_DIR=/path/css       以資料夾中同 basename 的 CSS 回應替換，供具名撤回。
 * NAME_LAYOUT_CSS=/path/app.css       只替換 app.css；不能與 CSS_DIR 同時使用。
 * NAME_LAYOUT_MODULES=space,reference 只供分段診斷；raw 記錄 selected/omitted，不代表全域通過。
 * NAME_LAYOUT_FAMILIES=short,ascii    同上；完整模式不設此旗標。
 * NAME_LAYOUT_SHOW_SCROLLBARS=1        顯示傳統捲軸再跑一輪。Playwright 預設帶 --hide-scrollbars，捲動盒的捲軸佔寬
 *                                      （offsetWidth－clientWidth－邊框）只有在這個模式才量得到；完整驗證兩種模式都要跑。
 * NAME_LAYOUT_FIXTURE_TIMEOUT_MS=900000 單一 module×viewport×family 的總時限（預設 15 分鐘）；逾時記為夾具失敗。
 * Exit 0：所有選定量測通過且無未查證項；1：斷言或 fixture 失敗；2：仍有未查證項；3：瀏覽器環境受阻。
 * fixture 使用公開 API／附件注入處均留存說明；本檔不是純 UI L4 驗收宣告。
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {chromium} = require('playwright');

const VIEWPORTS = [{width: 1400, height: 900}, {width: 390, height: 844}];
const FAMILIES = ['short', 'ascii', 'cjk', 'emoji'];
const FIXED_DATE = '2026/1/1 上午10:00:00 · 來源範例';
// 單一 module×viewport×family 的總時限；只供夾具卡住時收尾，不是放寬任何既有等待。
const FIXTURE_TIMEOUT_MS = Number(process.env.NAME_LAYOUT_FIXTURE_TIMEOUT_MS) || 900000;
const SHOW_SCROLLBARS = process.env.NAME_LAYOUT_SHOW_SCROLLBARS === '1';
const sha = value => crypto.createHash('sha256').update(value).digest('hex');
const list = value => (value || '').split(',').map(s => s.trim()).filter(Boolean);
const statistics = value => ({utf8: Buffer.byteLength(value, 'utf8'), utf16: value.length, codepoints: [...value].length});
// Reporting compression only. Assertions always compare the complete in-memory strings.
const namedTextKeys=new Set(['expected','actual','text','value','selected','option','options','name','fullName','displayed','title','caption']);
const compactName=value=>typeof value==='string'&&value.length>4096?
  {reportTextEvidence:true,sha256:sha(value),...statistics(value),prefix:value.slice(0,128),suffix:value.slice(-128)}:value;
const reportReplacer=(key,value)=>namedTextKeys.has(key)?(Array.isArray(value)?value.map(compactName):compactName(value)):value;

function makeName(family, limit, unit = 'utf16', options = {}) {
  if (!['utf8', 'utf16', 'codepoints'].includes(unit) || !Number.isSafeInteger(limit) || limit < 1)
    throw Error('NAME_FIXTURE_LIMIT: provide a positive finite limit and utf8/utf16/codepoints unit');
  if (typeof options === 'string') options = {token: options};
  if (family === 'short') return options.short || '短名稱';
  const token = options.token || {ascii: 'M', cjk: '漢', emoji: '😀'}[family];
  if (!token) throw Error('NAME_FIXTURE_FAMILY: ' + family);
  const width = statistics(token)[unit], value = token.repeat(Math.floor(limit / width));
  if (!value || statistics(value)[unit] > limit || statistics(value + token)[unit] <= limit)
    throw Error('NAME_FIXTURE_BOUNDARY: did not reach the longest repetition admitted by this field');
  return value;
}

async function ready(page) {
  await page.waitForFunction(() => typeof connection !== 'undefined' && connection.phase === 'ready' &&
    !ReferenceWorkspace.busy && !oc.busy, null, {timeout: 60000});
}
async function settled(page) {
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
}

// All text nodes are measured, rather than treating an inline element's clientWidth=0 as a pass.
async function measure(page, selector, options = {}) {
  await settled(page);
  return page.evaluate(({selector, owners, neighbors}) => {
    const node = document.querySelector(selector);
    if (!node) return {selector, missing: true};
    const rect = r => ({left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height});
    const identity = n => n.id ? '#' + n.id : n.tagName.toLowerCase() +
      (typeof n.className === 'string' && n.className.trim() ? '.' + n.className.trim().split(/\s+/).join('.') : '');
    const visible = n => {
      for (let p = n; p; p = p.parentElement) {
        const s = getComputedStyle(p);
        if (p.hidden || s.display === 'none' || s.visibility === 'hidden' || s.visibility === 'collapse') return false;
      }
      return n.getClientRects().length > 0;
    };
    const styles = n => {
      const s = getComputedStyle(n);
      return {display:s.display, whiteSpace:s.whiteSpace, overflowWrap:s.overflowWrap, wordBreak:s.wordBreak,
        overflowX:s.overflowX, overflowY:s.overflowY, textOverflow:s.textOverflow,
        lineClamp:s.webkitLineClamp || s.lineClamp || 'none', maxHeight:s.maxHeight,
        pseudo:['::before','::after'].map(p => getComputedStyle(n,p).content).filter(v => v && v !== 'none' && v !== 'normal')};
    };
    const box = n => {
      const r = n.getBoundingClientRect(), s = styles(n), allRects=[...n.getClientRects()];
      const cs = getComputedStyle(n), px = v => parseFloat(v) || 0, isInline = s.display === 'inline' || s.display === 'contents';
      const sampledRects=allRects.length<=256?allRects:[...allRects.slice(0,128),...allRects.slice(-128)];
      return {node:identity(n), tag:n.tagName.toLowerCase(), rect:rect(r), rects:sampledRects.map(rect),clientRectCount:allRects.length,
        clientWidth:n.clientWidth, scrollWidth:n.scrollWidth, clientHeight:n.clientHeight, scrollHeight:n.scrollHeight,
        offsetWidth:n.offsetWidth, offsetHeight:n.offsetHeight,
        // 捲軸佔掉的寬／高：顯示傳統捲軸時 >0；覆蓋式捲軸或 --hide-scrollbars 時為 0。inline 盒沒有 client 尺寸，不計。
        scrollbar:isInline ? null : {inline:n.offsetWidth-n.clientWidth-px(cs.borderLeftWidth)-px(cs.borderRightWidth),
          block:n.offsetHeight-n.clientHeight-px(cs.borderTopWidth)-px(cs.borderBottomWidth)},
        scrollLeft:n.scrollLeft, scrollTop:n.scrollTop, styles:s,
        inline:s.display === 'inline' || s.display === 'contents',
        clientBox:{left:r.left+n.clientLeft, right:r.left+n.clientLeft+n.clientWidth,
          top:r.top+n.clientTop, bottom:r.top+n.clientTop+n.clientHeight}};
    };
    const text = [], walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      if (!t.data || !visible(t.parentElement)) continue;
      const range = document.createRange(); range.selectNodeContents(t);
      text.push({text:t.data, owner:identity(t.parentElement), rects:[...range.getClientRects()].filter(r => r.width || r.height).map(rect)});
    }
    const ancestors = [], seen = new Set();
    // CSS 包含塊鏈：絕對定位盒只被它的包含塊（offsetParent）以上的祖先包住；頂層（popover、modal dialog）
    // 與 fixed 盒脫離所有 DOM 祖先。中間的 DOM 祖先不裁切也不承載這段文字，只記錄、不判溢出。
    // 例：#projectInfoPanel（popover）在 #projectBar 裡、#fileMenuPop（absolute）在 #fileMenu 裡。
    let skipTo = null, escaped = false;
    for (let p = node; p; p = p.parentElement) {
      seen.add(p); const entry = box(p);
      if (escaped || (skipTo && p !== skipTo)) entry.notContainingBlock = true;
      if (p === skipTo) skipTo = null;
      ancestors.push(entry);
      const s = getComputedStyle(p);
      if (p.matches(':popover-open, dialog:modal') || s.position === 'fixed') escaped = true;
      else if (s.position === 'absolute' && !skipTo) skipTo = p.offsetParent;
    }
    for (const owner of owners) {
      const p = node.closest(owner) || document.querySelector(owner);
      if (p && !seen.has(p)) { seen.add(p); ancestors.push({...box(p), explicitOwner:owner}); }
      else if (!p) ancestors.push({missingOwner:owner});
    }
    // A 4 MiB legal case title may have hundreds of thousands of line boxes.
    // Verify every box here; return bounded samples and exhaustive per-owner counts/extrema.
    const allRanges=[];
    for(let ti=0;ti<text.length;ti++)for(let ri=0;ri<text[ti].rects.length;ri++)
      allRanges.push({textNode:ti,owner:text[ti].owner,rectIndex:ri,rect:text[ti].rects[ri]});
    for(const a of ancestors){
      if(a.missingOwner)continue;
      const check={rectCount:allRanges.length,leftOutsideCount:0,rightOutsideCount:0,
        topOutsideCount:0,bottomOutsideCount:0,maxLeftOverflow:0,maxRightOverflow:0,
        minLeft:null,maxRight:null,minTop:null,maxBottom:null};
      for(const {rect:r} of allRanges){
        check.minLeft=check.minLeft===null?r.left:Math.min(check.minLeft,r.left);
        check.maxRight=check.maxRight===null?r.right:Math.max(check.maxRight,r.right);
        check.minTop=check.minTop===null?r.top:Math.min(check.minTop,r.top);
        check.maxBottom=check.maxBottom===null?r.bottom:Math.max(check.maxBottom,r.bottom);
        const left=Math.max(0,a.clientBox.left-r.left),right=Math.max(0,r.right-a.clientBox.right);
        check.maxLeftOverflow=Math.max(check.maxLeftOverflow,left);check.maxRightOverflow=Math.max(check.maxRightOverflow,right);
        if(left>0.5)check.leftOutsideCount++;if(right>0.5)check.rightOutsideCount++;
        if(r.top<a.clientBox.top-0.5)check.topOutsideCount++;if(r.bottom>a.clientBox.bottom+0.5)check.bottomOutsideCount++;
      }
      a.rangeCheck=check;
    }
    const samples=allRanges.length<=256?allRanges:[...allRanges.slice(0,128),...allRanges.slice(-128)];
    // 相鄰元素：名稱實際畫到的範圍不得蓋到它們。兩軸都裁切（或可捲動）時範圍就是盒本身；否則把畫出盒外的文字也算進去。
    let paintBox=null, neighborCount=0; const neighborOverlaps=[];
    if(neighbors.length){
      const nr=node.getBoundingClientRect(), ns=getComputedStyle(node);
      paintBox={left:nr.left,right:nr.right,top:nr.top,bottom:nr.bottom};
      if(ns.overflowX==='visible' || ns.overflowY==='visible')for(const {rect:r} of allRanges)
        paintBox={left:Math.min(paintBox.left,r.left),right:Math.max(paintBox.right,r.right),top:Math.min(paintBox.top,r.top),bottom:Math.max(paintBox.bottom,r.bottom)};
      for(const other of new Set(neighbors.flatMap(q=>[...document.querySelectorAll(q)]))){
        if(other===node || other.contains(node) || node.contains(other) || !visible(other))continue;
        neighborCount++;
        const r=other.getBoundingClientRect();
        const width=Math.min(paintBox.right,r.right)-Math.max(paintBox.left,r.left),height=Math.min(paintBox.bottom,r.bottom)-Math.max(paintBox.top,r.top);
        if(width>0.5 && height>0.5)neighborOverlaps.push({node:identity(other),rect:rect(r),overlap:{width,height}});
      }
    }
    return {selector, visible:visible(node), text:node.textContent, value:'value' in node ? node.value : null,
      title:node.getAttribute('title'), paintBox, neighborCount, neighborOverlaps,
      ...box(node), textNodes:text.map(t=>({owner:t.owner,utf16:t.text.length,rectCount:t.rects.length})),
      rangeRectCount:allRanges.length,rangeSamplePolicy:'Every rect checked; at most first 128 and last 128 returned',
      textRanges:samples, ancestors,
      viewport:{width:innerWidth,height:innerHeight}, document:{scrollWidth:document.documentElement.scrollWidth,
        clientWidth:document.documentElement.clientWidth}, activeElement:document.activeElement?.id || null};
  }, {selector, owners:options.owners || [], neighbors:options.neighbors || []});
}

function measurementFailures(m, spec) {
  const bad = [], add = (assertion, detail) => bad.push({assertion, detail});
  if (m.missing) { add('USER_NAME_ELEMENT_PRESENT', spec.selector); return bad; }
  if (!m.visible) { add('USER_NAME_VISIBLE', spec.selector); return bad; }
  const expected = Array.isArray(spec.expected) ? spec.expected : [spec.expected];
  if (expected.some(value => typeof value !== 'string' || !value))
    throw Error('NAME_EXPECTATION_REQUIRED: runCase needs the complete expected name');
  for (const value of expected) {
    const matches = spec.match === 'includes' || Array.isArray(spec.expected) ? m.text.includes(value) : m.text === value;
    if (!matches) add('USER_NAME_PRESENT_UNCHANGED', {expected:value, actual:m.text});
  }
  if (!m.rangeRectCount) add('USER_NAME_TEXT_PAINTED', 'No visible text range');
  const userScroll = value => /^(auto|scroll)$/.test(value), clips = value => /^(hidden|clip)$/.test(value);
  const overflowingScroller = (userScroll(m.styles.overflowY) && m.scrollHeight > m.clientHeight) ||
    (userScroll(m.styles.overflowX) && m.scrollWidth > m.clientWidth);
  // 捲軸佔寬以 2px 為界：offset／client 尺寸是整數，邊框可以是小數，1px 以內是進位誤差。
  const gutter = m.scrollbar ? Math.max(m.scrollbar.inline, m.scrollbar.block) : 0;
  const scrollDetail = {node:m.node, overflowX:m.styles.overflowX, overflowY:m.styles.overflowY, clientWidth:m.clientWidth,
    offsetWidth:m.offsetWidth, scrollWidth:m.scrollWidth, clientHeight:m.clientHeight, offsetHeight:m.offsetHeight,
    scrollHeight:m.scrollHeight, scrollbar:m.scrollbar};
  if (spec.neighbors && !m.neighborCount) add('USER_NAME_NEIGHBORS_PRESENT', spec.neighbors);
  for (const overlap of m.neighborOverlaps || []) add('USER_NAME_NO_NEIGHBOR_OVERLAP', {...overlap, paintBox:m.paintBox});
  if (spec.summarySlot) {
    // 單行摘要槽（例：≤680 px 的頂列專案名）：槽只有一行高，連預設名稱都放不下，所以不要求全文在原位顯示。
    // 改驗：不是捲動盒（不多 Tab 停點、捲軸不吃槽寬）、畫出的文字不出槽、截短時有省略號、全文在 title、
    // 盒本身在各包含塊之內且不撐寬它們。全文的換行顯示由呼叫端另外量（頂列是「檔案」選單的專案名稱）。
    const complete = expected.length === 1 ? expected[0] : null;
    if (m.title !== complete) add('USER_NAME_SUMMARY_TITLE_FULL', {expected:complete, actual:m.title});
    if (!clips(m.styles.overflowX) || !clips(m.styles.overflowY) || gutter >= 2) add('USER_NAME_SUMMARY_NOT_SCROLLER', scrollDetail);
    const lines = new Set(m.textRanges.map(range => Math.round(range.rect.top))).size;
    if (lines !== 1) add('USER_NAME_SUMMARY_SINGLE_LINE', {lines, whiteSpace:m.styles.whiteSpace});
    if (m.scrollWidth > m.clientWidth && m.styles.textOverflow !== 'ellipsis')
      add('USER_NAME_SUMMARY_TRUNCATION_MARKED', {textOverflow:m.styles.textOverflow, scrollWidth:m.scrollWidth, clientWidth:m.clientWidth});
    for (const a of m.ancestors.slice(1)) {
      if (a.missingOwner) { add('USER_NAME_OWNER_PRESENT', a.missingOwner); continue; }
      if (a.notContainingBlock || a.inline || !(a.clientWidth > 0)) continue;
      if (a.scrollWidth > a.clientWidth) add('USER_NAME_NO_HORIZONTAL_OVERFLOW',
        {node:a.node, scrollWidth:a.scrollWidth, clientWidth:a.clientWidth, overflow:a.scrollWidth-a.clientWidth});
      const leftOverflow = Math.max(0, a.clientBox.left - m.rect.left), rightOverflow = Math.max(0, m.rect.right - a.clientBox.right);
      if (leftOverflow > 0.5 || rightOverflow > 0.5) add('USER_NAME_SUMMARY_BOX_INSIDE_OWNER', {node:a.node, leftOverflow, rightOverflow, clientBox:a.clientBox});
    }
    return bad;
  }
  // 短名稱本身不需要捲動：只顯示名稱的盒在 short 字族不得是有溢出的捲動盒，也不得被捲軸佔寬。
  // （match:'includes' 的盒另有其他內容，例如結果 JSON，本來就可能捲動，不在此列。）
  if (spec.family === 'short' && spec.match !== 'includes' && !Array.isArray(spec.expected) && (overflowingScroller || gutter >= 2))
    add('USER_NAME_SHORT_NOT_SCROLLER', scrollDetail);
  let insideVerticalScroller = false;
  for (const a of m.ancestors) {
    if (a.missingOwner) { add('USER_NAME_OWNER_PRESENT', a.missingOwner); continue; }
    if (a.notContainingBlock) continue;
    if (!a.inline && a.clientWidth > 0) {
      if (a.scrollWidth > a.clientWidth) add('USER_NAME_NO_HORIZONTAL_OVERFLOW',
        {node:a.node, scrollWidth:a.scrollWidth, clientWidth:a.clientWidth, overflow:a.scrollWidth-a.clientWidth});
      if(a.rangeCheck.leftOutsideCount || a.rangeCheck.rightOutsideCount)add('USER_NAME_RANGE_INSIDE_OWNER',
        {node:a.node,leftOverflow:a.rangeCheck.maxLeftOverflow,rightOverflow:a.rangeCheck.maxRightOverflow,
          clientBox:a.clientBox,allRangeCheck:a.rangeCheck});
    }
    if (/^(auto|scroll)$/.test(a.styles.overflowY) && a.scrollHeight > a.clientHeight) insideVerticalScroller = true;
    if (!insideVerticalScroller && /^(hidden|clip)$/.test(a.styles.overflowY) && a.clientHeight > 0) {
      if(a.rangeCheck.topOutsideCount || a.rangeCheck.bottomOutsideCount)
        add('USER_NAME_NOT_VERTICALLY_CLIPPED', {node:a.node, allRangeCheck:a.rangeCheck, clientBox:a.clientBox});
    }
    if (a.styles.lineClamp && !['none','0'].includes(a.styles.lineClamp))
      add('USER_NAME_NOT_LINE_CLAMPED', {node:a.node,lineClamp:a.styles.lineClamp});
  }
  // Some existing controls have disclosure arrows. Preserve those in short-layout
  // comparisons; only owners with an explicit no-generated-text contract forbid all pseudo content.
  if (spec.noPseudoText && m.styles.pseudo.length) add('USER_NAME_NO_PSEUDO_TEXT', m.styles.pseudo);
  return bad;
}

async function shortSnapshot(page, selectors) {
  await settled(page);
  return page.evaluate(selectors => {
    const nodes = [...new Set(selectors.flatMap(s => [...document.querySelectorAll(s)]))];
    const round = n => Math.round(n*100)/100;
    const rects = n => [...n.getClientRects()].map(r => [r.left,r.top,r.width,r.height].map(round));
    return nodes.map((node,index) => {
      const ranges = [], walker = document.createTreeWalker(node,NodeFilter.SHOW_TEXT);
      for (let t = walker.nextNode(); t; t = walker.nextNode()) {
        const range = document.createRange(); range.selectNodeContents(t);
        ranges.push({text:t.data,rects:rects(range)});
      }
      return {index, node:node.id ? '#'+node.id : node.tagName.toLowerCase()+
        (typeof node.className === 'string' ? '.'+node.className.trim().split(/\s+/).join('.') : ''),
        display:getComputedStyle(node).display, hidden:node.hidden, text:node.textContent,
        pseudo:['::before','::after'].map(p=>getComputedStyle(node,p).content),
        rects:rects(node), ranges};
    });
  }, Array.isArray(selectors) ? selectors : [selectors]);
}

function harness(page, viewport, family, moduleId, output) {
  const prefix = `${moduleId}/${viewport.width}x${viewport.height}/${family}`;
  return {
    page, viewport, family, moduleId, nameStats:statistics,
    name:(limit,unit,options) => makeName(family,limit,unit,options),
    ready:() => ready(page), measure:(selector,options) => measure(page,selector,options),
    async runCase(spec) {
      if (!spec.label || !spec.selector) throw Error('NAME_CASE_ID_REQUIRED');
      const key = `${prefix}/${spec.label}`;
      if (output.measurements.some(item => item.key === key)) throw Error('NAME_CASE_DUPLICATE: '+key);
      const m = await measure(page,spec.selector,{owners:spec.owners || [],neighbors:spec.neighbors || []});
      const failures = measurementFailures(m,{...spec,family,noPseudoText:spec.noPseudoText ?? moduleId==='space'});
      const row = {key, module:moduleId, viewport, family, label:spec.label, selector:spec.selector,
        expected:spec.expected, expectedStats:(Array.isArray(spec.expected)?spec.expected:[spec.expected]).map(statistics),
        match:spec.match || (Array.isArray(spec.expected)?'includes':'equal'),
        ...(spec.summarySlot?{summarySlot:true}:{}), ...(spec.neighbors?{neighbors:spec.neighbors}:{}), measurement:m, failures};
      output.measurements.push(row);
      for (const failure of failures) output.failures.push({key,...failure});
      const overflows = failures.flatMap(f => [f.detail?.overflow || 0,f.detail?.leftOverflow || 0,f.detail?.rightOverflow || 0]);
      console.log(`USER_NAME_CASE ${failures.length?'FAIL':'PASS'} ${key} `+
        JSON.stringify({failures:failures.length,maxOverflow:Math.max(0,...overflows),scrollWidth:m.scrollWidth,clientWidth:m.clientWidth}));
      return row;
    },
    async captureShort(label,selectors) {
      if (family !== 'short') return;
      const key = `${prefix}/${label}`;
      if (Object.hasOwn(output.short,key)) throw Error('NAME_SHORT_DUPLICATE: '+key);
      const snapshot = await shortSnapshot(page,selectors);
      if (!snapshot.length) throw Error('NAME_SHORT_EMPTY: '+key);
      output.short[key] = snapshot;
    },
    note(label,reason,detail = null) {
      const row = {key:`${prefix}/${label}`,module:moduleId,viewport,family,label,reason,detail,status:'未查證／未完成全名換行驗證'};
      output.limitations.push(row); console.log('USER_NAME_UNVERIFIED '+JSON.stringify(row,reportReplacer));
    },
    info(label,detail) {
      output.fixtureNotes.push({key:`${prefix}/${label}`,module:moduleId,viewport,family,label,detail});
    },
    check(label,condition,detail = null) {
      if (condition !== true) {
        const row={key:`${prefix}/${label}`,assertion:label,detail};output.failures.push(row);
        if(label.startsWith('USER_NAME_FIXTURE_'))output.fixtureErrors.push(row);
      }
    }
  };
}

async function createExampleModel(page,name) {
  assert.equal(await page.evaluate(() => ReferenceWorkspace.getSpaceModels().length),0);
  await page.evaluate(() => { void SpaceModelWorkspace.openExample(); });
  await page.waitForFunction(() => { const s=SpaceModelWorkspace.snapshot(); return s.resultSummary != null && !s.stale; },null,{timeout:60000});
  if (await page.locator('#smTabSetup').isVisible()) await page.locator('#smTabSetup').click();
  assert.equal(await page.locator('#smModelName').getAttribute('maxlength'),'100');
  await page.locator('#smModelName').fill(name);
  assert.equal(await page.locator('#smModelName').inputValue(),name,'NAME_UI_MAXIMUM_ACCEPTED');
  await page.locator('#smConfirmFaces').check(); await page.locator('#smCreate').click();
  await page.waitForFunction(() => !!SpaceModelWorkspace.snapshot().createdId,null,{timeout:60000});
  const result=await page.evaluate(() => {const id=SpaceModelWorkspace.snapshot().createdId;return ReferenceWorkspace.getSpaceModels().find(m=>m.id===id);});
  assert.equal(result.name,name,'NAME_UI_PERSISTED_EXACTLY'); return result.id;
}

async function injectReview(page,modelId,names) {
  await page.evaluate(async ({modelId,names}) => {
    const R=GeometryReconstructionData,token=()=>ReferenceWorkspace.getProjectState().contextToken;
    const edit=action=>ReferenceWorkspace.reconstructionEdit(action,token());
    const fill=(id,raw)=>{
      edit({type:'edit',id,fields:Object.fromEntries(Object.entries(raw).map(([key,text])=>[key,{raw:String(text),unit:'mm',basis:{kind:['bottom','top'].includes(key)?'world-z':'distance',note:''}}]))});
      for(const field of Object.keys(raw))edit({type:'confirm',id,field});
    };
    edit({type:'create',kind:'room-height',name:'客廳'});fill('rd-1',{bottom:0,height:2531});
    edit({type:'create',kind:'rc-column',name:names.clash});fill('rd-2',{bottom:0,height:2531,top:9999});
    edit({type:'create',kind:'rc-column',name:names.omitted});
    const value=ReferenceWorkspace.readFeatureAttachment(R.KIND);
    if(value.records.find(r=>r.id==='rd-2').name!==names.clash || value.records.find(r=>r.id==='rd-3').name!==names.omitted)
      throw Error('NAME_RECONSTRUCTION_PERSISTED_EXACTLY');
    const model={id:modelId,source:{},input:{mode:'plan',base_scene:'',settings:{bottom:0,height:2531,wall_thickness:null}},result:{}};
    const review=await R.makeReview(value,'rd-1',model),rc=value.records.find(r=>r.id==='rd-2'),skipped=value.records.find(r=>r.id==='rd-3');
    review.scope.push({recordId:rc.id,revision:rc.revision,snapshot:structuredClone(rc),uses:[],checks:[],
      omitted:[['x'],['y'],['width'],['depth'],['bottom',1],['top',1],['height',1]].map(([field,clash])=>clash?{field,reason:'needs-review',detail:'contradiction'}:{field,reason:'missing-value',detail:'empty'}),
      missing:false,disposition:'adopted'});
    review.scope.push({recordId:skipped.id,revision:skipped.revision,reason:'not-selected',missing:false,disposition:'omitted'});
    review.completeness='defined-subset';value.reviews.push(review);
    ReferenceWorkspace.context().featureAttachments.find(item=>item.kind===R.KIND).value=value;
  },{modelId,names});
}

async function library(page,id,summary) {
  await page.evaluate(() => SpaceModelWorkspace.openLibrary());
  await page.waitForFunction(({id,summary}) => {
    const n=document.querySelector(`[data-sm-reconstruction-model="${id}"]`);return n && n.hidden===!summary;
  },{id,summary});
  // Test-only deterministic timestamp, matching the preceding card diagnostic.
  await page.locator('.sm-model-card small:not([data-sm-reconstruction-model])').evaluateAll((nodes,date) => {
    for(const n of nodes)n.textContent=date;
  },FIXED_DATE);
}

async function modelSurfaces(h,id,name,stage,names) {
  const {page}=h,card=`.sm-model-card:has([data-sm-open-model="${id}"])`;
  await library(page,id,false);
  await h.runCase({label:stage+' library title',selector:card+' h3',expected:name,owners:['.sm-model-card','.sm-library-panel']});
  await h.captureShort(stage+' library no-summary',[card,card+' *']);
  await injectReview(page,id,names);
  await page.locator(`[data-sm-open-model="${id}"]`).click();
  await page.waitForFunction(() => !document.querySelector('#smReconstructionSummary').hidden);
  await h.runCase({label:stage+' preview title',selector:'#smPreviewTitle',expected:name});
  await h.captureShort(stage+' preview',['#smPreviewTitle','#smPreviewTitle *','#smPreviewTitle + *']);
  if(await page.locator('#smTabSetup').isVisible())await page.locator('#smTabSetup').click();
  await h.runCase({label:stage+' source summary',selector:'#smSourceSummary strong',expected:name,owners:['.sm-source-summary','.sm-setup-scroll']});
  await h.runCase({label:stage+' reconstruction summary',selector:'#smReconstructionSummary',expected:[names.clash,names.omitted],owners:['.sm-setup-scroll']});
  await h.captureShort(stage+' setup',['#smSourceSummary','#smSourceSummary *','#smReconstructionSummary','#smStatus','.sm-footer-actions','.sm-footer-actions *']);
  await library(page,id,true);
  await h.runCase({label:stage+' library title with-summary',selector:card+' h3',expected:name,owners:['.sm-model-card','.sm-library-panel']});
  await h.runCase({label:stage+' library reconstruction summary',selector:`[data-sm-reconstruction-model="${id}"]`,expected:[names.clash,names.omitted],owners:['.sm-model-card','.sm-library-panel']});
  const separation=await page.evaluate(id=>{
    const summary=document.querySelector(`[data-sm-reconstruction-model="${id}"]`),card=summary.closest('.sm-model-card');
    const date=[...card.querySelectorAll('small')].find(n=>!n.hasAttribute('data-sm-reconstruction-model'));
    const sr=[...summary.getClientRects()],dr=[...date.getClientRects()];
    return {summaryTop:Math.min(...sr.map(r=>r.top)),dateBottom:Math.max(...dr.map(r=>r.bottom)),summaryLeft:sr[0].left,dateLeft:dr[0].left};
  },id);
  h.check('USER_NAME_PREVIOUS_SUMMARY_OWN_LINE',separation.summaryTop>=separation.dateBottom-0.5,separation);
  h.check('USER_NAME_PREVIOUS_SUMMARY_LINE_START',Math.abs(separation.summaryLeft-separation.dateLeft)<=0.5,separation);
  await h.captureShort(stage+' library summary',[card,card+' *']);
}

async function spaceFixtures(h) {
  const {page}=h,uiName=h.name(100,'utf16',{short:'客廳空間'}),importName=h.name(200,'utf16',{short:'樓上空間'});
  const names={clash:h.name(96,'utf8',{short:'柱甲',token:{ascii:'A',cjk:'甲',emoji:'😀'}[h.family]}),
    omitted:h.name(96,'utf8',{short:'柱乙',token:{ascii:'B',cjk:'乙',emoji:'🧱'}[h.family]})};
  const id=await createExampleModel(page,uiName);
  await h.runCase({label:'ui100 creation status',selector:'#smStatus',expected:uiName,match:'includes',owners:['.sm-setup-footer']});
  await h.captureShort('ui100 creation footer',['#smStatus','.sm-setup-footer','.sm-setup-footer *']);
  // Save the real model before adding the synthetic multi-row review fixture.
  await page.evaluate(async()=>{window.__nameLayoutPristineBytes=await ReferenceWorkspace.exportBytes();});
  await modelSurfaces(h,id,uiName,'ui100',names);
  await page.evaluate(()=>SpaceModelWorkspace.close());
  const imported=await page.evaluate(async name=>{
    const opened=await GeometryProject.unpack(window.__nameLayoutPristineBytes,fflate);
    if(opened.manifest.models.length!==1)throw Error('NAME_IMPORT_MODEL_COUNT');
    opened.manifest.models[0].name=name;
    GeometryProject.validateSpaceModel(opened.manifest.models[0]);
    const bytes=await GeometryProject.pack(opened.scene,opened.manifest,opened.sources,fflate);
    await ReferenceWorkspace.importBytes(bytes,'name-layout.gcanvas');
    const model=ReferenceWorkspace.getSpaceModels()[0];
    return {id:model.id,name:model.name};
  },importName);
  assert.equal(imported.name,importName,'NAME_IMPORT_200_PERSISTED_EXACTLY');await h.ready();
  // A loaded 200-unit name is also displayed in the real update-success status.
  await library(page,imported.id,false);
  await page.locator(`[data-sm-edit-height="${imported.id}"]`).click();
  if(await page.locator('#smTabSetup').isVisible())await page.locator('#smTabSetup').click();
  await page.locator('#smEditHeight').fill('3001');await page.locator('#smPreview').click();
  await page.waitForFunction(()=>{const s=SpaceModelWorkspace.snapshot();return s.resultSummary && !s.stale;},null,{timeout:60000});
  await page.locator('#smConfirmFaces').check();await page.locator('#smCreate').click();
  await page.waitForFunction(()=>SpaceModelWorkspace.snapshot().phase==='created',null,{timeout:60000});
  await h.runCase({label:'import200 update status',selector:'#smStatus',expected:importName,match:'includes',owners:['.sm-setup-footer']});
  await h.captureShort('import200 update footer',['#smStatus','.sm-setup-footer','.sm-setup-footer *']);
  await modelSurfaces(h,imported.id,importName,'import200',names);
}

function selectedValues(envName,all) {
  const requested=list(process.env[envName]);
  if(!requested.length)return all;
  if(new Set(requested).size!==requested.length || requested.some(value=>!all.includes(value)))
    throw Error(envName+' must contain unique known values: '+all.join(','));
  return requested;
}
function loadModules() {
  const modules=[{id:'space',run:spaceFixtures}];
  for(const filename of list(process.env.NAME_LAYOUT_FIXTURES)){
    const resolved=path.resolve(filename),m=require(resolved),run=typeof m==='function'?m:m.runFixtures || m.run;
    if(typeof run!=='function')throw Error('NAME_FIXTURE_EXPORT: '+filename);
    modules.push({id:m.id || path.basename(filename,'.cjs'),run,path:resolved,sha256:sha(fs.readFileSync(resolved))});
  }
  if(new Set(modules.map(m=>m.id)).size!==modules.length)throw Error('NAME_FIXTURE_DUPLICATE_MODULE');
  return modules;
}
function writeOutput(output) {
  if(!process.env.LAYOUT_OUT_JSON)return;
  const filename=path.resolve(process.env.LAYOUT_OUT_JSON);
  fs.mkdirSync(path.dirname(filename),{recursive:true});
  fs.writeFileSync(filename,JSON.stringify(output,reportReplacer,2)+'\n');
}

async function main() {
  const url=process.env.GEOMETRY_TEST_URL;
  if(!url)throw Error('GEOMETRY_TEST_URL is required; no browser or reset started');
  const parsed=new URL(url);
  if(parsed.protocol!=='http:' || !['127.0.0.1','localhost','[::1]'].includes(parsed.hostname))
    throw Error('A dedicated loopback HTTP service is required');
  if(process.env.NAME_LAYOUT_CSS && process.env.NAME_LAYOUT_CSS_DIR)throw Error('Choose CSS or CSS_DIR, not both');
  const modules=loadModules(),selected=selectedValues('NAME_LAYOUT_MODULES',modules.map(m=>m.id));
  const families=selectedValues('NAME_LAYOUT_FAMILIES',FAMILIES),css=new Map();
  if(process.env.NAME_LAYOUT_CSS_DIR){
    const dir=path.resolve(process.env.NAME_LAYOUT_CSS_DIR);
    for(const file of fs.readdirSync(dir).filter(file=>file.endsWith('.css'))){
      const filename=path.join(dir,file),body=fs.readFileSync(filename,'utf8');css.set(file,{filename,body,sha256:sha(body)});
    }
    if(!css.size)throw Error('NAME_LAYOUT_CSS_DIR has no CSS files');
  }else if(process.env.NAME_LAYOUT_CSS){
    const filename=path.resolve(process.env.NAME_LAYOUT_CSS),body=fs.readFileSync(filename,'utf8');css.set('app.css',{filename,body,sha256:sha(body)});
  }
  const output={schema:'geometry-user-name-layout/1',baseHead:'972a9675deef2a8eda12f9626878e45646cfd606',url,
    startedAt:new Date().toISOString(),sourceSha256:sha(fs.readFileSync(__filename)),
    scope:{selectedModules:selected,omittedModules:modules.filter(m=>!selected.includes(m.id)).map(m=>m.id),
      selectedFamilies:families,omittedFamilies:FAMILIES.filter(f=>!families.includes(f)),viewports:VIEWPORTS,
      scrollbars:SHOW_SCROLLBARS?'visible':'hidden'},
    fixtures:modules.map(({id,path,sha256})=>({id,path,sha256})),
    cssReplacements:[...css].map(([asset,{filename,sha256}])=>({asset,filename,sha256})),cssRequests:[],
    measurements:[],short:{},failures:[],limitations:[],fixtureNotes:[],fixtureErrors:[],pageErrors:[]};
  const args=list(process.env.NAME_LAYOUT_CHROME_ARGS);
  let browser;
  try{
    browser=await chromium.launch({...(process.env.GEOMETRY_CHROME?{executablePath:process.env.GEOMETRY_CHROME}:{}),...(args.length?{args}:{}),
      ...(SHOW_SCROLLBARS?{ignoreDefaultArgs:['--hide-scrollbars']}:{})});
  }catch(error){
    output.result='blocked';output.completedAt=new Date().toISOString();
    output.blocker={phase:'browser-launch',message:error.message,stack:error.stack};
    output.totals={measurements:0,passed:0,failed:0,assertionFailures:0,limitations:0,fixtureErrors:0,shortSnapshots:0};
    writeOutput(output);
    console.error('USER_NAME_LAYOUT_ENVIRONMENT_BLOCKED');
    console.error(error.stack || error.message);
    console.log('USER_NAME_LAYOUT_TOTALS '+JSON.stringify(output.totals));
    console.log('USER_NAME_LAYOUT_RESULT blocked');process.exitCode=3;return;
  }
  try{
    output.browserVersion=browser.version();
    for(const viewport of VIEWPORTS)for(const family of families)for(const module of modules.filter(m=>selected.includes(m.id))){
      const key=`${module.id}/${viewport.width}x${viewport.height}/${family}`;
      const context=await browser.newContext({viewport}),page=await context.newPage();
      page.on('pageerror',error=>output.pageErrors.push({key,message:error.message}));
      if(css.size)await page.route(/\.css(?:\?.*)?$/,async route=>{
        const requestURL=route.request().url(),asset=path.basename(new URL(requestURL).pathname),replacement=css.get(asset);
        if(!replacement)return route.continue();
        const response=await route.fetch();
        output.cssRequests.push({key,url:requestURL,asset,sha256:replacement.sha256});
        await route.fulfill({response,body:replacement.body,contentType:'text/css; charset=utf-8'});
      });
      try{
        console.log('USER_NAME_FIXTURE_BEGIN '+key);
        await page.goto(url);await ready(page);
        // page.evaluate 沒有時限；夾具卡住時整輪會停在這裡。逾時記為夾具失敗，關掉 context 後繼續下一格。
        let timer;
        try{
          await Promise.race([module.run(harness(page,viewport,family,module.id,output)),
            new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('USER_NAME_FIXTURE_TIMEOUT '+FIXTURE_TIMEOUT_MS+'ms')),FIXTURE_TIMEOUT_MS);})]);
        }finally{clearTimeout(timer);}
        console.log('USER_NAME_FIXTURE_END '+key);
      }catch(error){
        const row={key,message:error.message,stack:error.stack};output.fixtureErrors.push(row);
        output.failures.push({key,assertion:'USER_NAME_FIXTURE_COMPLETED',detail:error.message});
        console.error('USER_NAME_FIXTURE_ERROR '+JSON.stringify(row,reportReplacer));
      }finally{await context.close();}
    }
    if(process.env.BASE_SHORT_JSON){
      const base=JSON.parse(fs.readFileSync(process.env.BASE_SHORT_JSON,'utf8'));
      const baseShort=base.short || base;
      const expected=Object.fromEntries(Object.entries(baseShort).filter(([key])=>selected.some(id=>key.startsWith(id+'/'))));
      if(!families.includes('short'))throw Error('BASE_SHORT_JSON requires the short family; comparison must not be skipped');
      try{
        assert.ok(Object.keys(expected).length,'BASE_SHORT_JSON has no matching short snapshots');
        assert.deepEqual(output.short,expected,'USER_NAME_SHORT_LAYOUT_UNCHANGED');
        output.shortComparison={result:'pass',snapshots:Object.keys(expected).length,baseFile:path.resolve(process.env.BASE_SHORT_JSON)};
      }catch(error){
        output.shortComparison={result:'fail',message:error.message,baseFile:path.resolve(process.env.BASE_SHORT_JSON)};
        output.failures.push({assertion:'USER_NAME_SHORT_LAYOUT_UNCHANGED',detail:error.message});
      }
    }else output.shortComparison={result:'baseline-only',snapshots:Object.keys(output.short).length};
    for(const error of output.pageErrors)output.failures.push({key:error.key,assertion:'USER_NAME_NO_PAGE_ERRORS',detail:error.message});
  }finally{
    await browser.close();output.completedAt=new Date().toISOString();
    output.result=output.failures.length?'fail':output.limitations.length?'partial':'pass';
    output.totals={measurements:output.measurements.length,passed:output.measurements.filter(m=>!m.failures.length).length,
      failed:output.measurements.filter(m=>m.failures.length).length,assertionFailures:output.failures.length,
      limitations:output.limitations.length,fixtureErrors:output.fixtureErrors.length,shortSnapshots:Object.keys(output.short).length};
    writeOutput(output);
    console.log('USER_NAME_LAYOUT_TOTALS '+JSON.stringify({...output.totals,scrollbars:output.scope.scrollbars}));
    console.log('USER_NAME_LAYOUT_RESULT '+output.result);
    process.exitCode=output.result==='fail'?1:output.result==='partial'?2:0;
  }
}

module.exports={measure,measurementFailures,shortSnapshot,makeName,statistics,spaceFixtures};
if(require.main===module)main().catch(error=>{console.error(error.stack || error.message);process.exitCode=1;});
