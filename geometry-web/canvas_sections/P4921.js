/* Z7/X1 first slice. Existing R02 chain -> actual R03 UI -> native members.
 * Fixture construction uses real native transactions; the tested selection,
 * preview, cancellation, confirmation and undo/redo use trusted CDP input.
 * This module does not claim a PDF/R13/D07/PF-5 end-to-end result.
 * Partial Chromium execution does not stand in for an exact count/cost import.
 */
'use strict';
const {isDeepStrictEqual: same} = require('node:util');
// Existing accepted room INPUT only; no oracle member/result is used to seed.
const ROOM = require('../../geometry-core/framing-template/oracle/oracle-golden.json').rooms['F4走道'].room.outer;

module.exports = async helpers => {
  const {send, eval_, sleep, click, waitForUI, makeCheck, exceptionCount} = helpers;
  const check = makeCheck({prefix: 'P4921 ', throwOnFail: true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error(value.__err);
    return value;
  };
  const key = async (name, code, vk) => {
    for (const type of ['keyDown', 'keyUp']) {
      await send('Input.dispatchKeyEvent', {type, key: name, code, windowsVirtualKeyCode: vk});
    }
  };
  const ctl = async (selector, assertion) => {
    await waitForUI('!!document.querySelector(' + JSON.stringify(selector) + ')');
    await read('document.querySelector(' + JSON.stringify(selector) + ').scrollIntoView({block:"center"});void 0');
    await sleep(80);
    const point = await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e.getBoundingClientRect();
      const x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,ready:r.width>0&&r.height>0&&!e.disabled&&e.contains(document.elementFromPoint(x,y))};})()`);
    if (assertion) check(assertion, point.ready, {selector, ...point});
    if (!point.ready) throw Error('P4921 control unreachable: ' + selector + ' ' + JSON.stringify(point));
    await click(point.x, point.y);
    await sleep(80);
  };
  const choose = async (selector, value) => {
    const index = await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(value)})`);
    if (index < 0) throw Error('P4921 missing option ' + selector + ' ' + value);
    await ctl(selector); await key('Home', 'Home', 36);
    for (let i = 0; i < index; i++) await key('ArrowDown', 'ArrowDown', 40);
    await key('Enter', 'Enter', 13); await sleep(80);
    if (!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(value)}`)) {
      throw Error('P4921 trusted selector did not retain ' + value);
    }
  };
  const snapshot = () => read(`(async()=>({world:(await apiRequest('dump')).text,
    panel:(await apiRequest('panel-fill-read')).state,refs:await apiRequest('references')}))()`);
  const lines = (scene, prefix) => scene.split('\n').filter(line => line.startsWith(prefix));
  const field = name => '[data-ft-field="' + name + '"]';
  const action = name => '[data-ft-action="' + name + '"]';
  const phase = name => `!!document.querySelector('[data-ft-status="${name}"]')`;
  const history = async () => read(`(()=>{const h=ReferenceWorkspace.history;
    window.__x1History={undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame};return true;})()`);
  const historySame = () => read(`(()=>{const h=ReferenceWorkspace.history,b=window.__x1History;
    return h.limit===b.limit&&h.frame===b.frame&&h.undo.length===b.undo.length&&h.redo.length===b.redo.length&&
      h.undo.every((e,i)=>e===b.undo.at(i))&&h.redo.every((e,i)=>e===b.redo.at(i));})()`);
  const historyOne = () => read(`(()=>{const h=ReferenceWorkspace.history,b=window.__x1History,
    retained=b.undo.slice(Math.max(0,b.undo.length+1-b.limit));
    return h.group===null&&h.limit===b.limit&&h.redo.length===0&&h.undo.length===retained.length+1&&
      h.undo.slice(0,-1).every((e,i)=>e===retained.at(i))&&!b.undo.includes(h.undo.at(-1));})()`);
  console.log('=== P4921. R02 明選既有完成面／鋪排／宿主／主格沿用到 R03 ===');

  try {
    for (const size of [{width: 1400, height: 900}, {width: 390, height: 844}]) {
      const label = String(size.width);
      await send('Emulation.setDeviceMetricsOverride', {...size, deviceScaleFactor: 1, mobile: size.width < 560});
      const ids = await read(`(async()=>{
        for(const d of document.querySelectorAll('dialog[open]'))d.close();resetSceneFocus();await setView3(false);closePanels();
        // Start this fixture's card layout from the origin, independent of a preceding section's camera.
        ocHome();
        const ok=async cmd=>{const r=await apiRequest(cmd);if(!r.ok)throw Error('P4921 fixture '+JSON.stringify(r));return r;};
        await ok('reset');const a=await ok('newid 1'),on=a.surfaces.at(0),room=${JSON.stringify(ROOM)};
        await ok('line boundary '+on+' outline '+room.map(p=>p.join(',')).join(' ')+' kind room_plan');
        await ok('line placement '+on+' on boundary '+on+' origin 0 0 2500 u +x v +y');
        const b=await ok('newid 1'),finish=b.finishSurface,fill=b.panelFill,host=b.placement,grid=b.grid,parameter=b.parameter;
        const apply=async(family,operations)=>{
          const revision=(await ok(family+'-read')).revision;
          const pending=await(await fetch('/'+family+'/preview',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({schema:family+'-transaction/1',expectedRevision:revision,operations})})).json();
          if(!pending.ok||!pending.preview.valid)throw Error('P4921 fixture transaction '+JSON.stringify(pending));
          await ok(family+'-confirm '+pending.preview.token);
        };
        await apply('engineering',[{op:'publish-material',value:{id:'x1-board',version:1,name:'X1 明選試驗板',kind:'panel',width:915,length:1830,thickness:'6'}},
          {op:'put-parameter',value:{id:parameter,name:'X1 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]);
        await apply('panel-fill',[{op:'put-finish-surface',value:{id:finish,name:'X1 明選完成面',boundaryId:on,
          frame:{origin:[0,0,2500],U:'+X',V:'+Y',N:'+Z'},structureSide:1,obstacles:[]}},
          {op:'put-panel-fill',value:{id:fill,finishSurfaceId:finish,panel:{id:'x1-board',version:1},
            lengthAlong:'v',origin:[Math.min(...room.map(p=>p.at(0))),Math.min(...room.map(p=>p.at(1)))],gap:2,pattern:'straight',threshold:{parameterId:parameter,fieldId:1}}},
          {op:'put-derived-placement',value:{id:host,fillId:fill,h:33}}]);
        await ok('line grid '+grid+' on '+host+' from-fill '+fill+' main-along v');
        if(!await renderObjects())throw Error('P4921 fixture not rendered');setOcTool('select');
        return {on,finish,fill,host,grid,parameter};})()`);
      const before = await snapshot();
      check('FIXTURE_EXISTING_CHAIN ' + label, before.refs.timbers.length === 0 &&
        lines(before.world, 'finish-surface ').length === 1 && lines(before.world, 'panel-fill ').length === 1 &&
        lines(before.world, 'derived-placement ').length === 1, ids);
      await ctl('.ocard[data-kind="boundary"][data-id="' + ids.on + '"] .card-enter');
      await waitForUI(`oc.focus?.t==='face'&&oc.focus.id===${ids.on}`);
      // Desktop exposes the inspector directly; only the visible drawer toggle needs a click.
      if (await read(`(()=>{const toggle=document.querySelector('#workspaceToggleRight');
        return !!toggle?.getClientRects().length&&getComputedStyle(toggle).visibility==='visible'&&
          toggle.getAttribute('aria-expanded')==='false';})()`)) {
        await ctl('#workspaceToggleRight', 'INSPECTOR_TOGGLE_REACHABLE ' + label);
      }
      await ctl('[data-fi-tab="prop"]', 'INSPECTOR_PROPERTIES_REACHABLE ' + label);
      await ctl('[data-face-settings="' + ids.on + '"]');
      await ctl('[data-panel-fill-open="' + ids.on + '"]');
      await waitForUI(`!!document.querySelector('[data-face-product-mode]:not(:disabled)')`);
      await choose('[data-face-product-mode]', 'framing');
      await waitForUI(phase('ready'));
      // The shipping workspace requires a saved recipe before generation.
      // Create/save it through UI so a previous module's recipe cannot supply
      // hidden defaults or accidentally make this test pass.
      await ctl(action('new')); await ctl(action('save'));
      await waitForUI(phase('ready'));
      check('RECIPE_SAVED_WITHOUT_GEOMETRY ' + label, (await snapshot()).world === before.world);
      const selected = 'existing:' + ids.fill + ':' + ids.host + ':' + ids.grid + ':' + ids.on;
      check('EXISTING_OPTION ' + label, await read(`[...document.querySelector('[data-ft-field="on"]').options].some(o=>o.value===${JSON.stringify(selected)})`), ids);
      check('NOT_AUTO_SELECTED ' + label, await read(`document.querySelector('[data-ft-field="on"]').value===''`));
      const selectInputs = async () => {
        await choose(field('on'), selected);
        if (!await read(`document.querySelector('[data-ft-field="materials"]').checked`)) await ctl(field('materials'));
      };
      await selectInputs();
      check('EXISTING_SOURCES_BOUND ' + label, await read(`(()=>{const p=document.querySelector('[data-ft-field="panel"]'),
        x=document.querySelector('[data-ft-field="threshold"]');return p.disabled&&x.disabled&&
        p.value==='["x1-board",1]'&&x.value===${JSON.stringify(String(ids.parameter) + ':1')};})()`));
      await history();
      await ctl(action('preview')); await waitForUI(phase('confirmable'));
      check('PREVIEW_REACHABLE ' + label, await read(`document.querySelectorAll('[data-ft-member-row]').length>0&&!document.querySelector('[data-ft-action="confirm"]').disabled`));
      check('PREVIEW_ZERO_WRITE ' + label, (await snapshot()).world === before.world && await historySame());
      await ctl(action('cancel')); await waitForUI(phase('ready'));
      check('CANCEL_ZERO_WRITE ' + label, (await snapshot()).world === before.world && await historySame());
      await selectInputs();
      await ctl(action('preview')); await waitForUI(phase('confirmable'));
      await history();
      await ctl(action('confirm')); await waitForUI(phase('committed'));
      const committed = await snapshot();
      check('COMMIT_ONE_HISTORY ' + label, committed.world !== before.world && await historyOne());
      for (const prefix of ['finish-surface ', 'panel-fill ', 'derived-placement ', 'grid ']) {
        check('RETAIN_CHAIN_' + prefix.trim() + ' ' + label,
          same(lines(before.world, prefix), lines(committed.world, prefix)),
          {before: lines(before.world, prefix), after: lines(committed.world, prefix)});
      }
      check('TIMBERS_USE_SELECTED_HOST ' + label, committed.refs.timbers.length > 0 &&
        committed.refs.timbers.every(row => row.geometry.surface === ids.host));
      check('EXACT_SOURCE_REFS ' + label, committed.panel.panelFills.some(row =>
        row.definition.id === ids.fill && same(row.definition.panel, {id: 'x1-board', version: 1}) &&
        same(row.definition.threshold, {parameterId: ids.parameter, fieldId: 1})));
      check('NARROW_WORKSPACE ' + label, await read(`(()=>{const e=document.querySelector('[data-ft-workspace]');
        return e.getBoundingClientRect().width<=innerWidth&&e.scrollWidth<=e.clientWidth+1;})()`));
      await ctl(action('close'));
      await ctl('#faceUndoButton'); await waitForUI('!oc.busy&&!ReferenceWorkspace.busy');
      check('ONE_UNDO ' + label, (await snapshot()).world === before.world);
      await ctl('#faceRedoButton'); await waitForUI('!oc.busy&&!ReferenceWorkspace.busy');
      check('ONE_REDO ' + label, (await snapshot()).world === committed.world);
      console.log('P4921_LOCAL_SEAM ' + JSON.stringify({width: size.width, ids,
        memberCount: committed.refs.timbers.length, fullFlowComplete: false,
        notCovered: ['PDF import', 'R13 height/RC', 'D07 saved model adoption', 'PF-5', '.gcanvas cold open']}));
    }
    check('NO_BROWSER_EXCEPTIONS', exceptionCount() === initialExceptions);
  } finally {
    await read(`(()=>{delete window.__x1History;for(const d of document.querySelectorAll('dialog[open]'))d.close();
      resetSceneFocus();closePanels();return true;})()`);
    await send('Emulation.setDeviceMetricsOverride', {width: 1382, height: 804, deviceScaleFactor: 1, mobile: false});
  }
};
