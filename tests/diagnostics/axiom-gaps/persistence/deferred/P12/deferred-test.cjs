'use strict';
// Deferred I58 case; not part of the selected 20-clause integration gate.
const path = require('node:path');
const ROOT = path.resolve(__dirname, '../../../../../..');
const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const Project = require(path.join(ROOT, 'geometry-web/project-store.js'));
const Settings = require(path.join(ROOT, 'geometry-web/cutting-settings.js'));
const zip = require(path.join(ROOT, 'geometry-web/vendor/fflate/umd/index.js'));
globalThis.crypto ||= crypto.webcrypto;
const clone = structuredClone;
const hash = 'a'.repeat(64);
const stock = () => ({key: 1, name: '測試原材', section: [27, 33], material: null, length: 3000, endTrim: 0});
const settings = () => ({kerf: 3, allowance: 0, minRemnant: 100, stockTypes: [stock()], remnants: [], nextStockKey: 2, nextRemnantKey: 1});
const manifest = value => ({format: Project.FORMAT, projectId: 'axiom-gaps', name: '條文守門', sceneHash: hash, sources: [], faces: [],
  featureAttachments: {schema: Project.Features.SCHEMA, records: [Project.Features.record(Settings.KIND, value)]}});

test('GAP_P12 I58: a 96-byte UTF-8 stock name is legal and survives the actual archive', async () => {
  const value = settings(); value.stockTypes[0].name = '木'.repeat(32);
  assert.equal(new TextEncoder().encode(value.stockTypes[0].name).length, 96);
  let loaded;
  await assert.doesNotReject(async () => { loaded = await Project.unpack(await Project.pack('', manifest(value), new Map(), zip), zip); }, '96 UTF-8 bytes is a legal name');
  assert.equal(loaded.manifest.featureAttachments.records[0].value.stockTypes[0].name, value.stockTypes[0].name);
  const oversized = clone(value); oversized.stockTypes[0].name += 'a';
  await assert.rejects(async () => Project.pack('', manifest(oversized), new Map(), zip), /STOCK_INVALID/);
});
