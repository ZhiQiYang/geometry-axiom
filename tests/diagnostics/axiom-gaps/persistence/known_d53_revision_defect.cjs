'use strict';
// Expected to fail on baseline main 16f64b652. This is a defect reproducer, not
// a green regression suite, and must never be counted in the new killed set.
const test = require('node:test');
const assert = require('node:assert/strict');
const Drafts = require('../../../../geometry-web/room-candidate-draft.js');
const live = revision => ({id: 'candidate-source-key', method: 'pdf-vector',
  sourcePoints: [[0, 0], [100, 0], [100, 80], [0, 80]], warnings: [], deviation: 0,
  points: [[0, 0], [1000, 0], [1000, 800], [0, 800]], dimensions: [],
  rawInputs: {refRoomVertices: '0,0 1000,0 1000,800 0,800', refRoomLength: '', refRoomEdge: '0'},
  revision, status: 'pending', reviewed: false});

test('DEFECT_D53: runtime candidate revision is absent from portable row data', () => {
  const saved = Drafts.rowsFromLive([live(7)])[0];
  assert.equal(Object.hasOwn(saved, 'draftRevision'), false,
    'D53 does not include a row revision and explicitly forbids runtime state');
});

test('DEFECT_I65: changing only runtime revision does not change the persisted candidate value', () => {
  assert.deepEqual(Drafts.rowsFromLive([live(7)]), Drafts.rowsFromLive([live(8)]),
    'I65 no-op value equality must not depend on a runtime counter');
});
