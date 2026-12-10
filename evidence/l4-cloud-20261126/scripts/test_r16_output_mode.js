// Run the real producer module up to a deliberate browser-start failure.
// This checks output routing only; it is not a Chromium or geometry test.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, 'walk_r16_height.js'), 'utf8');

async function run(width) {
  const writes = [];
  let finish;
  const done = new Promise(resolve => { finish = resolve; });
  const lib = {
    sha: () => 'synthetic-probe-hash',
    checker: result => (code, pass) => result.checks.push({ code, pass }),
    start: async () => { throw new Error('deliberate test browser-start failure'); },
    write: (name, result) => writes.push({ name, result: JSON.parse(JSON.stringify(result)) }),
  };
  const context = {
    require(name) {
      if (name === './lib.js') return lib;
      if (name === 'fs') return { readFileSync: () => Buffer.from('synthetic') };
      if (name === 'path') return path;
      if (name === './r16_surface_probe.js') return () => ({});
      if (name.endsWith('/r16_control_probe.cjs')) return { controlProbe: () => ({}) };
      throw new Error('Unexpected dependency ' + name);
    },
    process: { env: { WT: '/synthetic/worktree', ...(width === undefined ? {} : { ONLY_WIDTH: width }) }, exit: finish },
    console: { log() {}, error() {} },
  };
  vm.runInNewContext(source, context, { filename: 'walk_r16_height.js' });
  await done;
  return writes;
}

test('single-width diagnostics never overwrite the complete result filename', async () => {
  const writes = await run('390');
  assert.equal(writes.length, 1, 'L4_DIAGNOSTIC_ONE_RESULT');
  assert.equal(writes[0].name, 'walk_r16_height.diagnostic-390.result.json', 'L4_DIAGNOSTIC_DISTINCT_OUTPUT');
  assert.equal(writes[0].result.mode, 'diagnostic', 'L4_DIAGNOSTIC_MODE');
});

test('complete mode keeps the established result filename', async () => {
  const writes = await run();
  assert.equal(writes[0].name, 'walk_r16_height.result.json', 'L4_COMPLETE_OUTPUT');
  assert.equal(writes[0].result.mode, 'complete', 'L4_COMPLETE_MODE');
});

test('unsupported diagnostic widths fail before starting or writing', async () => {
  await assert.rejects(run('999'), /ONLY_WIDTH.*1400.*390.*320/, 'L4_DIAGNOSTIC_WIDTH');
});
