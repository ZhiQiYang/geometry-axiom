'use strict';
// The complete local dependency closure comes from the pinned Git tree. No
// module from the current product is allowed to enter this historical reader.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {gunzipSync} = require('node:zlib');
const vm = require('node:vm');
const Module = require('node:module');
const BASE = '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf';
const BYTES = 301715;
const SHA256 = '9dfaef3f54c7f388d1307c8411e414df4cca09305062e6bf70a2f9f33b19b2d5';
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/h6-reader-1f0716df.json'), 'utf8'));
assert.equal(fixture.schema, 'h6-pinned-project-reader/1', 'H6_OLD_READER_SCHEMA');
assert.equal(fixture.base, BASE, 'H6_OLD_READER_BASE');
const data = gunzipSync(Buffer.from(fixture.gzipBase64, 'base64'));
assert.equal(data.length, BYTES, 'H6_OLD_READER_FIXED_BYTES');
assert.equal(crypto.createHash('sha256').update(data).digest('hex'), SHA256, 'H6_OLD_READER_FIXED_SHA256');
assert.equal(fixture.decodedBytes, BYTES, 'H6_OLD_READER_METADATA_BYTES');
assert.equal(fixture.decodedSha256, SHA256, 'H6_OLD_READER_METADATA_SHA256');
const files = JSON.parse(data.toString('utf8'));
assert.deepEqual(Object.keys(files).sort(), Object.keys(fixture.gitBlobs).sort(), 'H6_OLD_READER_CLOSURE');
for (const [name, text] of Object.entries(files)) {
  const bytes = Buffer.from(text, 'utf8');
  const blob = crypto.createHash('sha1').update('blob ' + bytes.length + '\0').update(bytes).digest('hex');
  assert.equal(blob, fixture.gitBlobs[name], 'H6_OLD_READER_GIT_BLOB:' + name);
}
const cache = new Map();
function load(name) {
  assert.ok(Object.hasOwn(files, name), 'H6_OLD_READER_NO_CURRENT_MODULE:' + name);
  if (cache.has(name)) return cache.get(name).exports;
  const mod = {exports: {}};
  cache.set(name, mod);
  const requireLocal = request => {
    assert.ok(request.startsWith('.'), 'H6_OLD_READER_LOCAL_ONLY:' + request);
    const target = path.posix.normalize(path.posix.join(path.posix.dirname(name), request));
    assert.ok(!target.startsWith('../'), 'H6_OLD_READER_NO_ESCAPE');
    return load(target.endsWith('.js') ? target : target + '.js');
  };
  vm.runInThisContext(Module.wrap(files[name]), {filename: BASE + '/' + name})(
    mod.exports, requireLocal, mod, name, path.posix.dirname(name));
  return mod.exports;
}
module.exports = {base: BASE, reader: load(fixture.entry)};
