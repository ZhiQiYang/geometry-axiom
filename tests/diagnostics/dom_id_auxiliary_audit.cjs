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
const inspectorCharacterization=require('./inspector_scoped_characterization.cjs');
const only=process.env.GEOMETRY_DOM_AUDIT_ONLY?.split(',');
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
async function lesson(frame=page){for(const selector of ['#paramGridLessonClose','.guidance-dismiss']){const e=frame.locator(selector);for(let n=0;n<3&&await e.first().isVisible();n++)await e.first().click();}const button=frame.getByRole('button',{name:'知道了',exact:true});if(await button.first().isVisible())await button.first().click();}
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
  await page.screenshot({path:path.join(OUT,basename+'.png')});
  await inspectorCharacterization.capture(frame,{family:label,state,out:OUT,scope});return snapshot;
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
  finally{try { await inspectorCharacterization.flush(page); } finally { await context.close(); }}
}
async function newParameter(frame=page){
  await click(await frame.evaluate(()=>innerWidth<=900)?'#mobileCreateObject':'#btnCreateObject',frame);
  await click('#btnNewParameter',frame);await lesson(frame);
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
  // 窄版只在資料建立時借用1400寬真目錄input；還原viewport後才清查loaded/note/redraw。
  // 原390匯入在CI穩定blocked，保留原件；本流程不宣稱390目錄匯入或原生picker通過。
  const folderSelector='#documentsCaseHost .doc-case-root > input[type="file"][webkitdirectory]';
  const originalViewport=page.viewportSize(),wideSetup=originalViewport.width===390;
  const setupViewport=wideSetup?{width:1400,height:900}:originalViewport;
  const folderEvents=await page.evaluateHandle(selector=>{
    const input=document.querySelector(selector),dialog=input.closest('dialog'),started=performance.now(),events=[];
    const describe=e=>e?{tag:e.tagName||null,id:e.id||null,connected:e.isConnected??null}:null;
    const record=(type,event)=>events.push({type,elapsedMs:performance.now()-started,
      target:describe(event?.target),folderTarget:event?.target===input,trusted:event?.isTrusted??null,
      bubbles:event?.bubbles??null,defaultPrevented:event?.defaultPrevented??null,
      dialogOpen:dialog.open,folderConnected:input.isConnected,sameFolder:document.querySelector(selector)===input,
      files:input.files.length,active:describe(document.activeElement),viewport:{width:innerWidth,height:innerHeight}});
    const hear=event=>record(event.type,event),types=['cancel','input','change','close','focusin','focusout'];
    for(const type of types)document.addEventListener(type,hear,true);
    for(const type of ['blur','focus'])window.addEventListener(type,hear,true);
    record('armed');
    return {finish(){
      for(const type of types)document.removeEventListener(type,hear,true);
      for(const type of ['blur','focus'])window.removeEventListener(type,hear,true);
      record('finished');return events;
    }};
  },folderSelector);
  let folderLoaded=false;
  try {
    try {
      if(wideSetup){await page.setViewportSize(setupViewport);await ready();}
      await page.locator(folderSelector).setInputFiles(bundle);
      await wait(()=>document.getElementById('documentsDialog').open&&!!document.querySelector('.doc-case-note-input'));
      folderLoaded=true;
    } finally {
      if(wideSetup){await page.setViewportSize(originalViewport);await ready();}
    }
    await wait(({width,height})=>innerWidth===width&&innerHeight===height&&
      document.getElementById('documentsDialog').open&&!!document.querySelector('.doc-case-note-input'),originalViewport);
  } finally {
    try {
      const events=await folderEvents.evaluate(observer=>observer.finish());
      (report.folderSetups??=[]).push({label,originalViewport,setupViewport,folderLoaded,events});
    } finally {await folderEvents.dispose();}
  }
  await inventory('cases-loaded-two-panes','#documentsDialog');await fill('.doc-case-note-input','尚未匯出的案例筆記');
  await inventory('cases-note-draft','#documentsDialog');
  await inspectorCharacterization.presentation(page,{family:label,state:'cases-current-item-redraw',out:OUT,
    scope:'#documentsDialog',action:'reselect-current-document-case-with-session-note'},
    ()=>click('.doc-case-list-item[aria-current="true"]'));
  await click('#documentsClose');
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
  await click(child.locator('.ocard[data-kind="parameter"]').first(),child);await lesson(child);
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
  await click('[data-rcw="edit"] button');
  await wait(()=>document.querySelector('[data-case-id][aria-current="true"]')?.disabled===false);
  await inventory('rule-cases-edited','#assemblyWorkspace');
  await inspectorCharacterization.presentation(page,{family:label,state:'rule-cases-current-item-redraw',out:OUT,
    scope:'#assemblyWorkspace',action:'reselect-current-case-after-adopting-edits'},
    ()=>click('[data-case-id][aria-current="true"]'));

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
  try{for(const viewport of inspectorCharacterization.viewports())for(const [name,fn]of [['documents',documents],['scenarios',completeScenarios],['rule-cases',ruleCases],['definition-import',definitionImport]]){
    if(only&&!only.includes(name))continue;
    await scenario(viewport,name,fn);
  }}
  finally{await browser.close();}
})().catch(e=>{report.blocked.push({label,error:String(e.stack||e)});console.log('BLOCKED '+String(e.stack||e));}).finally(()=>{
  report.finished=new Date().toISOString();report.summary={pass:report.assertions.filter(r=>r.ok).length,fail:report.assertions.filter(r=>!r.ok).length,blocked:report.blocked.length,pageErrors:report.errors.length,snapshots:report.snapshots.length};
  fs.writeFileSync(path.join(OUT,'report.json'),JSON.stringify(report,null,2)+'\n');console.log('SUMMARY '+JSON.stringify(report.summary));process.exitCode=report.summary.fail||report.summary.blocked||report.summary.pageErrors?1:0;
});
