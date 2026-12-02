#!/usr/bin/env node
'use strict';
// Independent 18-7 driver. Historical walk_flow.js and results stay untouched.
const fs = require('node:fs'), path = require('node:path');
const {execFileSync} = require('node:child_process');
const J = require('./helpers/judge.js'), P = require('./helpers/pointer.js');
const root = path.resolve(__dirname, '../../..');
const L = require(path.join(root, 'evidence/e2e-flow-20261128/scripts/lib.js'));
const {panCardIntoView} = require(path.join(root, 'geometry-web/derived_host_workflow_test.js'));
const width = Number(process.env.WIDTH || 1400);
if (![1400, 390].includes(width)) throw Error('WIDTH must be 1400 or 390');
const out = path.resolve(process.env.OUT || path.join(root, 'tmp/b187-browser', String(width)));
if (/[/\\]evidence[/\\]/.test(out) || fs.existsSync(path.join(out, 'walk_regression.result.json'))) throw Error('Use fresh independent OUT; do not overwrite evidence or prior runs');
fs.mkdirSync(out, {recursive: true}); process.env.OUT = out;
const fixture = path.resolve(process.env.FLOW_A || path.join(__dirname, 'fixtures', `flow-A-${width}.gcanvas`));
const bytes = fs.readFileSync(fixture), expected = J.FIXTURES[width];
if (bytes.length !== expected.bytes || J.sha(bytes) !== expected.sha256) throw Error('R187_FLOW_A_SOURCE_BYTES');
const expectedScene = execFileSync(process.env.PYTHON || 'python3', ['-c', 'import sys,zipfile;sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read("world.scene"))', fixture], {encoding: 'utf8'});
const R = {schema: 'b187-browser-regression/1', base: J.BASE, width,
  fixture: {source: J.SOURCE, sourcePath: `evidence/stage1-main-20261202/main-16f64b65/flow-A-${width}.gcanvas`, sha256: J.sha(bytes), bytes: bytes.length, scene: expectedScene},
  steps: [], errors: [], browser: {executed: false},
  appURL: process.env.APP_URL || 'http://localhost:18881/', sourceRoot: root,
  gitHead: execFileSync('git', ['rev-parse', 'HEAD'], {cwd: root, encoding: 'utf8'}).trim(),
  sourceHashes: Object.fromEntries(['geometry-web/app.js', 'geometry-web/boundary-pair-workspace.js',
    'evidence/e2e-flow-20261128/scripts/lib.js', 'tests/diagnostics/b187/walk_regression.js',
    'tests/diagnostics/b187/helpers/judge.js', 'tests/diagnostics/b187/helpers/pointer.js',
    'tests/diagnostics/b187/helpers/run_local.py']
    .map(file => [file, J.sha(fs.readFileSync(path.join(root, file)))]))};
let S;
const field = name => `[data-ft-field="${name}"]`, action = name => `[data-ft-action="${name}"]`;
const wait = (expression, timeout = 20000) => S.p.waitForFunction(expression, null, {timeout});
const read = (expression, argument) => S.p.evaluate(expression, argument);
const text = selector => read(sel => {const e = document.querySelector(sel); return e ? String(e.innerText ?? e.textContent ?? '').replace(/\s+/g, ' ').trim() : null;}, selector);
const visibleText = (selector, contains = '') => read(({sel, contains}) => {
  const e = [...document.querySelectorAll(sel)].find(n => n.textContent.includes(contains)); if (!e) return {text: null, visible: false};
  const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  let visible = r.width > 0 && r.height > 0 && r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && !e.closest('[hidden],[inert]');
  for (let n = e; n; n = n.parentElement) {const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) visible = false;}
  const hit = visible && document.elementFromPoint(x, y);
  return {text: String(e.innerText ?? e.textContent ?? '').replace(/\s+/g, ' ').trim(), visible: !!(visible && hit && (hit === e || e.contains(hit)))};
}, {sel: selector, contains});
async function click(selector, options = {}) {
  if (!options.noReveal) await L.reveal(S, selector);
  const proof = await P.clickWithProof(S, selector, options);
  R.steps.push({action: 'trusted-click', selector, proof});
  if (!(options.canvas ? P.passedCanvas(proof) : P.passed(proof))) throw Error('R187_TRUSTED_POINTER ' + selector + ' ' + JSON.stringify(proof));
  await L.sleep(options.wait ?? 300); return proof;
}
async function snapshot() {
  const checkpoint = await L.checkpoint(S), refs = await L.q(S, 'references');
  if (!refs?.ok || !Array.isArray(refs.timbers) || !Array.isArray(refs.guides)) throw Error('R187_NATIVE_REFERENCE_READ');
  return {...checkpoint, hist: {undo: checkpoint.undo, redo: checkpoint.redo}, timbers: refs.timbers.length, guides: refs.guides.length};
}
async function side(which, open, workspace = false) {
  const currently = await read(which => document.body.classList.contains('drawer-' + which + '-open'), which);
  if (width > 900) return;
  // Narrow composition uses the selected object's bottom sheet. Its right
  // drawer toggle is hidden; some selection modes still open a dismissible drawer.
  if (!workspace && which === 'right' && await read(() => document.body.classList.contains('canvas-composition'))) {
    if (!open && currently) await L.key(S, 'Escape');
    return;
  }
  if (currently === open) return;
  await L.click(S, '#' + (workspace ? 'workspaceToggle' : 'toggle') + (which === 'right' ? 'Right' : 'Left'), {wait: 700});
}
async function ordinary() {
  if (await read(() => !!oc.focus)) await L.click(S, '#workspaceBackButton', {wait: 1500});
  await wait('!oc.focus && !oc.busy && !ReferenceWorkspace.busy');
  await side('right', false); await side('left', false);
}
async function selectRow(kind, id) {
  await side('right', false); await side('left', true);
  const proof = await click(`.object-row[data-kind="${kind}"][data-id="${id}"]`);
  await side('left', false); await side('right', false); await L.lesson(S); return proof;
}
async function panCard(selector) {
  await panCardIntoView({send: (method, params) => S.cdp.send(method, params), read: expression => read(expression), ctl: selector => L.click(S, selector)}, selector);
  if (width !== 390) return;
  // The desktop pan centers the card in the whole SVG. On a phone the sheet
  // covers its lower half, so finish with a real pan in the exposed area.
  const drag = await read(selector => {
    const sheet = document.querySelector('.canvas-has-inspector .sidebar-right');
    if (!sheet) return null;
    const svg = document.querySelector('#ocv'), view = svg.getBoundingClientRect();
    const card = document.querySelector(selector).getBoundingClientRect();
    const top = Math.max(0, view.top) + 12, bottom = Math.min(innerHeight, sheet.getBoundingClientRect().top) - 12;
    const dy = (top + bottom - card.top - card.bottom) / 2;
    if (Math.abs(dy) < 1) return null;
    const y = (Math.max(top, top - dy) + Math.min(bottom, bottom - dy)) / 2;
    for (const fraction of [.15, .85, .5, .3, .7]) {
      const x = view.left + view.width * fraction, hit = document.elementFromPoint(x, y);
      if (y >= top && y <= bottom && y + dy >= top && y + dy <= bottom &&
          hit && svg.contains(hit) && !hit.closest('button, input, .card-enter, [role="button"]')) return {x, y, dy};
    }
    throw Error('R187_MOBILE_CANVAS_PAN_UNREACHABLE');
  }, selector);
  if (drag) {
    await L.mouse(S, 'mousePressed', drag.x, drag.y, {button: 'middle', buttons: 4, clickCount: 1});
    try {await L.mouse(S, 'mouseMoved', drag.x, drag.y + drag.dy, {button: 'middle', buttons: 4});}
    finally {await L.mouse(S, 'mouseReleased', drag.x, drag.y + drag.dy, {button: 'middle', clickCount: 1});}
    await read(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  }
}
async function enterFace(id) {
  if (await read(id => oc.focus?.t === 'face' && oc.focus.id === id, id)) return;
  await ordinary(); await selectRow('boundary', id);
  // The selected boundary also offers a visible enter button in its inspector.
  // A card's hover-only action can be covered by another card or drawer.
  await side('right', true);
  await click('#inspEnter', {wait: 1500});
  await wait(`oc.focus?.t === 'face' && oc.focus.id === ${id}`); await L.lesson(S);
}
async function ensureFaceRight(selector) {if (!(await L.visible(S, selector))) await side('right', true, true);}
async function pickMode(mode) {
  for (let i = 0; i < 6; i++) {
    const state = await S.p.$eval('[data-face-product-mode]', (select, mode) => ({current: select.selectedIndex, desired: [...select.options].findIndex(o => o.value === mode)}), mode);
    if (state.desired < 0) throw Error('R187_MISSING_FRAMING_MODE');
    if (state.current === state.desired) return;
    await L.click(S, '[data-face-product-mode]'); await L.key(S, 'Escape'); await L.key(S, state.current < state.desired ? 'ArrowDown' : 'ArrowUp');
    await wait('!!document.querySelector("[data-face-product-mode]:not(:disabled)")'); await L.sleep(1500);
  }
  throw Error('R187_FRAMING_MODE_NOT_REACHED');
}
async function openFraming(id) {
  await enterFace(id); await ensureFaceRight('[data-fi-tab="prop"]');
  await L.click(S, '[data-fi-tab="prop"]', {wait: 500}); await L.click(S, '[data-face-settings]', {wait: 500});
  await L.click(S, '[data-panel-fill-open]', {wait: 1500});
  await wait('!!document.querySelector("[data-face-product-mode]:not(:disabled)")'); await pickMode('framing-fixed');
  await wait('document.querySelector("[data-ft-status]")?.dataset.ftStatus === "ready"');
}
async function chooseRecipe(on) {
  // Saving intent is independent history. Baseline is AFTER this source write.
  await L.fill(S, field('name'), '18-7 真流程骨架');
  for (const [key, value] of Object.entries({panelWidth: 915, panelLength: 1830, gap: 2, timberWidth: 27, timberDepth: 33, maxSecondarySpacing: 367})) {
    await L.fill(S, field('defaults.' + key), String(value));
  }
  await L.pick(S, field('corner'), 'min-min'); await L.pick(S, field('lengthAlong'), 'v');
  await click(action('save'), {wait: 1500});
  const choices = await S.p.$$eval(field('on') + ' option', options => options.map(o => o.value));
  let chosen;
  if (on === 'existing') {
    const matches = choices.filter(v => /^existing:1:2:\d+:1$/.test(v));
    if (matches.length !== 1) throw Error('R187_EXISTING_FLOW_A_CHAIN');
    chosen = matches[0];
  } else chosen = String(on);
  if (!choices.includes(chosen)) throw Error('R187_SOURCE_CHOICE ' + chosen);
  await L.pick(S, field('on'), chosen);
  if (on !== 'existing') {
    const panels = await S.p.$$eval(field('panel') + ' option', options => options.map(o => o.value).filter(Boolean));
    if (panels.length !== 1) throw Error('R187_EXACT_FLOW_A_PANEL');
    await L.pick(S, field('panel'), panels[0]); await L.pick(S, field('threshold'), '1:1');
  }
  await L.check(S, field('materials'), true);
}
async function preview() {
  const proof = await click(action('preview'));
  await wait('["confirmable","rejected"].includes(document.querySelector("[data-ft-status]")?.dataset.ftStatus)', 40000);
  return {proof, phase: await read(() => document.querySelector('[data-ft-status]').dataset.ftStatus),
    status: await text('[data-ft-status]'), rows: await S.p.$$eval('[data-ft-member-row]', rows => rows.length)};
}
async function confirm() {
  const proof = await click(action('confirm'));
  await wait('document.querySelector("[data-ft-status]")?.dataset.ftStatus === "committed"', 40000);
  await L.sleep(1500); return proof;
}
async function closeFraming() {await click(action('close')); await ordinary();}
async function uiCommand(command) {
  await ordinary();
  if (width === 390) {
    // The canvas sheet can cover the command field. The shipping ":" shortcut
    // opens it and focuses the actual input without tapping through the sheet.
    const colon = {key: ':', code: 'Semicolon', modifiers: 8, windowsVirtualKeyCode: 186};
    await S.cdp.send('Input.dispatchKeyEvent', {type: 'keyDown', ...colon, text: ':'});
    await S.cdp.send('Input.dispatchKeyEvent', {type: 'keyUp', ...colon});
    await wait('document.activeElement === document.getElementById("cmd")');
    await L.ctrl(S, 'a'); await L.key(S, 'Backspace'); await L.typeText(S, command);
  } else {
    if (!(await L.visible(S, '#cmd'))) await L.click(S, '#cmdToggle');
    await L.fill(S, '#cmd', command); await L.click(S, '#cmd');
  }
  const ready = await read(command => document.activeElement === document.getElementById('cmd') &&
    document.activeElement.value === command && !oc.busy, command);
  if (!ready) throw Error('R187_ADVANCED_COMMAND_INPUT ' + command);
  const [response] = await Promise.all([
    S.p.waitForResponse(r => new URL(r.url()).pathname === '/api' && r.request().method() === 'POST' &&
      r.request().postDataJSON()?.cmd === 'line ' + command),
    L.key(S, 'Enter')
  ]);
  const result = await response.json();
  if (!result.ok) throw Error('R187_ADVANCED_COMMAND_REJECTED ' + command + ' ' + JSON.stringify(result));
  await wait('document.getElementById("cmd").value === "" && !oc.busy');
  await L.key(S, 'Escape'); await L.sleep(1200);
  R.steps.push({action: 'advanced-command-trusted-keyboard', command});
}
async function section(name, fn, continueAfterFailure = false) {
  const step = {section: name, completed: false}; R.steps.push(step);
  try {await fn(); step.completed = true;}
  catch (error) {
    step.error = String(error.stack || error); R.errors.push({section: name, error: step.error});
    if (!continueAfterFailure) throw error;
  }
  finally {step.screen = await L.shot(S, name);}
}
async function run() {
  const endpoint = new URL(R.appURL);
  if (!['localhost', '127.0.0.1'].includes(endpoint.hostname)) throw Error('R187_USE_ISOLATED_LOCAL_RUNTIME');
  R.runtimeBefore = JSON.parse(execFileSync(process.env.PYTHON || 'python3', [path.join(root, 'geometry-web/runtime_version.py'),
    '--probe', endpoint.port || '80'], {cwd: root, encoding: 'utf8'}));
  if (R.sourceHashes['evidence/e2e-flow-20261128/scripts/lib.js'] !== 'c3715c4c20eb675c73686a527398ae429af6ccef1025013416ba4d6dd8329892') throw Error('R187_SAME_MAIN_CDP_LIBRARY');
  S = await L.start({viewport: {width, height: width === 390 ? 844 : 900}, touch: width === 390});
  R.browser = {executed: true, version: S.version};
  await section('cold', async () => {
    R.beforeOpen = await L.hist(S);
    await L.noPickers(S); S.p._accept = true;
    await L.openProject(S, fixture); S.p._accept = false;
    await wait('!oc.busy && !ReferenceWorkspace.busy'); R.cold = await snapshot();
  });
  await section('a', async () => {
    R.a = {};
    await openFraming(1); await chooseRecipe('existing'); R.a.before = await snapshot();
    const candidate = await preview();
    Object.assign(R.a, {previewClick: candidate.proof, previewPhase: candidate.phase, previewRows: candidate.rows, preview: await snapshot()});
    if (candidate.phase !== 'confirmable') throw Error('R187_INITIAL_FRAMING_REJECTED ' + candidate.status);
    R.a.confirmClick = await confirm(); R.a.confirmed = await snapshot(); await closeFraming();
    R.a.undoClick = await click('#btnUndo', {wait: 1200});
    await wait('!oc.busy && !ReferenceWorkspace.busy'); R.a.undone = await snapshot();
    R.a.redoClick = await click('#btnRedo', {wait: 1200});
    await wait('!oc.busy && !ReferenceWorkspace.busy'); R.a.redone = await snapshot();
  });
  await section('b', async () => {
    R.b = {before: await snapshot()};
    const objects = await L.q(S, 'objects'), surfaces = await L.q(S, 'surfaces'), fills = await L.q(S, 'panel-fill-read');
    R.b.host = objects.faces.find(f => f.kind === 'placement' && f.id === 2);
    R.b.surface = surfaces.surfaces.find(s => s.id === 2);
    R.b.nativeDerivedPlacement = fills.state.derivedPlacements.find(p => p.definition.id === 2);
    R.b.selectClick = await selectRow('placement', 2);
    await panCard('.ocard[data-kind="placement"][data-id="2"]');
    const card = await visibleText('.ocard[data-kind="placement"][data-id="2"] .ocard-body text', ' mm');
    await side('right', true);
    const inspector = await read(() => {
      const row = [...document.querySelectorAll('#inspectorContent .kv')].find(row => row.querySelector('span')?.textContent.trim() === '外框尺寸');
      const e = row?.querySelector('b'), r = e?.getBoundingClientRect();
      const hit = r && document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      let visible = !!r && r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight && !e.closest('[hidden],[inert]');
      for (let n = e; n; n = n.parentElement) {const s = getComputedStyle(n); if (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) === 0) visible = false;}
      return {text: e?.textContent || null, visible: !!(visible && hit && (hit === e || e.contains(hit)))};
    });
    R.b.ui = {cardText: card.text, cardVisible: card.visible, inspectorText: inspector.text, inspectorVisible: inspector.visible};
    R.b.after = await snapshot();
  });
  await section('c', async () => {
    R.c = {parameterId: 1, fieldId: 1, before: await snapshot()};
    const objects = await L.q(S, 'objects'), surfaces = await L.q(S, 'surfaces'), refs = await L.q(S, 'references');
    R.c.nativeUses = objects.parameterUses.filter(u => u.parameterId === 1);
    R.c.host = surfaces.surfaces.find(s => s.id === 2);
    R.c.timbers = refs.timbers.filter(t => t.geometry.surface === 2);
    R.c.selectClick = await selectRow('parameter', 1);
    await panCard('.ocard[data-kind="parameter"][data-id="1"]');
    const card = await visibleText('.ocard[data-kind="parameter"][data-id="1"] text', '處使用');
    await side('right', true);
    if (!(await S.p.$eval('#paramUsage', e => e.open))) await L.click(S, '#paramUsage summary');
    await L.reveal(S, '#paramUsage [data-param-use]');
    const usage = await read(() => {
      const scope = document.querySelector('#paramUsage');
      return {scopeVisible: !!scope && scope.open && !scope.closest('[hidden],[inert]'),
        rows: [...document.querySelectorAll('#paramUsage [data-param-use]')].map(e => {
          const r = e.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
          return {target: e.dataset.paramUse, text: e.textContent.trim(), visible: r.width > 0 && r.height > 0 && !!hit && (hit === e || e.contains(hit))};
        })};
    });
    R.c.ui = {cardText: card.text, cardVisible: card.visible, ...usage}; R.c.after = await snapshot();
  });
  await section('capacity', async () => {
    R.capacity = {policy: 'main-guide-capacity-16', limit: 16, requiredNewGuides: 8};
    for (const [id, x] of [[10, 4000], [20, 8000]]) {
      await uiCommand(`surface ${id} origin ${x} 0 3000 u +x v +y outline 320,320 2280,320 2280,3621 320,3621`);
      await openFraming(id); await chooseRecipe(id);
      const before = await snapshot(), candidate = await preview();
      if (id === 10) {
        if (candidate.phase !== 'confirmable' || candidate.rows !== 33) throw Error('R187_SECOND_ROOM_CAPACITY_FIXTURE');
        await confirm(); R.capacity.second = {before, after: await snapshot(), preview: candidate}; await closeFraming();
      } else Object.assign(R.capacity, {before, previewClick: candidate.proof, phase: candidate.phase, status: candidate.status,
        after: await snapshot(), confirmDisabled: await S.p.$eval(action('confirm'), e => e.disabled)});
    }
    await closeFraming();
  }, true); // Keep the capacity failure in the result and still exercise the independent draft refusal.
  await section('d', async () => {
    R.d = {};
    await enterFace(1); await ensureFaceRight('[data-fi-tab="components"]');
    await L.click(S, '[data-fi-tab="components"]'); await L.click(S, '[data-component-tab="timber"]');
    await L.pick(S, '#tbPlacementMode', 'boundary-pair');
    await wait('!!document.querySelector("#tbPair1A") && !document.querySelector("#tbPair1A").disabled');
    await L.fill(S, '#tbPair1A', '28'); await wait('BoundaryPairWorkspace.hasWork === true');
    await L.click(S, '#workspaceBackButton', {wait: 1000});
    await wait('!oc.focus && !oc.busy && !ReferenceWorkspace.busy');
    await side('right', false); await side('left', false);
    const card = '.ocard[data-kind="boundary"][data-id="1"]'; await panCard(card);
    const state = async (observe = false) => {
      const world = await snapshot();
      const result = await read(observe => {
        const root = document.querySelector('#inspectorContent');
        if (observe) {
          const probe = {root, mutations: []};
          probe.observer = new MutationObserver(records => probe.mutations.push(...records.map(r => ({type: r.type, target: r.target.nodeName, added: r.addedNodes.length, removed: r.removedNodes.length}))));
          probe.observer.observe(root, {subtree: true, childList: true, attributes: true, characterData: true});
          window.__b187InspectorProbe = probe;
        }
        return {selection: oc.selection, skeletonPick: oc.skeletonPick, focus: oc.focus, pending: BoundaryPairWorkspace.hasWork,
          on: oc.on, tool: oc.tool, drawTool: oc.drawTool, busy: oc.busy,
          toastTexts: [...document.querySelectorAll('#toastRegion .toast')].map(e => e.textContent), inspectorHTML: root?.innerHTML || null,
          form: [...document.querySelectorAll('#tbBoundaryPair input, #tbBoundaryPair select')].map(e => ({id: e.id, value: e.value, disabled: e.disabled}))};
      }, observe);
      return {...result, world};
    };
    R.d.before = await state();
    if (R.d.before.focus !== null || !R.d.before.pending || JSON.stringify(R.d.before.selection) !== JSON.stringify([{kind: 'boundary', id: 1}])) {
      throw Error('R187_D_REAL_DRAFT_PRECONDITION; function and hidden-element injections are forbidden');
    }
    const timber = await read(selector => [...document.querySelectorAll(selector + ' [data-skeleton-timber]')]
      .map(e => ({id: e.dataset.skeletonTimber, length: Math.max(e.getBoundingClientRect().width, e.getBoundingClientRect().height)}))
      .sort((a, b) => b.length - a.length)[0]?.id, card);
    if (!timber) throw Error('R187_D_NO_VISIBLE_SKELETON');
    R.d.beforeScreen = await L.shot(S, 'd-before-click');
    R.d.click = await click(`${card} [data-skeleton-timber="${timber}"]`, {noReveal: true, exact: true, canvas: true, wait: 150,
      beforePress: async () => {R.d.before = await state(true);}});
    R.d.rejectionText = await text('#toastRegion'); R.d.after = await state();
    R.d.observer = await read(() => {
      const probe = window.__b187InspectorProbe; if (!probe) return null;
      probe.mutations.push(...probe.observer.takeRecords().map(r => ({type: r.type, target: r.target.nodeName, added: r.addedNodes.length, removed: r.removedNodes.length})));
      probe.observer.disconnect(); delete window.__b187InspectorProbe;
      return {rootUnchanged: probe.root === document.querySelector('#inspectorContent'), mutations: probe.mutations};
    });
  });
}

(async () => {
  try {await run();}
  catch (error) {R.fatal = String(error.stack || error);}
  finally {
    if (S) {R.consoleErrors = S.errs; R.apiRequests = S.api; await S.b.close();}
    R.checks = J.judge(R); R.pageErrors = (R.consoleErrors || []).filter(message => message.startsWith('PAGEERR '));
    R.completed = J.complete(R.checks) && !R.fatal && R.errors.length === 0 && R.pageErrors.length === 0;
    R.negativeControls = R.completed ? J.negativeControls(R) : [];
    R.negativeControlScope = 'Observation corruption checks the judge. Product withdrawal has separate native/Node raw evidence.';
    fs.writeFileSync(path.join(out, 'walk_regression.result.json'), JSON.stringify(R, null, 2) + '\n');
    for (const row of R.checks) console.log(row.pass ? 'PASS' : 'FAIL', row.code);
    for (const control of R.negativeControls) console.log(control.targetFailed ? 'NEGATIVE_OK' : 'NEGATIVE_MISSED', control.name, control.target);
    console.log('completed=' + R.completed, 'browserExecuted=' + R.browser.executed);
    if (R.fatal) console.error(R.fatal);
    process.exitCode = R.completed && R.negativeControls.every(x => x.targetFailed) ? 0 : 1;
  }
})();
