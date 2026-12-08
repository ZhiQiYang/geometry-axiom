/* Issue #550: real App duplicate-id inventory. Product sources are unmodified.
 * Native commands construct isolated fixtures only. The inspected operations
 * use Playwright clicks, fills and native selects; DOM evaluation is read-only.
 * Run with run_dom_id_audit.py; artifacts must be outside the repository.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const inspectorCharacterization = require('./inspector_scoped_characterization.cjs');
const URL = process.env.GEOMETRY_TEST_URL;
const OUT = process.env.GEOMETRY_DOM_AUDIT_OUT;
if (!URL || !OUT) throw Error('Private service URL and artifact directory required');
fs.mkdirSync(OUT, { recursive: true });
const report = { schema: 'geometry-dom-id-workspaces/1', url: URL, states: [], cases: [], exceptions: [] };
const sourceBytes=fs.readFileSync(__filename);
fs.writeFileSync(path.join(OUT,'dom_id_workspaces_audit.source.cjs'),sourceBytes);
report.sourceSha256=require('node:crypto').createHash('sha256').update(sourceBytes).digest('hex');
const only = process.env.GEOMETRY_DOM_AUDIT_ONLY?.split(',');
const viewports = inspectorCharacterization.viewports();
const browserPath = process.env.GEOMETRY_CHROMIUM || process.env.CHROMIUM_EXECUTABLE || '/usr/bin/chromium';

async function inventory(page, family, state) {
  const record = await page.evaluate(({ family, state }) => {
    const topDialog = [...document.querySelectorAll('dialog[open]')].at(-1);
    const inspectorSelector = '#inspectorContent,#faceInspectorContent,.ig-inspector,.ew-editor,#asmEditor,[data-pf-workspace],[data-ft-workspace],#cuttingDialog';
    const location = e => {
      const a = [];
      for (let p = e; p && a.length < 7; p = p.parentElement) {
        const n = [...(p.parentElement?.children || [])].indexOf(p) + 1;
        a.unshift(p.tagName.toLowerCase() + (p.id ? '#' + p.id : ':nth-child(' + n + ')'));
      }
      return a.join(' > ');
    };
    const info = e => {
      const r = e.getBoundingClientRect(), style = getComputedStyle(e);
      const rendered = !!e.getClientRects().length && r.width > 0 && r.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
      const inert = !!e.closest('[inert]') || !!(topDialog && !topDialog.contains(e));
      const pane = e.closest(inspectorSelector) || e.closest('dialog,.workspace,.panel');
      return { path: location(e), tag: e.tagName, type: e.getAttribute('type'), value: 'value' in e ? e.value : null,
        checked: 'checked' in e ? e.checked : null, disabled: e.matches(':disabled'), readOnly: !!e.readOnly,
        rendered, visible: rendered && !inert, enabled: !e.matches(':disabled') && !inert,
        operable: rendered && !inert && !e.matches(':disabled') && e.matches('input,select,textarea,button,a[href],[tabindex]'),
        inViewport: rendered && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth,
        inert, pane: pane ? (pane.id || pane.getAttribute('data-pf-workspace') || pane.getAttribute('data-ft-workspace') || pane.className) : '',
        inspector: !!e.closest(inspectorSelector), labels: [...(e.labels || [])].map(x => x.textContent.trim()),
        rect: { x:r.x, y:r.y, width:r.width, height:r.height }, globalIdTarget: document.getElementById(e.id) === e };
    };
    const ids = new Map();
    for (const e of document.querySelectorAll('[id]')) { if (!ids.has(e.id)) ids.set(e.id, []); ids.get(e.id).push(e); }
    const allDuplicates = [...ids].filter(([, es]) => es.length > 1).map(([id, es]) => ({ id, count:es.length, elements:es.map(info) }));
    return { family, state, viewport:{width:innerWidth,height:innerHeight}, title:document.title,
      focus:document.activeElement?.id || '', modal:topDialog?.id || '',
      allIdCount:document.querySelectorAll('[id]').length, allDuplicates,
      inspectorDuplicates:allDuplicates.filter(g => g.elements.some(e => e.inspector)),
      samePaneOperableGroups:allDuplicates.filter(g => g.elements.filter(e => e.operable).some((e, i, a) => a.some((f,j) => j!==i && f.pane===e.pane))),
      stateText: [...document.querySelectorAll('#igStatus,#paramStatus,#ewStatus,#asmStatus,[data-pf-status],[data-ft-status],#cuttingStatus')].map(e=>({id:e.id,status:e.dataset.pfStatus||e.dataset.ftStatus,text:e.textContent})) };
  }, { family, state });
  record.screenshot = `${page.viewportSize().width}-${family}-${state}.png`;
  await page.screenshot({ path:path.join(OUT,record.screenshot), fullPage:false });
  report.states.push(record);
  fs.writeFileSync(path.join(OUT, 'inventory.json'), JSON.stringify(report,null,2)+'\n');
  console.log('INVENTORY '+JSON.stringify({family,state,viewport:record.viewport,duplicates:record.allDuplicates.map(g=>g.id),inspectorDuplicates:record.inspectorDuplicates.map(g=>g.id),samePaneOperable:record.samePaneOperableGroups.map(g=>g.id)}));
  await inspectorCharacterization.capture(page,{family,state,out:OUT});
  return record;
}

async function fixture(page, lines, operations=[]) {
  await page.evaluate(async ({ lines, operations }) => {
    resetSceneFocus(); await setView3(false);
    for (const command of ['reset',...lines.map(line=>'line '+line)]) {
      const r=await apiRequest(command); if(!r.ok || r.preview) throw Error('FIXTURE '+command+' '+JSON.stringify(r));
    }
    if(operations.length) {
      const revision=(await apiRequest('engineering-read')).revision;
      const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations})})).json();
      if(!p.ok || !p.preview.valid)throw Error('FIXTURE_ENGINEERING '+JSON.stringify(p));
      const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error('FIXTURE_CONFIRM '+JSON.stringify(c));
    }
    if(!await renderObjects())throw Error('FIXTURE_RENDER');
  },{lines,operations});
}
async function ready(page) {
  await page.goto(URL); await page.waitForFunction(()=>typeof apiRequest==='function' && typeof oc==='object' && !oc.busy && typeof ReferenceWorkspace==='object' && typeof connection==='object' && connection.phase==='ready' && !connection.recovering);
  await page.waitForFunction(()=>document.querySelector('#btnCreateObject') || document.querySelector('#mobileCreateObject'));
}
async function createMenu(page, selector) {
  await page.locator(page.viewportSize().width<=900?'#mobileCreateObject':'#btnCreateObject').click();
  await page.locator(selector).click();
}
async function fill(page,selector,value) { await page.locator(selector).fill(String(value)); }
async function select(page,selector,value) { await page.locator(selector).selectOption(String(value)); }
async function showRight(page, face=false) {
  if(page.viewportSize().width<=900 && !(await page.locator('body').evaluate(e=>e.classList.contains('drawer-right-open'))))
    await page.locator(face?'#workspaceToggleRight':'#toggleRight').click();
}
async function showLeft(page) {
  if(page.viewportSize().width<=900 && !(await page.locator('body').evaluate(e=>e.classList.contains('drawer-left-open'))))
    await page.locator('#toggleLeft').click();
}
async function detailsFor(page,selector) {
  for(let i=0;i<8;i++) {
    const p=await page.locator(selector).evaluate(e=>{
      let closed;for(let a=e.parentElement;a;a=a.parentElement)if(a.tagName==='DETAILS'&&!a.open)closed=a;
      if(!closed)return null;const s=closed.querySelector(':scope > summary');s.scrollIntoView({block:'center'});const r=s.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};
    });
    if(!p)return;await page.mouse.click(p.x,p.y);
  }
}
async function face(page,id) {
  await showLeft(page);
  await page.locator(`.object-row[data-kind="boundary"][data-id="${id}"]`).dblclick();
  await page.waitForFunction(id=>oc.focus?.t==='face'&&oc.focus.id===id,id);
  await showRight(page,true);await page.locator('[data-fi-tab="prop"]').click();
}
async function impact(page,family) {
  await page.locator('.reference-impact[open]').waitFor();
  await inventory(page,family,'review');
  await page.locator('#impact-confirm').click();
  await page.locator('.reference-impact[open]').waitFor({state:'hidden'});
  await page.waitForFunction(()=>!oc.busy&&!document.body.classList.contains('oc-busy'));
}
const panelOps = (id,width,length) => [
  {op:'publish-material',value:{id,version:1,name:'DOM稽核板材',kind:'panel',width,length,thickness:'6'}},
  {op:'put-parameter',value:{id:90,name:'DOM稽核門檻',fields:[{id:1,name:'承接',type:'dimension',input:'8'}]}}
];

async function parameters(page) {
  await fixture(page,[]);await createMenu(page,'#btnNewParameter');
  await page.locator('#paramQuick').waitFor();await showRight(page);
  await inventory(page,'parameters','empty');
  if(await page.locator('#paramGridLessonClose').isVisible())await page.locator('#paramGridLessonClose').click();
  await fill(page,'#paramName','DOM 參數');await fill(page,'#paramQuick','(915,1830)');await page.locator('#paramParse').click();
  await page.waitForFunction(()=>document.querySelectorAll('[data-param-field]').length===2);
  await inventory(page,'parameters','draft');
  await page.locator('#paramPreview').click();await page.waitForFunction(()=>!ParameterUI.previewing&&document.querySelector('#paramConfirm')?.disabled===false);
  await inventory(page,'parameters','review');await page.locator('#paramConfirm').click();
  await page.waitForFunction(()=>!ParameterUI.pending&&oc.parameters.some(p=>p.name==='DOM 參數'));
  await inventory(page,'parameters','confirmed');
  await page.locator('#paramUsage > summary').click();await inventory(page,'parameters','usage-expanded');
  await page.locator('#paramExchange > summary').click();await inventory(page,'parameters','exchange-expanded');
}

async function grids(page) {
  await fixture(page,['boundary 1 outline 0,0 4000,0 4000,3000 0,3000','placement 1 on boundary 1 origin 0 0 2500 u +x v +y']);
  await showLeft(page);await page.locator('#btnNewGridSystem').click();await page.locator('#infiniteGridWorkspace[open]').waitFor();
  await inventory(page,'grid-source','empty');
  if(await page.locator('#paramGridLessonClose').isVisible())await page.locator('#paramGridLessonClose').click();
  await fill(page,'#igName','DOM 網格');
  for(const [axis,step] of [['U',600],['V',400]]) {
    await page.locator(`#ig${axis}Source input[value="repeat"]`).check();
    await fill(page,`#ig${axis}Step`,step);await fill(page,`#ig${axis}Phase`,0);
  }
  await page.locator('#igMainAlong input[value="none"]').check();await inventory(page,'grid-source','draft');
  await page.locator('#igSaveSource').click();await impact(page,'grid-source');await inventory(page,'grid-source','confirmed');
  await page.locator('#igNewBinding').click();await inventory(page,'grid-binding','empty');
  await select(page,'#igBoundary','1');await page.locator('[data-ig-vertex="outer:0"]').waitFor();await page.locator('[data-ig-vertex="outer:0"]').click();
  await page.locator('#igGridView').scrollIntoViewIfNeeded();
  const point=await page.locator('#igGridView').evaluate(g=>{const c=g.dataset.igCamera.split(' ').map(Number),r=g.querySelector('[data-ig-plot]').getBoundingClientRect(),k=r.width/(c[2]-c[0]);return{x:r.left+(300-c[0])*k,y:r.top+(200-c[1])*k};});
  await page.mouse.click(point.x,point.y);await page.locator('[data-ig-anchor="0,0"]').click();
  await inventory(page,'grid-binding','draft');await page.locator('#igSaveBinding').click();await impact(page,'grid-binding');await inventory(page,'grid-binding','confirmed');
  await page.locator('#igEditSource').click();await page.locator('#igRuleAdd').click();
  await fill(page,'#igRuleU','3');await fill(page,'#igRuleV','2');await inventory(page,'grid-rule','draft');
  await page.locator('#igRulePreview').click();await impact(page,'grid-rule');await inventory(page,'grid-rule','confirmed');
}

async function engineering(page) {
  await fixture(page,['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000']);
  await page.locator('#fileMenuBtn').click();await page.locator('#btnEngineeringSpecs').click();
  await page.waitForFunction(()=>document.querySelector('#ewWorkspace')?.open&&!document.querySelector('#ewPreview').disabled&&document.querySelector('#ewStatus').textContent.startsWith('已讀取目前工程。'));
  const tab=s=>page.locator('.ew-nav [data-ew-section="'+s+'"]').click();
  const publish=async family=>{await page.locator('#ewPreview').click();await page.locator('#ewReviewed').waitFor();await inventory(page,family,'review');await page.locator('#ewReviewed').check();await page.locator('#ewConfirm').click();await page.waitForFunction(()=>document.querySelector('#ewReview').hidden&&!document.querySelector('#ewContent').inert&&document.querySelector('#ewStatus').dataset.kind==='success');await inventory(page,family,'confirmed');};
  await inventory(page,'engineering-application','empty');
  await tab('materials');await inventory(page,'engineering-material','empty');
  await page.locator('[data-ew-new-material="panel"]').click();
  for(const [key,value]of Object.entries({name:'DOM面材',width:915,length:1830,thickness:'6.5'}))await fill(page,'#ewField-material-'+key,value);
  await inventory(page,'engineering-material','draft');await publish('engineering-material');
  const panel=await page.evaluate(()=>apiRequest('engineering-read').then(r=>r.state.materials.find(m=>m.name==='DOM面材')));
  await page.locator('[data-ew-new-material="timber"]').click();
  for(const[key,value]of Object.entries({name:'DOM角材',A:27,B:33}))await fill(page,'#ewField-material-'+key,value);
  await inventory(page,'engineering-timber-material','draft');await publish('engineering-timber-material');
  const timber=await page.evaluate(()=>apiRequest('engineering-read').then(r=>r.state.materials.find(m=>m.name==='DOM角材')));
  await tab('methods');await inventory(page,'engineering-method','empty');await page.locator('[data-ew-new-method]').click();
  await fill(page,'#ewField-method-name','DOM做法');await select(page,'#ewField-method-panel',JSON.stringify([panel.id,panel.version]));await select(page,'#ewField-method-roles-boundary',JSON.stringify([timber.id,timber.version]));
  await fill(page,'#ewField-method-gap',3);await select(page,'#ewField-method-longAxis','v');await select(page,'#ewField-method-mainAlong','u');
  await inventory(page,'engineering-method','draft');await publish('engineering-method');
  await detailsFor(page,'[data-ew-target="1"]');await page.locator('[data-ew-target="1"]').check();await select(page,'#ewField-activePlacement','1');
  await select(page,'#ewField-application-targets-1-gridAction','create');await inventory(page,'engineering-application','draft');await publish('engineering-application');
  await tab('transfer');await inventory(page,'engineering-transfer','empty');await fill(page,'#ewImportText','{"schema":"audit-unsubmitted"}');await inventory(page,'engineering-transfer','draft');
}

// These isolated fixtures have exactly one saved draft of the requested kind.
// Select its actual fixture id; never infer the active draft from a label.
async function sameAssemblyDraft(page,family,kind) {
  if(!inspectorCharacterization.enabled)return;
  const ids=await page.evaluate(kind=>ReferenceWorkspace.getAssemblyDrafts().filter(d=>d.kind===kind).map(d=>d.id),kind);
  if(ids.length!==1)throw Error('ASSEMBLY_DRAFT_ID_PRECONDITION '+JSON.stringify({family,kind,ids}));
  await inspectorCharacterization.presentation(page,{family,state:'draft-same-item-redraw',out:OUT,
    scope:'#assemblyWorkspace',action:'reselect-current-saved-'+kind+'-draft'},
    ()=>page.locator('#assemblyWorkspace [data-asm-draft="'+ids[0]+'"]').click());
}

async function assembly(page) {
  await fixture(page,[]);await createMenu(page,'#btnNewAssembly');await page.locator('#assemblyWorkspace[open]').waitFor();await inventory(page,'assembly-rule','empty');
  await page.locator('#asmNewRule').click();await fill(page,'#asmName','DOM雙框');
  await page.locator('#asmAddSlot').click();await fill(page,'#asmSlot1','連續框');await page.locator('#asmAddMember').click();await page.locator('#asmAddMember').click();
  await page.locator('#asmAddSlot').click();await fill(page,'#asmSlot2','中支');await page.locator('#asmAddMember').click();await page.locator('#asmAddJoint').click();
  await select(page,'#asmTerm1','3');await select(page,'#asmTarget1','1');await page.locator('#asmAddJoint').click();await select(page,'#asmTerm2','3');await select(page,'#asmTarget2','2');await select(page,'#asmEnd2','finish');await select(page,'#asmSide2','-u');await fill(page,'#asmScope2','junction-2');
  await inventory(page,'assembly-rule','draft');await sameAssemblyDraft(page,'assembly-rule','rule');
  const publish=async family=>{await page.locator('#asmPreview').click();await page.waitForFunction(()=>document.querySelector('#asmConfirm')?.disabled===false);await inventory(page,family,'review');await page.locator('#asmConfirm').click();await page.waitForFunction(()=>document.querySelector('#asmStatus')?.textContent.includes('已套用'));await inventory(page,family,'confirmed');};
  await publish('assembly-rule');await page.locator('[data-asm-rule="1:1"]').click();await inventory(page,'assembly-rule','published-view');await page.locator('#asmBind').click();
  // newDraft awaits source reads, then flushes the new draft before bindingForm
  // creates this control. Do not observe the preceding creation as a redraw.
  await page.locator('#asmBindingRule').waitFor();await inventory(page,'assembly-binding','empty');
  await fill(page,'#asmName','DOM角材配置');
  for(const id of [1,2]) {for(const axis of ['A','B']){await select(page,`#asmSource${id}${axis}`,'literal');await fill(page,`#asmValue${id}${axis}`,axis==='A'?27:33);}await select(page,'#asmContact'+id,'A');await select(page,'#asmOrientation'+id,'B');}
  await inventory(page,'assembly-binding','draft');await sameAssemblyDraft(page,'assembly-binding','binding');await publish('assembly-binding');await page.locator('[data-asm-binding="1"]').click();await inventory(page,'assembly-binding','published-view');
}

async function generationFixture(page) {
  await page.evaluate(async()=>{
    resetSceneFocus();const r=await fetch('/examples/assembly-generation-v1.gcanvas');
    if(!r.ok)throw Error('GENERATION_EXAMPLE_MISSING');
    await ReferenceWorkspace.importBytes(new Uint8Array(await r.arrayBuffer()),'DOM組構實例.gcanvas');
    await setView3(false);await renderObjects();
  });
  await createMenu(page,'#btnNewAssembly');await page.locator('[data-asm-binding="1"]').click();
  await page.locator('#asmInstanceDelete1').click();
  await page.waitForFunction(()=>document.querySelector('#asmConfirm')?.disabled===false);await page.locator('#asmConfirm').click();
  await page.waitForFunction(()=>document.querySelector('#asmStatus')?.textContent.includes('已套用'));
  await page.locator('[data-asm-binding="1"]').click();await page.locator('#asmGenerate').click();await page.locator('#asmInstanceSurface').waitFor();
}
async function generation(page) {
  await generationFixture(page);await inventory(page,'assembly-generation','empty');
  await select(page,'#asmInstanceSurface','1');
  for(const id of [1,2,3]) {
    await select(page,'#asmInstanceGuide'+id,id);
    if(id<3){await select(page,'#asmInstanceEnd'+id+'start','90');await select(page,'#asmInstanceEnd'+id+'finish','91');}
  }
  await inventory(page,'assembly-generation','draft');await sameAssemblyDraft(page,'assembly-generation','instance');await page.locator('#asmPreview').click();
  await page.waitForFunction(()=>document.querySelector('#asmConfirm')?.disabled===false);await inventory(page,'assembly-generation','review');
  await page.locator('#asmConfirm').click();await page.waitForFunction(()=>document.querySelector('#asmStatus')?.textContent.includes('已套用'));await inventory(page,'assembly-generation','confirmed');
}
async function repeatedBays(page) {
  await generationFixture(page);
  await page.locator('#asmDeleteDraft').click();await page.locator('#asmClose').click();
  await page.evaluate(async()=>{
    for(const line of ['spec position2 1500','guide 2 1 v spec:position2','spec position3 2500','guide 3 1 v spec:position3','grid 1 on 1 u 500 1500 2500 v 1000 2000']){
      let r=await apiRequest('line '+line);if(r.preview){if(!r.preview.valid)throw Error(JSON.stringify(r));r=await apiRequest('line confirm '+r.preview.token);}if(!r.ok)throw Error(JSON.stringify(r));
    }await renderObjects();
  });
  await createMenu(page,'#btnNewAssembly');await page.locator('[data-asm-binding="1"]').click();await page.locator('#asmGenerate').click();await page.locator('#asmInstanceSurface').waitFor();
  await select(page,'#asmInstanceLayout','bay-repeat');await select(page,'#asmInstanceSurface','1');await inventory(page,'assembly-bay-repeat','empty');
  for(const kind of ['Primary','Line']) {
    const ids=await page.locator(kind==='Primary'?'#asmRepeatPrimaries [data-primary-key]':'#asmRepeatSecondaryLines [data-line-key]').evaluateAll(es=>es.map(e=>e.dataset.primaryKey||e.dataset.lineKey));
    for(const id of ids)await page.locator('#asm'+kind+'Remove'+id).click();
  }
  await page.locator('.asm-range > summary').click();
  for(const[target,start,end]of [['primary','0','2'],['secondary','0','1']]){
    await select(page,'#asmRangeTarget',target);await select(page,'#asmRangeGrid','1');await fill(page,'#asmRangeStart',start);await fill(page,'#asmRangeFinish',end);
    if(target==='primary'){await select(page,'#asmRangeEndstart','90');await select(page,'#asmRangeEndfinish','91');}
    await page.locator('#asmRangeAdd').click();
    if(!(await page.locator('.asm-range').evaluate(e=>e.open)))await page.locator('.asm-range > summary').click();
  }
  await inventory(page,'assembly-bay-repeat','draft');await sameAssemblyDraft(page,'assembly-bay-repeat','instance');await page.locator('#asmPreview').click();
  await page.waitForFunction(()=>document.querySelector('#asmConfirm')?.disabled===false);await inventory(page,'assembly-bay-repeat','review');
  await page.locator('#asmConfirm').click();await page.waitForFunction(()=>document.querySelector('#asmStatus')?.textContent.includes('已套用'));await inventory(page,'assembly-bay-repeat','confirmed');
}

async function panelFill(page) {
  await fixture(page,['boundary 8 outline 0,0 250,0 250,250 0,250 kind room_plan'],panelOps('pf-board',100,100));
  await face(page,8);await page.locator('[data-face-settings="8"]').click();await page.locator('[data-panel-fill-open="8"]').click();
  await page.locator('[data-pf-workspace="8"]').waitFor();await inventory(page,'panel-fill','empty');
  const f=k=>'[data-pf-field="'+k+'"]';
  await fill(page,f('name'),'DOM完成面');
  for(let i=0;i<3;i++)await fill(page,f('origin.'+i),0);
  for(const[k,v]of [['U','+X'],['V','+Y'],['N','+Z'],['side','1']])await select(page,f(k),v);
  await page.locator(f('fill')).check();await select(page,f('panel'),'["pf-board",1]');await select(page,f('lengthAlong'),'v');
  for(let i=0;i<2;i++)await fill(page,f('fillOrigin.'+i),0);
  await select(page,f('pattern'),'straight');await select(page,f('threshold'),'90:1');await fill(page,f('gap.value'),3);
  await inventory(page,'panel-fill','draft');await page.locator('[data-pf-action="preview"]').click();await page.locator('[data-pf-status="confirmable"]').waitFor();
  await inventory(page,'panel-fill','review');await page.locator('[data-pf-action="confirm"]').click();await page.locator('[data-pf-status="committed"]').waitFor();await inventory(page,'panel-fill','confirmed');
}

async function framing(page) {
  await fixture(page,['surface 1 origin 0 0 2500 u +x v +y outline 3320,3120 5000,3120 5000,7000 3320,7000'],panelOps('r03-board',915,1830));
  await face(page,1);await page.locator('[data-face-settings="1"]').click();await page.locator('[data-panel-fill-open="1"]').click();
  await page.waitForFunction(()=>document.querySelector('[data-face-product-mode]')?.disabled===false);await select(page,'[data-face-product-mode]','framing');await page.locator('[data-ft-status="ready"]').waitFor();
  await inventory(page,'framing','empty');const f=k=>'[data-ft-field="'+k+'"]';await fill(page,f('name'),'DOM F4骨架');await page.locator('[data-ft-action="save"]').click();
  await select(page,f('on'),'1');await select(page,f('panel'),'["r03-board",1]');await select(page,f('threshold'),'90:1');await page.locator(f('materials')).check();await inventory(page,'framing','draft');
  await page.locator('[data-ft-action="preview"]').click();await page.locator('[data-ft-status="confirmable"]').waitFor();await inventory(page,'framing','review');
  await page.locator('[data-ft-action="confirm"]').click();await page.locator('[data-ft-status="committed"]').waitFor();await inventory(page,'framing','confirmed');
}

async function cutting(page) {
  await page.evaluate(async()=>{resetSceneFocus();const r=await apiRequest('default');if(!r.ok)throw Error('CUTTING_FIXTURE '+JSON.stringify(r));await setView3(false);if(!await renderObjects())throw Error('CUTTING_FIXTURE_RENDER');});
  await face(page,1);await page.locator('[data-fi-tab="components"]').click();await page.locator('[data-component-tab="timber"]').click();
  await page.locator('#timberScheduleOrder').waitFor();await inventory(page,'timber-schedule','ready');
  await detailsFor(page,'#timberScheduleOrder');await select(page,'#timberScheduleUnit','cm');await select(page,'#timberScheduleOrder','length');await inventory(page,'timber-schedule','length-order');
  await select(page,'#timberScheduleOrder','cutting');await page.locator('#cuttingDialog[open] #cuttingCalculate:enabled').waitFor();await inventory(page,'cutting','empty');
  await page.locator('#cuttingAddStock').click();
  for(const[label,value]of [['名稱','DOM木材'],['截面 A mm','27'],['截面 B mm','33'],['新料長度 mm','6000'],['原廠端修整 mm','0']])await fill(page,`#cuttingStocks fieldset:first-child input[aria-label="${label}"]`,value);
  await select(page,'#cuttingStocks fieldset:first-child select','unset');
  for(const[field,value]of [['kerf','3'],['allowance','0'],['minRemnant','300']])await fill(page,`#cuttingGlobals [data-setting="${field}"]`,value);
  await inventory(page,'cutting','draft');await page.locator('#cuttingSave').click();await inventory(page,'cutting','settings-saved');
  await page.locator('#cuttingCalculate').click();await page.waitForFunction(()=>document.querySelector('#cuttingStatus').textContent.startsWith('COMPLETE'));await inventory(page,'cutting','result');
  await page.locator('#cuttingAddRemnant').click();await inventory(page,'cutting','remnant-draft');
}

(async()=>{
  const browser=await chromium.launch({executablePath:browserPath,headless:true,args:['--no-sandbox']});
  report.browser={path:browserPath,version:browser.version(),sha256:require('node:crypto').createHash('sha256').update(fs.readFileSync(browserPath)).digest('hex')};
  try {
    for(const viewport of viewports)for(const[family,run]of Object.entries({parameters,grids,engineering,assembly,generation,repeatedBays,panelFill,framing,cutting})) {
      if(only&&!only.includes(family))continue;
      const context=await browser.newContext({viewport}),page=await context.newPage();page.setDefaultTimeout(15000);
      page.on('pageerror',e=>{report.exceptions.push({family,viewport,message:e.message});console.log('PAGE_ERROR '+family+' '+e.message);});
      page.on('dialog',async d=>{console.log('NATIVE_DIALOG '+JSON.stringify({family,type:d.type(),message:d.message()}));await d.dismiss();});
      console.log('BEGIN '+family+' '+viewport.width+'x'+viewport.height);
      try {await ready(page);await run(page);report.cases.push({family,viewport,status:'PASS'});console.log('PASS '+family+' '+viewport.width+'x'+viewport.height);}
      catch(error){report.cases.push({family,viewport,status:'FAIL',error:error.stack});console.log('FAIL '+family+' '+viewport.width+'x'+viewport.height+' '+error.stack);try{await inventory(page,family,'traversal-failure');fs.writeFileSync(path.join(OUT,viewport.width+'-'+family+'-failure.html'),await page.content());}catch{}}
      finally{try { await inspectorCharacterization.flush(page); } finally { await context.close(); }fs.writeFileSync(path.join(OUT,'inventory.json'),JSON.stringify(report,null,2)+'\n');}
    }
  }finally{await browser.close();}
  console.log('COVERAGE '+JSON.stringify(report.cases));
  process.exitCode=report.cases.some(c=>c.status!=='PASS')||report.exceptions.length?1:0;
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
