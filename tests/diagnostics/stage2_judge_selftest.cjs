'use strict';

// 這裡只驗裁判與報告，不啟動 Chromium，不是產品驗收收據。
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const implementation = path.join(__dirname, 'stage2_judge.cjs');

test('H7_JUDGE_IMPLEMENTATION_REQUIRED', () => {
  assert.ok(fs.existsSync(implementation), 'H7_JUDGE_IMPLEMENTATION_REQUIRED：走查分類裁判尚未交付');
});

// T 先套時，缺檔紅在上面的具名斷言；不把 MODULE_NOT_FOUND 冒充負控制。
if (fs.existsSync(implementation)) {
  const { RunJournal, ProductGap, EnvironmentBlocked, HarnessFailure } = require('./stage2_judge.cjs');
  const definitions = () => [
    { id: 'H7_S01', title: '匯入底圖', owners: ['H7'], assertions: ['H7_PDF_IMPORTED'] },
    { id: 'H7_S02', title: '描出第一間房', owners: ['H6'], assertions: ['H7_ROOM_WIDTH', 'H7_ROOM_HEIGHT'] },
    { id: 'H7_S03', title: '整屋下角材', owners: ['H1', 'H2'], assertions: ['H7_WHOLE_HOUSE_FRAMED'] },
  ];
  const makeRun = (width = 1400) => new RunJournal({
    metadata: { executionKind: 'synthetic-unit', viewport: { width, height: width === 390 ? 844 : 900 } },
    steps: definitions(),
  });
  async function passImport(run) {
    return run.step('H7_S01', async check => { check(true, 'H7_PDF_IMPORTED', { pages: 1 }); });
  }
  async function passRoom(run) {
    return run.step('H7_S02', async check => {
      check(true, 'H7_ROOM_WIDTH', { actual: 3740, expected: 3740 });
      check(true, 'H7_ROOM_HEIGHT', { actual: 3301, expected: 3301 });
    });
  }
  async function passFraming(run) {
    return run.step('H7_S03', async check => { check(true, 'H7_WHOLE_HOUSE_FRAMED'); });
  }

  test('H7_JUDGE_COMPLETE_REQUIRES_EVERY_NAMED_ASSERTION', async () => {
    const run = makeRun();
    await passImport(run); await passRoom(run); await passFraming(run);
    const report = run.report();
    assert.equal(run.exitCode(), 0);
    assert.equal(report.status, 'pass');
    assert.equal(report.complete, true);
    assert.equal(report.acceptance, false);
    assert.equal(report.metadata.executionKind, 'synthetic-unit');
    assert.deepEqual(report.summary, {
      steps: 3, passedSteps: 3, productGapSteps: 0, environmentBlockedSteps: 0,
      harnessErrorSteps: 0, notRunSteps: 0, plannedAssertions: 4,
      passedAssertions: 4, failedAssertions: 0, notRunAssertions: 0, protocolFailures: 0,
    });
  });

  test('H7_JUDGE_NEGATIVE_CONTROL_FAILS_AT_CHANGED_OBSERVATION', async () => {
    const run = makeRun();
    await passImport(run);
    // 負控制只破壞第二步讀到的尺寸；正常比較及具名斷言不改。
    const observedRoom = { width: 3740, height: 3301 };
    observedRoom.width += 1;
    await run.step('H7_S02', async check => {
      check(observedRoom.width === 3740, 'H7_ROOM_WIDTH', { actual: observedRoom.width, expected: 3740 });
      check(observedRoom.height === 3301, 'H7_ROOM_HEIGHT');
    });
    let laterExecuted = false;
    await run.step('H7_S03', async check => { laterExecuted = true; check(true, 'H7_WHOLE_HOUSE_FRAMED'); });
    const report = run.report();
    assert.equal(run.exitCode(), 1, 'H7_JUDGE_NEGATIVE_CONTROL_FAILS_AT_CHANGED_OBSERVATION');
    assert.equal(report.status, 'product-gap');
    assert.equal(report.firstFailure.marker, 'H7_ROOM_WIDTH');
    assert.equal(report.firstFailure.stepId, 'H7_S02');
    assert.deepEqual(report.firstFailure.owners, ['H6']);
    assert.equal(report.steps[0].status, 'pass');
    assert.equal(report.steps[1].assertions[0].status, 'fail');
    assert.equal(report.steps[1].assertions[0].detail.actual, 3741);
    assert.equal(report.steps[1].error.marker, 'H7_ROOM_WIDTH');
    assert.equal(report.steps[1].assertions[1].status, 'not-run');
    assert.equal(report.steps[2].status, 'not-run');
    assert.equal(report.steps[2].blockedBy, 'H7_ROOM_WIDTH');
    assert.equal(report.summary.productGapSteps, 1);
    assert.equal(report.summary.notRunSteps, 1);
    assert.equal(laterExecuted, false);
  });

  test('H7_JUDGE_BROWSER_STARTUP_IS_ENVIRONMENT_NOT_PRODUCT', async () => {
    const run = makeRun();
    await run.step('H7_S01', async () => {
      throw new EnvironmentBlocked('H7_ENV_BROWSER_START', { reason: 'no CDP', startupExit: 1 });
    });
    const report = run.report();
    assert.equal(run.exitCode(), 2, 'H7_JUDGE_BROWSER_STARTUP_IS_ENVIRONMENT_NOT_PRODUCT');
    assert.equal(report.status, 'environment-blocked');
    assert.equal(report.firstFailure.marker, 'H7_ENV_BROWSER_START');
    assert.equal(report.summary.productGapSteps, 0);
    assert.equal(report.summary.failedAssertions, 0);
    assert.equal(report.summary.environmentBlockedSteps, 1);
    assert.equal(report.summary.notRunSteps, 2);
  });

  test('H7_JUDGE_WAIT_TIMEOUT_IS_ENVIRONMENT_NOT_PRODUCT', async () => {
    const run = makeRun();
    await passImport(run);
    await run.step('H7_S02', async () => {
      const error = new Error('等待 DOM 未在原時限內完成'); error.name = 'TimeoutError'; throw error;
    });
    const report = run.report();
    assert.equal(run.exitCode(), 2, 'H7_JUDGE_WAIT_TIMEOUT_IS_ENVIRONMENT_NOT_PRODUCT');
    assert.equal(report.firstFailure.marker, 'H7_ENV_WAIT_TIMEOUT');
    assert.equal(report.firstFailure.stepId, 'H7_S02');
    assert.equal(report.summary.productGapSteps, 0);
    assert.equal(report.summary.failedAssertions, 0);
    assert.equal(report.steps[2].status, 'not-run');
  });

  test('H7_JUDGE_GENERIC_ERROR_TEXT_CANNOT_CLAIM_A_PRODUCT_GAP', async () => {
    const run = makeRun();
    await run.step('H7_S01', async () => { throw new Error('CAPACITY no CDP 產品沒有做好'); });
    const report = run.report();
    assert.equal(run.exitCode(), 3);
    assert.equal(report.status, 'harness-error');
    assert.equal(report.firstFailure.marker, 'H7_JUDGE_UNCLASSIFIED_ERROR');
    assert.equal(report.summary.productGapSteps, 0);
    assert.equal(report.summary.environmentBlockedSteps, 0);
  });

  test('H7_JUDGE_DECLARED_PRODUCT_REJECTION_KEEPS_ITS_MARKER', async () => {
    const run = makeRun();
    await passImport(run); await passRoom(run);
    await run.step('H7_S03', async () => {
      throw new ProductGap('H7_WHOLE_HOUSE_FRAMED', { response: { ok: false, code: 'CAPACITY' } });
    });
    const report = run.report();
    assert.equal(run.exitCode(), 1);
    assert.equal(report.firstFailure.marker, 'H7_WHOLE_HOUSE_FRAMED');
    assert.deepEqual(report.firstFailure.owners, ['H1', 'H2']);
    assert.equal(report.steps[2].assertions[0].status, 'fail');
  });

  test('H7_JUDGE_OMITTED_ASSERTION_CANNOT_PASS', async () => {
    const run = makeRun();
    await passImport(run);
    await run.step('H7_S02', async check => { check(true, 'H7_ROOM_WIDTH'); });
    const report = run.report();
    assert.equal(run.exitCode(), 3, 'H7_JUDGE_OMITTED_ASSERTION_CANNOT_PASS');
    assert.equal(report.steps[1].status, 'harness-error', 'H7_JUDGE_OMITTED_ASSERTION_CANNOT_PASS');
    assert.equal(report.firstFailure.marker, 'H7_JUDGE_ASSERTIONS_MISSING');
    assert.deepEqual(report.firstFailure.detail.missing, ['H7_ROOM_HEIGHT']);
    assert.equal(report.steps[2].status, 'not-run');
  });

  test('H7_JUDGE_UNEXECUTED_TAIL_IS_INCOMPLETE_NOT_PRODUCT', async () => {
    const run = makeRun(); await passImport(run);
    const report = run.report();
    assert.equal(run.exitCode(), 3, 'H7_JUDGE_UNEXECUTED_TAIL_IS_INCOMPLETE_NOT_PRODUCT');
    assert.equal(report.status, 'incomplete');
    assert.equal(report.complete, false);
    assert.equal(report.summary.productGapSteps, 0);
    assert.equal(report.summary.notRunSteps, 2);
  });

  test('H7_JUDGE_DUPLICATE_ASSERTION_CANNOT_HIDE_MISSING_ASSERTION', async () => {
    const run = makeRun(); await passImport(run);
    await run.step('H7_S02', async check => { check(true, 'H7_ROOM_WIDTH'); check(true, 'H7_ROOM_WIDTH'); });
    assert.equal(run.exitCode(), 3);
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_DUPLICATE_ASSERTION');
  });

  test('H7_JUDGE_CROSS_STEP_ASSERTION_CANNOT_PASS', async () => {
    const run = makeRun();
    await run.step('H7_S01', async check => { check(true, 'H7_ROOM_WIDTH'); });
    assert.equal(run.exitCode(), 3);
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_UNDECLARED_ASSERTION');
  });

  test('H7_JUDGE_SWALLOWED_FAILURE_REMAINS_RED', async () => {
    const run = makeRun(); await passImport(run);
    await run.step('H7_S02', async check => {
      try { check(false, 'H7_ROOM_WIDTH'); } catch (_) { /* 模擬錯誤的 adapter 吞掉失敗。 */ }
      check(true, 'H7_ROOM_HEIGHT');
    });
    assert.equal(run.exitCode(), 1, 'H7_JUDGE_SWALLOWED_FAILURE_REMAINS_RED');
    assert.equal(run.report().firstFailure.marker, 'H7_ROOM_WIDTH');
  });

  test('H7_JUDGE_NON_BOOLEAN_CONDITION_IS_HARNESS_ERROR', async () => {
    const run = makeRun();
    await run.step('H7_S01', async check => { check({ ok: false }, 'H7_PDF_IMPORTED'); });
    assert.equal(run.exitCode(), 3);
    assert.equal(run.report().steps[0].status, 'harness-error', 'H7_JUDGE_NON_BOOLEAN_CONDITION_IS_HARNESS_ERROR');
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_CONDITION_NOT_BOOLEAN');
  });

  test('H7_JUDGE_OUT_OF_ORDER_AND_DUPLICATE_STEPS_CANNOT_PASS', async () => {
    const reversed = makeRun();
    let invoked = false;
    await reversed.step('H7_S02', async () => { invoked = true; });
    assert.equal(invoked, false);
    assert.equal(reversed.exitCode(), 3);
    assert.equal(reversed.report().firstFailure.marker, 'H7_JUDGE_STEP_ORDER');
    const duplicate = makeRun(); await passImport(duplicate); await passRoom(duplicate); await passFraming(duplicate);
    await passImport(duplicate);
    assert.equal(duplicate.exitCode(), 3);
    assert.equal(duplicate.report().complete, false);
    assert.equal(duplicate.report().firstFailure.marker, 'H7_JUDGE_STEP_REPEATED');
  });

  test('H7_JUDGE_DUPLICATE_DECLARATIONS_REJECTED', () => {
    const bad = definitions(); bad[1].assertions.push('H7_PDF_IMPORTED');
    assert.throws(() => new RunJournal({ metadata: {}, steps: bad }), error =>
      error instanceof HarnessFailure && error.marker === 'H7_JUDGE_DECLARATION_INVALID');
    assert.throws(() => new RunJournal({ metadata: {}, steps: [] }), error =>
      error instanceof HarnessFailure && error.marker === 'H7_JUDGE_DECLARATION_INVALID');
  });

  test('H7_JUDGE_TWO_WIDTHS_KEEP_SEPARATE_OUTCOMES', async () => {
    const wide = makeRun(1400), narrow = makeRun(390);
    await passImport(wide); await passRoom(wide); await passFraming(wide);
    await passImport(narrow);
    await narrow.step('H7_S02', async check => { check(false, 'H7_ROOM_WIDTH', { reason: '負控制' }); });
    assert.equal(wide.exitCode(), 0);
    assert.equal(narrow.exitCode(), 1);
    assert.equal(wide.report().metadata.viewport.width, 1400);
    assert.equal(narrow.report().metadata.viewport.width, 390);
    assert.equal(wide.report().summary.failedAssertions, 0);
    assert.equal(narrow.report().summary.failedAssertions, 1);
  });

  test('H7_JUDGE_REPORT_SNAPSHOT_CANNOT_REWRITE_RESULTS', async () => {
    const input = definitions();
    const metadata = { executionKind: 'synthetic-unit', viewport: { width: 1400 } };
    const run = new RunJournal({ metadata, steps: input });
    input[0].assertions[0] = 'H7_FORGED'; metadata.executionKind = 'chromium';
    await passImport(run);
    const report = run.report(); report.steps[0].status = 'product-gap'; report.metadata.executionKind = 'chromium';
    assert.equal(run.report().steps[0].status, 'pass');
    assert.equal(run.report().metadata.executionKind, 'synthetic-unit');
  });

  test('H7_JUDGE_UNDECLARED_PRODUCT_MARKER_IS_HARNESS_ERROR', async () => {
    const run = makeRun();
    await run.step('H7_S01', async () => { throw new ProductGap('H7_FORGED_PRODUCT_GAP'); });
    assert.equal(run.exitCode(), 3);
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_UNDECLARED_ASSERTION');
    assert.equal(run.report().summary.productGapSteps, 0);
  });

  test('H7_JUDGE_LATE_ASSERTION_CANNOT_REWRITE_A_COMPLETED_STEP', async () => {
    const run = makeRun();
    let late;
    await run.step('H7_S01', async check => { late = check; check(true, 'H7_PDF_IMPORTED'); });
    await passRoom(run); await passFraming(run);
    assert.throws(() => late(true, 'H7_PDF_IMPORTED'), error => error.marker === 'H7_JUDGE_ASSERTION_OUTSIDE_STEP');
    assert.equal(run.exitCode(), 3, 'H7_JUDGE_LATE_ASSERTION_CANNOT_REWRITE_A_COMPLETED_STEP');
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_ASSERTION_OUTSIDE_STEP');
  });

  test('H7_JUDGE_CONCURRENT_STEPS_CANNOT_REORDER_REAL_OUTPUTS', async () => {
    const run = makeRun();
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    const pending = run.step('H7_S01', async check => { await gate; check(true, 'H7_PDF_IMPORTED'); });
    await run.step('H7_S02', async () => { throw new Error('不應被執行'); });
    release(); await pending;
    assert.equal(run.exitCode(), 3);
    assert.equal(run.report().firstFailure.marker, 'H7_JUDGE_CONCURRENT_STEP');
    assert.equal(run.report().steps[2].status, 'not-run');
  });
}
