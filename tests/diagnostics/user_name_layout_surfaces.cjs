/* #550 user-named HTML surfaces. Loaded by user_name_layout_browser.cjs.
 * Real App renderers and the native bridge are used throughout. Formal records
 * are fixtures submitted through the real engineering/assembly transactions;
 * project bytes are exported and reopened before measuring. No HTML is cloned.
 * Navigation and draft edits then use the App's real entries and controls.
 * Native input/select and pre-existing SVG shortening are reported as limits,
 * never counted as successful CSS wrapping. This module does not launch Chrome.
 */
'use strict';
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');

const ID = {card:701, secondCard:702, grid:901, fieldGrid:902, rule:801, binding:802};
const token = (family,second=false) => (second ? {ascii:'B',cjk:'乙',emoji:'🧱'} : {ascii:'A',cjk:'甲',emoji:'😀'})[family];
const wait = (page,fn,arg=null) => page.waitForFunction(fn,arg,{timeout:30000});

async function cleanup(page) {
  await page.evaluate(() => {
    window.ParameterUI?.discard();
    window.InfiniteGridWorkspace?.close(true);
    window.AssemblyWorkspace?.close();
    window.EngineeringWorkspace?.close();
    const chooser=document.getElementById('gridDraftChooser');
    if(chooser?.open)chooser.close();
    closeMenus(); closePanels();
  });
}

async function nativeControl(h,label,selector,expected) {
  const result=await h.page.locator(selector).evaluate(node=>({tag:node.tagName,value:node.value,
    selected:node.tagName==='SELECT' ? node.selectedOptions[0]?.textContent : null,
    scrollWidth:node.scrollWidth,clientWidth:node.clientWidth,maxLength:node.maxLength,
    whiteSpace:getComputedStyle(node).whiteSpace,
    outerTag:node.parentElement.tagName.toLowerCase(),outerText:node.parentElement.textContent}));
  const compact=value=>typeof value==='string'&&value.length>512?{...h.nameStats(value),sha256:createHash('sha256').update(value).digest('hex')}:value;
  if(expected!==undefined)h.check('USER_NAME_NATIVE_VALUE_'+label,result.value===expected,{expected:compact(expected),actual:compact(result.value)});
  const {outerTag,outerText,...metrics}=result;
  h.note(label,'原生單行 input/select 的內文不能只靠 CSS 改為多行；只驗讀回原字，不把外框寬度當成全文已顯示。',
    {...metrics,value:compact(result.value),selected:compact(result.selected)});
  // The parent belongs to the real renderer. Range/scroll assertions target
  // that HTML container while the control's internal single line stays a limit.
  const outer=outerTag+':has(> :is('+selector+'))';
  await h.runCase({label:label+'.outer',selector:outer,expected:outerText,match:'equal'});
  await h.captureShort(label+'.outer',[outer]);
}

async function openPanel(page,side) {
  await page.evaluate(side=>{if(innerWidth<=900)openPanel(side,document.getElementById(side==='left'?'toggleLeft':'toggleRight'));},side);
}

async function selectObjectInApp(page,kind,id) {
  await page.evaluate(async({kind,id})=>{
    ParameterUI.discard();closePanels();
    if(oc.focus){oc.stack=[];await leaveFocus();}
    if(view3)await setView3(false,{persistPositions:false});
    oc.search='';document.getElementById('searchInput').value='';
    await renderObjects({persistPositions:false});
    if(!selectObject(kind,id))throw Error('Could not select '+kind+' '+id);
    centerOnNode(kind,id);
  },{kind,id});
  await openPanel(page,'right');
}

async function seed(page,n) {
  return page.evaluate(async({n,ID})=>{
    ParameterUI.discard();InfiniteGridWorkspace.close(true);AssemblyWorkspace.close();EngineeringWorkspace.close();
    await ReferenceWorkspace.newProject();
    resetSceneFocus();ocSetSelection([]);
    const reset=await api('reset');if(!reset.ok)throw Error(JSON.stringify(reset));
    const card=(id,name)=>({id,name,nextFieldId:3,fields:[{id:1,name:n.field,type:'dimension',input:'600'},
      {id:2,name:n.field2,type:'dimension',input:'400'}]});
    const operations=[{op:'put-parameter',value:card(ID.card,n.card)},
      {op:'put-parameter',value:card(ID.secondCard,n.card2)},
      {op:'publish-material',value:{id:'layout-panel',version:1,name:n.material,kind:'panel',width:600,length:1200,thickness:'12'}},
      {op:'publish-method',value:{id:'layout-method',version:1,name:n.method,panel:{id:'layout-panel',version:1},
        roles:{boundary:null,primary:null,secondary:null},gap:4,longAxis:'u',mainAlong:'v'}}];
    const read=await apiRequest('engineering-read');
    const p=await EngineeringAdapter.preview({expectedRevision:read.revision,operations});
    if(!p.valid)throw Error('Native engineering fixture rejected: '+JSON.stringify(p.diagnostics));
    await EngineeringAdapter.confirm({token:p.token});
    const hex=value=>Array.from(new TextEncoder().encode(value),b=>b.toString(16).padStart(2,'0')).join('');
    for(const command of [
      `grid-system ${ID.grid} name-hex ${hex(n.grid)} main-along none card-reference ${ID.card} 1 2 u repeat 0 card v repeat 0 card`,
      `grid-system ${ID.fieldGrid} name-hex ${hex(n.grid2)} main-along none u repeat 0 param:${ID.card}:1 v repeat 0 param:${ID.card}:2`
    ]){
      // api() 遇到原生預覽會開影響確認對話框並等人按；夾具改走 apiRequest＋confirm token（同 grid_rule_editor_test.js）。
      let r=await apiRequest('line '+command);
      if(r.preview){if(!r.preview.valid)throw Error('Grid fixture rejected: '+JSON.stringify(r));r=await apiRequest('line confirm '+r.preview.token);}
      if(!r.ok)throw Error('Grid fixture rejected: '+JSON.stringify(r));
    }
    const rule={id:ID.rule,version:1,name:n.rule,slots:[{id:1,name:n.field},{id:2,name:n.field2}],
      members:[{id:1,slotId:1},{id:2,slotId:2}],
      joints:[{id:1,kind:'end-to-side',scope:'one',targetMember:1,terminatedMember:2,end:'start',side:'+u',dir:'u'}]};
    const binding={id:ID.binding,name:n.binding,rule:{id:ID.rule,version:1},slots:[1,2].map(slotId=>({slotId,
      A:{kind:'literal',value:27},B:{kind:'literal',value:33},contactFace:'A',orientation:'B'}))};
    const a=await apiRequest('assembly-read');
    const response=await fetch('/assembly/preview',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({schema:'assembly-transaction/1',expectedRevision:a.revision,
        operations:[{op:'publish-rule',value:rule},{op:'put-binding',value:binding}]})});
    const result=await response.json();if(!response.ok||!result.ok||!result.preview?.valid)throw Error('Native assembly fixture rejected: '+JSON.stringify(result));
    const done=await api('assembly-confirm '+result.preview.token);if(!done.ok)throw Error(JSON.stringify(done));
    await renderObjects();
    const beforeNames=async()=>{
      const eng=(await apiRequest('engineering-read')).state,asm=(await apiRequest('assembly-read')).state,objects=await apiRequest('objects');
      return {cards:eng.parameters.map(c=>[c.id,c.name,c.fields.map(f=>[f.id,f.name])]),
        materials:eng.materials.map(r=>{const v=r.value||r;return [v.id,v.name];}),
        methods:eng.methods.map(r=>{const v=r.value||r;return [v.id,v.name];}),
        grids:objects.gridSystems.map(g=>[g.id,g.name]),
        rules:asm.rules.map(r=>[r.value.id,r.value.name,r.value.slots.map(v=>[v.id,v.name])]),
        bindings:asm.bindings.map(r=>[r.value.id,r.value.name])};
    };
    const before=await beforeNames();
    const bytes=await ReferenceWorkspace.exportBytes();
    await ReferenceWorkspace.importBytes(bytes,'user-name-layout.gcanvas');
    await renderObjects();
    return {before,after:await beforeNames(),projectBytes:bytes.length};
  },{n,ID});
}

const {TOPBAR_NEIGHBORS}=require('./user_name_layout_topbar.cjs');

async function projectAndList(h,n) {
  const {page}=h;
  await page.locator('#fileMenuBtn').click();
  const answered=new Promise(resolve=>page.once('dialog',async d=>{assert.equal(d.type(),'prompt');await d.accept(n.project);resolve();}));
  await page.locator('#btnProjectName').click();await answered;
  await wait(page,name=>ReferenceWorkspace.context().name===name,n.project);
  await page.evaluate(()=>closeMenus());
  // ≤680 px 的頂列名稱槽只有一行高（見 project-ui.css），量「單行摘要槽」合約；全文的換行顯示由 project.file-menu 量。
  // 兩種寬度都量相鄰控制項：名稱畫到的範圍不得蓋到保存狀態與按鈕。逐寬（含 681～767）的守門在 user_name_layout_topbar.cjs。
  await h.runCase({label:'project.topbar',selector:'#projectBar [data-project-name]',expected:n.project+'.gcanvas',owners:['#projectBar'],
    summarySlot:h.viewport.width<=680,neighbors:TOPBAR_NEIGHBORS});
  await h.captureShort('project.topbar',['#projectBar','#projectBar > *']);
  await openPanel(page,'left');
  for(const [kind,id,name] of [['grid-system',ID.grid,n.grid],['grid-system',ID.fieldGrid,n.grid2],
    ['parameter',ID.card,n.card],['assembly-rule',ID.rule,n.rule],['assembly-binding',ID.binding,n.binding]]){
    const row=`.object-row[data-kind="${kind}"][data-id="${id}"]`;
    await h.runCase({label:'object-list.'+kind+(kind==='grid-system'?'.'+id:''),selector:row+' strong',expected:name,owners:[row,'.object-list']});
  }
  await h.captureShort('object-list',['.object-row','.object-row .row-copy','.object-row strong','.object-row small']);
  const svg=await page.evaluate(ID=>[...document.querySelectorAll('.ocard[data-kind="grid-system"],.ocard.parameter-card,.ocard.assembly-card')]
    .filter(g=>[ID.grid,ID.fieldGrid,ID.card,ID.secondCard,ID.rule,ID.binding].includes(Number(g.dataset.id)))
    .map(g=>({kind:g.dataset.kind,id:g.dataset.id,texts:[...g.querySelectorAll('text')].map(t=>({visible:[...t.childNodes].filter(n=>n.nodeType===3).map(n=>n.nodeValue).join(''),title:t.querySelector('title')?.textContent||null}))})),ID);
  h.note('svg.existing-script-shortening','現行 SVG renderer 已以 short/slice 改短網格、參數卡/欄位與組構名稱；CSS 無法恢復缺少的字，另列未完成。',svg);
  await page.evaluate(()=>closePanels());
}

async function gridSurfaces(h,n) {
  const {page}=h;
  await selectObjectInApp(page,'grid-system',ID.grid);
  await wait(page,()=>!!document.querySelector('#gridInlineInspector .gi-heading h2'));
  await h.runCase({label:'grid.inline-title',selector:'#gridInlineInspector .gi-heading h2',expected:n.grid,owners:['#gridInlineInspector']});
  await nativeControl(h,'grid.inline-name','#giName',n.grid);
  await h.captureShort('grid.inline',['#gridInlineInspector .gi-header','#gridInlineInspector .gi-heading h2','#giName']);
  await page.locator('#gridObjectOpen').click();
  await wait(page,()=>document.getElementById('infiniteGridWorkspace')?.open&&!!document.getElementById('igCardNote'));
  await h.runCase({label:'grid.full-title',selector:'#igTitle',expected:n.grid,owners:['.ig-crumb','#infiniteGridWorkspace']});
  await h.runCase({label:'grid.project-breadcrumb',selector:'.ig-crumb-project',expected:n.project+'.gcanvas',owners:['.ig-crumb']});
  await h.runCase({label:'grid.card-source-note',selector:'#igCardNote',expected:[n.card,n.field,n.field2],owners:['#igCardRef','.ig-inspector']});
  await nativeControl(h,'grid.card-select','#igCard',String(ID.card));
  await nativeControl(h,'grid.card-u-select','#igCardU','1');
  await nativeControl(h,'grid.card-v-select','#igCardV','2');
  await h.captureShort('grid.full',['.ig-header','.ig-crumb','#igTitle','#igCardNote','#igCardRef','.ig-inspector']);
  await page.locator('#igRuleAdd').click();await page.locator('#igRuleName').fill(n.rule);
  await page.locator('#igRulePreview').click();
  await wait(page,()=>!!document.querySelector('.reference-impact[open] #impact-confirm'));
  await h.runCase({label:'grid.rule-preview',selector:'.reference-impact[open] [data-impact-rule-key]',expected:[n.rule],owners:['.reference-impact[open]']});
  await page.locator('.reference-impact[open] #impact-confirm').click();
  await wait(page,name=>!document.querySelector('.reference-impact[open]')&&document.querySelector('#igRuleList .ig-rule-row')?.textContent.includes(name),n.rule);
  await h.runCase({label:'grid.rule-list',selector:'#igRuleList .ig-rule-row > span',expected:[n.rule],owners:['#igRuleList','.ig-inspector']});
  await h.captureShort('grid.rule-list',['#igRuleList','#igRuleList .ig-rule-row','#igRuleList .ig-rule-row > span']);
  await page.locator('#igClose').click();
  await page.evaluate(id=>InfiniteGridWorkspace.openSystem(id),ID.fieldGrid);
  await wait(page,()=>document.getElementById('infiniteGridWorkspace')?.open&&!!document.querySelector('.ig-pf-main[data-bound] .ig-pf-name'));
  await h.runCase({label:'grid.bound-field',selector:'.ig-pf-main[data-bound] .ig-pf-name',expected:n.card+'.'+n.field,owners:['.ig-pf-box','.ig-inspector']});
  await h.captureShort('grid.bound-field',['.ig-pf-main[data-bound]','.ig-pf-main[data-bound] .ig-pf-name']);
  await page.locator('#igClose').click();
}

async function parameterSurfaces(h,n) {
  const {page}=h;
  await selectObjectInApp(page,'parameter',ID.card);
  await wait(page,id=>ParameterUI.editingId===id&&!!document.getElementById('paramName'),ID.card);
  await nativeControl(h,'parameter.card-name','#paramName',n.card);
  await nativeControl(h,'parameter.field-name','[data-param-field="1"] [data-name]',n.field);
  await page.locator('[data-param-field="2"] [data-input]').click();
  await wait(page,()=>!!document.querySelector('[data-insert-ref="702:1"]'));
  await h.runCase({label:'parameter.reference-chip',selector:'[data-insert-ref="702:1"] > span',expected:n.card2+'.'+n.field,owners:['[data-insert-ref="702:1"]','.param-chips','#parameterEditor']});
  await h.runCase({label:'parameter.uses',selector:'#paramResult .param-note',expected:[n.grid2],owners:['#paramResult','#parameterEditor']});
  await h.captureShort('parameter.chips',['#parameterEditor .param-chips','#parameterEditor .param-chip','#parameterEditor .param-chip span','#paramResult .param-note']);
  await page.locator('[data-param-field="1"] [data-input]').fill('606');
  await page.locator('#paramPreview').click();
  await wait(page,()=>!ParameterUI.previewing&&!!document.querySelector('#paramResult .param-impact li'));
  await h.runCase({label:'parameter.impact-label',selector:'#paramResult .param-impact li > span:first-child',expected:[n.card,n.field],owners:['#paramResult .param-impact','#paramResult','#parameterEditor']});
  await h.captureShort('parameter.impact',['#paramResult .param-impact','#paramResult .param-impact li','#paramResult .param-impact li > span']);
  await page.evaluate(()=>{ParameterUI.discard();closePanels();});
}

async function assemblySurfaces(h,n) {
  const {page}=h;
  await selectObjectInApp(page,'assembly-rule',ID.rule);
  await h.runCase({label:'assembly.inspector',selector:'#inspectorContent > h3',expected:n.rule,owners:['#inspectorContent']});
  await page.evaluate(id=>AssemblyWorkspace.open('assembly-rule',id),ID.rule);
  await wait(page,()=>AssemblyWorkspace.isOpen&&!!document.querySelector('#asmEditor > h3'));
  await h.runCase({label:'assembly.rule-title',selector:'#asmEditor > h3',expected:n.rule,owners:['#asmEditor','.asm-body']});
  await h.runCase({label:'assembly.rule-nav',selector:'[data-asm-rule="801:1"]',expected:[n.rule],owners:['.asm-layout nav']});
  await h.runCase({label:'assembly.diagram-caption',selector:'#asmDiagram figcaption',expected:[n.field,n.field2],owners:['#asmDiagram figure','#asmDiagram','.asm-body']});
  await h.captureShort('assembly.rule',['#asmEditor > h3','#asmDiagram figure','#asmDiagram figcaption','.asm-layout nav button']);
  await page.locator('[data-asm-binding="802"]').click();
  await h.runCase({label:'assembly.binding-title',selector:'#asmEditor > h3',expected:n.binding,owners:['#asmEditor','.asm-body']});
  await h.runCase({label:'assembly.rule-reference',selector:'#asmEditor > p',expected:[n.rule],owners:['#asmEditor','.asm-body']});
  await h.runCase({label:'assembly.slot-name',selector:'.asm-slot > strong',expected:n.field,owners:['.asm-slot','#asmEditor','.asm-body']});
  await h.captureShort('assembly.binding',['#asmEditor > h3','#asmEditor > p','.asm-slot','.asm-slot strong']);
  await page.locator('#asmEdit').click();
  await wait(page,()=>!!document.getElementById('asmSource1A'));
  await h.runCase({label:'assembly.slot-legend',selector:'#asmEditor fieldset > legend',expected:[n.field],owners:['#asmEditor fieldset','#asmEditor']});
  await nativeControl(h,'assembly.binding-name','#asmName',n.binding);
  await nativeControl(h,'assembly.rule-select','#asmBindingRule',ID.rule+':1');
  await page.locator('#asmValue1A').fill('28');await page.locator('#asmPreview').click();
  await wait(page,()=>!!document.querySelector('#asmPreviewResult h4')&&!document.getElementById('asmConfirm').disabled);
  await h.runCase({label:'assembly.preview-title',selector:'#asmPreviewResult h4',expected:[n.binding],owners:['#asmPreviewResult']});
  await h.runCase({label:'assembly.preview-slot',selector:'.asm-diff p:first-child span:first-child',expected:[n.field],owners:['.asm-diff','#asmPreviewResult']});
  await h.captureShort('assembly.preview',['#asmPreviewResult h4','.asm-diff','.asm-diff p','.asm-diff span']);
  await page.locator('#asmCancel').click();await page.locator('#asmNewRule').click();
  await wait(page,()=>document.querySelector('#asmEditor > h3')?.textContent.includes('規則草稿')&&document.getElementById('asmName')?.value==='');
  await page.locator('#asmName').fill(n.assemblyDraft);
  await nativeControl(h,'assembly.raw-draft-name-256','#asmName',n.assemblyDraft);
  await page.locator('#asmClose').click();
  const saved=await page.evaluate(name=>ReferenceWorkspace.getAssemblyDrafts().find(d=>d.kind==='rule'&&d.data.name===name),n.assemblyDraft);
  assert.ok(saved,'assembly raw draft must preserve all 256 UTF-16 code units');
  await page.evaluate(()=>AssemblyWorkspace.open());
  await wait(page,()=>AssemblyWorkspace.isOpen);
  await h.runCase({label:'assembly.raw-draft-nav-256',selector:`[data-asm-draft="${saved.id}"]`,expected:[n.assemblyDraft],owners:['.asm-layout nav']});
  await h.captureShort('assembly.raw-draft',['.asm-layout nav','.asm-layout nav button']);
  await page.locator('#asmClose').click();
}

async function engineeringSurfaces(h,n) {
  const {page}=h;
  await page.evaluate(()=>EngineeringWorkspace.open({section:'materials'}));
  await wait(page,()=>document.getElementById('ewWorkspace')?.open&&document.querySelector('[data-ew-edit-material]')&&document.getElementById('ewStatus').textContent.startsWith('已讀取目前工程。'));
  await h.runCase({label:'engineering.material-list',selector:'#ewMaterialList .ew-record > strong',expected:n.material+' · v1',owners:['.ew-record','.ew-library-list']});
  await h.captureShort('engineering.material-list',['#ewMaterialList .ew-record','#ewMaterialList .ew-record > strong']);
  await page.locator('[data-ew-edit-material]').first().click();
  await wait(page,()=>!!document.getElementById('ewField-material-name'));
  await nativeControl(h,'engineering.material-name','#ewField-material-name',n.material);
  const usage=page.locator('#ewContent details').filter({has:page.locator('summary',{hasText:'使用位置'})}).first();
  assert.equal(await usage.count(),1,'the published method must appear in the real material usage owner');
  if(!await usage.evaluate(node=>node.open))await usage.locator(':scope > summary').click();
  await h.runCase({label:'engineering.material-uses',selector:'#ewContent details[open] li',expected:[n.method],owners:['#ewContent details[open]','.ew-record','.ew-library-list']});
  await page.locator('#ewField-material-width').fill('601');await page.locator('#ewPreview').click();
  await wait(page,()=>!document.getElementById('ewReview').hidden&&!!document.querySelector('.ew-diff h3'));
  await h.runCase({label:'engineering.material-preview-title',selector:'.ew-diff > h3',expected:[n.material],owners:['.ew-diff','#ewReview']});
  await h.runCase({label:'engineering.material-preview-value',selector:'.ew-diff .ew-data dd',expected:[n.material],owners:['.ew-data','.ew-diff','#ewReview']});
  await h.captureShort('engineering.material-preview',['#ewReview','.ew-diff h3','.ew-diff .ew-data dd']);
  await page.locator('#ewCancelPreview').click();await page.locator('[data-ew-section="methods"]').click();
  await h.runCase({label:'engineering.method-list',selector:'.ew-record > strong',expected:n.method+' · v1',owners:['.ew-record','.ew-library-list']});
  await page.locator('[data-ew-edit-method]').first().click();
  await nativeControl(h,'engineering.method-name','#ewField-method-name',n.method);
  await page.locator('#ewField-method-gap').fill('6');await page.locator('#ewPreview').click();
  await wait(page,()=>!document.getElementById('ewReview').hidden&&!!document.querySelector('.ew-diff h3'));
  await h.runCase({label:'engineering.method-preview-title',selector:'.ew-diff > h3',expected:[n.method],owners:['.ew-diff','#ewReview']});
  await h.captureShort('engineering.method-preview',['.ew-record','.ew-record > strong','#ewReview','.ew-diff h3','.ew-data dd']);
  await page.locator('#ewClose').click();
}

async function draftsAndProjectMenu(h,n) {
  const {page}=h;
  await page.evaluate(()=>InfiniteGridWorkspace.create());
  await wait(page,()=>document.getElementById('infiniteGridWorkspace')?.open&&!!document.getElementById('igName'));
  await page.locator('#igName').fill(n.gridDraft);await page.locator('#igClose').click();
  const drafts=await page.evaluate(()=>ReferenceWorkspace.readGridDrafts().drafts.map(d=>({id:d.draftId,name:d.rawForm.igName})));
  const own=drafts.find(d=>d.name===n.gridDraft);assert.ok(own,'raw grid draft must preserve its full original name');
  await page.evaluate(()=>InfiniteGridWorkspace.create());
  await wait(page,()=>document.getElementById('gridDraftChooser')?.open);
  await h.runCase({label:'grid.raw-draft-4096',selector:`#gridDraftChooser [data-draft-id="${own.id}"]`,expected:[n.gridDraft],owners:['#gridDraftChooser']});
  await h.captureShort('grid.raw-draft',['#gridDraftChooser','#gridDraftChooser button']);
  await page.locator('#gridDraftChooser button').filter({hasText:/^取消$/}).click();
  await page.locator('#fileMenuBtn').click();
  await h.runCase({label:'project.file-menu',selector:'#projectName',expected:n.project,owners:['#btnProjectName','#fileMenuPop']});
  await h.captureShort('project.file-menu',['#btnProjectName','#projectName']);await page.evaluate(()=>closeMenus());
  const roundtrip=await page.evaluate(async()=>{
    const before={project:ReferenceWorkspace.context().name,grid:ReferenceWorkspace.readGridDrafts(),assembly:ReferenceWorkspace.getAssemblyDrafts(),engineering:ReferenceWorkspace.getEngineeringDrafts()};
    const bytes=await ReferenceWorkspace.exportBytes();await ReferenceWorkspace.importBytes(bytes,'user-name-layout-drafts.gcanvas');await renderObjects();
    const after={project:ReferenceWorkspace.context().name,grid:ReferenceWorkspace.readGridDrafts(),assembly:ReferenceWorkspace.getAssemblyDrafts(),engineering:ReferenceWorkspace.getEngineeringDrafts()};
    return {before,after};
  });
  // Grid context tokens and refreshed orphan metadata are not name content.
  h.check('USER_NAME_PROJECT_ROUNDTRIP',roundtrip.before.project===roundtrip.after.project,roundtrip);
  h.check('USER_NAME_GRID_DRAFT_ROUNDTRIP',roundtrip.after.grid.drafts.some(d=>d.rawForm.igName===n.gridDraft),{nameStats:h.nameStats(n.gridDraft)});
  h.check('USER_NAME_ASSEMBLY_DRAFT_ROUNDTRIP',roundtrip.after.assembly.some(d=>d.data.name===n.assemblyDraft),{nameStats:h.nameStats(n.assemblyDraft)});
}

async function engineeringDraftBoundaries(h,n) {
  const {page}=h;
  // 160 UTF-16 units is the actual material input's editing boundary. It is a
  // draft boundary, separate from the native published 191-UTF-8-byte name.
  await page.evaluate(()=>EngineeringWorkspace.open({section:'materials'}));
  await wait(page,()=>!!document.getElementById('ewField-material-name')&&document.getElementById('ewStatus').textContent.startsWith('已讀取目前工程。'));
  await page.locator('#ewField-material-name').fill(n.materialUi);
  await nativeControl(h,'engineering.material-ui-name-160','#ewField-material-name',n.materialUi);
  await page.locator('#ewClose').click();
  const uiSaved=await page.evaluate(name=>ReferenceWorkspace.getEngineeringDrafts().some(d=>d.id==='engineering-workspace-material'&&d.data.name===name),n.materialUi);
  h.check('USER_NAME_MATERIAL_UI_DRAFT_160',uiSaved,{nameStats:h.nameStats(n.materialUi),meaning:'未發布表單值；不表示超過原生 191 bytes 的名稱可以發布。'});

  // Imported drafts have no independent name cap. Use the shipping panel
  // draft shape and exact owner id, then spend the remaining 256 KiB record
  // budget on a single repeated token. The minimal 99-byte validator record
  // is intentionally not substituted for this real renderer's form shape.
  const record=await page.evaluate(()=>{
    const data=GeometryApplication.woodworking.materialDraft('panel');data.name='';
    return {id:'engineering-workspace-material',kind:'material',base_ref:null,data,updated_at:'2000-01-01T00:00:00.000Z'};
  });
  const limit=256*1024,overhead=Buffer.byteLength(JSON.stringify(record),'utf8');
  assert.ok(overhead<limit,'real material draft shape leaves room for the name');
  record.data.name=h.name(limit-overhead,'utf8',{short:'可重開的材料草稿',token:token(h.family)});
  const name=record.data.name,recordBytes=Buffer.byteLength(JSON.stringify(record),'utf8');
  const receipt=await page.evaluate(async({record,limit})=>{
    const bytes=value=>new TextEncoder().encode(JSON.stringify(value)).length;
    GeometryProject.validateEngineeringDraft(record);
    const tooLarge=JSON.parse(JSON.stringify(record));
    tooLarge.data.name+='X'.repeat(limit-bytes(tooLarge)+1);
    let oversizedRejected=false,oversizedMessage='';
    try{GeometryProject.validateEngineeringDraft(tooLarge);}catch(error){oversizedRejected=true;oversizedMessage=error.message;}
    if(!oversizedRejected)throw Error('Actual validator accepted an oversized engineering draft');
    ReferenceWorkspace.setEngineeringDraft(record,ReferenceWorkspace.getProjectState().contextToken);
    const exported=await ReferenceWorkspace.exportBytes();
    await ReferenceWorkspace.importBytes(exported,'user-name-layout-large-draft.gcanvas');await renderObjects();
    const saved=ReferenceWorkspace.getEngineeringDrafts().find(d=>d.id===record.id);
    return {roundtripExact:saved?.data.name===record.data.name,recordBytes:bytes(record),
      oversizedBytes:bytes(tooLarge),oversizedRejected,oversizedMessage,projectBytes:exported.length};
  },{record,limit});
  h.check('USER_NAME_ENGINEERING_DRAFT_MAX_ROUNDTRIP',receipt.roundtripExact&&receipt.recordBytes===recordBytes&&receipt.oversizedBytes===limit+1,receipt);
  h.info?.('engineering.raw-draft-budget',{status:'候選 fixture；只有實際執行本段才產生讀回收據',
    source:'真 woodworking.materialDraft panel、真 validateEngineeringDraft、setEngineeringDraft 與 export/import；未複製 HTML',
    family:h.family,recordBudgetBytes:limit,actualShapeOverheadBytes:overhead,nameStats:h.nameStats(name),
    nameSha256:createHash('sha256').update(name).digest('hex'),...receipt});
  await page.evaluate(()=>EngineeringWorkspace.open({section:'materials'}));
  await wait(page,()=>!!document.getElementById('ewField-material-name')&&document.getElementById('ewStatus').textContent.startsWith('已讀取目前工程。'));
  await nativeControl(h,'engineering.raw-draft-record-budget','#ewField-material-name',name);
  await h.captureShort('engineering.raw-draft',['.ew-editor','.ew-form','label:has(> #ewField-material-name)']);
  await page.locator('#ewClose').click();
}

async function runFixtures(h) {
  const {page}=h;
  const n={project:h.name(200,'utf16',{short:'版面專案'}),
    card:h.name(96,'utf8',{short:'尺寸卡',token:token(h.family)}),card2:h.name(96,'utf8',{short:'另一卡',token:token(h.family,true)}),
    field:h.name(96,'utf8',{short:'寬',token:token(h.family)}),field2:h.name(96,'utf8',{short:'長',token:token(h.family,true)}),
    grid:h.name(96,'utf8',{short:'整卡網格',token:token(h.family)}),grid2:h.name(96,'utf8',{short:'逐欄網格',token:token(h.family,true)}),
    rule:h.name(96,'utf8',{short:'接合規則',token:token(h.family)}),binding:h.name(96,'utf8',{short:'角材配置',token:token(h.family,true)}),
    material:h.name(191,'utf8',{short:'板材',token:token(h.family)}),method:h.name(191,'utf8',{short:'排格做法',token:token(h.family,true)}),
    materialUi:h.name(160,'utf16',{short:'表單材料',token:token(h.family)}),
    assemblyDraft:h.name(256,'utf16',{short:'規則草稿',token:token(h.family)}),
    gridDraft:h.name(4096,'utf16',{short:'未完成網格',token:token(h.family)})};
  const roundtrip=await seed(page,n);assert.deepEqual(roundtrip.after,roundtrip.before,'formal names must survive project export/import unchanged');
  h.check('USER_NAME_FORMAL_ROUNDTRIP',true,{bytes:roundtrip.projectBytes,fixture:'real native engineering and assembly transactions'});
  h.info?.('formal-name-roundtrip',{bytes:roundtrip.projectBytes,names:roundtrip.after,fixture:'真原生工程/組構交易建立；exportBytes/importBytes後逐字讀回一致'});
  console.log('USER_NAME_FORMAL_ROUNDTRIP PASS '+JSON.stringify({bytes:roundtrip.projectBytes,cards:roundtrip.after.cards.length,grids:roundtrip.after.grids.length,rules:roundtrip.after.rules.length}));
  for(const [label,run] of [['project-list',projectAndList],['grid',gridSurfaces],['parameter',parameterSurfaces],['assembly',assemblySurfaces],['engineering',engineeringSurfaces],['drafts',draftsAndProjectMenu],['engineering-draft-boundaries',engineeringDraftBoundaries]]){
    try{await run(h,n);}catch(error){h.check('USER_NAME_FIXTURE_'+label,false,{message:error.message,stack:error.stack});console.log('USER_NAME_FIXTURE_ERROR '+label+' '+error.message);}
    finally{await cleanup(page);}
  }
}

module.exports={id:'surfaces',runFixtures};
