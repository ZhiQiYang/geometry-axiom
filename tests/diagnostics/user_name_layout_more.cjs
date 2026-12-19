/* Additional user-name sinks in shipping workspaces. No copied renderer HTML.
 * Native default fixture / references follow cutting_plan_test.js; finish and
 * recipe controls follow panel_fill_workflow_test.js and
 * framing_template_workflow_test.js; cases follow test_rule_case_app_browser.js.
 * StockType, finish and case/transaction names: 96 UTF-8 bytes. Recipe: 160
 * UTF-16 code units. Per-field parser limits are implementation facts, not new
 * axiom rules; only D47 explicitly specifies the StockType byte limit.
 */
'use strict';
const assert=require('node:assert/strict');

async function showFacePane(page){
  if(page.viewportSize().width<=900 && await page.locator('#workspaceToggleRight').getAttribute('aria-expanded')!=='true')
    await page.locator('#workspaceToggleRight').click();
}

// 有空間鋪排時，結果區把逐一完成面的 <summary>（含名稱）換成「完整完成面與宿主來源」JSON（panel-fill-workspace.js:300）；
// 名稱改在該 details 的 <pre>。量真正顯示名稱的位置，不量不含名稱的第一個 summary。
async function finishResultCase(h,label,name){
  const {page}=h,details=page.locator('.pf-results > details[data-pf5-source-details]');
  if(!await details.count()){
    // 「鋪排 # 動作」的 details（data-pf-fill-actions）的 summary 不含名稱，排除。
    await h.runCase({label,selector:'.pf-results > details:not([data-pf-fill-actions]) > summary',expected:name,match:'includes',owners:['.pf-results','[data-pf-workspace]']});
    return;
  }
  await details.evaluate(node=>{node.open=true;});
  await h.runCase({label,selector:'.pf-results > details[data-pf5-source-details] > pre',expected:name,match:'includes',owners:['.pf-results','[data-pf-workspace]']});
  await details.evaluate(node=>{node.open=false;});
}
async function nativeControl(h,{label,selector,expected,option=false,outer,labelText,owners=[]}){
  const actual=await h.page.locator(selector).evaluate((node,option)=>option?[...node.options].map(o=>o.textContent):node.value,option);
  if(option)assert.ok(actual.some(text=>text.includes(expected)),label+' retains its complete option name');
  else assert.equal(actual,expected,label+' retains its complete value');
  h.note(label,'原生單行控制項；完整 value/option 與外容器已量測，控制項內部不能以 CSS 換行。',
    {selector,expected,actual,metrics:await h.measure(selector,{owners})});
  await h.runCase({label:label+' outer container',selector:outer,expected:labelText,match:'includes',owners});
}

module.exports={id:'more',run:async function(h){
  const {page}=h,names={stock:h.name(96,'utf8',{short:'角材原料'}),finish:h.name(96,'utf8',{short:'天花完成面'}),
    finishDraft:h.name(160,'utf16',{short:'未提交完成面'}),recipe:h.name(160,'utf16',{short:'走道骨架配方'}),ruleCase:h.name(96,'utf8',{short:'接合案例'}),
    transaction:h.name(96,'utf8',{short:'案例規則'})};
  const dialogHandler=dialog=>dialog.accept();page.on('dialog',dialogHandler);
  try{
    await page.evaluate(()=>ReferenceWorkspace.newProject());await h.ready();
    const cutting=await page.evaluate(async names=>{
      const response=await apiRequest('default');if(!response.ok)throw Error(JSON.stringify(response));await renderObjects();
      const refs=await apiRequest('references');if(!refs.ok)throw Error(JSON.stringify(refs));
      const timber=refs.timbers.find(t=>t.geometry&&Number.isSafeInteger(t.geometry.surface));
      if(!timber)throw Error('Existing native default fixture has no placed timber');
      const geometry=timber.geometry;
      const sources=(refs.engineeringSources||[]).filter(s=>s.target?.kind==='timber'&&s.target.id===timber.id&&['A','B'].includes(s.target.field));
      if(sources.some(s=>s.terminal?.kind==='material'||s.terminal===null))throw Error('Default timber no longer has literal material dimensions');
      const settings={kerf:3,allowance:0,minRemnant:300,stockTypes:[{key:1,name:names.stock,section:[geometry.A,geometry.B],
        material:null,length:Math.max(6000,geometry.length+100),endTrim:0}],
        remnants:[{key:1,stockType:1,length:1000,headTrim:0,tailTrim:0}],nextStockKey:2,nextRemnantKey:2};
      ReferenceWorkspace.setFeatureAttachment(CuttingSettings.KIND,settings,ReferenceWorkspace.getProjectState().contextToken);
      CuttingWorkspace.open({workspace:ReferenceWorkspace,references:()=>apiRequest('references'),scope:{surface:geometry.surface,ids:[timber.id]}});
      return {timberId:timber.id,surfaceId:geometry.surface,settings};
    },names);
    h.info('more fixture provenance',{method:'真 native default fixture／references；真設定 owner 與裁切求方案；完成面、骨架、案例沿既有控制項。',cutting,
      names:Object.fromEntries(Object.entries(names).map(([key,value])=>[key,h.nameStats(value)]))});
    await page.locator('#cuttingCalculate').click();
    await page.waitForFunction(()=>document.querySelector('#cuttingStatus')?.textContent.startsWith('COMPLETE'),null,{timeout:60000});
    await h.runCase({label:'StockType cutting result heading',selector:'#cuttingPlan h3',expected:names.stock,match:'includes',owners:['#cuttingPlan','#cuttingDialog']});
    await nativeControl(h,{label:'StockType name editor',selector:'#cuttingStocks input[aria-label="名稱"]',expected:names.stock,
      outer:'#cuttingStocks label:has(> input[aria-label="名稱"])',labelText:'名稱',owners:['#cuttingStocks','#cuttingDialog']});
    await nativeControl(h,{label:'StockType remnant source option',selector:'#cuttingRemnants select[aria-label="所屬原材種類"]',expected:names.stock,option:true,
      outer:'#cuttingRemnants label:has(> select[aria-label="所屬原材種類"])',labelText:'所屬原材種類',owners:['#cuttingRemnants','#cuttingDialog']});
    await h.captureShort('cutting short layout',['#cuttingDialog','#cuttingStocks','#cuttingRemnants','#cuttingPlan h3','#cuttingPlan']);
    await page.locator('#cuttingDialog [aria-label="關閉裁切與採購"]').click();

    const surfaceId=await page.evaluate(async()=>{
      const ids=await apiRequest('newid 1'),id=ids.surfaces?.[0];if(!ids.ok||!Number.isSafeInteger(id))throw Error(JSON.stringify(ids));
      const reply=await apiRequest('line surface '+id+' origin 0 0 0 u +x v +y outline 0,0 1680,0 1680,3880 0,3880');
      if(!reply.ok)throw Error(JSON.stringify(reply));await renderObjects();await enterFocus('face',id);fiShowTab('prop');return id;
    });
    await showFacePane(page);
    assert.equal(await page.evaluate(id=>PanelFillWorkspace.open(id),surfaceId),true,'open the actual finish workspace');
    await page.locator('[data-pf-field="name"]').fill(names.finishDraft);
    await nativeControl(h,{label:'finish unsubmitted input160',selector:'[data-pf-field="name"]',expected:names.finishDraft,
      outer:'label:has(> [data-pf-field="name"])',labelText:'完成面名稱',owners:['.pf-form','[data-pf-workspace]']});
    h.info('finish draft boundary',{maximum:160,unit:'UTF-16',scope:'UI原始輸入，尚未保存；正式名稱仍受native96 UTF-8限制。'});
    await page.locator('[data-pf-field="name"]').fill(names.finish);
    for(let i=0;i<3;i++)await page.locator('[data-pf-field="origin.'+i+'"]').fill('0');
    for(const [field,value]of [['U','+X'],['V','+Y'],['N','+Z'],['side','1']])await page.locator('[data-pf-field="'+field+'"]').selectOption(value);
    await page.locator('[data-pf-action="preview"]').click();
    await page.waitForSelector('[data-pf-status="confirmable"]',{timeout:60000});
    await finishResultCase(h,'finish preview result summary',names.finish);
    await h.runCase({label:'finish preview changed-name cell',selector:'[data-pf-definition-impact] [data-pf-field-path="name"] td:last-child',expected:names.finish});
    await page.locator('[data-pf-impact-full]').evaluate(node=>{node.open=true;});
    await h.runCase({label:'finish complete candidate JSON',selector:'[data-pf-impact-after]',expected:names.finish,match:'includes',owners:['[data-pf-impact-full]','[data-pf-workspace]']});
    await page.locator('[data-pf-impact-full]').evaluate(node=>{node.open=false;});
    await page.locator('[data-pf-action="confirm"]').click();
    await page.waitForSelector('[data-pf-status="committed"]',{timeout:60000});
    const savedFinish=await page.evaluate(async id=>(await apiRequest('panel-fill-read')).state.finishSurfaces.find(f=>f.boundaryId===id),surfaceId);
    assert.equal(savedFinish.name,names.finish,'formal native finish name retained exactly');
    await finishResultCase(h,'finish official result summary',names.finish);
    await nativeControl(h,{label:'finish name editor',selector:'[data-pf-field="name"]',expected:names.finish,
      outer:'label:has(> [data-pf-field="name"])',labelText:'完成面名稱',owners:['.pf-form','[data-pf-workspace]']});
    await nativeControl(h,{label:'finish source option',selector:'[data-pf-field="selectFinish"]',expected:names.finish,option:true,
      outer:'label:has(> [data-pf-field="selectFinish"])',labelText:'完成面',owners:['.pf-form','[data-pf-workspace]']});
    await h.captureShort('finish short layout',['[data-pf-workspace]','.pf-results > details > summary','label:has(> [data-pf-field="name"])']);
    await page.locator('[data-pf-action="close"]').click();

    assert.equal(await page.evaluate(id=>FramingWorkspace.open(id,null,'framing'),surfaceId),true,'open the actual framing workspace');
    await page.locator('[data-ft-field="name"]').fill(names.recipe);
    await page.locator('[data-ft-action="save"]').click();
    await page.waitForFunction(name=>ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name===name),names.recipe);
    await nativeControl(h,{label:'framing recipe name editor',selector:'[data-ft-field="name"]',expected:names.recipe,
      outer:'label:has(> [data-ft-field="name"])',labelText:'配方名稱',owners:['[data-ft-workspace]']});
    await nativeControl(h,{label:'framing recipe source option',selector:'[data-ft-field="recipe"]',expected:names.recipe,option:true,
      outer:'label:has(> [data-ft-field="recipe"])',labelText:'專案配方',owners:['[data-ft-workspace]']});
    await h.captureShort('framing short layout',['[data-ft-workspace]','label:has(> [data-ft-field="name"])','label:has(> [data-ft-field="recipe"])']);
    await page.locator('[data-ft-action="close"]').click();

    await page.evaluate(async()=>{closePanels();await AssemblyWorkspace.open();});
    await page.locator('#asmCases').click();await page.locator('[data-rcw="run"]').waitFor({timeout:60000});
    const selectedCase=await page.locator('[data-case-id][aria-current="true"]').getAttribute('data-case-id');
    assert.ok(selectedCase,'the actual finite case catalog has a selected case');
    await page.locator('[data-rcw="edit"] input[name="label"]').fill(names.ruleCase);
    await page.locator('[data-rcw="edit"] input[name="transactionName"]').fill(names.transaction);
    await page.locator('[data-rcw="edit"] button[type="submit"]').click();
    await page.waitForFunction(name=>document.querySelector('[data-rcw="selected-title"]')?.textContent===name,names.ruleCase,{timeout:60000});
    await h.runCase({label:'rule case navigation name',selector:'[data-case-id="'+selectedCase+'"]',expected:names.ruleCase,match:'includes',owners:['.rcw-grid','#asmCasePanel','#assemblyWorkspace']});
    await h.runCase({label:'rule case selected heading',selector:'[data-rcw="selected-title"]',expected:names.ruleCase,owners:['.rcw-grid','#asmCasePanel','#assemblyWorkspace']});
    await nativeControl(h,{label:'rule case label editor',selector:'[data-rcw="edit"] input[name="label"]',expected:names.ruleCase,
      outer:'[data-rcw="edit"] label:has(> input[name="label"])',labelText:'案例名稱',owners:['.rcw-grid','#assemblyWorkspace']});
    await nativeControl(h,{label:'rule case transaction-name editor',selector:'[data-rcw="edit"] input[name="transactionName"]',expected:names.transaction,
      outer:'[data-rcw="edit"] label:has(> input[name="transactionName"])',labelText:'交易記錄名稱',owners:['.rcw-grid','#assemblyWorkspace']});
    const inputDetails='.rcw-grid > section > details:first-of-type';
    await page.locator(inputDetails).evaluate(node=>{node.open=true;});
    await h.runCase({label:'rule case transaction source JSON',selector:inputDetails+' > pre',expected:names.transaction,match:'includes',owners:['.rcw-grid','#assemblyWorkspace']});
    await h.captureShort('rule-case short layout',['.rcw-grid','[data-rcw="selected-title"]','[data-case-id="'+selectedCase+'"]','[data-rcw="edit"]']);
    await page.locator('[data-rcw="retain"]').click();
    await page.waitForFunction(name=>ReferenceWorkspace.readFeatureAttachment(GeometryProject.Features.Cases.KIND)?.definitions.some(d=>d.label===name),names.ruleCase,{timeout:60000});
    await page.locator('[data-rcw="run"]').waitFor({timeout:60000});
    await page.locator('#asmClose').click();
    const roundtrip=await page.evaluate(async()=>{
      const names=async()=>({stocks:ReferenceWorkspace.readFeatureAttachment(CuttingSettings.KIND).stockTypes.map(r=>[r.key,r.name]),
        recipes:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND).recipes.map(r=>[r.id,r.name]),
        finishes:(await apiRequest('panel-fill-read')).state.finishSurfaces.map(r=>[r.id,r.name]),
        cases:ReferenceWorkspace.readFeatureAttachment(GeometryProject.Features.Cases.KIND).definitions.map(d=>[d.caseId,d.label,d.input.transaction[0].value.name])});
      const before=await names(),bytes=await ReferenceWorkspace.exportBytes();
      await ReferenceWorkspace.importBytes(bytes,'additional-name-roundtrip.gcanvas');await renderObjects();
      return {before,after:await names(),bytes:bytes.length};
    });
    assert.deepEqual(roundtrip.after,roundtrip.before,'saved StockType/finish/recipe/case names survive a true project reopen');
    assert.ok(roundtrip.after.stocks.some(([,name])=>name===names.stock));
    assert.ok(roundtrip.after.finishes.some(([,name])=>name===names.finish));
    assert.ok(roundtrip.after.recipes.some(([,name])=>name===names.recipe));
    assert.ok(roundtrip.after.cases.some(([,label,name])=>label===names.ruleCase&&name===names.transaction));
    h.info('more full-name project roundtrip',roundtrip);
  }finally{page.off('dialog',dialogHandler);}
}};
