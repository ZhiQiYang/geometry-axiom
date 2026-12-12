/* R11 face-canvas touch slice. Real CDP touch (Input.dispatchTouchEvent) into
 * the real native service and the existing face pointer path. Fixture setup
 * (native lines, enterFocus, underlay image, calibration start) and the BUSY /
 * STALE fault injections are labelled; observation never replaces handlers,
 * gesture state, timers or native replies. CDP touch is not physical touch.
 */
'use strict';

const READ_COMMAND = /^(?:dump|dump-deidentified|objects|surfaces|references|engineering-read|source-inspect|render|boundary \d+|obstacles \d+|newid(?: \d+)?)$/;
const CASES = ['LONG_PRESS_390', 'LONG_PRESS_1400', 'TAP_SELECT', 'DRAG_VERTEX', 'DRAG_SECOND_FINGER',
  'DRAFT_SECOND_FINGER', 'DRAFT_CLOSE_DRAG', 'UNDERLAY_SECOND_FINGER', 'CALIBRATION_SECOND_FINGER', 'TIMBER',
  'SELECTION_SECOND_FINGER', 'ROOM_OUTLINE_SECOND_FINGER', 'SHEET_FORM_390', 'SHEET_FORM_1400', 'MIXED_MOUSE',
  'PINCH', 'PINCH_OLD_ZOOM', 'PINCH_UPPER', 'BUSY', 'STALE_OWNER', 'SHARED_ROOM_UNDERLAY', 'UNDERLAY_DOWNLOADED_SECOND_FINGER',
  'SELECTION_OP_SECOND_FINGER', 'ROOM_OTHER_POINTER_PAN', 'ROOM_OTHER_POINTER_OVERLAP', 'UNDERLAY_INTERLEAVED_WRITE',
  'SKELETON_SECOND_FINGER_1400', 'SKELETON_SECOND_FINGER_390'];

module.exports = async helpers => {
  const {send, eval_, waitForUI, exceptionCount, makeCheck} = helpers;
  console.log('=== P1164. 面內畫布觸控：長按 sheet、雙指與各 owner 取消 ===');
  const check = makeCheck({prefix:'P1164 ', throwOnFail:true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error('P1164 evaluation: '+value.__err);
    return value;
  };
  const page = (fn,...args) => read('('+fn.toString()+')('+args.map(value=>JSON.stringify(value)).join(',')+')');
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const precondition = (name,value,details) => {
    if (value !== true) throw Error('P1164_SETUP '+name+' '+JSON.stringify(details));
  };
  const frames = () => read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  let touching = false, surface = null;
  const results = [];
  const touchPoint = (p,id) => ({x:p.x,y:p.y,id,radiusX:1,radiusY:1,force:1});
  async function touch(type, points = []) {
    await send('Input.dispatchTouchEvent', {type,touchPoints:points.map((p,i)=>touchPoint(p,p.id ?? i))});
    touching = type !== 'touchEnd' && type !== 'touchCancel';
  }
  async function mouseDrag(path, button = 'left') {
    const first = path.at(0), last = path.at(-1);
    await send('Input.dispatchMouseEvent', {type:'mouseMoved',x:first.x,y:first.y,button:'none'});
    await send('Input.dispatchMouseEvent', {type:'mousePressed',x:first.x,y:first.y,button,buttons:button==='left'?1:2,clickCount:1});
    for (const p of path.slice(1)) await send('Input.dispatchMouseEvent', {type:'mouseMoved',x:p.x,y:p.y,button,buttons:button==='left'?1:2});
    await send('Input.dispatchMouseEvent', {type:'mouseReleased',x:last.x,y:last.y,button,buttons:0,clickCount:1});
  }
  async function key(name, code, vk) {
    for (const type of ['rawKeyDown','keyUp']) await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk});
    await frames();
  }
  async function settle() {
    await waitForUI('!oc.busy && window.__p1164.pending===0 && pendingApiResults.size===0 && connection.phase==="ready"', 15000);
    await frames();
  }
  async function until(name, expression) {
    let timedOut = false;
    try { await waitForUI(expression, 15000); }
    catch (error) {
      if (!String(error.message).startsWith('UI condition timed out at ')) throw error;
      timedOut = true;
    }
    check(name, !timedOut && await read('!!('+expression+')'), timedOut ? await snapshot() : undefined);
  }
  const snapshot = () => read(`({sel:fe.sel,tool:fe.tool,drag:fe.drag&&{kind:fe.drag.kind,moved:fe.drag.moved},work:!!fe.work,
    draft:fe.draft?.pts,ulDrag:!!fe.ulDrag,ulCalib:fe.ulCalib?.pts,busy:oc.busy,phase:connection.phase,
    menu:{hidden:$('feCtxMenu').hidden,sheet:$('feCtxMenu').classList.contains('fcm-sheet')},
    camera:{x:fe.panX,y:fe.panY,z:fe.zoom},rings:__p1164.rings,menus:__p1164.menus,touches:__p1164.touches.slice(-6),
    requests:__p1164.requests.slice(-6)})`);
  function installProbe() {
    window.__p1164?.cleanup?.();
    const p = window.__p1164 = {requests:[],pending:0,touches:[],rings:[],menus:[],history:[]};
    const observe = event => p.touches.push({type:event.type,trusted:event.isTrusted,timestamp:event.timeStamp,
      touches:event.touches.length,target:event.target?.id || event.target?.tagName});
    for (const type of ['touchstart','touchmove','touchend','touchcancel']) window.addEventListener(type,observe,true);
    let ringShown = false, menuShown = false;
    const observer = new MutationObserver(() => {
      const ring = document.querySelector('.r11-press-ring'), menu = document.getElementById('feCtxMenu');
      const visibleRing = !!ring && ring.getClientRects().length > 0;
      const visibleMenu = !!menu && !menu.hidden && menu.getClientRects().length > 0;
      if (visibleRing && !ringShown) p.rings.push({at:performance.now(),hidden:ring.getAttribute('aria-hidden')});
      if (visibleMenu && !menuShown) p.menus.push({at:performance.now(),sheet:menu.classList.contains('fcm-sheet')});
      ringShown = visibleRing; menuShown = visibleMenu;
    });
    observer.observe(document.body,{subtree:true,childList:true,attributes:true});
    const original = window.fetch;
    const wrapped = async (...args) => {
      let command;
      try {
        const url = new URL(typeof args.at(0) === 'string' ? args.at(0) : args.at(0).url, location.href);
        if (url.pathname === '/api') command = JSON.parse(args.at(1)?.body || '{}').cmd;
      } catch (_) { /* forward unchanged */ }
      if (typeof command !== 'string') return original.apply(window,args);
      const row = {command}; p.requests.push(row); p.pending++;
      try { return await original.apply(window,args); } finally { p.pending--; }
    };
    window.fetch = wrapped;
    p.clearGesture = () => { p.touches.length = p.rings.length = p.menus.length = 0; };
    p.cleanup = () => {
      observer.disconnect();
      for (const type of ['touchstart','touchmove','touchend','touchcancel']) window.removeEventListener(type,observe,true);
      if (window.fetch === wrapped) window.fetch = original;
      delete window.__p1164;
    };
  }
  async function query(command) {
    const result = await read('apiRequest('+JSON.stringify(command)+')');
    precondition('NATIVE_COMMAND', result?.ok === true && !result.preview, {command,result});
    return result;
  }
  async function checkpoint() {
    const scene = (await query('dump')).text;
    const pin = await page(()=>{const h=ReferenceWorkspace.history,p=window.__p1164;
      p.history.push({frame:h.frame,undo:h.undo.slice(),redo:h.redo.slice(),group:h.group});return p.history.length-1;});
    return {scene,pin,mark:await read('__p1164.requests.length')};
  }
  const writes = async mark => (await read(`__p1164.requests.slice(${mark})`)).filter(row=>!READ_COMMAND.test(row.command)).map(row=>row.command);
  async function unchanged(before, name) {
    check(name+'_WORLD', (await query('dump')).text === before.scene);
    check(name+'_HISTORY', await page(index=>{const h=ReferenceWorkspace.history,b=window.__p1164.history.at(index);
      const eq=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z.at(i));
      return h.frame===b.frame&&h.group===b.group&&eq(h.undo,b.undo)&&eq(h.redo,b.redo);},before.pin));
    const written = await writes(before.mark);
    check(name+'_ZERO_WRITES', written.length === 0, written);
  }
  async function closed(name) {
    check(name, await read(`$('feCtxMenu').hidden && !document.querySelector('.r11-press-ring')`), await snapshot());
  }
  async function pastDeadline() {
    await until('GESTURE_DEADLINE_OBSERVED', `(()=>{const e=__p1164.touches.find(e=>e.type==='touchstart');
      return !!e&&performance.now()>=e.timestamp+520;})()`);
    await frames();
  }
  async function fixture(width = 1400, height = 900, outline = '0,0 4000,0 4000,3000 0,3000') {
    if (touching) await touch('touchCancel');
    await page(()=>{window.FaceContextMenu?.hide();window.CanvasContextMenu?.hide();
      closeDialogs();closeMenus();closePanels();resetSceneFocus();});
    await send('Emulation.setDeviceMetricsOverride', {width,height,deviceScaleFactor:1,mobile:false});
    await frames(); await settle();
    await query('reset');
    const ids = await query('newid');
    surface = ids.surfaces.at(0);
    precondition('FRESH_SURFACE_ID', Number.isSafeInteger(surface) && surface > 0, ids);
    await query('line surface '+surface+' origin 0 0 2500 u +x v +y outline '+outline);
    // Fixture: give the card its canvas position now; otherwise a later re-render
    // persists it at an arbitrary moment inside the gesture's write window.
    await query('line canvas-pos boundary '+surface+' 60 60');
    // Fixture: open the existing face editor; the gesture under test begins later.
    await page(async id=>{await setView3(false);await renderObjects({persistPositions:false});await enterFocus('face',id);
      feSetTool('select');closePanels();$('faceSnapToggle').checked=true;$('faceGridSizeSelect').value='50';feFit(feCurrentBounds());},surface);
    await settle();
    await until('FIXTURE_FACE_OPEN', `oc.focus?.t==='face' && oc.edit?.bid===${surface} && !!document.querySelector('[data-face-hit="e:0:0"]')`);
    await read('__p1164.clearGesture();void 0');
  }
  // Client point for a face-local (u,v), then an independent hit test.
  async function facePoint(u, v, hit) {
    const p = await page((u,v,hit)=>{
      const m=document.getElementById('faceEditorRoot').getScreenCTM(),p=new DOMPoint(u,v).matrixTransform(m);
      const node=document.elementFromPoint(p.x,p.y),r=document.getElementById('faceEditorViewport').getBoundingClientRect();
      const key=node?.closest?.('[data-face-hit]')?.getAttribute('data-face-hit') ?? null;
      return {x:p.x,y:p.y,key,inside:p.x>r.left+4&&p.x<r.right-4&&p.y>r.top+4&&p.y<r.bottom-4,
        target:node?.id||node?.tagName,face:!!node&&document.getElementById('faceEditorViewport').contains(node)};
    },u,v,hit);
    precondition('FACE_POINT_REACHABLE', p.inside && p.face && p.key === hit, {u,v,hit,p});
    return p;
  }
  const menuModel = () => read(`({title:$('feCtxMenu').querySelector('.fcm-heading strong')?.textContent,
    items:[...$('feCtxMenu').querySelectorAll('[data-fe-act]')].map(e=>({act:e.dataset.feAct,
      label:e.querySelector('.fcm-label')?.textContent,disabled:e.getAttribute('aria-disabled')}))})`);

  async function longPress(width, height) {
    await fixture(width, height);
    const edge = await facePoint(2000, 0, 'e:0:0'), before = await checkpoint();
    await touch('touchStart', [edge]);
    await until('LONG_PRESS_OPENS_SHEET', `!$('feCtxMenu').hidden && $('feCtxMenu').classList.contains('fcm-sheet')`);
    const timing = await read(`({start:__p1164.touches.find(e=>e.type==='touchstart'),ring:__p1164.rings.at(0),menu:__p1164.menus.at(0)})`);
    check('TRUSTED_TOUCH_START', timing.start?.trusted === true && timing.start.touches === 1, timing);
    check('RING_NOT_BEFORE_150_MS', !!timing.ring && timing.ring.at - timing.start.timestamp >= 150 && timing.ring.hidden === 'true', timing);
    check('SHEET_NOT_BEFORE_500_MS', !!timing.menu && timing.menu.at - timing.start.timestamp >= 500 && timing.menu.sheet === true, timing);
    check('LONG_PRESS_SELECTS_DOWN_EDGE', same(await read('fe.sel'), {kind:'edge',loop:0,i:0}), await snapshot());
    check('SHEET_SEARCH_NOT_AUTOFOCUSED', await read(`document.activeElement!==$('feCtxMenu').querySelector('input')`));
    await touch('touchEnd'); await frames();
    check('LIFT_KEEPS_SHEET_WITHOUT_CLICK', await read(`!$('feCtxMenu').hidden && $('feCtxMenu').classList.contains('fcm-sheet') && !document.querySelector('.r11-press-ring')`));
    const layout = await page(()=>{
      const m=document.getElementById('feCtxMenu').getBoundingClientRect(),v=document.getElementById('faceEditorViewport').getBoundingClientRect();
      const rows=[...document.querySelectorAll('#feCtxMenu .fcm-row')].map(e=>e.getBoundingClientRect().height);
      const tiles=[...document.querySelectorAll('#feCtxMenu .fcm-tile')].map(e=>e.getBoundingClientRect().height);
      return {menu:{left:m.left,right:m.right,bottom:m.bottom},viewport:{left:v.left,right:v.right,bottom:v.bottom},rows,tiles,
        scrollWidth:document.documentElement.scrollWidth,innerWidth};
    });
    check('SHEET_SPANS_HOST_AT_BOTTOM', Math.abs(layout.menu.left-Math.max(0,layout.viewport.left)) <= 1 &&
      Math.abs(layout.menu.right-Math.min(layout.innerWidth,layout.viewport.right)) <= 1 && layout.menu.bottom <= layout.viewport.bottom+1, layout);
    check('SHEET_TOUCH_TARGETS_44_64', layout.rows.length > 0 && layout.rows.every(h=>h>=44) && layout.tiles.every(h=>h>=64), layout);
    check('NO_HORIZONTAL_PAGE_SCROLL', layout.scrollWidth <= layout.innerWidth, layout);
    const touchModel = await menuModel();
    await unchanged(before, 'LONG_PRESS_NO_COMMIT');
    await key('Escape','Escape',27);
    check('ESCAPE_CLOSES_SHEET', await read(`$('feCtxMenu').hidden`));
    // Same target with the existing mouse right button: same model, card presentation.
    await mouseDrag([edge], 'right'); await frames();
    await until('MOUSE_RIGHT_CLICK_CARD', `!$('feCtxMenu').hidden && !$('feCtxMenu').classList.contains('fcm-sheet')`);
    check('TOUCH_AND_MOUSE_SAME_MENU_MODEL', same(touchModel, await menuModel()), {touchModel,mouse:await menuModel()});
    await key('Escape','Escape',27);
    await unchanged(before, 'MOUSE_MENU_NO_COMMIT');
  }
  async function tapSelect() {
    await fixture(390, 844);
    const edge = await facePoint(4000, 1500, 'e:0:1'), before = await checkpoint();
    await touch('touchStart', [edge]); await touch('touchEnd');
    await until('TAP_SELECTS_EDGE', `fe.sel?.kind==='edge' && fe.sel.loop===0 && fe.sel.i===1`);
    await pastDeadline(); await settle();
    await closed('TAP_NEVER_OPENS_MENU');
    await unchanged(before, 'TAP_NO_COMMIT');
  }
  async function dragVertex() {
    const run = async kind => {
      await fixture();
      const v = await facePoint(4000, 3000, 'v:0:2'), before = await checkpoint();
      const path = [v, {x:v.x+12,y:v.y}, {x:v.x+40,y:v.y}, {x:v.x+60,y:v.y}];
      if (kind === 'touch') {
        await touch('touchStart', [path.at(0)]);
        await touch('touchMove', [path.at(1)]);
        await until('MOVE_12_PX_STARTS_DRAG', `fe.drag?.kind==='vertex'`);
        for (const p of path.slice(2)) await touch('touchMove', [p]);
        await pastDeadline();
        check('MOVE_OVER_8_PX_NEVER_OPENS_MENU', await read(`$('feCtxMenu').hidden && __p1164.menus.length===0`));
        await touch('touchEnd');
      } else await mouseDrag(path);
      await settle();
      return {scene:(await query('dump')).text, commands:await writes(before.mark), before};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check('MOUSE_VERTEX_DRAG_COMMITS', mouse.scene !== mouse.before.scene && mouse.commands.length > 0, mouse.commands);
    check('TOUCH_VERTEX_DRAG_SAME_COMMANDS', same(touched.commands, mouse.commands), {touch:touched.commands,mouse:mouse.commands});
    check('TOUCH_VERTEX_DRAG_SAME_WORLD', touched.scene === mouse.scene);
  }
  async function dragSecondFinger() {
    await fixture();
    const v = await facePoint(4000, 3000, 'v:0:2'), before = await checkpoint();
    await touch('touchStart', [v]);
    const moved = {x:v.x+40,y:v.y};
    await touch('touchMove', [{x:v.x+12,y:v.y}]); await touch('touchMove', [moved]);
    await until('VERTEX_DRAG_PREVIEW_EXISTS', `fe.drag?.kind==='vertex' && fe.drag.moved===true && !!fe.work`);
    const second = {x:moved.x-200,y:moved.y-120,id:1};
    await touch('touchStart', [moved, second]);
    await until('SECOND_FINGER_RESTORES_VERTEX_PREVIEW', `!fe.drag && !fe.work`);
    await touch('touchMove', [{x:moved.x+30,y:moved.y},{x:second.x+30,y:second.y,id:1}]);
    await touch('touchEnd'); await settle();
    check('NO_VERTEX_DRAG_AFTER_SECOND_FINGER', await read('!fe.drag && !fe.work'));
    await closed('DRAG_SECOND_FINGER_NO_MENU');
    await unchanged(before, 'DRAG_SECOND_FINGER_NO_COMMIT');
  }
  async function draftSecondFinger() {
    await fixture();
    await page(()=>feSetTool('redraw')); await frames();
    const a = await page(()=>{const m=document.getElementById('faceEditorRoot').getScreenCTM(),
      p=new DOMPoint(500,500).matrixTransform(m),q=new DOMPoint(2500,500).matrixTransform(m),r=new DOMPoint(2500,2000).matrixTransform(m);
      return [{x:p.x,y:p.y},{x:q.x,y:q.y},{x:r.x,y:r.y}];});
    for (const p of a.slice(0,2)) { await touch('touchStart', [p]); await touch('touchEnd'); await frames(); }
    await until('TWO_TAPS_PLACE_TWO_DRAFT_POINTS', `fe.tool==='redraw' && fe.draft.pts.length===2`);
    const draft = await read('fe.draft.pts'), before = await checkpoint();
    const third = a.at(2);
    await touch('touchStart', [third]);
    await touch('touchMove', [{x:third.x+12,y:third.y}]); await touch('touchMove', [{x:third.x+30,y:third.y}]);
    await until('DRAG_PLACES_THIRD_DRAFT_POINT', `fe.draft.pts.length===3`);
    await touch('touchStart', [{x:third.x+30,y:third.y},{x:third.x-150,y:third.y-80,id:1}]);
    await until('SECOND_FINGER_RESTORES_DRAFT', `fe.draft.pts.length===2 && JSON.stringify(fe.draft.pts)===${JSON.stringify(JSON.stringify(draft))}`);
    await touch('touchEnd'); await settle();
    check('DRAFT_KEEPS_ORIGINAL_TWO_POINTS', same(await read('fe.draft.pts'), draft) && await read(`fe.tool==='redraw'`));
    await unchanged(before, 'DRAFT_SECOND_FINGER_NO_COMMIT');
  }
  const projectState = () => read(`(()=>{const c=ReferenceWorkspace.context(),p=ReferenceWorkspace.active(${surface}),h=ReferenceWorkspace.history;
    return {revision:ReferenceWorkspace.getProjectState().revision,dirty:!!c.dirty,review:!!p?.reviewRequired,undo:h.undo.length,redo:h.redo.length,
      status:ReferenceWorkspace.getProjectInfo().statusText};})()`);
  const clientOf = (u,v) => page((u,v)=>{const p=new DOMPoint(u,v).matrixTransform(document.getElementById('faceEditorRoot').getScreenCTM());
    return {x:p.x,y:p.y};},u,v);
  async function draftCloseDrag() {
    const run = async kind => {
      await fixture();
      await page(()=>feSetTool('redraw')); await frames();
      const a = [await clientOf(500,500), await clientOf(2500,500), await clientOf(2500,2000)];
      for (const p of a) { await touch('touchStart', [p]); await touch('touchEnd'); await frames(); }
      await until('THREE_TAPS_PLACE_THREE_DRAFT_POINTS', `fe.tool==='redraw' && fe.draft.pts.length===3`);
      const draft = await read('fe.draft.pts'), before = await checkpoint(), first = a.at(0);
      await read('__p1164.clearGesture();void 0');
      const path = [first, {x:first.x+12,y:first.y}, {x:first.x+20,y:first.y}];
      if (kind === 'mouse') await mouseDrag(path);
      else {
        await touch('touchStart', [path.at(0)]);
        for (const p of path.slice(1)) await touch('touchMove', [p]);
        await pastDeadline(); await settle();
        const held = await writes(before.mark);
        check('DRAFT_CLOSE_NOTHING_BEFORE_LIFT', held.length === 0, held);
        if (kind === 'second') {
          await touch('touchStart', [path.at(-1),{x:first.x+200,y:first.y+150,id:1}]);
          await touch('touchEnd'); await settle();
          check('DRAFT_CLOSE_SECOND_FINGER_KEEPS_DRAFT', same(await read('fe.draft.pts'), draft) && await read(`fe.tool==='redraw'`), await snapshot());
          await unchanged(before, 'DRAFT_CLOSE_SECOND_FINGER_NO_COMMIT');
          return null;
        }
        await touch('touchEnd');
      }
      await settle();
      return {scene:(await query('dump')).text, commands:await writes(before.mark), before};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check('MOUSE_DRAFT_CLOSE_COMMITS', mouse.commands.some(c=>/^line boundary /.test(c)), mouse.commands);
    check('TOUCH_DRAFT_CLOSE_SAME_COMMANDS', same(touched.commands, mouse.commands), {touch:touched.commands,mouse:mouse.commands});
    check('TOUCH_DRAFT_CLOSE_SAME_WORLD', touched.scene === mouse.scene);
    await run('second');
  }
  // A placement is one native transaction; wait for its end, not for a quiet gap inside it.
  const transactionEnded = (name, mark) => until(name, `__p1164.requests.slice(${mark}).some(r=>/^line history-(?:end|abort)$/.test(r.command))`);
  const timberForm = () => page(()=>{feSetTool('timber');fiShowTab('timber');$('tbAnchor').value='at-face e0';$('tbRole').value='boundary';
    $('tbA').value='27';$('tbB').value='33';$('tbDir').value='+u';$('tbSide').value='+n';closePanels();return true;});
  async function timber() {
    const run = async kind => {
      await fixture(); await timberForm(); await settle();
      const edge = await facePoint(2000, 0, 'e:0:0'), before = await checkpoint();
      const path = [edge, {x:edge.x+12,y:edge.y}, {x:edge.x+30,y:edge.y}];
      if (kind === 'mouse') await mouseDrag([edge]);
      else if (kind === 'mouseDrag') await mouseDrag(path);
      else if (kind === 'tap') { await touch('touchStart', [edge]); await touch('touchEnd'); }
      else {
        await touch('touchStart', [path.at(0)]);
        for (const p of path.slice(1)) await touch('touchMove', [p]);
        await pastDeadline(); await settle();
        const held = await writes(before.mark);
        check('TIMBER_DRAG_NOTHING_BEFORE_LIFT', held.length === 0, held);
        if (kind === 'second') {
          await touch('touchStart', [path.at(-1),{x:edge.x-150,y:edge.y+200,id:1}]);
          await touch('touchEnd'); await settle();
          await unchanged(before, 'TIMBER_SECOND_FINGER_NO_COMMIT');
          return null;
        }
        await touch('touchEnd');
      }
      await transactionEnded('TIMBER_PLACEMENT_TRANSACTION_ENDS', before.mark); await settle();
      return {scene:(await query('dump')).text, commands:await writes(before.mark)};
    };
    const mouse = await run('mouse'), tap = await run('tap'), mouseDragged = await run('mouseDrag'), dragged = await run('drag');
    check('MOUSE_TIMBER_PLACES', mouse.commands.length > 0 && /timber /.test(mouse.scene), mouse.commands);
    check('TIMBER_TAP_SAME_COMMANDS', same(tap.commands, mouse.commands), {tap:tap.commands,mouse:mouse.commands});
    check('TIMBER_TAP_SAME_WORLD', tap.scene === mouse.scene);
    check('TIMBER_DRAG_SAME_COMMANDS', same(dragged.commands, mouseDragged.commands), {touch:dragged.commands,mouse:mouseDragged.commands});
    check('TIMBER_DRAG_SAME_WORLD', dragged.scene === mouseDragged.scene);
    await run('second');
  }
  async function selectionSecondFinger() {
    await fixture(); await timberForm(); await settle();
    const placing = await read('__p1164.requests.length');
    await mouseDrag([await facePoint(2000, 0, 'e:0:0')]);
    await transactionEnded('FIXTURE_TIMBER_PLACED', placing); await settle();
    await page(()=>feSetTool('select')); await settle();
    const timberHit = await page(()=>document.querySelector('[data-face-hit^="t:"]')?.getAttribute('data-face-hit') ?? null);
    precondition('PLACED_TIMBER_HIT', typeof timberHit === 'string', timberHit);
    const timberAt = await page(hit=>{const b=document.querySelector(`[data-face-hit="${hit}"]`).getBoundingClientRect();
      return {x:b.left+b.width/2,y:b.top+b.height/2};},timberHit);
    await mouseDrag([timberAt]); await settle();
    const selected = await read('[...fe.timberSelection]');
    precondition('TIMBER_SELECTED_BY_MOUSE', selected.length === 1, selected);
    const v = await facePoint(4000, 3000, 'v:0:2'), before = await checkpoint();
    await touch('touchStart', [v]);
    await touch('touchMove', [{x:v.x+12,y:v.y}]); await touch('touchMove', [{x:v.x+40,y:v.y}]);
    await until('VERTEX_DOWN_CLEARS_TIMBER_SELECTION', `fe.drag?.kind==='vertex' && fe.timberSelection.size===0`);
    await touch('touchStart', [{x:v.x+40,y:v.y},{x:v.x-200,y:v.y-120,id:1}]);
    await until('SECOND_FINGER_RESTORES_SELECTION', `!fe.drag && JSON.stringify([...fe.timberSelection])===${JSON.stringify(JSON.stringify(selected))}`);
    await touch('touchEnd'); await settle();
    check('SELECTION_SUMMARY_SHOWS_RESTORED', await read(`!$('feSelectionSummary').hidden`), await snapshot());
    await unchanged(before, 'SELECTION_SECOND_FINGER_NO_COMMIT');
  }
  async function roomOutlineSecondFinger() {
    await underlayFixture();
    await page(()=>fiShowTab('underlay')); await settle();
    // Labelled fixture: calibrate the page and start the existing horizontal divider picking.
    await page(()=>{feUnderlayCalibStart();feUlCalibAddPoint(20,50);feUlCalibAddPoint(180,50);return feUnderlayApplyScale(4000);});
    await settle();
    await page(id=>{RoomOutlineWorkspace.start(id,$('faceInspectorContent'),'horizontal');closePanels();},surface);
    await settle();
    precondition('ROOM_OUTLINE_PICKING', await read(`RoomOutlineWorkspace.isPicking()`), await snapshot());
    const p = await clientOf(1500,1500), before = await checkpoint();
    const lines = `[...document.querySelectorAll('#faceEditorViewport line')].filter(l=>l.getAttribute('stroke')==='#d78532'&&!l.hasAttribute('stroke-dasharray')).length`;
    await touch('touchStart', [p]);
    await touch('touchMove', [{x:p.x+12,y:p.y}]); await touch('touchMove', [{x:p.x+80,y:p.y+5}]);
    await until('ROOM_OUTLINE_DRAG_DRAWS_DIVIDER', lines+'===1');
    await touch('touchStart', [{x:p.x+80,y:p.y+5},{x:p.x-150,y:p.y-60,id:1}]);
    await until('SECOND_FINGER_CLEARS_DIVIDER', lines+'===0');
    await touch('touchEnd'); await settle();
    check('ROOM_OUTLINE_PICKING_KEPT', await read(`RoomOutlineWorkspace.isPicking() && ${lines}===0`), await snapshot());
    await unchanged(before, 'ROOM_OUTLINE_SECOND_FINGER_NO_COMMIT');
  }
  async function sheetForm(width, height) {
    await fixture(width, height);
    const edge = await facePoint(2000, 0, 'e:0:0'), before = await checkpoint();
    await touch('touchStart', [edge]);
    await until('SHEET_OPENS_FOR_FORM', `!$('feCtxMenu').hidden && $('feCtxMenu').classList.contains('fcm-sheet')`);
    await touch('touchEnd'); await frames();
    const item = await page(()=>{const e=[...document.querySelectorAll('#feCtxMenu [data-fe-act^="op:"]')]
      .find(n=>n.getAttribute('aria-disabled')!=='true'&&n.getClientRects().length);
      if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return {act:e.dataset.feAct,x:b.left+b.width/2,y:b.top+b.height/2};});
    precondition('SHEET_HAS_FORM_ITEM', !!item, item);
    await touch('touchStart', [item]); await touch('touchEnd'); await frames(); await frames();
    const form = await page(()=>{const p=$('feOpPanel'),b=p.getBoundingClientRect();return {menuHidden:$('feCtxMenu').hidden,op:fe.op?.type ?? null,
      panelHidden:p.hidden,inMenu:$('feCtxMenu').contains(p),panel:{left:b.left,top:b.top,right:b.right,bottom:b.bottom},innerWidth,innerHeight};});
    check('SHEET_FORM_ITEM_CLOSES_SHEET', form.menuHidden === true, {item,form});
    check('SHEET_FORM_ITEM_OPENS_EXISTING_PANEL', !!form.op && form.panelHidden === false && !form.inMenu, {item,form});
    check('SHEET_FORM_PANEL_IN_VIEW', form.panel.left >= 0 && form.panel.top >= 0 && form.panel.right <= form.innerWidth+1 && form.panel.bottom <= form.innerHeight+1, form);
    await key('Escape','Escape',27); await settle();
    await unchanged(before, 'SHEET_FORM_NO_COMMIT');
  }
  async function mixedMouse() {
    await fixture();
    const e0 = await facePoint(2000, 0, 'e:0:0'), e1 = await facePoint(4000, 1500, 'e:0:1'), before = await checkpoint();
    await touch('touchStart', [e0]);
    await until('MIXED_TOUCH_RING', `!!document.querySelector('.r11-press-ring')`);
    await mouseDrag([e1]); await frames();
    await pastDeadline();
    check('MOUSE_DOWN_RETIRES_TOUCH_HOLD', await read(`$('feCtxMenu').hidden && __p1164.menus.length===0 && !document.querySelector('.r11-press-ring')`), await snapshot());
    await touch('touchEnd'); await settle();
    check('MOUSE_CLICK_SELECTION_KEPT', same(await read('fe.sel'), {kind:'edge',loop:0,i:1}) && await read('!fe.drag'), await snapshot());
    await unchanged(before, 'MIXED_MOUSE_NO_COMMIT');
  }
  async function pinchUpper() {
    await fixture();
    // Labelled fixture: an existing camera near the upper bound.
    await page(()=>{fe.zoom=7;feSchedulePaint({camera:true,scene:true});}); await frames();
    const pair = await page(()=>{const r=document.getElementById('faceEditorViewport').getBoundingClientRect(),c={x:r.left+r.width/2,y:r.top+r.height/2};
      return {a:{x:c.x-40,y:c.y},b:{x:c.x+40,y:c.y,id:1},c};});
    const before = await checkpoint();
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    await touch('touchMove', [{x:pair.c.x-120,y:pair.c.y},{x:pair.c.x+120,y:pair.c.y,id:1}]); await frames();
    const zoom = await read('fe.zoom');
    check('PINCH_UPPER_BOUND_8', zoom === 8, {zoom});
    await touch('touchEnd'); await settle();
    await unchanged(before, 'PINCH_UPPER_NO_COMMIT');
  }
  async function underlayFixture() {
    await fixture();
    await page(id=>{const c=document.createElement('canvas');c.width=200;c.height=100;c.getContext('2d').fillRect(20,20,160,60);
      feUnderlaySet(id,{src:c.toDataURL('image/png'),imgW:200,imgH:100});},surface);
    await frames();
  }
  async function underlaySecondFinger() {
    await underlayFixture();
    await page(()=>fiShowTab('underlay')); await settle();
    const p = await page(()=>{const img=document.getElementById('feUnderlay'),r=img?.getBoundingClientRect();if(!r)return null;
      for(const [u,v] of [[.3,.6],[.5,.5],[.7,.4]]){const x=r.left+r.width*u,y=r.top+r.height*v,h=document.elementFromPoint(x,y);
        if(h===img)return {x,y};}return null;});
    precondition('UNDERLAY_REACHABLE', !!p, p);
    // Labelled fixture: the project as just saved, so unsaved state left by the cancel is observable.
    await read('ReferenceWorkspace.context().dirty=false;void 0');
    const start = await projectState();
    const original = await read(`({x:oc.underlays[${surface}].x,y:oc.underlays[${surface}].y})`), before = await checkpoint();
    await touch('touchStart', [p]);
    const moved = {x:p.x+40,y:p.y+10};
    await touch('touchMove', [{x:p.x+12,y:p.y}]); await touch('touchMove', [moved]);
    await until('UNDERLAY_DRAG_MOVES_PAGE', `!!fe.ulDrag && oc.underlays[${surface}].x!==${original.x}`);
    const during = await projectState();
    await touch('touchStart', [moved,{x:moved.x-160,y:moved.y-60,id:1}]);
    await until('SECOND_FINGER_RESTORES_UNDERLAY', `!fe.ulDrag && oc.underlays[${surface}].x===${original.x} && oc.underlays[${surface}].y===${original.y}`);
    const cancelled = await projectState(), states = {start,during,cancelled};
    check('UNDERLAY_CANCEL_ADDS_NO_REVISION', cancelled.revision === during.revision, states);
    check('UNDERLAY_CANCEL_RESTORES_DIRTY', cancelled.dirty === start.dirty && cancelled.status === start.status, states);
    check('UNDERLAY_CANCEL_RESTORES_REVIEW_FLAG', cancelled.review === start.review, states);
    check('UNDERLAY_CANCEL_HISTORY_COUNT', cancelled.undo === start.undo && cancelled.redo === start.redo, states);
    await touch('touchEnd'); await settle();
    check('UNDERLAY_STAYS_AT_ORIGINAL', same(await read(`({x:oc.underlays[${surface}].x,y:oc.underlays[${surface}].y})`), original));
    check('UNDERLAY_LIFT_KEEPS_RESTORED_STATE', same(await projectState(), cancelled), {cancelled,lifted:await projectState()});
    await unchanged(before, 'UNDERLAY_SECOND_FINGER_NO_COMMIT');
  }
  async function calibrationSecondFinger() {
    await underlayFixture();
    await page(()=>feUnderlayCalibStart()); await frames();
    const pts = await page(()=>{const img=document.getElementById('feUnderlay'),r=img.getBoundingClientRect();
      return [{x:r.left+r.width*.3,y:r.top+r.height*.5},{x:r.left+r.width*.7,y:r.top+r.height*.5}];});
    await touch('touchStart', [pts.at(0)]); await touch('touchEnd'); await frames();
    await until('TAP_ADDS_FIRST_CALIBRATION_POINT', `fe.ulCalib?.pts.length===1`);
    const calib = await read('fe.ulCalib.pts'), before = await checkpoint();
    const p = pts.at(1);
    await touch('touchStart', [p]);
    await touch('touchMove', [{x:p.x+12,y:p.y}]); await touch('touchMove', [{x:p.x+30,y:p.y}]);
    await until('DRAG_ADDS_SECOND_CALIBRATION_POINT', `fe.ulCalib?.pts.length===2`);
    await touch('touchStart', [{x:p.x+30,y:p.y},{x:p.x-150,y:p.y-60,id:1}]);
    await until('SECOND_FINGER_RESTORES_CALIBRATION', `JSON.stringify(fe.ulCalib?.pts)===${JSON.stringify(JSON.stringify(calib))}`);
    await touch('touchEnd'); await settle();
    check('CALIBRATION_KEEPS_FIRST_POINT', same(await read('fe.ulCalib?.pts'), calib));
    await unchanged(before, 'CALIBRATION_SECOND_FINGER_NO_COMMIT');
  }
  async function pinch() {
    await fixture();
    const pair = await page(()=>{const m=document.getElementById('faceEditorRoot').getScreenCTM();
      const c=new DOMPoint(2000,1500).matrixTransform(m);return {a:{x:c.x-60,y:c.y},b:{x:c.x+60,y:c.y,id:1},mid:{x:c.x,y:c.y}};});
    const before = await checkpoint();
    const start = await page(mid=>{const p=new DOMPoint(mid.x,mid.y).matrixTransform(document.getElementById('faceEditorRoot').getScreenCTM().inverse());
      return {z:fe.zoom,x:fe.panX,y:fe.panY,world:{x:p.x,y:p.y}};},pair.mid);
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    const wide = [{x:pair.mid.x-90,y:pair.a.y},{x:pair.mid.x+90,y:pair.b.y,id:1}];
    await touch('touchMove', wide); await frames(); await frames();
    const zoomed = await read('({z:fe.zoom,x:fe.panX,y:fe.panY})');
    check('PINCH_SCALE_1_5', Math.abs(zoomed.z/start.z-1.5) <= .015, {start,zoomed});
    const screen = await page(w=>{const p=new DOMPoint(w.x,w.y).matrixTransform(document.getElementById('faceEditorRoot').getScreenCTM());return {x:p.x,y:p.y};},start.world);
    check('PINCH_MIDPOINT_ERROR_AT_MOST_1_PX', Math.hypot(screen.x-pair.mid.x,screen.y-pair.mid.y) <= 1, {screen,mid:pair.mid});
    await touch('touchMove', wide.map(p=>({...p,x:p.x+60}))); await frames();
    const panned = await read('({z:fe.zoom,x:fe.panX,y:fe.panY})');
    check('TWO_FINGER_PAN_60_PX', Math.abs(panned.x-zoomed.x-60) <= 1 && Math.abs(panned.y-zoomed.y) <= 1, {zoomed,panned});
    await pastDeadline(); await touch('touchEnd'); await settle();
    check('TRUSTED_TWO_TOUCH_MOVE', await read(`__p1164.touches.some(e=>e.type==='touchmove'&&e.trusted&&e.touches===2)`));
    check('PINCH_NO_SELECTION_OR_DRAFT', await read('!fe.sel && !fe.drag && !fe.work && !canvasMarquee'));
    await closed('PINCH_NEVER_OPENS_MENU');
    await unchanged(before, 'PINCH_NO_COMMIT');
  }
  async function pinchOldZoom() {
    // A 100 m face fits below the 0.02 pinch lower bound through the existing fit.
    await fixture(1400, 900, '0,0 100000,0 100000,80000 0,80000');
    const start = await read('fe.zoom');
    check('OLD_FIT_BELOW_PINCH_LOWER_BOUND', start < .02, {start});
    const pair = await page(()=>{const m=document.getElementById('faceEditorRoot').getScreenCTM();
      const c=new DOMPoint(50000,40000).matrixTransform(m);return {a:{x:c.x-90,y:c.y},b:{x:c.x+90,y:c.y,id:1},mid:{x:c.x,y:c.y}};});
    const before = await checkpoint();
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    await touch('touchMove', [{x:pair.mid.x-60,y:pair.a.y},{x:pair.mid.x+60,y:pair.b.y,id:1}]); await frames();
    const shrunk = await read('fe.zoom');
    check('OLD_ZOOM_SHRINK_NOT_LIFTED', shrunk <= start && Number.isFinite(shrunk), {start,shrunk});
    await touch('touchMove', [{x:pair.mid.x-135,y:pair.a.y},{x:pair.mid.x+135,y:pair.b.y,id:1}]); await frames();
    const grown = await read('fe.zoom');
    check('OLD_ZOOM_GROWS_BY_RATIO', Math.abs(grown/start-1.5) <= .015, {start,grown});
    await touch('touchEnd'); await settle();
    await closed('PINCH_OLD_ZOOM_NO_MENU');
    await unchanged(before, 'PINCH_OLD_ZOOM_NO_COMMIT');
  }
  async function busy() {
    await fixture();
    const edge = await facePoint(2000, 0, 'e:0:0');
    // Labelled BUSY fixture: the existing busy flag, as during a native reply.
    await read('oc.busy=true;void 0');
    try {
      const before = await checkpoint();
      await touch('touchStart', [edge]);
      await pastDeadline();
      await touch('touchEnd'); await frames(); await frames();
      check('BUSY_HOLD_OPENS_NO_MENU', await read(`$('feCtxMenu').hidden && __p1164.menus.length===0`), await snapshot());
      check('BUSY_TAP_SELECTS_NOTHING', await read('!fe.sel && !fe.drag && !fe.work'), await snapshot());
      const written = await writes(before.mark);
      check('BUSY_ZERO_WRITES', written.length === 0, written);
    } finally { await read('oc.busy=false;void 0'); }
  }
  async function staleOwner() {
    await fixture();
    const edge = await facePoint(2000, 0, 'e:0:0');
    await touch('touchStart', [edge]);
    await until('STALE_OWNER_PENDING_RING', `!!document.querySelector('.r11-press-ring')`);
    // Labelled STALE fixture: a real native redeclaration while the contact is down.
    await query('line surface '+surface+' origin 0 0 2500 u +x v +y outline 0,0 4200,0 4200,3000 0,3000');
    await read('feAfterChange()'); await settle();
    const after = await checkpoint();
    await pastDeadline(); await touch('touchEnd'); await settle();
    await closed('STALE_OWNER_NEVER_OPENS_MENU');
    check('STALE_OWNER_NO_TRANSIENT_MENU', await read('__p1164.menus.length===0'));
    await unchanged(after, 'STALE_OWNER_NO_LATE_ACTION');
  }
  // ---- Review round 2 cases: shared room, op form, downloaded state, other pointers, interleaved writes ----
  const underlayState = () => read(`(()=>{const c=ReferenceWorkspace.context(),p=ReferenceWorkspace.active(${surface}),h=ReferenceWorkspace.history;
    return {undo:h.undo.length,redo:h.redo.length,revision:ReferenceWorkspace.getProjectState().revision,dirty:!!c.dirty,
      downloaded:!!c.downloaded,review:!!p?.reviewRequired,x:oc.underlays[${surface}]?.x,y:oc.underlays[${surface}]?.y,
      opacity:oc.underlays[${surface}]?.opacity,zoom:fe.zoom,ulDrag:!!fe.ulDrag,status:ReferenceWorkspace.getProjectInfo().statusText};})()`);
  const underlayPoint = () => page(()=>{const img=document.getElementById('feUnderlay'),r=img?.getBoundingClientRect();if(!r)return null;
    for(const [u,v] of [[.3,.6],[.5,.5],[.7,.4],[.4,.4]]){const x=r.left+r.width*u,y=r.top+r.height*v,h=document.elementFromPoint(x,y);
      if(h===img)return {x,y};}return null;});
  async function sharedRoomFixture() {
    await fixture();
    // Labelled fixture: a source plane and a confirmed shared room bound to this face, built the way P4313 does.
    await page(async id=>{
      const canvas=document.createElement('canvas');canvas.width=200;canvas.height=100;const g=canvas.getContext('2d');
      g.fillStyle='white';g.fillRect(0,0,200,100);g.fillStyle='black';g.fillRect(20,20,160,60);
      const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
      const source=await ReferenceWorkspace.sourceFromFile(new File([blob],'p1164-shared.png',{type:'image/png'}));
      ReferenceWorkspace.context().sources.set(source.meta.id,source);
      const pg={sourceId:source.meta.id,page:1,imgW:200,imgH:100,mmPerPx:20,x:0,y:0,rot:0,
        calibration:{points:[[0,0],[200,0]],distanceMm:4000,inputValue:4000,inputUnit:'mm'}};
      const plane=GeometrySourcePlane.fromPage(pg,'image/png','p1164-plane');
      const associationPin=await GeometryRoomCollection.boundaryPin(await api('boundary '+id));
      const data=GeometrySourcePlane.empty();data.planes.push(plane);data.collections.push({id:'p1164-collection',planeId:plane.id,roomIds:['p1164-room']});
      data.rooms.push({id:'p1164-room',name:'P1164 shared room',boundaryRef:{kind:'boundary',id,associationPin},acceptedBasisRevision:1,reviewState:'confirmed'});
      ReferenceWorkspace.setFeatureAttachment('source-rooms',data,ReferenceWorkspace.getProjectState().contextToken,{recordHistory:true});
      await RoomCollectionWorkspace.prepareSharedPages();
      ReferenceWorkspace.sync?.(); fiShowTab('underlay'); drawFaceEditor(); closePanels(); return true;
    },surface);
    await settle(); await frames();
    const p = await underlayPoint(), shared = await read(`!!RoomCollectionWorkspace.roomForBoundary(${surface})`);
    precondition('SHARED_ROOM_UNDERLAY', shared === true && !!p, {shared,p});
    return p;
  }
  async function sharedRoomUnderlay() {
    const runs = new Map();
    for (const kind of ['second','touch','mouse']) {
      const p = await sharedRoomFixture();
      const before = await checkpoint(), start = await underlayState();
      const path = [p, {x:p.x+12,y:p.y}, {x:p.x+40,y:p.y+10}];
      let mid = null;
      if (kind === 'mouse') await mouseDrag(path);
      else {
        await touch('touchStart', [path.at(0)]);
        for (const q of path.slice(1)) await touch('touchMove', [q]);
        await frames(); await frames();
        mid = {state:await underlayState(), writes:await writes(before.mark)};
        if (kind === 'second') {
          await touch('touchStart', [path.at(-1),{x:p.x-150,y:p.y+120,id:1}]);
          await frames();
        }
        await touch('touchEnd');
      }
      await settle();
      runs.set(kind, {start, mid, end:await underlayState(), writes:await writes(before.mark)});
    }
    const t = runs.get('touch'), m = runs.get('mouse'), s = runs.get('second');
    check('SHARED_TOUCH_NOTHING_BEFORE_LIFT', t.mid.state.undo === t.start.undo && t.mid.writes.length === 0 && t.mid.state.x === t.start.x, t);
    check('SHARED_TOUCH_SAME_FINAL_AS_MOUSE', m.end.x !== m.start.x &&
      Math.abs(t.end.x*t.end.zoom - m.end.x*m.end.zoom) < 1e-6 && Math.abs(t.end.y*t.end.zoom - m.end.y*m.end.zoom) < 1e-6, {touch:t.end,mouse:m.end});
    // R11-TOUCH 8.1: one touch drag is one room-history entry; the mouse keeps one per move.
    check('SHARED_TOUCH_ONE_HISTORY_ENTRY', t.end.undo - t.start.undo === 1 && t.end.redo === 0,
      {touch:t.end.undo - t.start.undo, mouse:m.end.undo - m.start.undo});
    check('SHARED_SECOND_FINGER_ZERO_HISTORY', s.end.undo === s.start.undo && s.end.redo === s.start.redo && s.writes.length === 0 &&
      s.end.x === s.start.x && s.end.y === s.start.y && s.end.revision === s.start.revision && s.end.dirty === s.start.dirty, s);
  }
  async function underlayDownloadedSecondFinger() {
    await underlayFixture();
    await page(()=>fiShowTab('underlay')); await settle();
    const p = await underlayPoint();
    precondition('UNDERLAY_REACHABLE', !!p, p);
    // Labelled fixture: a project whose download was just produced (downloaded, not dirty).
    await read(`(()=>{const c=ReferenceWorkspace.context();c.dirty=false;c.dirtyReason='';c.downloaded=true;ReferenceWorkspace.present?.();})();void 0`);
    await frames();
    const start = await underlayState(), before = await checkpoint();
    precondition('DOWNLOADED_FIXTURE', start.downloaded === true && start.dirty === false && start.review === false, start);
    await touch('touchStart', [p]);
    await touch('touchMove', [{x:p.x+12,y:p.y}]); await touch('touchMove', [{x:p.x+40,y:p.y+10}]);
    await until('DOWNLOADED_DRAG_MOVES_PAGE', `!!fe.ulDrag && oc.underlays[${surface}].x!==${start.x}`);
    const during = await underlayState();
    await touch('touchStart', [{x:p.x+40,y:p.y+10},{x:p.x-160,y:p.y-60,id:1}]);
    await until('DOWNLOADED_SECOND_FINGER_RESTORES_PAGE', `!fe.ulDrag && oc.underlays[${surface}].x===${start.x}`);
    await touch('touchEnd'); await settle();
    const after = await underlayState();
    check('DOWNLOADED_DRAG_CLEARED_IT', during.downloaded === false && during.dirty === true, during);
    check('DOWNLOADED_CANCEL_RESTORES_DOWNLOADED', after.downloaded === true && after.dirty === false && after.status === start.status, {start,after});
    await unchanged(before, 'DOWNLOADED_SECOND_FINGER_NO_COMMIT');
  }
  async function underlayInterleavedWrite() {
    await underlayFixture();
    await page(()=>fiShowTab('underlay')); await settle();
    const p = await underlayPoint();
    precondition('UNDERLAY_REACHABLE', !!p, p);
    // Labelled fixture: the project as just saved.
    await read(`(()=>{const c=ReferenceWorkspace.context();c.dirty=false;c.dirtyReason='';ReferenceWorkspace.present?.();})();void 0`);
    await frames();
    const start = await underlayState(), before = await checkpoint();
    precondition('SAVED_FIXTURE', start.dirty === false && start.review === false && !!(await read(`!!$('ulOpacity')`)), start);
    await touch('touchStart', [p]);
    await touch('touchMove', [{x:p.x+12,y:p.y}]); await touch('touchMove', [{x:p.x+40,y:p.y+10}]);
    await until('INTERLEAVED_DRAG_MOVES_PAGE', `!!fe.ulDrag && oc.underlays[${surface}].x!==${start.x}`);
    // Another write while the finger is down, outside this drag: the existing opacity
    // slider's own input handler (labelled: a scripted input event on the real control).
    await read(`(()=>{const e=$('ulOpacity');e.value=String(+e.value-0.1);e.dispatchEvent(new Event('input',{bubbles:true}));})();void 0`);
    await frames();
    const written = await underlayState();
    // The drag keeps moving after that write; the foreign write must still be noticed.
    await touch('touchMove', [{x:p.x+60,y:p.y+14}]); await frames();
    precondition('INTERLEAVED_WRITE_DURING_DRAG', written.ulDrag === true && written.opacity < start.opacity && written.revision > start.revision, {start,written});
    await touch('touchStart', [{x:p.x+60,y:p.y+14},{x:p.x-160,y:p.y-60,id:1}]);
    await until('INTERLEAVED_SECOND_FINGER_RESTORES_PAGE', `!fe.ulDrag && oc.underlays[${surface}].x===${start.x} && oc.underlays[${surface}].y===${start.y}`);
    await touch('touchEnd'); await settle();
    const after = await underlayState(), states = {start,written,after};
    check('INTERLEAVED_WRITE_KEPT', after.opacity === written.opacity, states);
    check('INTERLEAVED_CANCEL_KEEPS_UNSAVED', after.dirty === true && after.status !== start.status, states);
    // The review flag cannot be attributed once another write happened; keeping it is the safe side.
    check('INTERLEAVED_CANCEL_KEEPS_REVIEW_FLAG', after.review === true, states);
    check('INTERLEAVED_CANCEL_HISTORY_COUNT', after.undo === start.undo && after.redo === start.redo, states);
    await unchanged(before, 'INTERLEAVED_NO_COMMIT');
  }
  async function selectionOpSecondFinger() {
    await fixture(); await timberForm(); await settle();
    const placing = await read('__p1164.requests.length');
    await mouseDrag([await facePoint(2000, 0, 'e:0:0')]);
    await transactionEnded('OP_FIXTURE_TIMBER_PLACED', placing); await settle();
    await page(()=>feSetTool('select')); await settle();
    // Open an existing op form on edge e1 through the long-press sheet (real touch input).
    const e1 = await facePoint(4000, 1500, 'e:0:1');
    await touch('touchStart', [e1]);
    await until('OP_SHEET_OPENS', `!$('feCtxMenu').hidden`);
    await touch('touchEnd'); await frames();
    const item = await page(()=>{const e=[...document.querySelectorAll('#feCtxMenu [data-fe-act^="op:"]')]
      .find(n=>n.getAttribute('aria-disabled')!=='true'&&n.getClientRects().length);
      if(!e)return null;e.scrollIntoView({block:'nearest'});const b=e.getBoundingClientRect();return {act:e.dataset.feAct,x:b.left+b.width/2,y:b.top+b.height/2};});
    precondition('OP_MENU_ITEM', !!item, item);
    await touch('touchStart', [item]); await touch('touchEnd'); await frames(); await frames(); await settle();
    const opBefore = await read(`({sel:fe.sel,op:fe.op&&fe.op.type,ref:(window.__p1164.op=fe.op,true),panel:!$('feOpPanel').hidden,ts:[...fe.timberSelection]})`);
    precondition('OP_FORM_OPEN', !!opBefore.op && opBefore.panel, opBefore);
    const timberHit = await page(()=>document.querySelector('[data-face-hit^="t:"]')?.getAttribute('data-face-hit') ?? null);
    const timberAt = await page(hit=>{const b=document.querySelector(`[data-face-hit="${hit}"]`).getBoundingClientRect();
      const x=b.left+b.width/2,y=b.top+b.height/2,h=document.elementFromPoint(x,y);
      return {x,y,hit:h?.closest?.('[data-face-hit]')?.getAttribute('data-face-hit')};},timberHit);
    precondition('OP_TIMBER_REACHABLE', typeof timberHit === 'string' && timberAt.hit === timberHit, timberAt);
    const before = await checkpoint();
    await touch('touchStart', [timberAt]);
    await touch('touchMove', [{x:timberAt.x,y:timberAt.y+12}]); await touch('touchMove', [{x:timberAt.x,y:timberAt.y+40}]);
    await until('OP_DOWN_SELECTS_TIMBER', `fe.sel?.kind!=='edge' && fe.op===null`);
    await touch('touchStart', [{x:timberAt.x,y:timberAt.y+40},{x:timberAt.x-200,y:timberAt.y+200,id:1}]);
    await frames(); await frames();
    const after = await read(`({sel:fe.sel,op:fe.op&&fe.op.type,sameOp:fe.op===window.__p1164.op,panel:!$('feOpPanel').hidden,ts:[...fe.timberSelection]})`);
    await touch('touchEnd'); await settle();
    check('OP_SECOND_FINGER_RESTORES_SELECTION', same(after.sel, opBefore.sel) && same(after.ts, opBefore.ts), {opBefore,after});
    check('OP_SECOND_FINGER_RESTORES_FORM', after.op === opBefore.op && after.sameOp === true && after.panel === true, {opBefore,after});
    await unchanged(before, 'OP_SECOND_FINGER_NO_COMMIT');
    await read('delete window.__p1164.op;void 0');
  }
  async function roomPicking() {
    await underlayFixture();
    await page(()=>fiShowTab('underlay')); await settle();
    // Labelled fixture: calibrate the page and start the existing horizontal divider picking.
    await page(()=>{feUnderlayCalibStart();feUlCalibAddPoint(20,50);feUlCalibAddPoint(180,50);return feUnderlayApplyScale(4000);});
    await settle();
    await page(id=>{RoomOutlineWorkspace.start(id,$('faceInspectorContent'),'horizontal');closePanels();},surface);
    await settle();
    precondition('ROOM_OUTLINE_PICKING', await read(`RoomOutlineWorkspace.isPicking()`), await snapshot());
  }
  const roomLines = `[...document.querySelectorAll('#faceEditorViewport line')].filter(l=>l.getAttribute('stroke')==='#d78532'&&!l.hasAttribute('stroke-dasharray')).length`;
  const roomDividers = `[...document.querySelectorAll('#faceEditorViewport line')].filter(l=>l.getAttribute('stroke')==='#d78532'&&l.hasAttribute('stroke-dasharray')).length`;
  // A mouse pointer owns divider A (button held); a touch gesture then begins and a second finger joins.
  async function roomOutlineOtherPointer(withSpace) {
    await roomPicking();
    const name = withSpace ? 'ROOM_OTHER_POINTER_PAN' : 'ROOM_OTHER_POINTER_OVERLAP';
    const a = await clientOf(1000,1000), q = await clientOf(2500,2200);
    await send('Input.dispatchMouseEvent', {type:'mouseMoved',x:a.x,y:a.y,button:'none'});
    await send('Input.dispatchMouseEvent', {type:'mousePressed',x:a.x,y:a.y,button:'left',buttons:1,clickCount:1});
    await send('Input.dispatchMouseEvent', {type:'mouseMoved',x:a.x+90,y:a.y+4,button:'left',buttons:1});
    await frames(); await frames();
    const boxA = await read(`({lines:${roomLines},down:RoomOutlineWorkspace.pointer()})`);
    if (withSpace) await send('Input.dispatchKeyEvent', {type:'rawKeyDown',key:' ',code:'Space',windowsVirtualKeyCode:32});
    await frames();
    precondition(name+'_SETUP', boxA.lines === 1 && Array.isArray(boxA.down) && await read('!!fe.spaceDown') === withSpace, boxA);
    const before = await checkpoint();
    await touch('touchStart', [q]);
    await touch('touchMove', [{x:q.x+12,y:q.y}]); await touch('touchMove', [{x:q.x+40,y:q.y+3}]);
    await frames(); await frames();
    const mid = await read(`({lines:${roomLines},down:RoomOutlineWorkspace.pointer(),drag:fe.drag?.kind??null})`);
    check(name+'_TOUCH_DRAG', withSpace ? mid.drag === 'pan' && same(mid.down, boxA.down) : !same(mid.down, boxA.down), {boxA,mid});
    await touch('touchStart', [{x:q.x+40,y:q.y+3},{x:q.x-150,y:q.y-90,id:1}]);
    await frames(); await frames();
    const after = await read(`({lines:${roomLines},down:RoomOutlineWorkspace.pointer(),picking:RoomOutlineWorkspace.isPicking()})`);
    await touch('touchEnd'); await frames();
    if (withSpace) await send('Input.dispatchKeyEvent', {type:'keyUp',key:' ',code:'Space',windowsVirtualKeyCode:32});
    check(name+'_MOUSE_BOX_KEPT', after.picking === true && after.lines === 1 && same(after.down, boxA.down), {boxA,mid,after});
    await send('Input.dispatchMouseEvent', {type:'mouseReleased',x:a.x+90,y:a.y+4,button:'left',buttons:0,clickCount:1});
    await settle();
    // Releasing the mouse adds its own divider and ends picking, as it does without the touch.
    check(name+'_MOUSE_RELEASE_ADDS_DIVIDER', await read(`!RoomOutlineWorkspace.isPicking() && ${roomDividers}===1`), await snapshot());
    await unchanged(before, name+'_NO_COMMIT');
  }
  // faceSkeletonSelect on the replayed DOWN also switches the inspector to its property
  // tab and, at 900px or less, opens the right drawer: both are this gesture's own changes.
  async function skeletonSecondFinger(width, height) {
    const name = 'SKELETON_'+width;
    await fixture(width, height);
    // Labelled fixture: one read-only skeleton member on this face (normally read from a verified derived host).
    await page(id=>{fe.skeleton={status:'ready',host:null,members:[{id:9101,host:9102,fillId:9103,finishId:9104,sourceBoundaryId:id,
      role:'primary',length:2000,A:30,B:40,rect:[1000,1200,3000,1500]}]};fiShowTab('underlay');closePanels();drawFaceEditor();renderFaceInspector();},surface);
    await settle();
    const at = await page(()=>{const n=document.querySelector('[data-face-skeleton-timber="9101"]'),b=n?.getBoundingClientRect();if(!b)return null;
      const x=b.left+b.width/2,y=b.top+b.height/2;return {x,y,hit:document.elementFromPoint(x,y)?.getAttribute?.('data-face-skeleton-timber')??null};});
    precondition(name+'_REACHABLE', at?.hit === '9101', at);
    const ui = () => read(`({sel:fe.sel,tab:fe.fiTab,right:document.body.classList.contains('drawer-right-open'),
      left:document.body.classList.contains('drawer-left-open'),shown:[...document.querySelectorAll('#faceInspectorContent [data-fi-pane]')].filter(p=>!p.hidden).map(p=>p.dataset.fiPane)})`);
    const start = await ui(), before = await checkpoint();
    precondition(name+'_START', start.tab === 'underlay' && start.sel === null && !start.right && !start.left, start);
    await touch('touchStart', [at]);
    await touch('touchMove', [{x:at.x,y:at.y+12}]); await touch('touchMove', [{x:at.x,y:at.y+40}]);
    await until(name+'_DOWN_SELECTS_SKELETON', `fe.sel?.kind==='skeleton' && fe.fiTab==='prop'`);
    const mid = await ui();
    if (width <= 900) check(name+'_DOWN_OPENS_RIGHT_DRAWER', mid.right === true, mid);
    await touch('touchStart', [{x:at.x,y:at.y+40},{x:Math.max(8,at.x-150),y:at.y-60,id:1}]);
    await frames(); await frames();
    const after = await ui();
    await touch('touchEnd'); await settle();
    check(name+'_SECOND_FINGER_RESTORES_SELECTION', after.sel === null, {start,mid,after});
    check(name+'_SECOND_FINGER_RESTORES_TAB', after.tab === start.tab && same(after.shown, start.shown), {start,mid,after});
    check(name+'_SECOND_FINGER_RESTORES_DRAWER', after.right === start.right && after.left === start.left, {start,mid,after});
    await unchanged(before, name+'_NO_COMMIT');
    await page(()=>{fe.skeleton={status:'loading',host:null,members:[]};drawFaceEditor();});
  }
  const actions = new Map(Object.entries({LONG_PRESS_390:()=>longPress(390,844), LONG_PRESS_1400:()=>longPress(1400,900),
    TAP_SELECT:tapSelect, DRAG_VERTEX:dragVertex, DRAG_SECOND_FINGER:dragSecondFinger, DRAFT_SECOND_FINGER:draftSecondFinger,
    DRAFT_CLOSE_DRAG:draftCloseDrag, UNDERLAY_SECOND_FINGER:underlaySecondFinger, CALIBRATION_SECOND_FINGER:calibrationSecondFinger,
    TIMBER:timber, SELECTION_SECOND_FINGER:selectionSecondFinger, ROOM_OUTLINE_SECOND_FINGER:roomOutlineSecondFinger,
    SHEET_FORM_390:()=>sheetForm(390,844), SHEET_FORM_1400:()=>sheetForm(1400,900), MIXED_MOUSE:mixedMouse,
    PINCH:pinch, PINCH_OLD_ZOOM:pinchOldZoom, PINCH_UPPER:pinchUpper, BUSY:busy, STALE_OWNER:staleOwner,
    SHARED_ROOM_UNDERLAY:sharedRoomUnderlay, UNDERLAY_DOWNLOADED_SECOND_FINGER:underlayDownloadedSecondFinger,
    UNDERLAY_INTERLEAVED_WRITE:underlayInterleavedWrite, SELECTION_OP_SECOND_FINGER:selectionOpSecondFinger,
    ROOM_OTHER_POINTER_PAN:()=>roomOutlineOtherPointer(true), ROOM_OTHER_POINTER_OVERLAP:()=>roomOutlineOtherPointer(false),
    SKELETON_SECOND_FINGER_1400:()=>skeletonSecondFinger(1400,900), SKELETON_SECOND_FINGER_390:()=>skeletonSecondFinger(390,844)}));
  try {
    await read('('+installProbe.toString()+')()');
    await send('Emulation.setTouchEmulationEnabled', {enabled:true,maxTouchPoints:2});
    for (const id of CASES) {
      console.log('P1164_CASE '+id);
      await actions.get(id)();
      results.push(id);
    }
    check('NO_NEW_BROWSER_EXCEPTION', exceptionCount() === initialExceptions);
  } finally {
    if (touching) await touch('touchCancel');
    await read(`(()=>{try {window.FaceContextMenu?.hide();oc.busy=false;resetSceneFocus();closeDialogs();closeMenus();closePanels();}
      finally {window.__p1164?.cleanup();}})()`);
    await send('Emulation.setTouchEmulationEnabled', {enabled:false});
    await send('Emulation.setDeviceMetricsOverride', {width:1400,height:900,deviceScaleFactor:1,mobile:false});
    await frames();
  }
  console.log('P1164_RESULT '+JSON.stringify({schema:'geometry-canvas-touch/1',scope:'face-canvas',input:'Input.dispatchTouchEvent',
    completed:results.length===CASES.length,expectedCases:CASES,passed:results}));
};
