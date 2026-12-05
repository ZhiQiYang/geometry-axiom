'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {fixture, plain} = require('./helpers/b187_draft_gate_fixture.cjs');

// Inherits H3(a2)'s shipping ocSetSelection/ocCardClickSelect regression and
// one-line product fix. This smaller supplement also drives the real draft
// module's input/cancel handlers and real gate registry; it is not a competing
// replacement of H3's cumulative app.js or its six-entry test delivery.
for (const existingPick of [null, {kind: 'boundary', id: 1, timber: 107}]) {
  const suffix = existingPick === null ? 'NO_PRIOR_PICK' : 'EXISTING_PICK';
  test('B187_D_DIRTY_PAIR_REJECTS_SKELETON_' + suffix, async () => {
    const h = await fixture({pick: existingPick});
    const before = h.snapshot(), selection = h.oc.selection, sel = h.oc.sel;
    h.click();
    assert.equal(h.messages.length, 1, 'B187_D_REACHED_SHIPPING_PAIR_GUARD');
    assert.match(h.messages[0], /互頂輸入或候選尚未保存/, 'B187_D_REAL_REFUSAL_MESSAGE');
    assert.equal(h.oc.skeletonPick, existingPick, 'B187_D_REJECT_PRESERVES_PICK');
    assert.equal(h.oc.selection, selection, 'B187_D_REJECT_PRESERVES_SELECTION_IDENTITY');
    assert.equal(h.oc.sel, sel, 'B187_D_REJECT_PRESERVES_SEL_IDENTITY');
    assert.deepEqual(h.effects, [], 'B187_D_REJECT_ZERO_PRESENTATION');
    assert.deepEqual(h.snapshot(), before, 'B187_D_REJECT_PRESERVES_INSPECTOR_DRAFT_HISTORY');
    h.rerenderDraft();
    assert.deepEqual(h.fields(), before.fields, 'B187_D_REJECT_PRIVATE_DRAFT_SURVIVES_RERENDER');
    assert.equal(h.workspace.hasWork, true, 'B187_D_REJECT_DRAFT_REMAINS_DIRTY');
  });
}

test('B187_D_CANCEL_REAL_DRAFT_REOPENS_GATE_AND_PLAIN_CLICK_CLEARS_PICK', async () => {
  const h = await fixture();
  await h.cancel();
  assert.equal(h.workspace.hasWork, false, 'B187_D_CANCEL_CLEARS_WORK');
  h.effects.length = 0;
  h.click();
  assert.deepEqual(plain(h.oc.skeletonPick), {kind: 'boundary', id: 1, timber: 108}, 'B187_D_ACCEPTED_CLICK_PICKS');
  assert.equal(h.oc.navigationSequence, 44, 'B187_D_ACCEPTED_CLICK_NAVIGATES');
  assert.ok(h.effects.includes('inspector') && h.effects.includes('objects'), 'B187_D_ACCEPTED_CLICK_PRESENTS');
  assert.deepEqual(h.messages, [], 'B187_D_GATE_NOT_ALWAYS_REFUSING');
  h.click({skeleton: null});
  assert.equal(h.oc.skeletonPick, null, 'B187_D_ACCEPTED_PLAIN_CLICK_CLEARS');
  assert.equal(h.oc.navigationSequence, 45, 'B187_D_PLAIN_CLICK_NAVIGATES');
});

test('B187_D_PRISTINE_PAIR_ALLOWS_ADDITIVE_SELECTION_WITHOUT_SKELETON_PICK', async () => {
  const h = await fixture({dirty: false});
  h.click({additive: true});
  assert.equal(h.workspace.hasWork, false, 'B187_D_PRISTINE_FORM_IS_NOT_DIRTY');
  assert.deepEqual(plain(h.oc.selection), [], 'B187_D_ADDITIVE_TOGGLES_EXISTING_SELECTION');
  assert.equal(h.oc.sel, null, 'B187_D_ADDITIVE_CLEARS_SINGLE_SEL');
  assert.equal(h.oc.skeletonPick, null, 'B187_D_ADDITIVE_HAS_NO_PICK');
  assert.equal(h.oc.navigationSequence, 44, 'B187_D_PRISTINE_GATE_ACCEPTS');
  assert.deepEqual(h.messages, [], 'B187_D_PRISTINE_NO_REFUSAL');
});
