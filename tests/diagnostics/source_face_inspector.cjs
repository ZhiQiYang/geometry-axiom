'use strict';

// Reading the layout never reveals the target. Only the wheel and pointer
// input below change the UI.
function inspectToggle() {
  const button = document.querySelector('#workspaceToggleRight');
  const strip = button?.closest('.object-workspace-actions');
  if (!strip || document.body.classList.contains('drawer-right-open') ||
      !button.checkVisibility({visibilityProperty:true, opacityProperty:true})) return null;
  const control = button.getBoundingClientRect(), bar = strip.getBoundingClientRect();
  const left = Math.max(0, bar.left), right = Math.min(innerWidth, bar.right);
  const x = control.left + control.width / 2, y = control.top + control.height / 2;
  const deltaX = control.right > right ? Math.ceil(control.right - right) + 4 :
    control.left < left ? Math.floor(control.left - left) - 4 : 0;
  return {x, y, hit:button.contains(document.elementFromPoint(x, y)), deltaX,
    wheelX:left + 12, wheelY:bar.top + bar.height / 2};
}

function observePointer() {
  const button = document.querySelector('#workspaceToggleRight');
  const types = ['pointerdown','pointerup','click'], events = [];
  const record = event => events.push({type:event.type, trusted:event.isTrusted});
  for (const type of types) button.addEventListener(type, record, true);
  button.__sourceInspectorPointer = () => {
    for (const type of types) button.removeEventListener(type, record, true);
    delete button.__sourceInspectorPointer;
    return events;
  };
}

async function openSourceInspector({read, wait, send, click, sleep, frame}) {
  const probe = '(' + inspectToggle.toString() + ')()';
  const initial = await read(probe);
  if (!initial) return;
  if (initial.deltaX) {
    await send('Input.dispatchMouseEvent', {type:'mouseWheel', x:initial.wheelX,
      y:initial.wheelY, deltaX:initial.deltaX, deltaY:0});
  }
  try {
    await wait(probe + '?.hit === true');
  } catch (error) {
    throw Error('SOURCE_FACE_INSPECTOR_CENTER_HIT: ' + JSON.stringify(await read(probe)), {cause:error});
  }
  const target = await read(probe);
  if (!target?.hit) throw Error('SOURCE_FACE_INSPECTOR_CENTER_HIT: target moved before click');
  await read('(' + observePointer.toString() + ')()');
  let events;
  try {
    await click(target.x, target.y);
  } finally {
    events = await read("document.querySelector('#workspaceToggleRight').__sourceInspectorPointer()");
  }
  const expected = ['pointerdown','pointerup','click'];
  if (events.length !== expected.length || !events.every((e,i) => e.type === expected[i] && e.trusted)) {
    throw Error('SOURCE_FACE_INSPECTOR_TRUSTED_POINTER: ' + JSON.stringify(events));
  }
  await sleep(80);
  await frame();
}

module.exports = {openSourceInspector};
