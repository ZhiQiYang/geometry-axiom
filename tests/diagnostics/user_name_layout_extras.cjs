/* Additional real App renderers: documents/cases, scenario labels, named specs,
 * and definition-import names. Loaded by user_name_layout_browser.cjs.
 * File.name has no application cap: its 4096-unit sample is explicitly stress,
 * not a claimed maximum. JSON title/caption cases fill the actual shared 4 MiB
 * manifest budget while holding all other fields fixed. No HTML is fabricated.
 */
'use strict';
const assert = require('node:assert/strict');
const bytes = value => Buffer.byteLength(JSON.stringify(value), 'utf8');
const tokenFor = family => ({ascii:'M',cjk:'漢',emoji:'😀'})[family] || 'M';

async function part(h, label, action) {
  try { await action(); }
  catch (error) { h.check('USER_NAME_FIXTURE_' + label, false, error.stack || error.message); }
}
// 匯入對話框在預覽或釋放 token 進行中（busy）會忽略「關閉」；只按一次會碰到這個競態。
// 仍走產品自己的關閉鈕，重按到對話框真的關上為止，不直接 close()。
async function closeDefinitionImport(page) {
  await page.waitForFunction(()=>{
    const dialog=document.getElementById('definitionImportDialog');
    if(dialog.open)document.getElementById('definitionImportClose').click();
    return !dialog.open;
  },null,{timeout:30000,polling:500});
}
async function closeDialogs(page) {
  await page.evaluate(() => {
    if(document.getElementById('documentsDialog')?.open)window.Documents?.close();
    if(document.getElementById('datum-manager')?.open)document.getElementById('datum-close').click();
    if(document.getElementById('scenarioDialog')?.open)document.querySelector('[data-scenario-close]').click();
    closeMenus(); closePanels();
  });
  if(await page.locator('#definitionImportDialog').isVisible())await closeDefinitionImport(page);
  const pending=await page.evaluate(()=>[...document.querySelectorAll('dialog[open]')].map(node=>node.id));
  assert.deepEqual(pending,[],'fixture must close through each actual owner, not force-close a pending dialog');
}
async function line(page, command) {
  const result = await page.evaluate(async command => {
    let result = await api('line ' + command);
    if (result.preview) {
      if (!result.preview.valid) throw Error(JSON.stringify(result));
      result = await api('line confirm ' + result.preview.token);
    }
    if (!result.ok) throw Error(JSON.stringify(result));
    return result;
  }, command);
  return result;
}
async function documents(h) {
  const {page} = h;
  const name = h.name(4093, 'utf16', {short:'閱讀範例'}) + '.md';
  await page.evaluate(() => Documents.open());
  await page.locator('#documentsFile').setInputFiles({name, mimeType:'text/markdown', buffer:Buffer.from('# 範例\n內容\n')});
  await page.waitForFunction(name => document.getElementById('documentsTitle').textContent === name, name);
  await h.runCase({label:'documents.filename', selector:'#documentsTitle', expected:name});
  await h.captureShort('documents.header', ['.documents-header','.documents-header *']);
  h.note('documents.filename-unbounded', 'File.name 未設應用層上限；4096 UTF-16 壓力案例不代表各作業系統最長檔名。', {utf16:name.length});
  await page.evaluate(() => Documents.close());
}
function manifest() {
  return {schema_version:'1.0',cases:[{schema_version:'1.0',id:'case-a',title:'短案例',
    assets:[{id:'asset-a',kind:'plan',path:'asset.png',caption:'短圖說'}]}]};
}
function budgetName(h, value, set) {
  set('');
  const budget = 4 * 1024 * 1024 - bytes(value);
  const name = h.name(budget, 'utf8', {short:'短名稱'});
  set(name);
  assert.ok(bytes(value) <= 4 * 1024 * 1024);
  if (h.family !== 'short') {
    set(name + tokenFor(h.family));
    assert.ok(bytes(value) > 4 * 1024 * 1024, 'next character must exceed the shared manifest budget');
    set(name);
  }
  return name;
}
async function importCases(h, value, folder='cases') {
  const accepted = await h.page.evaluate(async ({text,folder}) => {
    const file = new File([text], 'case_index.json', {type:'application/json'});
    Object.defineProperty(file, 'webkitRelativePath', {value:folder + '/case_index.json'});
    return DocumentCases.importFiles([file]);
  }, {text:JSON.stringify(value),folder});
  assert.equal(accepted, true, 'real DocumentCases importer must admit the fixture');
}
async function cases(h) {
  const {page} = h;
  await page.evaluate(() => Documents.open());
  await page.locator('#documentsCases').click();
  let value = manifest();
  const id = h.name(200,'utf16',{short:'案例甲'}), assetId = h.name(200,'utf16',{short:'素材甲'});
  value.cases[0].id=id; value.cases[0].assets[0].id=assetId;
  // The real renderer uses the full asset ID as its caption when no caption is supplied.
  delete value.cases[0].assets[0].caption;
  const folder=h.name(2032,'utf16',{short:'案例資料'});
  await importCases(h,value,folder);
  await h.runCase({label:'cases.identifier-list',selector:'.doc-case-list-item .doc-case-eyebrow',expected:id});
  await h.runCase({label:'cases.identifier-heading',selector:'.doc-case-case-heading .doc-case-eyebrow',expected:id,match:'includes'});
  await h.runCase({label:'cases.folder-status',selector:'.doc-case-status',expected:folder,match:'includes'});
  for(const [index,label] of [[1,'A'],[2,'B']]){
    const pane=`.doc-case-compare > .doc-case-pane:nth-child(${index})`;
    await h.runCase({label:'cases.asset-identifier-caption-'+label,selector:pane+' .doc-case-caption',expected:assetId});
    const selector=pane+' .doc-case-asset';
    const actual=await page.locator(selector).evaluate(node=>({value:node.value,selected:node.selectedOptions[0]?.textContent}));
    assert.equal(actual.value,assetId);assert.ok(actual.selected.includes(assetId),'native option keeps the complete 200-unit ID');
    h.note('cases.asset-native-select-'+label,'原生單行select；完整選項與外框已量測，內文全名換行仍未查證。',
      {selector,expected:assetId,actual,metrics:await h.measure(selector,{owners:[pane+' .doc-case-pane-controls',pane]})});
    await h.runCase({label:'cases.asset-selector-outer-'+label,selector:pane+' .doc-case-pane-controls',expected:label,match:'includes'});
  }
  await h.captureShort('cases.base-layout',['.doc-case-header','.doc-case-status','.doc-case-list-item','.doc-case-case-heading','.doc-case-pane-controls']);
  value=manifest();
  const title=budgetName(h,value,name=>{value.cases[0].title=name;});
  h.info('cases.title-shared-budget',{manifestBytes:bytes(value),limit:4*1024*1024});
  await importCases(h,value);
  await h.runCase({label:'cases.max-title-list',selector:'.doc-case-list-item strong',expected:title});
  await h.runCase({label:'cases.max-title-heading',selector:'.doc-case-case-heading h3',expected:title});
  await h.captureShort('cases.title-layout',['.doc-case-list-item','.doc-case-list-item strong','.doc-case-case-heading','.doc-case-case-heading h3']);
  value=manifest();
  const caption=budgetName(h,value,name=>{value.cases[0].assets[0].caption=name;});
  h.info('cases.caption-shared-budget',{manifestBytes:bytes(value),limit:4*1024*1024});
  await importCases(h,value);
  for(const [index,label] of [[1,'A'],[2,'B']]){
    const pane=`.doc-case-compare > .doc-case-pane:nth-child(${index})`;
    await h.runCase({label:'cases.max-caption-'+label,selector:pane+' .doc-case-caption',expected:caption});
    const selector=pane+' .doc-case-asset',selected=await page.locator(selector).evaluate(node=>node.selectedOptions[0]?.textContent);
    assert.ok(selected.includes(caption),'native caption option keeps its complete admitted text');
    h.note('cases.caption-native-select-'+label,'素材選單為原生單行select；已查完整選項，內文全名換行仍未查證。',
      {selector,expected:caption,selected,metrics:await h.measure(selector,{owners:[pane]})});
    await h.runCase({label:'cases.caption-selector-outer-'+label,selector:pane+' .doc-case-pane-controls',expected:label,match:'includes'});
  }
  await h.captureShort('cases.caption-layout',['.doc-case-pane-controls','.doc-case-caption']);
  value=manifest();
  const path=h.name(2044,'utf16',{short:'圖像'})+'.png';value.cases[0].assets[0].path=path;
  await importCases(h,value);
  for(const detail of await page.locator('.doc-case-asset-evidence').all())await detail.locator('summary').click();
  const pathSelectors=await page.evaluate(path=>{
    return [...document.querySelectorAll('.doc-case-asset-evidence dd')].filter(n=>n.textContent===path).map((node,index)=>{
      node.dataset.nameLayoutPath=String(index);return '[data-name-layout-path="'+index+'"]';
    });
  },path);
  assert.equal(pathSelectors.length,4,'both actual panes show the original and viewed asset paths');
  for(const [index,selector] of pathSelectors.entries())await h.runCase({label:'cases.asset-path-'+index,selector,expected:path});
  for(const [index,label] of [[1,'A'],[2,'B']])await h.runCase({label:'cases.asset-missing-path-'+label,
    selector:`.doc-case-compare > .doc-case-pane:nth-child(${index}) .doc-case-image-message`,expected:path,match:'includes'});
  await h.captureShort('cases.path-layout',['.doc-case-image-message','.doc-case-asset-evidence','.doc-case-asset-evidence dd']);
  h.info('cases.fixture-provenance','經真 File／DocumentCases.importFiles；相對資料夾名稱由測試 File 屬性提供，素材缺檔提示沿原 renderer，不宣稱真 OS 檔案挑選器。');
  await page.evaluate(() => Documents.close());
}
async function specsAndImport(h) {
  const {page}=h, spec=h.name(95,'utf8',{short:'木寬'}), name=h.name(96,'utf8',{short:'框架甲'});
  await line(page,'spec '+spec+' 27');
  const datumId=await page.evaluate(async()=>{const ids=await apiRequest('newid');if(!ids.ok)throw Error(JSON.stringify(ids));return ids.datum;});
  await line(page,'datum '+datumId+' z spec:'+spec);
  await page.evaluate(() => openDatumManager());
  await h.runCase({label:'spec.datum-row',selector:'#datum-list .datum-row > span',expected:spec,match:'includes'});
  await h.captureShort('spec.datum-layout',['#datum-manager .datum-heading','#datum-list .datum-row','#datum-list .datum-row *']);
  await page.locator('#datum-close').click();
  const source=await page.evaluate(async ({name,spec})=>{
    const state=await apiRequest('assembly-read'),ids=await apiRequest('newid');
    if(!state.ok||!ids.ok)throw Error(JSON.stringify({state,ids}));
    const rule={id:ids.assemblyRule,version:1,name,slots:[{id:1,name}],members:[{id:1,slotId:1},{id:2,slotId:1}],
      joints:[{id:1,kind:'end-to-side',scope:'name-layout',terminatedMember:2,targetMember:1,end:'start',side:'+u',dir:'u'}]};
    const binding={id:ids.assemblyBinding,name,rule:{id:rule.id,version:1},slots:[{slotId:1,A:{kind:'spec',name:spec},B:{kind:'literal',value:33},contactFace:'A',orientation:'B'}]};
    const response=await fetch('/assembly/preview',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({schema:'assembly-transaction/1',expectedRevision:state.revision,operations:[{op:'publish-rule',value:rule},{op:'put-binding',value:binding}]})});
    const preview=await response.json();if(!preview.ok||!preview.preview?.valid)throw Error(JSON.stringify(preview));
    const done=await api('assembly-confirm '+preview.preview.token);if(!done.ok)throw Error(JSON.stringify(done));
    return Array.from(await ReferenceWorkspace.exportBytes());
  },{name,spec});
  const filename=h.name(4088,'utf16',{short:'定義來源'})+'.gcanvas';
  await page.locator('#definitionImportFile').setInputFiles({name:filename,mimeType:'application/octet-stream',buffer:Buffer.from(source)});
  await page.locator('#definitionImportDialog').waitFor({state:'visible'});
  await h.runCase({label:'import.filename',selector:'#definitionImportSource',expected:filename});
  await h.runCase({label:'import.rule-label',selector:'#definitionImportRules label',expected:name,match:'includes'});
  await h.runCase({label:'import.binding-label',selector:'#definitionImportBindings label',expected:name,match:'includes'});
  await page.locator('#definitionImportBindings input').first().check();
  await page.locator('#definitionImportPreview').click();
  await page.locator('#definitionImportNames legend').first().waitFor();
  await h.runCase({label:'import.spec-conflict',selector:'#definitionImportNames legend',expected:spec});
  await h.captureShort('import.layout',['#definitionImportSource','#definitionImportRules','#definitionImportBindings','#definitionImportNames','#definitionImportNames legend']);
  h.note('import.filename-unbounded','外部專案 File.name 沒有應用層 cap；本組4096單位是壓力值。');
  await closeDefinitionImport(page);
}
async function scenarios(h) {
  const {page}=h, first=h.name(200,'utf16',{short:'方案甲'}),second=h.name(200,'utf16',{
    short:'方案乙',token:({ascii:'B',cjk:'乙',emoji:'🧱'})[h.family]});
  await page.evaluate(() => ScenarioWorkspace.open());
  await page.locator('#scenarioName').fill(first);assert.equal(await page.locator('#scenarioName').inputValue(),first);
  await page.locator('#scenarioCapture').click();
  await page.waitForFunction(()=>ReferenceWorkspace.readScenarioCatalog().catalog?.scenarios.length===1&&!document.getElementById('scenarioCapture').disabled);
  await page.locator('[data-scenario-close]').click();
  await line(page,'spec layoutDifference 28');
  await page.evaluate(() => ScenarioWorkspace.open());
  await page.locator('#scenarioName').fill(second);assert.equal(await page.locator('#scenarioName').inputValue(),second);
  await page.locator('#scenarioCapture').click();
  await page.waitForFunction(()=>ReferenceWorkspace.readScenarioCatalog().catalog?.scenarios.length===2&&!document.getElementById('scenarioCapture').disabled);
  const labels=await page.evaluate(()=>ReferenceWorkspace.readScenarioCatalog().catalog.scenarios.map(s=>({id:s.scenarioId,label:s.label})));
  assert.deepEqual(labels.map(x=>x.label),[first,second]);
  await page.locator('#scenarioBefore').selectOption(labels[0].id);await page.locator('#scenarioAfter').selectOption(labels[1].id);
  await page.locator('#scenarioCompare').click();await page.locator('.scenario-diff-columns h3').first().waitFor();
  await h.runCase({label:'scenario.before-label',selector:'.scenario-diff-columns > section:first-child h3',expected:first});
  await h.runCase({label:'scenario.after-label',selector:'.scenario-diff-columns > section:last-child h3',expected:second});
  await h.captureShort('scenario.compare-layout',['.scenario-diff-columns','.scenario-diff-columns h3']);
  await page.locator('#scenarioEdit').click();
  await page.waitForFunction(()=>document.getElementById('scenarioEditorDialog').open&&
    !document.getElementById('scenarioFinishEdit').disabled&&!document.getElementById('scenarioEditorFrame').inert,null,{timeout:60000});
  await h.runCase({label:'scenario.editor-title',selector:'#scenarioEditorTitle',expected:second,match:'includes'});
  await h.captureShort('scenario.editor-header',['#scenarioEditorDialog > header','#scenarioEditorDialog > header *']);
  await page.locator('#scenarioCancelEdit').click();
  await page.waitForFunction(()=>!document.getElementById('scenarioEditorDialog').open);
  assert.equal(await page.evaluate(()=>ReferenceWorkspace.readScenarioEditorTicket()),null,'normal fixture closes its own editor ticket');
  h.note('scenario.interrupted-status','隔離試改中斷的保留狀態需受控故障注入；這個 fixture 未查證該分支。');
}
module.exports={id:'extras',async run(h){
  let newProjectPrompt=null;
  const acceptNewProject=async dialog=>{
    newProjectPrompt=dialog.message();
    if(dialog.type()==='confirm'&&newProjectPrompt.startsWith('建立一份空白新專案'))await dialog.accept();else await dialog.dismiss();
  };
  h.page.once('dialog',acceptNewProject);
  try{
    assert.equal(await h.page.evaluate(()=>ReferenceWorkspace.newProject()),true,'fresh extra fixture project must be created');
    assert.match(newProjectPrompt||'',/^建立一份空白新專案/);
  }finally{h.page.off('dialog',acceptNewProject);}
  await h.ready();
  h.info('extras.fixture-provenance','全新browser context內先由真newProject建立專案；確認只限本fixture的新建提示。檔案均以File載入真renderer；沒有複製HTML。');
  for(const [label,fn] of [['documents',documents],['cases',cases],['spec-import',specsAndImport],['scenarios',scenarios]]){
    await part(h,label,async()=>{await closeDialogs(h.page);await fn(h);});
  }
}};
