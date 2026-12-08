'use strict';
// Read-only diagnostic: exercise unchanged public product modules and report
// the existing R63 loss. This is not a passing regression for that behavior.
const assert = require('node:assert/strict');
const path = require('node:path');
const root = path.resolve(__dirname, '../../../..');
const E = require(path.join(root, 'geometry-web/evidence-links.js'));
const P = require(path.join(root, 'geometry-web/project-store.js'));
const clone = structuredClone;

async function main() {
  const capabilityFindings = ['reconstruction-data/1', 'source-reassociation/1', 'model-carrier-edit/1'].map(capability => {
    let message = null;
    try { P.assertProjectCapabilities({requiredCapabilities: [capability]}, P.readerCapabilities([])); }
    catch (error) { message = error.message; }
    return {capability, advertised: P.readerCapabilities([]).includes(capability), rejection: message};
  });
  assert.ok(capabilityFindings.every(f => !f.advertised && f.rejection));
  console.log(JSON.stringify({kind: 'unsupported-capability-observation', findings: capabilityFindings}, null, 2));

  const sourceHash = 'a'.repeat(64), definitionPin = 'b'.repeat(64), valuePin = 'c'.repeat(64);
  const oldMark = '0123456789abcdef0123456789abcdef:1';
  const document = {sourceHash, referencePageId: 'reference-0', page: 1,
    coordinateSpace: E.COORDINATES, pageWidth: 300, pageHeight: 200,
    rotationBasis: 0, cropBasis: [20, 30, 200, 120]};
  const oldLink = {evidenceId: 'evidence-old', document, region: [30, 40, 80, 25],
    target: {projectScope: 'project-a', kind: 'parameter-field', parameterId: 2,
      fieldId: 0, definitionPin, valuePin, incarnation: oldMark},
    observations: {drawing: {rawText: '圖面 3235', rawValue: '3235', unit: 'mm', note: ''}, measurement: null},
    humanConfirmation: {documentHash: sourceHash, definitionPin, valuePin, confirmedAt: '2026-12-08T00:00:00.000Z'},
    identityBasis: 'ledger', adoption: {observation: 'drawing', literal: '3235', value: {num: '3235', den: '1'},
      definitionPinBefore: 'd'.repeat(64), definitionPinAfter: definitionPin, adoptedAt: '2026-12-08T00:00:00.000Z'}};
  let attachment = {schema: E.SCHEMA_V2, links: [clone(oldLink)]};
  E.validate(attachment);
  const stamp = {projectScope: 'project-a', contextToken: 'ctx-a', revision: 0, nativeRevision: 7};
  let writes = 0;
  const controller = E.createController({
    readFeatureAttachment: () => clone(attachment),
    setFeatureAttachment: (kind, value) => { assert.equal(kind, E.KIND); attachment = clone(value); writes++; stamp.revision++; },
    getStamp: () => clone(stamp),
    readCurrent: async (doc, target) => ({document: doc, target, identityStatus: 'continuous', nativeRevision: 7}),
    uuid: () => 'unused', now: () => '2026-12-08T00:01:00.000Z', locateDocument: async () => ({}),
    ledger: {async ensureActive() {}, async readTarget() {
      return {definitionPin: 'e'.repeat(64), valuePin: 'f'.repeat(64),
        incarnation: '0123456789abcdef0123456789abcdef:2', assemblyOwned: false};
    }},
  });
  await controller.rebind(oldLink.evidenceId, {kind: 'parameter-field', parameterId: 3, fieldId: 0});
  E.validate(attachment);
  const current = attachment.links[0], serialized = JSON.stringify(attachment);
  console.log(JSON.stringify({kind: 'existing-product-defect', clauses: ['D62', 'R58', 'R63'],
    writes, oldTarget: oldLink.target, currentTarget: current.target,
    observationsPreserved: JSON.stringify(current.observations) === JSON.stringify(oldLink.observations),
    newTargetIsUnreviewed: current.humanConfirmation === null && current.adoption === null,
    oldMarkExistsAnywhereInSavedAttachment: serialized.includes(oldMark),
    oldAdoptionTimeExistsAnywhereInSavedAttachment: serialized.includes(oldLink.adoption.adoptedAt),
    savedLinkFields: Object.keys(current),
    defect: '重新關聯清除舊核對／採用，且保存附件中沒有保留原目標、原記號及採用時點的審查足跡。'}, null, 2));
}
main().catch(error => { console.error(error); process.exitCode = 1; });
