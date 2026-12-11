'use strict';
// R16 / U123-H:A owns exactly one added section over the active fragmented
// main. P205 remains in that main. The older 99-section pin is a second exact
// projection, never a replacement expected value or a subset comparison.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const SECTION = 'P1231';
const BASE_SHA = '1b1c66749786c238042e3ba1c3917b1ad33b31bc';
const BASE_GOLDEN_SHA256 = 'cfbe3dc18bf983b3ea3d468c456c8dfddf33e893e5ed85916edfaa2be7e87bca';
const REGISTRY_BASE_SHA = '883e68688f6480a5f1de6e86e6a056cc20339cb9';
const REGISTRY_GOLDEN_SHA256 = '0acd8bdccce2eb3aae13b94bd04d9dfa89521dcd58d085e0e634698d4ca41e7b';
const encode = value => JSON.stringify(value, null, 2) + '\n';
const sha256 = value => crypto.createHash('sha256').update(value).digest('hex');
const clone = value => JSON.parse(JSON.stringify(value));
function projectP205Golden(value) {
  // Existing P205 was measured as 25 before R16. This is its retained value,
  // not a newly inferred P1231 count; the ordinary R03 oracle also stays active.
  assert.equal(value.sections.P205, 25, 'R16_P205_COUNT');
  const projected = clone(value);
  delete projected.sections.P205; projected.total -= 25;
  return projected;
}
function projectP205Raw(rawSource) {
  const raw = String(rawSource).replace(/\r\n/g, '\n'), value = JSON.parse(raw);
  const projected = projectP205Golden(value);
  const line = '    "P205": 25\n';
  assert.equal(raw.split(',\n' + line).length, 2, 'R16_P205_RAW_LINE_REQUIRED');
  const withoutLine = raw.replace(',\n' + line, '\n');
  const totalLine = '  "total": ' + value.total + ',\n';
  assert.equal(withoutLine.split(totalLine).length, 2, 'R16_P205_TOTAL_LINE_REQUIRED');
  const oldRaw = withoutLine.replace(totalLine, '  "total": ' + projected.total + ',\n');
  assert.equal(sha256(oldRaw), BASE_GOLDEN_SHA256, 'R16_LEGACY_RAW_BYTES');
  assert.deepEqual(JSON.parse(oldRaw), projected, 'R16_ONLY_P205_PROJECTED');
  return oldRaw;
}
function projectGolden(value) {
  assert.equal(value.schema, 'geometry-cdp-sections/1', 'R16_GOLDEN_SCHEMA');
  assert.equal(value.mode, 'full', 'R16_GOLDEN_FULL_MODE');
  const count = value.sections[SECTION];
  assert.ok(Number.isSafeInteger(count) && count > 0, 'R16_FULL_BROWSER_CAPTURE_REQUIRED');
  assert.ok(Object.values(value.sections).every(Number.isSafeInteger), 'R16_EXACT_COUNTS');
  assert.equal(value.total, Object.values(value.sections).reduce((a, b) => a + b, 0), 'R16_FULL_SUM');
  const projected = clone(value);
  delete projected.sections[SECTION]; projected.total -= count;
  assert.equal(sha256(encode(projectP205Golden(projected))), BASE_GOLDEN_SHA256, 'R16_LEGACY_GOLDEN_BYTES');
  return projected;
}
function projectPlan(value) {
  assert.equal(value.shards.length, 2, 'R16_TWO_SHARDS');
  assert.deepEqual(value.shards.map(shard => shard.sections.filter(name => name === SECTION)), [[], [SECTION]], 'R16_EXACT_OWNER');
  const at = value.shards[1].sections.indexOf(SECTION);
  assert.deepEqual(value.shards[1].sections.slice(at - 1, at + 2), ['P1161', SECTION, 'P359'], 'R16_EXACT_NEIGHBORS');
  assert.equal(value.shards[1].sections.at(-1), 'P359', 'R16_STORAGE_RESET_LAST');
  const projected = clone(value); projected.shards[1].sections.splice(at, 1);
  return projected;
}
function projectRaw(rawSource) {
  const raw = String(rawSource).replace(/\r\n/g, '\n');
  const value = JSON.parse(raw), old = projectGolden(value), count = value.sections[SECTION];
  const suffix = ',\n    "' + SECTION + '": ' + count + '\n';
  assert.equal(raw.split(suffix).length, 2, 'R16_ADDED_RAW_LINE');
  const withoutLine = raw.replace(suffix, '\n');
  const totalLine = '  "total": ' + value.total + ',\n';
  assert.equal(withoutLine.split(totalLine).length, 2, 'R16_TOTAL_RAW_LINE');
  const projected = withoutLine.replace(totalLine, '  "total": ' + old.total + ',\n');
  assert.equal(sha256(projected), REGISTRY_GOLDEN_SHA256, 'R16_LEGACY_RAW_BYTES');
  projectP205Raw(projected);
  assert.deepEqual(JSON.parse(projected), old, 'R16_ONLY_ADDED_SECTION_PROJECTED');
  return projected;
}
function registeredView(current, retained = [SECTION]) {
  // Caller first uses the original registry loader: strict for formal tests,
  // explicitly allowCandidates only for Node diagnostics or measurement.
  // No unknown section is projected away. Every independently registered
  // extension is checked in the complete union before selecting R16's layer.
  const legacyIds = current.baseline.ids, extensions = [...current.extensions, ...(current.drivers || [])];
  const ids = [...legacyIds, ...extensions.map(row => row.id)];
  assert.equal(new Set(ids).size, ids.length, 'R16_REGISTRY_UNIQUE_IDS');
  assert.deepEqual(Object.keys(current.golden.sections).sort(), [...ids].sort(), 'R16_REGISTRY_EXACT_UNION');
  assert.deepEqual(current.plan.shards.flatMap(row => row.sections).sort(), [...ids].sort(), 'R16_REGISTRY_EXACT_PARTITION');
  assert.equal(current.golden.total, Object.values(current.golden.sections).reduce((a,b)=>a+b,0), 'R16_REGISTRY_EXACT_TOTAL');
  assert.equal(extensions.filter(row=>row.id===SECTION).length, 1, 'R16_REGISTERED_SECTION_REQUIRED');
  assert.ok(Array.isArray(retained) && retained.includes(SECTION) && new Set(retained).size === retained.length,
    'R16_REGISTERED_VIEW_SCOPE');
  for (const id of retained)
    assert.equal(extensions.filter(row=>row.id===id).length, 1, 'R16_REGISTERED_SCOPE_REQUIRED:' + id);
  for (const row of extensions) {
    assert.ok(Number.isSafeInteger(row.assertions) && row.assertions >= 0, 'R16_REGISTERED_COUNT');
    assert.equal(current.golden.sections[row.id], row.assertions, 'R16_REGISTERED_COUNT:' + row.id);
  }
  // Check the complete program before any later fragment leaves this view.
  // Frozen counts/order/handoff do not depend on the set of arriving PRs.
  const legacySet = new Set(legacyIds), baseline = current.baseline;
  assert.deepEqual(current.plan.shards.map(row=>row.index), baseline.plan.shards.map(row=>row.index),
    'H5_HISTORY_LEGACY_OWNERS');
  // A frozen legacy count may differ from the archive only by a separately
  // reviewed named amendment (R550 P420). projectHistoricalCounts rejects any
  // amendment inventory other than that exact contract before it is used here.
  const registry = require('../../geometry-web/canvas_registry.js');
  registry.projectHistoricalCounts(current, current.golden);
  const amendments = current.countAmendments || {};
  for (const id of legacyIds)
    assert.equal(current.golden.sections[id], amendments[id] ? amendments[id].after : baseline.golden.sections[id],
      'H5_HISTORY_LEGACY_COUNT:' + id);
  for (const shard of current.plan.shards) {
    const old = baseline.plan.shards.find(row=>row.index===shard.index);
    assert.deepEqual(shard.sections.filter(id=>legacySet.has(id)), old.sections, 'H5_HISTORY_LEGACY_ORDER');
  }
  const observedBoundary = clone(current.plan.boundaries);
  assert.equal(observedBoundary[0].after, current.plan.shards[0].sections.at(-1), 'H5_HISTORY_HANDOFF_TAIL');
  observedBoundary[0].after = baseline.plan.boundaries[0].after;
  assert.deepEqual(observedBoundary, baseline.plan.boundaries, 'H5_HISTORY_HANDOFF');
  const fullOrder = current.plan.shards.flatMap(row=>row.sections);
  for (const row of extensions) {
    const shard = current.plan.shards.find(part=>part.sections.includes(row.id));
    const owner = row.unit === 'auto' ? current.assignment[row.id] : row.unit;
    assert.equal(shard.index, owner, 'H5_HISTORY_REGISTERED_OWNER:' + row.id);
    const at = shard.sections.indexOf(row.id);
    if (row.execution.kind === 'module') {
      const old = baseline.plan.shards.find(part=>part.index===owner).sections;
      const anchor = owner === 1 ? old.at(-1) : old.at(-2);
      assert.ok(at > shard.sections.indexOf(anchor) &&
        (owner === 1 || at < shard.sections.indexOf('P359')), 'H5_HISTORY_REGISTERED_SLOT:' + row.id);
      for (const after of row.order.after || [])
        assert.ok(fullOrder.indexOf(after) < fullOrder.indexOf(row.id), 'H5_HISTORY_REGISTERED_ORDER:' + row.id);
      for (const before of row.order.before || [])
        assert.ok(fullOrder.indexOf(row.id) < fullOrder.indexOf(before), 'H5_HISTORY_REGISTERED_ORDER:' + row.id);
    } else {
      const anchor = row.order.anchor;
      assert.ok(shard.sections.indexOf(anchor.after) < at && at < shard.sections.indexOf(anchor.before),
        'H5_HISTORY_REGISTERED_DRIVER:' + row.id);
    }
  }
  const other = new Set(extensions.filter(row=>!retained.includes(row.id)).map(row=>row.id));
  const plan = clone(current.plan), golden = clone(current.golden);
  for (const shard of plan.shards) shard.sections = shard.sections.filter(id=>!other.has(id));
  // A separately proven slot-1 extension may have moved the observed boundary
  // tail. This exact projection removes that declared extension as well.
  plan.boundaries[0].after = current.baseline.plan.boundaries[0].after;
  delete plan.registryCandidate; delete plan.registryPlanning;
  for (const id of other) { golden.total -= golden.sections[id]; delete golden.sections[id]; }
  // Full-union validation above uses the current exact counts. Only this
  // historical R16 input receives the separately reviewed P420 count amendment.
  return {plan, golden:require('../../geometry-web/canvas_registry.js').projectHistoricalCounts(current, golden)};
}
// Check the exact shared tail while both modules are present. Remove only
// P1231 for R433's original judge; preserve P2052, handoff and every other row.
function beforeTouch(golden, plan) {
  const count = golden.sections[SECTION];
  assert.ok(Number.isSafeInteger(count) && count >= 0, 'R16_R433_HEIGHT_COUNT');
  assert.deepEqual(plan.shards.map(shard => shard.sections.filter(id => id === SECTION)),
    [[], [SECTION]], 'R16_R433_HEIGHT_OWNER');
  assert.deepEqual(plan.shards[1].sections.slice(-4), ['P1161', 'P1162', SECTION, 'P359'], 'R16_R433_EXACT_TAIL');
  const projectedPlan = clone(plan), projectedGolden = clone(golden);
  const sections = projectedPlan.shards[1].sections;
  sections.splice(sections.indexOf(SECTION), 1);
  delete projectedGolden.sections[SECTION];
  projectedGolden.total -= count;
  return {golden: projectedGolden, plan: projectedPlan};
}
function registeredBeforeTouch(current) {
  // Formal callers have already loaded every current module and its original
  // cost/source receipt. The historical R16/R433 judge keeps its original
  // modules and the pre-existing R03A driver; later modules/drivers are checked by
  // the same complete-union validation in registeredView, not a per-PR allowlist.
  const view = registeredView(current, [SECTION, 'P1162', 'P2052']);
  return beforeTouch(view.golden, view.plan);
}
function fromFullResult(baseRaw, basePlan, currentPlan, result) {
  assert.equal(sha256(baseRaw), REGISTRY_GOLDEN_SHA256, 'R16_TRUSTED_BASE_BYTES');
  projectP205Raw(baseRaw);
  const base = JSON.parse(baseRaw);
  const projectedPlan = projectPlan(currentPlan);
  assert.deepEqual(projectedPlan.shards, basePlan.shards, 'R16_LEGACY_PLAN_ORDER');
  assert.deepEqual(projectedPlan.boundaries, basePlan.boundaries, 'R16_HANDOFF_UNCHANGED');
  assert.equal(result.schema, 'geometry-cdp-result/1', 'R16_RESULT_SCHEMA');
  assert.equal(result.scope.mode, 'full', 'R16_CAPTURE_FULL_MODE');
  assert.deepEqual(result.scope.filters, [], 'R16_CAPTURE_NO_FILTER');
  assert.deepEqual(result.scope.modifiers, [], 'R16_CAPTURE_NO_MODIFIER');
  assert.equal(result.completed, true, 'R16_CAPTURE_COMPLETE');
  assert.equal(result.failedAssertions, 0, 'R16_CAPTURE_ZERO_FAILURES');
  assert.deepEqual(result.skipped, [], 'R16_CAPTURE_NO_SKIP');
  assert.ok(!result.fatal && !result.sectionsFailed, 'R16_CAPTURE_NO_FATAL');
  assert.equal(result.unexpectedBrowserExceptions, 0, 'R16_CAPTURE_NO_UNEXPECTED_EXCEPTION');
  assert.equal(result.goldenCompare, 'matched', 'R16_ORIGINAL_FULL_COMPARISON_REQUIRED');
  assert.deepEqual(result.sectionOrder, currentPlan.shards.flatMap(shard => shard.sections), 'R16_COMPLETE_SECTION_ORDER');
  assert.deepEqual(Object.keys(result.sections).sort(), [...Object.keys(base.sections), SECTION].sort(), 'R16_EXACT_ADDITIVE_SET');
  for (const [name, count] of Object.entries(base.sections))
    assert.equal(result.sections[name], count, 'R16_UNCHANGED_SECTION:' + name);
  const count = result.sections[SECTION];
  assert.ok(Number.isSafeInteger(count) && count > 0, 'R16_CAPTURE_POSITIVE_COUNT');
  assert.equal(result.passedAssertions, base.total + count, 'R16_CAPTURE_EXACT_TOTAL');
  // Preserve all historical bytes/order. Only total and the final new line grow.
  const golden = clone(base); golden.sections[SECTION] = count; golden.total += count;
  const raw = encode(golden);
  projectRaw(raw);
  return raw;
}
function fromRegisteredFullResult(baseRaw, basePlan, current, result) {
  const view = registeredView(current);
  assert.deepEqual(Object.keys(result.sections).sort(), Object.keys(current.golden.sections).sort(), 'R16_FULL_REGISTERED_EXACT_UNION');
  for (const [id,count] of Object.entries(current.golden.sections))
    assert.equal(result.sections[id], count, 'R16_FULL_REGISTERED_COUNT:' + id);
  assert.equal(result.passedAssertions, current.golden.total, 'R16_FULL_REGISTERED_TOTAL');
  assert.deepEqual(result.sectionOrder, current.plan.shards.flatMap(row=>row.sections), 'R16_FULL_REGISTERED_ORDER');
  // The complete observed union has already matched the complete expected
  // union. Only the legacy oracle receives the exact R16 projection.
  const scoped = clone(result), keep = new Set(Object.keys(view.golden.sections));
  scoped.sections = Object.fromEntries(Object.entries(result.sections).filter(([id])=>keep.has(id)));
  scoped.sectionOrder = result.sectionOrder.filter(id=>keep.has(id));
  scoped.passedAssertions = Object.values(scoped.sections).reduce((a,b)=>a+b,0);
  const historical = require('../../geometry-web/canvas_registry.js').projectHistoricalCounts(current,
    {schema:'geometry-cdp-sections/1',mode:'full',sections:scoped.sections,total:scoped.passedAssertions});
  scoped.sections = historical.sections;
  scoped.passedAssertions = historical.total;
  return fromFullResult(baseRaw, basePlan, view.plan, scoped);
}
module.exports = {SECTION, BASE_SHA, BASE_GOLDEN_SHA256, REGISTRY_BASE_SHA,
  REGISTRY_GOLDEN_SHA256, encode, sha256, projectGolden, projectPlan, projectRaw,
  projectP205Golden, projectP205Raw, registeredView, beforeTouch, registeredBeforeTouch, fromFullResult, fromRegisteredFullResult};
