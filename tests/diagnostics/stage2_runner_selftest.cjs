'use strict';
// 只驗 runner 隔離與分類；注入服務明標 synthetic-unit，沒有啟動 Chromium。
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const implementation = path.join(__dirname, 'stage2_runner.cjs');
test('H7_RUNNER_IMPLEMENTATION_REQUIRED', () => assert.ok(fs.existsSync(implementation), 'H7_RUNNER_IMPLEMENTATION_REQUIRED'));
if (fs.existsSync(implementation)) {
  const { runViewport, validateRuntime, summarize, parseArgs, makeArtifacts } = require('./stage2_runner.cjs');
  const { EnvironmentBlocked } = require('./stage2_judge.cjs');
  const source = { head: 'a'.repeat(40), version: 'b'.repeat(64) }, root = path.resolve(__dirname, '../..');
  const adapter = {
    makeSteps: () => [{ id: 'H7_UNIT', title: '合成的交接測試', owners: ['H7'], assertions: ['H7_UNIT_OBSERVATION'] }],
    runBrowserFlow: async ({ journal }) => journal.step('H7_UNIT', async check => check(true, 'H7_UNIT_OBSERVATION')),
  };
  function deps() {
    const state = { servers: 0, browsers: 0, closedServers: 0, closedBrowsers: 0 };
    return { state,
      async startServer() {
        const pid = 12000 + ++state.servers;
        return { pid, url: 'http://127.0.0.1:19999/', runtime: { schema: 'geometry-runtime/1', fresh: true,
          root, version: source.version, pid, session: 'unit-' + pid }, close: async () => { state.closedServers++; } };
      },
      async probeServer(server) { return server.runtime; },
      async openBrowser() {
        state.browsers++;
        return { version: 'synthetic-browser', page: { screenshot: async ({ path: p }) => fs.writeFileSync(p, 'synthetic screen') },
          cdp: {}, close: async () => { state.closedBrowsers++; } };
      },
    };
  }
  async function temporary(body) {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'h7-runner-unit-'));
    try { return await body(dir); } finally { fs.rmSync(dir, { recursive: true, force: true }); }
  }
  const options = outputDir => ({ root, outputDir, viewport: { width: 1400, height: 900 }, source,
    spec: {}, fixtureDir: outputDir, adapter, python: 'python3', negativeControl: null });

  test('H7_RUNNER_NO_BROWSER_IS_ENVIRONMENT_AND_TAIL_UNTESTED', async () => temporary(async out => {
    const injected = deps();
    injected.openBrowser = async () => { throw new EnvironmentBlocked('H7_ENV_BROWSER_START', { reason: 'no CDP' }); };
    const result = await runViewport(options(out), injected);
    assert.equal(result.exitCode, 2, 'H7_RUNNER_NO_BROWSER_IS_ENVIRONMENT_AND_TAIL_UNTESTED');
    assert.equal(result.walk.summary.productGapSteps, 0);
    assert.equal(result.walk.firstFailure.marker, 'H7_ENV_BROWSER_START');
    assert.equal(result.walk.steps[1].status, 'not-run');
    assert.equal(injected.state.closedServers, 1);
    assert.equal(fs.existsSync(path.join(out, 'run.json')), true);
  }));
  test('H7_RUNNER_UNKNOWN_ADAPTER_ERROR_NEVER_PASSES', async () => temporary(async out => {
    const injected = deps(), broken = { ...adapter, runBrowserFlow: async () => { throw new Error('adapter 寫錯'); } };
    const result = await runViewport({ ...options(out), adapter: broken }, injected);
    assert.equal(result.exitCode, 3); assert.equal(result.status, 'harness-error');
    assert.equal(result.walk.summary.productGapSteps, 0);
    assert.equal(injected.state.closedBrowsers, 1); assert.equal(injected.state.closedServers, 1);
  }));
  test('H7_RUNNER_SYNTHETIC_SUCCESS_CANNOT_CLAIM_CHROMIUM', async () => temporary(async out => {
    const result = await runViewport(options(out), deps());
    assert.equal(result.exitCode, 0); assert.equal(result.complete, true);
    assert.equal(result.executionKind, 'synthetic-unit'); assert.equal(result.acceptance, false);
    assert.equal(result.walk.metadata.executionKind, 'synthetic-unit');
  }));
  test('H7_RUNNER_RUNTIME_REQUIRES_OWNED_PID_ROOT_VERSION_AND_FRESH', () => {
    const good = { schema: 'geometry-runtime/1', fresh: true, root, version: source.version, pid: 123, session: 'one' };
    assert.doesNotThrow(() => validateRuntime(good, { root, version: source.version, pid: 123 }));
    for (const changed of [{ pid: 999 }, { root: path.dirname(root) }, { version: 'c'.repeat(64) }, { fresh: false }, { session: '' }]) {
      assert.throws(() => validateRuntime({ ...good, ...changed }, { root, version: source.version, pid: 123 }),
        error => error instanceof EnvironmentBlocked && error.marker === 'H7_ENV_RUNTIME_IDENTITY',
        'H7_RUNNER_RUNTIME_REQUIRES_OWNED_PID_ROOT_VERSION_AND_FRESH');
    }
  });
  test('H7_RUNNER_FOREIGN_SERVICE_NEVER_REACHES_UI', async () => temporary(async out => {
    const injected = deps(), original = injected.startServer;
    injected.startServer = async () => { const server = await original(); server.runtime.pid += 1; return server; };
    const result = await runViewport(options(out), injected);
    assert.equal(result.exitCode, 2, 'H7_RUNNER_FOREIGN_SERVICE_NEVER_REACHES_UI');
    assert.equal(result.walk.firstFailure.marker, 'H7_ENV_RUNTIME_IDENTITY');
    assert.equal(result.walk.steps[1].status, 'not-run');
    assert.equal(injected.state.browsers, 0);
  }));
  test('H7_RUNNER_COLD_RESTART_USES_NEW_SERVER_AND_BROWSER', async () => temporary(async out => {
    const injected = deps(), cold = { ...adapter, runBrowserFlow: async ({ journal, coldRestart }) => {
      await journal.step('H7_UNIT', async check => {
        const r = await coldRestart();
        check(r.runtimeBefore.session !== r.runtimeAfter.session && r.runtimeBefore.pid !== r.runtimeAfter.pid, 'H7_UNIT_OBSERVATION');
      });
    } };
    const result = await runViewport({ ...options(out), adapter: cold }, injected);
    assert.equal(result.exitCode, 0); assert.equal(result.runtimeHistory.length, 2);
    assert.deepEqual(injected.state, { servers: 2, browsers: 2, closedServers: 2, closedBrowsers: 2 });
  }));
  test('H7_RUNNER_BOTH_WIDTHS_REQUIRED_AND_FAILURE_NOT_DROPPED', () => {
    const rows = [{ viewport: { width: 1400 }, exitCode: 0 }, { viewport: { width: 390 }, exitCode: 1 }];
    assert.equal(summarize(rows, [1400, 390]).exitCode, 1);
    assert.equal(summarize(rows.slice(0, 1), [1400, 390]).exitCode, 3);
    assert.equal(summarize([rows[0], rows[0]], [1400, 390]).exitCode, 3);
    const oneWidth = summarize([{ viewport: { width: 390 }, exitCode: 0 }], [390]);
    assert.equal(oneWidth.scopeComplete, true);
    assert.equal(oneWidth.complete, false, 'H7_RUNNER_BOTH_WIDTHS_REQUIRED_AND_FAILURE_NOT_DROPPED');
  });
  test('H7_RUNNER_ARGV_ACCEPTS_ONLY_KNOWN_WIDTHS_AND_NEGATIVE_CONTROL', () => {
    assert.deepEqual(parseArgs(['--out', '/tmp/h7', '--negative-control', 'calibration']).widths, [1400, 390]);
    assert.equal(parseArgs(['--out', '/tmp/h7', '--width', '390']).negativeControl, null);
    assert.throws(() => parseArgs(['--out', '/tmp/h7', '--width', '999']));
    assert.throws(() => parseArgs(['--out', '/tmp/h7', '--negative-control', 'pretend-green']));
    assert.throws(() => parseArgs(['--url', 'http://localhost:8765/', '--out', '/tmp/h7']));
  });
  test('H7_RUNNER_ARTIFACT_PATH_CANNOT_ESCAPE_OUTPUT', async () => temporary(async out => {
    const artifacts = makeArtifacts(out, () => null);
    assert.throws(() => artifacts.json('../outside.json', {}));
    assert.throws(() => artifacts.recordFile(path.join(out, '..', 'outside.json')));
    artifacts.json('read.json', { observations: [1, 2] });
    assert.equal(artifacts.entries().length, 1); assert.equal(artifacts.entries()[0].path, 'read.json');
    assert.match(artifacts.entries()[0].sha256, /^[0-9a-f]{64}$/);
  }));
}
