'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync(require.resolve('./x7_browser_measure.cjs'), 'utf8');
const start = source.indexOf('function installPageProbe(){');
const next = source.indexOf('\nfunction parseOptions(', start);
assert.ok(start >= 0 && next > start, 'X7_PROBE_SOURCE_PRESENT');

let time = 0;
let mutation;
const frames = [];
const listeners = new Map();
const window = {
  fetch() { throw new Error('unused fake fetch'); },
  addEventListener(name, fn) { listeners.set(name,fn); },
  removeEventListener(name) { listeners.delete(name); }
};
class MutationObserver {
  constructor(callback) { mutation = callback; }
  observe() {}
  disconnect() {}
}
const sandbox = {
  window, MutationObserver, PerformanceObserver: { supportedEntryTypes: [] },
  performance: { now: () => time },
  document: { body: {}, querySelectorAll: () => [] },
  innerWidth: 390, innerHeight: 844, devicePixelRatio: 1,
  view3: false, oc: {focus: null}, fe: {timbers: []},
  requestAnimationFrame(fn) { frames.push(fn); return frames.length; },
  cancelAnimationFrame() {}
};
vm.runInNewContext(source.slice(start,next) + '\ninstallPageProbe();', sandbox);
const probe = window.__x7Measure;
const target = { nodeType: 1, closest: () => true };
const frame = ms => {
  time = ms;
  const fn = frames.shift();
  if (fn) fn(time);
};
const mutate = ms => { time = ms; mutation([{target}]); };

probe.arm({name:'redo', event:'click', selector:'#faceRedoButton', needsRequest:false}, () => false, () => true);
listeners.get('click')({type:'click', target, isTrusted:true, timeStamp:0});
frame(16);
frame(32);
assert.equal(probe.result().done, false, 'X7_PENDING_UNTIL_TWO_COMPLETE_STABLE_PAINT_OPPORTUNITIES');

mutate(33);
frame(48);
frame(64);
frame(80);
const before = probe.result();
assert.equal(before.done, true, 'X7_TWO_FULL_FRAME_WINDOWS_FINISH');
assert.equal(before.stableFrames, 2, 'X7_TWO_STABLE_PAINT_OPPORTUNITIES');
assert.equal(before.lastMutation, 33, 'X7_FRAME_MUTATION_RESETS_SETTLING');

mutate(81);
const after = probe.result();
assert.deepEqual([after.end,after.stableFrames,after.mutations,after.lastMutation],
  [before.end,before.stableFrames,before.mutations,before.lastMutation],
  'X7_COMPLETED_MEASUREMENT_IMMUTABLE_AFTER_LATE_PAINT');
probe.cleanup();
console.log('X7_CAUSAL_PAINT_CLOCK_SELFTEST_OK');
