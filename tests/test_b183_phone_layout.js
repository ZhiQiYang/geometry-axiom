'use strict';

/* 18-3：這裡實跑出貨的取景函式，CSS 部分只核來源契約。
 * 真正的 390 px pointerdown／pointerup／click 命中由本包 walk_flow 驗；
 * Node 的 DOM 矩形替身不能冒充 Chromium 排版或使用者點擊。 */
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'geometry-web/app.js'), 'utf8');
const paramCSS = fs.readFileSync(path.join(root, 'geometry-web/parameters.css'), 'utf8');
const heightCSS = fs.readFileSync(path.join(root, 'geometry-web/workspace-height.css'), 'utf8');
const appCSS = fs.readFileSync(path.join(root, 'geometry-web/app.css'), 'utf8');

function fragment(start, end) {
  const a = source.indexOf(start), b = source.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, '出貨函式區段必須存在：' + start);
  return source.slice(a, b);
}
const geometry = fragment('const OC_W = ', 'const oc = ') +
  fragment('function cardBox(o) {', 'function nextCardPosition(');
const camera = fragment('function keepSelectedCardVisible() {', '/* GEO-224: parameter editing');

/* 只解析本測試使用的普通規則與 min/max-width；不模擬瀏覽器的 layout。
 * 直接讀取出貨 CSS 的層疊宣告，避免只找某段新增註解就當成通過。 */
function rules(text, widths = []) {
  text = text.replace(/\/\*[\s\S]*?\*\//g, '');
  const result = [];
  let offset = 0;
  while (offset < text.length) {
    const open = text.indexOf('{', offset);
    if (open < 0) break;
    const selector = text.slice(offset, open).trim();
    let end = open + 1, depth = 1, quote = '';
    for (; end < text.length && depth; end++) {
      const c = text[end];
      if (quote) {
        if (c === '\\') end++;
        else if (c === quote) quote = '';
      } else if (c === '"' || c === "'") quote = c;
      else if (c === '{') depth++;
      else if (c === '}') depth--;
    }
    assert.equal(depth, 0, 'CSS 大括號必須完整');
    const body = text.slice(open + 1, end - 1);
    if (selector.startsWith('@media')) result.push(...rules(body, [...widths, selector]));
    else if (!selector.startsWith('@')) result.push({selector, body, widths});
    offset = end;
  }
  return result;
}
function declarations(texts, selectors, width, defaults = {}) {
  const result = {...defaults};
  for (const text of texts) for (const rule of rules(text)) {
    if (!selectors.includes(rule.selector)) continue;
    const fits = rule.widths.every(condition => {
      for (const m of condition.matchAll(/\((min|max)-width:\s*(\d+)px\)/g)) {
        if (m[1] === 'min' ? width < +m[2] : width > +m[2]) return false;
      }
      return true;
    });
    if (!fits) continue;
    for (const decl of rule.body.split(';')) {
      const split = decl.indexOf(':');
      if (split > 0) result[decl.slice(0, split).trim()] = decl.slice(split + 1).trim();
    }
  }
  return result;
}

function rect(left, top, width, height) {
  return {left, top, width, height, right: left + width, bottom: top + height};
}
function harness(options = {}) {
  const width = options.width ?? 390;
  const viewport = options.viewport ?? rect(0, 96, width, 716);
  const sheet = options.sheet === undefined ? rect(8, 440, width - 16, 310) : options.sheet;
  const controls = options.controls === undefined ? rect(8, 758, width - 16, 46) : options.controls;
  const object = Object.freeze({kind: 'boundary', id: 7, cx: 50, cy: 300});
  const classes = new Set(['canvas-composition']);
  if (options.wasEditing) classes.add('parameter-editing');
  const oc = {on: true, focus: null, sel: {kind: object.kind, id: object.id},
    panX: 0, panY: 0, zoom: options.zoom ?? 1, card: null, pan: null};
  const events = [];
  const sandbox = {oc, innerWidth: width, view3: false, canvasMarquee: null,
    ocv: {getBoundingClientRect: () => viewport},
    ocFind: (kind, id) => kind === object.kind && id === object.id ? object : null,
    document: {body: {classList: {contains: name => classes.has(name)}},
      querySelector: selector => {
        events.push('measure:' + selector);
        if (selector === '.canvas-controls[aria-label="縮放控制"]') return controls && {getBoundingClientRect: () => controls};
        if (selector.includes('.sidebar-right') && classes.has('canvas-has-inspector')) return sheet && {getBoundingClientRect: () => sheet};
        return null;
      }},
    renderInspectorBody: () => {events.push('render'); classes.add('canvas-has-inspector');},
    syncParameterEditingLayout: () => {
      events.push('layout');
      if (options.editing) classes.add('parameter-editing');
      else classes.delete('parameter-editing');
    },
    ocApply: () => events.push('apply'),
    api: () => {throw Error('此呈現修正不得寫入模型或歷史');}
  };
  vm.runInNewContext(geometry + camera, sandbox, {filename: 'app.production-camera.js'});
  return {oc, object, viewport, sheet, events, sandbox,
    render: () => sandbox.renderInspector(),
    keep: () => sandbox.keepObjectVisible(object),
    cardRect: () => {
      const box = sandbox.cardBox(object);
      return rect(viewport.left + box.x * oc.zoom + oc.panX,
        viewport.top + box.y * oc.zoom + oc.panY, box.w * oc.zoom,
        (oc.zoom < 0.75 ? 40 : box.h) * oc.zoom);
    }};
}

test('B183_PARAM_LESSON_CANVAS_BOUND：展開教學受畫布邊界限制，保留自己的捲動', () => {
  for (const width of [390, 560, 680, 768, 900]) {
    const css = declarations([paramCSS], ['#paramGridLesson.is-canvas', '#paramGridLesson.is-canvas.is-open'], width);
    assert.equal(css.position, 'absolute', 'B183_PARAM_LESSON_CANVAS_BOUND：教學不能固定到參數表單所在的視窗底部');
    assert.equal(css.bottom, 'auto', 'B183_PARAM_LESSON_CANVAS_BOUND：不能跨出畫布錨到視窗底部');
    assert.match(css.top, /^\d+px$/, 'B183_PARAM_LESSON_CANVAS_BOUND：從畫布上緣開始');
    assert.match(css['max-height'], /^calc\(100% - [1-9]\d*px\)$/, 'B183_PARAM_LESSON_CANVAS_BOUND：最大高度以畫布為準');
    assert.equal(css.overflow, 'auto', 'B183_PARAM_LESSON_CANVAS_BOUND：圖解與知道了保留原卡片內的捲動');
  }
  const desktop = declarations([paramCSS], ['#paramGridLesson.is-canvas', '#paramGridLesson.is-canvas.is-open'], 1400);
  assert.equal(desktop.top, '72px', '桌面原有教學起點不變');
  const editor = declarations([heightCSS], ['body.canvas-composition.parameter-editing.canvas-has-inspector .sidebar-right'], 390);
  assert.equal(editor.position, 'static', '手機參數表單繼續使用既有獨立列，不改正常態高度契約');
});

test('B183_FACE_FILE_GROUP_FIRST：面內手機操作列先呈現原檔案群，群組不能被壓縮', () => {
  const selectors = ['#workspaceProjectActions', '#objectWorkspace:has(#faceWorkspaceLayout:not([hidden])) #workspaceProjectActions'];
  for (const width of [390, 560]) {
    const css = declarations([appCSS, heightCSS], selectors, width, {order: '0', 'flex-shrink': '1'});
    assert.ok(Number(css.order) < 0, 'B183_FACE_FILE_GROUP_FIRST：檔案群必須先於歷史及面板群，不從被回報鈕裁住的末端開始');
    assert.equal(css['flex-shrink'], '0', 'B183_FACE_FILE_GROUP_FIRST：保留完整點擊範圍');
  }
  for (const width of [561, 680, 900, 1400]) {
    assert.equal(declarations([appCSS, heightCSS], selectors, width, {order: '0'}).order, '0', '非手機面內操作列保留原順序');
  }
});

test('B183_CARD_ENTER_ABOVE_INSPECTOR：普通選取後完整卡片含進入鈕在底部檢查器之上', () => {
  for (const width of [390, 560, 680]) for (const zoom of [0.5, 0.82, 1]) {
    const h = harness({width, zoom});
    h.oc.panY = 180;
    const original = JSON.stringify(h.object), originalZoom = h.oc.zoom;
    h.render();
    const card = h.cardRect();
    assert.ok(card.bottom <= h.sheet.top - 8,
      `B183_CARD_ENTER_ABOVE_INSPECTOR：${width}px 卡片下緣 ${card.bottom} 不得被檢查器上緣 ${h.sheet.top} 蓋住`);
    assert.ok(card.top >= h.viewport.top + 24, 'B183_CARD_ENTER_ABOVE_INSPECTOR：可容納的卡片也保留頂部');
    assert.equal(h.events[0], 'render');
    assert.equal(h.events[1], 'layout');
    assert.ok(h.events.at(-1) === 'apply', '應在新版面確定後只更新相機');
    assert.equal(JSON.stringify(h.object), original, '不改 canvas-pos 或幾何');
    assert.equal(h.oc.zoom, originalZoom, '普通選取不改縮放比例');
  }
});

test('B183_CAMERA_GESTURE_OWNER：拖卡、平移與框選進行中不由檢查器奪走相機', () => {
  for (const key of ['card', 'pan', 'canvasMarquee']) {
    const h = harness();
    h.oc.panY = 180;
    if (key === 'canvasMarquee') h.sandbox.canvasMarquee = {};
    else h.oc[key] = {};
    h.render();
    assert.equal(h.oc.panY, 180, 'B183_CAMERA_GESTURE_OWNER：' + key);
    assert.equal(h.events.includes('apply'), false, 'B183_CAMERA_GESTURE_OWNER：' + key);
  }
});

test('B183_WIDE_SELECTION_UNCHANGED：寬版普通選取沿原相機', () => {
  for (const width of [681, 900, 1400]) {
    const h = harness({width});
    h.oc.panY = 180;
    h.render();
    assert.equal(h.oc.panY, 180);
    assert.equal(h.events.includes('apply'), false);
  }
});

test('B183_NONOVERLAPPING_SHEET：隱藏、零尺寸或不在畫布下緣的檢查器不占取景範圍', () => {
  const ignored = [null, rect(8, 440, 0, 310), rect(8, 440, 374, 0),
    rect(400, 440, 200, 310), rect(-220, 440, 200, 310),
    rect(8, 820, 374, 100), rect(8, 40, 374, 20)];
  let expected;
  for (const sheet of ignored) {
    const h = harness({sheet});
    h.sandbox.renderInspectorBody();
    h.oc.panY = 200;
    h.keep();
    const actual = [h.oc.panX, h.oc.panY, h.oc.zoom];
    if (!expected) expected = actual;
    assert.deepEqual(actual, expected, '只有與畫布相交的可見底部面板才增加留白');
  }
});

test('B183_CAMERA_IDEMPOTENT：已可見的卡片不漂移，重繪結果穩定且沒有改動物件', () => {
  const h = harness();
  h.oc.panY = -220;
  const original = JSON.stringify(h.object), position = [h.oc.panX, h.oc.panY, h.oc.zoom];
  h.render();
  assert.deepEqual([h.oc.panX, h.oc.panY, h.oc.zoom], position);
  h.render();
  assert.deepEqual([h.oc.panX, h.oc.panY, h.oc.zoom], position);
  assert.equal(JSON.stringify(h.object), original);
});

test('B183_PARAMETER_ENTRY_UNCHANGED：桌面首次進參數編輯仍走原取景路徑', () => {
  const h = harness({width: 1400, editing: true});
  h.oc.panY = 400;
  h.render();
  assert.equal(h.events.includes('apply'), true);
  assert.ok(h.cardRect().bottom <= h.viewport.bottom - 24);
  const unchanged = harness({width: 1400, editing: true, wasEditing: true});
  unchanged.oc.panY = 400;
  unchanged.render();
  assert.equal(unchanged.oc.panY, 400, '已開著的桌面參數編輯不新增回正');
});

test('B183_NO_CARD_CONTEXT：無選取、物件不存在、面內或三視圖不移主畫布', () => {
  for (const state of ['no-selection', 'missing', 'off', 'face', '3d']) {
    const h = harness();
    if (state === 'no-selection') h.oc.sel = null;
    else if (state === 'missing') h.oc.sel = {kind: 'boundary', id: 99};
    else if (state === 'off') h.oc.on = false;
    else if (state === 'face') h.oc.focus = {t: 'face', id: 7};
    else h.sandbox.view3 = true;
    h.render();
    assert.equal(h.events.includes('apply'), false, state);
  }
});
