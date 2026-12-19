'use strict';

// 測具用：只觀測 DOM 與瀏覽器實際派發的事件；不呼叫元素 click()，
// 不搬動控制、不改樣式、不替產品執行動作。失敗仍保留原始命中與事件資料。
function passed(probe) {
  if (!probe || !probe.target || probe.target.inView !== true || probe.target.hit !== true || probe.target.disabled || !Array.isArray(probe.events)) return false;
  const types = ['pointerdown', 'pointerup', 'click'];
  let previous = -1;
  return types.every(type => {
    const index = probe.events.findIndex((event, position) => position > previous && event.type === type && event.trusted === true && event.onTarget === true &&
      Math.abs(event.x - probe.target.x) <= 1 && Math.abs(event.y - probe.target.y) <= 1);
    if (index < 0) return false;
    previous = index;
    return true;
  });
}

async function clickWithProof(S, selector) {
  const target = await S.p.evaluate(sel => {
    const node = document.querySelector(sel);
    if (!node) return null;
    const box = node.getBoundingClientRect();
    const x = box.left + box.width / 2, y = box.top + box.height / 2;
    const style = getComputedStyle(node);
    const inView = !node.hidden && !node.closest('[hidden], [inert]') && box.width > 0 && box.height > 0 &&
      style.visibility !== 'hidden' && style.display !== 'none' && Number(style.opacity) !== 0 &&
      x >= 0 && x < innerWidth && y >= 0 && y < innerHeight;
    const top = inView ? document.elementFromPoint(x, y) : null;
    const events = [];
    const listener = event => events.push({ type: event.type, trusted: event.isTrusted,
      onTarget: event.target === node || node.contains(event.target), x: event.clientX, y: event.clientY,
      target: event.target && (event.target.id || event.target.tagName) });
    const types = ['pointerdown', 'pointerup', 'click'];
    for (const type of types) window.addEventListener(type, listener, true);
    window.__b183PointerProbe = { events, listener, types };
    return { selector: sel, x, y, rect: [box.left, box.top, box.width, box.height], inView,
      hit: !!top && (top === node || node.contains(top)), disabled: !!node.disabled,
      top: top && (top.id || top.tagName), text: String(node.textContent || '').trim() };
  }, selector);
  if (!target) return { target: null, events: [], pass: false };
  let events;
  try {
    // 就算遮擋者存在也派發同一組真實指標事件；不得靠 hit-test 結果代替事件。
    // 視窗外沒有合法可點位置，直接記否，不把座標夾到另一個控制上。
    if (target.inView) {
      const point = { x: target.x, y: target.y };
      await S.cdp.send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...point, button: 'none' });
      await S.cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', ...point, button: 'left', buttons: 1, clickCount: 1 });
      await S.cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', ...point, button: 'left', buttons: 0, clickCount: 1 });
    }
  } finally {
    events = await S.p.evaluate(() => {
      const probe = window.__b183PointerProbe;
      if (!probe) return [];
      for (const type of probe.types) window.removeEventListener(type, probe.listener, true);
      delete window.__b183PointerProbe;
      return probe.events;
    });
  }
  const result = { target, events };
  return { ...result, pass: passed(result) };
}

module.exports = { passed, clickWithProof };
