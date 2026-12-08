/* Issue #550 common editors: shipping UI, real private native service.
 * Only fixture construction and observation use page.evaluate. No product
 * function is replaced. Fresh contexts have no user's saved data.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {chromium}=require('playwright');
const inspectorCharacterization=require('./inspector_scoped_characterization.cjs');
const url=process.env.GEOMETRY_TEST_URL,out=process.env.GEOMETRY_DOM_AUDIT_OUT;
if(!url||!out)throw Error('PRIVATE_SERVICE_AND_OUTPUT_REQUIRED');
fs.mkdirSync(out,{recursive:true});
const source=fs.readFileSync(__filename);
fs.writeFileSync(path.join(out,'dom_id_common_audit.source.cjs'),source);
const report={schema:'geometry-dom-id-common/1',url,sourceSha256:crypto.createHash('sha256').update(source).digest('hex'),states:[],cases:[],exceptions:[]};
const executable=process.env.GEOMETRY_CHROMIUM||process.env.CHROMIUM_EXECUTABLE||'/usr/bin/chromium';
const only=process.env.GEOMETRY_DOM_AUDIT_ONLY?.split(',');
const save=()=>fs.writeFileSync(path.join(out,'inventory.json'),JSON.stringify(report,null,2)+'\n');

async function snap(page,family,state){
  const r=await page.evaluate(({family,state})=>{
    const top=[...document.querySelectorAll('dialog[open]')].at(-1),panes='#inspectorContent,#faceInspectorContent,#spaceInspectorContent,#v3ViewSettings,dialog';
    const loc=e=>{const a=[];for(let p=e;p&&a.length<7;p=p.parentElement)a.unshift(p.tagName.toLowerCase()+(p.id?'#'+p.id:':nth-child('+([...p.parentElement?.children||[]].indexOf(p)+1)+')'));return a.join(' > ');};
    const info=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e),rendered=!!e.getClientRects().length&&r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none',inert=!!e.closest('[inert]')||!!(top&&!top.contains(e));return{path:loc(e),tag:e.tagName,type:e.getAttribute('type'),value:'value'in e?e.value:null,checked:'checked'in e?e.checked:null,readOnly:!!e.readOnly,disabled:e.matches(':disabled'),rendered,visible:rendered&&!inert,enabled:!e.matches(':disabled')&&!inert,operable:rendered&&!inert&&!e.matches(':disabled')&&e.matches('input,select,textarea,button,[tabindex]'),inViewport:rendered&&r.right>0&&r.bottom>0&&r.x<innerWidth&&r.y<innerHeight,inert,pane:e.closest(panes)?.id||'',inspector:!!e.closest(panes),labels:[...e.labels||[]].map(x=>x.textContent.trim()),rect:{x:r.x,y:r.y,width:r.width,height:r.height},globalIdTarget:document.getElementById(e.id)===e};};
    const ids=new Map();for(const e of document.querySelectorAll('[id]')){if(!ids.has(e.id))ids.set(e.id,[]);ids.get(e.id).push(e);}
    const allDuplicates=[...ids].filter(([,a])=>a.length>1).map(([id,a])=>({id,count:a.length,elements:a.map(info)}));
    return{family,state,viewport:{width:innerWidth,height:innerHeight},modal:top?.id||'',focus:document.activeElement?.id||'',allIdCount:document.querySelectorAll('[id]').length,allDuplicates,inspectorDuplicates:allDuplicates.filter(g=>g.elements.some(e=>e.inspector)),samePaneOperableGroups:allDuplicates.filter(g=>g.elements.filter(e=>e.operable).some((e,i,a)=>a.some((f,j)=>j!==i&&e.pane===f.pane))),heightDocks:['mainCanvasDock','faceCanvasDock','spaceCanvasDock','igHeightDock','smHeightDock'].map(id=>({id,count:document.querySelectorAll('#'+id).length,parent:document.getElementById(id)?.parentElement?.id||''}))};
  },{family,state});
  r.screenshot=page.viewportSize().width+'-'+family+'-'+state+'.png';await page.screenshot({path:path.join(out,r.screenshot)});report.states.push(r);save();
  console.log('INVENTORY '+JSON.stringify({family,state,viewport:r.viewport,duplicates:r.allDuplicates.map(g=>g.id),samePaneOperable:r.samePaneOperableGroups.map(g=>g.id),heightDocks:r.heightDocks}));
  await inspectorCharacterization.capture(page,{family,state,out});
}
async function ready(page){await page.goto(url);await page.waitForFunction(()=>typeof connection==='object'&&connection.phase==='ready'&&!connection.recovering&&!oc.busy);}
async function fixture(page,lines){await page.evaluate(async lines=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset',...lines.map(l=>'line '+l)]){let r=await apiRequest(cmd);if(r.preview){if(!r.preview.valid)throw Error('FIXTURE_INVALID '+JSON.stringify(r));r=await apiRequest('line confirm '+r.preview.token);}if(!r.ok)throw Error('FIXTURE '+cmd+' '+JSON.stringify(r));}if(!await renderObjects())throw Error('FIXTURE_RENDER');},lines);}
const fill=(p,s,v)=>p.locator(s).fill(String(v));
const choose=(p,s,v)=>p.locator(s).selectOption(String(v));
async function panel(page,side,face=false){if(page.viewportSize().width<=900&&!(await page.locator('body').evaluate((e,side)=>e.classList.contains('drawer-'+side+'-open'),side)))await page.locator(face?(side==='left'?'#workspaceToggleLeft':'#workspaceToggleRight'):(side==='left'?'#toggleLeft':'#toggleRight')).click();}
async function face(page,id){await panel(page,'left');await page.locator(`.object-row[data-kind="boundary"][data-id="${id}"]`).dblclick();await page.waitForFunction(id=>oc.focus?.t==='face'&&oc.focus.id===id,id);}
async function impact(page,family){await page.locator('.reference-impact[open]').waitFor();await snap(page,family,'review');await page.locator('#impact-confirm').click();await page.locator('.reference-impact[open]').waitFor({state:'hidden'});await page.waitForFunction(()=>!oc.busy);}
async function datumIdle(page){await page.waitForFunction(()=>document.querySelector('#datum-manager')?.dataset.busy!=='true'&&!oc.busy);}

async function datums(page){
  await fixture(page,['surface 1 origin 0 0 0 u +x v +z outline 0,0 4000,0 4000,3000 0,3000','surface 2 origin 0 0 0 u +y v +z outline 0,0 3000,0 3000,3000 0,3000']);
  await page.locator('#fileMenuBtn').click();await page.locator('#btnDatums').click();await page.locator('#datum-manager[open]').waitFor();await page.locator('#datum-surface option').first().waitFor({state:'attached'});await snap(page,'datum-manager','empty');
  await fill(page,'#datum-spec-name','AuditHeight');await fill(page,'#datum-spec-value','1000');await snap(page,'datum-manager','spec-draft');await page.locator('#datum-spec-form button').click();await datumIdle(page);
  await fill(page,'#datum-id','0');await choose(page,'#datum-axis','Z');await fill(page,'#datum-expression','spec:AuditHeight');await snap(page,'datum-manager','datum-draft');await page.locator('#datum-form button').click();await datumIdle(page);
  for(const id of [1,2]){await choose(page,'#datum-select','0');await choose(page,'#datum-surface',id);await page.locator('#datum-attach-form button').click();await page.waitForFunction(count=>document.querySelectorAll('#datum-guide-list p').length===count,id);await datumIdle(page);}
  await snap(page,'datum-manager','confirmed');await page.locator('#datum-close').click();
  await page.evaluate(async()=>{
    const refs=await apiRequest('references'),guides=refs.guides.filter(g=>g.source==='datum'&&g.datum===0);
    if(guides.length!==2)throw Error('DATUM_FIXTURE_GUIDE_COUNT');
    for(const [i,g]of guides.entries()){
      const start=100+g.surface*10,lines=[];
      for(const[offset,edge,role,dir]of [[0,0,'boundary','+u'],[1,2,'boundary','+u'],[2,1,'primary','+v'],[3,3,'primary','+v']])lines.push('timber '+(start+offset)+' 27 33 role '+role,'place '+(start+offset)+' on '+g.surface+' at-face e'+edge+' '+dir+' +n');
      lines.push('timber '+(10+i)+' 27 33 role custom priority 7','place '+(10+i)+' on '+g.surface+' at-line guide '+g.id+' +u +n');
      for(const l of lines){const r=await apiRequest('line '+l);if(!r.ok||r.preview)throw Error('DATUM_FIXTURE_DEPENDENT '+l+' '+JSON.stringify(r));}
    }await renderObjects();
  });
  await page.locator('#fileMenuBtn').click();await page.locator('#btnDatums').click();await page.locator('#datum-surface option').first().waitFor({state:'attached'});
  await fill(page,'#datum-spec-name','AuditHeight');await page.locator('#datum-spec-name').press('Tab');
  await fill(page,'#datum-spec-value','1500');
  if(await page.locator('#datum-spec-value').inputValue()!=='1500')throw Error('DATUM_RAW_VALUE_PRECONDITION');
  await page.locator('#datum-spec-form button').click();await impact(page,'datum-manager');await datumIdle(page);await snap(page,'datum-manager','confirmed-update');
  const id=await page.evaluate(()=>apiRequest('references').then(r=>r.guides.find(g=>g.source==='datum'&&g.surface===1).id));
  await page.locator('#datum-close').click();await face(page,1);await panel(page,'left',true);await page.locator('[data-edit-guide="'+id+'"]').click();await snap(page,'guide-source-datum','read-only');
  await page.locator('#guide-editor-datum').click();await page.locator('#datum-manager[open]').waitFor();await snap(page,'guide-source-datum','manager-jump');
}
async function localGuide(page){
  await fixture(page,['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','timber 90 20 33 role boundary','place 90 on 1 at-face e0 +u +n','timber 91 20 33 role boundary','place 91 on 1 at-face e2 +u +n','spec local_x 1000','spec moved_x 1200','guide 0 1 v spec:local_x','timber 0 27 33 role custom priority 7','place 0 on 1 at-line guide 0 through 600 +v +n']);
  await face(page,1);await panel(page,'left',true);await page.locator('[data-edit-guide="0"]').click();await snap(page,'guide-source-local','existing');
  await fill(page,'#guide-editor-expression','');await snap(page,'guide-source-local','empty-input');await fill(page,'#guide-editor-expression','spec:moved_x');await snap(page,'guide-source-local','draft');
  await page.locator('#guide-editor-apply').click();await impact(page,'guide-source-local');await page.locator('#guide-editor').waitFor({state:'detached'});await page.locator('[data-edit-guide="0"]').click();await snap(page,'guide-source-local','confirmed');
}
async function finiteGrid(page){
  await fixture(page,['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','grid-system 900 name-hex 4c65676163792066696e697465 main-along none u series 0 600 4 v explicit 0 400 800']);
  await panel(page,'left');await page.locator('.object-row[data-kind="grid-system"][data-id="900"]').click();
  if(page.viewportSize().width<=900&&await page.locator('body').evaluate(e=>e.classList.contains('drawer-left-open')))await page.locator('[data-close-panel="left"]:visible').click();
  if(!await page.locator('#gsName').isVisible())await panel(page,'right');
  await page.locator('#gridSystemEditor').waitFor();await snap(page,'legacy-finite-grid','existing');
  await fill(page,'#gsName','');await fill(page,'#gsUStep','');await snap(page,'legacy-finite-grid','empty-input');await fill(page,'#gsName','DOM有限網格');await fill(page,'#gsUStep','500');await snap(page,'legacy-finite-grid','draft');
  await page.locator('#gsSave').click();await impact(page,'legacy-finite-grid');await page.waitForFunction(()=>document.querySelector('#gsName')?.value==='DOM有限網格'&&document.querySelector('#gsSave')?.disabled);await snap(page,'legacy-finite-grid','confirmed');
  await choose(page,'#gsSurface','1');await fill(page,'#gsOriginU','0');await fill(page,'#gsOriginV','0');await snap(page,'legacy-finite-application','draft');await page.locator('#gsApply').click();await impact(page,'legacy-finite-application');await snap(page,'legacy-finite-application','confirmed');
}
async function views(page){
  await fixture(page,[]);await page.locator('#btnObj').click();await page.waitForFunction(()=>view3&&WorkspaceView.state({kind:'project'}).snapshot!==null);await panel(page,'left');await page.locator('#v3ViewSettings > summary').click();await snap(page,'workspace-view','empty-world');
  await page.locator('#btnCanvasView').click();await fixture(page,['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','space 1 boundary 1']);
  await page.locator('#btnObj').click();await page.waitForFunction(()=>view3&&WorkspaceView.state({kind:'project'}).snapshot!==null);await panel(page,'left');
  if(!(await page.locator('#v3ViewSettings').evaluate(e=>e.open)))await page.locator('#v3ViewSettings > summary').click();await snap(page,'workspace-view','project-settings');
  await page.locator('[data-v3-view="1"]').uncheck();await page.locator('[data-v3-layer="rc"]').uncheck();await page.waitForFunction(()=>WorkspaceView.state({kind:'project'}).snapshot!==null);await snap(page,'workspace-view','filtered');
  await page.locator('[data-v3-view="1"]').check();await page.locator('[data-v3-layer="rc"]').check();await page.waitForFunction(()=>WorkspaceView.state({kind:'project'}).snapshot!==null);await snap(page,'workspace-view','restored');
  await page.locator('#btnCanvasView').click();await panel(page,'left');await page.locator('.object-row[data-kind="space"][data-id="1"]').dblclick();await page.waitForFunction(()=>oc.focus?.t==='space');
  await page.locator('[data-ss-tab="proj"]').click();await page.waitForFunction(()=>WorkspaceView.state({kind:'space',id:1}).snapshot!==null);await panel(page,'right',true);
  if(!(await page.locator('#v3ViewSettings').evaluate(e=>e.open)))await page.locator('#v3ViewSettings > summary').click();await snap(page,'workspace-view','space-settings-moved');
}

(async()=>{
  const browser=await chromium.launch({executablePath:executable,headless:true,args:['--no-sandbox']});
  report.browser={path:executable,version:browser.version(),sha256:crypto.createHash('sha256').update(fs.readFileSync(executable)).digest('hex')};
  try{for(const viewport of inspectorCharacterization.viewports())for(const[family,fn]of Object.entries({datums,localGuide,finiteGrid,views})){
    if(only&&!only.includes(family))continue;
    const context=await browser.newContext({viewport}),page=await context.newPage();page.setDefaultTimeout(15000);
    page.on('pageerror',e=>{report.exceptions.push({family,viewport,message:e.message});console.log('PAGE_ERROR '+e.message);});page.on('dialog',async d=>{console.log('NATIVE_DIALOG '+d.message());await d.dismiss();});
    console.log('BEGIN '+family+' '+viewport.width+'x'+viewport.height);
    try{await ready(page);await fn(page);report.cases.push({family,viewport,status:'PASS'});console.log('PASS '+family+' '+viewport.width+'x'+viewport.height);}
    catch(e){report.cases.push({family,viewport,status:'FAIL',error:e.stack});console.log('FAIL '+family+' '+viewport.width+'x'+viewport.height+' '+e.stack);try{await snap(page,family,'traversal-failure');fs.writeFileSync(path.join(out,viewport.width+'-'+family+'-failure.html'),await page.content());}catch{}}
    finally{try { await inspectorCharacterization.flush(page); } finally { await context.close(); }save();}
  }}finally{await browser.close();}
  console.log('COVERAGE '+JSON.stringify(report.cases));process.exitCode=report.cases.some(c=>c.status!=='PASS')||report.exceptions.length?1:0;
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
