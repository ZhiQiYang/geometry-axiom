#!/usr/bin/env node
'use strict';

// Wiring/race judge only: evaluate the real GridTrial.mount options closure.
// validateDraftPins, stillSame and apiRequest are explicit test doubles. This
// does not load the App, verify real source-pin semantics, or exercise Chromium.
// Usage: node tests/diagnostics/p78_retry_query_guard.cjs [--source FILE] [--json FILE]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const crypto = require('node:crypto');

const args = process.argv.slice(2);
let sourcePath = path.resolve(__dirname, '../../geometry-web/grid-system-workspace.js');
let jsonPath;
for (let i = 0; i < args.length; i++) {
  if (!['--source', '--json'].includes(args[i]) || !args[i + 1]) {
    throw Error('Usage: p78_retry_query_guard.cjs [--source FILE] [--json FILE]');
  }
  const name = args[i++], value = path.resolve(args[i]);
  if (name === '--source') sourcePath = value; else jsonPath = value;
}

const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const command = 'grid-trial-query rect -18 -18 2418 1818 grid-system 0 name-hex 41 main-along none u repeat 0 600 v repeat 0 400';
const success = Object.freeze({ok: true, exact: true, marker: 'stub trial response'});
const transport = Object.freeze({ok: false, transport: true, error: 'stub transport gate'});
const report = {
  scope: 'Only the production GridTrial.mount options closure; validation and transport are explicit doubles.',
  notVerified: ['full App', 'actual validateDraftPins/stillSame semantics', 'Chromium', 'natural P78 timeout cause'],
  source: sourcePath,
  scriptSha256: sha256(fs.readFileSync(__filename)),
  cases: []
};

function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
}

function extractOptions(source) {
  const start = "GridTrial.mount($('igSourceForm'),";
  assert.equal(source.split(start).length, 2, 'one identifiable production mount is required');
  const remainder = source.slice(source.indexOf(start) + start.length);
  const end = /^\s*\}\);\s*\r?\n\s*bindCamera\(s\);/m.exec(remainder);
  assert.ok(end, 'mount closure must end immediately before bindCamera(s)');
  const closingBrace = remainder.indexOf('}', end.index);
  return remainder.slice(0, closingBrace + 1);
}

function fixture(compiled, record, hooks = {}) {
  const s = {mode: 'source'}, owner = {live: true}, connection = {phase: hooks.phase || 'ready'};
  const calls = record.calls = [];
  const nodes = new Map();
  const context = {
    s, connection,
    $: id => { if (!nodes.has(id)) nodes.set(id, {id}); return nodes.get(id); },
    current: value => value === s,
    validateDraftPins: async value => {
      assert.equal(value, s); calls.push({name: 'validateDraftPins'});
      if (hooks.validate) await hooks.validate();
    },
    stillSame: async value => {
      assert.equal(value, s); calls.push({name: 'stillSame'});
      if (hooks.stillSame) await hooks.stillSame();
    },
    apiRequest: async (sent, ...extra) => {
      calls.push({name: 'apiRequest', command: sent, extraArguments: extra.length});
      return connection.phase === 'ready' ? success : transport;
    },
    recoverConnection: async () => { throw Error('query must not initiate recovery'); },
    drawGrid: () => { throw Error('query must not redraw directly'); },
    cameraPoint: () => { throw Error('query must not use the camera'); },
    inPlot: () => { throw Error('query must not use the camera'); }
  };
  const options = compiled.runInNewContext(context);
  assert.equal(typeof options.query, 'function');
  return {options, owner, connection, calls, query: () => options.query(command, () => owner.live)};
}

function noTrial(calls) {
  assert.equal(calls.filter(call => call.name === 'apiRequest').length, 0,
    'rejected or superseded source must not reach the trial apiRequest');
}

async function check(name, run) {
  const record = {name};
  report.cases.push(record);
  let timer;
  try {
    // A test-double coordination watchdog, not a production query deadline.
    await Promise.race([run(record), new Promise((_, reject) => {
      timer = setTimeout(() => reject(Error('test-double coordination did not settle')), 1000);
    })]);
    record.status = 'pass';
    process.stdout.write(`PASS ${name}\n`);
  } catch (error) {
    record.status = 'fail'; record.error = error.message;
    process.stderr.write(`FAIL ${name}: ${error.message}\n`);
  } finally {
    clearTimeout(timer);
  }
}

async function cancelledDuring(compiled, record, stage) {
  const entered = deferred(), release = deferred();
  const h = fixture(compiled, record, {[stage]: async () => {
    entered.resolve(); await release.promise;
  }});
  const settled = Promise.resolve(h.query()).then(
    response => ({kind: 'settled', response}), error => ({kind: 'threw', error})
  );
  try {
    const first = await Promise.race([
      entered.promise.then(() => ({kind: 'entered'})), settled
    ]);
    assert.equal(first.kind, 'entered', `${stage} must run before trial dispatch`);
    h.owner.live = false;
  } finally {
    release.resolve();
  }
  const outcome = await settled;
  if (outcome.kind === 'threw') throw outcome.error;
  record.response = outcome.response;
  noTrial(h.calls);
}

async function main() {
  const sourceBytes = fs.readFileSync(sourcePath);
  report.sourceSha256 = sha256(sourceBytes);
  const optionsSource = extractOptions(sourceBytes.toString('utf8'));
  report.optionsSha256 = sha256(optionsSource);
  const compiled = new vm.Script(`(${optionsSource})`, {filename: sourcePath + ':GridTrial.mount-options'});

  await check('source pins reject: no trial, nontransport error', async record => {
    const h = fixture(compiled, record, {validate: async () => { throw Error('stub source pins changed'); }});
    const r = record.response = await h.query();
    noTrial(h.calls);
    assert.equal(r.ok, false); assert.equal(r.transport, false);
    assert.equal(r.error, 'stub source pins changed');
  });
  await check('stillSame rejects: no trial, nontransport error', async record => {
    const h = fixture(compiled, record, {stillSame: async () => { throw Error('stub source definition changed'); }});
    const r = record.response = await h.query();
    noTrial(h.calls);
    assert.equal(r.ok, false); assert.equal(r.transport, false);
    assert.equal(r.error, 'stub source definition changed');
  });
  await check('offline connection uses existing api transport gate', async record => {
    const h = fixture(compiled, record, {phase: 'error'});
    const r = record.response = await h.query();
    assert.equal(r, transport);
    assert.equal(h.calls.length, 1);
    assert.equal(h.calls[0].name, 'apiRequest'); assert.equal(h.calls[0].command, command);
  });
  await check('owns expires during source-pin await: no trial', record =>
    cancelledDuring(compiled, record, 'validate'));
  await check('owns expires during stillSame await: no trial', record =>
    cancelledDuring(compiled, record, 'stillSame'));
  await check('valid current source sends original command once', async record => {
    const h = fixture(compiled, record);
    const r = record.response = await h.query();
    assert.equal(r, success);
    assert.deepEqual(h.calls, [
      {name: 'validateDraftPins'}, {name: 'stillSame'},
      {name: 'apiRequest', command, extraArguments: 0}
    ]);
  });
  report.passed = report.cases.filter(row => row.status === 'pass').length;
  report.failed = report.cases.filter(row => row.status === 'fail').length;
  report.ok = report.failed === 0;
  process.exitCode = report.ok ? 0 : 1;
}

main().catch(error => {
  report.ok = false; report.infrastructureError = error.stack;
  process.stderr.write(error.stack + '\n'); process.exitCode = 2;
}).finally(() => {
  report.exitCode = process.exitCode || 0;
  process.stdout.write(`RESULT ${report.passed || 0} passed, ${report.failed || 0} failed; exit ${report.exitCode}\n`);
  if (jsonPath) fs.writeFileSync(jsonPath, JSON.stringify(report, null, 2) + '\n');
});
