#!/usr/bin/env node
'use strict';
// H7 階段二診斷入口：Linux、隔離服務、真 Chromium、兩寬分開保存。
// 本檔不宣告正式 canvas acceptance，也不重設使用者的既有服務。
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const net = require('node:net'), crypto = require('node:crypto');
const { spawn, spawnSync } = require('node:child_process');
const { RunJournal, EnvironmentBlocked, HarnessFailure } = require('./stage2_judge.cjs');
const ROOT = path.resolve(__dirname, '../..');
const BASE = '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf';
const WAIT_MS = 20000, START_MS = 180000, CHROME_MS = 30000;
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function bounded(operation, timeoutMs, marker) {
  let timer;
  try {
    return await Promise.race([operation, new Promise((_resolve, reject) => {
      timer = setTimeout(() => reject(new EnvironmentBlocked(marker, { timeoutMs })), timeoutMs);
    })]);
  } finally { clearTimeout(timer); }
}
const failure = error => ({ marker: error.marker || 'H7_RUNNER_UNCLASSIFIED_ERROR',
  kind: error instanceof EnvironmentBlocked || error.name === 'TimeoutError' ? 'environment-blocked' : 'harness-error',
  detail: error.detail || { name: error.name, message: error.message, stack: error.stack } });

function validateRuntime(runtime, expected) {
  if (!runtime || runtime.schema !== 'geometry-runtime/1' || runtime.fresh !== true ||
      runtime.version !== expected.version || path.resolve(runtime.root || '') !== path.resolve(expected.root) ||
      runtime.pid !== expected.pid || typeof runtime.session !== 'string' || runtime.session.length === 0) {
    throw new EnvironmentBlocked('H7_ENV_RUNTIME_IDENTITY', { expected, actual: runtime });
  }
  return runtime;
}

function makeArtifacts(outputDir, getPage) {
  const root = path.resolve(outputDir), files = new Map();
  fs.mkdirSync(path.join(root, 'screens'), { recursive: true });
  const safe = name => {
    const file = path.resolve(root, name), relative = path.relative(root, file);
    if (!relative || relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
      throw new HarnessFailure('H7_RUNNER_ARTIFACT_PATH', { name });
    }
    return file;
  };
  const recordFile = name => {
    const file = safe(name), bytes = fs.readFileSync(file), relative = path.relative(root, file).split(path.sep).join('/');
    const row = { path: relative, bytes: bytes.length, sha256: sha(bytes) };
    files.set(relative, row); return row;
  };
  return {
    recordFile,
    json(name, value) {
      const file = safe(name.endsWith('.json') ? name : name + '.json');
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, JSON.stringify(value, null, 2) + '\n'); return recordFile(file);
    },
    async screenshot(name) {
      if (!/^[A-Za-z0-9_.-]+$/.test(name)) throw new HarnessFailure('H7_RUNNER_SCREEN_NAME', { name });
      const page = getPage();
      if (!page) throw new EnvironmentBlocked('H7_ENV_SCREENSHOT_NO_PAGE');
      const file = safe(path.join('screens', name.endsWith('.png') ? name : name + '.png'));
      await page.screenshot({ path: file, fullPage: false, timeout: WAIT_MS }); return recordFile(file);
    },
    entries: () => [...files.values()].sort((a, b) => a.path.localeCompare(b.path)),
  };
}

function parseArgs(argv) {
  const parsed = { outputDir: null, widths: [1400, 390], python: process.env.PYTHON || 'python3',
    chrome: process.env.CHROME || null, negativeControl: null };
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index], value = argv[index + 1];
    if (!value) throw new HarnessFailure('H7_RUNNER_ARGUMENT', { key });
    if (key === '--out') parsed.outputDir = path.resolve(value);
    else if (key === '--width' && ['both', '1400', '390'].includes(value)) parsed.widths = value === 'both' ? [1400, 390] : [Number(value)];
    else if (key === '--python') parsed.python = value;
    else if (key === '--chrome') parsed.chrome = path.resolve(value);
    else if (key === '--negative-control' && value === 'calibration') parsed.negativeControl = value;
    else throw new HarnessFailure('H7_RUNNER_ARGUMENT', { key, value });
  }
  if (!parsed.outputDir) throw new HarnessFailure('H7_RUNNER_OUT_REQUIRED');
  return parsed;
}

function summarize(reports, widths) {
  const actual = reports.map(report => report.viewport.width);
  const valid = actual.length === widths.length && new Set(actual).size === actual.length && widths.every(width => actual.includes(width));
  const exitCode = valid ? Math.max(...reports.map(report => report.exitCode)) : 3;
  return { schema: 'geometry-stage2-summary/1', acceptance: false,
    complete: valid && exitCode === 0 && actual.includes(1400) && actual.includes(390), scopeComplete: valid && exitCode === 0,
    status: exitCode === 0 ? 'pass' : exitCode === 1 ? 'product-gap' : exitCode === 2 ? 'environment-blocked' : 'harness-error',
    exitCode, expectedWidths: widths, actualWidths: actual, reports };
}

async function runViewport(options, injected = null) {
  const services = injected || productionServices();
  const executionKind = injected ? 'synthetic-unit' : 'chromium';
  const { adapter, spec, outputDir, source, viewport } = options;
  if (typeof adapter?.makeSteps !== 'function' || typeof adapter?.runBrowserFlow !== 'function') {
    throw new HarnessFailure('H7_RUNNER_ADAPTER_CONTRACT');
  }
  fs.mkdirSync(outputDir, { recursive: true });
  const steps = [{ id: 'H7_ENVIRONMENT', title: '隔離服務與瀏覽器就緒', owners: ['H7'],
    assertions: ['H7_RUNTIME_CHECKOUT_MATCH', 'H7_CHROMIUM_READY'] }, ...adapter.makeSteps(spec)];
  const journal = new RunJournal({ metadata: { executionKind, viewport, source,
    base: BASE, negativeControl: options.negativeControl || null }, steps });
  let server = null, browser = null, restartCount = 0;
  const runtimeHistory = [], infrastructureFailures = [];
  const artifacts = makeArtifacts(outputDir, () => browser?.page);
  const closeOwned = async () => {
    const oldBrowser = browser, oldServer = server; browser = null; server = null;
    const errors = [];
    if (oldBrowser) { try { await oldBrowser.close(); } catch (error) { errors.push(failure(error)); } }
    if (oldServer) { try { await oldServer.close(); } catch (error) { errors.push(failure(error)); } }
    if (errors.length) throw new EnvironmentBlocked('H7_ENV_OWNED_CLEANUP', { errors });
  };
  const startServer = async tag => {
    server = await services.startServer({ ...options, tag });
    validateRuntime(server.runtime, { root: options.root, version: source.version, pid: server.pid });
    runtimeHistory.push({ tag, ...server.runtime });
    artifacts.json('runtime-' + tag + '.json', server.runtime);
  };
  const startBrowser = async tag => {
    browser = await services.openBrowser({ ...options, url: server.url, runtime: server.runtime, tag });
  };
  const coldRestart = async () => {
    const runtimeBefore = server?.runtime;
    if (!runtimeBefore) throw new HarnessFailure('H7_RUNNER_COLD_RESTART_BEFORE_START');
    await closeOwned();
    const tag = 'cold' + ++restartCount;
    await startServer(tag); await startBrowser(tag);
    if (server.runtime.session === runtimeBefore.session || server.runtime.pid === runtimeBefore.pid) {
      throw new EnvironmentBlocked('H7_ENV_COLD_RESTART_NOT_NEW', { runtimeBefore, runtimeAfter: server.runtime });
    }
    return { page: browser.page, cdp: browser.cdp, runtimeBefore, runtimeAfter: server.runtime };
  };
  try {
    const ready = await journal.step('H7_ENVIRONMENT', async check => {
      await startServer('initial'); check(true, 'H7_RUNTIME_CHECKOUT_MATCH', server.runtime);
      await startBrowser('initial'); check(true, 'H7_CHROMIUM_READY', { version: browser.version });
    });
    if (ready.status === 'pass') {
      await adapter.runBrowserFlow({ page: browser.page, cdp: browser.cdp, journal, spec,
        fixtureDir: options.fixtureDir, outputDir, viewport, artifacts, coldRestart,
        negativeControl: options.negativeControl || null });
      const finalRuntime = await services.probeServer(server, options);
      validateRuntime(finalRuntime, { root: options.root, version: source.version, pid: server.pid });
      artifacts.json('runtime-final.json', finalRuntime);
    }
  } catch (error) {
    infrastructureFailures.push(failure(error));
  } finally {
    if (browser) {
      try { await artifacts.screenshot('final'); } catch (error) { infrastructureFailures.push(failure(error)); }
    }
    try { await closeOwned(); } catch (error) { infrastructureFailures.push(failure(error)); }
  }
  const walk = journal.report();
  const infraCode = infrastructureFailures.length ? Math.max(...infrastructureFailures.map(row => row.kind === 'environment-blocked' ? 2 : 3)) : 0;
  const exitCode = Math.max(journal.exitCode(), infraCode);
  const result = { schema: 'geometry-stage2-run/1', acceptance: false, executionKind,
    complete: exitCode === 0 && walk.complete, status: infraCode ? exitCode === 3 ? 'harness-error' : 'environment-blocked' : walk.status,
    exitCode, viewport, source, runtimeHistory, walk, infrastructureFailures, artifacts: artifacts.entries() };
  artifacts.json('run.json', result);
  writeInventory(outputDir);
  return result;
}

function writeInventory(outputDir) {
  const rows = [];
  const visit = directory => {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const file = path.join(directory, entry.name);
      if (entry.isSymbolicLink()) throw new HarnessFailure('H7_RUNNER_OUTPUT_SYMLINK', { file });
      if (entry.isDirectory()) visit(file);
      else if (entry.isFile() && file !== path.join(outputDir, 'manifest.json')) {
        const bytes = fs.readFileSync(file);
        rows.push({ path: path.relative(outputDir, file).split(path.sep).join('/'), bytes: bytes.length, sha256: sha(bytes) });
      }
    }
  };
  visit(outputDir);
  fs.writeFileSync(path.join(outputDir, 'manifest.json'), JSON.stringify({ schema: 'geometry-stage2-files/1', acceptance: false, files: rows }, null, 2) + '\n');
}

function ownedProcess(command, args, { root, outputDir, name, env = process.env, onStderr = () => {} }) {
  const stdout = fs.openSync(path.join(outputDir, name + '.stdout'), 'w');
  const stderr = fs.openSync(path.join(outputDir, name + '.stderr'), 'w');
  const child = spawn(command, args, { cwd: root, env, detached: true, stdio: ['ignore', 'pipe', 'pipe'] });
  let spawnError = null, ended = false;
  child.stdout.on('data', data => fs.writeSync(stdout, data));
  child.stderr.on('data', data => { fs.writeSync(stderr, data); onStderr(data.toString()); });
  child.on('error', error => { spawnError = error; fs.writeSync(stderr, String(error) + '\n'); });
  const closed = new Promise(resolve => child.on('close', () => { ended = true; fs.closeSync(stdout); fs.closeSync(stderr); resolve(); }));
  const signalGroup = signal => {
    if (!child.pid) return;
    try { process.kill(-child.pid, signal); } catch (error) { if (error.code !== 'ESRCH') throw error; }
  };
  return { child, error: () => spawnError, ended: () => ended,
    async close() {
      signalGroup('SIGINT');
      await Promise.race([closed, sleep(5000)]);
      if (!ended) { signalGroup('SIGTERM'); await Promise.race([closed, sleep(2000)]); }
      if (!ended) { signalGroup('SIGKILL'); await closed; }
    },
  };
}

async function freePort() {
  const socket = net.createServer();
  await new Promise((resolve, reject) => { socket.once('error', reject); socket.listen(0, '127.0.0.1', resolve); });
  const port = socket.address().port;
  await new Promise((resolve, reject) => socket.close(error => error ? reject(error) : resolve()));
  return port;
}

function inspectSource(root, python, outputDir, tag = 'source-fingerprint') {
  const git = spawnSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8', timeout: 30000 });
  if (git.status !== 0 || !/^[0-9a-f]{40}$/.test(git.stdout.trim())) {
    throw new EnvironmentBlocked('H7_ENV_CHECKOUT_HEAD', { stdout: git.stdout, stderr: git.stderr });
  }
  const code = "import json,sys; from pathlib import Path; sys.path.insert(0,str(Path(sys.argv[1])/'geometry-web')); from runtime_version import source_version; print(json.dumps({'version':source_version(Path(sys.argv[1]))}))";
  const fingerprint = spawnSync(python, ['-B', '-c', code, root], { cwd: root, encoding: 'utf8', timeout: 60000 });
  fs.writeFileSync(path.join(outputDir, tag + '.stdout'), fingerprint.stdout || '');
  fs.writeFileSync(path.join(outputDir, tag + '.stderr'), fingerprint.stderr || '');
  if (fingerprint.status !== 0) throw new EnvironmentBlocked('H7_ENV_SOURCE_FINGERPRINT', { status: fingerprint.status, error: String(fingerprint.error || '') });
  const version = JSON.parse(fingerprint.stdout).version;
  if (!/^[0-9a-f]{64}$/.test(version)) throw new EnvironmentBlocked('H7_ENV_SOURCE_FINGERPRINT');
  const files = fs.readdirSync(__dirname).filter(name => /^stage2_.*\.cjs$/.test(name)).sort().map(name => {
    const bytes = fs.readFileSync(path.join(__dirname, name)); return { path: 'tests/diagnostics/' + name, bytes: bytes.length, sha256: sha(bytes) };
  });
  return { head: git.stdout.trim(), version, root, driverFiles: files };
}

function productionServices() {
  return {
    async startServer(options) {
      if (process.platform !== 'linux') throw new EnvironmentBlocked('H7_ENV_PLATFORM', { platform: process.platform, supported: 'Linux 隔離驗收' });
      let port;
      try { port = await freePort(); } catch (error) { throw new EnvironmentBlocked('H7_ENV_BIND_PORT', { message: error.message }); }
      const feedback = path.join(options.outputDir, 'feedback-' + options.tag);
      fs.mkdirSync(feedback, { recursive: true });
      const owned = ownedProcess(options.python, ['-u', 'geometry-web/start_local.py', '--port', String(port)], {
        ...options, name: 'server-' + options.tag,
        env: { ...process.env, LANG: 'C.UTF-8', LC_ALL: 'C.UTF-8', GEOMETRY_FEEDBACK_DIR: feedback },
      });
      const server = { port, pid: owned.child.pid, url: 'http://127.0.0.1:' + port + '/', close: () => owned.close(), options };
      try {
        const deadline = Date.now() + START_MS;
        while (Date.now() < deadline) {
          if (owned.error() || owned.ended()) throw new EnvironmentBlocked('H7_ENV_SERVER_START', { message: String(owned.error() || '啟動程序已退出') });
          let response;
          try { response = await fetch(server.url + 'runtime', { signal: AbortSignal.timeout(5000) }); } catch (_) { await sleep(200); continue; }
          if (!response.ok) throw new EnvironmentBlocked('H7_ENV_RUNTIME_HTTP', { status: response.status });
          const runtime = await response.json();
          validateRuntime(runtime, { root: options.root, version: options.source.version, pid: server.pid });
          server.runtime = await this.probeServer(server, options);
          return server;
        }
        throw new EnvironmentBlocked('H7_ENV_SERVER_START_TIMEOUT', { timeoutMs: START_MS });
      } catch (error) { await owned.close(); throw error; }
    },
    async probeServer(server, options) {
      const r = spawnSync(options.python, ['-B', 'geometry-web/runtime_version.py', '--probe', String(server.port)], {
        cwd: options.root, encoding: 'utf8', timeout: 15000,
      });
      const tag = options.tag || 'final';
      fs.writeFileSync(path.join(options.outputDir, 'runtime-probe-' + tag + '.stdout'), r.stdout || '');
      fs.writeFileSync(path.join(options.outputDir, 'runtime-probe-' + tag + '.stderr'), r.stderr || '');
      if (r.status !== 0) throw new EnvironmentBlocked('H7_ENV_RUNTIME_PROBE', { status: r.status, message: String(r.error || '') });
      return validateRuntime(JSON.parse(r.stdout), { root: options.root, version: options.source.version, pid: server.pid });
    },
    openBrowser: openOwnedBrowser,
  };
}

async function openOwnedBrowser(options) {
  let chromium;
  try { chromium = require('playwright').chromium; }
  catch (error) { throw new EnvironmentBlocked('H7_ENV_PLAYWRIGHT_MISSING', { message: error.message }); }
  const executable = options.chrome || chromium.executablePath();
  if (!fs.existsSync(executable)) throw new EnvironmentBlocked('H7_ENV_BROWSER_EXECUTABLE', { executable });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'geometry-h7-chrome-'));
  let endpoint = null, stderrTail = '', browser = null, context = null;
  const owned = ownedProcess(executable, ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage',
    '--no-first-run', '--no-default-browser-check', '--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank'], {
    ...options, name: 'chrome-' + options.tag,
    onStderr(text) {
      stderrTail = (stderrTail + text).slice(-32768);
      const match = /DevTools listening on (ws:\/\/[^\s]+)/.exec(stderrTail);
      if (match) endpoint = match[1];
    },
  });
  const close = async () => {
    try { if (context) await bounded(context.close(), WAIT_MS, 'H7_ENV_CONTEXT_CLOSE_TIMEOUT'); }
    finally {
      try { if (browser) await bounded(browser.close(), WAIT_MS, 'H7_ENV_BROWSER_CLOSE_TIMEOUT'); }
      finally { await owned.close(); fs.rmSync(profile, { recursive: true, force: true }); }
    }
  };
  try {
    const deadline = Date.now() + CHROME_MS;
    while (!endpoint && Date.now() < deadline) {
      if (owned.error() || owned.ended()) throw new EnvironmentBlocked('H7_ENV_BROWSER_START', { executable, error: String(owned.error() || 'Chrome 已退出'), stderrTail });
      await sleep(100);
    }
    if (!endpoint) throw new EnvironmentBlocked('H7_ENV_NO_CDP', { timeoutMs: CHROME_MS, stderrTail });
    const address = new URL(endpoint);
    if (!['127.0.0.1', 'localhost', '[::1]'].includes(address.hostname)) throw new EnvironmentBlocked('H7_ENV_CDP_ADDRESS', { endpoint });
    try { browser = await chromium.connectOverCDP(endpoint, { timeout: CHROME_MS }); }
    catch (error) { throw new EnvironmentBlocked('H7_ENV_CDP_CONNECT', { message: error.message, stderrTail }); }
    // 暖機只走空白 renderer；正式 App 使用下一個全新的 context。
    const warm = await browser.newContext({ viewport: options.viewport });
    const warmPage = await warm.newPage();
    await warmPage.goto('about:blank'); await warmPage.screenshot({ timeout: WAIT_MS }); await warm.close();
    context = await browser.newContext({ viewport: options.viewport, acceptDownloads: true, hasTouch: options.viewport.width === 390 });
    const page = await context.newPage(), cdp = await context.newCDPSession(page);
    page.setDefaultTimeout(WAIT_MS); page.setDefaultNavigationTimeout(CHROME_MS);
    const eventsFile = path.join(options.outputDir, 'browser-events-' + options.tag + '.jsonl');
    const event = value => fs.appendFileSync(eventsFile, JSON.stringify({ at: new Date().toISOString(), ...value }) + '\n');
    page.on('console', message => event({ kind: 'console', level: message.type(), text: message.text() }));
    page.on('pageerror', error => event({ kind: 'pageerror', name: error.name, message: error.message, stack: error.stack }));
    page.on('request', request => { if (request.method() === 'POST') event({ kind: 'request', url: request.url(), method: request.method(), body: request.postData() }); });
    page.on('response', response => event({ kind: 'response', url: response.url(), status: response.status() }));
    // 回答對話框由 adapter 的具體使用者步驟負責；此處只記錄，避免重複 accept/dismiss。
    page.on('dialog', dialog => event({ kind: 'dialog', type: dialog.type(), message: dialog.message() }));
    await page.goto(options.url, { waitUntil: 'networkidle' });
    const loadedVersion = await page.locator('meta[name="geometry-runtime-version"]').getAttribute('content');
    if (loadedVersion !== options.runtime.version) throw new EnvironmentBlocked('H7_ENV_ASSET_VERSION', { expected: options.runtime.version, actual: loadedVersion });
    return { page, cdp, version: browser.version(), pid: owned.child.pid, close };
  } catch (error) { await close(); throw error; }
}

async function main(argv = process.argv.slice(2)) {
  const options = parseArgs(argv), outputDir = options.outputDir;
  if (fs.existsSync(outputDir) && fs.readdirSync(outputDir).length !== 0) throw new HarnessFailure('H7_RUNNER_OUTPUT_NOT_EMPTY', { outputDir });
  fs.mkdirSync(outputDir, { recursive: true });
  try {
  const fixture = require('./stage2_fixture.cjs');
  const adapter = require('./stage2_browser.cjs');
  const fixtureDir = path.join(outputDir, 'input');
  const generated = fixture.writeFixture(fixtureDir);
  const spec = JSON.parse(fs.readFileSync(path.join(fixtureDir, generated.case.file), 'utf8'));
  const root = fs.realpathSync(ROOT), source = inspectSource(root, options.python, outputDir);
  const reports = [];
  for (const width of options.widths) {
    const viewport = { width, height: width === 390 ? 844 : 900 };
    reports.push(await runViewport({ ...options, root, outputDir: path.join(outputDir, 'W' + width),
      viewport, source, spec, fixtureDir, adapter }));
  }
  const finalSource = inspectSource(root, options.python, outputDir, 'source-fingerprint-final');
  const summary = summarize(reports, options.widths);
  if (source.head !== finalSource.head || source.version !== finalSource.version || JSON.stringify(source.driverFiles) !== JSON.stringify(finalSource.driverFiles)) {
    summary.complete = false; summary.exitCode = Math.max(summary.exitCode, 2);
    summary.status = summary.exitCode === 3 ? 'harness-error' : 'environment-blocked';
    summary.infrastructureFailure = { marker: 'H7_ENV_SOURCE_CHANGED_DURING_RUN', before: source, after: finalSource };
  }
  fs.writeFileSync(path.join(outputDir, 'summary.json'), JSON.stringify(summary, null, 2) + '\n');
  const stdout = JSON.stringify({ schema: summary.schema, acceptance: false, complete: summary.complete,
    exitCode: summary.exitCode, widths: options.widths, outputDir }) + '\n';
  fs.writeFileSync(path.join(outputDir, 'runner.stdout'), stdout);
  fs.writeFileSync(path.join(outputDir, 'runner.stderr'), '');
  writeInventory(outputDir);
  process.stdout.write(stdout);
  return summary.exitCode;
  } catch (error) {
    const report = { schema: 'geometry-stage2-bootstrap/1', acceptance: false, complete: false,
      expectedWidths: options.widths, productSteps: '未驗', ...failure(error) };
    fs.writeFileSync(path.join(outputDir, 'bootstrap.json'), JSON.stringify(report, null, 2) + '\n');
    fs.writeFileSync(path.join(outputDir, 'runner.stderr'), JSON.stringify(report) + '\n');
    throw error;
  }
}

module.exports = { runViewport, validateRuntime, summarize, parseArgs, makeArtifacts, main };
if (require.main === module) {
  main().then(code => { process.exitCode = code; }).catch(error => {
    console.error(JSON.stringify({ schema: 'geometry-stage2-bootstrap/1', acceptance: false, complete: false, ...failure(error) }));
    process.exitCode = error instanceof EnvironmentBlocked ? 2 : 3;
  });
}
