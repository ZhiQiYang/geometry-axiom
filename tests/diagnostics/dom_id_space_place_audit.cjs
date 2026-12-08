/* #550 DOM id audit: shipped UI + real Chromium/native services. No product source replacement.
 * GEOMETRY_TEST_URL and GEOMETRY_DOM_AUDIT_OUT are supplied by run_dom_id_audit.py.
 * All page.evaluate calls observe state/coordinates; actions use Playwright controls.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const inspectorCharacterization=require('./inspector_scoped_characterization.cjs');
const ROOT=path.resolve(__dirname,'../..'),URL=process.env.GEOMETRY_TEST_URL;
const OUT=process.env.GEOMETRY_DOM_AUDIT_OUT;
if(!URL||!OUT)throw Error('Use the isolated run_dom_id_audit.py runner');
fs.mkdirSync(OUT,{recursive:true});
const inventory=[],results=[],failures=[],errors=[],dialogs=[];
let browser,page,context,current='',width=0;
const read=fn=>page.evaluate(fn);
const wait=fn=>page.waitForFunction(fn,null,{timeout:20000});
async function settle(){await wait(()=>typeof connection==='object'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy);await page.waitForTimeout(120);}
async function disclose(selector){for(let i=0;i<8;i++){const value=await page.locator(selector).evaluate(el=>{for(let p=el.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS'&&!p.open)return {id:p.id,text:p.querySelector(':scope > summary')?.textContent};return null;});if(!value)return;await(value.id?page.locator('#'+value.id+' > summary'):page.locator('summary').filter({hasText:value.text}).first()).click();}}
async function click(selector){await disclose(selector);await page.locator(selector).click();await settle();}
async function fill(selector,value){await disclose(selector);await page.locator(selector).fill(String(value));await page.locator(selector).press('Tab');await settle();}
async function select(selector,value){await disclose(selector);await page.locator(selector).selectOption(String(value));await settle();}
async function check(name,ok,detail){results.push({width,state:current,name,ok:ok===true,detail});console.log((ok?'PASS ':'FAIL ')+width+' '+name+' '+JSON.stringify(detail??''));}
async function snapshot(name){current=name;const value=await read(()=>{
  const scope='#inspectorContent,#faceInspectorContent,#spaceInspectorContent,#sectionProfileWorkspace,#smWorkspace,#muDialog,#rcDialog,#box6Dialog,#memberDialog';
  const modal=document.querySelector('dialog:modal');
  const describe=e=>{const r=e.getBoundingClientRect(),root=e.closest(scope),d=e.closest('dialog');return {tag:e.tagName,scope:root?.id||'',dialog:d?.id||'',dialogOpen:d?.open??null,value:'value'in e?e.value:null,checked:'checked'in e?e.checked:null,disabled:!!e.disabled,visible:e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&r.width>0&&r.height>0,modalBlocked:!!modal&&!modal.contains(e),viewport:r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight,rect:{x:r.x,y:r.y,width:r.width,height:r.height},path:[e,...(()=>{const a=[];for(let p=e.parentElement;p&&a.length<5;p=p.parentElement)a.push(p);return a;})()].map(x=>x.tagName.toLowerCase()+(x.id?'#'+x.id:'')+(x.className&&typeof x.className==='string'?'.'+x.className.trim().split(/\s+/).join('.'):'' )).join(' <- ')};};
  const all=[...document.querySelectorAll('[id]')],map=new Map();all.forEach((e,i)=>{if(!map.has(e.id))map.set(e.id,[]);map.get(e.id).push({...describe(e),domOrder:i});});
  return {viewport:{width:innerWidth,height:innerHeight},idCount:all.length,active:{id:document.activeElement?.id,scope:document.activeElement?.closest(scope)?.id,tag:document.activeElement?.tagName},duplicates:[...map].filter(([,v])=>v.length>1).map(([id,elements])=>({id,elements})),scopes:[...document.querySelectorAll(scope)].map(e=>({id:e.id,...describe(e),idCount:e.querySelectorAll('[id]').length})),status:document.querySelector('#spStatus')?.textContent,space:window.SpaceModelWorkspace?.snapshot(),modelUpdate:window.ModelUpdateApp?.snapshot(),focus:typeof oc!=='undefined'?oc.edit:null};
});inventory.push({name,...value});fs.writeFileSync(path.join(OUT,'inventory.json'),JSON.stringify(inventory,null,2));await page.screenshot({path:path.join(OUT,width+'-'+name+'.png'),fullPage:false});console.log('SCAN '+width+' '+name+' '+JSON.stringify(value.duplicates.map(d=>({id:d.id,scopes:d.elements.map(e=>e.scope),visible:d.elements.map(e=>e.visible&&!e.modalBlocked)}))));
await inspectorCharacterization.capture(page,{family:'space-place',state:name,out:OUT});return value;}
async function newProject(){await click('#fileMenuBtn');await click('#btnNewProject');await wait(()=>oc.faces.length===0&&!ReferenceWorkspace.busy);}
async function menu(id){await click(width<=680?'#mobileCreateObject':'#btnCreateObject');await click(id);}
async function enterObject(kind,id){if(width<=680&&!await read(()=>document.body.classList.contains('drawer-left-open')))await click('#toggleLeft');await click('.object-row[data-kind="'+kind+'"][data-id="'+id+'"]');if(width<=680&&await read(()=>document.body.classList.contains('drawer-left-open')))await click('#toggleLeft');await click('#inspEnter');await page.waitForFunction(([kind,id])=>kind==='space'?oc.focus?.t==='space'&&oc.focus.id===id&&document.getElementById('spaceInspectorContent').textContent.startsWith('空間 '+id):oc.edit?.bid===id&&document.getElementById('faceInspectorContent').dataset.bid===String(id),[kind,id],{timeout:20000});}
async function openPage(w){width=w;context=await browser.newContext({viewport:{width:w,height:w===1400?900:844}});page=await context.newPage();page.setDefaultTimeout(15000);page.on('pageerror',e=>errors.push({width,state:current,error:e.message}));page.on('dialog',async d=>{dialogs.push({width,state:current,type:d.type(),message:d.message()});await d.accept(d.type()==='prompt'?'DOM id audit':undefined);});await page.goto(URL);await settle();await newProject();}
async function section(){
  await menu('#btnNewSectionProfile');await wait(()=>document.getElementById('sectionProfileWorkspace').open&&!document.getElementById('spCancel').disabled);await click('#spCancel');await wait(()=>document.getElementById('spEditor').textContent.includes('選擇或新增斷面')&&document.getElementById('spCancel').disabled);await snapshot('section-empty');
  await click('#spNewProfile');await fill('#spName','DOM id audit section');await click('#spRectTemplate');await snapshot('section-profile-draft');
  const accept=async label=>{await click('#spPreview');await wait(()=>!document.getElementById('spImpact').hidden&&!document.getElementById('spConfirm').disabled);await snapshot(label+'-review');await click('#spConfirm');await wait(()=>document.getElementById('spPreview').disabled&&!document.getElementById('spClose').disabled);await snapshot(label+'-confirmed');
    const selected=page.locator('#spItems [data-sp-member].active,#spItems [data-sp-run].active');
    const selector=await selected.count() ? await selected.getAttribute('data-sp-member')!==null
      ? '[data-sp-member="'+await selected.getAttribute('data-sp-member')+'"]'
      : '[data-sp-run="'+await selected.getAttribute('data-sp-run')+'"]' : '#spEditProfile';
    await inspectorCharacterization.presentation(page,{family:'space-place',state:label+'-same-item-redraw',out:OUT,
      scope:'#sectionProfileWorkspace',action:'reselect-current-clean-section-item'},()=>click(selector));
  };
  await accept('section-profile');
  await click('#spNewMember');await snapshot('section-timber-draft');await accept('section-timber');
  await click('#spNewMember');await select('#spMemberKind','panel');await fill('#spWidth','200');await fill('#spV','100');await snapshot('section-panel-draft');await accept('section-panel');
  await click('#spNewRun');await snapshot('section-run-unplaced-draft');await accept('section-run-unplaced');
  await click('#spTab3d');await click('#spBuildModel');await wait(()=>!document.getElementById('spExportModel').disabled);await snapshot('section-3d-confirmed');
  await click('#spTab2d');await click('#spNewRun');await select('#spPlacement','advanced');await snapshot('section-run-advanced-draft');await accept('section-run-advanced');
  await click('#spNewRun');await select('#spPlacement','simple');await snapshot('section-run-simple-empty-host');await click('#spCancel');await click('#spClose');
  await menu('#btnBox6');await click('#box6Submit');await wait(()=>oc.surfs.length>=6&&document.getElementById('status').textContent.startsWith('✓ 六面盒空間 '));const host=await read(()=>oc.surfs.find(s=>s.u[0]===1&&s.v[1]===1).id);
  await menu('#btnNewSectionProfile');await click('#spNewRun');await select('#spPlacement','simple');await select('#spHost','placement:'+host);await select('#spUp','+Z');await fill('#spP','1000');await fill('#spQ','1000');await snapshot('section-run-simple-draft');await accept('section-run-simple');await click('#spClose');
}
async function models(){
  await click('#fileMenuBtn');await click('#btnModelLibraryMenu');await wait(()=>document.getElementById('smWorkspace').open);await snapshot('model-library-empty');await click('#smBackToBuild');await snapshot('model-empty');
  await click('#smTryRectangle');await wait(()=>SpaceModelWorkspace.snapshot().phase==='preview');if(width<=720)await click('#smTabSetup');await snapshot('model-example-review');
  await fill('#smModelName','DOM id audit model');await fill('#smHeight','2800');await snapshot('model-draft');await click('#smPreview');await wait(()=>SpaceModelWorkspace.snapshot().phase==='preview');await snapshot('model-review');
  await page.locator('#smConfirmFaces').check();await click('#smCreate');await wait(()=>!!SpaceModelWorkspace.snapshot().createdId);await snapshot('model-confirmed');
  await click('#smEditHeightButton');if(width<=720)await click('#smTabSetup');await fill('#smEditHeight','2900');await snapshot('model-height-draft');await click('#smPreview');await wait(()=>SpaceModelWorkspace.snapshot().phase==='preview');await snapshot('model-height-review');await page.locator('#smConfirmFaces').check();await click('#smCreate');await wait(()=>SpaceModelWorkspace.snapshot().phase==='created'&&!SpaceModelWorkspace.snapshot().editingId);await snapshot('model-height-confirmed');
  const modelId=await read(()=>SpaceModelWorkspace.snapshot().createdId);await click('#smLibrary');await snapshot('model-library-confirmed');await click('#smClose');
  // A single authored source plus eleven generated faces fits the existing 16-face
  // capacity. A six-face fixture would correctly refuse at 17/16 before review.
  await menu('#btnCreatePoly');await wait(()=>!!oc.edit&&!!fe.newOutline);await click('[data-face-tool="select"]');const faceId=await read(()=>oc.edit.bid);
  if(width<=680&&!await read(()=>document.body.classList.contains('drawer-right-open')))await click('#workspaceToggleRight');await click('#faceInspectorTabs [data-fi-tab="prop"]');await fill('#faceInspectorContent #placeOZ','2500');await snapshot('model-source-face-draft');await click('#faceInspectorContent #placeSubmit');await wait(()=>oc.surfs.some(s=>s.boundary===oc.edit.bid&&s.origin[2]===2500));await snapshot('model-source-face-confirmed');
  await click('#faceInspectorContent [data-fp-build]');await wait(()=>SpaceModelWorkspace.snapshot().phase==='ready');if(width<=720)await click('#smTabSetup');await click('#smConfirmProjection');await wait(()=>!document.getElementById('smPreview').disabled);await snapshot('model-current-face-projection-confirmed');await click('#smClose');await click('#workspaceBackButton');
  await click('#fileMenuBtn');await click('#btnModelLibraryMenu');await click('[data-sm-edit-height="'+modelId+'"]');if(width<=720)await click('#smTabSetup');await click('#smCurrentSourceUpdate');await wait(()=>ModelUpdateApp.snapshot().phase==='selecting');await snapshot('model-update-empty-selection');
  await select('#muPlacement',String(faceId));await wait(()=>!document.getElementById('muChoices').disabled&&document.querySelectorAll('[data-mu-edge]').length===4);for(const e of [0,1,2,3])await page.locator('[data-mu-edge="'+e+'"]').check();await snapshot('model-update-draft');await click('#muPreview');await wait(()=>ModelUpdateApp.snapshot().phase==='review');await snapshot('model-update-review');await page.locator('#muConfirmed').check();await click('#muApply');await wait(()=>ModelUpdateApp.snapshot().phase==='closed');await snapshot('model-update-confirmed');
}
async function legacySpace(){
  await menu('#btnNewSpace');
  // objNewSpace selects the new container only after renderObjects has finished
  // saving its initial canvas position. oc.spaces appears earlier than that.
  await wait(()=>oc.sel?.kind==='space'&&oc.spaces.some(s=>s.id===oc.sel.id&&s.members.length===0));
  await snapshot('space-container-empty-created');
  const emptyId=await read(()=>oc.spaces.find(s=>s.members.length===0).id);await enterObject('space',emptyId);await snapshot('space-workspace-empty');if(width<=680&&!await read(()=>document.body.classList.contains('drawer-right-open')))await click('#workspaceToggleRight');await click('#spEditMembers');await snapshot('space-members-empty');await click('#memberCancel');await click('#workspaceBackButton');
  await menu('#btnBox6');await snapshot('space-box-draft');await fill('#box6W','4200');await click('#box6Submit');
  // submitBox6 publishes this status only after renderObjects has awaited every
  // initial canvas-pos write; the spaces/surfaces arrays become visible earlier.
  await wait(()=>oc.spaces.some(s=>s.members.length===6)&&document.getElementById('status').textContent.startsWith('✓ 六面盒空間 '));await snapshot('space-box-confirmed');
  const sid=await read(()=>oc.spaces.find(s=>s.members.length===6).id);await enterObject('space',sid);await wait(()=>oc.focus?.t==='space');await snapshot('space-workspace-confirmed');
  await click('#spaceStageTabs [data-ss-tab="proj"]');await snapshot('space-three-views');await click('#spaceStageTabs [data-ss-tab="plan"]');await snapshot('space-plan-returned');
  if(width<=680&&!await read(()=>document.body.classList.contains('drawer-right-open')))await click('#workspaceToggleRight');await click('#spEditMembers');await snapshot('space-members-draft');await click('#memberCancel');await click('#workspaceBackButton');
  await menu('#btnNewColumn');await fill('#rcZ0','0');await fill('#rcZ1','2500');await snapshot('column-draft');await click('#rcSubmit');await wait(()=>document.getElementById('rcDialog').hidden&&oc.columns.length===1);await snapshot('column-confirmed');
  await menu('#btnNewBeam');await fill('#rcTop','2500');await snapshot('beam-draft');await click('#rcSubmit');await wait(()=>document.getElementById('rcDialog').hidden&&oc.beams.length===1);await snapshot('beam-confirmed');
}
async function placement(){
  const pdf=path.join(OUT,'own-room-fixture.pdf');fs.writeFileSync(pdf,require('../room_outline_fixture.js').pdf());
  await click('#fileMenuBtn');const chooser=page.waitForEvent('filechooser');await click('#btnImportReference');await(await chooser).setFiles(pdf);await wait(()=>document.getElementById('referenceDialog').open&&!document.getElementById('refApply').disabled);await click('#refApply');await wait(()=>!!oc.edit&&!!ReferenceWorkspace.active(oc.edit.bid));
  const panel=async()=>{if(width<=680&&!await read(()=>document.body.classList.contains('drawer-right-open')))await click('#workspaceToggleRight');};
  await panel();await click('#faceInspectorTabs [data-fi-tab="underlay"]');
  const sourcePoint=async q=>{const a=await page.evaluate(q=>{const p=ReferenceWorkspace.active(oc.edit.bid);const dx=(q[0]-p.imgW/2)*p.mmPerPx,dy=(q[1]-p.imgH/2)*p.mmPerPx,cx=p.x+p.imgW*p.mmPerPx/2,cy=p.y+p.imgH*p.mmPerPx/2;const d=p.rot===0?[dx,dy]:p.rot===90?[-dy,dx]:p.rot===180?[-dx,-dy]:[dy,-dx];const r=document.getElementById('faceEditorSvg').getBoundingClientRect();return [r.left+fe.panX+(cx+d[0])*fe.zoom,r.top+fe.panY+(cy+d[1])*fe.zoom];},q);await page.mouse.click(...a);await settle();};
  await click('#ulCalibStart');await sourcePoint([30,30]);await sourcePoint([230,30]);await wait(()=>fe.ulCalib?.pts.length===2);await panel();await fill('#ulCalibDist','2000');await click('#ulCalibApply');await click('#refFit');
  await click('#refRoomPick');await sourcePoint([70,70]);await wait(()=>!!RoomOutlineWorkspace.snapshot());await panel();await click('#refRoomReviewed');await click('#refRoomConfirm');await wait(()=>!!document.getElementById('referenceNextPlace'));if(width<=680&&await read(()=>document.body.classList.contains('drawer-right-open')))await click('#workspaceToggleRight');await snapshot('place-before-next');
  await click('#referenceNextPlace');const after=await snapshot('place-after-next');
  const focus=await read(()=>{const e=document.activeElement,r=e.getBoundingClientRect();return {id:e.id,tag:e.tagName,markup:e.outerHTML.slice(0,500),rect:{x:r.x,y:r.y,width:r.width,height:r.height},scope:e.closest('#inspectorContent,#faceInspectorContent')?.id||null,visible:e.checkVisibility({checkVisibilityCSS:true}),firstPane:document.getElementById('placeOX')?.closest('#inspectorContent,#faceInspectorContent')?.id,firstVisible:document.getElementById('placeOX')?.checkVisibility({checkVisibilityCSS:true})};});
  await check('PLACE_NEXT_FOCUSES_VISIBLE_FACE_ORIGIN',focus.id==='placeOX'&&focus.scope==='faceInspectorContent'&&focus.visible,focus);
  const duplicates=after.duplicates.filter(d=>/^place/.test(d.id));await check('PLACE_DUPLICATES_ARE_CROSS_PANE_NOT_SIMULTANEOUS',duplicates.length>0&&duplicates.every(d=>new Set(d.elements.map(e=>e.scope)).size===d.elements.length&&d.elements.filter(e=>e.visible&&!e.modalBlocked).length<=1),duplicates);
  await fill('#faceInspectorContent #placeOX','123');await fill('#faceInspectorContent #placeOY','456');await fill('#faceInspectorContent #placeOZ','789');await snapshot('place-origin-draft');
  await click('#faceInspectorTabs [data-fi-tab="underlay"]');await click('#faceInspectorTabs [data-fi-tab="prop"]');const values=await read(()=>['placeOX','placeOY','placeOZ'].map(id=>document.querySelector('#faceInspectorContent #'+id)?.value));await check('PLACE_ORIGIN_SURVIVES_TAB_SWITCH',JSON.stringify(values)===JSON.stringify(['123','456','789']),values);await snapshot('place-origin-after-tabs');
  const oldInput=await page.locator('#faceInspectorContent #placeOX').elementHandle();await click('#faceInspectorTabs [data-fi-tab="underlay"]');await click('#ulCalibStart');await panel();await click('#faceInspectorTabs [data-fi-tab="prop"]');
  const rebuilt=await oldInput.evaluate(e=>!e.isConnected),afterRebuild=await read(()=>['placeOX','placeOY','placeOZ'].map(id=>document.querySelector('#faceInspectorContent #'+id)?.value));
  await check('PLACE_ORIGIN_SURVIVES_INSPECTOR_REBUILD',rebuilt&&JSON.stringify(afterRebuild)===JSON.stringify(['123','456','789']),{rebuilt,values:afterRebuild});await snapshot('place-origin-after-rebuild');
  await click('#faceInspectorContent #placeSubmit');await wait(()=>oc.surfs.some(s=>s.boundary===oc.edit.bid));
  const committed=await read(async()=>{const r=await apiRequest('surfaces');if(!r.ok)throw Error('Native surface read failed');return r.surfaces.find(s=>s.boundary===oc.edit.bid);});
  await check('PLACE_SUBMISSION_USES_VISIBLE_PANE_VALUES',JSON.stringify(committed?.origin)===JSON.stringify([123,456,789]),committed);await snapshot('place-confirmed');
}
(async()=>{
  const executable=process.env.CHROMIUM_EXECUTABLE||process.env.CHROMIUM_PATH||'/usr/bin/chromium';
  const report={head:execFileSync('git',['rev-parse','HEAD'],{cwd:ROOT,encoding:'utf8'}).trim(),startedAt:new Date().toISOString(),testSHA256:crypto.createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'),chromium:{executable,version:execFileSync(executable,['--version'],{encoding:'utf8'}).trim(),sha256:crypto.createHash('sha256').update(fs.readFileSync(executable)).digest('hex')}};
  try{
    browser=await chromium.launch({executablePath:executable,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
    const wanted=process.env.GEOMETRY_DOM_AUDIT_FLOW;
    for(const {width:w} of inspectorCharacterization.viewports())for(const[name,flow]of Object.entries({section,models,legacySpace,placement})){
      if(wanted&&wanted!==name)continue;current=name+'-startup';
      try{await openPage(w);await snapshot(name+'-app-empty');await flow();}
      catch(e){failures.push({width:w,flow:name,state:current,error:e.stack});console.log('FLOW_ERROR '+w+' '+name+' '+e.stack);if(page)await snapshot(name+'-flow-error').catch(()=>{});}
      finally{try { await inspectorCharacterization.flush(page); } finally { await context?.close(); }}
    }
  }finally{
    await browser?.close();report.finishedAt=new Date().toISOString();Object.assign(report,{results,failures,errors,dialogs});fs.writeFileSync(path.join(OUT,'report.json'),JSON.stringify(report,null,2));
    console.log('SUMMARY '+JSON.stringify({scans:inventory.length,pass:results.filter(r=>r.ok).length,fail:results.filter(r=>!r.ok).length,flowErrors:failures.length,pageErrors:errors.length}));process.exitCode=failures.length||results.some(r=>!r.ok)?1:0;
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
