'use strict';
/* #550 真 App 輔助工作畫面：文件／案例、完整方案（含 iframe）、
 * 定義匯入、規則案例。只新增清查測試，不更換原生、render 或產品事件。
 * 請用 run_dom_id_audit.py 配給獨占服務。每個功能各用新 context，
 * 前置失敗記 blocked，其他功能照走；iframe 各自盤點 Document，
 * 不把不同 Document 中合法重用的 id 說成同一 DOM 的重複。
 */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const ROOT=path.resolve(process.env.GEOMETRY_REPO||path.join(__dirname,'../..'));
const URL_=process.env.GEOMETRY_TEST_URL;
const OUT=path.resolve(process.env.GEOMETRY_DOM_AUDIT_OUT||'/tmp/auxiliary-dom-id-'+process.pid);
if(!URL_||OUT===ROOT||OUT.startsWith(ROOT+path.sep))throw Error('須用專用 URL 與 repo 外輸出');
fs.mkdirSync(OUT,{recursive:true});
const hash=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const report={head:execFileSync('git',['rev-parse','HEAD'],{cwd:ROOT,encoding:'utf8'}).trim(),root:ROOT,url:URL_,started:new Date().toISOString(),testSHA256:hash(__filename),snapshots:[],assertions:[],errors:[],dialogs:[],blocked:[]};
let browser,page,label='啟動';
const wait=(fn,arg,frame=page)=>frame.waitForFunction(fn,arg,{timeout:20000});
async function ready(frame=page){await wait(()=>typeof connection!=='undefined'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group,null,frame);await frame.waitForTimeout(120);}
async function directoryChooserWindow(){
  // Chromium 158 checks the desktop top-level window against 400x300 even for
  // CDP directory enumeration. Keep the audited CSS/visual viewport unchanged;
  // give the native chooser a sufficiently large desktop window.
  const requested=page.viewportSize(),session=await page.context().newCDPSession(page);
  const viewport=()=>page.evaluate(()=>({innerWidth,innerHeight,visualViewport:window.visualViewport?{
    width:visualViewport.width,height:visualViewport.height,scale:visualViewport.scale,
    offsetLeft:visualViewport.offsetLeft,offsetTop:visualViewport.offsetTop}:null}));
  const receipt={requested};
  try{
    receipt.before={window:await session.send('Browser.getWindowForTarget'),viewport:await viewport()};
    const {windowId,bounds}=receipt.before.window;
    if(bounds.width<400||bounds.height<300)await session.send('Browser.setWindowBounds',{
      windowId,bounds:{width:Math.max(1400,bounds.width),height:Math.max(900,bounds.height)}});
    receipt.after={window:await session.send('Browser.getWindowForTarget'),viewport:await viewport()};
  }finally{await session.detach();}
  const sameSize=value=>requested&&value.innerWidth===requested.width&&value.innerHeight===requested.height;
  const before=receipt.before.viewport,after=receipt.after.viewport;
  if(!sameSize(before)||!sameSize(after)||!before.visualViewport||
      JSON.stringify(before.visualViewport)!==JSON.stringify(after.visualViewport))
    throw Error('DIRECTORY_CHOOSER_CHANGED_AUDIT_VIEWPORT '+JSON.stringify(receipt));
  const bounds=receipt.after.window.bounds;
  if(bounds.width<400||bounds.height<300)throw Error('DIRECTORY_CHOOSER_WINDOW_TOO_SMALL '+JSON.stringify(receipt));
  console.log('CASE_FOLDER_WINDOW '+JSON.stringify({label,...receipt}));return receipt;
}
async function lesson(frame=page,expectParameter=false){
  // The parameter action may finish before its asynchronous render mounts this
  // lesson. Wait for that known UI state before deciding whether to dismiss it.
  if(expectParameter)await frame.locator('#paramGridLesson').waitFor({state:'visible',timeout:20000});
  for(const selector of ['#paramGridLessonClose','.guidance-dismiss']){const e=frame.locator(selector);for(let n=0;n<3&&await e.first().isVisible();n++)await e.first().click();}
  const button=frame.getByRole('button',{name:'知道了',exact:true});if(await button.first().isVisible())await button.first().click();
  if(expectParameter)await frame.locator('#paramGridLesson.is-collapsed').waitFor({state:'visible',timeout:20000});
}
async function reveal(control){const a=control.locator('xpath=ancestor::details');for(let i=(await a.count())-1;i>=0;i--){const d=a.nth(i);if(!await d.evaluate(e=>e.open))await d.locator(':scope > summary').click();}}
async function click(selector,frame=page){const e=typeof selector==='string'?frame.locator(selector).first():selector;await reveal(e);await e.click();await ready(frame);}
async function fill(selector,value,frame=page){const e=frame.locator(selector).first();await reveal(e);await e.fill(value);}
async function menu(selector){await click('#fileMenuBtn');await click(selector);}
async function reset(){await menu('#btnNewProject');await wait(()=>oc.faces.length===0);await lesson();}
function check(name,actual,expected){const ok=JSON.stringify(actual)===JSON.stringify(expected);report.assertions.push({label,name,ok,actual,expected});console.log((ok?'PASS ':'FAIL ')+label+' '+name+' '+JSON.stringify({actual,expected}));}
async function inventory(state,scope='body',frame=page){
  const snapshot=await frame.evaluate(scope=>{
    const host=document.querySelector(scope);if(!host)throw Error('沒有清查範圍 '+scope);
    const describe=e=>{const r=e.getBoundingClientRect();return {tag:e.tagName,dialog:e.closest('dialog')?.id||'',value:'value'in e?e.value:null,disabled:'disabled'in e?e.disabled:null,visible:e.checkVisibility?e.checkVisibility():!!(r.width&&r.height),closedDetails:[...function*(n){for(;n;n=n.parentElement)yield n;}(e.parentElement)].filter(n=>n.tagName==='DETAILS'&&!n.open).map(n=>n.id||n.querySelector(':scope > summary')?.textContent)};};
    const collect=root=>{const map=new Map();for(const e of root.querySelectorAll('[id]')){if(!map.has(e.id))map.set(e.id,[]);map.get(e.id).push(describe(e));}return [...map].filter(([,nodes])=>nodes.length>1).map(([id,nodes])=>({id,nodes}));};
    return {url:location.href,viewport:{width:innerWidth,height:innerHeight},scope,scopeDuplicates:collect(host),globalDuplicates:collect(document),openDialogs:[...document.querySelectorAll('dialog[open]')].map(e=>e.id),status:[...host.querySelectorAll('[role="status"]')].map(e=>e.textContent)};
  },scope);
  report.snapshots.push({label,state,...snapshot});
  console.log('INVENTORY '+label+' '+state+' scope='+JSON.stringify(snapshot.scopeDuplicates.map(g=>g.id))+' global='+JSON.stringify(snapshot.globalDuplicates.map(g=>g.id)));
  check('AUX_UNIQUE_'+state,snapshot.scopeDuplicates.map(g=>g.id),[]);
  const basename=label+'-'+state;fs.writeFileSync(path.join(OUT,basename+'.json'),JSON.stringify(snapshot,null,2)+'\n');
  await page.screenshot({path:path.join(OUT,basename+'.png')});return snapshot;
}
async function scenario(viewport,name,fn){
  label=viewport.width+'x'+viewport.height+'-'+name;
  const context=await browser.newContext({viewport,acceptDownloads:true});
  // 定義匯入夾具的保存沿用既有下載 fallback，真 UI、真 ZIP 與真下載事件；
  // 只宣告此測試瀏覽器沒有 OS picker，不偽造寫檔成功或任何內容。
  if(name==='definition-import')await context.addInitScript(()=>Object.defineProperty(window,'showSaveFilePicker',{value:undefined,configurable:true}));
  page=await context.newPage();
  page.on('pageerror',e=>report.errors.push({label,error:String(e)}));
  page.on('dialog',async d=>{report.dialogs.push({label,type:d.type(),message:d.message()});await d.accept(d.type()==='prompt'?'DOM 檢查':undefined);});
  try{await page.goto(URL_);await ready();await reset();await fn();}
  catch(e){report.blocked.push({label,lastState:report.snapshots.filter(s=>s.label===label).at(-1)?.state||'startup',error:String(e.stack||e)});console.log('BLOCKED '+label+' '+String(e.stack||e));await page.screenshot({path:path.join(OUT,label+'-blocked.png')}).catch(()=>{});}
  finally{await context.close();}
}
async function newParameter(frame=page){
  await click(await frame.evaluate(()=>innerWidth<=900)?'#mobileCreateObject':'#btnCreateObject',frame);
  await click('#btnNewParameter',frame);await lesson(frame,true);
  await fill('#paramName','DOM 方案參數',frame);await fill('#paramFields [data-input]','200',frame);
  await click('#paramPreview',frame);await wait(()=>!document.getElementById('paramConfirm').disabled,null,frame);
  await click('#paramConfirm',frame);await wait(()=>!ParameterUI.pending,null,frame);
}
async function openScenarios(){await click('#projectInfoButton');await click('#scenarioOpen');await wait(()=>document.getElementById('scenarioDialog').open);}
async function documents(){
  await menu('#btnDocuments');await wait(()=>document.getElementById('documentsDialog').open);
  await inventory('library-empty-query','#documentsDialog');
  await fill('#documentsSearch','不存在的測試文件');await inventory('library-no-results','#documentsDialog');await fill('#documentsSearch','');
  for(const id of ['finish','vision','guide','engineering']){
    await click('[data-document-id="'+id+'"]');await wait(()=>!!document.querySelector('#documentsArticle h1'));
    await inventory('builtin-'+id,'#documentsDialog');await click('#documentsBack');
  }
  const choice=page.waitForEvent('filechooser');await click('#documentsOpen');
  await(await choice).setFiles({name:'dom-audit.md',mimeType:'text/markdown',buffer:Buffer.from('# 重複標題\n\n## 重複標題\n\n檢查文字\n\n## 重複標題\n\n檢查文字\n')});
  await wait(()=>document.querySelectorAll('#documentsArticle h2').length===2);
  await click('#documentsFindToggle');await fill('#documentsFind','檢查');await click('#documentsSettingsToggle');
  await inventory('local-markdown-find-settings','#documentsDialog');await click('#documentsBack');
  const pdf=require(path.join(ROOT,'tests/reference_pdf_fixture.js'))();
  const choosingPDF=page.waitForEvent('filechooser');await click('#documentsOpen');
  await(await choosingPDF).setFiles({name:'dom-audit.pdf',mimeType:'application/pdf',buffer:pdf});
  await wait(()=>!!document.querySelector('#documentsArticle canvas')&&!!document.querySelector('.documents-pdf-text'));
  await inventory('pdf-page-1','#documentsDialog');await click('#documentsPdfNext');
  await wait(()=>document.getElementById('documentsPdfPage').value==='2'&&document.querySelector('.documents-pdf-text')?.textContent.includes('L shape'));
  await inventory('pdf-page-2','#documentsDialog');await click('#documentsBack');
  await click('#documentsCases');await wait(()=>!!document.querySelector('.doc-case-root'));
  await inventory('cases-empty','#documentsDialog');
  const bundle=path.join(OUT,'authored-case-bundle');fs.mkdirSync(path.join(bundle,'cases','D001'),{recursive:true});
  // 自撰 PNG 由瀏覽器離屏畫布編碼；不改 App DOM 或原生來源。
  const png=Buffer.from(await page.evaluate(async()=>{const canvas=new OffscreenCanvas(32,32),g=canvas.getContext('2d');g.fillStyle='white';g.fillRect(0,0,32,32);g.strokeStyle='black';g.strokeRect(4,4,24,24);return Array.from(new Uint8Array(await(await canvas.convertToBlob({type:'image/png'})).arrayBuffer()));}));
  fs.writeFileSync(path.join(bundle,'cases/D001/plan.png'),png);
  fs.writeFileSync(path.join(bundle,'case_index.json'),JSON.stringify([{schema_version:'1.0',id:'D001',title:'自撰 DOM 案例',source_url:'https://example.invalid/no-fetch',license:'Self-authored',assets:[{id:'D001_A01',kind:'plan',path:'cases/D001/plan.png',caption:'像素測試',pixels:[32,32]}]}]));
  const folderInput=await page.locator('.doc-case-root input[webkitdirectory]').elementHandle();
  const folderReceipt={label,bundle,events:[],warnings:[]};
  folderReceipt.window=await directoryChooserWindow();
  const recordFolderEvent=message=>{
    if(message.type()==='warning'&&message.text().includes('File chooser')){
      folderReceipt.warnings.push(message.text());console.log('CASE_FOLDER_WARNING '+JSON.stringify({label,message:message.text()}));return;
    }
    if(!message.text().startsWith('CASE_FOLDER_EVENT '))return;
    const event=JSON.parse(message.text().slice('CASE_FOLDER_EVENT '.length));
    folderReceipt.events.push(event);console.log('CASE_FOLDER_EVENT '+JSON.stringify({label,...event}));
  };
  page.on('console',recordFolderEvent);
  folderReceipt.before=await folderInput.evaluate(input=>{
    const dialog=input.closest('dialog');
    const state=()=>({connected:input.isConnected,dialogOpen:dialog?.open,files:[...input.files].map(file=>({name:file.name,path:file.webkitRelativePath,size:file.size}))});
    for(const type of ['input','change','cancel','close'])document.addEventListener(type,event=>{
      if(event.target===input||event.target===dialog)console.log('CASE_FOLDER_EVENT '+JSON.stringify({event:event.type,
        target:event.target===input?'folder-input':'dialog',trusted:event.isTrusted,...state()}));
    },true);
    return state();
  });
  try{
    const choosingFolder=page.waitForEvent('filechooser');await click(page.getByRole('button',{name:'開啟案例資料夾',exact:true}));
    const folderChoice=await choosingFolder;
    folderReceipt.chooser=await folderChoice.element().evaluate(input=>({connected:input.isConnected,dialogOpen:input.closest('dialog')?.open,
      sameInput:input===document.querySelector('.doc-case-root input[webkitdirectory]'),directory:input.webkitdirectory,files:input.files.length}));
    await folderChoice.setFiles(bundle);
  }finally{
    folderReceipt.after=await folderInput.evaluate(input=>({connected:input.isConnected,dialogOpen:input.closest('dialog')?.open,
      files:[...input.files].map(file=>({name:file.name,path:file.webkitRelativePath,size:file.size}))}));
    (report.folderChoices??=[]).push(folderReceipt);console.log('CASE_FOLDER_RECEIPT '+JSON.stringify(folderReceipt));
    page.off('console',recordFolderEvent);
  }
  await wait(()=>!!document.querySelector('.doc-case-note-input'));
  await inventory('cases-loaded-two-panes','#documentsDialog');await fill('.doc-case-note-input','尚未匯出的案例筆記');
  await inventory('cases-note-draft','#documentsDialog');await click('#documentsClose');
}
async function completeScenarios(){
  await newParameter();
  // 行動版參數編輯器隱藏桌面 toggleRight；沿 App 的 Escape 關閉面板入口。
  if(await page.evaluate(()=>document.body.classList.contains('drawer-right-open'))){await page.keyboard.press('Escape');await ready();await wait(()=>!document.body.classList.contains('drawer-right-open'));}
  await openScenarios();await inventory('scenario-empty','#scenarioDialog');
  await fill('#scenarioName','DOM A');await click('#scenarioCapture');
  await wait(()=>ReferenceWorkspace.readScenarioCatalog().catalog?.scenarios.length===1&&!document.getElementById('scenarioCapture').disabled);
  await inventory('scenario-captured','#scenarioDialog');
  await fill('#scenarioName','DOM B');await click('#scenarioFork');
  await wait(()=>ReferenceWorkspace.readScenarioCatalog().catalog?.scenarios.length===2&&!document.getElementById('scenarioFork').disabled);
  const ids=await page.evaluate(()=>ReferenceWorkspace.readScenarioCatalog().catalog.scenarios.map(s=>s.scenarioId));
  await page.locator('#scenarioBefore').selectOption(ids[0]);await page.locator('#scenarioAfter').selectOption(ids[1]);
  await inventory('scenario-forked','#scenarioDialog');
  await click('#scenarioEdit');await wait(()=>!document.getElementById('scenarioFinishEdit').disabled);
  const child=page.frames().find(f=>f.url().includes('scenario='));if(!child)throw Error('沒有真方案 iframe');
  await ready(child);await lesson(child);
  await inventory('scenario-iframe-ready','#scenarioEditorDialog');await inventory('scenario-child-document','body',child);
  await click(child.locator('.ocard[data-kind="parameter"]').first(),child);await lesson(child,true);
  await fill('#paramFields [data-input]','300',child);await inventory('scenario-child-draft','#inspectorContent',child);
  await click('#paramPreview',child);await wait(()=>!document.getElementById('paramConfirm').disabled,null,child);
  await inventory('scenario-child-preview','#inspectorContent',child);await click('#paramConfirm',child);await wait(()=>!ParameterUI.pending,null,child);
  await inventory('scenario-child-confirmed','#inspectorContent',child);
  await click('#scenarioFinishEdit');await wait(()=>!document.getElementById('scenarioEditorDialog').open);
  await click('#scenarioCompare');await wait(()=>!document.getElementById('scenarioAdopt').disabled);
  await inventory('scenario-comparison','#scenarioDialog');await click('#scenarioAdopt');
  await wait(()=>document.getElementById('scenarioStatus').textContent.includes('已整體採用'));
  await inventory('scenario-adopted','#scenarioDialog');
}
async function openAssembly(){await click(await page.evaluate(()=>innerWidth<=900)?'#mobileCreateObject':'#btnCreateObject');await click('#btnNewAssembly');await wait(()=>document.getElementById('assemblyWorkspace').open);await lesson();}
async function ruleCases(){
  await openAssembly();await click('#asmCases');await wait(()=>!!document.querySelector('[data-rcw="run"]'));
  await inventory('rule-cases-before-run','#assemblyWorkspace');
  await fill('[data-rcw="edit"] [name="label"]','自撰草稿案例');await inventory('rule-cases-form-draft','#assemblyWorkspace');
  await click('[data-rcw="edit"] button');await inventory('rule-cases-edited','#assemblyWorkspace');
  await click('[data-rcw="run"]');await inventory('rule-cases-run-requested','#assemblyWorkspace');
  await wait(()=>document.querySelector('[data-rcw="result"]')?.textContent.includes('本次核對 · 通過'));
  await inventory('rule-cases-verified','#assemblyWorkspace');
  await click('[data-rcw="retain"]');await wait(()=>!!ReferenceWorkspace.readFeatureAttachment('rule-cases'));
  await inventory('rule-cases-retained','#assemblyWorkspace');
  await click('[data-rcw="close"]');await click('#asmClose');
}
async function definitionImport(){
  await openAssembly();await click('#asmNewRule');await fill('#asmName','DOM 匯入來源規則');
  await click('#asmAddSlot');await fill('#asmSlot1','主支');await click('#asmAddMember');await click('#asmAddMember');await click('#asmAddJoint');
  await inventory('import-source-rule-draft','#assemblyWorkspace');await click('#asmPreview');await wait(()=>!document.getElementById('asmConfirm').disabled);
  // 發布後回到未選取頁；先以真 UI 選回規則，再檢查已發布內容。
  await inventory('import-source-rule-preview','#assemblyWorkspace');await click('#asmConfirm');await wait(()=>document.getElementById('asmStatus').textContent.includes('已套用'));await click('[data-asm-rule]');await wait(()=>!!document.querySelector('#asmBind'));
  await inventory('import-source-rule-confirmed','#assemblyWorkspace');await click('#asmClose');
  // 真保存入口，保留原始下載位元組；不手寫 gcanvas 清單或收據。
  const downloading=page.waitForEvent('download',{timeout:20000});await menu('#btnSaveProject');const file=await downloading;
  const source=path.join(OUT,label+'-source.gcanvas');await file.saveAs(source);await ready();
  await reset();await click('#fileMenuBtn');const choosing=page.waitForEvent('filechooser');await click('#btnDefinitionImport');await(await choosing).setFiles(source);
  await wait(()=>document.getElementById('definitionImportDialog').open&&!!document.querySelector('[data-di-rule]'));
  await inventory('definition-import-unselected','#definitionImportDialog');await click('#definitionImportPreview');
  await wait(()=>document.getElementById('definitionImportStatus').textContent.includes('匯入根不得是空的'));
  await inventory('definition-import-empty-refusal','#definitionImportDialog');await click('[data-di-rule]');
  await inventory('definition-import-selected','#definitionImportDialog');await click('#definitionImportPreview');await wait(()=>!document.getElementById('definitionImportConfirm').disabled);
  await inventory('definition-import-preview','#definitionImportDialog');await click('#definitionImportConfirm');await wait(()=>!document.getElementById('definitionImportDialog').open);
  await inventory('definition-import-confirmed','body');
}
(async()=>{
  report.runtime=await fetch(new URL('/runtime',URL_)).then(r=>r.json());if(!report.runtime.fresh||path.resolve(report.runtime.root)!==ROOT)throw Error('非 fresh 本樹服務');
  const executablePath=process.env.CHROMIUM_EXECUTABLE||'/usr/bin/chromium';browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--no-proxy-server']});
  report.browser={version:browser.version(),executablePath,executableSHA256:hash(executablePath)};console.log('BROWSER '+JSON.stringify(report.browser));
  try{for(const viewport of [{width:1400,height:900},{width:390,height:844}])for(const [name,fn]of [['documents',documents],['scenarios',completeScenarios],['rule-cases',ruleCases],['definition-import',definitionImport]])await scenario(viewport,name,fn);}
  finally{await browser.close();}
})().catch(e=>{report.blocked.push({label,error:String(e.stack||e)});console.log('BLOCKED '+String(e.stack||e));}).finally(()=>{
  report.finished=new Date().toISOString();report.summary={pass:report.assertions.filter(r=>r.ok).length,fail:report.assertions.filter(r=>!r.ok).length,blocked:report.blocked.length,pageErrors:report.errors.length,snapshots:report.snapshots.length};
  fs.writeFileSync(path.join(OUT,'report.json'),JSON.stringify(report,null,2)+'\n');console.log('SUMMARY '+JSON.stringify(report.summary));process.exitCode=report.summary.fail||report.summary.blocked||report.summary.pageErrors?1:0;
});
