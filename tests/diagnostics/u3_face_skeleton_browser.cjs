/* U3 author-side runner for the SAME P5193 module submitted to canvas CI.
 * This is not a formal CI receipt. Starts its own dedicated fresh local service:
 * GEOMETRY_BRIDGE=/tmp/current-bridge OUT=/tmp/u3-browser \
 *   GEOMETRY_CHROME=/usr/bin/chromium node tests/diagnostics/u3_face_skeleton_browser.cjs
 * Or GEOMETRY_TEST_URL may identify a dedicated service in the same namespace.
 * Browser launch/setup errors never count as a named product assertion red.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const net = require('node:net');
const {spawn} = require('node:child_process');
const {chromium} = require('playwright');
const run = require('../../geometry-web/canvas_sections/P5193.js');
const ROOT = path.resolve(__dirname, '..', '..');
const OUT = process.env.OUT && path.resolve(process.env.OUT);
let URL = process.env.GEOMETRY_TEST_URL;
if (!OUT || (!URL && !process.env.GEOMETRY_BRIDGE)) throw Error('OUT and GEOMETRY_BRIDGE (or dedicated GEOMETRY_TEST_URL) are required');
if (URL && !['127.0.0.1', 'localhost', '[::1]'].includes(new global.URL(URL).hostname))
  throw Error('GEOMETRY_TEST_URL must name the dedicated local test service');
if (OUT === ROOT || OUT.startsWith(ROOT + path.sep)) throw Error('OUT must be outside the checkout');
fs.mkdirSync(OUT, {recursive: true});
const output = path.join(OUT, 'result.json');
if (fs.existsSync(output)) throw Error('Refusing to overwrite prior evidence: ' + output);
const sha = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const report = {schema: 'u3-face-skeleton-browser/1', formalEvidence: false, executed: false,
  startedAt: new Date().toISOString(), root: ROOT, url: URL,
  sourceSha256: {module: sha(path.join(ROOT, 'geometry-web/canvas_sections/P5193.js')),
    app: sha(path.join(ROOT, 'geometry-web/app.js')),
    referenceWorkspace: sha(path.join(ROOT, 'geometry-web/reference-workspace.js')),
    canvasContextMenu: sha(path.join(ROOT, 'geometry-web/canvas-context-menu.js')),
    faceContextMenu: sha(path.join(ROOT, 'geometry-web/face-context-menu.js')),
    timberEdit: sha(path.join(ROOT, 'geometry-web/timber-edit.js')),
    webBridge: sha(path.join(ROOT, 'geometry-web/web_bridge.c'))}, checks: [], errors: [], dialogs: [], screenshots: []};
const save = () => fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
const bounded = (promise, milliseconds, label) => {
  let timer;
  return Promise.race([promise, new Promise((_, reject) => {
    timer = setTimeout(() => reject(Error(label + ' timed out after ' + milliseconds + 'ms')), milliseconds);
  })]).finally(() => clearTimeout(timer));
};
let browser, page, service, expectedDialog, cdp;
(async () => {
  if (!URL) {
    const port = await new Promise((resolve, reject) => {
      const server = net.createServer(); server.once('error', reject);
      server.listen(0, '127.0.0.1', () => {const port = server.address().port; server.close(() => resolve(port));});
    });
    const log = fs.openSync(path.join(OUT, 'service.log'), 'w');
    const feedback = path.join(OUT, 'feedback'); fs.mkdirSync(feedback, {recursive: true});
    service = spawn('python3', ['-B', path.join(ROOT, 'geometry-web/serve.py'), String(port)], {
      cwd: ROOT, env: {...process.env, GEOMETRY_BRIDGE: process.env.GEOMETRY_BRIDGE,
        GEOMETRY_BRIDGE_EXECUTABLE: process.env.GEOMETRY_BRIDGE, GEOMETRY_ISOLATED_SERVICE: '1',
        GEOMETRY_FEEDBACK_DIR: feedback}, stdio: ['ignore', log, log]});
    fs.closeSync(log); URL = 'http://127.0.0.1:' + port + '/'; report.url = URL;
    let ready = false;
    const serviceDeadline = Date.now() + 15000;
    while (Date.now() < serviceDeadline) {
      if (service.exitCode !== null) throw Error('Dedicated service exited with ' + service.exitCode);
      try {const r = await fetch(new global.URL('/runtime', URL), {signal: AbortSignal.timeout(1000)}); if (r.ok) {ready = true; break;}} catch (_) {}
      await new Promise(resolve => setTimeout(resolve, 250));
    }
    if (!ready) throw Error('Dedicated service did not become ready in 15 seconds');
  }
  const runtime = await (await fetch(new global.URL('/runtime', URL), {signal: AbortSignal.timeout(15000)})).json();
  report.runtime = runtime;
  if (runtime.fresh !== true || runtime.root !== ROOT) throw Error('Fresh runtime/root verification failed: ' + JSON.stringify(runtime));
  browser = await chromium.launch({headless: true,
    ...(process.env.GEOMETRY_CHROME ? {executablePath: process.env.GEOMETRY_CHROME} : {}),
    args: ['--no-sandbox']});
  report.browserVersion = browser.version();
  const context = await browser.newContext({viewport: {width: 1400, height: 1000}});
  page = await context.newPage();
  page.on('pageerror', error => report.errors.push(String(error)));
  page.on('dialog', async dialog => {
    // Same narrowly authorized own-test-project departure as cdp_test.js.
    const exact = expectedDialog && dialog.type() === expectedDialog.type && dialog.message() === expectedDialog.message;
    const allowed = exact ? expectedDialog.accept : dialog.type() === 'confirm' &&
      /目前專案有尚未保存的變更|只能在本次工作階段修改數字的形狀特徵/.test(dialog.message());
    if (exact) expectedDialog.seen = true;
    report.dialogs.push({type: dialog.type(), message: dialog.message(), accepted: allowed});
    if (allowed) await dialog.accept();
    else {if (!exact) report.errors.push('Unexpected native dialog: ' + dialog.type() + ' ' + dialog.message()); await dialog.dismiss();}
  });
  cdp = await context.newCDPSession(page);
  const send = (method, params = {}) => {
    report.lastCommand = {method, params};
    return bounded(cdp.send(method, params), 15000, 'CDP ' + method);
  };
  const eval_ = async expression => {
    const value = await send('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true});
    if (value.exceptionDetails) throw Error(value.exceptionDetails.exception?.description || value.exceptionDetails.text);
    return value.result.value;
  };
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const click = async (x, y) => {
    await send('Input.dispatchMouseEvent', {type: 'mouseMoved', x, y, button: 'none'});
    await send('Input.dispatchMouseEvent', {type: 'mousePressed', x, y, button: 'left', clickCount: 1});
    await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x, y, button: 'left', clickCount: 1});
  };
  const waitForUI = async (expression, timeout = 15000) => {
    const deadline = Date.now() + timeout;
    do { if (await eval_(expression)) return; await sleep(40); } while (Date.now() < deadline);
    throw Error('UI condition timed out at ' + timeout + 'ms: ' + expression);
  };
  const expectNativeDialog = async (action, expected) => {
    if (expectedDialog) throw Error('A native dialog expectation is already pending');
    const row = {type: 'confirm', ...expected, seen: false}; expectedDialog = row;
    try {await action(); if (!row.seen) throw Error('Expected native dialog did not appear: ' + row.message);}
    finally {expectedDialog = null;}
  };
  const makeCheck = (options = {}) => (name, ok, detail) => {
    const row = {name: (options.prefix || '') + name, ok: ok === true,
      ...(detail === undefined ? {} : {detail})};
    report.checks.push(row); save();
    console.log(row.name + ' ' + (row.ok ? '✓' : '✗') + ' ' + (detail === undefined ? '' : JSON.stringify(detail)));
    if (!row.ok && options.throwOnFail) {
      const error = Error(row.name); error.u3Assertion = true; throw error;
    }
  };
  await page.goto(URL);
  await waitForUI("typeof connection !== 'undefined' && connection.phase === 'ready' && !oc.busy && !ReferenceWorkspace.busy");
  report.page = {url: page.url(), title: await page.title()};
  report.executed = true;
  await run({send, eval_, sleep, click, waitForUI, makeCheck, expectNativeDialog, exceptionCount: () => report.errors.length,
    capture: async name => {
      const file = path.join(OUT, name + '.png');
      // Playwright's screenshot helper restores its context viewport and can
      // silently undo CDP mobile emulation. Capture the active CDP viewport.
      const viewport = await eval_('({width:innerWidth,height:innerHeight})');
      const expectedWidth = Number(name.split('-').at(-1));
      if (viewport.width !== expectedWidth) throw Error('Viewport changed before ' + name + ': ' + JSON.stringify(viewport));
      const shot = await send('Page.captureScreenshot', {format: 'png', fromSurface: true, captureBeyondViewport: false});
      const bytes = Buffer.from(shot.data, 'base64'); fs.writeFileSync(file, bytes);
      const dimensions = {width: bytes.readUInt32BE(16), height: bytes.readUInt32BE(20)};
      (report.screenshotDetails ||= []).push({file, viewport, dimensions});
      report.screenshots.push(file); save();
      if (dimensions.width !== viewport.width || dimensions.height !== viewport.height)
        throw Error('Screenshot dimensions do not match active viewport: ' + JSON.stringify({viewport, dimensions}));
    }});
  report.finalRuntime = await (await fetch(new global.URL('/runtime', URL), {signal: AbortSignal.timeout(5000)})).json();
  if (report.finalRuntime.fresh !== true || report.finalRuntime.version !== runtime.version)
    throw Error('Runtime changed during this browser run: ' + JSON.stringify(report.finalRuntime));
  report.completed = true;
})().catch(async error => {
  report.error = String(error.stack || error);
  if (error.cause) report.cause = {message: String(error.cause), code: error.cause.code, address: error.cause.address, port: error.cause.port};
  report.failureKind = error.u3Assertion ? 'named-product-assertion' : report.executed ? 'execution-or-entry' : 'environment-or-setup';
  save(); console.error(error);
  if (cdp && /CDP .* timed out/.test(String(error))) {
    cdp.on('Debugger.paused', event => {report.pausedFrames = event.callFrames.map(frame => ({
      functionName: frame.functionName, url: frame.url, location: frame.location})); save();});
    try {
      await bounded(cdp.send('Debugger.enable'), 3000, 'diagnostic debugger enable');
      await bounded(cdp.send('Debugger.pause'), 3000, 'diagnostic debugger pause');
    } catch (diagnosticError) {report.diagnosticError = String(diagnosticError); save();}
  }
  if (page) {
    try {
      const file = path.join(OUT, 'failure.png');
      const shot = await bounded(cdp.send('Page.captureScreenshot', {format: 'png', fromSurface: true, captureBeyondViewport: false}), 5000, 'failure screenshot');
      fs.writeFileSync(file, Buffer.from(shot.data, 'base64')); report.screenshots.push(file);
    } catch (_) {}
  }
  process.exitCode = 1;
}).finally(async () => {
  if (browser) await browser.close();
  if (service) service.kill();
  report.passed = report.checks.filter(row => row.ok).length;
  report.failed = report.checks.filter(row => !row.ok).length;
  report.endedAt = new Date().toISOString(); save();
  console.log('U3_BROWSER_RESULT ' + JSON.stringify({executed: report.executed, completed: !!report.completed,
    passed: report.passed, failed: report.failed, failureKind: report.failureKind || null}));
});
