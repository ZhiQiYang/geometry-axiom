'use strict';

// This module judges observations. It never mutates the application or creates
// browser evidence. Node negative controls below are explicitly judge controls.
const crypto = require('node:crypto');
const pointer = require('./pointer.js');
const BASE = '16f64b652bf9100c8db1d563dbba5b1c7f42a459';
const SOURCE = '4041ccc0acd9faa7098c3592dea526204c8edc15';
const FIXTURES = Object.freeze({
  1400: {bytes: 44953, sha256: 'bc7826cadac77e7f52458cbf3ddf7ef32c33cee58048d0bdc9324d59f4c091e5'},
  390: {bytes: 44947, sha256: 'dee707c4e4e75694f14de8854d586d20458d508dddc59ed1eeef8f07d8b121a9'}
});
const MARKERS = Object.freeze([
  'R187_COLD_FLOW_A', 'R187_A_PREVIEW_ZERO_WRITE', 'R187_A_CONFIRM_15_ONE_HISTORY',
  'R187_A_UNDO_0_EXACT', 'R187_A_REDO_15_EXACT', 'R187_B_HOST_NATIVE_DIMENSIONS',
  'R187_C_X_FRAMING_USAGE', 'R187_D_REJECT_PRESERVES_STATE', 'R187_CAPACITY_REJECT_ZERO_WRITE'
]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const integer = n => Number.isSafeInteger(n) && n >= 0;
const history = h => !!h && integer(h.undo) && integer(h.redo);
const scene = s => !!s && typeof s.scene === 'string' && s.scene.length > 0 && history(s.hist) &&
  typeof s.revision === 'string' && s.revision.length > 0 && integer(s.timbers) && integer(s.guides);
const zeroWrite = (a, b) => scene(a) && scene(b) && a.scene === b.scene && same(a.hist, b.hist) && a.revision === b.revision;
const key = u => JSON.stringify([u.kind, u.id, u.fieldId, u.slot]);
const visible = v => v === true;
const bbox = p => {
  if (!Array.isArray(p) || p.length < 3 || !p.every(q => Array.isArray(q) && q.length >= 2 && q.slice(0, 2).every(Number.isFinite))) return null;
  return [Math.min(...p.map(q => q[0])), Math.min(...p.map(q => q[1])), Math.max(...p.map(q => q[0])), Math.max(...p.map(q => q[1]))];
};
const sizes = text => {
  const match = typeof text === 'string' && text.match(/(?:^|\s)(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)\s*mm/);
  return match ? match.slice(1).map(Number) : null;
};
const sha = b => crypto.createHash('sha256').update(b).digest('hex');

function judge(record) {
  const r = record || {}, a = r.a || {}, b = r.b || {}, c = r.c || {}, d = r.d || {}, q = r.capacity || {};
  const rows = [];
  const check = (code, fn) => {
    try { rows.push({code, pass: fn() === true}); }
    catch (error) { rows.push({code, pass: false, error: String(error.message || error)}); }
  };
  check(MARKERS[0], () => r.schema === 'b187-browser-regression/1' && [1400, 390].includes(r.width) &&
    r.base === BASE && r.fixture.source === SOURCE && r.fixture.sha256 === FIXTURES[r.width].sha256 &&
    r.fixture.bytes === FIXTURES[r.width].bytes && scene(r.cold) && r.cold.timbers === 0 &&
    r.cold.scene === r.fixture.scene && history(r.beforeOpen) &&
    r.beforeOpen.undo === 0 && r.beforeOpen.redo === 0 &&
    r.cold.hist.undo === r.beforeOpen.undo + 1 && r.cold.hist.redo === 0);
  check(MARKERS[1], () => a.previewPhase === 'confirmable' && a.previewRows === 15 &&
    pointer.passed(a.previewClick) && zeroWrite(a.before, a.preview));
  check(MARKERS[2], () => scene(a.before) && scene(a.confirmed) && a.before.timbers === 0 &&
    a.confirmed.timbers === 15 && a.confirmed.scene !== a.before.scene &&
    a.confirmed.hist.undo === a.before.hist.undo + 1 && a.confirmed.hist.redo === 0 &&
    pointer.passed(a.confirmClick));
  check(MARKERS[3], () => scene(a.before) && scene(a.confirmed) && scene(a.undone) &&
    a.undone.timbers === 0 && a.undone.scene === a.before.scene &&
    a.undone.hist.undo === a.before.hist.undo && a.undone.hist.redo === a.confirmed.hist.redo + 1 &&
    pointer.passed(a.undoClick));
  check(MARKERS[4], () => scene(a.confirmed) && scene(a.redone) && a.redone.timbers === 15 &&
    a.redone.scene === a.confirmed.scene && same(a.redone.hist, a.confirmed.hist) && pointer.passed(a.redoClick));
  check(MARKERS[5], () => {
    const placement = b.nativeDerivedPlacement, bounds = bbox(placement.derived.components.flatMap(c => c.outline)), host = b.host;
    if (!host || host.kind !== 'placement' || host.id !== 2 || host.derived !== true || host.fillId !== 1 ||
        placement.definition.id !== host.id || placement.definition.fillId !== host.fillId ||
        b.surface.id !== host.id || b.surface.derived !== true || !bounds || !same(bounds, host.bbox)) return false;
    const dimensions = [bounds[2] - bounds[0], bounds[3] - bounds[1]];
    return same(dimensions, [1960, 1160]) && same(sizes(b.ui.cardText), dimensions) &&
      same(sizes(b.ui.inspectorText), dimensions) && visible(b.ui.cardVisible) && visible(b.ui.inspectorVisible) &&
      pointer.passed(b.selectClick) && zeroWrite(b.before, b.after);
  });
  check(MARKERS[6], () => {
    if (c.parameterId !== 1 || c.fieldId !== 1 || !Array.isArray(c.nativeUses) || c.nativeUses.length !== 1 ||
        new Set(c.nativeUses.map(key)).size !== c.nativeUses.length || !Array.isArray(c.ui.rows)) return false;
    const use = c.nativeUses[0], target = use.navigationTarget;
    // Framing consumes X through the existing fill. This is one real threshold
    // slot, not one fictional use per timber, guide or generated object.
    const connects = use.kind === 'panel-fill' && use.id === 1 && use.slot === 'threshold' &&
      use.parameterId === 1 && use.fieldId === 1 && target.kind === 'boundary' && target.id === 1 &&
      use.canvasTargets.some(t => t.kind === 'placement' && t.id === 2) &&
      c.host.id === 2 && c.host.fillId === 1 && c.host.sourceBoundaryId === 1 &&
      c.timbers.length === 15 && new Set(c.timbers.map(t => t.id)).size === 15 && c.timbers.every(t => t.geometry.surface === 2);
    const count = c.ui.cardText.match(/(\d+) 處使用/);
    return connects && count && Number(count[1]) === c.nativeUses.length &&
      c.ui.rows.length === c.nativeUses.length && c.ui.rows.every((row, i) =>
        row.text === c.nativeUses[i].label && row.target === c.nativeUses[i].navigationTarget.kind + ':' + c.nativeUses[i].navigationTarget.id && row.visible === true) &&
      visible(c.ui.cardVisible) && visible(c.ui.scopeVisible) && pointer.passed(c.selectClick) &&
      zeroWrite(c.before, c.after);
  });
  check(MARKERS[7], () => {
    if (!d.before || !d.after || !pointer.passedCanvas(d.click) || d.before.pending !== true || d.before.focus !== null ||
        d.before.on !== true || d.before.tool !== 'select' || d.before.drawTool !== null || d.before.busy !== false ||
        !same(d.before.selection, [{kind: 'boundary', id: 1}]) || d.before.form.length < 1 || !d.before.inspectorHTML ||
        !d.before.form.some(f => f.id === 'tbPair1A' && f.value === '28') ||
        !/互頂輸入或候選尚未保存/.test(d.rejectionText) || !Array.isArray(d.before.toastTexts) ||
        !Array.isArray(d.after.toastTexts) || d.after.toastTexts.filter(t => /互頂輸入或候選尚未保存/.test(t)).length <=
          d.before.toastTexts.filter(t => /互頂輸入或候選尚未保存/.test(t)).length) return false;
    return same(d.before.selection, d.after.selection) && same(d.before.skeletonPick, d.after.skeletonPick) &&
      d.before.inspectorHTML === d.after.inspectorHTML && same(d.before.form, d.after.form) &&
      d.observer?.rootUnchanged === true && Array.isArray(d.observer.mutations) && d.observer.mutations.length === 0 &&
      d.after.pending === true && d.after.focus === null && zeroWrite(d.before.world, d.after.world);
  });
  check(MARKERS[8], () => q.policy === 'main-guide-capacity-16' && q.limit === 16 && q.requiredNewGuides === 8 &&
    q.before?.guides === 11 && q.before.guides + q.requiredNewGuides > q.limit && q.before.timbers === 48 &&
    q.phase === 'rejected' && /CAPACITY/.test(q.status) && q.confirmDisabled === true &&
    pointer.passed(q.previewClick) && zeroWrite(q.before, q.after));
  return rows;
}

// Deliberately corrupted copies prove that each observation has an active
// fail-closed predicate. They are not browser runs or product mutation results.
const NEGATIVE_CONTROLS = Object.freeze([
  ['cold-wrong-fixture', MARKERS[0], r => { r.fixture.sha256 = '0'.repeat(64); }],
  ['preview-writes-world', MARKERS[1], r => { r.a.preview.scene += '\nunexpected'; }],
  ['confirm-two-history-entries', MARKERS[2], r => { r.a.confirmed.hist.undo += 1; }],
  ['undo-retains-member', MARKERS[3], r => { r.a.undone.timbers = 1; }],
  ['redo-dump-byte-changed', MARKERS[4], r => { r.a.redone.scene += ' '; }],
  ['host-ui-one-by-one', MARKERS[5], r => { r.b.ui.cardText = '1×1 mm · 外框'; }],
  ['X-framing-use-omitted', MARKERS[6], r => { r.c.ui.rows = []; r.c.ui.cardText = '1 個欄位 · 0 處使用'; }],
  ['refusal-changes-skeleton-pick', MARKERS[7], r => { r.d.after.skeletonPick = {kind: 'boundary', id: 1, timber: 42}; }],
  ['capacity-partial-write', MARKERS[8], r => { r.capacity.after.scene += '\nguide 42'; }]
]);
function negativeControls(record) {
  if (!complete(judge(record))) throw Error('R187_NEGATIVE_REQUIRES_ALL_GREEN_BASELINE');
  return NEGATIVE_CONTROLS.map(([name, target, mutate]) => {
    const corrupted = structuredClone(record); mutate(corrupted);
    const checks = judge(corrupted), failed = checks.filter(x => !x.pass).map(x => x.code);
    return {name, target, kind: 'judge-observation-corruption', targetFailed: failed.includes(target), failed};
  });
}
function complete(rows) {
  return Array.isArray(rows) && rows.length === MARKERS.length &&
    new Set(rows.map(row => row.code)).size === MARKERS.length &&
    MARKERS.every(code => rows.some(row => row.code === code && row.pass === true));
}
module.exports = {BASE, SOURCE, FIXTURES, MARKERS, NEGATIVE_CONTROLS, judge, negativeControls, complete, zeroWrite, sha};
