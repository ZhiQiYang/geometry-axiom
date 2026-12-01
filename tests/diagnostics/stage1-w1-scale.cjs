/* W1/A2 author-side real-Chromium diagnostic (NOT a registered canvas section,
 * not formal CI evidence). User path through shipping controls:
 *   face (native fixture, as P2055) -> 下角材 form -> preview -> confirm -> close
 *   -> back to the ordinary object canvas -> click one confirmed timber on the
 *   source-face card and on the derived-host card -> the read-only inspector
 *   shows the native length, A x B and the formal source chain.
 * Then Delete (no write), undo (skeleton gone), redo (back), Save, and a cold
 * Open in a new native service + new Chromium profile.
 *
 * usage: node tests/diagnostics/w1_skeleton_browser.cjs --width 1400 --height 1000 --out DIR [--cases V1,V2]
 * env:   GEOMETRY_BRIDGE (fresh bridge for the current tree), GEOMETRY_CHROME (optional)
 */
'use strict';
const {chromium} = require('playwright');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os'), net = require('node:net');
const {spawn, spawnSync} = require('node:child_process');
const ROOT = path.resolve(__dirname, '..', '..');
const arg = (name, fallback) => { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : fallback; };
const WIDTH = +arg('width', 1400), HEIGHT = +arg('height', 1000), OUT = path.resolve(arg('out', path.join(os.tmpdir(), 'w1-skeleton')));
const ALL = {
  V1: {key: 'V1', boundary: 1, version: 1, mode: 'framing', parameter: 90, height: 2000, members: 33},
  V2: {key: 'V2', boundary: 2, version: 2, mode: 'framing-fixed', parameter: 91, height: 3301, members: 53},
};
const CASES = arg('cases', 'V1,V2').split(',').map(k => ALL[k]);
fs.mkdirSync(OUT, {recursive: true});
const results = [];
let failed = 0;
function check(name, ok, detail) {
  results.push({name, ok: ok === true, detail});
  if (ok !== true) failed++;
  console.log(`W1 ${name} ${ok === true ? '✓' : '✗'} ${detail === undefined ? '' : JSON.stringify(detail).slice(0, 600)}`);
}
const freePort = () => new Promise((resolve, reject) => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); }); s.on('error', reject); });
async function service(label) {
  const port = await freePort(), feedback = fs.mkdtempSync(path.join(OUT, 'fb-' + label + '-'));
  const bridge = process.env.GEOMETRY_BRIDGE;
  if (!bridge) throw Error('GEOMETRY_BRIDGE is required');
  const env = {...process.env, GEOMETRY_BRIDGE: bridge, GEOMETRY_BRIDGE_EXECUTABLE: bridge, GEOMETRY_FEEDBACK_DIR: feedback, GEOMETRY_ISOLATED_SERVICE: '1'};
  const log = fs.openSync(path.join(OUT, 'service-' + label + '.log'), 'w');
  const child = spawn('python3', ['-B', path.join(ROOT, 'geometry-web', 'serve.py'), String(port)], {cwd: ROOT, env, stdio: ['ignore', log, log]});
  const url = `http://127.0.0.1:${port}/`;
  for (let i = 0; i < 120; i++) {
    const probe = spawnSync('python3', [path.join(ROOT, 'geometry-web', 'runtime_version.py'), '--probe', String(port)], {encoding: 'utf8'});
    if (probe.status === 0) { const runtime = JSON.parse(probe.stdout); if (runtime.fresh !== true) throw Error('stale service ' + probe.stdout); return {child, url, runtime}; }
    await new Promise(r => setTimeout(r, 250));
  }
  child.kill(); throw Error('service did not start: ' + label);
}
async function browser(label) {
  const profile = fs.mkdtempSync(path.join(OUT, 'profile-' + label + '-'));
  const context = await chromium.launchPersistentContext(profile, {headless: true, viewport: {width: WIDTH, height: HEIGHT},
    executablePath: process.env.GEOMETRY_CHROME || undefined, acceptDownloads: true, args: ['--no-sandbox']});
  const page = context.pages()[0] || await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('dialog', d => d.accept());
  return {context, page, errors, profile};
}
const ready = page => page.waitForFunction(() => typeof ReferenceWorkspace !== 'undefined' && typeof connection !== 'undefined' &&
  connection.phase === 'ready' && !ReferenceWorkspace.busy && !oc.busy, null, {timeout: 30000});
const idle = (page, timeout = 30000) => page.waitForFunction(() => !oc.busy && !ReferenceWorkspace.busy, null, {timeout});
const dump = page => page.evaluate(() => apiRequest('dump').then(r => r.text));
async function visible(page, selector) {
  return page.evaluate(sel => { const e = document.querySelector(sel); if (!e) return false; const r = e.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0 || r.right < 0 || r.bottom < 0 || r.left > innerWidth || r.top > innerHeight) return false;
    const hit = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.x + r.width / 2)), Math.min(innerHeight - 1, Math.max(0, r.y + r.height / 2)));
    return !!hit && (hit === e || e.contains(hit)); }, selector);
}
/* Shipping controls only. On a narrow viewport the object list lives in the left drawer. */
async function ctl(page, selector) {
  await page.waitForSelector(selector, {state: 'attached', timeout: 15000});
  // Narrow layouts keep the object list / inspectors in drawers: open the owning
  // drawer through its shipping toggle (never by writing DOM state).
  const drawer = await visible(page, selector) ? null : await page.evaluate(sel => {
    if (innerWidth > 900) return null; const e = document.querySelector(sel); if (!e) return null;
    const side = e.closest('.sidebar-left') ? 'toggleLeft' : e.closest('.inner-panel') ? 'workspaceToggleRight' : e.closest('.sidebar-right') ? 'toggleRight' : null;
    if (side === 'workspaceToggleRight') return document.body.classList.contains('drawer-right-open') ? null : side;
    const toggle = document.getElementById(side), shown = toggle && toggle.getBoundingClientRect().width > 0 && getComputedStyle(toggle).visibility !== 'hidden';
    return side && shown && toggle.getAttribute('aria-expanded') !== 'true' ? side : null; }, selector);
  if (drawer) await page.click('#' + drawer);
  await page.locator(selector).first().scrollIntoViewIfNeeded().catch(() => {});
  await page.locator(selector).first().click({timeout: 15000});
  await page.waitForTimeout(80);
}
async function closeLeft(page) {
  if (await page.evaluate(() => innerWidth <= 900 && document.getElementById('toggleLeft')?.getAttribute('aria-expanded') === 'true')) await page.click('#toggleLeft');
}
async function choose(page, selector, value) {
  await page.selectOption(selector, String(value));
  await page.waitForTimeout(80);
  if (await page.evaluate(([s, v]) => document.querySelector(s).value !== v, [selector, String(value)])) throw Error('select ' + selector);
}
const field = n => '[data-ft-field=' + JSON.stringify(n) + ']', action = n => '[data-ft-action=' + JSON.stringify(n) + ']';
const phase = n => `!!document.querySelector('[data-ft-status="${n}"]')`;

async function fixtures(page) {
  await page.evaluate(async () => { resetSceneFocus(); await setView3(false); });
  await ctl(page, '#fileMenuBtn'); await ctl(page, '#btnNewProject'); await idle(page);
  await page.evaluate(async () => {
    resetSceneFocus(); await setView3(false);
    for (const cmd of ['reset', 'line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000',
      'line surface 2 origin 6000 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301']) { const r = await apiRequest(cmd); if (!r.ok) throw Error(JSON.stringify(r)); }
    const revision = (await apiRequest('engineering-read')).revision;
    const p = await (await fetch('/engineering/preview', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({schema: 'engineering-transaction/1', expectedRevision: revision, operations: [
      {op: 'publish-material', value: {id: 'w1-board', version: 1, name: 'W1 骨架核對板材', kind: 'panel', width: 915, length: 1830, thickness: '6'}},
      {op: 'put-parameter', value: {id: 90, name: 'W1 v1 X', fields: [{id: 1, name: 'X', type: 'dimension', input: '8'}]}},
      {op: 'put-parameter', value: {id: 91, name: 'W1 v2 X', fields: [{id: 1, name: 'X', type: 'dimension', input: '8'}]}}]})})).json();
    if (!p.ok || !p.preview.valid) throw Error(JSON.stringify(p));
    const c = await apiRequest('engineering-confirm ' + p.preview.token); if (!c.ok) throw Error(JSON.stringify(c));
    await renderObjects();
  });
}
async function generate(page, spec) {
  const row = `.object-row[data-kind="boundary"][data-id="${spec.boundary}"]`;
  await ctl(page, row); await page.locator(row).dblclick();
  await page.waitForFunction(b => oc.focus?.t === 'face' && oc.focus.id === b, spec.boundary, {timeout: 15000});
  await ctl(page, '[data-fi-tab="prop"]'); await ctl(page, `[data-face-settings="${spec.boundary}"]`); await ctl(page, `[data-panel-fill-open="${spec.boundary}"]`);
  await choose(page, '[data-face-product-mode]', spec.mode); await page.waitForFunction(phase('ready'));
  await ctl(page, action('new')); await page.fill(field('name'), 'W1 骨架 ' + spec.key);
  await choose(page, field('corner'), 'min-min'); await choose(page, field('lengthAlong'), 'v'); await ctl(page, action('save'));
  await choose(page, field('on'), spec.boundary); await choose(page, field('panel'), '["w1-board",1]'); await choose(page, field('threshold'), spec.parameter + ':1');
  await ctl(page, field('materials'));
  await ctl(page, action('preview')); await page.waitForFunction(phase('confirmable'), null, {timeout: 30000});
  await ctl(page, action('confirm')); await page.waitForFunction(phase('committed'), null, {timeout: 30000}); await idle(page);
  await ctl(page, action('close')); await ctl(page, '#workspaceBackButton');
  await page.waitForFunction(() => !oc.focus && !oc.busy && !ReferenceWorkspace.busy, null, {timeout: 15000});
}
/* Independent native expectations: references + surfaces, never oc.skeleton. */
async function nativeExpect(page, spec) {
  return page.evaluate(async b => {
    const s = await apiRequest('surfaces'), r = await apiRequest('references');
    const host = s.surfaces.find(x => x.derived && x.sourceBoundaryId === b);
    if (!host) return null;
    const timbers = r.timbers.filter(t => t.geometry?.surface === host.id).map(t => ({id: t.id, length: t.geometry.length, A: t.geometry.A, B: t.geometry.B, dir: t.geometry.dir}));
    return {host: host.id, fillId: host.fillId, finishId: host.finishId, sourceBoundaryId: host.sourceBoundaryId, timbers};
  }, spec.boundary);
}
async function bringIntoView(page, card) {
  // Middle-button pan (shipping input), in bounded steps that stay inside #ocv;
  // aim at the upper canvas so a narrow layout's lower inspector does not cover it.
  for (let i = 0; i < 10; i++) {
    const d = await page.evaluate(sel => { const v = document.querySelector('#ocv').getBoundingClientRect(), c = document.querySelector(sel)?.getBoundingClientRect();
      if (!c) return null; const top = Math.max(v.top, 0), bottom = Math.min(v.bottom, innerHeight), tx = v.left + v.width / 2, ty = top + (bottom - top) * (innerWidth <= 900 ? 0.32 : 0.5);
      const lim = (n, m) => Math.max(-m, Math.min(m, n));
      const dx = lim(tx - (c.left + c.width / 2), v.width * 0.35), dy = lim(ty - (c.top + c.height / 2), (bottom - top) * 0.25);
      const ocv = document.querySelector('#ocv'), inside = (x, y) => { const h = document.elementFromPoint(x, y); return !!h && ocv.contains(h); };
      // Press only where the canvas itself is the hit target (toasts, lessons and panels must not swallow the pan).
      for (const fy of [0.5, 0.35, 0.65, 0.2, 0.8]) for (const fx of [0.5, 0.3, 0.7, 0.15, 0.85]) {
        const x = v.left + v.width * fx, y = top + (bottom - top) * fy;
        if (inside(x, y) && inside(Math.max(v.left + 2, Math.min(v.right - 2, x + dx)), Math.max(top + 2, Math.min(bottom - 2, y + dy))))
          return {x, y, dx: Math.max(v.left + 2, Math.min(v.right - 2, x + dx)) - x, dy: Math.max(top + 2, Math.min(bottom - 2, y + dy)) - y};
      }
      return {x: tx, y: ty, dx, dy, blocked: true}; }, card);
    if (!d) throw Error('card missing ' + card);
    if (Math.abs(d.dx) < 2 && Math.abs(d.dy) < 2) return;
    await page.mouse.move(d.x, d.y); await page.mouse.down({button: 'middle'});
    await page.mouse.move(d.x + d.dx, d.y + d.dy, {steps: 4}); await page.mouse.up({button: 'middle'});
    await page.waitForTimeout(60);
  }
}
/* Click one member with real pointer input at a point where it is the topmost hit. */
let lastMiss = null;
async function clickMember(page, card, ids) {
  lastMiss = null;
  await bringIntoView(page, card);
  for (const id of ids) {
    const point = await page.evaluate(([sel, id]) => {
      const e = document.querySelector(`${sel} [data-skeleton-timber="${id}"]`); if (!e) return null;
      const r = e.getBoundingClientRect();
      for (const f of [0.5, 0.42, 0.58, 0.35, 0.65, 0.28, 0.72]) {
        const x = r.width >= r.height ? r.left + r.width * f : r.left + r.width / 2, y = r.width >= r.height ? r.top + r.height / 2 : r.top + r.height * f;
        if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) continue;
        if (document.elementFromPoint(x, y) === e) return {x, y};
      }
      return null; }, [card, id]);
    if (!point) {
      if (id === ids[0]) lastMiss = await page.evaluate(([sel, id]) => { const e = document.querySelector(`${sel} [data-skeleton-timber="${id}"]`), r = e?.getBoundingClientRect(), v = document.querySelector('#ocv').getBoundingClientRect();
        const hit = r && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return {rect: r && [r.left, r.top, r.width, r.height].map(Math.round), canvas: [v.left, v.top, v.width, v.height].map(Math.round),
          hit: hit && (hit.id || hit.className?.baseVal || hit.className || hit.tagName), hitOwner: hit?.closest?.('[id]')?.id}; }, [card, id]);
      continue;
    }
    await page.mouse.click(point.x, point.y);
    await page.waitForTimeout(120);
    return id;
  }
  return null;
}
async function inspectorRead(page) {
  return page.evaluate(() => { const box = document.querySelector('#inspectorContent [data-skeleton-inspector]'); if (!box) return null;
    const length = box.querySelector('[data-skeleton-length]'), r = length.getBoundingClientRect();
    const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return {timber: +box.dataset.skeletonInspector, length: length.textContent, lengthValue: +length.dataset.skeletonLength,
      section: box.querySelector('[data-skeleton-section]').textContent, source: box.querySelector('[data-skeleton-source]').dataset.skeletonSource,
      noBatchRow: !box.querySelector('[data-skeleton-batch]') && !/生成批次|配方版本/.test(document.querySelector('#inspectorContent').textContent), readable: r.width > 0 && r.height > 0 && !!hit && (hit === length || length.contains(hit))}; });
}
async function observe(page, spec, label) {
  const native = await nativeExpect(page, spec), prefix = `${spec.key}_${label}`;
  check(prefix + '_NATIVE_HOST', !!native && native.timbers.length === spec.members, native && {host: native.host, count: native.timbers.length});
  if (!native) return;
  await closeLeft(page);
  for (const [kind, id] of [['boundary', spec.boundary], ['placement', native.host]]) {
    const card = `.ocard[data-kind="${kind}"][data-id="${id}"]`;
    const drawn = await page.evaluate(sel => [...document.querySelectorAll(`${sel} [data-skeleton-timber]`)].map(e => +e.dataset.skeletonTimber).sort((a, b) => a - b), card);
    check(`${prefix}_${kind.toUpperCase()}_CARD_DRAWS_ALL`, JSON.stringify(drawn) === JSON.stringify(native.timbers.map(t => t.id).sort((a, b) => a - b)), {drawn: drawn.length, native: native.timbers.length});
    const order = [...native.timbers].sort((a, b) => b.length - a.length).map(t => t.id);
    const before = await dump(page);
    const clicked = await clickMember(page, card, order);
    if (clicked == null) await page.screenshot({path: path.join(OUT, `miss-${prefix}-${kind}.png`)}).catch(() => {});
    const got = clicked == null ? null : await inspectorRead(page), want = native.timbers.find(t => t.id === clicked);
    if (clicked == null) console.log('W1_MISS ' + JSON.stringify({prefix, kind, lastMiss}));
    check(`${prefix}_${kind.toUpperCase()}_CLICK_LENGTH`, !!got && !!want && got.timber === clicked && got.lengthValue === want.length && got.length === `${want.length} mm` && got.readable, {clicked, got, want});
    check(`${prefix}_${kind.toUpperCase()}_SECTION`, !!got && !!want && got.section === `${want.A} × ${want.B} mm`, got && {section: got.section, want: want && [want.A, want.B]});
    check(`${prefix}_${kind.toUpperCase()}_SOURCE_CHAIN`, !!got && got.source === `timber:${clicked}>placement:${native.host}>panel-fill:${native.fillId}>finish-surface:${native.finishId}>boundary:${native.sourceBoundaryId}` && got.noBatchRow, got && got.source);
    if (clicked == null) { check(`${prefix}_${kind.toUpperCase()}_READONLY`, false, 'no member clicked; Delete not attempted'); continue; }
    await page.keyboard.press('Delete'); await page.waitForTimeout(150);
    const settled = await idle(page, 5000).then(() => true, () => false);
    check(`${prefix}_${kind.toUpperCase()}_READONLY`, settled && await dump(page) === before && !!await page.$(card), {settled});
    if (!settled) throw Error('W1 app stayed busy after Delete on a read-only member');
    if (kind !== 'boundary') continue;
    // D16 decision A: count and member list live inside the existing 「詳細資料」
    // (#mainFaceTechnicalDetails); there is no separate resident skeleton block.
    const placement = await page.evaluate(n => { const box = document.querySelector('#inspectorContent [data-skeleton-list]');
      const tech = box?.closest('#mainFaceTechnicalDetails'), count = box?.querySelector('[data-skeleton-count]');
      const resident = [...document.querySelectorAll('#inspectorContent .inspector-block')].filter(b => !b.matches('[data-skeleton-inspector]') &&
        !b.querySelector('#mainFaceTechnicalDetails') && /確認後骨架/.test(b.textContent));
      return {inTechnical: !!tech, count: count && +count.dataset.skeletonCount, expected: n, resident: resident.length}; }, native.timbers.length);
    check(`${prefix}_LIST_IN_TECHNICAL_DETAILS`, placement.inTechnical && placement.count === placement.expected && placement.resident === 0, placement);
    // Member list: opened through the real 「詳細資料」 summary, picking a member keeps it open.
    // The open state is kept across re-renders, so only a closed list needs its summary.
    if (!await page.evaluate(() => document.querySelector('#inspectorContent #mainFaceTechnicalDetails')?.open))
      await ctl(page, `#inspectorContent #mainFaceTechnicalDetails > summary`);
    const other = native.timbers.map(t => t.id).find(t => t !== clicked);
    await ctl(page, `#inspectorContent [data-skeleton-member="${other}"]`);
    const list = await page.evaluate(() => ({open: !!document.querySelector('#inspectorContent [data-skeleton-list]')?.closest('#mainFaceTechnicalDetails')?.open,
      picked: +document.querySelector('#inspectorContent [data-skeleton-inspector]')?.dataset.skeletonInspector}));
    check(`${prefix}_LIST_PICK_KEEPS_OPEN`, list.open && list.picked === other, list);
    // Existing controls stay visible, scrollable-to and clickable (位置與朝向, 外環邊 · 尺寸確認).
    const reach = [];
    for (const sel of ['#inspectorContent details.ib-row > summary', '#inspectorContent .edge-list button, #inspectorContent .edge-list input']) {
      const loc = page.locator(sel).first();
      await loc.scrollIntoViewIfNeeded().catch(() => {});
      reach.push(await page.evaluate(sel => { const e = document.querySelector(sel); if (!e) return {sel, found: false};
        const r = e.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return {sel, found: true, visible: r.width > 0 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight, hit: !!hit && (hit === e || e.contains(hit))}; }, sel));
    }
    check(`${prefix}_EXISTING_CONTROLS_REACHABLE`, reach.every(r => r.found && r.visible && r.hit), reach);
    // Selecting another object and coming back must not resurrect the old pick.
    await ctl(page, `.object-row[data-kind="placement"][data-id="${native.host}"]`);
    await ctl(page, `.object-row[data-kind="boundary"][data-id="${spec.boundary}"]`);
    await closeLeft(page);
    check(`${prefix}_RESELECT_CLEARS_PICK`, !await page.$('#inspectorContent [data-skeleton-inspector]'), null);
  }
  return native;
}

(async () => {
  const running = await service('scale'), env = await browser('scale');
  const page = env.page;
  const fixture = path.resolve(arg('fixture', 'house500.gcanvas'));
  const box = '#inspectorContent [data-skeleton-inspector]';
  const times = [];
  try {
    await page.goto(running.url); await ready(page);
    await ctl(page, '#fileMenuBtn');
    const [chooser] = await Promise.all([page.waitForEvent('filechooser', {timeout: 15000}), ctl(page, '#btnOpenProject')]);
    await chooser.setFiles(fixture);
    await page.waitForFunction(() => !ReferenceWorkspace.busy && ReferenceWorkspace.context().provenance?.kind === 'file', null, {timeout: 30000});
    await idle(page);
    const before = await dump(page);
    check('W1_SCALE_EXACTLY_500_NATIVE_TIMBERS', before.split(/\r?\n/).filter(line => /^timber /.test(line)).length === 500);
    await closeLeft(page);
    await page.keyboard.press('f');
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
    const hosts = await page.evaluate(async () => {
      const [s, r] = await Promise.all([apiRequest('surfaces'), apiRequest('references')]);
      if (!s.ok || !r.ok) throw Error('W1_SCALE_NATIVE_READ');
      return s.surfaces.filter(host => host.derived && host.sourceBoundaryId).map(host => {
        const rows = r.timbers.filter(row => row.geometry?.surface === host.id).map(row => ({id:row.id, ...row.geometry}));
        return {host, rows};
      }).filter(owner => owner.rows.length);
    });
    check('W1_SCALE_CONFIRMED_DERIVED_SOURCE_EXISTS', hosts.length > 0, hosts.map(o=>[o.host.id,o.rows.length]));
    for (const {host, rows} of hosts) {
      const want = rows.map(x=>x.id).sort((a,b)=>a-b);
      for (const [kind,id] of [['boundary',host.sourceBoundaryId],['placement',host.id]]) {
        const card = '.ocard[data-kind="' + kind + '"][data-id="' + id + '"]';
        const selector = card + ' [data-skeleton-timber]';
        for (let sample=1; sample<=3; sample++) {
          // Each measured pointer event is one ordinary click, independent of
          // the previous sample's double-click window.
          await page.keyboard.press('Escape');
          const render = await page.evaluate(async () => {
            const from = performance.now();
            if (!await renderObjects()) throw Error('W1_SCALE_RENDER_REFUSED');
            await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
            return performance.now() - from;
          });
          const gotIds = await page.locator(selector).evaluateAll(e=>e.map(n=>Number(n.dataset.skeletonTimber)).sort((a,b)=>a-b));
          const label = kind+'-'+id+'-'+sample;
          check('W1_SCALE_ALL_NATIVE_MEMBERS_DRAWN_'+label, JSON.stringify(gotIds)===JSON.stringify(want), [gotIds.length,want.length]);
          await bringIntoView(page, card);
          for (let wheel=0; wheel<16 && await page.evaluate(() => oc.zoom < 0.85); wheel++) {
            const r=await page.locator(card).boundingBox();
            if (!r) throw Error('W1_SCALE_CARD_REQUIRED '+card);
            await page.mouse.move(r.x+r.width/2,r.y+r.height/2);
            await page.mouse.wheel(0,-120);
            await page.evaluate(() => new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
          }
          await bringIntoView(page, card);
          const hit = await page.evaluate(sel => {
            const started = performance.now();
            for (const n of document.querySelectorAll(sel)) {
              const r = n.getBoundingClientRect();
              for (const f of [.5,.42,.58,.35,.65,.28,.72]) {
                const x = r.left + r.width*(r.width>=r.height?f:.5);
                const y = r.top + r.height*(r.height>r.width?f:.5);
                if (document.elementFromPoint(x,y)===n) return {x,y,id:Number(n.dataset.skeletonTimber),hitMs:performance.now()-started};
              }
            }
            return null;
          },selector);
          const placement = await page.evaluate(sel => {
            const node=document.querySelector(sel), canvas=document.querySelector('#ocv');
            return {card:node?.getBoundingClientRect()?.toJSON(),canvas:canvas?.getBoundingClientRect()?.toJSON(),zoom:oc.zoom};
          },card);
          check('W1_SCALE_TRUSTED_HIT_POINT_'+label, !!hit,{placement,render});
          if (!hit) throw Error('W1_SCALE_NO_REACHABLE_TIMBER '+label);
          await page.evaluate(() => {
            window.__w1Scale = {};
            document.addEventListener('pointerdown',e=> {
              window.__w1Scale = {start:performance.now(),trusted:e.isTrusted,id:Number(e.target.dataset?.skeletonTimber)};
            },{capture:true,once:true});
          });
          await page.mouse.click(hit.x, hit.y);
          try {
            await page.waitForFunction(([sel,id])=>Number(document.querySelector(sel)?.dataset.skeletonInspector)===id&&window.__w1Scale.trusted&&window.__w1Scale.id===id,[box,hit.id],{timeout:15000});
          } catch (error) {
            const result=await page.evaluate(sel=>({probe:window.__w1Scale,focus:oc.focus,pick:oc.skeletonPick,inspector:document.querySelector(sel)?.dataset.skeletonInspector}),box);
            throw Error('W1_SCALE_PICK_REQUIRED '+JSON.stringify({label,hit,result}),{cause:error});
          }
          const clickToInspector = await page.evaluate(()=>performance.now()-window.__w1Scale.start);
          const details = await inspectorRead(page), expected = rows.find(row=>row.id===hit.id);
          const source = ['timber:'+hit.id,'placement:'+host.id,'panel-fill:'+host.fillId,'finish-surface:'+host.finishId,'boundary:'+host.sourceBoundaryId].join('>');
          check('W1_SCALE_VISIBLE_NATIVE_LENGTH_AND_SOURCE_'+label, !!details&&details.timber===hit.id&&details.readable&&details.lengthValue===expected.length&&details.source===source&&details.noBatchRow, {details,expected});
          times.push({width:WIDTH,height:HEIGHT,label,worldTimbers:500,count:want.length,renderThroughTwoFramesMs:render,hitTestMs:hit.hitMs,clickToInspectorObservedMs:clickToInspector});
        }
      }
    }
    check('W1_SCALE_READ_ONLY', await dump(page)===before&&env.errors.length===0,env.errors);
  } catch(error) {
    check('W1_SCALE_RUN_COMPLETED',false,String(error?.stack||error));
    await page.screenshot({path:path.join(OUT,'failure.png')}).catch(()=>{});
  } finally {
    await env.context.close().catch(()=>{});
    running.child.kill();
  }
  const result={schema:'stage-one-w1-scale/1',viewport:[WIDTH,HEIGHT],fixture,results,times,failed};
  fs.writeFileSync(path.join(OUT,'scale-result.json'),JSON.stringify(result,null,2)+'\n');
  console.log('W1_SCALE_TIMING '+JSON.stringify(times));
  process.exit(failed?1:0);
})();
