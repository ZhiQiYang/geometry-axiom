'use strict';

// Synthetic records for the judge only. Never imported by walk_regression.js.
const J = require('./judge.js');
function pointer() {
  return {target: {inView: true, hit: true, disabled: false, x: 12, y: 34},
    events: ['pointerdown', 'pointerup', 'click'].map(type => ({type, trusted: true, onTarget: true, x: 12, y: 34}))};
}
const snap = (scene, undo, redo, timbers, guides = 3, revision = 'r1') => ({scene, hist: {undo, redo}, timbers, guides, revision});
function canvasPointer() {
  const proof = pointer(); proof.target.canvas = true;
  proof.events = ['pointerdown', 'gotpointercapture', 'pointerup', 'lostpointercapture'].map(type => ({
    type, pointerId: 1, trusted: true, onTarget: type === 'pointerdown', captureOwner: type !== 'pointerdown',
    captured: type !== 'lostpointercapture', x: 12, y: 34}));
  return proof;
}
function observation(width = 1400) {
  const before = snap('SOURCE\nRECIPE\n', 2, 0, 0), confirmed = snap('SOURCE\nRECIPE\n15 MEMBERS\n', 3, 0, 15);
  const world = structuredClone(confirmed), use = {kind: 'panel-fill', id: 1, slot: 'threshold', parameterId: 1, fieldId: 1,
    label: '鋪排 1 · 承接門檻 X', navigationTarget: {kind: 'boundary', id: 1},
    canvasTargets: [{kind: 'boundary', id: 1}, {kind: 'placement', id: 2}]};
  const draft = {selection: [{kind: 'boundary', id: 1}], skeletonPick: null, inspectorHTML: '<section>host</section>',
    pending: true, focus: null, on: true, tool: 'select', drawTool: null, busy: false, toastTexts: [], form: [{id: 'tbPair1A', value: '28'}], world};
  return {
    schema: 'b187-browser-regression/1', base: J.BASE, width,
    fixture: {...J.FIXTURES[width], source: J.SOURCE, scene: 'SOURCE\n'},
    beforeOpen: {undo: 0, redo: 0}, cold: snap('SOURCE\n', 1, 0, 0),
    a: {before, preview: structuredClone(before), previewPhase: 'confirmable', previewRows: 15, previewClick: pointer(),
      confirmed, confirmClick: pointer(), undone: snap(before.scene, 2, 1, 0), undoClick: pointer(),
      redone: structuredClone(confirmed), redoClick: pointer()},
    b: {host: {id: 2, kind: 'placement', derived: true, fillId: 1, bbox: [320, 320, 2280, 1480]},
      nativeDerivedPlacement: {definition: {id: 2, fillId: 1}, derived: {components: [{outline: [[320, 320], [2280, 320], [2280, 1480], [320, 1480]]}]}},
      surface: {id: 2, derived: true, outline: [[320, 320], [2280, 320], [2280, 1480], [320, 1480]]},
      ui: {cardText: '1960×1160 mm · 外框', inspectorText: '1960 × 1160 mm', cardVisible: true, inspectorVisible: true},
      selectClick: pointer(), before: world, after: structuredClone(world)},
    c: {parameterId: 1, fieldId: 1, nativeUses: [use], host: {id: 2, fillId: 1, sourceBoundaryId: 1},
      timbers: Array.from({length: 15}, (_, i) => ({id: i + 1, geometry: {surface: 2}})),
      ui: {cardText: '1 個欄位 · 1 處使用', cardVisible: true, scopeVisible: true,
        rows: [{target: 'boundary:1', text: use.label, visible: true}]},
      selectClick: pointer(), before: world, after: structuredClone(world)},
    d: {before: draft, after: {...structuredClone(draft), toastTexts: ['互頂輸入或候選尚未保存']}, click: canvasPointer(),
      observer: {rootUnchanged: true, mutations: []}, rejectionText: '互頂輸入或候選尚未保存；請先確認或取消，再離開或切換專案。'},
    capacity: {policy: 'main-guide-capacity-16', limit: 16, requiredNewGuides: 8,
      before: snap('two rooms\n', 4, 0, 48, 11), after: snap('two rooms\n', 4, 0, 48, 11),
      phase: 'rejected', status: 'CAPACITY: full candidate exceeds existing World member/guide capacity',
      confirmDisabled: true, previewClick: pointer()}
  };
}
module.exports = {observation, pointer, canvasPointer};
