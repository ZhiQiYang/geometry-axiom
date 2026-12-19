/* User-name layout census: actual reference/room/reconstruction/profile owners.
 * Fixture setup uses the app's source/page owner, native surface allocator,
 * first-room adoption UI and section-profile transactions. No copied HTML.
 * Maximum names: rooms 200 UTF-16, source metadata filenames 500 UTF-16,
 * legacy labels/datum 300 and location 1000 UTF-16, reconstruction/profile 96
 * UTF-8 bytes. Native single-line controls are explicitly recorded, not passed
 * off as wrapping text. SSOT (LF): D35:785, D52:1047, I63c:1951.
 */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');

async function showFacePane(page){
  if(page.viewportSize().width<=680 && await page.locator('#workspaceToggleRight').getAttribute('aria-expanded')!=='true')
    await page.locator('#workspaceToggleRight').click();
}
async function focusUnderlay(page,id){
  await page.evaluate(async id=>{await enterFocus('face',id);fiShowTab('underlay');},id);
  await showFacePane(page);
}
async function nativeControl(h,label,selector,value,option=false){
  const actual=await h.page.locator(selector).evaluate((node,option)=>option?[...node.options].map(o=>o.textContent):node.value,option);
  if(option)assert.ok(actual.some(text=>text.includes(value)),label+' retains the complete option name');
  else assert.equal(actual,value,label+' retains its complete value');
  h.note(label,'原生單行控制項；已核對完整value/option，CSS換行驗收不適用其內部文字。',
    {selector,expected:value,actual,metrics:await h.measure(selector)});
  const labelText=await h.page.locator(selector).evaluate(node=>{
    if(node.parentElement.tagName!=='LABEL')throw Error('Native control is no longer inside its real label');
    return [...node.parentElement.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.textContent).join('').trim();
  });
  assert.ok(labelText,label+' has a visible container label');
  const outer='label:has(> :is('+selector+'))';
  await h.runCase({label:label+' outer container',selector:outer,expected:labelText,match:'includes'});
  await h.captureShort(label+' outer short layout',[outer]);
}
async function openDetails(page,selector){
  await page.locator(selector).evaluate(node=>{node.open=true;});
}
async function acceptProfile(page){
  await page.locator('#spPreview').focus();await page.keyboard.press('Enter');
  await page.waitForFunction(()=>!document.getElementById('spConfirm').disabled,null,{timeout:60000});
  await page.locator('#spConfirm').click();
  await page.waitForFunction(()=>!document.getElementById('spClose').disabled && document.getElementById('spPreview').disabled,null,{timeout:60000});
}

module.exports={id:'reference',run:async function(h){
  const {page}=h;
  const names={room:h.name(200,'utf16',{short:'客廳'}),file:h.name(496,'utf16',{short:'參考圖'})+'.pdf',
    label:h.name(300,'utf16',{short:'梁底'}),location:h.name(1000,'utf16',{short:'客廳北側'}),
    datum:h.name(300,'utf16',{short:'完成地坪'}),reconstruction:h.name(96,'utf8',{short:'房間高度'}),
    profile:h.name(96,'utf8',{short:'L形斷面'}),profileDraft:h.name(120,'utf16',{short:'未提交斷面'})};
  const prompts=[];
  const handleDialog=dialog=>dialog.accept(dialog.type()==='prompt'?(prompts.shift()||'測試房間'):undefined);
  page.on('dialog',handleDialog);
  try{
    await page.evaluate(()=>ReferenceWorkspace.newProject());await h.ready();
    const pdf=fs.readFileSync(path.join(__dirname,'../fixtures/issue77-two-rooms.pdf'));
    assert.ok(pdf.length>0,'the existing repository PDF fixture is present');
    const fixture=await page.evaluate(async({bytes,names})=>{
      const ids=await apiRequest('newid 1');if(!ids.ok||!ids.surfaces?.length)throw Error('native surface allocation failed');
      const surfaceId=ids.surfaces[0];
      const result=await apiRequest('line surface '+surfaceId+' origin 0 0 0 u +x v +y outline 1000,1000 5000,1000 5000,4000 1000,4000');
      if(!result.ok)throw Error(result.error||'surface fixture failed');await renderObjects();
      const source=await ReferenceWorkspace.sourceFromFile(new File([new Uint8Array(bytes)],names.file,{type:'application/pdf'}));
      ReferenceWorkspace.context().sources.set(source.meta.id,source);
      const p={id:crypto.randomUUID(),sourceId:source.meta.id,page:1,imgW:600,imgH:400,crop:[10,20,580,360],x:50,y:60,mmPerPx:20,rot:0,opacity:.82,locked:true,
        calibration:{points:[[50,300],[250,300]],distanceMm:4000,inputValue:4000,inputUnit:'mm'},reviewRequired:false,
        records:[{id:'user-name-layout-record',label:names.label,location:names.location,datum:names.datum,unit:'mm',value:200}]};
      await ReferenceWorkspace.preparePage(p,source);ReferenceWorkspace.addPage(surfaceId,p);
      const token=ReferenceWorkspace.getProjectState().contextToken;
      ReferenceWorkspace.reconstructionEdit({type:'create',kind:'room-height',name:names.reconstruction},token);
      return {surfaceId,sourceId:source.meta.id,pageId:p.id};
    },{bytes:Array.from(pdf),names});
    h.info('reference fixture provenance',{method:'真來源檔／圖頁owner、newid surface、重建edit；無自製renderer。',...fixture,names:Object.fromEntries(Object.entries(names).map(([k,v])=>[k,h.nameStats(v)]))});
    await focusUnderlay(page,fixture.surfaceId);
    await openDetails(page,'#refSourceDetails');await openDetails(page,'#refRecordDetails');
    await h.runCase({label:'legacy reference record label',selector:'#refRecordDetails .ref-record strong',expected:names.label,owners:['#refRecordDetails','#faceInspectorContent']});
    await h.runCase({label:'legacy reference location and datum',selector:'#refRecordDetails .ref-record p',expected:[names.location,names.datum],owners:['#refRecordDetails','#faceInspectorContent']});
    await nativeControl(h,'reference page filename option','#refActivePage',names.file,true);
    await h.captureShort('legacy reference record',['#refRecordDetails .ref-record','#refRecordDetails .ref-record strong','#refRecordDetails .ref-record p']);

    // This is the real PDF/page-selection dialog, not a surrogate label.
    await page.locator('#refMorePages').click();await page.locator('#referenceDialog').waitFor({state:'visible'});
    await page.waitForFunction(()=>!document.getElementById('refPageNumber').disabled,null,{timeout:60000});
    await h.runCase({label:'reference source filename dialog',selector:'#refSourceName',expected:names.file,owners:['#referenceDialog']});
    await h.captureShort('reference source filename dialog',['#referenceDialog header','#refSourceName']);
    await page.locator('#refClose').click();

    await openDetails(page,'#rdPanel');
    const recordId=await page.evaluate(()=>ReferenceWorkspace.readFeatureAttachment(GeometryReconstructionData.KIND).records[0].id);
    await page.locator('#rdSelect').selectOption(recordId);
    await nativeControl(h,'reconstruction record name input','#rdName',names.reconstruction);
    await nativeControl(h,'reconstruction record choice','#rdSelect',names.reconstruction,true);
    assert.equal(await page.evaluate(id=>ReferenceWorkspace.readFeatureAttachment(GeometryReconstructionData.KIND).records.find(r=>r.id===id).name,recordId),names.reconstruction);
    h.info('reconstruction prose summaries',{method:'空間模型設定／模型庫摘要由space fixtures覆蓋；此模組已查實際編輯owner與保存值。',recordId});

    // Adopt the existing calibrated source through the real first-room action.
    prompts.push(names.room);await page.locator('#roomNew').click();
    await page.waitForFunction(()=>ReferenceWorkspace.readFeatureAttachment('source-rooms')?.rooms.length===1&&!RoomCollectionWorkspace.hasWork,null,{timeout:60000});
    await showFacePane(page);
    const roomValue=await page.evaluate(()=>ReferenceWorkspace.readFeatureAttachment('source-rooms').rooms[0].name);
    assert.equal(roomValue,names.room,'saved room name is not truncated');
    await h.runCase({label:'room card name',selector:'#faceInspectorContent [data-room-id] > strong',expected:names.room,owners:['#faceInspectorContent']});
    await h.captureShort('room card',['#faceInspectorContent [data-room-id]','#faceInspectorContent [data-room-id] > strong']);
    await openDetails(page,'#faceInspectorContent [data-room-source-history]');
    await page.waitForSelector('#faceInspectorContent [data-room-history-content] .ref-record');
    await h.runCase({label:'room history record label',selector:'#faceInspectorContent [data-room-history-content] .ref-record strong',expected:names.label,owners:['#faceInspectorContent']});
    await h.runCase({label:'room history location and datum',selector:'#faceInspectorContent [data-room-history-content] .ref-record p',expected:[names.location,names.datum],owners:['#faceInspectorContent']});

    await page.evaluate(()=>closePanels());await page.locator('#projectInfoButton').click();
    await openDetails(page,'#projectInfoPanel [data-room-source-overview]');
    await h.runCase({label:'room source overview filename',selector:'#projectInfoPanel [data-room-source-overview] > summary',expected:names.file,match:'includes',owners:['#projectInfoPanel']});
    await nativeControl(h,'room overview room option','#projectInfoPanel [data-room-source-room]',names.room,true);
    await nativeControl(h,'room overview source option','#projectInfoPanel [data-room-source-collection]',names.file,true);
    await openDetails(page,'#projectInfoPanel [data-room-source-history]');
    await page.waitForSelector('#projectInfoPanel [data-room-history-content] .ref-record');
    await h.runCase({label:'room overview historical label',selector:'#projectInfoPanel [data-room-history-content] .ref-record strong',expected:names.label,owners:['#projectInfoPanel']});
    await h.runCase({label:'room overview historical location',selector:'#projectInfoPanel [data-room-history-content] .ref-record p',expected:[names.location,names.datum],owners:['#projectInfoPanel']});
    await h.captureShort('room source overview',['#projectInfoPanel [data-room-source-overview] > summary','#projectInfoPanel [data-room-history-content] .ref-record']);
    await page.evaluate(()=>document.getElementById('projectInfoPanel').hidePopover());

    // The genuine profile editor allocates each profile/member/run itself.
    await page.evaluate(()=>SectionProfileWorkspace.open());
    await page.locator('#spNewProfile').click();
    await page.locator('#spName').fill(names.profileDraft);
    await nativeControl(h,'section profile unsubmitted input120','#spName',names.profileDraft);
    h.info('section profile draft boundary',{maximum:120,unit:'UTF-16',scope:'UI原始輸入，尚未保存；正式名稱仍受native96 UTF-8限制。'});
    await page.locator('#spName').fill(names.profile);await acceptProfile(page);
    const profile=await page.evaluate(async()=>{const r=await apiRequest('section-profile-read');if(!r.ok)throw Error(r.error);return r.state.profiles[0].value;});
    assert.equal(profile.name,names.profile,'native accepted the exact 96-byte profile name');
    await nativeControl(h,'section profile name input','#spName',names.profile);
    await nativeControl(h,'section profile choice','#spProfileSelect',names.profile,true);
    await openDetails(page,'#spSources details');
    await page.waitForFunction(name=>document.querySelector('#spSources [data-source-body]')?.textContent.includes(name),names.profile,{timeout:60000});
    await h.runCase({label:'section profile source inspector',selector:'#spSources [data-source-body] > p:first-child',expected:names.profile,match:'includes',owners:['#spSources','#spEditor']});
    await h.captureShort('section profile source inspector',['#spSources','#spSources [data-source-body] > p:first-child']);
    await page.locator('#spNewMember').click();await acceptProfile(page);
    await page.locator('#spNewRun').click();await page.locator('#spPlacement').selectOption('advanced');
    for(const id of ['spOrigin0','spOrigin1','spOrigin2'])await page.locator('#'+id).fill('0');
    await page.locator('#spN').selectOption('+Z');await page.locator('#spVAxis').selectOption('-Y');await acceptProfile(page);
    const runId=await page.evaluate(async()=>{const r=await apiRequest('section-profile-read');if(!r.ok)throw Error(r.error);return r.state.runs[0].value.id;});
    await page.locator('#spClose').click();
    await page.evaluate(async()=>{await SectionProfileWorkspace.refreshLibrary();SpaceModelWorkspace.openLibrary();});
    await page.locator('[data-sp-open-run="'+runId+'"]').waitFor({state:'visible'});
    const titleSelector='.sm-model-card:has([data-sp-open-run="'+runId+'"]) h3';
    await h.runCase({label:'section profile model library title',selector:titleSelector,expected:names.profile,match:'includes',owners:['#smLibraryPanel']});
    await h.captureShort('section profile model library',[titleSelector,'.sm-model-card:has([data-sp-open-run="'+runId+'"])']);
    await page.evaluate(()=>SpaceModelWorkspace.close());
    await page.evaluate(id=>SpaceModelWorkspace.openCurrentFace(id),fixture.surfaceId);
    await page.waitForFunction(id=>document.querySelector('[data-sm-profile-run="'+id+'"]'),runId,{timeout:60000});
    if(await page.locator('#smTabSetup').isVisible())await page.locator('#smTabSetup').click();
    await h.runCase({label:'section profile inclusion label',selector:'#smProfileCandidates .sm-profile-choice strong',expected:names.profile,match:'includes',owners:['#smProfileCandidates','#smMain']});
    await h.captureShort('section profile inclusion label',['#smProfileCandidates .sm-profile-choice','#smProfileCandidates .sm-profile-choice strong']);
    const roundtrip=await page.evaluate(async()=>{
      SpaceModelWorkspace.close();closePanels();
      const names=async()=>{
        const manifest=await ReferenceWorkspace.manifest(),projectNames=[];
        const visit=value=>{if(Array.isArray(value)){value.forEach(visit);return;}if(!value||typeof value!=='object')return;
          for(const [key,item]of Object.entries(value)){if(['name','label','location','datum'].includes(key)&&typeof item==='string')projectNames.push([key,item]);visit(item);}};
        visit(manifest);
        const profiles=(await apiRequest('section-profile-read')).state.profiles.map(r=>[r.value.id,r.value.name]);
        return {projectNames:projectNames.sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b))),profiles};
      };
      const before=await names(),bytes=await ReferenceWorkspace.exportBytes();
      await ReferenceWorkspace.importBytes(bytes,'reference-name-roundtrip.gcanvas');await renderObjects();
      return {before,after:await names(),bytes:bytes.length};
    });
    assert.deepEqual(roundtrip.after,roundtrip.before,'saved source/room/legacy/reconstruction/profile names survive a true project reopen');
    for(const value of [names.file,names.room,names.label,names.location,names.datum,names.reconstruction])
      assert.ok(roundtrip.before.projectNames.some(([,text])=>text===value),'the saved project contains the complete expected name');
    assert.ok(roundtrip.after.profiles.some(([,name])=>name===names.profile));
    h.info('reference full-name project roundtrip',roundtrip);
  }finally{page.off('dialog',handleDialog);}
}};
