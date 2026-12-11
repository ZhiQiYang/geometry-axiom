'use strict';
// Compile the actual product module at its original filename, replacing exactly
// one reviewed statement. VM readers see the same bytes. No product file is edited.
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const crypto = require('node:crypto');
const read = fs.readFileSync.bind(fs);
const spec = JSON.parse(read(process.env.AXIOM_GAP_MUTANT, 'utf8'));
const target = fs.realpathSync(path.resolve(process.env.AXIOM_GAP_ROOT, spec.file));
const before = read(target, 'utf8');
if (before.split(spec.old).length !== 2) throw Error('MUTATION_ANCHOR_NOT_UNIQUE: ' + spec.id);
const after = before.replace(spec.old, spec.new);
const digest = value => crypto.createHash('sha256').update(value).digest('hex');
const matches = value => {
  try { return fs.realpathSync(value) === target; } catch { return false; }
};
const originalLoader = Module._extensions['.js'];
Module._extensions['.js'] = function (module, filename) {
  if (!matches(filename)) return originalLoader(module, filename);
  process.stderr.write('MUTATION_LOADED ' + spec.id + ' ' + spec.file + ' ' + digest(after) + '\n');
  module._compile(after, filename);
};
fs.readFileSync = function (filename, options) {
  if (!matches(filename)) return read(filename, options);
  process.stderr.write('MUTATION_READ ' + spec.id + ' ' + spec.file + ' ' + digest(after) + '\n');
  const encoding = typeof options === 'string' ? options : options?.encoding;
  return encoding ? after : Buffer.from(after);
};
