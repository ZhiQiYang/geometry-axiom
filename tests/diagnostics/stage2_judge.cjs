'use strict';

// 階段二走查的分類與完整性裁判；不連線、不啟動瀏覽器、不產生正式 CI 收據。
// 具名產品斷言失敗才記 product-gap；環境受阻與未走到的後續步驟分開保存。

function snapshot(value, ancestors = new WeakSet()) {
  if (typeof value === 'bigint') return value.toString();
  if (value === null || typeof value !== 'object') {
    if (typeof value === 'number' && !Number.isFinite(value)) return null;
    return value === undefined || typeof value === 'function' || typeof value === 'symbol' ? null : value;
  }
  if (ancestors.has(value)) return '[循環參照]';
  ancestors.add(value);
  const source = value instanceof Error ? { name: value.name, message: value.message, stack: value.stack } : value;
  const result = Array.isArray(source)
    ? source.map(item => snapshot(item, ancestors))
    : Object.fromEntries(Object.entries(source).map(([key, item]) => [key, snapshot(item, ancestors)]));
  ancestors.delete(value);
  return result;
}

class WalkFailure extends Error {
  constructor(marker, detail = null) {
    super(String(marker));
    this.name = new.target.name;
    this.marker = String(marker);
    this.detail = snapshot(detail);
  }
}
class ProductGap extends WalkFailure {}
class EnvironmentBlocked extends WalkFailure {}
class HarnessFailure extends WalkFailure {}

function classify(error) {
  if (error instanceof EnvironmentBlocked) return { kind: 'environment-blocked', error };
  if (error instanceof ProductGap) return { kind: 'product-gap', error };
  if (error instanceof HarnessFailure) return { kind: 'harness-error', error };
  // Playwright 的具型別逾時不能證明產品缺功能；維持原等待時限並保留原錯誤。
  if (error && error.name === 'TimeoutError') {
    return { kind: 'environment-blocked', error: new EnvironmentBlocked('H7_ENV_WAIT_TIMEOUT', { original: snapshot(error) }) };
  }
  return { kind: 'harness-error', error: new HarnessFailure('H7_JUDGE_UNCLASSIFIED_ERROR', { original: snapshot(error) }) };
}

function declarationError(reason, detail = null) {
  return new HarnessFailure('H7_JUDGE_DECLARATION_INVALID', { reason, detail });
}

class RunJournal {
  #metadata;
  #steps;
  #cursor = 0;
  #active = null;
  #stop = null;
  #protocolFailures = [];

  constructor({ metadata = {}, steps } = {}) {
    if (!Array.isArray(steps) || steps.length === 0) throw declarationError('必須先宣告非空的完整步驟名單');
    if (!metadata || typeof metadata !== 'object' || Array.isArray(metadata)) throw declarationError('metadata 必須是物件');
    const stepIds = new Set(), assertionIds = new Set();
    for (const step of steps) {
      if (!step || typeof step.id !== 'string' || !/^[A-Z][A-Z0-9_]*$/.test(step.id) || stepIds.has(step.id)) {
        throw declarationError('步驟名稱無效或重複', step?.id);
      }
      stepIds.add(step.id);
      if (typeof step.title !== 'string' || step.title.length === 0 || !Array.isArray(step.owners) ||
          step.owners.length === 0 || step.owners.some(owner => typeof owner !== 'string' || owner.length === 0)) {
        throw declarationError('每步須寫操作名稱及承接工作包', step.id);
      }
      if (!Array.isArray(step.assertions) || step.assertions.length === 0) throw declarationError('每步至少一個具名斷言', step.id);
      for (const marker of step.assertions) {
        if (typeof marker !== 'string' || !/^[A-Z][A-Z0-9_]*$/.test(marker) || assertionIds.has(marker)) {
          throw declarationError('具名斷言無效或跨步重複', marker);
        }
        assertionIds.add(marker);
      }
    }
    this.#metadata = snapshot(metadata);
    this.#steps = steps.map(step => ({
      id: step.id, title: step.title, owners: [...step.owners], status: 'not-run', blockedBy: null,
      assertions: step.assertions.map(marker => ({ marker, status: 'not-run', detail: null })),
      error: null,
    }));
  }

  #errorRecord(row, kind, error) {
    return { stepId: row?.id ?? null, owners: row ? [...row.owners] : [], kind,
      marker: error.marker, detail: snapshot(error.detail), message: error.message, stack: error.stack };
  }

  #blockTail(marker, from) {
    for (let index = from; index < this.#steps.length; index += 1) {
      const row = this.#steps[index];
      if (row.status === 'not-run') row.blockedBy = marker;
    }
  }

  #protocol(marker, detail, row = null) {
    const error = new HarnessFailure(marker, detail);
    const record = this.#errorRecord(row, 'harness-error', error);
    this.#protocolFailures.push(record);
    this.#stop ??= record;
    this.#blockTail(record.marker, this.#cursor);
    return { status: 'harness-error', error: snapshot(record) };
  }

  #fail(row, thrown) {
    let { kind, error } = classify(thrown);
    if (kind === 'product-gap') {
      const assertion = row.assertions.find(item => item.marker === error.marker);
      if (!assertion) {
        kind = 'harness-error';
        error = new HarnessFailure('H7_JUDGE_UNDECLARED_ASSERTION', { marker: error.marker, stepId: row.id });
      } else {
        assertion.status = 'fail';
        assertion.detail = snapshot(error.detail);
      }
    }
    row.status = kind;
    row.error = this.#errorRecord(row, kind, error);
    this.#stop ??= row.error;
    this.#blockTail(this.#stop.marker, this.#cursor + 1);
  }

  async step(id, body) {
    const index = this.#steps.findIndex(row => row.id === id);
    const row = this.#steps[index];
    if (index < 0) return this.#protocol('H7_JUDGE_UNKNOWN_STEP', { id });
    if (this.#active !== null) return this.#protocol('H7_JUDGE_CONCURRENT_STEP', { active: this.#active, id }, row);
    if (row.status !== 'not-run') return this.#protocol('H7_JUDGE_STEP_REPEATED', { id }, row);
    if (this.#stop) return snapshot(row);
    if (index !== this.#cursor) return this.#protocol('H7_JUDGE_STEP_ORDER', { expected: this.#steps[this.#cursor]?.id ?? null, actual: id }, row);
    if (typeof body !== 'function') return this.#protocol('H7_JUDGE_STEP_BODY_REQUIRED', { id }, row);
    this.#active = id;
    let latched = null;
    const reject = error => { latched ??= error; throw error; };
    const check = (condition, marker, detail = null) => {
      if (this.#active !== id) {
        this.#protocol('H7_JUDGE_ASSERTION_OUTSIDE_STEP', { id, marker }, row);
        reject(new HarnessFailure('H7_JUDGE_ASSERTION_OUTSIDE_STEP', { id, marker }));
      }
      const assertion = row.assertions.find(item => item.marker === marker);
      if (!assertion) reject(new HarnessFailure('H7_JUDGE_UNDECLARED_ASSERTION', { stepId: id, marker }));
      if (assertion.status !== 'not-run') reject(new HarnessFailure('H7_JUDGE_DUPLICATE_ASSERTION', { stepId: id, marker }));
      if (typeof condition !== 'boolean') reject(new HarnessFailure('H7_JUDGE_CONDITION_NOT_BOOLEAN', { stepId: id, marker, type: typeof condition }));
      assertion.status = condition ? 'pass' : 'fail';
      assertion.detail = snapshot(detail);
      if (!condition) reject(new ProductGap(marker, detail));
    };
    try {
      await body(check);
      if (latched) throw latched;
      if (this.#protocolFailures.length) throw new HarnessFailure('H7_JUDGE_PROTOCOL_FAILURE', { first: this.#protocolFailures[0] });
      const missing = row.assertions.filter(item => item.status === 'not-run').map(item => item.marker);
      if (missing.length) throw new HarnessFailure('H7_JUDGE_ASSERTIONS_MISSING', { stepId: id, missing });
      row.status = 'pass';
    } catch (error) {
      this.#fail(row, latched ?? error);
    } finally {
      this.#active = null;
      this.#cursor += 1;
    }
    return snapshot(row);
  }

  report() {
    const assertions = this.#steps.flatMap(row => row.assertions);
    const counts = status => this.#steps.filter(row => row.status === status).length;
    const firstFailure = this.#protocolFailures[0] ?? this.#steps.find(row => row.error)?.error ?? null;
    const complete = this.#protocolFailures.length === 0 && this.#steps.every(row => row.status === 'pass');
    const status = this.#protocolFailures.length ? 'harness-error' : firstFailure?.kind ?? (complete ? 'pass' : 'incomplete');
    return snapshot({
      schema: 'geometry-stage2-walk/1', acceptance: false, complete, status,
      metadata: this.#metadata, firstFailure, steps: this.#steps, protocolFailures: this.#protocolFailures,
      summary: {
        steps: this.#steps.length, passedSteps: counts('pass'), productGapSteps: counts('product-gap'),
        environmentBlockedSteps: counts('environment-blocked'), harnessErrorSteps: counts('harness-error'),
        notRunSteps: counts('not-run'), plannedAssertions: assertions.length,
        passedAssertions: assertions.filter(item => item.status === 'pass').length,
        failedAssertions: assertions.filter(item => item.status === 'fail').length,
        notRunAssertions: assertions.filter(item => item.status === 'not-run').length,
        protocolFailures: this.#protocolFailures.length,
      },
    });
  }

  exitCode() {
    const status = this.report().status;
    return status === 'pass' ? 0 : status === 'product-gap' ? 1 : status === 'environment-blocked' ? 2 : 3;
  }
}

module.exports = { RunJournal, ProductGap, EnvironmentBlocked, HarnessFailure };
