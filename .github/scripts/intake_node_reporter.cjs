'use strict';

// This reporter is loaded by the trusted launcher from outside the candidate tree.
// Test stdout/stderr stays inside event data and cannot be parsed as a verdict.
function clean(value, depth = 0) {
  if (depth > 8) return '[depth limit]';
  if (value === undefined) return null;
  if (value === null || ['string', 'boolean', 'number'].includes(typeof value)) return value;
  if (Array.isArray(value)) return value.map(item => clean(item, depth + 1));
  if (typeof value === 'object') {
    const out = {};
    for (const key of Object.getOwnPropertyNames(value)) {
      if (['__proto__', 'prototype', 'constructor'].includes(key)) continue;
      try { out[key] = clean(value[key], depth + 1); } catch { out[key] = '[unreadable]'; }
    }
    return out;
  }
  return String(value);
}

module.exports = async function* intakeReporter(source) {
  for await (const event of source) {
    yield 'INTAKE_NODE_EVENT ' + JSON.stringify({ type: event.type, data: clean(event.data) }) + '\n';
  }
  yield 'INTAKE_NODE_END\n';
};
