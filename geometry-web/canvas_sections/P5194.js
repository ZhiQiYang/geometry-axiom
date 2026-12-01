/* U4: the R02 -> R03 seam through actual forms and trusted Chromium input.
 * Only a room, its placement and engineering sources are fixture setup.
 * Finish, staggered fill, host, grid and framing are all committed through UI.
 * Screenshots are emitted to the separate diagnostic wrapper; no golden changes.
 */
'use strict';
const {isDeepStrictEqual: same} = require('node:util');

module.exports = async helpers => {
  const {send, eval_, sleep, click, waitForUI, makeCheck, exceptionCount} = helpers;
  const check = makeCheck({prefix: 'P5194 ', throwOnFail: true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error(value.__err);
    return value;
  };
  const wait = expression => waitForUI(expression, 15000);
  const key = async (name, code, vk, modifiers = 0) => {
    for (const type of ['keyDown', 'keyUp'])
      await send('Input.dispatchKeyEvent', {type, key: name, code, windowsVirtualKeyCode: vk, modifiers});
  };
  const ctl = async selector => {
    await wait('!!document.querySelector(' + JSON.stringify(selector) + ')');
    for (let attempt = 0; attempt < 8; attempt++) {
      const summary = await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});let closed;
        for(let p=e?.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS'&&!p.open)closed=p;
        const s=closed?.querySelector(':scope > summary');if(!s)return null;s.scrollIntoView({block:'center'});
        const r=s.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
      if (!summary) break;
      await click(summary.x, summary.y); await sleep(60);
    }
    await read('document.querySelector(' + JSON.stringify(selector) + ').scrollIntoView({block:"center"});void 0');
    await sleep(60);
    const point = await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e.getBoundingClientRect();
      const x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,ready:r.width>0&&r.height>0&&!e.disabled&&e.contains(document.elementFromPoint(x,y))};})()`);
    if (!point.ready) throw Error('P5194 control unreachable: ' + selector + ' ' + JSON.stringify(point));
    await click(point.x, point.y); await sleep(60);
  };
  const fill = async (selector, value) => {
    await ctl(selector); await key('a', 'KeyA', 65, 2);
    await send('Input.insertText', {text: String(value)}); await sleep(40);
    check('TRUSTED_VALUE ' + selector, await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`));
  };
  const choose = async (selector, value) => {
    const index = await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if (index < 0) throw Error('P5194 missing option ' + selector + ' ' + value);
    await ctl(selector); await key('Home', 'Home', 36);
    for (let i = 0; i < index; i++) await key('ArrowDown', 'ArrowDown', 40);
    await key('Enter', 'Enter', 13); await sleep(60);
    check('TRUSTED_CHOICE ' + selector, await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`));
  };
  const field = (family, name) => '[data-' + family + '-field="' + name + '"]';
  const action = (family, name) => '[data-' + family + '-action="' + name + '"]';
  const phase = (family, name) => `!!document.querySelector('[data-${family}-status="${name}"]')`;
  const status = family => read(`document.querySelector('[data-${family}-status]')?.textContent`);
  const snapshot = () => read(`(async()=>({world:(await apiRequest('dump')).text,
    revision:(await apiRequest('engineering-read')).revision,ids:await apiRequest('newid'),
    panel:(await apiRequest('panel-fill-read')).state,refs:await apiRequest('references')}))()`);
  const chain = scene => scene.split('\n').filter(line => /^(finish-surface|panel-fill|derived-placement|grid) /.test(line));
  const unchanged = (before, after) => before.world === after.world && before.revision === after.revision && same(before.ids, after.ids);
  const history = () => read(`(()=>{const h=ReferenceWorkspace.history;
    window.__u4History={undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame};return true;})()`);
  const historySame = () => read(`(()=>{const h=ReferenceWorkspace.history,b=window.__u4History;
    return h.limit===b.limit&&h.frame===b.frame&&h.undo.length===b.undo.length&&h.redo.length===b.redo.length&&
      h.undo.every((e,i)=>e===b.undo.at(i))&&h.redo.every((e,i)=>e===b.redo.at(i));})()`);
  const historyOne = () => read(`(()=>{const h=ReferenceWorkspace.history,b=window.__u4History,
    retained=b.undo.slice(Math.max(0,b.undo.length+1-b.limit));
    return h.group===null&&h.limit===b.limit&&h.redo.length===0&&h.undo.length===retained.length+1&&
      h.undo.slice(0,-1).every((e,i)=>e===retained.at(i))&&!b.undo.includes(h.undo.at(-1));})()`);
  const lastPreview = () => read(`window.__u4Wire.filter(r=>r.url==='/framing-template/preview').at(-1)`);
  const screenshot = async (width, stage, selector) => {
    await read('document.querySelector(' + JSON.stringify(selector) + ').scrollIntoView({block:"center"});void 0');
    await sleep(80);
    const response = await send('Page.captureScreenshot', {format: 'png'}), data = response.result?.data;
    check('SCREENSHOT_' + stage + ' ' + width, typeof data === 'string' && data.startsWith('iVBORw0KGgo') && data.length > 100);
    console.log('U4_BROWSER_SCREENSHOT ' + JSON.stringify({width, stage, data}));
  };
  const previewPF = async label => {
    const before = await snapshot(); await history();
    await ctl(action('pf', 'preview'));
    await wait(phase('pf', 'confirmable') + '||' + phase('pf', 'invalid'));
    check('R02_CANDIDATE ' + label, await read(phase('pf', 'confirmable')), await status('pf'));
    check('R02_PREVIEW_ZERO_WRITE ' + label, unchanged(before, await snapshot()) && await historySame());
    await ctl(action('pf', 'confirm')); await wait(phase('pf', 'committed'));
    check('R02_ONE_HISTORY ' + label, await historyOne());
    return snapshot();
  };
  console.log('=== P5194. U4 完成面→交丁鋪排→R03明選沿用→確認 ===');
  await read(`(()=>{window.__u4Fetch=window.fetch;window.__u4Wire=[];
    window.fetch=async(...args)=>{const request=new Request(...args),url=new URL(request.url),
      watched=url.pathname==='/framing-template/preview'||url.pathname==='/framing-template/read',
      body=watched?await request.clone().json():null,row={url:url.pathname,body};
      if(watched)window.__u4Wire.push(row);const response=await window.__u4Fetch(...args);
      if(watched)row.reply=await response.clone().json();return response;};return true;})()`);
  try {
    for (const size of [{width: 1400, height: 900}, {width: 390, height: 844}]) {
      const label = String(size.width);
      await send('Emulation.setDeviceMetricsOverride', {...size, deviceScaleFactor: 1, mobile: size.width < 560});
      const fixture = await read(`(async()=>{
        for(const d of document.querySelectorAll('dialog[open]'))d.close();resetSceneFocus();await setView3(false);closePanels();
        const ok=async cmd=>{const r=await apiRequest(cmd);if(!r.ok)throw Error('P5194 fixture '+JSON.stringify(r));return r;};
        await ok('reset');window.__u4Wire=[];const ids=await ok('newid 1'),on=ids.surfaces.at(0);
        await ok('line boundary '+on+' outline 0,0 3740,0 3740,3000 0,3000 kind room_plan');
        await ok('line placement '+on+' on boundary '+on+' origin 0 0 2500 u +x v +y');
        const parameter=(await ok('newid 1')).parameter,revision=(await ok('engineering-read')).revision;
        const reply=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
            {op:'publish-material',value:{id:'u4-board',version:1,name:'U4 已確認板材',kind:'panel',width:915,length:1830,thickness:'6'}},
            {op:'put-parameter',value:{id:parameter,name:'U4 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
          ]})})).json();
        if(!reply.ok||!reply.preview.valid)throw Error('P5194 engineering fixture '+JSON.stringify(reply));
        await ok('engineering-confirm '+reply.preview.token);if(!await renderObjects())throw Error('P5194 fixture render');
        setOcTool('select');return {on,parameter};})()`);
      const empty = await snapshot();
      check('FIXTURE_HAS_NO_R02_CHAIN ' + label, empty.panel.finishSurfaces.length === 0 && empty.panel.panelFills.length === 0 && empty.refs.timbers.length === 0);
      await ctl('.ocard[data-kind="boundary"][data-id="' + fixture.on + '"] .card-enter');
      await wait(`oc.focus?.t==='face'&&oc.focus.id===${fixture.on}`);
      if (await read(`(()=>{const e=document.querySelector('#workspaceToggleRight');return !!e?.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&e.getAttribute('aria-expanded')==='false';})()`))
        await ctl('#workspaceToggleRight');
      await ctl('[data-fi-tab="prop"]');
      await ctl('[data-face-settings="' + fixture.on + '"]');
      await ctl('[data-panel-fill-open="' + fixture.on + '"]');
      await wait(phase('pf', 'editing'));
      check('REAL_R02_ENTRY ' + label, await read(`!!document.querySelector('[data-pf-workspace="${fixture.on}"]')`));
      await fill(field('pf', 'name'), 'U4 交丁完成面');
      for (const entry of [['origin.0', 0], ['origin.1', 0], ['origin.2', 2500]]) await fill(field('pf', entry.at(0)), entry.at(1));
      for (const entry of [['U', '+X'], ['V', '+Y'], ['N', '+Z'], ['side', '1']]) await choose(field('pf', entry.at(0)), entry.at(1));
      await ctl(field('pf', 'fill'));
      await choose(field('pf', 'panel'), '["u4-board",1]'); await choose(field('pf', 'lengthAlong'), 'v');
      await fill(field('pf', 'fillOrigin.0'), 0); await fill(field('pf', 'fillOrigin.1'), 0);
      await choose(field('pf', 'pattern'), 'stagger'); await choose(field('pf', 'threshold'), fixture.parameter + ':1');
      await fill(field('pf', 'gap.value'), 2); await choose(field('pf', 'staggerAxis'), 'v');
      await fill(field('pf', 'stagger.value'), 1);
      await ctl(field('pf', 'host')); await fill(field('pf', 'h.value'), 33);
      const defined = await previewPF('DEFINITIONS ' + label);
      const fillId = defined.panel.panelFills.at(0).definition.id, hostId = defined.panel.derivedPlacements.at(0).id;
      check('R02_STAGGER_FROM_FORM ' + label, same(defined.panel.panelFills.at(0).definition.stagger, {axis: 'v', value: 1}));
      await ctl(field('pf', 'createGrid')); await choose(field('pf', 'gridMainAlong'), 'v');
      const gridded = await previewPF('GRID ' + label), gridId = gridded.panel.fillGrids.at(0).id;
      check('R02_EXACT_FROM_FILL_GRID ' + label, same(gridded.panel.fillGrids.at(0).definition, {id: gridId, fillId, hostId, mainAlong: 'v'}), gridded.panel.fillGrids.at(0));
      await choose('[data-face-product-mode]', 'framing-fixed'); await wait(phase('ft', 'ready'));
      await ctl(action('ft', 'new')); await ctl(action('ft', 'save')); await wait(phase('ft', 'ready'));
      const recipeId = await read(`document.querySelector('[data-ft-field="recipe"]').value`);
      const selected = 'existing:' + fillId + ':' + hostId + ':' + gridId + ':' + fixture.on;
      const selectSource = async () => {
        check('REQUIRES_EXPLICIT_SELECTION ' + label, await read(`document.querySelector('[data-ft-field="on"]').value===''`));
        await choose(field('ft', 'on'), selected);
        await ctl(field('ft', 'materials'));
        check('SOURCE_REFS_LOCKED ' + label, await read(`(()=>{const p=document.querySelector('[data-ft-field="panel"]'),x=document.querySelector('[data-ft-field="threshold"]');
          return p.disabled&&x.disabled&&p.value==='["u4-board",1]'&&x.value===${JSON.stringify(fixture.parameter + ':1')};})()`));
      };
      await selectSource();
      const beforeRefusal = await snapshot(); await history();
      await ctl(action('ft', 'preview')); await wait(phase('ft', 'rejected') + '||' + phase('ft', 'confirmable'));
      const refusal = await lastPreview(), message = await status('ft');
      check('UNSUPPORTED_AMOUNT_NATIVE_REFUSAL ' + label, refusal?.reply?.ok === false && refusal.reply.code === 'STAGGER_MARK_CONFLICT', refusal);
      check('REFUSAL_NATIVE_EDGE_IDENTITY ' + label, refusal.reply.edge?.fillId === fillId && refusal.reply.edge.reason === 'mark-overlap' && same(refusal.reply.edge.positions, [363, 364]), refusal.reply.edge);
      check('ACTIONABLE_BOARD_EDGE ' + label, message.includes('位置：') && message.includes('鋪排 ' + fillId) && message.includes('板片') && /[uv].*mm/.test(message) && message.includes('原因：') && message.includes('修改：') && message.includes('交丁量'), message);
      check('REFUSAL_DISABLED_CONFIRM ' + label, await read(`document.querySelector('[data-ft-action="confirm"]').disabled`));
      check('REFUSAL_ZERO_WRITE ' + label, unchanged(beforeRefusal, await snapshot()) && await historySame());
      check('READABLE_REFUSAL_LINES ' + label, await read(`getComputedStyle(document.querySelector('[data-ft-status]')).whiteSpace==='pre-line'`));
      await screenshot(size.width, 'refusal', '[data-ft-status]');
      await ctl(action('ft', 'cancel')); await wait(phase('ft', 'ready'));
      check('REFUSAL_CANCEL_ZERO_WRITE ' + label, unchanged(beforeRefusal, await snapshot()) && await historySame());
      await choose('[data-face-product-mode]', 'finish'); await wait(phase('pf', 'editing'));
      await fill(field('pf', 'stagger.value'), 916);
      const corrected = await previewPF('CORRECT_OFFSET ' + label);
      check('R02_CORRECTED_SAME_CHAIN ' + label, corrected.panel.panelFills.at(0).definition.id === fillId && corrected.panel.derivedPlacements.at(0).id === hostId && corrected.panel.fillGrids.at(0).id === gridId && same(corrected.panel.panelFills.at(0).definition.stagger, {axis: 'v', value: 916}));
      await choose('[data-face-product-mode]', 'framing-fixed'); await wait(phase('ft', 'ready'));
      await choose(field('ft', 'recipe'), recipeId);
      await selectSource(); await history();
      await ctl(action('ft', 'preview')); await wait(phase('ft', 'confirmable') + '||' + phase('ft', 'rejected'));
      const native = (await lastPreview()).reply;
      check('ACCEPTS_CONFIRMED_STAGGER ' + label, native.ok === true && native.preview?.valid === true && await read(phase('ft', 'confirmable')), native);
      check('STAGGER_SCOPE_NOTICE ' + label, await read(`(()=>{const text=document.querySelector('[data-ft-workspace] > .ft-source-note').textContent;
        return text.includes('交丁')&&text.includes('v2')&&text.includes('板長軸');})()`));
      check('EXACT_SELECTED_CHAIN ' + label, same(native.preview.existing, {fillId, hostId, gridId}));
      const visible = await read(`[...document.querySelectorAll('[data-ft-member-row]')].map(row=>[...row.querySelectorAll('td')].slice(1).map(cell=>cell.textContent))`);
      check('PREVIEW_MATCHES_NATIVE_MEMBERS ' + label, same(visible, native.preview.members.map(m => [m.rect.join(', '), String(m.length), m.A + ' × ' + m.B])), {visible, native: native.preview.members});
      check('PREVIEW_ZERO_WRITE ' + label, unchanged(corrected, await snapshot()) && await historySame());
      await screenshot(size.width, 'candidate', '[data-ft-member-row="0"]');
      await ctl(action('ft', 'cancel')); await wait(phase('ft', 'ready'));
      check('CANCEL_RETAINS_CONFIRMED_STAGGER ' + label, unchanged(corrected, await snapshot()) && await historySame());
      await selectSource(); await ctl(action('ft', 'preview')); await wait(phase('ft', 'confirmable'));
      check('RETRY_EXACT_MEMBERS ' + label, same((await lastPreview()).reply.preview.members, native.preview.members));
      await history(); await ctl(action('ft', 'confirm')); await wait(phase('ft', 'committed'));
      const committed = await snapshot();
      check('CONFIRM_ONE_HISTORY ' + label, await historyOne());
      check('CONFIRM_RETAINS_R02_BYTES ' + label, same(chain(corrected.world), chain(committed.world)));
      check('FORMAL_MEMBERS_ON_EXISTING_HOST ' + label, committed.refs.timbers.length === native.preview.members.length && committed.refs.timbers.every(t => t.geometry.surface === hostId));
      check('WORKSPACE_FITS_VIEWPORT ' + label, await read(`(()=>{const e=document.querySelector('[data-ft-workspace]');return e.getBoundingClientRect().width<=innerWidth&&e.scrollWidth<=e.clientWidth+1;})()`));
      await screenshot(size.width, 'committed', '[data-ft-status]');
      await ctl(action('ft', 'close')); await ctl('#faceUndoButton'); await wait('!oc.busy&&!ReferenceWorkspace.busy');
      check('UNDO_ONLY_FRAMING ' + label, (await snapshot()).world === corrected.world);
      await ctl('#faceRedoButton'); await wait('!oc.busy&&!ReferenceWorkspace.busy');
      check('REDO_EXACT ' + label, (await snapshot()).world === committed.world);
      console.log('U4_BROWSER_CASE ' + JSON.stringify({width: size.width, source: fixture, fillId, hostId, gridId,
        rejectedOffset: 1, acceptedOffset: 916, refusal: refusal.reply, nativeMembers: native.preview.members,
        fullFlowComplete: false, notCovered: ['PDF/R13/D07 handoff', '.gcanvas cold-open', 'other scopes or templates']}));
    }
    check('NO_BROWSER_EXCEPTIONS', exceptionCount() === initialExceptions);
  } finally {
    await read(`(()=>{if(window.__u4Fetch)window.fetch=window.__u4Fetch;delete window.__u4Fetch;delete window.__u4Wire;delete window.__u4History;
      for(const d of document.querySelectorAll('dialog[open]'))d.close();resetSceneFocus();closePanels();return true;})()`);
    await send('Emulation.setDeviceMetricsOverride', {width: 1382, height: 804, deviceScaleFactor: 1, mobile: false});
  }
};
