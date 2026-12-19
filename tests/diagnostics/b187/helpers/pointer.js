'use strict';

// Observational listeners only; actions use Chromium Input, never click() or dispatchEvent().
function passed(probe) {
  if (!probe?.target || probe.target.inView !== true || probe.target.hit !== true ||
      probe.target.disabled !== false || !Array.isArray(probe.events)) return false;
  let previous = -1;
  return ['pointerdown', 'pointerup', 'click'].every(type => {
    const index = probe.events.findIndex((event, position) => position > previous && event.type === type &&
      event.trusted === true && event.onTarget === true &&
      Math.abs(event.x - probe.target.x) <= 1 && Math.abs(event.y - probe.target.y) <= 1);
    if (index < 0) return false;
    previous = index;
    return true;
  });
}
async function clickWithProof(S, selector, options = {}) {
  const target = await S.p.evaluate(({sel, exact, point, canvas}) => {
    const node = document.querySelector(sel);
    if (!node) return null;
    const box = node.getBoundingClientRect();
    let shown = !node.closest('[hidden], [inert]') && box.width > 0 && box.height > 0;
    for (let e = node; e; e = e.parentElement) {
      const style = getComputedStyle(e);
      if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) shown = false;
    }
    const points = point ? [point] : [.5, .42, .58, .35, .65, .28, .72].map(f => ({
      x: box.left + box.width * (box.width >= box.height ? f : .5),
      y: box.top + box.height * (box.height > box.width ? f : .5)
    }));
    const candidates = points.map(p => {
      const inView = shown && p.x >= 0 && p.x < innerWidth && p.y >= 0 && p.y < innerHeight;
      const top = inView ? document.elementFromPoint(p.x, p.y) : null;
      return {...p, inView, hit: !!top && (top === node || (!exact && node.contains(top))), top: top && (top.id || top.tagName)};
    });
    const chosen = candidates.find(p => p.inView && p.hit) || candidates[0];
    const events = [], types = ['pointerdown', 'pointerup', 'click', 'gotpointercapture', 'lostpointercapture'];
    const listener = event => events.push({type: event.type, trusted: event.isTrusted,
      onTarget: event.target === node || (!exact && node.contains(event.target)),
      pointerId: event.pointerId, captureOwner: event.target === document.getElementById('ocv'),
      captured: document.getElementById('ocv')?.hasPointerCapture(event.pointerId) === true,
      x: event.clientX, y: event.clientY, target: event.target && (event.target.id || event.target.tagName)});
    for (const type of types) window.addEventListener(type, listener, true);
    window.__b187PointerProbe = {events, listener, types};
    return {selector: sel, ...chosen, canvas, disabled: !!node.disabled, rect: [box.left, box.top, box.width, box.height]};
  }, {sel: selector, exact: options.exact === true, point: options.point || null, canvas: options.canvas === true});
  if (!target) return {target: null, events: []};
  let events;
  try {
    if (target.inView) {
      const point = {x: target.x, y: target.y};
      await S.cdp.send('Input.dispatchMouseEvent', {type: 'mouseMoved', ...point, button: 'none'});
      await S.p.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
      if (options.beforePress) await options.beforePress();
      await S.cdp.send('Input.dispatchMouseEvent', {type: 'mousePressed', ...point, button: 'left', buttons: 1, clickCount: 1});
      await S.cdp.send('Input.dispatchMouseEvent', {type: 'mouseReleased', ...point, button: 'left', buttons: 0, clickCount: 1});
    }
  } finally {
    events = await S.p.evaluate(() => {
      const probe = window.__b187PointerProbe;
      if (!probe) return [];
      for (const type of probe.types) window.removeEventListener(type, probe.listener, true);
      delete window.__b187PointerProbe;
      return probe.events;
    });
  }
  return {target, events};
}
// Shipping object-canvas code captures the pointer at #ocv and redraws on up.
// Prove the original stripe down plus the same pointer's observed capture route;
// demanding click on a detached old SVG node would reject normal real input.
function passedCanvas(probe) {
  if (!probe?.target || probe.target.canvas !== true || probe.target.inView !== true ||
      probe.target.hit !== true || probe.target.disabled !== false || !Array.isArray(probe.events)) return false;
  const downIndex = probe.events.findIndex(e => e.type === 'pointerdown' && e.trusted === true && e.onTarget === true &&
    Number.isInteger(e.pointerId) && Math.abs(e.x - probe.target.x) <= 1 && Math.abs(e.y - probe.target.y) <= 1);
  if (downIndex < 0) return false;
  const id = probe.events[downIndex].pointerId;
  const gotIndex = probe.events.findIndex((e, i) => i > downIndex && e.type === 'gotpointercapture' && e.trusted === true && e.pointerId === id && e.captureOwner === true);
  const upIndex = probe.events.findIndex((e, i) => i > gotIndex && e.type === 'pointerup' && e.trusted === true && e.pointerId === id &&
    e.captureOwner === true && e.captured === true && Math.abs(e.x - probe.target.x) <= 1 && Math.abs(e.y - probe.target.y) <= 1);
  const lostIndex = probe.events.findIndex((e, i) => i > upIndex && e.type === 'lostpointercapture' && e.trusted === true && e.pointerId === id && e.captureOwner === true);
  return gotIndex > downIndex && upIndex > gotIndex && lostIndex > upIndex;
}
module.exports = {passed, passedCanvas, clickWithProof};
