/* R11 space plan and three-view touch slice. Real CDP touch
 * (Input.dispatchTouchEvent) into the real native service and the existing
 * space-plan, project three-view (#cv) and space three-view pointer paths.
 * Fixture setup (native lines, enterFocus, tab and view3 switches) and the
 * BUSY / STALE / ZOOM fault injections are labelled; observation never
 * replaces handlers, gesture state, timers or native replies.
 * CDP touch is not physical touch.
 */
'use strict';

const WRITE_COMMAND = /^(?:line |drag |reset$|default$|undo$|redo$|loadfile )/;
const HISTORY_GROUP = /^line history-(?:begin|end|abort)$/;
const CASES = ['PLAN_LONG_PRESS_390', 'PLAN_LONG_PRESS_1400', 'PLAN_TAP_COLUMN', 'PLAN_DRAG_BEAM', 'PLAN_SECOND_FINGER',
  'PLAN_BUSY', 'PLAN_BUSY_DOWN_THEN_IDLE', 'PLAN_STALE_OWNER', 'PLAN_DRAFT_LONG_PRESS', 'PLAN_DRAFT_SECOND_FINGER', 'PLAN_FORM_LONG_PRESS', 'PLAN_FORM_SECOND_FINGER',
  'VIEW_LONG_PRESS_390', 'VIEW_LONG_PRESS_1400', 'VIEW_TAP_SELECT', 'VIEW_NON_VIEW_TOOL', 'VIEW_BUSY', 'VIEW_GUIDE_DRAG',
  'VIEW_GUIDE_SECOND_FINGER', 'VIEW_GUIDE_STALE_OWNER', 'VIEW_FACE_SECOND_FINGER', 'VIEW_PINCH', 'VIEW_PINCH_UPPER_CLAMP', 'VIEW_PINCH_LOWER_CLAMP',
  'PROJ_LONG_PRESS_390', 'PROJ_LONG_PRESS_1400', 'PROJ_BUSY', 'PROJ_BUSY_DOWN_THEN_IDLE', 'PROJ_GUIDE_DRAG', 'PROJ_GUIDE_SECOND_FINGER',
  'PROJ_GUIDE_STALE_OWNER'];

module.exports = async helpers => {
  const {send, eval_, waitForUI, exceptionCount, makeCheck} = helpers;
  console.log('=== P1165. 空間平面圖與三視圖觸控：長按 sheet、雙指與各 owner 取消 ===');
  const check = makeCheck({prefix:'P1165 ', throwOnFail:true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error('P1165 evaluation: '+value.__err);
    return value;
  };
  const page = (fn,...args) => read('('+fn.toString()+')('+args.map(value=>JSON.stringify(value)).join(',')+')');
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const precondition = (name,value,details) => {
    if (value !== true) throw Error('P1165_SETUP '+name+' '+JSON.stringify(details));
  };
  const frames = () => read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  let touching = false, ids = null;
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
    await waitForUI('!oc.busy && window.__p1165.pending===0 && pendingApiResults.size===0 && connection.phase==="ready"', 15000);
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
  const snapshot = () => read(`({focus:oc.focus,view3,tool,busy:oc.busy,phase:connection.phase,
    camera:{x:panX,y:panY,z:zoom},spMoved:$('spacePlanSvg')?.dataset.spMoved,
    preview:$('spacePlanSvg')?.querySelector('.space-plan-preview')?.getAttribute('visibility'),
    spaceMenu:{hidden:$('spaceCtxMenu')?.hidden,sheet:$('spaceCtxMenu')?.classList.contains('fcm-sheet')},
    viewMenu:{hidden:$('viewCtxMenu')?.hidden,sheet:$('viewCtxMenu')?.classList.contains('fcm-sheet')},
    pick:$('v3PickInfo')?.textContent,rings:__p1165.rings,menus:__p1165.menus,touches:__p1165.touches.slice(-6),
    requests:__p1165.requests.slice(-8)})`);
  function installProbe() {
    window.__p1165?.cleanup?.();
    const p = window.__p1165 = {requests:[],pending:0,touches:[],rings:[],menus:[],history:[]};
    const observe = event => p.touches.push({type:event.type,trusted:event.isTrusted,timestamp:event.timeStamp,
      touches:event.touches.length,target:event.target?.id || event.target?.tagName,busy:oc.busy});
    for (const type of ['touchstart','touchmove','touchend','touchcancel']) window.addEventListener(type,observe,true);
    let ringShown = false, menuShown = false;
    const observer = new MutationObserver(() => {
      const ring = document.querySelector('.r11-press-ring');
      const menu = ['spaceCtxMenu','viewCtxMenu'].map(id => document.getElementById(id))
        .find(node => !!node && !node.hidden && node.getClientRects().length > 0);
      const visibleRing = !!ring && ring.getClientRects().length > 0;
      if (visibleRing && !ringShown) p.rings.push({at:performance.now(),hidden:ring.getAttribute('aria-hidden')});
      if (menu && !menuShown) p.menus.push({at:performance.now(),id:menu.id,sheet:menu.classList.contains('fcm-sheet')});
      ringShown = visibleRing; menuShown = !!menu;
    });
    observer.observe(document.body,{subtree:true,childList:true,attributes:true});
    const original = window.fetch;
    const wrapped = async (...args) => {
      let command = null, path = null;
      try {
        const url = new URL(typeof args.at(0) === 'string' ? args.at(0) : args.at(0).url, location.href);
        path = url.pathname;
        if (path === '/api') command = JSON.parse(args.at(1)?.body || '{}').cmd;
      } catch (_) { /* forward unchanged */ }
      if (!path) return original.apply(window,args);
      const row = {path,command}; p.requests.push(row); p.pending++;
      try { return await original.apply(window,args); } finally { p.pending--; }
    };
    window.fetch = wrapped;
    p.clearGesture = () => { p.touches.length = p.rings.length = p.menus.length = 0; };
    p.cleanup = () => {
      observer.disconnect();
      for (const type of ['touchstart','touchmove','touchend','touchcancel']) window.removeEventListener(type,observe,true);
      if (window.fetch === wrapped) window.fetch = original;
      delete window.__p1165;
    };
  }
  async function query(command) {
    const result = await read('apiRequest('+JSON.stringify(command)+')');
    precondition('NATIVE_COMMAND', result?.ok === true && !result.preview, {command,result});
    return result;
  }
  async function checkpoint() {
    const scene = (await query('dump')).text;
    const pin = await page(()=>{const h=ReferenceWorkspace.history,p=window.__p1165;
      p.history.push({frame:h.frame,undo:h.undo.slice(),redo:h.redo.slice(),group:h.group});return p.history.length-1;});
    return {scene,pin,mark:await read('__p1165.requests.length')};
  }
  const writes = async mark => (await read(`__p1165.requests.slice(${mark})`))
    .filter(row=>row.path==='/api' && WRITE_COMMAND.test(row.command || '')).map(row=>row.command);
  async function unchanged(before, name, allowGroup = false) {
    check(name+'_WORLD', (await query('dump')).text === before.scene);
    check(name+'_HISTORY', await page(index=>{const h=ReferenceWorkspace.history,b=window.__p1165.history.at(index);
      const eq=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z.at(i));
      return h.frame===b.frame&&h.group===b.group&&eq(h.undo,b.undo)&&eq(h.redo,b.redo);},before.pin));
    const written = (await writes(before.mark)).filter(command => !allowGroup || !HISTORY_GROUP.test(command));
    check(name+'_ZERO_WRITES', written.length === 0, written);
  }
  async function closed(name) {
    check(name, await read(`$('spaceCtxMenu').hidden && $('viewCtxMenu').hidden && !document.querySelector('.r11-press-ring')`), await snapshot());
  }
  async function pastDeadline() {
    await until('GESTURE_DEADLINE_OBSERVED', `(()=>{const e=__p1165.touches.find(e=>e.type==='touchstart');
      return !!e&&performance.now()>=e.timestamp+520;})()`);
    await frames();
  }
  // Labelled fixture: native lines, then the existing navigation to one host.
  async function fixture(mode, width = 1400, height = 900) {
    if (touching) await touch('touchCancel');
    await page(()=>{window.SpaceContextMenu?.hide();window.ViewContextMenu?.hide();window.FaceContextMenu?.hide();
      window.CanvasContextMenu?.hide();closeDialogs();closeMenus();closePanels();resetSceneFocus();});
    await send('Emulation.setDeviceMetricsOverride', {width,height,deviceScaleFactor:1,mobile:false});
    await frames(); await settle();
    await page(()=>setView3(false)); await settle();
    await query('reset');
    ids = await query('newid 2');
    const [a,b] = ids.surfaces;
    precondition('FRESH_IDS', [a,b,ids.space,ids.column,ids.guide].every(Number.isSafeInteger) && a !== b, ids);
    for (const line of [`surface ${a} origin 0 0 2600 u +x v +y outline 0,0 4000,0 4000,3000 0,3000`,
      `surface ${b} origin 0 0 0 u +y v +x outline 0,0 3000,0 3000,4000 0,4000`,
      `space ${ids.space} boundary ${a} ${b}`,
      `column ${ids.column} in ${ids.space} at 500 500 size 300 400 z 0 2500`,
      `spec p1165g 1500`, `spec p1165h 1800`, `guide ${ids.guide} ${b} v spec:p1165g`]) await query('line '+line);
    await page(async (mode,space)=>{
      await renderObjects({persistPositions:false});
      if (mode === 'view') { await setView3(true); return; }
      await enterFocus('space',space); closePanels();
      const tab = document.querySelector(`[data-ss-tab="${mode === 'plan' ? 'plan' : 'proj'}"]`);
      if (!tab.classList.contains('active')) tab.click();
    },mode,ids.space);
    await settle();
    if (mode === 'plan') {
      await read(`$('spacePlanSvg').scrollIntoView({block:'center'});void 0`); await frames();
      await until('FIXTURE_PLAN_OPEN', `oc.focus?.t==='space' && !document.querySelector('[data-ss-pane="plan"]').hidden &&
        !!document.querySelector('#spacePlanSvg [data-sp-kind="column"]')`);
    } else {
      const scope = mode === 'view' ? `{kind:'project'}` : `{kind:'space',id:${ids.space}}`;
      if (mode === 'proj') { await read(`$('spaceProjSvg').scrollIntoView({block:'center'});void 0`); await frames(); }
      await until('FIXTURE_VIEW_OPEN', `WorkspaceView.activeScope()?.kind===${mode === 'view' ? "'project'" : "'space'"} &&
        !!WorkspaceView.state(${scope}).snapshot?.layout`);
      if (mode === 'view') {
        // Fixture: the existing fit button and a mouse click on an empty frame
        // reset an earlier case's camera and selection.
        await read(`$('v3ZoomFit').click();void 0`); await frames();
        await mouseDrag([await viewPoint('bottom', -200, 3200)]); await settle();
        precondition('VIEW_SELECTION_CLEARED', await read('!selected'), await snapshot());
      }
    }
    await read('__p1165.clearGesture();void 0');
  }
  const planProbe = (x, y) => page((x,y)=>{const svg=document.getElementById('spacePlanSvg'),m=svg.getScreenCTM(),p=new DOMPoint(x,y).matrixTransform(m);
    const node=document.elementFromPoint(p.x,p.y),r=svg.getBoundingClientRect();
    return {x:p.x,y:p.y,inside:p.x>r.left+4&&p.x<r.right-4&&p.y>r.top+4&&p.y<r.bottom-4&&p.y>4&&p.y<innerHeight-4,
      plan:!!node&&svg.contains(node),kind:node?.closest?.('[data-sp-kind]')?.dataset.spKind ?? null};},x,y);
  async function planPoint(x, y, hit = null) {
    const p = await planProbe(x, y);
    precondition('PLAN_POINT_REACHABLE', p.inside && p.plan && p.kind === hit, {x,y,hit,p});
    return p;
  }
  // The first listed room point that is blank plan, not under the floating form.
  async function planFreePoint(candidates) {
    const probes = [];
    for (const [x,y] of candidates) probes.push(await planProbe(x, y));
    const p = probes.find(p => p.inside && p.plan && p.kind === null);
    precondition('PLAN_FREE_POINT_REACHABLE', !!p, {candidates,probes});
    return p;
  }
  async function viewPoint(viewId, x, y, mode = 'view') {
    const p = await page((viewId,x,y,mode,space)=>{
      const state=WorkspaceView.state(mode==='view'?{kind:'project'}:{kind:'space',id:space});
      const frame=state.snapshot?.layout?.views.find(v=>v.viewId===viewId);
      const host=document.getElementById(mode==='view'?'cv':'spaceProjSvg');
      const root=document.getElementById(mode==='view'?'world':'spaceProjSvg'),m=root?.getScreenCTM();
      if(!frame||!m)return null;
      const p=new DOMPoint(x+frame.tx,y+frame.ty).matrixTransform(m),node=document.elementFromPoint(p.x,p.y);
      return {x:p.x,y:p.y,host:!!node&&host.contains(node),inside:p.y>4&&p.y<innerHeight-4&&p.x>4&&p.x<innerWidth-4};
    },viewId,x,y,mode,ids.space);
    precondition('VIEW_POINT_REACHABLE', !!p && p.host && p.inside, {viewId,x,y,mode,p});
    return p;
  }
  const menuModel = (id, attr) => read(`({title:$('${id}').querySelector('.fcm-heading strong')?.textContent,
    items:[...$('${id}').querySelectorAll('[${attr}]')].map(e=>({act:e.getAttribute('${attr}'),
      label:e.querySelector('.fcm-label')?.textContent,disabled:e.getAttribute('aria-disabled')}))})`);
  async function sheetLayout(id, host, name) {
    const layout = await page((id,host)=>{
      const m=document.getElementById(id).getBoundingClientRect(),v=document.querySelector(host).getBoundingClientRect();
      const rows=[...document.querySelectorAll('#'+id+' .fcm-row')].map(e=>e.getBoundingClientRect().height);
      const tiles=[...document.querySelectorAll('#'+id+' .fcm-tile')].map(e=>e.getBoundingClientRect().height);
      return {menu:{left:m.left,right:m.right,bottom:m.bottom},viewport:{left:v.left,right:v.right,bottom:v.bottom},rows,tiles,
        scrollWidth:document.documentElement.scrollWidth,innerWidth,innerHeight};
    },id,host);
    check(name+'_SHEET_SPANS_HOST_AT_BOTTOM', Math.abs(layout.menu.left-Math.max(0,layout.viewport.left)) <= 1 &&
      Math.abs(layout.menu.right-Math.min(layout.innerWidth,layout.viewport.right)) <= 1 &&
      layout.menu.bottom <= Math.min(layout.viewport.bottom,layout.innerHeight)+1, layout);
    check(name+'_SHEET_TOUCH_TARGETS_44_64', layout.rows.length > 0 && layout.rows.every(h=>h>=44) && layout.tiles.every(h=>h>=64), layout);
    check(name+'_NO_HORIZONTAL_PAGE_SCROLL', layout.scrollWidth <= layout.innerWidth, layout);
  }
  async function pressTiming(name, menuId) {
    const timing = await read(`({start:__p1165.touches.find(e=>e.type==='touchstart'),ring:__p1165.rings.at(0),menu:__p1165.menus.at(0)})`);
    check(name+'_TRUSTED_TOUCH_START', timing.start?.trusted === true && timing.start.touches === 1, timing);
    check(name+'_RING_NOT_BEFORE_150_MS', !!timing.ring && timing.ring.at - timing.start.timestamp >= 150 && timing.ring.hidden === 'true', timing);
    check(name+'_SHEET_NOT_BEFORE_500_MS', !!timing.menu && timing.menu.at - timing.start.timestamp >= 500 &&
      timing.menu.sheet === true && timing.menu.id === menuId, timing);
  }

  /* ---------- space plan ---------- */
  async function planLongPress(width, height) {
    await fixture('plan', width, height);
    const column = await planPoint(650, 700, 'column'), before = await checkpoint();
    await touch('touchStart', [column]);
    await until('PLAN_LONG_PRESS_OPENS_SHEET', `!$('spaceCtxMenu').hidden && $('spaceCtxMenu').classList.contains('fcm-sheet')`);
    await pressTiming('PLAN', 'spaceCtxMenu');
    check('PLAN_SHEET_TYPED_COLUMN', await read(`$('spaceCtxMenu').querySelector('.fcm-heading strong')?.textContent==='柱 ${ids.column}'`), await snapshot());
    check('PLAN_SHEET_SEARCH_NOT_AUTOFOCUSED', await read(`document.activeElement!==$('spaceCtxMenu').querySelector('input')`));
    await touch('touchEnd'); await frames();
    check('PLAN_LIFT_KEEPS_SHEET_WITHOUT_CLICK', await read(`!$('spaceCtxMenu').hidden && $('spaceCtxMenu').classList.contains('fcm-sheet') && !document.querySelector('.r11-press-ring')`));
    await sheetLayout('spaceCtxMenu', '.space-workspace-stage', 'PLAN');
    const touchModel = await menuModel('spaceCtxMenu','data-sp-act');
    await unchanged(before, 'PLAN_LONG_PRESS_NO_COMMIT');
    await key('Escape','Escape',27);
    check('PLAN_ESCAPE_CLOSES_SHEET', await read(`$('spaceCtxMenu').hidden`));
    await mouseDrag([column], 'right'); await frames();
    await until('PLAN_MOUSE_RIGHT_CLICK_CARD', `!$('spaceCtxMenu').hidden && !$('spaceCtxMenu').classList.contains('fcm-sheet')`);
    check('PLAN_TOUCH_AND_MOUSE_SAME_MENU_MODEL', same(touchModel, await menuModel('spaceCtxMenu','data-sp-act')),
      {touchModel,mouse:await menuModel('spaceCtxMenu','data-sp-act')});
    await key('Escape','Escape',27);
    if (width >= 1000) {
      const blank = await planPoint(3200, 2400);
      await read('__p1165.clearGesture();void 0');
      await touch('touchStart', [blank]);
      await until('PLAN_BLANK_LONG_PRESS_SHEET', `!$('spaceCtxMenu').hidden && $('spaceCtxMenu').classList.contains('fcm-sheet')`);
      await touch('touchEnd'); await frames();
      const model = await menuModel('spaceCtxMenu','data-sp-act');
      check('PLAN_BLANK_SHEET_HAS_ANCHORED_CREATE', model.title === '空間平面圖' &&
        ['column','beam'].every(act => model.items.some(item => item.act === act && item.disabled === 'false')), model);
      await key('Escape','Escape',27);
    }
    await unchanged(before, 'PLAN_MENUS_NO_COMMIT');
  }
  async function planEquivalence(name, kind, path) {
    const run = async input => {
      await fixture('plan');
      const points = [];
      for (const [x,y,dx] of path) points.push(dx === undefined ? await planPoint(x,y) : {x:points.at(0).x+dx,y:points.at(0).y});
      const before = await checkpoint();
      if (input === 'touch') {
        await touch('touchStart', [points.at(0)]);
        for (const p of points.slice(1)) await touch('touchMove', [p]);
        if (points.length > 1) {
          await pastDeadline();
          check(name+'_MOVE_OVER_8_PX_NEVER_OPENS_MENU', await read(`$('spaceCtxMenu').hidden && __p1165.menus.length===0`));
        }
        await touch('touchEnd');
      } else await mouseDrag(points);
      await settle();
      // The new card's canvas position is saved by the existing deferred render;
      // compare worlds only after that write, for either input.
      await until(name+'_'+input.toUpperCase()+'_POSITION_SAVED',
        `__p1165.requests.slice(${before.mark}).some(r=>r.command?.startsWith('line canvas-pos ${kind} '))`);
      await settle();
      return {scene:(await query('dump')).text, commands:await writes(before.mark), before,
        objects:await query('objects')};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    const added = (kind === 'column' ? mouse.objects.columns : mouse.objects.beams).filter(o => !mouse.before.scene.includes(kind+' '+o.id+' '));
    check(name+'_MOUSE_COMMITS', mouse.scene !== mouse.before.scene && mouse.commands.some(c => c.startsWith('line '+kind+' ')) && added.length === 1, mouse.commands);
    check(name+'_TOUCH_SAME_COMMANDS', same(touched.commands, mouse.commands), {touch:touched.commands,mouse:mouse.commands});
    const lines = text => text.split(/\r?\n/);
    check(name+'_TOUCH_SAME_WORLD', touched.scene === mouse.scene, {mouseOnly:lines(mouse.scene).filter(l => !lines(touched.scene).includes(l)),
      touchOnly:lines(touched.scene).filter(l => !lines(mouse.scene).includes(l))});
  }
  const planTap = () => planEquivalence('PLAN_TAP', 'column', [[2500,1500]]);
  const planDrag = () => planEquivalence('PLAN_DRAG', 'beam', [[1500,2400],[0,0,12],[0,0,40],[0,0,150]]);
  async function planSecondFinger() {
    await fixture('plan');
    const start = await planPoint(1500, 2400), before = await checkpoint();
    const viewBox = await read(`$('spacePlanSvg').getAttribute('viewBox')`);
    await touch('touchStart', [start]);
    const moved = {x:start.x+150,y:start.y};
    await touch('touchMove', [{x:start.x+12,y:start.y}]); await touch('touchMove', [moved]);
    await until('PLAN_BEAM_PREVIEW_EXISTS', `$('spacePlanSvg').dataset.spMoved==='1' &&
      $('spacePlanSvg').querySelector('.space-plan-preview').getAttribute('visibility')==='visible'`);
    await touch('touchStart', [moved, {x:moved.x-120,y:moved.y-90,id:1}]);
    await until('PLAN_SECOND_FINGER_CLEARS_BEAM_PREVIEW', `!$('spacePlanSvg').dataset.spMoved &&
      $('spacePlanSvg').querySelector('.space-plan-preview').getAttribute('visibility')==='hidden'`);
    await touch('touchMove', [{x:moved.x+40,y:moved.y},{x:moved.x-80,y:moved.y-90,id:1}]);
    await touch('touchEnd'); await settle();
    check('PLAN_NO_CAMERA_AFTER_TWO_FINGERS', await read(`$('spacePlanSvg').getAttribute('viewBox')`) === viewBox);
    await closed('PLAN_SECOND_FINGER_NO_MENU');
    await unchanged(before, 'PLAN_SECOND_FINGER_NO_COMMIT');
  }
  // While busy, the right click of these three canvases still opens its menu and
  // the shell guards disable the writing items (R11-TOUCH §8, mouse equivalence).
  // A busy long press is that same right click: same title, same items, same
  // enabled/disabled state, zero writes. Single-finger tools stay blocked.
  async function busyLongPress(name, menuId, attr, p, disabled, enabled) {
    await read('__p1165.clearGesture();void 0');
    await touch('touchStart', [p]);
    await until(name+'_LONG_PRESS_OPENS_SHEET', `!$('${menuId}').hidden && $('${menuId}').classList.contains('fcm-sheet')`);
    await touch('touchEnd'); await frames();
    check(name+'_LIFT_KEEPS_SHEET', await read(`!$('${menuId}').hidden && !document.querySelector('.r11-press-ring')`), await snapshot());
    const touchModel = await menuModel(menuId, attr);
    await key('Escape','Escape',27);
    check(name+'_ESCAPE_CLOSES_SHEET', await read(`$('${menuId}').hidden`), await snapshot());
    await mouseDrag([p], 'right'); await frames();
    await until(name+'_MOUSE_RIGHT_CLICK_CARD', `!$('${menuId}').hidden && !$('${menuId}').classList.contains('fcm-sheet')`);
    const mouseModel = await menuModel(menuId, attr);
    await key('Escape','Escape',27);
    check(name+'_TOUCH_AND_MOUSE_SAME_MENU_MODEL', same(touchModel, mouseModel), {touchModel,mouseModel});
    const state = act => touchModel.items.filter(item => item.act === act).map(item => item.disabled);
    check(name+'_ITEMS_GUARDED_AS_RIGHT_CLICK', disabled.every(act => state(act).length > 0 && state(act).every(value => value === 'true')) &&
      enabled.every(act => state(act).length > 0 && state(act).every(value => value === 'false')), touchModel);
  }
  async function planBusy() {
    await fixture('plan');
    const column = await planPoint(650, 700, 'column'), blank = await planPoint(2500, 1500);
    // Labelled BUSY fixture: the existing busy flag, as during a native reply.
    await read('oc.busy=true;void 0');
    try {
      const before = await checkpoint();
      await busyLongPress('PLAN_BUSY_COLUMN', 'spaceCtxMenu', 'data-sp-act', column, ['size','delete'], ['reuse']);
      await busyLongPress('PLAN_BUSY_BLANK', 'spaceCtxMenu', 'data-sp-act', blank, ['column','beam'], ['reuse','view']);
      await unchanged(before, 'PLAN_BUSY_MENUS_NO_COMMIT');
      await touch('touchStart', [blank]); await touch('touchEnd'); await frames(); await frames();
      const written = await writes(before.mark);
      check('PLAN_BUSY_TAP_ZERO_WRITES', written.length === 0, written);
    } finally { await read('oc.busy=false;void 0'); }
  }
  async function threeViewBusy(mode, name) {
    await fixture(mode);
    const face = await viewPoint('bottom', 1500, 1000, mode);
    // Labelled BUSY fixture: the existing busy flag, as during a native reply.
    await read('oc.busy=true;void 0');
    try {
      const before = await checkpoint();
      await busyLongPress(name+'_BUSY', 'viewCtxMenu', 'data-v3-act', face, ['open'], ['align','hide','props']);
      await unchanged(before, name+'_BUSY_MENUS_NO_COMMIT');
      if (mode === 'view') {
        // The busy single tap stays blocked exactly like the busy mouse click.
        await touch('touchStart', [face]); await touch('touchEnd'); await frames(); await frames();
        check('VIEW_BUSY_TAP_SELECTS_NOTHING', await read('!selected && !dragging'), await snapshot());
        const written = await writes(before.mark);
        check('VIEW_BUSY_TAP_ZERO_WRITES', written.length === 0, written);
      }
    } finally { await read('oc.busy=false;void 0'); }
  }
  // §1: the single-finger replay checks busy at DOWN as well as at replay time.
  // A finger that went down while busy never runs its tool, although busy is
  // over before it moves or lifts. The same paths commit when they start idle
  // (PLAN_TAP_COLUMN and PLAN_DRAG_BEAM, PROJ_GUIDE_DRAG).
  async function busyDownThenIdle(name, path) {
    const before = await checkpoint();
    for (const [leg,points] of [['TAP',path.slice(0,1)],['DRAG',path]]) {
      await read('__p1165.clearGesture();void 0');
      // Labelled BUSY fixture: the existing busy flag, up only until the page has seen the finger go down.
      await read('oc.busy=true;void 0');
      try {
        await touch('touchStart', [points.at(0)]);
        await waitForUI(`__p1165.touches.some(e=>e.type==='touchstart')`, 15000);
      } finally { await read('oc.busy=false;void 0'); }
      for (const p of points.slice(1)) await touch('touchMove', [p]);
      await touch('touchEnd'); await settle(); await pastDeadline();
      const down = await read(`__p1165.touches.at(0)`);
      precondition('DOWN_WHILE_BUSY', down?.type === 'touchstart' && down.busy === true, {name,leg,down});
      await closed(name+'_'+leg+'_NO_MENU');
      check(name+'_'+leg+'_NO_TRANSIENT_MENU', await read('__p1165.menus.length===0'), await snapshot());
      await unchanged(before, name+'_'+leg+'_NO_COMMIT');
    }
  }
  async function planBusyDownThenIdle() {
    await fixture('plan');
    const start = await planPoint(1500, 2400);
    await busyDownThenIdle('PLAN_BUSY_DOWN_THEN_IDLE', [start, ...[12,40,150].map(dx => ({x:start.x+dx,y:start.y}))]);
    check('PLAN_BUSY_DOWN_THEN_IDLE_NO_BEAM_PREVIEW', await read(`!$('spacePlanSvg').dataset.spMoved &&
      $('spacePlanSvg').querySelector('.space-plan-preview').getAttribute('visibility')==='hidden'`), await snapshot());
  }
  async function projBusyDownThenIdle() {
    await fixture('proj');
    const g = await viewPoint('bottom', 2000, 1500, 'proj'), end = await viewPoint('bottom', 2000, 1800, 'proj');
    precondition('GUIDE_DRAG_PAST_8_PX', end.y - g.y > 14, {g,end});
    await busyDownThenIdle('PROJ_BUSY_DOWN_THEN_IDLE', [g, {x:g.x,y:g.y+12}, end]);
    check('PROJ_BUSY_DOWN_THEN_IDLE_NO_GUIDE_DRAG', await read(`!$('spaceProjSvg').projectedGesture() && !oc.busy`), await snapshot());
  }
  async function planStaleOwner() {
    await fixture('plan');
    const column = await planPoint(650, 700, 'column');
    await touch('touchStart', [column]);
    await until('PLAN_STALE_PENDING_RING', `!!document.querySelector('.r11-press-ring')`);
    // Labelled STALE fixture: a real native redeclaration while the contact is down.
    await query(`line column ${ids.column} in ${ids.space} at 500 500 size 320 400 z 0 2500`);
    await read('renderSpaceWorkspace()'); await settle();
    const after = await checkpoint();
    await pastDeadline(); await touch('touchEnd'); await settle();
    await closed('PLAN_STALE_OWNER_NEVER_OPENS_MENU');
    check('PLAN_STALE_OWNER_NO_TRANSIENT_MENU', await read('__p1165.menus.length===0'));
    await unchanged(after, 'PLAN_STALE_OWNER_NO_LATE_ACTION');
  }
  // Labelled fixture: the existing toolbar button starts the column placement.
  async function planStartColumnTool() {
    await read(`$('spacePlaceColumn').click();void 0`); await frames();
    precondition('PLAN_COLUMN_TOOL_PENDING', await read(`SpaceContextMenu.placing && !$('rcDialog').hidden && $('spaceCtxMenu').hidden`), await snapshot());
  }
  const planFormState = () => read(`({x:$('rcX').value,y:$('rcY').value,form:!$('rcDialog').hidden,placing:SpaceContextMenu.placing,
    menuOpen:!$('spaceCtxMenu').hidden,sheet:$('spaceCtxMenu').classList.contains('fcm-sheet'),
    menus:__p1165.menus.length,rings:__p1165.rings.length})`);
  // A pending placement draft is a tool: a held finger still only points it.
  async function planDraftLongPress() {
    const run = async input => {
      await fixture('plan');
      await planStartColumnTool();
      const p = await planPoint(1000, 2400), before = await checkpoint();
      await read('__p1165.clearGesture();void 0');
      if (input === 'touch') { await touch('touchStart', [p]); await pastDeadline(); await touch('touchEnd'); }
      else await mouseDrag([p]);
      await settle();
      const state = await planFormState(), written = await writes(before.mark);
      await key('Escape','Escape',27); await key('Escape','Escape',27);
      return {state,written};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check('PLAN_DRAFT_LONG_PRESS_POINTS_LIKE_CLICK', touched.state.form && !touched.state.menuOpen &&
      touched.state.menus === 0 && touched.state.rings === 0 && touched.state.x !== '' &&
      touched.state.x === mouse.state.x && touched.state.y === mouse.state.y, {mouse,touched});
    check('PLAN_DRAFT_LONG_PRESS_ZERO_WRITES', touched.written.length === 0 && mouse.written.length === 0, {mouse,touched});
  }
  // Labelled fixture: the toolbar column tool, then a mouse click points the
  // position. The draft is gone; only the create form waits for confirmation.
  async function planFormOnly() {
    await fixture('plan');
    await planStartColumnTool();
    await mouseDrag([await planPoint(1000, 2400)]); await settle();
    precondition('PLAN_FORM_ONLY', await read(`SpaceContextMenu.placing && !$('rcDialog').hidden && $('rcX').value!=='' &&
      $('rcHint').textContent.startsWith('位置已指定')`), await snapshot());
  }
  // The plan's own second pointer and pointercancel retire a placement draft
  // together with its form (W04). Under the touch controller the same finger
  // sequence must end the same way: draft and form closed, nothing written.
  async function planDraftSecondFinger() {
    await fixture('plan');
    await planStartColumnTool();
    const a = await planPoint(1000, 2400), b = await planPoint(3200, 2400), before = await checkpoint();
    await read('__p1165.clearGesture();void 0');
    await touch('touchStart', [a]); await touch('touchStart', [a, {x:b.x,y:b.y,id:1}]);
    await until('PLAN_DRAFT_SECOND_FINGER_RETIRES_DRAFT_AND_FORM', `$('rcDialog').hidden && !SpaceContextMenu.placing`);
    await touch('touchEnd'); await settle(); await pastDeadline();
    check('PLAN_DRAFT_SECOND_FINGER_STAYS_RETIRED', await read(`$('rcDialog').hidden && !SpaceContextMenu.placing`), await planFormState());
    await closed('PLAN_DRAFT_SECOND_FINGER_NO_MENU');
    check('PLAN_DRAFT_SECOND_FINGER_NO_TRANSIENT_MENU', await read('__p1165.menus.length===0'));
    await unchanged(before, 'PLAN_DRAFT_SECOND_FINGER_NO_COMMIT');
  }
  // Only the form waits: before this slice a second touch pointer anywhere, or a
  // pointercancel on the plan, closed that form. The controller now consumes
  // both events, so its plan adapter has to retire the form itself.
  async function planFormSecondFinger() {
    await planFormOnly();
    const a = await planPoint(3200, 2400), b = await planFreePoint([[2400,2400],[2000,2700],[3600,2700],[2400,600]]), before = await checkpoint();
    await read('__p1165.clearGesture();void 0');
    await touch('touchStart', [a]); await touch('touchStart', [a, {x:b.x,y:b.y,id:1}]);
    await until('PLAN_FORM_SECOND_FINGER_CLOSES_FORM', `$('rcDialog').hidden && !SpaceContextMenu.placing`);
    await touch('touchEnd'); await settle(); await pastDeadline();
    check('PLAN_FORM_SECOND_FINGER_STAYS_CLOSED', await read(`$('rcDialog').hidden && !SpaceContextMenu.placing`), await planFormState());
    await closed('PLAN_FORM_SECOND_FINGER_NO_MENU');
    check('PLAN_FORM_SECOND_FINGER_NO_TRANSIENT_MENU', await read('__p1165.menus.length===0'));
    await unchanged(before, 'PLAN_FORM_SECOND_FINGER_NO_COMMIT');
    await planFormOnly();
    const c = await planPoint(3200, 2400), again = await checkpoint();
    await read('__p1165.clearGesture();void 0');
    await touch('touchStart', [c]); await frames(); await touch('touchCancel');
    await until('PLAN_FORM_TOUCH_CANCEL_CLOSES_FORM', `$('rcDialog').hidden && !SpaceContextMenu.placing`);
    await settle(); await pastDeadline();
    await closed('PLAN_FORM_TOUCH_CANCEL_NO_MENU');
    check('PLAN_FORM_TOUCH_CANCEL_NO_TRANSIENT_MENU', await read('__p1165.menus.length===0'));
    await unchanged(again, 'PLAN_FORM_TOUCH_CANCEL_NO_COMMIT');
  }
  // Once the position is pointed, the draft is gone and only the form waits for
  // confirmation; the plan is back on its default tool. A long press is then the
  // right click (§3.1): it opens the sheet and never also replays a tap.
  async function planFormLongPress() {
    const run = async input => {
      await planFormOnly();
      const p = await planPoint(3200, 2400), before = await checkpoint();
      await read('__p1165.clearGesture();void 0');
      if (input === 'touch') {
        await touch('touchStart', [p]);
        await until('PLAN_FORM_LONG_PRESS_OPENS_SHEET', `!$('spaceCtxMenu').hidden && $('spaceCtxMenu').classList.contains('fcm-sheet')`);
        await touch('touchEnd');
      } else await mouseDrag([p], 'right');
      await settle();
      const state = await planFormState(), model = await menuModel('spaceCtxMenu','data-sp-act'), written = await writes(before.mark);
      await unchanged(before, 'PLAN_FORM_'+input.toUpperCase()+'_NO_COMMIT');
      await key('Escape','Escape',27); await key('Escape','Escape',27);
      return {state,model,written};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check('PLAN_FORM_LONG_PRESS_LIKE_RIGHT_CLICK', mouse.state.menuOpen && touched.state.menuOpen && touched.state.sheet &&
      touched.state.form === mouse.state.form && touched.state.placing === mouse.state.placing && same(touched.model, mouse.model), {mouse,touched});
    check('PLAN_FORM_LONG_PRESS_NO_TAP_REPLAY', touched.written.length === 0, touched.written);
  }

  /* ---------- project three-view (#cv) ---------- */
  async function viewLongPress(width, height) {
    await fixture('view', width, height);
    const face = await viewPoint('bottom', 1500, 1000), before = await checkpoint();
    await touch('touchStart', [face]);
    await until('VIEW_LONG_PRESS_OPENS_SHEET', `!$('viewCtxMenu').hidden && $('viewCtxMenu').classList.contains('fcm-sheet')`);
    await pressTiming('VIEW', 'viewCtxMenu');
    const b = ids.surfaces.at(1);
    check('VIEW_SHEET_TYPED_NATIVE_ROOT', await read(`$('viewCtxMenu').querySelector('.fcm-heading strong')?.textContent==='面 ${b}'`), await snapshot());
    check('VIEW_SHEET_USES_NATIVE_PICK', (await read(`__p1165.requests.slice(${before.mark})`)).some(row => row.path === '/view/pick'));
    await touch('touchEnd'); await frames();
    check('VIEW_LIFT_KEEPS_SHEET_WITHOUT_CLICK', await read(`!$('viewCtxMenu').hidden && !document.querySelector('.r11-press-ring')`));
    check('VIEW_LONG_PRESS_NOT_A_SELECTION', await read(`!selected`), await snapshot());
    await sheetLayout('viewCtxMenu', '#canvasViewport', 'VIEW');
    const touchModel = await menuModel('viewCtxMenu','data-v3-act');
    await unchanged(before, 'VIEW_LONG_PRESS_NO_COMMIT');
    await key('Escape','Escape',27);
    check('VIEW_ESCAPE_CLOSES_SHEET', await read(`$('viewCtxMenu').hidden`));
    await mouseDrag([face], 'right'); await frames();
    await until('VIEW_MOUSE_RIGHT_CLICK_CARD', `!$('viewCtxMenu').hidden && !$('viewCtxMenu').classList.contains('fcm-sheet')`);
    check('VIEW_TOUCH_AND_MOUSE_SAME_MENU_MODEL', same(touchModel, await menuModel('viewCtxMenu','data-v3-act')),
      {touchModel,mouse:await menuModel('viewCtxMenu','data-v3-act')});
    await key('Escape','Escape',27);
    await unchanged(before, 'VIEW_MENUS_NO_COMMIT');
  }
  async function viewTapSelect() {
    const run = async input => {
      await fixture('view', 390, 844);
      const face = await viewPoint('bottom', 1500, 1000), before = await checkpoint();
      if (input === 'touch') { await touch('touchStart', [face]); await touch('touchEnd'); }
      else await mouseDrag([face]);
      await settle();
      if (input === 'touch') { await pastDeadline(); await closed('VIEW_TAP_NEVER_OPENS_MENU'); }
      await unchanged(before, 'VIEW_TAP_'+input.toUpperCase()+'_NO_COMMIT');
      return read(`({pick:$('v3PickInfo').textContent,picked:document.body.classList.contains('v3-picked'),desc:selected?.desc})`);
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check('VIEW_MOUSE_CLICK_SELECTS_FACE', mouse.picked && mouse.desc === '面 '+ids.surfaces.at(1), mouse);
    check('VIEW_TAP_SAME_SELECTION', same(touched, mouse), {touched,mouse});
  }
  // The drawing tools of #cv keep their own pointer path: the adapter only takes
  // the view tool, so a held finger under the rect tool shows no ring and opens no menu.
  async function viewNonViewTool() {
    await fixture('view');
    const face = await viewPoint('bottom', 1500, 1000);
    // Labelled fixture: the existing toolbar button selects the rect tool.
    await read(`document.querySelector('[data-v3-tool="rect"]').click();void 0`); await frames(); await settle();
    try {
      precondition('VIEW_RECT_TOOL_ACTIVE', await read(`tool==='rect'`), await snapshot());
      const before = await checkpoint();
      await read('__p1165.clearGesture();void 0');
      await touch('touchStart', [face]); await pastDeadline();
      check('VIEW_NON_VIEW_TOOL_HOLD_SHOWS_NO_RING_OR_MENU', await read(`$('viewCtxMenu').hidden && __p1165.menus.length===0 &&
        __p1165.rings.length===0 && !document.querySelector('.r11-press-ring')`), await snapshot());
      await touch('touchEnd'); await settle();
      await closed('VIEW_NON_VIEW_TOOL_NO_MENU_AFTER_LIFT');
      check('VIEW_NON_VIEW_TOOL_KEEPS_TOOL', await read(`tool==='rect'`), await snapshot());
      await unchanged(before, 'VIEW_NON_VIEW_TOOL_NO_COMMIT');
    } finally {
      await key('Escape','Escape',27);
      await read(`document.querySelector('[data-v3-tool="view"]').click();void 0`); await frames();
    }
  }
  async function guideDrag(mode, name) {
    const run = async input => {
      await fixture(mode);
      // The existing drag snaps to a legal reference within 80 mm (spec p1165h).
      const g = await viewPoint('bottom', 2000, 1500, mode), end = await viewPoint('bottom', 2000, 1800, mode), before = await checkpoint();
      precondition('GUIDE_DRAG_PAST_8_PX', end.y - g.y > 14, {g,end});
      const path = [g, {x:g.x,y:g.y+12}, end];
      if (input === 'touch') {
        await touch('touchStart', [path.at(0)]);
        for (const p of path.slice(1)) await touch('touchMove', [p]);
        await pastDeadline();
        check(name+'_DRAG_NEVER_OPENS_MENU', await read(`$('viewCtxMenu').hidden && __p1165.menus.length===0`));
        await touch('touchEnd');
      } else await mouseDrag(path);
      await settle();
      return {scene:(await query('dump')).text, commands:await writes(before.mark), before};
    };
    const mouse = await run('mouse'), touched = await run('touch');
    check(name+'_MOUSE_GUIDE_DRAG_COMMITS', mouse.scene !== mouse.before.scene && mouse.commands.some(c => c.startsWith('drag ')), mouse.commands);
    check(name+'_TOUCH_GUIDE_DRAG_SAME_COMMANDS', same(touched.commands, mouse.commands), {touch:touched.commands,mouse:mouse.commands});
    check(name+'_TOUCH_GUIDE_DRAG_SAME_WORLD', touched.scene === mouse.scene);
  }
  async function guideSecondFinger(mode, name) {
    await fixture(mode);
    const g = await viewPoint('bottom', 2000, 1500, mode), before = await checkpoint();
    const camera = await read(mode === 'view' ? `({x:panX,y:panY,z:zoom})` : `$('spaceProjSvg').getAttribute('viewBox')`);
    await touch('touchStart', [g]);
    const moved = {x:g.x,y:g.y+30};
    await touch('touchMove', [{x:g.x,y:g.y+12}]); await touch('touchMove', [moved]);
    await until(name+'_GUIDE_GROUP_OPEN', `__p1165.requests.slice(${before.mark}).some(r=>r.command==='line history-begin') && oc.busy`);
    await touch('touchStart', [moved, {x:moved.x+140,y:moved.y-60,id:1}]);
    await until(name+'_SECOND_FINGER_ABORTS_GROUP', `__p1165.requests.slice(${before.mark}).some(r=>r.command==='line history-abort') && !oc.busy`);
    await touch('touchMove', [{x:moved.x,y:moved.y+40},{x:moved.x+140,y:moved.y-20,id:1}]);
    await touch('touchEnd'); await settle();
    const written = await writes(before.mark);
    check(name+'_NO_GUIDE_DRAG_COMMAND', !written.some(c => c.startsWith('drag ')) && !written.includes('line history-end'), written);
    if (mode === 'proj') check(name+'_NO_CAMERA', await read(`$('spaceProjSvg').getAttribute('viewBox')`) === camera);
    else check(name+'_FIRST_FINGER_NO_SELECTION', await read('!selected'), await snapshot());
    await closed(name+'_SECOND_FINGER_NO_MENU');
    await unchanged(before, name+'_SECOND_FINGER_NO_COMMIT', true);
  }
  // A begun guide drag stays pinned to the world it started in (§3.1, §8
  // freshness): its own history-begin changes neither revision, so any revision
  // change while the finger drags is foreign and retires the drag uncommitted.
  // The project three-view and the space three-view pin through their own
  // adapters; each is held to it.
  async function guideStaleOwner(mode, name) {
    await fixture(mode);
    const g = await viewPoint('bottom', 2000, 1500, mode), end = await viewPoint('bottom', 2000, 1800, mode), before = await checkpoint();
    const drag = mode === 'view' ? 'dragging' : `$('spaceProjSvg').projectedGesture()`;
    const stamp = () => read(`({revision:ReferenceWorkspace.getProjectState().revision,nativeRevision:ReferenceWorkspace.getEvidenceState().nativeRevision})`);
    const pinned = await stamp();
    await touch('touchStart', [g]);
    await touch('touchMove', [{x:g.x,y:g.y+12}]); await touch('touchMove', [{x:g.x,y:g.y+30}]);
    await until(name+'_STALE_GUIDE_GROUP_OPEN', `__p1165.requests.slice(${before.mark}).some(r=>r.command==='line history-begin') && oc.busy && !!${drag}?.started`);
    check(name+'_OWN_HISTORY_GROUP_KEEPS_REVISIONS', same(await stamp(), pinned), {pinned,now:await stamp()});
    // Labelled STALE fixture: a real native redeclaration while the finger is still dragging.
    const foreign = 'line spec p1165s 2100';
    await query(foreign);
    check(name+'_STALE_FIXTURE_CHANGED_REVISION', !same(await stamp(), pinned), {pinned,now:await stamp()});
    await until(name+'_STALE_OWNER_ABORTS_GUIDE_GROUP', `__p1165.requests.slice(${before.mark}).some(r=>r.command==='line history-abort') && !oc.busy && !${drag}`);
    await touch('touchMove', [end]); await touch('touchEnd'); await settle();
    const written = (await writes(before.mark)).filter(command => command !== foreign);
    check(name+'_STALE_OWNER_NO_GUIDE_DRAG_COMMAND', !written.some(c => c.startsWith('drag ')) && !written.includes('line history-end'), written);
    // The aborted native group also takes back the fixture line issued inside it.
    check(name+'_STALE_OWNER_WORLD_AS_BEFORE_THE_DRAG', (await query('dump')).text === before.scene);
    await closed(name+'_STALE_OWNER_NO_MENU');
  }
  async function viewFaceSecondFinger() {
    await fixture('view');
    const f = await viewPoint('bottom', 1500, 1000), before = await checkpoint();
    const info = await read(`$('v3PickInfo').textContent`);
    await touch('touchStart', [f]);
    const moved = {x:f.x+30,y:f.y};
    await touch('touchMove', [{x:f.x+12,y:f.y}]); await touch('touchMove', [moved]);
    await until('VIEW_FACE_DRAG_DOWN_SELECTS', `selected?.desc==='面 ${ids.surfaces.at(1)}' && oc.busy && !!dragging`);
    await touch('touchStart', [moved, {x:moved.x-120,y:moved.y-60,id:1}]);
    await until('VIEW_SECOND_FINGER_RESTORES_SELECTION', `!selected && !document.body.classList.contains('v3-picked') &&
      $('v3PickInfo').textContent===${JSON.stringify(info)} && !oc.busy && !dragging`);
    await touch('touchEnd'); await settle();
    check('VIEW_SELECTION_STAYS_RESTORED', await read('!selected'), await snapshot());
    await closed('VIEW_FACE_SECOND_FINGER_NO_MENU');
    await unchanged(before, 'VIEW_FACE_SECOND_FINGER_NO_COMMIT');
  }
  async function viewPinch() {
    await fixture('view');
    const pair = await page(()=>{const r=document.getElementById('cv').getBoundingClientRect(),c={x:r.left+r.width/2,y:r.top+r.height/2};
      return {a:{x:c.x-60,y:c.y},b:{x:c.x+60,y:c.y,id:1},mid:c};});
    const before = await checkpoint();
    const start = await page(mid=>{const p=new DOMPoint(mid.x,mid.y).matrixTransform(document.getElementById('world').getScreenCTM().inverse());
      return {z:zoom,x:panX,y:panY,world:{x:p.x,y:p.y}};},pair.mid);
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    const wide = [{x:pair.mid.x-90,y:pair.a.y},{x:pair.mid.x+90,y:pair.b.y,id:1}];
    await touch('touchMove', wide); await frames(); await frames();
    const zoomed = await read('({z:zoom,x:panX,y:panY})');
    check('VIEW_PINCH_SCALE_1_5', Math.abs(zoomed.z/start.z-1.5) <= .015, {start,zoomed});
    const screen = await page(w=>{const p=new DOMPoint(w.x,w.y).matrixTransform(document.getElementById('world').getScreenCTM());return {x:p.x,y:p.y};},start.world);
    check('VIEW_PINCH_MIDPOINT_ERROR_AT_MOST_1_PX', Math.hypot(screen.x-pair.mid.x,screen.y-pair.mid.y) <= 1, {screen,mid:pair.mid});
    await touch('touchMove', wide.map(p=>({...p,x:p.x+60}))); await frames();
    const panned = await read('({z:zoom,x:panX,y:panY})');
    check('VIEW_TWO_FINGER_PAN_60_PX', Math.abs(panned.x-zoomed.x-60) <= 1 && Math.abs(panned.y-zoomed.y) <= 1, {zoomed,panned});
    await pastDeadline(); await touch('touchEnd'); await settle();
    check('VIEW_TRUSTED_TWO_TOUCH_MOVE', await read(`__p1165.touches.some(e=>e.type==='touchmove'&&e.trusted&&e.touches===2)`));
    check('VIEW_PINCH_NO_SELECTION', await read('!selected && !dragging'), await snapshot());
    check('VIEW_PINCH_ZOOM_LABEL', await read(`$('v3ZoomLevel').textContent===Math.round(zoom*100)+'%'`));
    await closed('VIEW_PINCH_NEVER_OPENS_MENU');
    await unchanged(before, 'VIEW_PINCH_NO_COMMIT');
  }
  async function viewPinchUpperClamp() {
    await fixture('view');
    // Labelled ZOOM fixture: the existing camera near its 20x button limit.
    await read('zoom=18;panX=panY=0;applyTransform();void 0');
    const pair = await page(()=>{const r=document.getElementById('cv').getBoundingClientRect(),c={x:r.left+r.width/2,y:r.top+r.height/2};
      return {a:{x:c.x-60,y:c.y},b:{x:c.x+60,y:c.y,id:1},mid:c};});
    const before = await checkpoint();
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    await touch('touchMove', [{x:pair.mid.x-90,y:pair.a.y},{x:pair.mid.x+90,y:pair.b.y,id:1}]); await frames();
    const grown = await read('zoom');
    check('VIEW_PINCH_UPPER_CLAMP_20', grown === 20, {grown});
    await touch('touchMove', [{x:pair.mid.x-30,y:pair.a.y},{x:pair.mid.x+30,y:pair.b.y,id:1}]); await frames();
    const shrunk = await read('zoom');
    check('VIEW_PINCH_SHRINKS_FROM_START', Math.abs(shrunk/18-.5) <= .01 && Number.isFinite(shrunk), {shrunk});
    await touch('touchEnd'); await settle();
    await closed('VIEW_PINCH_CLAMP_NO_MENU');
    await unchanged(before, 'VIEW_PINCH_CLAMP_NO_COMMIT');
  }
  async function viewPinchLowerClamp() {
    await fixture('view');
    const pair = await page(()=>{const r=document.getElementById('cv').getBoundingClientRect(),c={x:r.left+r.width/2,y:r.top+r.height/2};
      return {a:{x:c.x-90,y:c.y},b:{x:c.x+90,y:c.y,id:1},mid:c};});
    const narrow = [{x:pair.mid.x-30,y:pair.a.y},{x:pair.mid.x+30,y:pair.b.y,id:1}];
    const before = await checkpoint();
    // Labelled ZOOM fixture: the existing camera near its 0.05x button limit.
    await read('zoom=0.06;panX=panY=0;applyTransform();void 0');
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    await touch('touchMove', narrow); await frames();
    const shrunk = await read('zoom');
    check('VIEW_PINCH_LOWER_CLAMP_0_05', Math.abs(shrunk-.05) <= 1e-9, {shrunk});
    await touch('touchEnd'); await settle();
    // Labelled ZOOM fixture: an older wheel zoom already below the limit.
    await read('zoom=0.03;panX=panY=0;applyTransform();void 0');
    await touch('touchStart', [pair.a]); await touch('touchStart', [pair.a,pair.b]);
    await touch('touchMove', narrow); await frames();
    const below = await read('zoom');
    check('VIEW_PINCH_BELOW_LIMIT_NOT_PULLED_BACK', Math.abs(below-.03) <= 1e-9, {below});
    await touch('touchEnd'); await settle();
    await closed('VIEW_PINCH_LOWER_CLAMP_NO_MENU');
    await unchanged(before, 'VIEW_PINCH_LOWER_CLAMP_NO_COMMIT');
  }

  /* ---------- space three-view (#spaceProjSvg) ---------- */
  async function projLongPress(width, height) {
    await fixture('proj', width, height);
    const face = await viewPoint('bottom', 1500, 1000, 'proj'), before = await checkpoint();
    await touch('touchStart', [face]);
    await until('PROJ_LONG_PRESS_OPENS_SHEET', `!$('viewCtxMenu').hidden && $('viewCtxMenu').classList.contains('fcm-sheet')`);
    await pressTiming('PROJ', 'viewCtxMenu');
    check('PROJ_SHEET_TYPED_NATIVE_ROOT', await read(`$('viewCtxMenu').querySelector('.fcm-heading strong')?.textContent==='面 ${ids.surfaces.at(1)}'`), await snapshot());
    await touch('touchEnd'); await frames();
    check('PROJ_LIFT_KEEPS_SHEET', await read(`!$('viewCtxMenu').hidden && !document.querySelector('.r11-press-ring')`));
    await sheetLayout('viewCtxMenu', '#spaceProjWrap', 'PROJ');
    await unchanged(before, 'PROJ_LONG_PRESS_NO_COMMIT');
    await key('Escape','Escape',27);
    check('PROJ_ESCAPE_CLOSES_SHEET', await read(`$('viewCtxMenu').hidden`));
  }

  const actions = new Map(Object.entries({PLAN_LONG_PRESS_390:()=>planLongPress(390,844), PLAN_LONG_PRESS_1400:()=>planLongPress(1400,900),
    PLAN_TAP_COLUMN:planTap, PLAN_DRAG_BEAM:planDrag, PLAN_SECOND_FINGER:planSecondFinger, PLAN_BUSY:planBusy,
    PLAN_BUSY_DOWN_THEN_IDLE:planBusyDownThenIdle,
    PLAN_STALE_OWNER:planStaleOwner, PLAN_DRAFT_LONG_PRESS:planDraftLongPress, PLAN_DRAFT_SECOND_FINGER:planDraftSecondFinger,
    PLAN_FORM_LONG_PRESS:planFormLongPress, PLAN_FORM_SECOND_FINGER:planFormSecondFinger,
    VIEW_LONG_PRESS_390:()=>viewLongPress(390,844), VIEW_LONG_PRESS_1400:()=>viewLongPress(1400,900),
    VIEW_TAP_SELECT:viewTapSelect, VIEW_NON_VIEW_TOOL:viewNonViewTool, VIEW_BUSY:()=>threeViewBusy('view','VIEW'),
    VIEW_GUIDE_DRAG:()=>guideDrag('view','VIEW'), VIEW_GUIDE_SECOND_FINGER:()=>guideSecondFinger('view','VIEW'),
    VIEW_GUIDE_STALE_OWNER:()=>guideStaleOwner('view','VIEW'),
    VIEW_FACE_SECOND_FINGER:viewFaceSecondFinger, VIEW_PINCH:viewPinch, VIEW_PINCH_UPPER_CLAMP:viewPinchUpperClamp,
    VIEW_PINCH_LOWER_CLAMP:viewPinchLowerClamp,
    PROJ_LONG_PRESS_390:()=>projLongPress(390,844), PROJ_LONG_PRESS_1400:()=>projLongPress(1400,900),
    PROJ_BUSY:()=>threeViewBusy('proj','PROJ'), PROJ_BUSY_DOWN_THEN_IDLE:projBusyDownThenIdle,
    PROJ_GUIDE_DRAG:()=>guideDrag('proj','PROJ'), PROJ_GUIDE_SECOND_FINGER:()=>guideSecondFinger('proj','PROJ'),
    PROJ_GUIDE_STALE_OWNER:()=>guideStaleOwner('proj','PROJ')}));
  try {
    await read('('+installProbe.toString()+')()');
    await send('Emulation.setTouchEmulationEnabled', {enabled:true,maxTouchPoints:2});
    for (const id of CASES) {
      console.log('P1165_CASE '+id);
      await actions.get(id)();
      results.push(id);
    }
    check('NO_NEW_BROWSER_EXCEPTION', exceptionCount() === initialExceptions);
  } finally {
    if (touching) await touch('touchCancel');
    await read(`(()=>{try {window.SpaceContextMenu?.hide();window.ViewContextMenu?.hide();oc.busy=false;
      zoom=1;panX=panY=0;resetSceneFocus();closeDialogs();closeMenus();closePanels();}
      finally {window.__p1165?.cleanup();}})()`);
    await read('setView3(false)');
    await send('Emulation.setTouchEmulationEnabled', {enabled:false});
    await send('Emulation.setDeviceMetricsOverride', {width:1400,height:900,deviceScaleFactor:1,mobile:false});
    await frames();
  }
  console.log('P1165_RESULT '+JSON.stringify({schema:'geometry-canvas-touch/1',scope:'space-plan-and-three-view',
    input:'Input.dispatchTouchEvent',completed:results.length===CASES.length,expectedCases:CASES,passed:results}));
};
