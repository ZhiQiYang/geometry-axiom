'use strict';
// R16 gap slice (#123 comment 7172928440): X5, X7, B8, C4, C5, C6, C7, F5, F6.
// Runs the shipped renderers in a VM with DOM doubles and resolves the shipped
// stylesheets with a small cascade (specificity + source order + !important).
// Real layout, hit-testing and focus are checked in Chromium separately
// (tests/diagnostics/r16_gaps_chromium.cjs); this file is not a Chrome receipt.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = process.env.GEOMETRY_R16G_ROOT || path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, 'geometry-web', file), 'utf8');

function between(text, start, end) {
  const a = text.indexOf(start), b = text.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, 'shipped source boundary: ' + start);
  return text.slice(a, b);
}

// ---------- minimal cascade over the shipped stylesheets ----------
function splitTop(text, sep) {
  const out = []; let depth = 0, cur = '';
  for (const ch of text) {
    if (ch === '(' || ch === '[') depth++;
    if (ch === ')' || ch === ']') depth--;
    if (ch === sep && depth === 0) { out.push(cur); cur = ''; } else cur += ch;
  }
  out.push(cur);
  return out.map(s => s.trim()).filter(Boolean);
}
function parseCss(text, file) {
  text = text.replace(/\/\*[\s\S]*?\*\//g, '');
  const rules = [];
  const walk = (src, media) => {
    let i = 0;
    while (i < src.length) {
      const open = src.indexOf('{', i);
      if (open < 0) break;
      const head = src.slice(i, open).trim();
      let depth = 1, j = open + 1;
      while (j < src.length && depth) { if (src[j] === '{') depth++; else if (src[j] === '}') depth--; j++; }
      const body = src.slice(open + 1, j - 1);
      if (head.startsWith('@media')) walk(body, [...media, head.slice(6).trim()]);
      else if (!head.startsWith('@')) {
        const decls = {};
        for (const part of body.split(';')) {
          const k = part.indexOf(':'); if (k < 0) continue;
          let value = part.slice(k + 1).trim(); const important = /!important$/.test(value);
          value = value.replace(/\s*!important$/, '');
          decls[part.slice(0, k).trim().toLowerCase()] = {value, important};
        }
        rules.push({file, media, selectors: splitTop(head, ','), decls});
      }
      i = j;
    }
  };
  walk(text, []);
  return rules;
}
function mediaOk(media, width) {
  return media.every(m => m.split(/\band\b/).every(part => {
    part = part.trim().replace(/^\(|\)$/g, '');
    let x;
    if ((x = part.match(/^max-width:\s*(\d+)px$/))) return width <= +x[1];
    if ((x = part.match(/^min-width:\s*(\d+)px$/))) return width >= +x[1];
    if (/^(screen|all)$/.test(part)) return true;
    return false; // hover/pointer/prefers-* are not assumed
  }));
}
function parseCompound(text) {
  const c = {tag: null, ids: [], classes: [], attrs: [], pseudo: [], element: false};
  const re = /([#.]?[\w-]+|\[[^\]]*\]|::?[\w-]+(\((?:[^()]|\([^()]*\))*\))?|\*)/g; let m;
  while ((m = re.exec(text))) {
    const t = m[0];
    if (t === '*') continue;
    if (t.startsWith('#')) c.ids.push(t.slice(1));
    else if (t.startsWith('.')) c.classes.push(t.slice(1));
    else if (t.startsWith('[')) c.attrs.push(t.slice(1, -1));
    else if (t.startsWith('::')) c.element = true;
    else if (t.startsWith(':')) c.pseudo.push(t.slice(1));
    else c.tag = t.toLowerCase();
  }
  return c;
}
function parseComplex(sel) {
  const parts = []; let cur = '', depth = 0, comb = ' ';
  const flush = () => { if (cur.trim()) parts.push({comb, compound: parseCompound(cur.trim())}); cur = ''; };
  for (let i = 0; i < sel.length; i++) {
    const ch = sel[i];
    if (ch === '(' || ch === '[') depth++;
    if (ch === ')' || ch === ']') depth--;
    if (depth === 0 && (ch === '>' || ch === ' ' || ch === '+' || ch === '~')) {
      if (ch === ' ' && !cur.trim()) continue;
      flush(); comb = ch === ' ' ? ' ' : ch;
      if (ch === ' ') { const rest = sel.slice(i).trimStart(); if (/^[>+~]/.test(rest)) { i = sel.length - rest.length; comb = rest[0]; } }
      continue;
    }
    cur += ch;
  }
  flush();
  return parts;
}
function compoundMatches(c, el, leaf = false) {
  if (c.element) return null;
  if (c.tag && c.tag !== el.tag) return null;
  if (c.ids.some(id => id !== el.id)) return null;
  if (c.classes.some(k => !el.classes.includes(k))) return null;
  for (const a of c.attrs) {
    const [name, raw] = a.split('=');
    const v = raw?.replace(/^["']|["']$/g, '');
    if (!(name in (el.attrs || {}))) return null;
    if (raw !== undefined && String(el.attrs[name]) !== v) return null;
  }
  let spec = [c.ids.length, c.classes.length + c.attrs.length, c.tag ? 1 : 0];
  for (const p of c.pseudo) {
    const fn = p.match(/^([\w-]+)\((.*)\)$/);
    if (fn && (fn[1] === 'is' || fn[1] === 'where' || fn[1] === 'not')) {
      const inner = splitTop(fn[2], ',').map(s => compoundMatches(parseCompound(s), el));
      const hit = inner.filter(Boolean);
      if (fn[1] === 'not') { if (hit.length) return null; spec[1]++; continue; }
      if (!hit.length) return null;
      if (fn[1] === 'is') { const best = hit.sort(cmp).at(-1); spec = spec.map((v, i) => v + best[i]); }
      continue;
    }
    if (fn) { if (leaf) throw Error('unsupported functional pseudo-class on the target: :' + p); return null; }
    if (!(el.states || []).includes(p)) return null;
    spec[1]++;
  }
  return spec;
}
function cmp(a, b) { for (let i = 0; i < 3; i++) if (a[i] !== b[i]) return a[i] - b[i]; return 0; }
function selectorMatches(sel, chain) {
  const parts = parseComplex(sel);
  const target = chain.length - 1;
  const last = parts.at(-1);
  const leaf = compoundMatches(last.compound, chain[target], true);
  if (!leaf) return null;
  let spec = leaf;
  // right-to-left with backtracking over ancestors; sibling combinators never match a chain
  const rec = (pi, ei) => {
    if (pi < 0) return [0, 0, 0];
    const {compound} = parts[pi], comb = parts[pi + 1].comb;
    if (comb === '+' || comb === '~') return null;
    for (let k = ei - 1; k >= 0; k--) {
      const s = compoundMatches(compound, chain[k]);
      if (s) { const r = rec(pi - 1, k); if (r) return r.map((v, i) => v + s[i]); }
      if (comb === '>') break;
    }
    return null;
  };
  const rest = rec(parts.length - 2, target);
  if (!rest) return null;
  return spec.map((v, i) => v + rest[i]);
}
function cascade(files, chain, property, width) {
  const rules = files.flatMap(file => parseCss(read(file), file));
  let best = null;
  rules.forEach((rule, order) => {
    if (!rule.decls[property] || !mediaOk(rule.media, width)) return;
    for (const sel of rule.selectors) {
      const spec = selectorMatches(sel, chain);
      if (!spec) continue;
      const cand = {value: rule.decls[property].value, important: rule.decls[property].important, spec, order, sel, file: rule.file};
      if (!best || (cand.important !== best.important ? cand.important : (cmp(cand.spec, best.spec) || cand.order - best.order) >= 0)) best = cand;
    }
  });
  return best;
}
const E = (tag, cls = '', extra = {}) => ({tag, classes: cls.split(/\s+/).filter(Boolean), ...extra});
const BODY = [E('html'), E('body')];
function rootToken(name) {
  const m = read('app.css').match(new RegExp(':root \\{[\\s\\S]*?' + name + ':\\s*([^;]+);'));
  assert.ok(m, 'root token ' + name);
  return m[1].trim();
}
function contrast(a, b) {
  const lum = hex => hex.replace('#', '').match(/../g).map(h => parseInt(h, 16) / 255)
    .map(v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  const x = lum(a), y = lum(b);
  return (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
}

// ---------- DOM doubles for the space renderers ----------
function spaceEnv(fixture) {
  const nodes = new Map(), dialogs = [];
  class El {
    constructor(tag = 'div', id = '') { this.tagName = tag.toUpperCase(); this.id = id; this.children = []; this.listeners = {}; this.attributes = {}; this.className = ''; this._html = ''; this.textContent = ''; this.title = ''; this.type = ''; }
    set innerHTML(v) { this._html = String(v); this.children = []; }
    get innerHTML() { return this._html; }
    appendChild(c) { this.children.push(c); return c; }
    append(...c) { this.children.push(...c); }
    addEventListener(t, f) { (this.listeners[t] ||= []).push(f); }
    setAttribute(k, v) { this.attributes[k] = String(v); }
    getAttribute(k) { return this.attributes[k] ?? null; }
    querySelectorAll() { return []; }
    querySelector() { return null; }
  }
  const asked = [];
  const $ = id => { asked.push(id); if (!nodes.has(id)) nodes.set(id, new El('div', id)); return nodes.get(id); };
  const ctx = {
    $, document: {createElement: t => new El(t)}, oc: fixture.oc, asked, nodes, dialogs,
    spaceSlots: () => ({}), axisNormalKey: () => null, AXIS_WORD: {}, pendingSlot: null,
    openMemberDialog: sid => dialogs.push(sid), enterFocus: async () => {}, icon: name => `<svg data-icon="${name}"></svg>`,
    emitLine: async () => true, renderSpaceWorkspace: async () => {}, toast: () => {}, innerWidth: 1400,
  };
  vm.createContext(ctx);
  const app = read('app.js');
  vm.runInContext(between(app, 'function renderSpaceInspector(sp) {', '\n/* 三視圖全開') +
    between(app, 'function renderSpaceRc(sp) {', '\n/* 平面示意圖'), ctx);
  return ctx;
}
const inspectorHtml = (sp, oc = {surfs: [], columns: [], beams: []}) => {
  const env = spaceEnv({oc});
  vm.runInContext('renderSpaceInspector(' + JSON.stringify(sp) + ')', env);
  return {html: env.nodes.get('spaceInspectorContent').innerHTML, env};
};
const visibleText = html => html.replace(/<[^>]+>/g, '\n').split('\n').map(s => s.trim()).filter(Boolean);

test('R16G_X5_DELETE_ICON: row delete buttons and dialog close buttons use ICON_PATHS, keep accessible names', () => {
  const app = read('app.js').replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/[^\n]*/g, '');
  assert.equal((app.match(/["']✕["']/g) || []).length, 0, 'R16G_X5_NO_GLYPH_DELETE: no "✕" glyph is used as an action icon');
  const sites = app.match(/(\w+)\.className = "face-layer-del";[^\n]*/g) || [];
  assert.ok(sites.length >= 4, 'four row delete sites');
  const lines = app.split('\n');
  for (const site of sites) {
    const v = site.match(/^(\w+)\./)[1];
    const at = lines.findIndex(l => l.includes(site));
    const block = lines.slice(at, at + 4).join('\n');
    assert.match(block, new RegExp(v + '\\.innerHTML = icon\\("trash"\\)'), 'R16G_X5_TRASH_ICON: ' + site.slice(0, 60));
    assert.match(block, new RegExp(v + '\\.setAttribute\\("aria-label", ?' + v + '\\.title\\)|' + v + '\\.setAttribute\\("aria-label",'), 'accessible name kept: ' + site.slice(0, 60));
  }
  const iconPaths = between(read('app.js'), 'const ICON_PATHS = {', '\n};');
  assert.match(iconPaths, /\n  trash: '/);
  assert.match(iconPaths, /\n  close: '<path/, 'R16G_X5_CLOSE_ICON: ICON_PATHS has a close icon');
  const html = read('index.html');
  for (const id of ['memberClose', 'shapeClose', 'rcClose']) {
    const tag = html.match(new RegExp('<button id="' + id + '"[^>]*>[\\s\\S]*?</button>'));
    assert.ok(tag, id);
    assert.match(tag[0], /aria-label="關閉"/, 'R16G_X5_DIALOG_CLOSE: ' + id + ' accessible name');
    assert.match(tag[0], /<span data-icon="close"><\/span>/, 'R16G_X5_DIALOG_CLOSE: ' + id + ' icon slot');
    assert.doesNotMatch(tag[0], /✕/, id);
  }
  const svg = cascade(['app.css'], [...BODY, E('button', 'face-layer-del'), E('svg')], 'width', 1400);
  assert.equal(svg?.value, '14px', 'R16G_X5_ICON_SIZE: delete icon has an explicit size');
  const close = cascade(['app.css'], [...BODY, E('button', 'dialog-close text-button'), E('span'), E('svg')], 'width', 1400);
  assert.equal(close?.value, '14px', 'R16G_X5_ICON_SIZE: close icon has an explicit size');
});

test('R16G_X7_COLUMN_TOKENS: plan columns use the existing column tokens', () => {
  const chain = [...BODY, E('svg', '', {id: 'spacePlanSvg'}), E('rect', 'space-plan-col')];
  for (const width of [1400, 390]) {
    assert.equal(cascade(['app.css'], chain, 'fill', width)?.value, 'var(--column-soft)', 'R16G_X7_FILL ' + width);
    assert.equal(cascade(['app.css'], chain, 'stroke', width)?.value, 'var(--column)', 'R16G_X7_STROKE ' + width);
  }
  assert.equal(rootToken('--column'), '#925213');
});

test('R16G_B8_ORIGIN_CONTRAST: the origin cross reaches 3:1 on the face canvas without a hard-coded colour', () => {
  const chain = [...BODY, E('svg', 'face-editor-svg'), E('g'), E('line', 'fe-origin-mark')];
  const stroke = cascade(['app.css'], chain, 'stroke', 1400);
  assert.ok(stroke, 'R16G_B8_STROKE_RULE: origin stroke comes from the stylesheet');
  const token = stroke.value.match(/^var\((--[\w-]+)\)$/);
  assert.ok(token, 'R16G_B8_TOKEN: origin stroke is a root token, got ' + stroke.value);
  assert.ok(contrast(rootToken(token[1]), rootToken('--canvas')) >= 3, 'R16G_B8_CONTRAST >= 3:1');
  assert.equal(cascade(['app.css'], chain, 'pointer-events', 1400)?.value, 'none', 'origin stays non-interactive');
  const draw = between(read('app.js'), '/* B5:原點標', '/* Origin and local axes');
  assert.doesNotMatch(draw, /#98a1b2/, 'R16G_B8_NO_INLINE_GREY');
});

test('R16G_C4_SLOT_HIERARCHY: slot name and axis caption win over the legacy .slot span rule', () => {
  const row = E('div', 'slot slot-row');
  const name = [...BODY, E('div', '', {id: 'spaceInspectorContent'}), E('div', 'inspector-block'), E('div', 'slot-list'), row, E('span', 'slot-name')];
  const axis = [...name.slice(0, -1), E('span', 'slot-axis')];
  for (const width of [1400, 390]) {
    assert.equal(cascade(['app.css'], name, 'font-weight', width)?.value, '650', 'R16G_C4_NAME_WEIGHT ' + width);
    assert.equal(cascade(['app.css'], name, 'color', width)?.value, 'var(--ink)', 'R16G_C4_NAME_COLOR ' + width);
    assert.equal(cascade(['app.css'], axis, 'font-weight', width)?.value, '400', 'R16G_C4_AXIS_WEIGHT ' + width);
    assert.equal(cascade(['app.css'], axis, 'color', width)?.value, 'var(--muted)', 'R16G_C4_AXIS_COLOR ' + width);
  }
});

test('R16G_C5_SINGLE_MEMBER_ENTRY: the right inspector no longer repeats the member entry', () => {
  const {html, env} = inspectorHtml({id: 4, closed: false, members: [11]});
  assert.doesNotMatch(html, /spEditMembers|編輯成員/, 'R16G_C5_NO_RIGHT_DUPLICATE');
  assert.ok(!env.asked.includes('spEditMembers'), 'R16G_C5_NO_RIGHT_HANDLER');
  const index = read('index.html');
  assert.equal((index.match(/id="spaceAddMembers"/g) || []).length, 1, 'left entry stays');
  const app = read('app.js');
  assert.match(app, /\$\("spaceAddMembers"\)\.addEventListener\("click", \(\) => openMemberDialog\(oc\.focus\.id\)\);/, 'left handler unchanged');
  const plan = between(app, 'function renderSpacePlan(sp) {', 'syncSpaceStageTools();');
  assert.match(plan, /id="spacePlanAddMembers"/, 'empty-state entry kept for spaces without boundaries');
  assert.match(plan, /empty\.querySelector\("button"\)\.onclick = \(\) => openMemberDialog\(sp\.id\);/, 'empty-state uses the same dialog path');
});

test('R16G_C6_FREE_DISCLOSURE: global free members sit in one closed native disclosure with a scoped title', () => {
  const index = read('index.html');
  const at = index.indexOf('<div id="spaceRcFreeList"');
  const det = index.slice(index.lastIndexOf('<details', at), index.indexOf('</details>', at) + 10)
    .match(/^<details([^>]*)>\s*<summary[^>]*>((?:(?!<\/summary>|<details)[\s\S])*)<\/summary>\s*<div id="spaceRcFreeList"[^>]*><\/div>\s*<\/details>$/);
  assert.ok(det, 'R16G_C6_NATIVE_DISCLOSURE: #spaceRcFreeList is wrapped by details/summary');
  assert.doesNotMatch(det[1], /\bopen\b/, 'R16G_C6_DEFAULT_CLOSED');
  assert.match(det[2], /全專案/, 'R16G_C6_GLOBAL_LABEL');
  assert.match(det[2], /id="spaceRcFreeCount"/, 'R16G_C6_COUNT_SLOT');
  const oc = {surfs: [], columns: [
    {id: 5, space: 1, box: [0, 0, 0, 600, 600, 2500]},
    {id: 7, space: 0, box: [5000, 5000, 0, 5400, 5400, 2500]},
    {id: 9, space: 0, box: [90000, 90000, 0, 90400, 90400, 2500]},
    {id: 11, space: 2, box: [0, 0, 0, 400, 400, 2500]}],
  beams: [{id: 3, space: 0, axis: 'x', box: [0, 0, 2000, 3000, 200, 2500]}]};
  const env = spaceEnv({oc});
  vm.runInContext('renderSpaceRc({id:1,members:[]})', env);
  assert.equal(env.nodes.get('spaceRcFreeList').children.length, 3, 'R16G_C6_GLOBAL_COLLECTION: every spaceless member, however far');
  assert.equal(env.nodes.get('spaceRcFreeCount').textContent, 3, 'R16G_C6_COUNT');
  assert.equal(env.nodes.get('spaceRcCount').textContent, 1);
  const css = cascade(['app.css'], [...BODY, E('details', 'space-free-rc'), E('summary')], 'cursor', 1400);
  assert.equal(css?.value, 'pointer', 'summary looks interactive');
});

test('R16G_C7_INSPECTOR_DEDUP: id and open/closed state are rendered once, member count kept', () => {
  for (const [closed, state] of [[false, '開放（尚未閉合）'], [true, '封閉（六面齊）']]) {
    const {html} = inspectorHtml({id: 4, closed, members: [11, 12]});
    const words = visibleText(html);
    assert.equal(words.filter(w => w === '空間 4').length, 1, 'R16G_C7_TITLE_ONCE');
    assert.ok(!words.includes('id'), 'R16G_C7_NO_ID_ROW');
    assert.doesNotMatch(html, /class="tag"/, 'R16G_C7_NO_STATE_BADGE');
    assert.equal(words.filter(w => /開放|封閉/.test(w)).length, 1, 'R16G_C7_STATE_ONCE');
    assert.ok(words.includes(state), 'meaningful state text kept');
    assert.ok(words.includes('2 面'), 'member count kept');
  }
});

test('R16G_F5_SM_CONTROLS: 3D checkboxes and keyboard focus use the shared accent spec', () => {
  const files = ['app.css', 'space-workspace.css'];
  const ws = E('dialog', 'sm-workspace', {attrs: {open: ''}});
  for (const cls of ['sm-display-options', 'sm-check', 'sm-edge']) {
    const chain = [...BODY, ws, E('div', cls), E('input', '', {attrs: {type: 'checkbox'}})];
    assert.equal(cascade(files, chain, 'accent-color', 1400)?.value, 'var(--accent)', 'R16G_F5_CHECKBOX_ACCENT ' + cls);
  }
  for (const target of [E('button', 'sm-button', {states: ['focus-visible']}), E('button', 'sm-review-jump', {states: ['focus-visible']}), E('input', '', {states: ['focus-visible']})]) {
    const chain = [...BODY, ws, E('div', 'sm-layout'), target];
    const outline = cascade(files, chain, 'outline', 1400);
    assert.equal(outline?.value, '2px solid rgba(78, 103, 232, .55)', 'R16G_F5_FOCUS_RING ' + target.classes.join('.') + ' from ' + outline?.sel);
    assert.equal(cascade(files, chain, 'outline-offset', 1400)?.value, '2px', 'R16G_F5_FOCUS_OFFSET');
  }
});

test('R16G_F6_SM_LONG_TEXT: commit summary and timber review read at 12px; short metadata stays 11px', () => {
  const files = ['app.css', 'space-workspace.css'];
  const ws = [...BODY, E('dialog', 'sm-workspace')];
  for (const width of [1400, 390]) {
    assert.equal(cascade(files, [...ws, E('p', 'sm-commit-summary')], 'font-size', width)?.value, '12px', 'R16G_F6_COMMIT_SUMMARY ' + width);
    assert.equal(cascade(files, [...ws, E('div', 'sm-timber-review')], 'font-size', width)?.value, '12px', 'R16G_F6_TIMBER_REVIEW ' + width);
    assert.equal(cascade(files, [...ws, E('ul', 'sm-timber-list')], 'font-size', width)?.value, '12px', 'R16G_F6_TIMBER_LIST ' + width);
    assert.equal(cascade(files, [...ws, E('ul', 'sm-timber-list'), E('li'), E('small')], 'font-size', width)?.value, '11px', 'metadata stays');
  }
});
