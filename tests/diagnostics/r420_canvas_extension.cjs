'use strict';
// #420 adds one independent section after the frozen P353 card-entry suite.
// Complete 43-case baseline: CI run 43763762744 / job 132964157706, source
// a63ed964302c16c964a294baecd6155626116294, grid_card_entry_mutations.json.
// Historical baseline: P353=355, P420=124. Keep that exact oracle below.
// R550-B: the reviewed R01/R54 source at 8764a0d7d54129730332ed3c001a7f5a2dc133d3
// changes only unbind_cancel's successful check invocations: 23 -> 86. The
// other eight P420 cases retain 101, hence current P420 is exactly 187.
// COUNT_CHANGES is an AUTHORED expectation, not a Chrome count/cost receipt.
// Final-head complete browser shards and their coverage verifier are required.
const assert = require('node:assert/strict');
const clone = value => JSON.parse(JSON.stringify(value));
const P353_UNCHANGED = 355;
const P420_HISTORICAL_ADDED = 124;
const draftChecks = prefix => [
  prefix + '_PREVIEW_OPENS', 'UNBIND_ONE_EXPLICIT_OPERATION', 'UNBIND_VALID_CANDIDATE', 'UNBIND_IMPACT_VISIBLE',
  prefix + '_CANCEL_DRAFT_BYTES', 'UNBIND_ONE_EXPLICIT_OPERATION', 'UNBIND_VALID_CANDIDATE', 'UNBIND_IMPACT_VISIBLE',
  'CONFIRM_REACHABLE', prefix + '_CONFIRM_DRAFT_STALE', prefix + '_UNDO_DRAFT_VALID'
];
const COUNT_CHANGES = Object.freeze([
  ...['UNBIND_DIRTY_SOURCE','UNBIND_RETAINED_RAW','UNBIND_RULE_DRAFT'].map(prefix => ({
    id:prefix, removed:[prefix + '_BLOCKED', prefix + '_BLOCKED'], added:draftChecks(prefix)
  })),
  {id:'DISCARD_NEW_DRAFTS', removed:[], added:['DISCARD_QUESTION','DISCARD_QUESTION','DISCARD_QUESTION']},
  {id:'DETACH_BINDING_DRAFT', removed:[], added:[
    'DETACH_BINDING_DRAFT_PREVIEW_OPENS','DETACH_BINDING_DRAFT_CANCEL_ATOMIC','DETACH_BINDING_DRAFT_PREVIEW_MOBILE',
    'CONFIRM_REACHABLE','DETACH_BINDING_DRAFT_CONFIRM_SAME_DRAFT','DETACH_BINDING_DRAFT_UNDO']},
  {id:'DETACH_NO_DRAFT', removed:[], added:['CONFIRM_REACHABLE','DETACH_NO_DRAFT_REOPENED','DETACH_NO_DRAFT_UNDO']},
  {id:'DETACH_DECISION_11', removed:[], added:[
    'DETACH_VERTEX_DRAFT_BLOCKED','DETACH_GROWTH_DRAFT_BLOCKED','DETACH_SURFACE_SELECTION_BLOCKED']},
  ...['APPLY_BINDING_DRAFT','BOUNDARY_BINDING_DRAFT'].map(prefix => ({id:prefix, removed:[], added:[
    prefix + '_PREVIEW_OPENS',prefix + '_CANCEL_ATOMIC','CONFIRM_REACHABLE',prefix + '_CONFIRM_SAME_DRAFT',prefix + '_UNDO',
    ...(prefix === 'BOUNDARY_BINDING_DRAFT' ? [prefix + '_UNDO_DRAFT_VALID'] : [])
  ]})),
  {id:'WORLD_DECISION_11', removed:[], added:['BOUNDARY_SURFACE_SELECTION_BLOCKED','APPLY_VERTEX_DRAFT_BLOCKED']},
  {id:'CAPACITY', removed:[], added:['ENTRY_CARD_VISIBLE','UNBIND_UNSAVED_INPUT_REJECTED','DETACH_UNSAVED_INPUT_REJECTED',
    'APPLY_UNSAVED_INPUT_REJECTED','BOUNDARY_UNSAVED_INPUT_REJECTED']},
  {id:'SPACE_ONLY', removed:[], added:['APPLY_SPACE_ONLY_PREVIEWS','BOUNDARY_SPACE_ONLY_PREVIEWS','DETACH_SPACE_ONLY_PREVIEWS']}
].map(row => Object.freeze({...row, removed:Object.freeze(row.removed), added:Object.freeze(row.added)})));
const P420_COUNT_DELTA = COUNT_CHANGES.reduce((sum, row) => sum + row.added.length - row.removed.length, 0);
const P420_ADDED = P420_HISTORICAL_ADDED + P420_COUNT_DELTA;

function checkGolden(value, count) {
  assert.ok(Number.isSafeInteger(count) && count > 0, 'R420_MEASURED_ASSERTION_COUNT_REQUIRED');
  assert.equal(value.schema, 'geometry-cdp-sections/1', 'R420_GOLDEN_SCHEMA');
  assert.equal(value.mode, 'full', 'R420_GOLDEN_FULL_MODE');
  assert.equal(value.sections.P353, P353_UNCHANGED, 'R420_P353_UNCHANGED');
  assert.equal(value.sections.P420, count, 'R420_P420_EXECUTED_ASSERTION_COUNT');
  assert.equal(value.total, Object.values(value.sections).reduce((a,b) => a+b,0), 'R420_GOLDEN_FULL_SUM');
}
function removeGolden(value, count) {
  checkGolden(value, count);
  const projected = clone(value);
  delete projected.sections.P420;
  projected.total -= count;
  return projected;
}
const projectGolden = value => removeGolden(value, P420_ADDED);
const projectHistoricalGolden = value => removeGolden(value, P420_HISTORICAL_ADDED);
function projectToHistorical(value) {
  checkGolden(value, P420_ADDED);
  const projected = clone(value);
  projected.sections.P420 = P420_HISTORICAL_ADDED;
  projected.total -= P420_COUNT_DELTA;
  return projected;
}
function projectFragmentRaw(rawSource, historicalRaw) {
  const raw = Buffer.from(rawSource), old = Buffer.from(historicalRaw);
  const currentLine = Buffer.from('  "assertions": ' + P420_ADDED + ',\n');
  const historicalLine = Buffer.from('  "assertions": ' + P420_HISTORICAL_ADDED + ',\n');
  const at = raw.indexOf(currentLine);
  assert.ok(at >= 0 && raw.lastIndexOf(currentLine) === at, 'R550_P420_FRAGMENT_ONE_EXACT_COUNT_LINE');
  // Do not parse/re-encode: every byte outside this one authored count is pinned.
  const projected = Buffer.concat([raw.subarray(0, at), historicalLine, raw.subarray(at + currentLine.length)]);
  assert.deepEqual(projected, old, 'R550_P420_FRAGMENT_HISTORICAL_BYTES');
  return projected;
}

function projectPlan(value) {
  assert.equal(value.shards.length, 2, 'R420_P420_TWO_SHARDS');
  assert.deepEqual(value.shards.map(shard => shard.sections.filter(name => name === 'P420')), [[],['P420']],
    'R420_P420_EXACTLY_ONCE_IN_SECOND_SHARD');
  assert.deepEqual(value.shards[1].sections.slice(-3), ['P353','P420','P359'], 'R420_P420_AFTER_P353_BEFORE_STORAGE_RESET');
  const projected = clone(value);
  const second = projected.shards[1].sections;
  second.splice(second.indexOf('P420'),1);
  return projected;
}

const historical = Object.freeze({P353_UNCHANGED,P420_ADDED:P420_HISTORICAL_ADDED,
  projectGolden:projectHistoricalGolden,projectPlan});
module.exports = {P353_UNCHANGED,P420_ADDED,P420_COUNT_DELTA,COUNT_CHANGES,projectGolden,projectPlan,
  projectToHistorical,projectFragmentRaw,historical};
