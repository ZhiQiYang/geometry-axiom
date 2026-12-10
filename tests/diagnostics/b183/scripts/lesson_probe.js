'use strict';

// Browser-only operations use CDP input. DOM evaluation only measures and records
// actual events: never set scrollTop, hidden, style or invoke a product action.
const Pointer = require('./pointer_probe.js');

function wheelPassed(target, amount, events) {
  return !!target && Number.isFinite(amount) && amount !== 0 && Array.isArray(events) &&
    events.some(event => event.trusted === true && event.onTarget === true &&
      Math.abs(event.x - target.x) <= 1 && Math.abs(event.y - target.y) <= 1 &&
      Math.sign(event.deltaY) === Math.sign(amount));
}

function readPassed(read) {
  if (!read || !Array.isArray(read.samples) || !read.samples.length ||
      !Array.isArray(read.wheels) || !read.wheels.every(wheel => wheel.pass === true)) return false;
  const first = read.samples[0], last = read.samples.at(-1);
  if (first.atStart !== true || last.atEnd !== true || !Array.isArray(first.expected) || !first.expected.length) return false;
  const expected = JSON.stringify(first.expected), seen = new Set();
  let coveredUntil = first.scrollTop;
  for (const sample of read.samples) {
    if (sample.ready !== true || sample.frame !== first.frame ||
        JSON.stringify(sample.expected) !== expected || !Array.isArray(sample.visible) ||
        !Number.isFinite(sample.scrollTop) || !Number.isFinite(sample.clientHeight) || sample.clientHeight < 44 ||
        sample.scrollTop > coveredUntil + 1) return false;
    coveredUntil = Math.max(coveredUntil, sample.scrollTop + sample.clientHeight);
    for (const index of sample.visible) seen.add(index);
  }
  return first.expected.every(index => seen.has(index));
}

function passed(probe) {
  return !!probe && readPassed(probe.initial) && probe.close?.pass === true &&
    probe.closed?.collapsed === true && probe.closed?.openControlVisible === true &&
    probe.reopen?.pass === true && readPassed(probe.reopened) &&
    probe.restore?.pass === true && probe.final?.ready === true && probe.final?.atStart === true;
}

async function inspect(S) {
  return S.p.evaluate(() => {
    const lesson = document.getElementById('paramGridLesson');
    const canvas = document.getElementById('canvasViewport');
    const stage = document.getElementById('paramGridLessonStage');
    const open = document.getElementById('paramGridLessonOpen');
    if (!lesson?.isConnected || !canvas || !stage || !open) return null;
    const shown = node => {
      const box = node.getBoundingClientRect(), style = getComputedStyle(node);
      return !node.hidden && box.width > 0 && box.height > 0 &&
        style.display !== 'none' && style.visibility !== 'hidden' && Number(style.opacity) !== 0;
    };
    const box = lesson.getBoundingClientRect(), view = canvas.getBoundingClientRect();
    const clip = { left: Math.max(0, view.left, box.left + lesson.clientLeft),
      top: Math.max(0, view.top, box.top + lesson.clientTop),
      right: Math.min(innerWidth, view.right, box.left + lesson.clientLeft + lesson.clientWidth),
      bottom: Math.min(innerHeight, view.bottom, box.top + lesson.clientTop + lesson.clientHeight) };
    const belongs = (x, y) => { const target = document.elementFromPoint(x, y); return !!target && lesson.contains(target); };
    const inside = r => r.left >= clip.left - 1 && r.right <= clip.right + 1 && r.top >= clip.top - 1 && r.bottom <= clip.bottom + 1;
    const point = { x: (clip.left + clip.right) / 2, y: (clip.top + clip.bottom) / 2 };
    const expected = [], visible = [], text = [];
    for (const [index, node] of [...stage.querySelectorAll('svg text')].entries()) {
      if (!shown(node) || !String(node.textContent).trim()) continue;
      const r = node.getBoundingClientRect();
      expected.push(index); text.push(String(node.textContent).trim());
      const y = r.top + r.height / 2;
      if (inside(r) && [0.1, 0.5, 0.9].every(t => belongs(r.left + r.width * t, y))) visible.push(index);
    }
    const withinCanvas = box.left >= view.left - 1 && box.right <= view.right + 1 &&
      box.top >= view.top - 1 && box.bottom <= view.bottom + 1;
    const ready = lesson.parentElement === canvas && lesson.classList.contains('is-canvas') &&
      lesson.classList.contains('is-open') && shown(lesson) && shown(stage) && withinCanvas &&
      lesson.clientHeight >= 44 && lesson.scrollWidth <= lesson.clientWidth + 1 &&
      clip.right > clip.left && clip.bottom > clip.top && belongs(point.x, point.y);
    const maxScroll = Math.max(0, lesson.scrollHeight - lesson.clientHeight);
    return { ready, expected, visible, text, point, frame: lesson.dataset.frame,
      scrollTop: lesson.scrollTop, clientHeight: lesson.clientHeight, maxScroll,
      atStart: lesson.scrollTop <= 1, atEnd: lesson.scrollTop >= maxScroll - 1,
      collapsed: shown(lesson) && lesson.classList.contains('is-collapsed') && stage.hidden === true,
      openControlVisible: shown(open), rect: [box.left, box.top, box.width, box.height],
      canvasRect: [view.left, view.top, view.width, view.height] };
  });
}

async function settle(S) {
  await S.p.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
}

async function wheel(S, amount) {
  const target = await S.p.evaluate(() => {
    const node = document.getElementById('paramGridLesson');
    if (!node || node.hidden) return null;
    const r = node.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    const top = document.elementFromPoint(x, y);
    if (!(r.width > 0 && r.height > 0 && x >= 0 && x < innerWidth && y >= 0 && y < innerHeight && top && node.contains(top))) return null;
    const events = [];
    const listener = event => events.push({ trusted: event.isTrusted, onTarget: node.contains(event.target),
      x: event.clientX, y: event.clientY, deltaY: event.deltaY });
    window.addEventListener('wheel', listener, { capture: true, passive: true });
    window.__b183LessonWheel = { events, listener };
    return { x, y };
  });
  if (!target) return { pass: false, target: null, events: [] };
  let events;
  try {
    await S.cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...target, button: 'none' });
    await S.cdp.send('Input.dispatchMouseEvent', { type: 'mouseWheel', ...target, deltaX: 0, deltaY: amount });
    await settle(S);
  } finally {
    events = await S.p.evaluate(() => {
      const probe = window.__b183LessonWheel;
      if (!probe) return [];
      window.removeEventListener('wheel', probe.listener, true);
      delete window.__b183LessonWheel;
      return probe.events;
    });
  }
  return { target, amount, events, pass: wheelPassed(target, amount, events) };
}

async function toStart(S) {
  const state = await inspect(S);
  if (!state?.ready) return { pass: false, state };
  const input = state.atStart ? null : await wheel(S, -(state.maxScroll + state.clientHeight));
  const after = await inspect(S);
  return { pass: (!input || input.pass) && after?.ready === true && after.atStart === true, input, state: after };
}

async function read(S) {
  let state = await inspect(S);
  if (!state?.ready) return { samples: state ? [state] : [], wheels: [] };
  // Hovering pauses the existing lesson playback through its real pointer handler.
  await S.cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...state.point, button: 'none' });
  await settle(S);
  const start = await toStart(S);
  const result = { samples: [], wheels: start.input ? [start.input] : [] };
  if (!start.pass) return result;
  state = start.state;
  for (let step = 0; step < 16; step++) {
    result.samples.push(state);
    if (state.atEnd) break;
    const input = await wheel(S, Math.max(1, Math.floor(state.clientHeight / 2)));
    result.wheels.push(input);
    const next = await inspect(S);
    if (!input.pass || !next?.ready || next.scrollTop <= state.scrollTop) break;
    state = next;
  }
  return result;
}

async function readCloseReopen(S) {
  const initial = await read(S);
  const close = await Pointer.clickWithProof(S, '#paramGridLessonClose');
  await settle(S);
  const closed = await inspect(S);
  const reopen = await Pointer.clickWithProof(S, '#paramGridLessonOpen');
  await settle(S);
  const reopened = await read(S);
  const restore = await toStart(S);
  const final = await inspect(S);
  const result = { initial, close, closed, reopen, reopened, restore, final };
  return { ...result, pass: passed(result) };
}

module.exports = { wheelPassed, readPassed, passed, inspect, readCloseReopen };
