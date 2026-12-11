/* #519 U3. A native input fixture, then shipping controls and trusted input:
 * 下角材確認 -> source face -> native skeleton -> select/read -> undo/redo
 * -> derived host read-only workspace -> native edge measurement -> source.
 * No product state is assigned after fixture setup. No geometry is inferred
 * from pixels: SVG footprints and displayed lengths must equal native values.
 * This module's candidate count/cost is supplied by Canvas section measurement.
 */
'use strict';
module.exports = async helpers => {
  const {send, eval_, sleep, click, waitForUI, makeCheck, exceptionCount, expectNativeDialog} = helpers;
  console.log('=== P5193. U3 面內骨架與派生承載面唯讀檢視 ===');
  const check = makeCheck({prefix: 'P5193 ', throwOnFail: true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error('U3 evaluation: ' + value.__err);
    return value;
  };
  const wait = expression => waitForUI(expression, 15000);
  const settle = () => read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const idle = () => wait('!oc.busy && !ReferenceWorkspace.busy');
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const field = name => '[data-ft-field=' + JSON.stringify(name) + ']';
  const action = name => '[data-ft-action=' + JSON.stringify(name) + ']';
  const phase = name => '!!document.querySelector(' + JSON.stringify('[data-ft-status="' + name + '"]') + ')';
  const state = () => read(`(async()=>{const c=ReferenceWorkspace.context();return {world:(await apiRequest('dump')).text,
    undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length,
    metadata:{id:c.id,dirty:c.dirty,sources:[...c.sources].map(([id,s])=>[id,s.meta]),
      groups:[...c.groups].map(([id,g])=>[id,{activePageId:g.activePageId,pages:g.pages.map(p=>
        Object.fromEntries(['id','sourceId','page','imgW','imgH','crop','mmPerPx','x','y','rot','opacity','locked','calibration','reviewRequired','records']
          .map(key=>[key,p[key]])))}])}};})()`);
  async function key(name, code, vk, modifiers = 0) {
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', {type, key: name, code, windowsVirtualKeyCode: vk, modifiers});
  }
  async function point(selector) {
    await read('document.querySelector(' + JSON.stringify(selector) + ')?.scrollIntoView({block:"nearest",inline:"nearest"});void 0');
    await settle();
    return read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e?.getBoundingClientRect();
      if(!r)return null;const x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);
      return {x,y,w:r.width,h:r.height,hit:!!h&&e.contains(h),disabled:!!e.disabled,top:h?.id||h?.tagName};})()`);
  }
  async function ctl(selector) {
    await wait('!!document.querySelector(' + JSON.stringify(selector) + ')');
    const drawer = await read(`(()=>{if(innerWidth>900)return null;const e=document.querySelector(${JSON.stringify(selector)}),
      r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
      if(r.width&&r.height&&h&&e.contains(h))return null;
      if(e.closest('.sidebar-right')&&document.body.classList.contains('canvas-composition'))
        return document.body.classList.contains('drawer-left-open')?'.sidebar-left > [data-close-panel="left"]':null;
      const id=e.closest('.sidebar-left')?'toggleLeft':e.closest('.inner-panel')?'workspaceToggleRight':e.closest('.sidebar-right')?'toggleRight':null;
      if(id==='workspaceToggleRight')return document.body.classList.contains('drawer-right-open')?null:'#'+id;
      return id&&document.getElementById(id)?.getAttribute('aria-expanded')!=='true'?'#'+id:null;})()`);
    if (drawer) await ctl(drawer);
    let p;
    for (let attempt = 0; attempt < 16; attempt++) {
      p = await point(selector);
      if (p && p.hit && p.w > 0 && p.h > 0 && !p.disabled) break;
      await sleep(70);
    }
    if (!(p && p.hit && p.w > 0 && p.h > 0 && !p.disabled))
      throw Error('U3 entry control unreachable: ' + selector + ' ' + JSON.stringify(p));
    await click(p.x, p.y); await settle();
  }
  async function fill(selector, value) {
    await ctl(selector); await key('a', 'KeyA', 65, 2);
    await send('Input.insertText', {text: String(value)}); await settle();
  }
  async function choose(selector, value) {
    const text = String(value), index = await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(text)})`);
    if (index < 0) throw Error('U3 missing option: ' + selector + ' ' + text);
    await ctl(selector); await key('Home', 'Home', 36);
    for (let i = 0; i < index; i++) await key('ArrowDown', 'ArrowDown', 40);
    await key('Enter', 'Enter', 13); await settle();
    await wait('document.querySelector(' + JSON.stringify(selector) + ').value===' + JSON.stringify(text));
  }
  async function closeFaceDrawer() {
    if (await read("innerWidth<=900 && document.body.classList.contains('drawer-right-open')"))
      await ctl('#workspaceToggleRight');
    await settle();
  }
  async function enterSource() {
    const row = '.object-row[data-kind="boundary"][data-id="1"]';
    await ctl(row);
    const p = await point(row);
    if (!p?.hit) throw Error('U3 source row covered before double click');
    await send('Input.dispatchMouseEvent', {type: 'mousePressed', x: p.x, y: p.y, button: 'left', clickCount: 2});
    await send('Input.dispatchMouseEvent', {type: 'mouseReleased', x: p.x, y: p.y, button: 'left', clickCount: 2});
    await wait("oc.focus?.t==='face' && oc.edit?.bid===1 && !oc.edit.readonly");
    await idle(); await settle();
  }
  async function fixture() {
    // Setup owns only the native inputs. All tested framing and navigation is UI.
    await read('resetSceneFocus();void 0');
    const dirty = await read('ReferenceWorkspace.context().dirty');
    await ctl('#fileMenuBtn');
    await expectNativeDialog(() => ctl('#btnNewProject'), {
      message: '建立一份空白新專案，切換為新的專案識別及「未命名專案」。' +
        (dirty ? '目前尚未保存的變更不會自動寫入檔案。' : '') + '本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',
      accept: true});
    await idle();
    await read(`(async()=>{
      resetSceneFocus();await setView3(false);
      for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000']){
        const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}
      const revision=(await apiRequest('engineering-read')).revision;
      const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
          {op:'publish-material',value:{id:'u3-board',version:1,name:'U3 面內核對板材',kind:'panel',width:915,length:1830,thickness:'6'}},
          {op:'put-parameter',value:{id:90,name:'U3 承接門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
        ]})})).json();
      if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));
      const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));
      await renderObjects();})()`);
  }
  async function confirmFraming(width) {
    await enterSource();
    await ctl('[data-fi-tab="prop"]'); await ctl('[data-face-settings="1"]'); await ctl('[data-panel-fill-open="1"]');
    await choose('[data-face-product-mode]', 'framing'); await wait(phase('ready'));
    await ctl(action('new')); await fill(field('name'), 'U3 面內骨架 ' + width);
    await choose(field('corner'), 'min-min'); await choose(field('lengthAlong'), 'v');
    await ctl(action('save'));
    await choose(field('on'), '1'); await choose(field('panel'), '["u3-board",1]'); await choose(field('threshold'), '90:1');
    await ctl(field('materials')); await ctl(action('preview')); await wait(phase('confirmable'));
    const before = await state();
    await ctl(action('confirm')); await wait(phase('committed')); await idle();
    const after = await state();
    check('U3_CONFIRM_ONE_HISTORY_' + width, after.undo === before.undo + 1 && after.redo === 0 && after.world !== before.world,
      {before: {undo: before.undo, redo: before.redo}, after: {undo: after.undo, redo: after.redo}});
    await ctl(action('close')); await ctl('#workspaceBackButton'); await wait('!oc.focus');
  }
  async function native() {
    return read(`(async()=>{const sf=await apiRequest('surfaces'),refs=await apiRequest('references');
      if(!sf.ok||!refs.ok)throw Error('U3 native read failed');
      const host=sf.surfaces.find(s=>s.derived&&s.sourceBoundaryId===1);
      return host?{host,ids:refs.timbers.filter(t=>t.geometry?.surface===host.id).map(t=>t.id).sort((a,b)=>a-b)}:null;})()`);
  }
  async function drawn() {
    return read(`({ids:[...document.querySelectorAll('#faceEditorSvg [data-face-skeleton-timber]')].map(e=>+e.dataset.faceSkeletonTimber).sort((a,b)=>a-b),
      rows:[...document.querySelectorAll('#faceEditorSvg [data-face-skeleton-visual]')].map(e=>({id:+e.dataset.faceSkeletonVisual,
        rect:[+e.getAttribute('x'),+e.getAttribute('y'),+e.getAttribute('x')+(+e.getAttribute('width')),+e.getAttribute('y')+(+e.getAttribute('height'))]})).sort((a,b)=>a.id-b.id)})`);
  }
  async function memberPoint(ids) {
    return read(`(()=>{for(const id of ${JSON.stringify(ids)}){
      const e=document.querySelector('#faceEditorSvg [data-face-skeleton-timber="'+id+'"]');if(!e)continue;
      const r=e.getBoundingClientRect();for(const f of [.5,.4,.6,.3,.7,.2,.8]){
        const x=r.width>=r.height?r.left+r.width*f:r.left+r.width/2,
          y=r.width>=r.height?r.top+r.height/2:r.top+r.height*f;
        if(x>0&&y>0&&x<innerWidth&&y<innerHeight&&document.elementFromPoint(x,y)===e)return {id,x,y};
      }}return null;})()`);
  }
  async function inspectLength(want, width, label) {
    await closeFaceDrawer();
    const p = await memberPoint(want.ids);
    check('U3_' + label + '_HIT_REACHABLE_' + width, !!p, {ids: want.ids});
    await click(p.x, p.y); await settle();
    const got = await read(`(()=>{const e=document.querySelector('#faceInspectorContent [data-face-skeleton-length]');
      if(!e)return null;const r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
      return {id:+e.closest('[data-face-skeleton-inspector]')?.dataset.faceSkeletonInspector,
        value:+e.dataset.faceSkeletonLength,text:e.textContent.trim(),readable:r.width>0&&r.height>0&&!!h&&e.contains(h),
        editable:document.querySelectorAll('#faceInspectorContent #tbEditApply,#faceInspectorContent [data-timber-edit-apply]').length,
        selectedTimbers:fe.timberSelection.size};})()`);
    const row = want.host.timbers.find(t => t.id === p.id);
    check('U3_' + label + '_CLICK_NATIVE_LENGTH_' + width,
      !!got && !!row && got.id === p.id && got.value === row.length && got.text === row.length + ' mm' && got.readable,
      {clicked: p.id, native: row?.length, got});
    check('U3_' + label + '_SEPARATE_READONLY_SELECTION_' + width, !!got && got.editable === 0 && got.selectedTimbers === 0, got);
    return p;
  }
  async function sourceChecks(width, expected) {
    await enterSource(); await closeFaceDrawer();
    const rendered = await drawn();
    check('U3_SOURCE_OVERLAY_ALL_' + width, expected.ids.length === 33 && same(rendered.ids, expected.ids),
      {drawn: rendered.ids, native: expected.ids});
    const nativeRows = expected.host.timbers?.map(t => ({id: t.id, rect: t.sourceRect})).sort((a, b) => a.id - b.id);
    check('U3_SOURCE_NATIVE_FOOTPRINT_' + width, !!nativeRows && same(rendered.rows, nativeRows), {rendered: rendered.rows, native: nativeRows});
    const before = await state();
    await inspectLength(expected, width, 'SOURCE');
    await key('Delete', 'Delete', 46); await idle();
    check('U3_SOURCE_PICK_DELETE_ZERO_WRITE_' + width, same(await state(), before));
    if (helpers.capture) await helpers.capture('source-' + width);
    await ctl('#faceUndoButton'); await idle(); await settle();
    const undone = await drawn();
    check('U3_SOURCE_UNDO_REMOVES_OVERLAY_' + width, undone.ids.length === 0 &&
      await read("document.querySelector('#faceInspectorContent [data-face-skeleton-length]')===null"), undone);
    await ctl('#faceRedoButton'); await idle(); await settle();
    check('U3_SOURCE_REDO_RESTORES_EXACT_' + width, same(await state(), before) && same((await drawn()).rows, rendered.rows));
    await inspectLength(expected, width, 'REDO');
    await ctl('#workspaceBackButton'); await wait('!oc.focus');
  }
  async function derivedChecks(width, expected) {
    const row = '.object-row[data-kind="placement"][data-id="' + expected.host.id + '"]';
    await ctl(row);
    check('U3_DERIVED_ENTRY_ENABLED_' + width, await read("!!document.querySelector('#inspEnter') && !document.querySelector('#inspEnter').disabled"));
    const before = await state();
    await ctl('#inspEnter');
    await wait('oc.edit?.readonly===true && oc.edit.derivedHost===' + expected.host.id); await idle();
    const notice = await read(`(()=>{const e=document.querySelector('[data-derived-readonly]'),s=document.querySelector('[data-derived-source]');
      return {readonly:!!e&&e.textContent.includes('唯讀'),source:!!s&&s.textContent.includes('面 1')};})()`);
    check('U3_DERIVED_SOURCE_NOTICE_' + width, notice.readonly && notice.source, notice);
    await closeFaceDrawer();
    const rendered = await drawn(), nativeRows = expected.host.timbers.map(t => ({id: t.id, rect: t.rect})).sort((a, b) => a.id - b.id);
    check('U3_DERIVED_NATIVE_FOOTPRINT_' + width, same(rendered.ids, expected.ids) && same(rendered.rows, nativeRows),
      {rendered: rendered.rows, native: nativeRows});
    await inspectLength(expected, width, 'DERIVED'); await closeFaceDrawer();
    const measured = await read(`(()=>{for(const e of document.querySelectorAll('#faceEditorSvg [data-derived-edge]')){
      const r=e.getBoundingClientRect();for(const f of [.5,.35,.65,.2,.8]){
        const x=r.width>=r.height?r.left+r.width*f:r.left+r.width/2,
          y=r.width>=r.height?r.top+r.height/2:r.top+r.height*f;
        const hit=document.elementFromPoint(x,y);if(x>0&&y>0&&x<innerWidth&&y<innerHeight&&(hit===e||e.contains(hit)))
          return {key:e.dataset.derivedEdge,x,y};}}return null;})()`);
    check('U3_DERIVED_EDGE_MEASUREMENT_REACHABLE_' + width, !!measured);
    await click(measured.x, measured.y); await settle();
    const edge = expected.host.measureEdges.find(e => JSON.stringify(e.key) === measured.key);
    const length = await read(`(()=>{const e=document.querySelector('[data-derived-edge-length]');if(!e)return null;
      const r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
      return {value:+e.dataset.derivedEdgeLength,text:e.textContent.trim(),readable:!!h&&e.contains(h)&&r.width>0&&r.height>0};})()`);
    check('U3_DERIVED_EDGE_NATIVE_LENGTH_' + width, !!edge && !!length && length.value === edge.length &&
      length.text === edge.length + ' mm' && length.readable, {key: measured.key, native: edge?.length, actual: length});
    if (helpers.capture) await helpers.capture('derived-' + width);
    await closeFaceDrawer();
    // Neither toolbar nor shortcuts may turn a read-only host into an editor.
    const forbidden = await read(`['redraw','guide','hole','timber','grid'].filter(tool=>{
      const e=document.querySelector('[data-face-tool="'+tool+'"]');if(!e)return false;const r=e.getBoundingClientRect();
      return !e.disabled&&!e.hidden&&r.width>0&&r.height>0;})`);
    check('U3_DERIVED_NO_EDIT_TOOL_' + width, forbidden.length === 0, forbidden);
    const importing = await read(`[...document.querySelectorAll('[data-project-action="import"]')].some(e=>
      !e.disabled && !e.closest('[hidden]') && getComputedStyle(e).display!=='none')`);
    check('U3_DERIVED_NO_SOURCE_IMPORT_' + width, importing === false);
    for (const name of ['e', 'l', 'r', 't', 'g']) await key(name, 'Key' + name.toUpperCase(), name.toUpperCase().charCodeAt(0));
    await key('Delete', 'Delete', 46); await key('Backspace', 'Backspace', 8); await idle(); await settle();
    check('U3_DERIVED_SHORTCUTS_ZERO_WRITE_' + width, same(await state(), before) &&
      await read("oc.edit?.readonly===true && ['select','pan'].includes(fe.tool) && !fe.op && !fe.drag"));
    await ctl('[data-derived-source]'); await wait("oc.edit?.bid===1 && !oc.edit.readonly"); await idle();
    check('U3_DERIVED_RETURN_SOURCE_' + width, same((await drawn()).ids, expected.ids) && same(await state(), before));
    await ctl('#workspaceBackButton'); await wait('!oc.focus');
    // A host removed by undo must leave the derived workspace safely. Redo is
    // then observed from its source, without retaining stale host selection.
    await ctl(row); await ctl('#inspEnter');
    await wait('oc.edit?.readonly===true && oc.edit.derivedHost===' + expected.host.id); await idle();
    check('U3_DERIVED_UNDO_ENABLED_' + width, await read("!!document.querySelector('#faceUndoButton') && !document.querySelector('#faceUndoButton').disabled"));
    await ctl('#faceUndoButton'); await idle(); await settle();
    const afterUndo = await state(), removed = await native();
    check('U3_DERIVED_UNDO_RETURNS_SOURCE_' + width, removed === null && (await drawn()).ids.length === 0 &&
      afterUndo.undo === before.undo - 1 && afterUndo.redo === before.redo + 1 &&
      await read("oc.focus?.t==='face' && oc.edit?.bid===1 && !oc.edit.readonly && !document.querySelector('[data-derived-readonly]')"));
    await ctl('#faceRedoButton'); await idle(); await settle();
    check('U3_DERIVED_REDO_RESTORES_SOURCE_' + width, same(await state(), before) && same((await drawn()).ids, expected.ids) &&
      await read("oc.focus?.t==='face' && oc.edit?.bid===1 && !oc.edit.readonly"));
    await ctl('#workspaceBackButton'); await wait('!oc.focus');
  }
  for (const width of [1400, 390]) {
    await send('Emulation.setDeviceMetricsOverride', {width, height: width === 390 ? 844 : 1000, deviceScaleFactor: 1, mobile: width === 390});
    await settle();
    const viewport = await read('({width:innerWidth,height:innerHeight})');
    check('U3_VIEWPORT_' + width, viewport.width === width && viewport.height === (width === 390 ? 844 : 1000), viewport);
    await fixture(); await confirmFraming(width);
    const expected = await native();
    if (!expected) throw Error('U3 fixture did not produce a derived host');
    await sourceChecks(width, expected); await derivedChecks(width, expected);
    check('U3_NO_PAGE_OVERFLOW_' + width, await read('document.documentElement.scrollWidth <= innerWidth'));
  }
  check('U3_NO_BROWSER_EXCEPTIONS', exceptionCount() === initialExceptions, {before: initialExceptions, after: exceptionCount()});
};
