'use strict';
// D56/D57: saved edit drafts retain the user's original strings. The expected
// literals are independent of all objects passed to product validation.
const test = require('node:test');
const assert = require('node:assert/strict');
const Project = require('../../geometry-web/project-store.js');
const zip = require('../../geometry-web/vendor/fflate/umd/index.js');
const Features = Project.Features;

function draft(id, fields) {
  return {schema: Features.GRID_SCHEMA, draftId: id, kind: 'source', intent: 'create',
    baseRef: null, inputRefs: [],
    rawForm: {...Object.fromEntries(Features.sourceFields.map(name => [name, ''])), ...fields}};
}

async function reopen(drafts) {
  const value = drafts.length === 1 ? drafts[0] :
    {schema: Features.GRID_DRAFTS_SCHEMA, drafts, orphans: []};
  const manifest = {format: Project.FORMAT, projectId: 'axiom-draft-strings',
    name: '保留未提交原字串', sceneHash: '0'.repeat(64), sources: [], faces: [],
    featureAttachments: {schema: Features.SCHEMA, records: [
      {kind: Features.GRID_KIND, schema: value.schema, value}]}};
  const archive = await Project.pack('', manifest, new Map(), zip);
  return Project.unpack(archive, zip);
}

test('GAP_D56 edit draft ZIP keeps incomplete and whitespace-only input verbatim', async () => {
  const opened = await reopen([draft('unfinished', {
    igName: '  尚未提交  ', igUStep: ' 1e ', igUPhase: ' \t\n ',
  })]);
  const saved = opened.manifest.featureAttachments.records[0].value;
  assert.equal(saved.rawForm.igName, '  尚未提交  ', 'D56 raw names retain both spaces');
  assert.equal(saved.rawForm.igUStep, ' 1e ', 'D56 incomplete numeric text is not normalized');
  assert.equal(saved.rawForm.igUPhase, ' \t\n ', 'D56 whitespace-only text is not converted to empty');
  assert.equal(opened.scene, '', 'an edit draft remains outside World definitions');
});

test('GAP_D57 each grid draft retains its own raw strings regardless of draft order', async () => {
  const opened = await reopen([
    draft('z-draft', {igName: ' 乙 ', igUStep: ' 001830 ', igVStep: '   '}),
    draft('a-draft', {igName: '\t甲\n', igUStep: '+0007 ', igVStep: ' 1e- '}),
  ]);
  const saved = Features.gridDrafts(opened.manifest.featureAttachments.records[0].value);
  const byId = new Map(saved.drafts.map(item => [item.draftId, item.rawForm]));
  assert.deepEqual(new Set(byId.keys()), new Set(['a-draft', 'z-draft']));
  assert.deepEqual([byId.get('z-draft').igName, byId.get('z-draft').igUStep, byId.get('z-draft').igVStep],
    [' 乙 ', ' 001830 ', '   '], 'D57 string fields belong to this draft ID and stay verbatim');
  assert.deepEqual([byId.get('a-draft').igName, byId.get('a-draft').igUStep, byId.get('a-draft').igVStep],
    ['\t甲\n', '+0007 ', ' 1e- '], 'D57 neither order nor numeric appearance authorizes rewriting input');
  assert.equal(opened.scene, '');
});
