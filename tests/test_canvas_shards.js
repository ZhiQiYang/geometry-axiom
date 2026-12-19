'use strict';
/* canvas 分片計畫與彙總核對的純單元測試及反證。收據由登錄表推得的三片執行計畫／golden 合成，
   不啟動瀏覽器；每一種缺片、多片、重複、缺漏、計數漂移、假綠都必須紅。
   三片（C3S）：第 1、2 片是兩個 stateful legacy 區塊，第 3 片只跑獨立模組。
   `plan` 是三片執行計畫；`sequence` 是完整模式的序列（兩個 unit，模組在 P359 之前），
   歷史投影 oracle 一律經 registry.load／legacyView 看序列，逐位元不動。 */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs'), os = require('os'), path = require('path');
const shards = require('../geometry-web/canvas_shards.js');
const registry = require('../geometry-web/canvas_registry.js');
const pfExtension = require('./diagnostics/r355_canvas_extension.cjs');
const pf4aExtension = require('./diagnostics/pf4a_canvas_extension.cjs');
const r400Extension = require('./diagnostics/r400_canvas_extension.cjs');
const r06LegacyExtension = require('./diagnostics/r06_legacy_canvas_extension.cjs');
const r335Extension = require('./diagnostics/r335_canvas_extension.cjs');
const r20ReasonsExtension = require('./diagnostics/r20_param_reasons_canvas_extension.cjs');
const d18CardStaggerExtension = require('./diagnostics/d18_grid_card_stagger_canvas_extension.cjs');
const r03Extension = require('./diagnostics/r03_framing_canvas_extension.cjs');
const r16Extension = require('./diagnostics/r16_canvas_extension.cjs');
const r420Extension = require('./diagnostics/r420_canvas_extension.cjs').historical;
const train3Tail = require('./diagnostics/train3_canvas_tail.cjs');
const workspaceExtension = require('./diagnostics/r396_canvas_extension.cjs');
const touchExtension = require('./diagnostics/r433_canvas_touch_extension.cjs');

const ROOT = path.resolve(__dirname, '..');
// PF-4A (#128): P1284 is an independent measured section after P128 and before
// P353. Project exactly it (plan position and raw golden line) out first, so every
// main oracle below judges the same plan, golden and raw bytes it was written for.
const plan = shards.loadShardPlan(), sequence = shards.loadPlan(), golden = shards.loadGolden();
// First verify every declared extension in the full current union; only
// historical oracles see a projection. All formal receipts retain that union.
const registered = registry.load(ROOT), r16View = r16Extension.registeredView(registered);
const registeredIndependent = [...registered.extensions, ...(registered.drivers || [])];
const registeredCountDelta = Object.values(registered.countAmendments).reduce((sum, row) => sum + row.after - row.before, 0);
const r16Base = {plan:r16Extension.projectPlan(r16View.plan), golden:r16Extension.projectGolden(r16View.golden)};
// P1162 is checked before the historical projection chain. The CLI and current
// complete-coverage tests below still use the unprojected plan and golden.
const touchInput = r16Extension.registeredBeforeTouch(registered);
const touchBase = touchExtension.project(touchInput.golden, touchInput.plan);
// R386: the retired aggregate files are judged through the current legacy
// projection; its golden encoding is byte-identical to the former file.
const legacy = registry.legacyView(ROOT);
const LEGACY_GOLDEN_RAW = registry.encode(legacy.golden);
// R03 (#205): P205 is a later independent measured section after P1284 and before
// P353 (cdp_test.js: P128 -> P1284 -> P205 -> P353). Project exactly it out first, so
// the PF-4A and every older oracle below judge the same 99-section input as on main.
const r03Base = {plan: r03Extension.projectPlan(legacy.plan), golden: r03Extension.projectGolden(legacy.golden)};
function projectR03Raw(rawSource) {
  const raw = String(rawSource).replace(/\r\n/g, '\n');
  const parsed = JSON.parse(raw), count = parsed.sections.P205;
  let withoutLine = raw.replace('    "P205": ' + count + ',\n', '');
  if (withoutLine === raw) withoutLine = raw.replace(/,\n    "P205": \d+\n/, '\n');
  assert.notEqual(withoutLine, raw, 'R03_P205_RAW_LINE_REQUIRED');
  const rebased = withoutLine.replace('  "total": ' + parsed.total + ',\n', '  "total": ' + (parsed.total - count) + ',\n');
  assert.notEqual(rebased, withoutLine, 'R03_TOTAL_LINE_REQUIRED');
  assert.deepEqual(JSON.parse(rebased), r03Extension.projectGolden(parsed), 'R03_ONLY_P205_PROJECTED');
  return rebased;
}
const rawPlan = r03Base.plan, rawGolden = r03Base.golden;
const pf4aBase = {plan: pf4aExtension.projectPlan(rawPlan), golden: pf4aExtension.projectGolden(rawGolden)};
function projectPf4aRaw(rawSource) {
  const raw = String(rawSource).replace(/\r\n/g, '\n');
  const parsed = JSON.parse(raw), count = parsed.sections.P1284;
  const withoutLine = raw.replace('    "P420": 124,\n    "P1284": ' + count + '\n', '    "P420": 124\n');
  assert.notEqual(withoutLine, raw, 'PF4A_P1284_RAW_LAST_LINE_REQUIRED');
  const rebased = withoutLine.replace('  "total": ' + parsed.total + ',\n', '  "total": ' + (parsed.total - count) + ',\n');
  assert.notEqual(rebased, withoutLine, 'PF4A_TOTAL_LINE_REQUIRED');
  assert.deepEqual(JSON.parse(rebased), pf4aExtension.projectGolden(parsed), 'PF4A_ONLY_P1284_PROJECTED');
  return rebased;
}
const beforeR335 = {plan:r335Extension.projectPlan(pf4aBase.plan),golden:r335Extension.projectGolden(pf4aBase.golden)};
const withoutP420 = {plan:train3Tail.withoutPlan(pf4aBase.plan, 'P420'), golden:train3Tail.withoutGolden(pf4aBase.golden, 'P420')};
const COUNT = plan.shards.length;
const COMMIT = 'a'.repeat(40);
const REAL = shards.sourceDigests();
const clone = value => JSON.parse(JSON.stringify(value));
const sum = sections => Object.values(sections).reduce((a, b) => a + b, 0);

// P1161 is the only extension over main ee4519f3's exact 95-section baseline.
// Its exact count was observed in two complete capture partitions using the existing handoff.
// This is a candidate count; final-head strict Canvas replay remains required.
// Train 3 (#426 + #419 + #420): R17's P335 and R01's P420 are independent
// additions. Project exactly their raw lines (P335 192, P420 124 as the last
// key) out of the committed golden bytes first, so every R396 byte pin below
// is checked against the same bytes as before.
function projectR335Raw(rawSource) {
  const raw = rawSource.replace(/\r\n/g, '\n');
  const parsed = JSON.parse(raw);
  assert.equal(parsed.sections.P335, 192, 'TRAIN3_P335_EXACT_COUNT');
  assert.equal(parsed.sections.P420, 124, 'TRAIN3_P420_EXACT_COUNT');
  const withoutP335 = raw.replace('    "P335": 192,\n', '');
  assert.notEqual(withoutP335, raw, 'TRAIN3_P335_RAW_LINE_REQUIRED');
  const withoutP420 = withoutP335.replace('    "P128": 381,\n    "P420": 124\n', '    "P128": 381\n');
  assert.notEqual(withoutP420, withoutP335, 'TRAIN3_P420_RAW_LAST_LINE_REQUIRED');
  const rebased = withoutP420.replace('  "total": ' + parsed.total + ',\n', '  "total": ' + (parsed.total - 192 - 124) + ',\n');
  assert.notEqual(rebased, withoutP420, 'TRAIN3_P335_P420_TOTAL_LINE_REQUIRED');
  assert.deepEqual(JSON.parse(rebased), r420Extension.projectGolden(r335Extension.projectGolden(parsed)), 'TRAIN3_ONLY_P335_P420_PROJECTED');
  return rebased;
}
function projectWorkspaceGolden(value, rawSource = projectR335Raw(projectPf4aRaw(projectR03Raw(LEGACY_GOLDEN_RAW)))) {
  assert.equal(value.sections.P1161, 510, 'R396_P1161_MEASURED_ASSERTION_COUNT');
  assert.equal(value.sections.R06, 55, 'R396_R06_FIVE_ASSERTIONS_INCLUDED');
  const old = clone(value);delete old.sections.P1161;old.total -= 510;
  const raw = rawSource.replace(/\r\n/g, '\n');
  const withoutP1161 = raw.replace('    "P1161": 510,\n', '');
  assert.notEqual(withoutP1161, raw, 'R396_P1161_RAW_LINE_REQUIRED');
  const projected = withoutP1161.replace('  "total": 5341,\n', '  "total": 4831,\n');
  assert.notEqual(projected, withoutP1161, 'R396_R20_D18_REBASED_TOTAL_LINE_REQUIRED');
  assert.equal(shards.lfSha256(Buffer.from(projected)), '9e6fc28a64a5522d5182897193c6d923634ce1b7a2b0454130b972dd6a99292b', 'R396_R20_D18_REBASED_GOLDEN_BYTES_UNCHANGED');
  assert.deepEqual(JSON.parse(projected), old, 'R396_ONLY_P1161_GOLDEN_PROJECTED');
  // #417 adds P76 +2 and P70 +1. Project just those exact bytes to recover
  // the previous R396/R06 baseline; both older byte pins remain unchanged.
  const withoutR20Addition = projected.replace('    "P76": 89,\n', '    "P76": 87,\n');
  assert.notEqual(withoutR20Addition, projected, 'R396_R20_TWO_RAW_LINE_REQUIRED');
  const withoutD18Addition = withoutR20Addition.replace('    "P70": 122,\n', '    "P70": 121,\n');
  assert.notEqual(withoutD18Addition, withoutR20Addition, 'R396_D18_ONE_RAW_LINE_REQUIRED');
  const beforeR20D18 = withoutD18Addition.replace('  "total": 4831,\n', '  "total": 4828,\n');
  assert.notEqual(beforeR20D18, withoutD18Addition, 'R396_R20_D18_PREVIOUS_TOTAL_LINE_REQUIRED');
  assert.equal(shards.lfSha256(Buffer.from(beforeR20D18)), 'ac98a30ec18b56a3249017d983483acda0d457f8111b64f46e5b0d8a37cd8b4b', 'R396_R06_REBASED_GOLDEN_BYTES_UNCHANGED');
  const withoutR06Addition = beforeR20D18.replace('    "R06": 55,\n', '    "R06": 50,\n');
  assert.notEqual(withoutR06Addition, beforeR20D18, 'R396_R06_FIVE_RAW_LINE_REQUIRED');
  const historical = withoutR06Addition.replace('  "total": 4828,\n', '  "total": 4823,\n');
  assert.notEqual(historical, withoutR06Addition, 'R396_HISTORIC_TOTAL_LINE_REQUIRED');
  assert.equal(shards.lfSha256(Buffer.from(historical)), '47731559a71bc01ddb608f114707cda3c664b9d8742e37bd5061d464a028b6ef', 'R396_95_OLD_GOLDEN_BYTES_UNCHANGED');
  assert.equal(old.total, 4831, 'R396_OLD_TOTAL_UNCHANGED');
  return old;
}


function verifyWorkspaceGoldenRebase() {
  const beforeP1161 = projectWorkspaceGolden(r420Extension.projectGolden(beforeR335.golden));
  assert.equal(beforeP1161.sections.R06, 55, 'R396_R06_PLUS_FIVE_RETAINED');
  assert.equal(beforeP1161.total, 4831, 'R396_R06_PLUS_FIVE_95_TOTAL');
  const raw = projectR335Raw(projectPf4aRaw(projectR03Raw(LEGACY_GOLDEN_RAW)));
  const tampered = raw.replace('    "P360": 13,\n', '    "P360": 13, \n');
  assert.notEqual(tampered, raw, 'R396_BYTE_PROBE_CHANGED');
  assert.throws(() => projectWorkspaceGolden(r420Extension.projectGolden(beforeR335.golden), tampered),
    /R396_R20_D18_REBASED_GOLDEN_BYTES_UNCHANGED/, 'R396_BYTE_PIN_REJECTS_WHITESPACE_DRIFT');
}

function result(index, change = r => r) {
  const sections = shards.expectedSections(golden, plan, index), handoff = {};
  if (plan.boundaries[index - 1]) handoff.outgoing = {boundary: index, localStorage: clone(plan.boundaries[index - 1].localStorage), matched: true};
  if (plan.boundaries[index - 2]) handoff.incoming = {boundary: index - 1, localStorage: clone(plan.boundaries[index - 2].localStorage)};
  const r = {schema: 'geometry-cdp-result/1', scope: {mode: 'shard', filters: [], modifiers: [], shard: {index, count: COUNT, ...REAL}},
    completed: true, passedAssertions: sum(sections), failedAssertions: 0, skipped: [], sections,
    sectionOrder: [...plan.shards[index - 1].sections], goldenCompare: 'matched (shard ' + index + '/' + COUNT + ')',
    uncaughtBrowserExceptions: index === 1 ? 1 : 0, unexpectedBrowserExceptions: 0, elapsedSeconds: 600, handoff};
  return change(r) || r;
}
function receipt(index, {run = {}, change, name} = {}) {
  return {name: name || 'canvas-shard-' + index,
    run: {schema: 'geometry-canvas-shard-run/1', shard: index + '/' + COUNT, commit: COMMIT, exitCode: 0, ...run},
    results: [JSON.stringify(result(index, change))]};
}
const complete = () => plan.shards.map(s => receipt(s.index));
const context = {plan, golden, commit: COMMIT, ...REAL};
function red(receipts, pattern, ctx = context) {
  const verdict = shards.verifyComplete(receipts, ctx);
  assert.equal(verdict.passed, false, 'must be red');
  assert.ok(verdict.problems.some(p => pattern.test(p)), JSON.stringify(verdict.problems, null, 1));
}
const moveSection = (r, name, from) => { r.sections[name] = from.sections[name]; r.sectionOrder.unshift(name); r.passedAssertions = sum(r.sections); };

test('已提交的分片計畫恰好覆蓋 golden 全部段落一次，P359 仍是所在片的最後一段', () => {
  assert.deepEqual(r16Base, legacy, 'R16_EXACT_CURRENT_TO_LEGACY_PROJECTION');
  assert.deepEqual(shards.validatePlan(context.plan, context.golden), [], 'R16_ACTUAL_PLAN_COMPLETE');
  assert.deepEqual(Object.keys(context.golden.sections).sort(), [...Object.keys(legacy.golden.sections), ...registeredIndependent.map(row=>row.id)].sort(), 'R16_EXACT_SECTION_UNION');
  assert.equal(context.golden.total, legacy.golden.total + registeredCountDelta + registeredIndependent.reduce((sum,row)=>sum+row.assertions,0), 'R16_EXACT_COUNT_UNION');
  const missing = clone(r16View.plan); missing.shards[1].sections = missing.shards[1].sections.filter(name => name !== 'P1231');
  assert.throws(() => r16Extension.projectPlan(missing), /R16_EXACT_OWNER/, 'R16_MISSING_SECTION_REJECTED');
  const duplicate = clone(r16View.plan); duplicate.shards[0].sections.push('P1231');
  assert.throws(() => r16Extension.projectPlan(duplicate), /R16_EXACT_OWNER/, 'R16_DUPLICATE_OWNER_REJECTED');
  const changed = clone(r16View.golden); changed.sections.P1284++; changed.total++;
  assert.throws(() => r16Extension.projectGolden(changed), /R16_LEGACY_GOLDEN_BYTES/, 'R16_LEGACY_COUNT_DRIFT_REJECTED');
  assert.equal(r16Extension.projectRaw(registry.encode(r16View.golden)), LEGACY_GOLDEN_RAW, 'R16_LEGACY_RAW_BYTES_IN_CURRENT_REGISTRY');
  // Train 3 (#426 + #419 + #420): the R396 P1161 owner checks run on the committed plan
  // with only #420's P420 stripped (exact tail and count checked by train3_canvas_tail.cjs);
  // the historical assertions below then run on the plan with R17's P335 projected out.
  const evidence = require('./helpers/canvas_shards.js');
  const runner = fs.readFileSync(path.join(ROOT, 'geometry-web/cdp_test.js'), 'utf8');
  const source = fs.readFileSync(path.join(ROOT, 'geometry-web/workspace_context_menu_test.js'), 'utf8');
  const header = source.match(/console\.log\('(=== P1161\.[^'\n]+)'\)/)?.[1];
  assert.ok(header, 'R396_REAL_P1161_HEADER');
  assert.match(runner, /if\(inSequence\(2\)\)await runWorkspaceContextMenu\(\);/, 'R396_REAL_SHARD_2_DISPATCH');
  const journal = evidence.createJournal(evidence.buildPlan(withoutP420.golden, withoutP420.plan), '2/2', () => {});
  journal.begin('2/2');
  for (const section of withoutP420.plan.shards[1].sections) {
    journal.section(section, '=== ' + section + '. existing section ===');
    if (section === 'P353') break;
  }
  assert.doesNotThrow(() => journal.section('P1161', header), 'R396_P1161_MUST_HAVE_OWNER');
  assert.deepEqual(withoutP420.plan.shards.map(shard => shard.sections.filter(name => name === 'P1161')), [[], ['P1161']], 'R396_P1161_EXACTLY_ONE_OWNER');
  assert.deepEqual(withoutP420.plan.shards[1].sections.slice(-3), ['P353', 'P1161', 'P359'], 'R396_P1161_EXECUTION_ORDER');
  const {plan,golden}=beforeR335;
  assert.deepEqual(shards.validatePlan(plan, golden), [], 'R06_CANVAS_PLAN: every existing golden section must be assigned');
  assert.equal(COUNT, 3, 'C3S_THREE_SHARDS');
  const all = plan.shards.flatMap(s => s.sections);
  assert.equal(new Set(all).size, all.length);
  assert.deepEqual([...all].sort(), Object.keys(golden.sections).sort());
  const owner = plan.shards.find(s => s.sections.includes('P359'));
  assert.equal(owner.sections.at(-1), 'P359');
  // Train 3: the real tail is P353→P420→P1161→P359; R420's unchanged oracle judges it without P1161.
  const historicalPlan = r420Extension.projectPlan(train3Tail.withoutPlan(plan, 'P1161'));
  assert.deepEqual(historicalPlan, workspaceExtension.project(train3Tail.withoutGolden(golden, 'P420'), train3Tail.withoutPlan(plan, 'P420')).plan,
    'TRAIN3_R420_AND_R396_PROJECT_TO_THE_SAME_BASE_PLAN');
  assert.equal(plan.shards[0].sections.includes('P353'), false, 'R369_P353_SHARD: P353 is not in shard 1');
  assert.deepEqual(historicalPlan.shards[1].sections.slice(-2), ['P353', 'P359'], 'R369_P353_ORDER: P353 immediately precedes the storage-reset suite');
  // Merged with #355: cdp_test.js dispatches P352, P116 (timber reuse), P128 (R02 panel fill), P353, P359.
  assert.deepEqual(historicalPlan.shards[1].sections.slice(-5), ['P352', 'P116', 'P128', 'P353', 'P359'], 'R356_P116_ORDER: reuse runs once before the R02 panel-fill, card-entry and storage-reset suites');
  assert.equal(all.filter(name => name === 'P116').length, 1, 'R356_P116_ONE_OWNER');
  assert.equal(plan.shards[0].sections.includes('R06'), false, 'R06_CANVAS_PLAN: R06 belongs to shard 2');
  const repeatAt = plan.shards[1].sections.indexOf('R06');
  assert.ok(repeatAt > 0, 'R06_CANVAS_PLAN: R06 must appear once after P82');
  assert.deepEqual(plan.shards[1].sections.slice(repeatAt - 1, repeatAt + 2), ['P82', 'R06', 'P80'], 'R06_CANVAS_ORDER');
  assert.equal(plan.boundaries[0].after, plan.shards[0].sections.at(-1));
  assert.equal(plan.boundaries[0].before, plan.shards[1].sections[0]);
  // R369-HANDOFF: CI run 41644829616, job 125947334153, P88 cut at 2026-11-03T13:48:55Z.
  const observed = {"geometry-param-grid-lesson":{"kind":"param-grid-lesson-token"},"geometry-tool-lessons-v1":{"kind":"string-set","values":["canvas:pan","canvas:rect","canvas:select","engineering:first","face:grid","face:guide","face:hole","face:pan","face:redraw","face:select","face:timber","grid:infinite-first"]}};
  assert.deepEqual(plan.boundaries[0].localStorage, observed, 'R369_HANDOFF_ACTUAL: use the real P88 cut, not estimated lessons');
});

test('完整、互斥、逐段相等的三片收據彙總為綠，total 等於 golden', () => {
  verifyWorkspaceGoldenRebase();
  const verdict = shards.verifyComplete(complete(), context);
  assert.deepEqual(verdict.problems, []);
  assert.equal(verdict.passed, true);
  assert.equal(verdict.summary.total, context.golden.total);
  {
  // Keep this historical oracle's input and every assertion byte unchanged.
  const context = touchBase;
  assert.deepEqual([Object.hasOwn(context.golden.sections, 'P1162'),
    context.plan.shards.some(shard => shard.sections.includes('P1162'))], [false, false],
    'R433_P1162_PROJECTED_BEFORE_LEGACY_ORACLES');
  // #400 adds exactly three P90 assertions; project them out before the
  // historical per-section oracles below.
  const beforeR420 = r420Extension.projectGolden(pf4aExtension.projectGolden(r03Extension.projectGolden(legacy.golden)));
  const beforeWorkspace=projectWorkspaceGolden(r335Extension.projectGolden(beforeR420));
  // R06 finding 6 adds exactly five R06 assertions; project them out too.
  // R20 findings 1-3 add exactly two P76 assertions; project them out too.
  // D18 finding 5 adds exactly one P70 assertion; project it out too.
  const golden=d18CardStaggerExtension.projectGolden(r20ReasonsExtension.projectGolden(r06LegacyExtension.projectGolden(r400Extension.projectGolden(pfExtension.projectGolden(beforeWorkspace)))));
  // #353 run 41634950590 attempt 2: 91 sections, P353=355, full total=4002.
  assert.equal(golden.sections.P353, 355, 'R369_P353_GOLDEN: carry the already measured section');
  // #360 and R06 add independent sections. Keep the original 4002/91 contract
  // and every original per-section value, then verify the exact extension.
  const originalSections = {"1":14,"2":3,"3":1,"4":1,"5":1,"6":1,"7":1,"8":0,"9":12,"10":0,"P89":19,"Setup":0,"P3":14,"P4":11,"P5":2,"P6":4,"P7":54,"P8":116,"P9":9,"P10":9,"P11":12,"P12":8,"P13":4,"P14":16,"P15":6,"P16":10,"P17":11,"P18":20,"P19":17,"BF2":5,"BF3":1,"BF4":9,"P20":10,"P21":4,"P22":45,"P32":34,"P33":9,"P34":7,"P35":14,"P36":2,"P37":19,"P38":13,"P39":8,"P40":4,"P41":3,"P42":12,"P43":12,"P44":19,"P45":2,"P46":7,"P47":9,"P48":14,"P49":17,"P50":33,"P51":13,"P52":43,"P53":28,"P57":56,"P62":38,"P63":18,"P64":24,"P65":5,"P66":4,"P68":36,"P69":160,"P67":96,"P70":121,"P71":9,"P78":23,"P87":60,"P88":143,"P72":52,"P72B":50,"P73":69,"P74":52,"P75":37,"P76":87,"P77":134,"P82":16,"P80":23,"P81":14,"P85":31,"P79":87,"P84":33,"P83":16,"P86":20,"P352":1313,"P359":24,"P90":8,"P358":16,"P353":355};
  const original = Object.fromEntries(Object.keys(originalSections).map(name => [name, golden.sections[name]]));
  assert.deepEqual(original, originalSections, 'R369_MAIN_SECTIONS_UNCHANGED');
  assert.equal(sum(original), 4002, 'R369_P353_UNION: 3647 existing assertions plus 355');
  assert.equal(Object.keys(original).length, 91);
  const additions = Object.fromEntries(Object.entries(golden.sections).filter(([name]) => !(name in originalSections) && name !== 'P116'));
  assert.deepEqual(additions, {P360:13, R06:50}, 'R363_SEPARATE_ADDITIONS: P360 13 and R06 50');
  const mainSections = {...original, ...additions};
  assert.equal(sum(mainSections), sum(original) + sum(additions), 'R360_COMPLETE_COUNT_UNION');
  assert.equal(golden.sections.R06, 50, 'R06_CANVAS_GOLDEN: retain the independently measured section');
  assert.equal(sum(mainSections), 4065, 'R363_CANVAS_UNION: unchanged 4002 plus P360 13 plus R06 50');
  assert.equal(Object.keys(mainSections).length, 93);
  // Formal 2/2 run 42170766817 completed all P116 parent cases: 373 pass +
  // one failed final C07 child assertion. The child writes a separate log and
  // never contributes its assertion count to the parent's section. This fixes
  // the executed contract at 374; a red receipt must still fail verification.
  // After the #355 merge `golden` is the committed golden minus R02's exactly
  // projected P128, so P116 must be the only remaining addition over main.
  assert.equal(golden.sections.P116, 374, 'R356_P116_EXECUTED_ASSERTION_COUNT');
  assert.ok(Number.isSafeInteger(golden.sections.P116) && golden.sections.P116 > 0,
    'R356_P116_FULL_GOLDEN_REQUIRED: record the observed full-mode section before accepting shard receipts');
  assert.deepEqual(Object.keys(golden.sections).sort(), [...Object.keys(mainSections), 'P116'].sort(), 'R356_ONLY_NEW_SECTION');
  assert.equal(golden.total, sum(mainSections) + golden.sections.P116, 'R356_COMPLETE_COUNT_UNION');
  assert.equal(Object.keys(golden.sections).length, 94);
  assert.equal(Object.keys(beforeWorkspace.sections).length, 95, 'R355_R356_MERGED_SECTIONS: main 93 plus P116 plus P128');
  assert.equal(Object.keys(pf4aBase.golden.sections).length, 98, 'R420_ONE_ADDITIVE_SECTION: train 3 also keeps P335 and P1161');
  assert.equal(pf4aBase.golden.total, beforeR420.total + r420Extension.P420_ADDED, 'R420_EXACT_COUNT_UNION');
  assert.equal(rawGolden.total, pf4aBase.golden.total + rawGolden.sections.P1284, 'PF4A_EXACT_COUNT_UNION_IN_VERDICT');
  assert.equal(legacy.golden.total, rawGolden.total + legacy.golden.sections.P205, 'R03_EXACT_COUNT_UNION_IN_VERDICT');
  // R445 N4 (7072484935 §7): restore the original patch's R03A union over the
  // current fragment composition: exactly the legacy view plus the independent
  // sections it does not own, P2052 among them at its measured 28.
  const independent = Object.keys(context.golden.sections).filter(name => !Object.hasOwn(legacy.golden.sections, name));
  assert.ok(independent.includes('P2052') && context.golden.sections.P2052 === 28, 'R03A_P2052_REGISTERED_IN_VERDICT');
  assert.equal(context.golden.total, legacy.golden.total + independent.reduce((total, name) => total + context.golden.sections[name], 0), 'R03A_EXACT_COUNT_UNION_IN_VERDICT');
  }
  // R16 judges the complete current union (outer context), not main's R433 projection.
  assert.equal(context.golden.total, legacy.golden.total + registeredCountDelta + registeredIndependent.reduce((sum,row)=>sum+row.assertions,0), 'R16_EXACT_COUNT_UNION_IN_VERDICT');
  assert.equal(verdict.summary.sectionCount, Object.keys(context.golden.sections).length);
  assert.equal(verdict.summary.shards['1'].expectedBrowserExceptions, 1);
});

test('P420 uses a separate header after all unchanged P353 cases under the same dispatch', () => {
  const suite = require('../geometry-web/grid_card_entry_test.js');
  const source = fs.readFileSync(path.join(ROOT,'geometry-web/grid_card_entry_test.js'),'utf8');
  const unbind = ['unbind_cancel','unbind_parameter','unbind_direct','unbind_stale',
    'unbind_other_card','unbind_reject_gap_source','unbind_reject_direct_capture',
    'unbind_reject_last_capability','unbind_reject_remaining_capability'];
  assert.equal(suite.caseIds.length, 43, 'R420_COMPLETE_CASE_SET');
  assert.deepEqual(suite.caseIds.slice(-9), unbind, 'R420_UNBIND_AFTER_LEGACY_CASES');
  assert.deepEqual(suite.caseIds.filter(id => suite.caseSection(id) === 'P420'), unbind, 'R420_EXACT_SECTION_OWNERSHIP');
  assert.ok(suite.caseIds.slice(0,-9).every(id => suite.caseSection(id) === 'P353'), 'R420_LEGACY_CASES_STAY_P353');
  assert.throws(() => suite.caseSection('missing'), /Unknown grid-card case/);
  // Execute the actual loop's header block with inert cases. The same module
  // keeps its one cdp_test.js dispatch; only attribution changes at this boundary.
  const header = /let section = null;\s+for \(const id of selected\) \{([\s\S]*?)\s+currentCase = id;/.exec(source);
  assert.ok(header, 'R420_HEADER_BLOCK_PRESENT');
  const emit = new Function('selected','caseSection','console','let section=null;for(const id of selected){'+header[1]+'}');
  const sectionOf = require('../geometry-web/cdp_floor.js').sectionOf;
  for (const [selected,expected] of [
    [suite.caseIds,['P353','P420']],
    [unbind,['P420']],
    [['entry'],['P353']],
    [['unbind_direct','entry','unbind_stale'],['P420','P353','P420']]
  ]) {
    const headers = [];
    emit(selected,suite.caseSection,{log:message => headers.push(sectionOf(message))});
    assert.deepEqual(headers,expected,'R420_ACTUAL_HEADER_SEQUENCE '+selected.join(','));
  }
});

test('缺一片必紅', () => {
  // C3S_ONLY_TWO_RECEIPTS：三片計畫只收到兩份（任何兩份）都不算完整。
  red([receipt(1), receipt(2)], /缺少第 3\/3 片/);
  red([receipt(1), receipt(2)], /應有 3 份分片收據，實得 2/);
  red([receipt(1), receipt(2)], /彙總：段 P1162:預期 \d+,實得 0\(整段沒有出現/);
  red([receipt(1), receipt(3)], /缺少第 2\/3 片/);
  red([receipt(2), receipt(3)], /缺少第 1\/3 片/);
  red([receipt(2), receipt(3)], /彙總：段 Setup:預期 0,實得 0\(整段沒有出現/);
  red([receipt(1)], /缺少第 2\/3 片/);
});

test('多一片必紅（片號超出計畫或收據數量過多）', () => {
  const extra = receipt(3, {name: 'canvas-shard-4', run: {shard: '4/3'}});
  red([...complete(), extra], /應有 3 份分片收據，實得 4/);
  red([...complete(), extra], /shard 應為 i\/3/);
  red([...complete(), receipt(3, {name: 'canvas-shard-4', run: {shard: '4/4'}})], /shard 應為 i\/3/);
  // C3S_OLD_TWO_SHARD_SCOPE：舊的 i/2 收據不能冒充三片中的任何一片。
  red([receipt(1, {run: {shard: '1/2'}}), receipt(2, {run: {shard: '2/2'}}), receipt(3)], /shard 應為 i\/3，實得 "1\/2"/);
  red([receipt(1), receipt(2, {change: r => { r.scope.shard.count = 2; r.goldenCompare = 'matched (shard 2/2)'; }}), receipt(3)], /不是第 2\/3 片的分片模式/);
});

test('同一片重複出現必紅，即使另一片缺席', () => {
  red([receipt(1), receipt(1), receipt(3)], /第 1 片的收據重複/);
  red([receipt(1), receipt(1), receipt(3)], /缺少第 2\/3 片/);
  red([receipt(1), receipt(2), receipt(3), receipt(3)], /第 3 片的收據重複/);
});

test('段落重複出現在兩片必紅', () => {
  const r1 = result(1);
  red([receipt(1), receipt(2, {change: r => moveSection(r, 'P88', r1)}), receipt(3)], /段 P88 同時出現在第 1 片與第 2 片/);
  // C3S_MODULE_IN_TWO_SHARDS：獨立模組只屬於第 3 片，legacy 片再跑一次就是重複。
  const r3 = result(3), module = plan.shards[2].sections[0];
  red([receipt(1), receipt(2, {change: r => moveSection(r, module, r3)}), receipt(3)], new RegExp('段 ' + module + ' 同時出現在第 2 片與第 3 片'));
  red([receipt(1), receipt(2, {change: r => moveSection(r, module, r3)}), receipt(3)], /實跑段落順序與計畫不同/);
  red([receipt(1, {change: r => moveSection(r, module, r3)}), receipt(2), receipt(3)], new RegExp('段 ' + module + ' 同時出現在第 1 片與第 3 片'));
});

test('段落缺漏必紅', () => {
  const drop = r => { delete r.sections.P359; r.sectionOrder = r.sectionOrder.filter(n => n !== 'P359'); r.passedAssertions = sum(r.sections); };
  red([receipt(1), receipt(2, {change: drop}), receipt(3)], /彙總：段 P359:預期 \d+,實得 0\(整段沒有出現/);
  // C3S_SHARD_3_MISSING_MODULE：第 3 片少跑任何一個模組（頭、中、尾）都必紅。
  const modules = plan.shards[2].sections;
  for (const name of [modules[0], modules[Math.floor(modules.length / 2)], modules.at(-1)]) {
    const dropModule = r => { delete r.sections[name]; r.sectionOrder = r.sectionOrder.filter(n => n !== name); r.passedAssertions = sum(r.sections); };
    red([receipt(1), receipt(2), receipt(3, {change: dropModule})], new RegExp('彙總：段 ' + name + ':預期 \\d+,實得 0\\(整段沒有出現'));
    red([receipt(1), receipt(2), receipt(3, {change: dropModule})], /實跑段落順序與計畫不同/);
  }
});

test('單段計數與 golden 不符必紅，total 也不符', () => {
  const bump = r => { r.sections.P352 += 1; r.passedAssertions = sum(r.sections); };
  red([receipt(1), receipt(2, {change: bump}), receipt(3)], /段 P352:預期 \d+,實得 \d+\(變多/);
  red([receipt(1), receipt(2, {change: bump}), receipt(3)], /不等於 golden total/);
});

test('passedAssertions 與各段加總不守恆必紅', () => {
  red([receipt(1, {change: r => { r.passedAssertions += 1; }}), receipt(2), receipt(3)], /不等於各段加總/);
});

test('某片 failures>0、未預期例外、未跑完、略過群組或失敗段都必紅', () => {
  red([receipt(1, {change: r => { r.failedAssertions = 1; }}), receipt(2), receipt(3)], /失敗斷言 1/);
  red([receipt(1), receipt(2, {change: r => { r.unexpectedBrowserExceptions = 1; }}), receipt(3)], /未預期瀏覽器例外 1/);
  red([receipt(1), receipt(2, {change: r => { r.completed = false; r.fatal = 'CDP timed out'; }}), receipt(3)], /本片沒有跑完：CDP timed out/);
  red([receipt(1, {change: r => { r.skipped = ['P5']; }}), receipt(2), receipt(3)], /有略過群組/);
  red([receipt(1, {change: r => { r.sectionsFailed = {P5: 1}; }}), receipt(2), receipt(3)], /含失敗段/);
  red([receipt(1, {change: r => { r.goldenCompare = 'mismatch (1)'; }}), receipt(2), receipt(3)], /本片 golden 比對結果/);
});

test('真實退出碼非 0 或來源 commit 不同必紅', () => {
  red([receipt(1, {run: {exitCode: 1}}), receipt(2), receipt(3)], /真實退出碼為 1/);
  red([receipt(1, {run: {exitCode: null}}), receipt(2), receipt(3)], /真實退出碼為 null/);
  red([receipt(1), receipt(2, {run: {commit: 'b'.repeat(40)}}), receipt(3)], /來源 commit/);
});

test('完整或部分模式的收據不能冒充分片', () => {
  red([receipt(1, {change: r => { r.scope.mode = 'full'; }}), receipt(2), receipt(3)], /不是第 1\/3 片的分片模式/);
  red([receipt(1), receipt(2, {change: r => { r.scope = {mode: 'partial', filters: ['GEOMETRY_ASSEMBLY_ONLY']}; }}), receipt(3)], /不是第 2\/3 片的分片模式/);
  red([receipt(1, {name: 'canvas-shard-2'}), receipt(2, {name: 'canvas-shard-1'}), receipt(3)], /收據目錄名稱與片號不符/);
});

test('段落集合相同但順序不同（不是同一連續區段）必紅', () => {
  red([receipt(1), receipt(2, {change: r => { r.sectionOrder.reverse(); }}), receipt(3)], /實跑段落順序與計畫不同/);
});

test('切點交接不符必紅：第 1 片交出的與第 2 片收到的都要等於計畫', () => {
  const lessons = 'geometry-tool-lessons-v1';
  red([receipt(1, {change: r => { r.handoff.outgoing.localStorage[lessons].values = ['canvas:select']; }}), receipt(2), receipt(3)], /本片結束時的瀏覽器儲存交接與計畫不符/);
  red([receipt(1, {change: r => { r.handoff.outgoing.matched = false; }}), receipt(2), receipt(3)], /本片結束時的瀏覽器儲存交接與計畫不符/);
  red([receipt(1), receipt(2, {change: r => { delete r.handoff.incoming; }}), receipt(3)], /本片開頭套用的瀏覽器儲存交接與計畫不符/);
  // C3S_INDEPENDENT_SHARD_NO_HANDOFF：只有 P88→P72 一個切點；第 2 片不交出，第 3 片不接收。
  assert.equal(plan.boundaries.length, 1, 'C3S_ONE_BOUNDARY');
  assert.deepEqual(result(3).handoff, {}, 'C3S_INDEPENDENT_SHARD_NO_HANDOFF');
  assert.deepEqual(Object.keys(result(2).handoff), ['incoming'], 'C3S_SECOND_SHARD_ONLY_RECEIVES');
  const cut = clone(plan.boundaries[0].localStorage);
  red([receipt(1), receipt(2), receipt(3, {change: r => { r.handoff.incoming = {boundary: 2, localStorage: cut}; }})], /本片之前沒有切點，不該有接收交接/);
  red([receipt(1), receipt(2, {change: r => { r.handoff.outgoing = {boundary: 2, localStorage: cut, matched: true}; }}), receipt(3)], /本片之後沒有切點，不該有交出交接/);
});

test('執行時的計畫或 golden 與彙總 checkout 不同必紅；golden 多出未分配段時計畫無效', () => {
  red([receipt(1, {change: r => { r.scope.shard.planSha256 = 'd'.repeat(64); }}), receipt(2), receipt(3)], /分片計畫與彙總 checkout 不同/);
  red([receipt(1), receipt(2, {change: r => { r.scope.shard.goldenSha256 = 'd'.repeat(64); }}), receipt(3)], /golden 與彙總 checkout 不同/);
  const grown = clone(golden);grown.sections.P999 = 3;grown.total += 3;
  assert.match(shards.validatePlan(plan, grown).join('\n'), /golden 的段 P999 沒有排進任何一片/);
  red(complete(), /分片計畫：golden 的段 P999/, {...context, golden: grown});
  // R369-DIGEST: exact source bytes, not a copied expected hash.
  const architecture = JSON.parse(require('node:child_process').execFileSync(process.env.PYTHON || 'python3', [
    '-B', '-c', 'import json,sys; sys.path.insert(0,"tests"); from architecture_contract import load_manifest; print(json.dumps(load_manifest("geometry-core/domain-decoupling/product-architecture.json")))',
  ], {cwd: ROOT, encoding: 'utf8'}));
  for (const relative of ['geometry-web/cdp_test.js', 'geometry-web/parameter_workflow_test.js',
    'geometry-web/canvas_shards.js', 'geometry-web/grid_card_entry_test.js']) {
    const entry = architecture.exclusions.find(row => row.path === relative);
    assert.ok(entry, 'R369_EXCLUSION_PRESENT: ' + relative);
    assert.equal(entry.hashMode, 'lf');
    assert.equal(entry.sha256, shards.lfSha256(fs.readFileSync(path.join(ROOT, relative))), 'R369_EXCLUSION_DIGEST: ' + relative);
  }
  const overlapping = clone(plan);overlapping.shards[1].sections.unshift('P88');
  assert.match(shards.validatePlan(overlapping, golden).join('\n'), /段 P88 重複排在第 1 片與第 2 片/);
});

test('C3S 三片執行計畫：兩個 legacy 區塊只含自己的原內容，第 3 片恰為全部獨立模組', () => {
  assert.deepEqual(plan.shards.map(shard => shard.index), [1, 2, 3], 'C3S_THREE_SHARDS');
  assert.deepEqual(plan.shards.map(shard => shard.independent === true), [false, false, true], 'C3S_ONLY_THIRD_IS_INDEPENDENT');
  assert.equal(shards.statefulCount(plan), 2, 'C3S_TWO_STATEFUL_UNITS');
  const modules = registered.extensions.map(row => row.id), drivers = new Set(registered.drivers.map(row => row.id));
  assert.ok(modules.length > 0, 'C3S_MODULES_PRESENT');
  // 第 3 片：恰為登錄表的全部獨立模組，順序即登錄表的決定性順序；不含任何 legacy 或 driver 段。
  assert.deepEqual(plan.shards[2].sections, modules, 'C3S_MODULE_SHARD_EXACT');
  assert.deepEqual(fs.readdirSync(path.join(ROOT, 'geometry-web/canvas_sections')).filter(name => name.endsWith('.js')).map(name => name.slice(0, -3)).sort(),
    [...plan.shards[2].sections].sort(), 'C3S_MODULE_SHARD_IS_THE_MODULE_INVENTORY');
  for (const id of modules) assert.equal(registered.assignment[id], 3, 'C3S_MODULE_ASSIGNED_TO_SHARD_3: ' + id);
  // 第 1、2 片：封存的 legacy 兩區塊原內容與原相對順序，加上錨定的 driver；沒有任何模組。
  const withoutDrivers = sections => sections.filter(id => !drivers.has(id));
  assert.deepEqual(plan.shards[0].sections, registered.baseline.plan.shards[0].sections, 'C3S_LEGACY_UNIT_1_ONLY_ITS_OWN');
  assert.deepEqual(withoutDrivers(plan.shards[1].sections), registered.baseline.plan.shards[1].sections, 'C3S_LEGACY_UNIT_2_ONLY_ITS_OWN');
  assert.deepEqual([...drivers].filter(id => !plan.shards[1].sections.includes(id)), [], 'C3S_DRIVERS_STAY_IN_UNIT_2');
  for (const id of modules) assert.deepEqual(plan.shards.map(shard => shard.sections.filter(name => name === id).length), [0, 0, 1], 'C3S_MODULE_ONE_OWNER: ' + id);
  // 切點、P359、同片相依都不動。
  assert.deepEqual(plan.boundaries, sequence.boundaries, 'C3S_HANDOFF_UNCHANGED');
  assert.deepEqual([plan.boundaries[0].after, plan.boundaries[0].before], ['P88', 'P72'], 'C3S_CUT_AFTER_P88');
  assert.equal(plan.shards[0].sections.at(-1), 'P88');assert.equal(plan.shards[1].sections[0], 'P72');
  assert.equal(plan.shards[1].sections.at(-1), 'P359', 'C3S_P359_LAST_IN_SECOND_SHARD');
  const second = plan.shards[1].sections;
  assert.deepEqual(second.slice(second.indexOf('P83'), second.indexOf('P86') + 1), ['P83', 'P86'], 'C3S_P83_P86_SAME_SHARD');
  // 三片聯集恰為 golden；完整模式的序列不變（模組仍在 legacy 尾段之後、P359 之前）。
  const union = plan.shards.flatMap(shard => shard.sections);
  assert.equal(new Set(union).size, union.length, 'C3S_DISJOINT');
  assert.deepEqual([...union].sort(), Object.keys(golden.sections).sort(), 'C3S_UNION_EQUALS_GOLDEN');
  assert.equal(plan.shards.reduce((total, shard) => total + sum(shards.expectedSections(golden, plan, shard.index)), 0), golden.total, 'C3S_TOTAL_EQUALS_GOLDEN');
  assert.deepEqual(sequence.shards.length, 2, 'C3S_FULL_SEQUENCE_KEEPS_TWO_UNITS');
  assert.deepEqual(sequence.shards.flatMap(shard => shard.sections),
    [...plan.shards[0].sections, ...second.slice(0, -1), ...modules, 'P359'], 'C3S_FULL_SEQUENCE_UNCHANGED');
  assert.deepEqual(sequence, registered.plan, 'C3S_SEQUENCE_IS_THE_REGISTRY_PLAN');
  assert.equal(registered.planSha256, registry.sha(registry.encode(sequence)));
  assert.equal(REAL.planSha256, registry.sha(registry.encode(plan)), 'C3S_RECEIPTS_BIND_THE_THREE_SHARD_PLAN');
  assert.notEqual(REAL.planSha256, registered.planSha256);
  // 計畫層反證：模組漏排、重複歸屬、獨立片放錯位置、獨立片冒出交接，全部無效。
  const missing = clone(plan);missing.shards[2].sections = missing.shards[2].sections.slice(1);
  assert.match(shards.validatePlan(missing, golden).join('\n'), new RegExp('golden 的段 ' + modules[0] + ' 沒有排進任何一片'), 'C3S_PLAN_MISSING_MODULE');
  const twice = clone(plan);twice.shards[1].sections.splice(-1, 0, modules[0]);
  assert.match(shards.validatePlan(twice, golden).join('\n'), new RegExp('段 ' + modules[0] + ' 重複排在第 2 片與第 3 片'), 'C3S_PLAN_MODULE_TWO_OWNERS');
  const stateful = clone(plan);delete stateful.shards[2].independent;
  assert.match(shards.validatePlan(stateful, golden).join('\n'), /boundaries 必須恰好比 stateful 片少一個/, 'C3S_PLAN_THIRD_MUST_BE_INDEPENDENT');
  const leading = clone(plan);leading.shards[0].independent = true;
  assert.match(shards.validatePlan(leading, golden).join('\n'), /第 1 片必須是 stateful 片/, 'C3S_PLAN_FIRST_IS_STATEFUL');
  const sandwiched = clone(plan);sandwiched.shards[1].independent = true;delete sandwiched.shards[2].independent;
  assert.match(shards.validatePlan(sandwiched, golden).join('\n'), /independent 片之後不可再有 stateful 片/, 'C3S_PLAN_INDEPENDENT_TRAILS');
  const extraBoundary = clone(plan);extraBoundary.boundaries.push({after: 'P359', before: modules[0], localStorage: {}});
  assert.match(shards.validatePlan(extraBoundary, golden).join('\n'), /boundaries 必須恰好比 stateful 片少一個/, 'C3S_PLAN_NO_SECOND_BOUNDARY');
  const unknownKey = clone(plan);unknownKey.shards[2].slot = 2;
  assert.match(shards.validatePlan(unknownKey, golden).join('\n'), /只能有 index、sections/, 'C3S_PLAN_SHARD_KEYS');
  const empty = clone(plan);empty.shards[2].sections = [];
  assert.match(shards.validatePlan(empty, golden).join('\n'), /第 3 片沒有段落/, 'C3S_PLAN_EMPTY_MODULE_SHARD');
  // 自動調配與兩位置證明已停用：登錄表不再接受 unit:auto、placement candidate 或三個舊 CLI。
  assert.equal(registered.planning.mode, 'fixed-three-shards', 'C3S_PLACEMENT_FIXED');
  for (const retired of [registry.placementCandidate, registry.importSlots, registry.proposeBalance])
    assert.throws(() => retired(ROOT, {}), /CANVAS_PLACEMENT_RETIRED/, 'C3S_PLACEMENT_RETIRED');
  assert.equal(fs.existsSync(path.join(ROOT, '.github/workflows/canvas-slot-proof.yml')), false, 'C3S_SLOT_PROOF_WORKFLOW_REMOVED');
});

test('原始輸出必須恰有一行 CDP_RESULT；頁面 console 不會被誤認', () => {
  const line = JSON.stringify(result(1));
  assert.deepEqual(shards.resultLines('x\n[console] CDP_RESULT {}\nCDP_RESULT ' + line + '\r\n'), [line]);
  const none = receipt(1);none.results = [];
  red([none, receipt(2)], /應恰有一行 CDP_RESULT，實得 0/);
  const twice = receipt(1);twice.results = [line, line];
  red([twice, receipt(2)], /應恰有一行 CDP_RESULT，實得 2/);
  const broken = receipt(1);broken.results = ['{'];
  red([broken, receipt(2)], /不是合法 JSON/);
});

test('瀏覽器儲存正規化：教學集合不看順序、參數圖解比對當版記號、其餘逐字', () => {
  const token = '["param-grid","參數"]';
  const a = shards.normalizeStorage({storage: {'geometry-tool-lessons-v1': '["b","a","b"]', 'geometry-param-grid-lesson': token, other: 'x'}, paramGridLessonToken: token});
  const b = shards.normalizeStorage({storage: {other: 'x', 'geometry-param-grid-lesson': token, 'geometry-tool-lessons-v1': '["a","b"]'}, paramGridLessonToken: token});
  assert.deepEqual(a, b);
  assert.deepEqual(a['geometry-tool-lessons-v1'], {kind: 'string-set', values: ['a', 'b']});
  assert.deepEqual(a['geometry-param-grid-lesson'], {kind: 'param-grid-lesson-token'});
  const stale = shards.normalizeStorage({storage: {'geometry-param-grid-lesson': 'old'}, paramGridLessonToken: token});
  assert.deepEqual(stale['geometry-param-grid-lesson'], {kind: 'exact', value: 'old'});
  assert.deepEqual(shards.materializeStorage(a, token), {'geometry-param-grid-lesson': token, 'geometry-tool-lessons-v1': '["a","b"]', other: 'x'});
  assert.deepEqual(shards.normalizeStorage({storage: shards.materializeStorage(a, token), paramGridLessonToken: token}), a);
  assert.throws(() => shards.materializeStorage(a, null), /ParamGridLesson/);
  assert.deepEqual(shards.compareStorage(a, b), []);
  assert.equal(shards.compareStorage(a, {...b, extra: {kind: 'exact', value: ''}}).length, 1);
  assert.match(shards.validateStorageRules({k: {kind: 'string-set', values: ['b', 'a']}}, 'x').join(), /排序、不重複/);
  assert.match(shards.validateStorageRules({k: {kind: 'param-grid-lesson-token'}}, 'x').join(), /只用於/);
  assert.deepEqual(shards.validateStorageRules(plan.boundaries[0].localStorage, 'plan'), []);
});

test('GEOMETRY_CDP_SHARD 只接受 1 起算且片數等於計畫的 i/n', () => {
  assert.deepEqual(shards.parseShardSpec('1/3', plan), {index: 1, count: 3});
  assert.deepEqual(shards.parseShardSpec('2/3', plan), {index: 2, count: 3});
  assert.deepEqual(shards.parseShardSpec('3/3', plan), {index: 3, count: 3});
  for (const bad of ['0/3', '4/3', '3', '1/2', '2/2', '1/4', 'a/b', '01/3', ' 1/3'])
    assert.throws(() => shards.parseShardSpec(bad, plan), /GEOMETRY_CDP_SHARD/, bad);
});

test('CLI verify：完整收據 exit 0，缺一片 exit 1，摘要皆寫出', () => {
  const head = 'e'.repeat(40);
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'canvas-shards-'));
  try {
    const write = (dir, index, change) => {
      fs.mkdirSync(path.join(dir, 'canvas-shard-' + index), {recursive: true});
      fs.writeFileSync(path.join(dir, 'canvas-shard-' + index, 'run.json'), JSON.stringify({schema: 'geometry-canvas-shard-run/1', shard: index + '/' + COUNT, commit: head, exitCode: 0}));
      fs.writeFileSync(path.join(dir, 'canvas-shard-' + index, 'cdp.log'), 'CDP_SCOPE {}\n=== x ===\nCDP_RESULT ' + JSON.stringify(result(index, change)) + '\n');
    };
    const good = path.join(root, 'good'), missing = path.join(root, 'missing');
    for (const s of plan.shards) write(good, s.index);
    write(missing, 1);
    const quiet = fn => { const log = console.log, error = console.error; console.log = console.error = () => {}; try { return fn(); } finally { console.log = log; console.error = error; } };
    assert.equal(quiet(() => shards.main(['verify', '--input', good, '--output', path.join(root, 'good.json'), '--commit', head])), 0);
    const summary = JSON.parse(fs.readFileSync(path.join(root, 'good.json'), 'utf8'));
    assert.equal(summary.passed, true);assert.equal(summary.total, golden.total);assert.equal(summary.receipts.length, COUNT);
    assert.equal(quiet(() => shards.main(['verify', '--input', missing, '--output', path.join(root, 'missing.json'), '--commit', head])), 1);
    assert.match(JSON.parse(fs.readFileSync(path.join(root, 'missing.json'), 'utf8')).problems.join('\n'), /缺少第 2\/3 片/);
    // C3S_ONLY_TWO_RECEIPTS（CLI）：兩個 legacy 片都在、獨立模組片缺席，仍是 exit 1。
    const two = path.join(root, 'two');write(two, 1);write(two, 2);
    assert.equal(quiet(() => shards.main(['verify', '--input', two, '--output', path.join(root, 'two.json'), '--commit', head])), 1);
    const twoSummary = JSON.parse(fs.readFileSync(path.join(root, 'two.json'), 'utf8'));
    assert.equal(twoSummary.parts, 3);assert.equal(twoSummary.passed, false);
    assert.match(twoSummary.problems.join('\n'), /缺少第 3\/3 片/);
    assert.throws(() => shards.main(['verify', '--input', good, '--output', path.join(root, 'x.json')]), /40-hex/);
  } finally { fs.rmSync(root, {recursive: true, force: true}); }
});

test('workflow：canvas 三片、每片仍 35 分鐘，彙總核對收據且 P76 自備輸出目錄', async () => {
  const workflow = fs.readFileSync(path.join(ROOT, '.github/workflows/integration-tests.yml'), 'utf8').replace(/\r\n/g, '\n');
  const entries = [...workflow.matchAll(/- suite: canvas\n\s+shard: (\d+)\n\s+timeout: (\d+)/g)].map(m => [Number(m[1]), Number(m[2])]);
  assert.deepEqual(entries, plan.shards.map(s => [s.index, 35]));
  assert.deepEqual(entries, [[1, 35], [2, 35], [3, 35]], 'C3S_WORKFLOW_THREE_SHARDS_35_MINUTES');
  assert.ok(workflow.includes("name: browser (${{ matrix.suite }}${{ matrix.shard && format(' {0}/3', matrix.shard) || '' }})"), 'C3S_WORKFLOW_JOB_NAME');
  assert.ok(!/\/2['"]/.test(workflow.split('\n  browser:\n')[1].split('\n  browser-canvas-complete:\n')[0]), 'C3S_WORKFLOW_NO_TWO_SHARD_ID');
  assert.match(workflow, /\[ "\$GEOMETRY_BROWSER_SUITE" = canvas \] && \[ "\$GEOMETRY_CANVAS_SHARD" = 2 \]; then\n\s+# R116 C09 \/ P90 flake/, 'C3S_FLAKE_REGRESSION_STAYS_WITH_P90');
  assert.match(workflow, /name: canvas-shard-\$\{\{ matrix\.shard \}\}\n\s+path: \$\{\{ runner\.temp \}\}\/canvas-shard-\$\{\{ matrix\.shard \}\}\//, 'C3S_WORKFLOW_ONE_ARTIFACT_PER_SHARD');
  assert.ok(!/- suite: canvas\n\s+timeout:/.test(workflow), 'unsharded canvas entry must be gone');
  assert.match(workflow, /python3 -B \.github\/scripts\/canvas_evidence\.py run --shard "\$GEOMETRY_CANVAS_SHARD\/3" --out "\$receipt"/, 'R367_WORKFLOW_SUPERVISOR: numeric shards must retain raw source-bound receipts');
  const supervisor = fs.readFileSync(path.join(ROOT, '.github/scripts/canvas_evidence.py'), 'utf8');
  assert.match(supervisor, /env = dict\(os\.environ, GEOMETRY_CDP_SHARD=shard,/);
  assert.match(supervisor, /command = \["node", "geometry-web\/cdp_test\.js"\]/);
  assert.match(supervisor, /status = capture\(command, out \/ "stdout\.log", out \/ "stderr\.log", env\)/);
  const job = workflow.split('\n  browser-canvas-complete:\n')[1];
  assert.ok(job, 'aggregator job exists');
  assert.match(job, /\n    needs: browser\n    if: always\(\)\n/);
  assert.match(job, /node --test --test-reporter=spec tests\/test_canvas_shards\.js/);
  assert.match(job, /pattern: canvas-shard-\*/);
  assert.match(job, /python3 -B \.github\/scripts\/canvas_evidence\.py verify --artifacts "\$RUNNER_TEMP\/canvas-shards" --out "\$RUNNER_TEMP\/canvas-complete"/, 'R367_WORKFLOW_UNIFIED_COVERAGE');
  assert.match(job, /EXPECTED_EXECUTION_SHA: \$\{\{ github\.sha \}\}/);
  assert.match(job, /PR_HEAD_SHA: \$\{\{ github\.event\.pull_request\.head\.sha \|\| github\.sha \}\}/);
  assert.ok(!/shard: (?:legacy|extensions)\b|canvas_shards\.js verify --input/.test(workflow), 'R367_SINGLE_SHARD_PATH');
  // Execute the real P353/P359 dispatch statements with inert suite callbacks.
  // This tests driver routing, not browser behavior or the suites' assertions.
  const driverFile = path.join(ROOT, 'geometry-web/cdp_test.js');
  const driver = require(driverFile), driverSource = fs.readFileSync(driverFile, 'utf8');
  const env = {GEOMETRY_TEST_URL:'http://127.0.0.1:1', GEOMETRY_FEEDBACK_DIR:path.join(os.tmpdir(),'r369-config')};
  assert.equal(driver.runConfiguration({...env, GEOMETRY_GRID_CARD_ENTRY_ONLY:'1'}).mode, 'partial', 'R369_P353_SCOPE');
  assert.throws(() => driver.runConfiguration({...env, GEOMETRY_GRID_CARD_ENTRY_ONLY:'1', GEOMETRY_CDP_SHARD:'2/3'}), /one contiguous block/, 'R369_P353_NO_FILTERED_SHARD');
  assert.throws(() => driver.runConfiguration({...env, GEOMETRY_GRID_CARD_ENTRY_CASE:'C01'}), /requires GEOMETRY_GRID_CARD_ENTRY_ONLY/, 'R369_P353_NO_PARTIAL_FULL');
  // Execute the real C07 environment construction. Its child runs one explicit
  // reopen case in a fresh profile, so it cannot inherit the parent's shard.
  const timberSource = fs.readFileSync(path.join(ROOT, 'geometry-web/timber_reuse_test.js'), 'utf8');
  const childStart = timberSource.indexOf('    const env={...process.env};');
  const childEnd = timberSource.indexOf('    for(const pin of pins)', childStart);
  assert.equal(timberSource.split('    const env={...process.env};').length - 1, 1,
    'R356_C07_ONE_CHILD_ENVIRONMENT');
  assert.ok(childStart >= 0 && childEnd > childStart, 'R356_C07_CHILD_ENVIRONMENT_BOUNDARY');
  const childEnvironment = new Function('process', 'receiptPath', 'profile', 'port',
    timberSource.slice(childStart, childEnd) + '\nreturn env;');
  const parentEnvironment = {...env, GEOMETRY_CDP_SHARD:'2/3',
    GEOMETRY_CHROME_PROFILE:path.join(os.tmpdir(), 'r356-parent-profile'), GEOMETRY_CDP_PORT:'19356'};
  const beforeChild = clone(parentEnvironment);
  const freshProfile = path.join(os.tmpdir(), 'r356-c07-fresh-profile');
  const savedReceipt = path.join(os.tmpdir(), 'r356-c07-saved-receipt.json');
  const child = childEnvironment({env:parentEnvironment}, savedReceipt, freshProfile, 29356);
  assert.equal(Object.hasOwn(child, 'GEOMETRY_CDP_SHARD'), false, 'R356_C07_DROPS_PARENT_SHARD');
  assert.deepEqual(parentEnvironment, beforeChild, 'R356_C07_PRESERVES_PARENT_ENVIRONMENT');
  assert.equal(child.GEOMETRY_TIMBER_REUSE_ONLY, '1', 'R356_C07_CHILD_EXPLICIT_SCOPE');
  assert.equal(child.GEOMETRY_TIMBER_REUSE_CASE, 'C07', 'R356_C07_CHILD_EXACT_CASE');
  assert.equal(child.GEOMETRY_R116_FRESH_STAGE, 'open', 'R356_C07_CHILD_OPEN_STAGE');
  assert.equal(child.GEOMETRY_R116_FRESH_RECEIPT, savedReceipt, 'R356_C07_CHILD_SAVED_RECEIPT');
  assert.equal(child.GEOMETRY_CHROME_PROFILE, freshProfile, 'R356_C07_CHILD_FRESH_PROFILE');
  assert.notEqual(child.GEOMETRY_CHROME_PROFILE, parentEnvironment.GEOMETRY_CHROME_PROFILE,
    'R356_C07_CHILD_PROFILE_ISOLATED');
  assert.equal(child.GEOMETRY_CDP_PORT, '29356', 'R356_C07_CHILD_FRESH_PORT');
  assert.notEqual(child.GEOMETRY_CDP_PORT, parentEnvironment.GEOMETRY_CDP_PORT,
    'R356_C07_CHILD_PORT_ISOLATED');
  assert.equal(child.GEOMETRY_TEST_URL, parentEnvironment.GEOMETRY_TEST_URL, 'R356_C07_SAME_TEST_SERVICE');
  assert.equal(child.GEOMETRY_FEEDBACK_DIR, parentEnvironment.GEOMETRY_FEEDBACK_DIR,
    'R356_C07_SAME_ISOLATED_FEEDBACK');
  const childScope = driver.runConfiguration(child);
  assert.equal(childScope.mode, 'partial', 'R356_C07_CHILD_CONFIGURATION_ACCEPTED');
  assert.deepEqual(childScope.filters, ['GEOMETRY_TIMBER_REUSE_ONLY'], 'R356_C07_ONLY_REOPEN_SCOPE');
  assert.deepEqual(childScope.modifiers, [], 'R356_C07_NO_OTHER_SCOPE_MODIFIERS');
  const rows=driverSource.split('\n'), selected=[];
  for (const moduleName of ['./grid_card_entry_test.js','./definition_import_browser_test.js']) {
    const hits=rows.flatMap((row,index)=>row.includes("await require('"+moduleName+"')")?[index]:[]);
    assert.equal(hits.length,1,'R369_P353_DISPATCH_PRESENT: '+moduleName);
    const index=hits[0], line=rows[index];
    const statement=/^\s*if\s*\(/.test(line)?line:rows[index-1]+'\n'+line;
    assert.match(statement,/^\s*if\s*\(/,'R369_P353_GUARDED_DISPATCH');
    selected.push({index,statement});
  }
  selected.sort((a,b)=>a.index-b.index);
  const dispatch=new (async function(){}).constructor('scope','process','inSequence','require','send','eval_','sleep','click','waitForUI','expectNativeDialog','excN',selected.map(row=>row.statement).join('\n'));
  const cases=[
    [{mode:'full'}, {}, ['./grid_card_entry_test.js','./definition_import_browser_test.js']],
    [{mode:'shard',shard:{index:1}}, {}, []],
    [{mode:'shard',shard:{index:2}}, {}, ['./grid_card_entry_test.js','./definition_import_browser_test.js']],
    [{mode:'shard',shard:{index:3}}, {}, []],
    [{mode:'partial'}, {GEOMETRY_GRID_CARD_ENTRY_ONLY:'1'}, ['./grid_card_entry_test.js']],
    [{mode:'partial'}, {GEOMETRY_DEFINITION_IMPORT_ONLY:'1'}, ['./definition_import_browser_test.js']],
    [{mode:'partial'}, {GEOMETRY_PARAMETERS_ONLY:'1'}, []]
  ];
  for (const [scope, flags, expected] of cases) {
    const calls=[],noop=async()=>{};
    await dispatch(scope,{env:flags},n=>scope.mode==='full'||scope.mode==='shard'&&scope.shard.index===n,
      name=>async()=>{calls.push(name);},noop,noop,noop,noop,noop,noop,0);
    assert.deepEqual(calls,expected,'R369_P353_ROUTING: '+JSON.stringify({scope,flags}));
  }
  // R06-CANVAS-CONTRACT-BEGIN: execute the actual routing and receipt statements.
  // The callbacks are inert; this verifies harness routing, not browser behavior.
  const repeatRows = driverSource.split('\n').filter(row => row.includes("await require('./assembly_bay_repeat_test.js')"));
  assert.equal(repeatRows.length, 1, 'R06_CANVAS_DISPATCH: one formal R06 entry');
  const repeatDispatch = new (async function(){}).constructor('scope','process','inSequence','require','send','eval_','sleep','click','drag','waitForUI','excN',repeatRows[0]);
  for (const [scope, flags, expected] of [
    [{mode:'full'}, {}, ['./assembly_bay_repeat_test.js']],
    [{mode:'shard',shard:{index:1}}, {}, []],
    [{mode:'shard',shard:{index:2}}, {}, ['./assembly_bay_repeat_test.js']],
    [{mode:'shard',shard:{index:3}}, {}, []],
    [{mode:'partial'}, {GEOMETRY_ASSEMBLY_ONLY:'1'}, ['./assembly_bay_repeat_test.js']],
    [{mode:'partial'}, {GEOMETRY_PARAMETERS_ONLY:'1'}, []]
  ]) {
    const calls=[],noop=async()=>{};
    await repeatDispatch(scope,{env:flags},n=>scope.mode==='full'||scope.mode==='shard'&&scope.shard.index===n,
      name=>async()=>{calls.push(name);},noop,noop,noop,noop,noop,noop,0);
    assert.deepEqual(calls,expected,'R06_CANVAS_ROUTING: '+JSON.stringify({scope,flags}));
  }
  const footers = driverSource.split('\n').filter(row => row.includes("_log('CDP_RESULT '+JSON.stringify("));
  assert.equal(footers.length,2,'R06_CANVAS_TRACE: success and fatal receipts both exist');
  const first={kind:'controlled-test-event'},failureList=[first],handoff={outgoing:{boundary:1,matched:true}},order=['P77','R06'];
  for (const line of footers) {
    const emitted=[];
    new Function('_log','scope','transportFailureTrace','passN','failN','skipped','sectionPass','sectionFail',
      'sectionOrder','goldenCompare','excN','unexpectedExcN','startedAt','shardHandoff','currentSection','e','sectionTimer',line)(
      value=>emitted.push(JSON.parse(value.slice('CDP_RESULT '.length))),{mode:'partial'},
      {apiFirst:()=>first,apiFailures:()=>failureList,apiComplete:()=>true,first:()=>null},
      50,0,[],{R06:50},{},order,'matched',1,0,Date.now(),handoff,'R06',{message:'controlled-fixture'},{finish:()=>({R06:1})});
    assert.equal(emitted.length,1,'R06_CANVAS_TRACE');
    assert.deepEqual(emitted[0].firstTransportFailure,first,'R06_CANVAS_TRACE');
    assert.deepEqual(emitted[0].apiTransportFailures,failureList,'R06_CANVAS_TRACE: preserve the complete R06 API trace');
    assert.equal(emitted[0].apiTransportTraceComplete,true,'R06_CANVAS_TRACE');
    assert.deepEqual(emitted[0].sectionOrder,order,'R06_CANVAS_RECEIPT: preserve #369 order');
    assert.deepEqual(emitted[0].handoff,handoff,'R06_CANVAS_RECEIPT: preserve #369 handoff');
    assert.equal(emitted[0].unexpectedBrowserExceptions,0,'R06_CANVAS_RECEIPT');
  }
  // R06-CANVAS-CONTRACT-END.
  // R369-P76: load the real complete P76 module with only its TEMP location
  // redirected. Stop at its first browser call, then exercise the real disk.
  // A fresh second shard has never run P1's screenshot directory creation.
  const fresh = fs.mkdtempSync(path.join(os.tmpdir(), 'r369-p76-'));
  const file = path.join(ROOT, 'geometry-web/parameter_workflow_test.js');
  const requireAtFile = require('node:module').createRequire(file);
  const moduleObject = {exports: {}};
  const scopedRequire = name => name === 'os' ? {...os, tmpdir: () => fresh} : requireAtFile(name);
  const stop = new Error('R369_P76_FIRST_BROWSER_CALL');
  const calls = [];
  try {
    require('node:vm').runInNewContext(fs.readFileSync(file, 'utf8'), {
      require: scopedRequire, module: moduleObject, Buffer, console: {log() {}}
    }, {filename: file});
    await assert.rejects(moduleObject.exports({
      send: async command => {calls.push(command); throw stop;},
      eval_: async () => {}, sleep: async () => {}, click: async () => {},
      waitForUI: async () => {}, exceptionCount: () => 0
    }), error => error === stop);
    assert.deepEqual(calls, ['Emulation.setDeviceMetricsOverride']);
    const target = path.join(fresh, 'geometry-tests', 'parameter-mobile.png');
    assert.ok(fs.existsSync(path.dirname(target)), 'R369_P76_OUTPUT_DIR: fresh shard owns its screenshot directory');
    const bytes = Buffer.from('r369-screenshot-io-probe');
    fs.writeFileSync(target, bytes);
    assert.deepEqual(fs.readFileSync(target), bytes);
  } finally { fs.rmSync(fresh, {recursive: true, force: true}); }
});

/* The original 19 assertion-journal controls, now attached to the same numeric
   plan as the 20 main controls above. These are pure fixtures, not UI receipts. */
const vm = require('node:vm');
const S = require('./helpers/canvas_shards.js');
const H = require('../geometry-web/cdp_test.js');
const copy = value => structuredClone(value);
function fixturePlan(count=2) {
  const fixtureGolden={schema:'geometry-cdp-sections/1',mode:'full',total:count+5,
    sections:{Setup:0,'1':count,P83:1,P86:1,P900:1,P901:2}};
  const numericPlan={schema:'geometry-cdp-shards/1',
    shards:[{index:1,sections:['Setup','1']},{index:2,sections:['P83','P86']},{index:3,independent:true,sections:['P900','P901']}],
    boundaries:[{after:'1',before:'P83',localStorage:{lesson:{kind:'exact',value:'done'}}}]};
  return S.buildPlan(fixtureGolden,numericPlan);
}
function fixtureShard(evidencePlan,id) {
  const events=[],journal=S.createJournal(evidencePlan,id,event=>events.push(event));
  for(const unit of S.unitsFor(evidencePlan,id)){
    journal.begin(unit.id);
    for(const key of unit.sections){
      journal.section(key,'=== '+key+'. fixture ===');
      for(let i=0;i<evidencePlan.golden.sections[key];i++)journal.assertion(true,key+' assertion '+i);
    }
    journal.end(unit.id);
  }
  journal.finish();
  const sections=S.projection(evidencePlan,id),index=evidencePlan.shards.indexOf(id)+1;
  const numericPlan=evidencePlan.numericPlan,handoff={};
  if(numericPlan.boundaries[index-1])handoff.outgoing={boundary:index,
    localStorage:copy(numericPlan.boundaries[index-1].localStorage),matched:true};
  if(numericPlan.boundaries[index-2])handoff.incoming={boundary:index-1,
    localStorage:copy(numericPlan.boundaries[index-2].localStorage)};
  return {events,result:{schema:'geometry-cdp-result/1',completed:true,
    passedAssertions:sum(sections),failedAssertions:0,sections,skipped:[],
    sectionOrder:[...numericPlan.shards[index-1].sections],handoff,
    unexpectedBrowserExceptions:0,uncaughtBrowserExceptions:0,
    goldenCompare:'matched (shard '+id+')',
    scope:{mode:'shard',shard:{index,count:evidencePlan.shards.length,
      planSha256:evidencePlan.sourceHashes['geometry-web/canvas_shards.json'],
      goldenSha256:evidencePlan.sourceHashes['geometry-web/cdp_sections.golden.json']},
      evidencePlanSha256:evidencePlan.sha256,filters:[],modifiers:[]}}};
}
function rejects(code,action){assert.throws(action,error=>error.code===code,code);}
function configEnv() {
  return {GEOMETRY_TEST_URL:'http://127.0.0.1:18839/',
    GEOMETRY_FEEDBACK_DIR:path.join(os.tmpdir(),'canvas-pure-config')};
}

test('current numeric plan partitions every current key exactly once without fixed counts',()=>{
  assert.deepEqual(S.IDS,['1/3','2/3','3/3'],'R367_NUMERIC_SHARDS_ONLY');
  const evidencePlan=S.loadPlan(ROOT),keys=evidencePlan.units.flatMap(unit=>unit.sections);
  assert.equal(keys.length,new Set(keys).size);
  assert.deepEqual([...keys].sort(),Object.keys(evidencePlan.golden.sections).sort());
  assert.equal(sum(evidencePlan.golden.sections),evidencePlan.golden.total);
  assert.deepEqual(evidencePlan.numericPlan,plan,'R367_ONE_CANONICAL_PLAN');
  assert.deepEqual(evidencePlan.units.map(unit=>unit.id),S.IDS);
  for(const unit of evidencePlan.units) {
    assert.equal(unit.owner,unit.id);
    assert.equal(unit.orderedSections,true);
  }
  const second=evidencePlan.units.find(unit=>unit.id==='2/3').sections;
  assert.deepEqual(second.slice(second.indexOf('P83'),second.indexOf('P86')+1),['P83','P86']);
  assert.deepEqual(second.slice(second.indexOf('R06')-1,second.indexOf('R06')+2),['P82','R06','P80']);
  assert.equal(second.at(-1),'P359','C3S_P359_LAST_IN_SECOND_UNIT');
  assert.deepEqual(evidencePlan.units.find(unit=>unit.id==='3/3').sections,registered.extensions.map(row=>row.id),'C3S_JOURNAL_MODULE_UNIT');
  assert.equal(evidencePlan.sourceHashes['geometry-web/canvas_shards.json'],REAL.planSha256,'R367_AGGREGATE_PLAN_DIGEST');
  assert.equal(evidencePlan.sourceHashes['geometry-web/cdp_sections.golden.json'],REAL.goldenSha256,'R367_AGGREGATE_GOLDEN_DIGEST');
  for(const relative of [...registry.load(ROOT).sourceFiles,'geometry-web/canvas_shards.js',
    'geometry-web/grid_card_entry_test.js','geometry-web/identity_ledger_browser_test.js',
    'geometry-web/cutting_plan_test.js','geometry-web/assembly_bay_repeat_test.js']) {
    assert.equal(evidencePlan.sourceHashes[relative],relative.endsWith('.zip')?registry.sha(fs.readFileSync(path.join(ROOT,relative))):shards.lfSha256(fs.readFileSync(path.join(ROOT,relative))),
      'R367_SOURCE_CLOSURE: '+relative);
  }
});
test('new independent section requires explicit ownership in the current numeric plan',()=>{
  const fixture=fixturePlan(),grown=copy(fixture.golden),numericPlan=copy(fixture.numericPlan);
  grown.sections.P999=3;grown.total+=3;
  rejects('CANVAS_PLAN_INVALID',()=>S.buildPlan(grown,numericPlan));
  numericPlan.shards[1].sections.push('P999');
  const evidencePlan=S.buildPlan(grown,numericPlan);
  assert.equal(S.projection(evidencePlan,'2/3').P999,3);
  assert.ok(!Object.hasOwn(S.projection(evidencePlan,'1/3'),'P999'));
  assert.ok(!Object.hasOwn(S.projection(evidencePlan,'3/3'),'P999'));
});
test('full and partial predicates keep the canonical harness routing result',()=>{
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/cdp_test.js'),'utf8');
  const lines=source.split('\n').filter(line=>/const (?:inSequence|notOtherShard)=/.test(line));
  assert.equal(lines.length,2,'R367_CANONICAL_ROUTING');
  const gates=new Function('scope',lines.join('\n')+';return {inSequence,notOtherShard};');
  for(const mode of ['full','partial']) {
    const gate=gates({mode});
    for(const index of [1,2,3]) {
      assert.equal(gate.inSequence(index),mode==='full');
      assert.equal(gate.notOtherShard(index),true);
    }
  }
  for(const index of [1,2,3]) {
    const gate=gates({mode:'shard',shard:{index}});
    for(const wanted of [1,2,3]) {
      assert.equal(gate.inSequence(wanted),index===wanted);
      assert.equal(gate.notOtherShard(wanted),index===wanted);
    }
  }
  assert.ok(!/ownsCanvasUnit|runCanvasUnit/.test(source),'R367_NO_SECOND_ROUTER');
  // C3S：獨立模組只有一個派送點，位置仍在 legacy 尾段之後、P359 之前；完整模式照原順序跑，
  // 分片模式只有第 3 片跑；P359 留在第 2 片。部分模式的模組入口維持原樣。
  const rows=source.split('\n'),calls=rows.flatMap((row,index)=>row.includes('canvasRegistry.dispatch(')?[index]:[]);
  assert.equal(calls.length,2,'C3S_ONE_MODULE_SLOT_PLUS_PARTIAL_ENTRY');
  assert.match(rows[calls[0]-1],/^  if\(process\.env\.GEOMETRY_CANVAS_MODULE_ONLY\)\{$/,'C3S_PARTIAL_MODULE_ENTRY_KEPT');
  assert.match(rows[calls[0]],/\{allowCandidates:true\}\);$/,'C3S_PARTIAL_MODULE_ENTRY_KEPT');
  assert.match(rows[calls[1]],/^  if\(inSequence\(3\)\)await canvasRegistry\.dispatch\(.*\{slot:canvasRegistry\.MODULE_SHARD\}\);$/,'C3S_MODULES_ONLY_IN_SHARD_3');
  const last=rows.findIndex(row=>row.includes("await require('./definition_import_browser_test.js')")),menu=rows.findIndex(row=>row==='  if(inSequence(2))await runWorkspaceContextMenu();');
  assert.ok(menu>=0&&menu<calls[1]&&calls[1]<last,'C3S_MODULE_SLOT_BETWEEN_LEGACY_TAIL_AND_P359');
  assert.match(rows[last],/^  if\(inSequence\(2\)\|\|process\.env\.GEOMETRY_DEFINITION_IMPORT_ONLY\)/,'C3S_P359_STAYS_IN_SECOND_SHARD');
  assert.match(source,/\n  if\(isCanvasShard\(scope\)&&scope\.shard\.index>1&&scope\.shard\.index<=shards\.statefulCount\(shards\.loadShardPlan\(\)\)\)await applyShardHandoff\(scope\.shard\.index-1\);\n/,'C3S_INDEPENDENT_SHARD_HAS_NO_HANDOFF');
  // 用真的 registry.dispatch 驗證三種模式選到的模組（以無副作用的替身執行模組）。
  const picked=async scope=>{const ran=[],real=require('node:module')._load,M=require('node:module');
    M._load=function(request,...rest){const file=String(request).replace(/\\/g,'/');
      const hit=/\/geometry-web\/canvas_sections\/(P[0-9]+)\.js$/.exec(file);return hit?async()=>{ran.push(hit[1]);}:real.call(this,request,...rest);};
    try{await registry.dispatch(ROOT,scope,{eval_:async()=>({local:{},session:{}})},{slot:registry.MODULE_SHARD});}finally{M._load=real;}
    return ran;};
  return (async()=>{
    const modules=registered.extensions.map(row=>row.id);
    assert.deepEqual(await picked({mode:'full'}),modules,'C3S_FULL_MODE_RUNS_EVERY_MODULE_IN_ORDER');
    assert.deepEqual(await picked({mode:'shard',shard:{index:3}}),modules,'C3S_SHARD_3_RUNS_EVERY_MODULE_IN_ORDER');
    assert.deepEqual(await picked({mode:'shard',shard:{index:1}}),[],'C3S_SHARD_1_RUNS_NO_MODULE');
    assert.deepEqual(await picked({mode:'shard',shard:{index:2}}),[],'C3S_SHARD_2_RUNS_NO_MODULE');
  })();
});
test('harness syntax and numeric outer gate retain every late first-shard block',()=>{
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/cdp_test.js'),'utf8');new vm.Script(source);
  assert.match(source,/shardJournal=canvasEvidence\.createJournal\(/,'R367_HARNESS_JOURNAL');
  assert.match(source,/shardJournal\.begin\(id\)/,'R367_HARNESS_JOURNAL_BEGIN');
  assert.match(source,/shardJournal\.end\(scope\.shard\.index\+'\/'\+scope\.shard\.count\)/,'R367_HARNESS_JOURNAL_END');
  assert.match(source,/shardJournal\.finish\(\)/,'R367_HARNESS_JOURNAL_FINISH');
  const start=source.indexOf('const inSequence='),end=source.indexOf("await require('./project_audit_test.js')");
  for(const key of ['P53.','P57–P61.','P62.','P63.','P64.','P65.','P66.'])
    assert.ok(source.indexOf('=== '+key)>start&&source.indexOf('=== '+key)<end,key);
  assert.ok(end<source.indexOf("await require('./composition_canvas_test.js')"));
});
test('CANVAS_FAKE_SCOPE rejects old aliases, unknown, mixed, modifier and golden-update shard scopes',()=>{
  const env=configEnv();
  // C3S：舊的兩片片號 1/2、2/2 與 modules 別名一樣被拒；合法的 1/3、2/3、3/3 由下方 harness 測試逐一執行。
  for(const shard of ['', 'other','legacy','extensions','modules','0/3','1/2','2/2'])
    assert.throws(()=>H.runConfiguration({...env,GEOMETRY_CDP_SHARD:shard}),/GEOMETRY_CDP_SHARD/);
  assert.throws(()=>H.runConfiguration({...env,GEOMETRY_CDP_SHARD:'3/3',GEOMETRY_CANVAS_MODULE_ONLY:'1',GEOMETRY_CANVAS_MODULE:'P1162'}),e=>e.code==='CANVAS_FAKE_SCOPE','C3S_SHARD_3_IS_NOT_THE_PARTIAL_MODULE_ENTRY');
  for(const extra of [
    {GEOMETRY_GRID_SYSTEM_ONLY:'1'}, {GEOMETRY_GRID_SYSTEM_ONLY:''},
    {GEOMETRY_ENGINEERING_WORKFLOW_ONLY:'1',GEOMETRY_ENGINEERING_EXAMPLE_ONLY:'1'},
    {GEOMETRY_ENGINEERING_EXAMPLE_ONLY:''}
  ]) rejects('CANVAS_FAKE_SCOPE',()=>H.runConfiguration({...env,GEOMETRY_CDP_SHARD:'1/3',...extra}));
  for(const value of ['1',''])
    assert.throws(()=>H.runConfiguration({...env,GEOMETRY_CDP_SHARD:'1/3',GEOMETRY_CDP_UPDATE_GOLDEN:value}),/never updates golden/);
  assert.equal(H.runConfiguration(env).mode,'full');
});
test('controlled verdicts use actual harness hooks and repeated headers preserve section ordinals',()=>{
  const evidencePlan=fixturePlan(3),events=[],j=S.createJournal(evidencePlan,'1/3',event=>events.push(event));
  const file=path.join(ROOT,'geometry-web/cdp_test.js'),moduleObject={exports:{}};
  const source=fs.readFileSync(file,'utf8')+
    '\nmodule.exports.probeRecord=recordLog;module.exports.probeJournal=value=>{shardJournal=value;};';
  vm.runInNewContext(source,{require:require('node:module').createRequire(file),module:moduleObject,
    __dirname:path.dirname(file),process,Buffer,URL,console:{log(){}},setTimeout,clearTimeout},{filename:file});
  const driver=moduleObject.exports;
  driver.probeJournal(j);j.begin('1/3');
  driver.probeRecord('=== Setup. fixture');
  driver.probeRecord('=== 1. fixture');
  assert.deepEqual(events.filter(event=>event.type==='section').map(event=>event.section),['Setup','1'],
    'R367_HARNESS_JOURNAL_HEADERS: record the section before any controlled assertion');
  driver.probeRecord('two verdicts',driver.explicitVerdict('✓'),driver.explicitVerdict('✓'));
  driver.probeRecord('[console]','✓ ✗');
  driver.probeRecord('=== 1b. repeated');
  driver.probeRecord('third',driver.explicitVerdict('✓'));
  assert.deepEqual(events.filter(event=>event.type==='section').map(event=>event.section),['Setup','1','1'],
    'R367_HARNESS_JOURNAL: actual recordLog must journal every real header');
  assert.deepEqual(events.filter(event=>event.type==='assertion').map(event=>event.ordinal),[1,2,3],
    'R367_HARNESS_VERDICTS: actual recordLog must journal each controlled verdict');
  j.end('1/3');j.finish();
});
test('original exact counts and actual zero-count events form a complete positive aggregate',()=>{
  const evidencePlan=fixturePlan(),verified=evidencePlan.shards.map(id=>{
    const trace=fixtureShard(evidencePlan,id);return S.verifyTrace(evidencePlan,id,trace.events,trace.result);
  });
  assert.deepEqual(S.verifyAggregate(evidencePlan,verified).sections,{'1':2,Setup:0,P83:1,P86:1,P900:1,P901:2});
  const changed=copy(verified);changed[0].assertions++;
  rejects('CANVAS_FAKE_SUMMARY',()=>S.verifyAggregate(evidencePlan,changed));
  // C3S：恰好三份；只有兩份、多一份、模組片被 legacy 片重複持有都拒絕。
  assert.equal(verified.length,3);
  rejects('CANVAS_MISSING_SHARD',()=>S.verifyAggregate(evidencePlan,verified.slice(0,2)));
  rejects('CANVAS_MISSING_SHARD',()=>S.verifyAggregate(evidencePlan,[...verified,copy(verified[2])]));
  rejects('CANVAS_DUPLICATE_SHARD',()=>S.verifyAggregate(evidencePlan,[verified[0],verified[2],copy(verified[2])]));
  const stolen=copy(verified);stolen[1].sections.P900=1;stolen[1].assertions++;
  rejects('CANVAS_OVERLAPPING_SECTION',()=>S.verifyAggregate(evidencePlan,stolen));
  const dropped=copy(verified);delete dropped[2].sections.P901;dropped[2].assertions-=2;
  rejects('CANVAS_GOLDEN_CHANGED',()=>S.verifyAggregate(evidencePlan,dropped));
});
test('CANVAS_MISSING_SHARD rejects a missing real shard',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');
  rejects('CANVAS_MISSING_SHARD',()=>S.verifyAggregate(evidencePlan,[S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result)]));
});
test('CANVAS_DUPLICATE_SHARD rejects duplicate ownership despite valid-looking totals',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3'),shard=S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result);
  const third=fixtureShard(evidencePlan,'3/3');
  rejects('CANVAS_DUPLICATE_SHARD',()=>S.verifyAggregate(evidencePlan,[shard,copy(shard),S.verifyTrace(evidencePlan,'3/3',third.events,third.result)]));
});
test('CANVAS_GOLDEN_CHANGED rejects a changed current golden and any new min threshold',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');evidencePlan.golden.sections['1']=3;
  rejects('CANVAS_COUNT_DRIFT',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
  rejects('CANVAS_GOLDEN_NOT_EXACT',()=>S.buildPlan({schema:'geometry-cdp-sections/1',mode:'full',total:1,sections:{Setup:{min:1}}},{}));
});
test('CANVAS_ZERO_SECTION_DROPPED rejects an omitted zero key while assertion totals stay unchanged',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');
  trace.events=trace.events.filter(event=>event.section!=='Setup').map((event,seq)=>({...event,seq}));
  rejects('CANVAS_MISSING_SECTION',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
});
test('CANVAS_COUNT_DRIFT rejects both fewer and extra controlled assertions',()=>{
  const evidencePlan=fixturePlan();
  for(const delta of [-1,1]){
    const changed=fixturePlan(2+delta),trace=fixtureShard(changed,'1/3');
    trace.result.scope.evidencePlanSha256=evidencePlan.sha256;
    rejects('CANVAS_COUNT_DRIFT',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
  }
});
test('CANVAS_FAKE_SUMMARY rejects incomplete, partial, altered-count and handoff summaries',()=>{
  const evidencePlan=fixturePlan();
  for(const mutate of [r=>{r.completed=false;},r=>{r.passedAssertions++;}]){
    const trace=fixtureShard(evidencePlan,'1/3');mutate(trace.result);
    rejects('CANVAS_FAKE_SUMMARY',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
  }
  for(const mutate of [r=>{r.scope.mode='full';},r=>{r.scope.evidencePlanSha256='0'.repeat(64);},
    r=>{r.scope.filters=['GEOMETRY_GRID_SYSTEM_ONLY'];},r=>{r.scope.modifiers=['GEOMETRY_ENGINEERING_EXAMPLE_ONLY'];}]){
    const trace=fixtureShard(evidencePlan,'1/3');mutate(trace.result);
    rejects('CANVAS_FAKE_SCOPE',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
  }
  for(const id of evidencePlan.shards)for(const mutate of [
    r=>{r.sectionOrder.reverse();},r=>{r.handoff=Object.keys(r.handoff).length?{}:{incoming:{boundary:2,localStorage:{}}};},
    r=>{r.scope.shard.planSha256='0'.repeat(64);},r=>{r.scope.shard.goldenSha256='0'.repeat(64);},
    r=>{r.unexpectedBrowserExceptions=1;}
  ]){
    const trace=fixtureShard(evidencePlan,id);mutate(trace.result);
    rejects('CANVAS_NUMERIC_RECEIPT',()=>S.verifyTrace(evidencePlan,id,trace.events,trace.result));
  }
});
test('CANVAS_UNOWNED_EXECUTION rejects running another shard instead of hiding assertions',()=>{
  const evidencePlan=fixturePlan(),j=S.createJournal(evidencePlan,'1/3',()=>{});
  rejects('CANVAS_UNOWNED_EXECUTION',()=>j.begin('2/3'));
  j.begin('1/3');rejects('CANVAS_UNOWNED_EXECUTION',()=>j.section('P83','=== P83. unowned'));
  // C3S：legacy 片不能跑模組段；模組片不能跑 legacy 段。
  rejects('CANVAS_UNOWNED_EXECUTION',()=>j.section('P900','=== P900. module in a legacy shard'));
  const modules=S.createJournal(evidencePlan,'3/3',()=>{});modules.begin('3/3');
  rejects('CANVAS_UNOWNED_EXECUTION',()=>modules.section('P86','=== P86. legacy in the module shard'));
  modules.section('P900','=== P900. fixture');modules.assertion(true,'only one of two modules ran');
  rejects('CANVAS_MISSING_SECTION',()=>modules.end('3/3'));
});
test('CANVAS_ASSERTION_NOT_MASKED rejects a saved false verdict, with restored journal passing',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');
  const bad=copy(trace.events);bad.find(event=>event.type==='assertion').passed=false;
  rejects('CANVAS_ASSERTION_FAILED',()=>S.verifyTrace(evidencePlan,'1/3',bad,trace.result));
  assert.equal(S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result).assertions,2);
});
test('CANVAS_P86_WITHOUT_PRODUCER rejects consumer execution before its real producer',()=>{
  const evidencePlan=fixturePlan(),j=S.createJournal(evidencePlan,'2/3',()=>{});j.begin('2/3');
  rejects('CANVAS_DEPENDENCY_ORDER',()=>j.section('P86','=== P86. consumer first'));
});
test('journal corruption, missing unit end and fake headers cannot certify a complete run',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');
  const bad=copy(trace.events);bad.at(-1).seq++;
  rejects('CANVAS_JOURNAL_SEQUENCE',()=>S.verifyTrace(evidencePlan,'1/3',bad,trace.result));
  rejects('CANVAS_MISSING_UNIT',()=>S.verifyTrace(evidencePlan,'1/3',trace.events.slice(0,-1),trace.result));
  const header=copy(trace.events);header.find(event=>event.type==='section').header='=== P86. wrong';
  rejects('CANVAS_SECTION_HEADER',()=>S.verifyTrace(evidencePlan,'1/3',header,trace.result));
});
test('original harness full/partial configuration still performs no browser work when imported',()=>{
  const env=configEnv();
  const helperFile=path.join(ROOT,'tests/helpers/canvas_shards.js'),moduleObject={exports:{}};
  const requireAtFile=require('node:module').createRequire(helperFile);
  const scopedRequire=name=>name==='../../geometry-web/canvas_shards.js'
    ? {...requireAtFile(name),loadPlan(){throw Error('R367_IMPORT_READ_NUMERIC_PLAN');}}
    : requireAtFile(name);
  assert.doesNotThrow(()=>vm.runInNewContext(fs.readFileSync(helperFile,'utf8'),{
    require:scopedRequire,module:moduleObject,__dirname:path.dirname(helperFile)
  },{filename:helperFile}),'R367_IMPORT_MUST_NOT_READ_PLAN');
  assert.equal(H.runConfiguration(env).mode,'full');
  assert.equal(H.runConfiguration({...env,GEOMETRY_GRID_SYSTEM_ONLY:'1'}).mode,'partial');
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/cdp_test.js'),'utf8');
  const boot=source.slice(source.indexOf('if(require.main===module)'));
  const block=boot.match(/if\(scope\.mode==='shard'\)\{\n([\s\S]*?)\n    \}/);
  assert.ok(block,'R367_HARNESS_SOURCE_BINDING: the real shard boot must bind the evidence plan');
  const initialize=new Function('scope','canvasEvidence','_log','shardJournal',
    block[1]+'\nreturn {scope,shardJournal};');
  for(const id of S.IDS) {
    const scope=H.runConfiguration({...env,GEOMETRY_CDP_SHARD:id});
    assert.equal(scope.mode,'shard');
    assert.equal(scope.shard.index+'/'+scope.shard.count,id);
    const emitted=[],initialized=initialize(scope,S,line=>emitted.push(line),null);
    assert.equal(initialized.scope.evidencePlanSha256,S.loadPlan(ROOT).sha256,'R367_HARNESS_SOURCE_BINDING');
    assert.ok(initialized.shardJournal,'R367_HARNESS_SOURCE_BOUND_JOURNAL');
    assert.deepEqual(emitted.map(line=>JSON.parse(line.slice('CANVAS_SHARD_EVENT '.length))),
      [{seq:0,type:'unit-begin',unit:id}],'R367_HARNESS_SOURCE_BOUND_BEGIN');
  }
  rejects('CANVAS_RUNTIME_ENDPOINT',()=>H.runConfiguration({...env,GEOMETRY_TEST_URL:'http://example.com:18839/',GEOMETRY_CDP_SHARD:'1/3'}));
});
test('a different CDP result schema cannot reuse a valid current assertion journal',()=>{
  const evidencePlan=fixturePlan(),trace=fixtureShard(evidencePlan,'1/3');trace.result.schema='other';
  rejects('CANVAS_RESULT_SCHEMA',()=>S.verifyTrace(evidencePlan,'1/3',trace.events,trace.result));
});

test('PF4A_CANVAS_PLAN: P1284 is one measured section between P128 and P353 in the real merged plan', () => {
  assert.deepEqual(shards.validatePlan(rawPlan, rawGolden), [], 'PF4A_RAW_PLAN_COMPLETE');
  const all = rawPlan.shards.flatMap(shard => shard.sections);
  assert.equal(all.filter(name => name === 'P1284').length, 1, 'PF4A_ONE_OWNER');
  // PF-4A adds one independent section after the unchanged P128 workflow; judged
  // without the other independent owners (R17 P335, train 3 P420/P1161).
  const others = new Set(['P335', 'P420', 'P1161']), pf4aView = clone(rawPlan);
  for (const row of pf4aView.shards) row.sections = row.sections.filter(name => !others.has(name));
  assert.deepEqual(pf4aView.shards[1].sections.slice(-6), ['P352', 'P116', 'P128', 'P1284', 'P353', 'P359'], 'R356_P116_ORDER: reuse runs once before the R02 panel-fill, live-grid, card-entry and storage-reset suites');
  assert.ok(Number.isSafeInteger(rawGolden.sections.P1284) && rawGolden.sections.P1284 > 0, 'PF4A_FULL_BROWSER_RECEIPT_REQUIRED');
  assert.equal(Object.keys(rawGolden.sections).length, Object.keys(pf4aBase.golden.sections).length + 1, 'PF4A_MERGED_SECTIONS: unchanged sections plus P1284');
  assert.equal(Object.keys(rawGolden.sections).length, 99, 'PF4A_TRAIN3_MERGED_SECTIONS: main 98 plus P1284');
  assert.equal(rawGolden.total, pf4aBase.golden.total + rawGolden.sections.P1284, 'PF4A_EXACT_COUNT_UNION');
  const real = shards.sourceDigests();
  assert.deepEqual(real, REAL, 'PF4A_RECEIPTS_BIND_THE_REAL_FILES');
});
