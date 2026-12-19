'use strict';
// R550-B: registry contracts only. These in-memory counterexamples and the
// isolated copies below are not browser execution, cost or acceptance receipts.
const assert = require('node:assert/strict');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const ROOT = path.resolve(__dirname, '../..');
const clone = value => structuredClone(value);
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const encode = value => JSON.stringify(value, null, 2) + '\n';
function write(root, relative, raw) {
  const file = path.join(root, relative);
  fs.mkdirSync(path.dirname(file), {recursive:true});
  fs.writeFileSync(file, typeof raw === 'string' || Buffer.isBuffer(raw) ? raw : encode(raw));
}
async function run() {
  const extension = require('./r420_canvas_extension.cjs');
  assert.equal(extension.P420_ADDED, 187, 'R550_P420_CURRENT_NAMED_CONTRACT');
  const registry = require('../../geometry-web/canvas_registry.js');
  const relative = registry.DIRECTORY + '/P420.json';
  const actual = read(path.join(ROOT, relative));
  assert.equal(actual.assertions, 187, 'R550_P420_ACTIVE_FRAGMENT');
  assert.equal(extension.historical.P420_ADDED, 124, 'R550_P420_HISTORICAL_CONTRACT');
  assert.equal(extension.P420_COUNT_DELTA, 63, 'R550_P420_EXACT_NAMED_DELTA');
  assert.equal(extension.COUNT_CHANGES.reduce((sum, row) => sum + row.added.length - row.removed.length, 0), 63,
    'R550_P420_NAMED_CHECK_ACCOUNTING');
  assert.equal(extension.COUNT_CHANGES.reduce((sum, row) => sum + row.added.length, 0), 69,
    'R550_P420_69_ADDED_CHECK_INVOCATIONS');
  assert.equal(extension.COUNT_CHANGES.reduce((sum, row) => sum + row.removed.length, 0), 6,
    'R550_P420_6_REPLACED_CHECK_INVOCATIONS');
  const fragmentRaw = fs.readFileSync(path.join(ROOT, relative));
  const historicalRaw = Buffer.from(encode({...actual, assertions:124}));
  assert.deepEqual(extension.projectFragmentRaw(fragmentRaw, historicalRaw), historicalRaw,
    'R550_P420_ONLY_COUNT_BYTES_PROJECTED');
  for (const [name, raw] of [
    ['unit-space', Buffer.from(fragmentRaw.toString('utf8').replace('"unit": 2', '"unit":  2'))],
    ['extra-lf', Buffer.concat([fragmentRaw, Buffer.from('\n')])],
    ['crlf', Buffer.from(fragmentRaw.toString('utf8').replace(/\n/g, '\r\n'))]
  ]) assert.throws(() => extension.projectFragmentRaw(raw, historicalRaw),
    /R550_P420_FRAGMENT_(HISTORICAL_BYTES|ONE_EXACT_COUNT_LINE)/, 'R550_P420_BYTE_DRIFT_REJECTED_' + name);

  // The full archived inputs and every legacy fragment come from the actual
  // checkout. Exclude independent modules only in this isolated legacy test so
  // an unrelated pending cost (P5454 on the requested base) cannot mask B.
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'r550-b-legacy-'));
  const archived = read(path.join(ROOT, registry.ARCHIVE_GOLDEN));
  const plan = read(path.join(ROOT, registry.ARCHIVE_PLAN));
  const protectedFiles = [registry.META, registry.ARCHIVE_PLAN, registry.ARCHIVE_GOLDEN];
  const before = Object.fromEntries(protectedFiles.map(file => [file, fs.readFileSync(path.join(ROOT, file))]));
  for (const file of protectedFiles) write(root, file, before[file]);
  for (const id of Object.keys(archived.sections)) {
    const file = registry.DIRECTORY + '/' + id + '.json';
    write(root, file, fs.readFileSync(path.join(ROOT, file)));
  }
  try {
    const current = registry.load(root);
    assert.equal(current.golden.sections.P420, 187, 'R550_P420_FORMAL_VIEW_187');
    assert.equal(current.golden.sections.P353, 355, 'R550_P420_P353_UNCHANGED');
    assert.equal(current.golden.total, archived.total + 63, 'R550_P420_COMPLETE_TOTAL');
    assert.deepEqual(current.plan, plan, 'R550_P420_OWNER_ORDER_HANDOFF_UNCHANGED');
    assert.deepEqual(current.countAmendments, {P420:{before:124, after:187, id:'R550_P420_DRAFTS'}},
      'R550_P420_ONLY_NAMED_AMENDMENT');
    const copied = registry.migrate(root, {baseSha:JSON.parse(before[registry.META]).baseSha,
      outdir:path.join(root, 'current-migration')});
    for (const file of copied.files) assert.deepEqual(fs.readFileSync(path.join(root, 'current-migration', file)),
      fs.readFileSync(path.join(root, file)), 'R550_P420_CURRENT_MIGRATE_COPIES_EVERY_BYTE:' + file);
    assert.ok(current.sourceFiles.includes('tests/diagnostics/r420_canvas_extension.cjs'),
      'R550_P420_CONTRACT_IN_SOURCE_CLOSURE');
    const snapshot = encode(current.golden);
    assert.deepEqual(registry.legacyView(root), {plan, golden:archived}, 'R550_P420_CURRENT_TO_HISTORICAL_VIEW');
    assert.deepEqual(registry.projectHistoricalCounts(current, current.golden), archived,
      'R550_P420_EXACT_HISTORICAL_PROJECTION');
    assert.equal(encode(current.golden), snapshot, 'R550_P420_PROJECTION_DOES_NOT_MUTATE_CURRENT');
    assert.deepEqual(extension.projectGolden(current.golden), extension.historical.projectGolden(archived),
      'R550_P420_BOTH_EXACT_ORACLES_RETAIN_OLDER_COUNTS');
    for (const count of [undefined, 0, 124, 186, 188, '187']) {
      const bad = clone(current.golden);
      if (count === undefined) delete bad.sections.P420; else bad.sections.P420 = count;
      bad.total = Object.values(bad.sections).reduce((sum, n) => sum + (Number.isSafeInteger(n) ? n : 0), 0);
      assert.throws(() => extension.projectGolden(bad), /R420_P420_EXECUTED_ASSERTION_COUNT/,
        'R550_P420_REJECT_CURRENT_COUNT_' + count);
      assert.throws(() => registry.projectHistoricalCounts(current, bad), /R420_P420_EXECUTED_ASSERTION_COUNT/,
        'R550_P420_PROJECTION_REJECTS_COUNT_' + count);
    }
    const drift = clone(current.golden); drift.sections.P353--; drift.sections.P420++;
    assert.throws(() => extension.projectGolden(drift), /R420_P353_UNCHANGED/, 'R550_P420_NO_P353_REATTRIBUTION');
    assert.throws(() => extension.historical.projectGolden(current.golden), /R420_P420_EXECUTED_ASSERTION_COUNT/,
      'R550_P420_HISTORICAL_ORACLE_STAYS_124');

    const original = fs.readFileSync(path.join(root, relative));
    for (const count of [124, 186, 188]) {
      const bad = read(path.join(root, relative)); bad.assertions = count; write(root, relative, bad);
      assert.throws(() => registry.load(root), /R386_CANVAS_COUNT_DRIFT: P420/,
        'R550_P420_REGISTRY_REJECTS_' + count);
      write(root, relative, original);
    }
    const siblingPath = registry.DIRECTORY + '/P353.json';
    const sibling = fs.readFileSync(path.join(root, siblingPath));
    const badSibling = JSON.parse(sibling); badSibling.assertions++; write(root, siblingPath, badSibling);
    assert.throws(() => registry.load(root), /R386_CANVAS_COUNT_DRIFT: P353/, 'R550_P420_NO_GENERIC_COUNT_BYPASS');
    write(root, siblingPath, sibling);
    const badCost = JSON.parse(original); badCost.cost = {milliseconds:1}; write(root, relative, badCost);
    assert.throws(() => registry.load(root), /R386_CANVAS_COST_LEGACY_OPAQUE/, 'R550_P420_NO_INVENTED_COST');
    write(root, relative, original);

    // The named initializer, not a hand edit or capture, owns the changed row.
    const old = JSON.parse(original); old.assertions = 124; write(root, relative, old);
    const staged = registry.stageP420Count(root, path.join(root, 'stage'));
    assert.deepEqual(staged.files, [relative], 'R550_P420_GENERATOR_WRITES_ONLY_P420');
    assert.equal(staged.browserExecuted, false, 'R550_P420_GENERATOR_IS_NOT_MEASUREMENT');
    assert.equal(staged.acceptance, false, 'R550_P420_GENERATOR_IS_NOT_ACCEPTANCE');
    const generated = fs.readFileSync(path.join(root, 'stage', relative));
    assert.deepEqual(generated, original, 'R550_P420_GENERATED_BYTES_MATCH_ACTIVE_FRAGMENT');
    assert.ok(!generated.includes(13) && generated.at(-1) === 10, 'R550_P420_GENERATOR_PURE_LF');
    const observedOld = read(path.join(root, relative));
    assert.equal(observedOld.assertions, 124, 'R550_P420_STAGING_DOES_NOT_EDIT_INPUT');
    write(root, relative, generated);
    const repeat = registry.stageP420Count(root, path.join(root, 'stage-again'));
    assert.deepEqual(repeat, staged, 'R550_P420_GENERATOR_IDEMPOTENT');
    assert.deepEqual(fs.readFileSync(path.join(root, 'stage-again', relative)), generated,
      'R550_P420_GENERATOR_REPEATED_BYTES');
    for (const file of protectedFiles) {
      assert.deepEqual(fs.readFileSync(path.join(root, file)), before[file], 'R550_P420_NO_ARCHIVE_REWRITE:' + file);
      assert.deepEqual(fs.readFileSync(path.join(ROOT, file)), before[file], 'R550_P420_REAL_ARCHIVE_UNCHANGED:' + file);
    }
    // Fresh migration preserves the archived bytes, but its active rows must
    // already satisfy the one named current amendment. It is directly loadable.
    const fresh = path.join(root, 'fresh'), oldStage = path.join(root, 'fresh-migration');
    write(fresh, registry.PLAN, before[registry.ARCHIVE_PLAN]);
    write(fresh, registry.GOLDEN, before[registry.ARCHIVE_GOLDEN]);
    const bootstrap = registry.migrate(fresh, {baseSha:JSON.parse(before[registry.META]).baseSha, outdir:oldStage});
    for (const file of bootstrap.files) write(fresh, file, fs.readFileSync(path.join(oldStage, file)));
    assert.equal(read(path.join(fresh, relative)).assertions, 187, 'R550_P420_FRESH_MIGRATION_CURRENT_ROW');
    assert.equal(registry.load(fresh).golden.sections.P420, 187, 'R550_P420_FRESH_MIGRATION_DIRECT_LOAD');
    assert.deepEqual(fs.readFileSync(path.join(fresh, registry.ARCHIVE_GOLDEN)), before[registry.ARCHIVE_GOLDEN],
      'R550_P420_FRESH_MIGRATION_ARCHIVE_BYTES');
    const wrongInput = read(path.join(fresh, relative)); wrongInput.assertions = 186; write(fresh, relative, wrongInput);
    assert.throws(() => registry.stageP420Count(fresh, path.join(root, 'must-refuse')),
      /R550_P420_INITIALIZER_INPUT/, 'R550_P420_INITIALIZER_DOES_NOT_REPAIR_ARBITRARY_DRIFT');
    return {browserExecuted:false, formalAcceptance:false, current:187, historical:124, delta:63,
      counterexamples:['124','186','188','missing','zero','string-count','P353-reassignment','unrelated-count','invented-cost']};
  } finally {
    // These are this diagnostic's own disposable copies, never project data.
    fs.rmSync(root, {recursive:true, force:true});
  }
}
module.exports = {run};
if (require.main === module) run().then(value => console.log(JSON.stringify(value, null, 2)))
  .catch(error => { console.error(error); process.exitCode = 1; });
