/* W3 optional true .gcanvas diagnostic. This is not a registered CDP section
 * and never creates or modifies a golden/CI receipt. Each viewport owns a new
 * native process/session plus a new Chrome process/profile. Original downloaded
 * bytes are opened through the shipping file chooser without reconstruction.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),{isDeepStrictEqual:same}=require('node:util');
const Project=require('./project-store.js'),zip=require('./vendor/fflate/umd/index.js');
const {launchBrowser,startService,until,pause}=require('./pf4b_app_diagnostic.js');
const captureExpression=`(async()=>({world:(await apiRequest('dump')).text,objects:await apiRequest('objects'),
  fills:await apiRequest('panel-fill-read'),project:ReferenceWorkspace.getProjectState(),attachments:ReferenceWorkspace.context().featureAttachments}))()`;
async function save(client,directory){
  const downloads=path.join(directory,'downloads');fs.mkdirSync(downloads,{recursive:true});
  await client.send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:downloads,eventsEnabled:true});
  await client.read(`(()=>{window.__pf4bSavePicker=Object.getOwnPropertyDescriptor(window,'showSaveFilePicker');Object.defineProperty(window,'showSaveFilePicker',{value:undefined,writable:true,configurable:true});})()`);
  try{
    const before=new Set(fs.readdirSync(downloads));await client.ctl('#fileMenuBtn');await client.ctl('#btnSaveProject');
    return await until(()=>{
      const files=fs.readdirSync(downloads),created=files.filter(file=>!before.has(file)&&file.endsWith('.gcanvas'));
      if(created.length>1)throw Error('Save created more than one archive');
      if(created.length===1&&!files.some(file=>file.endsWith('.crdownload'))){const file=path.join(downloads,created[0]);if(fs.statSync(file).size>0)return file;}
      return null;
    },'actual .gcanvas download',20000);
  }finally{
    await client.read(`(()=>{const d=window.__pf4bSavePicker;if(d)Object.defineProperty(window,'showSaveFilePicker',d);else delete window.showSaveFilePicker;delete window.__pf4bSavePicker;})()`);
    await client.send('Browser.setDownloadBehavior',{behavior:'default'});
  }
}
async function openFile(client,file){
  await client.send('Page.setInterceptFileChooserDialog',{enabled:true});await client.ctl('#fileMenuBtn');
  const choosing=client.once('Page.fileChooserOpened');void choosing.catch(()=>{});
  try{
    await client.ctl('#btnOpenProject');const event=await choosing;
    const node=(await client.send('DOM.describeNode',{backendNodeId:event.backendNodeId})).result.node;
    const at=node.attributes.indexOf('id');if(at<0||node.attributes[at+1]!=='projectFile')throw Error('Wrong native file chooser');
    await client.send('DOM.setFileInputFiles',{backendNodeId:event.backendNodeId,files:[file]});
  }finally{choosing.cancel();}
}
function observe(){
  const original=window.fetch,rows=[];
  window.fetch=async(...args)=>{const request=new Request(...args);if(request.method==='POST')rows.push({url:new URL(request.url).pathname,body:await request.clone().json().catch(()=>null)});return original(...args);};
  window.__pf4bColdRequests=rows;
}
async function fill(client,selector,value){
  await client.ctl(selector);for(const type of ['keyDown','keyUp'])await client.send('Input.dispatchKeyEvent',{type,key:'a',code:'KeyA',windowsVirtualKeyCode:65,modifiers:2});
  await client.send('Input.insertText',{text:String(value)});await pause(50);
}
async function enterSource(client,width){
  const row='.object-row[data-kind="boundary"][data-id="8"]';
  const visible=await client.read(`(()=>{const e=document.querySelector(${JSON.stringify(row)});if(!e)return false;const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));})()`);
  if(!visible)await client.ctl('#toggleLeft');await client.ctl(row);
  const p=await client.read(`(()=>{const r=document.querySelector(${JSON.stringify(row)}).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await client.dblclick(p.x,p.y);await client.wait('oc.focus?.t==="face"&&oc.focus.id===8');
  if(width<=900)await client.ctl('#workspaceToggleRight');
  await client.ctl('[data-fi-tab="prop"]');await client.ctl('[data-face-settings="8"]');await client.ctl('[data-panel-fill-open="8"]');
  await client.wait('!!document.querySelector("[data-pf-workspace]")');
}
async function openGrid(client,id){
  await client.ctl('[data-pf-action="close"]');await client.ctl('#workspaceBackButton');await client.wait('!oc.focus');
  if(await client.read('innerWidth<=900')){
    if(await client.read('document.body.classList.contains("drawer-right-open")'))await client.ctl('#toggleRight');
    if(!await client.read('document.body.classList.contains("drawer-left-open")'))await client.ctl('#toggleLeft');
  }
  await client.ctl('.object-row[data-kind="grid-system"][data-id="'+id+'"]');
  if(await client.read('innerWidth<=900')){
    if(await client.read('document.body.classList.contains("drawer-left-open")'))await client.ctl('#toggleLeft');
  }
  await client.ctl('#gridObjectOpen');await client.wait('!!document.querySelector("#infiniteGridWorkspace")?.open&&!!document.querySelector("#igUPanel")');
}
module.exports=async function coldDiagnostic({client,directory,sourceRuntime}){
  const checks=[],cases=[];const check=(name,pass,detail)=>{checks.push({name,pass:pass===true});console.log('PF4B_COLD_CHECK '+JSON.stringify({name,pass:pass===true,...(detail===undefined?{}:{detail})}));if(pass!==true)throw Error('Cold assertion '+name);};
  const saved=await client.read(captureExpression),file=await save(client,directory),bytes=fs.readFileSync(file),archive=await Project.unpack(new Uint8Array(bytes),zip);
  check('SAVE_REAL_GCANVAS',file.endsWith('.gcanvas')&&bytes.length>0&&archive.scene===saved.world,{file,size:bytes.length});
  check('SAVE_ZERO_REGENERATION',(await client.read(captureExpression)).world===saved.world&&saved.objects.gridSystems.length===1&&saved.fills.state.panelFills.length===1);
  const digest=require('node:crypto').createHash('sha256').update(bytes).digest('hex');
  for(const size of [{width:390,height:844},{width:1400,height:900}]){
    const caseDir=path.join(directory,'cold-'+size.width);fs.mkdirSync(caseDir,{recursive:true});let service,cold;
    try{
      service=await startService(caseDir);cold=await launchBrowser({url:service.url,directory:caseDir,label:'cold',...size});
      await cold.send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:size.width===390});
      check('FRESH_PROCESS_SESSION_PROFILE_'+size.width,service.state.pid!==sourceRuntime.pid&&service.state.session!==sourceRuntime.session&&
        cold.info.pid!==client.info.pid&&cold.info.profile!==client.info.profile&&service.state.version===sourceRuntime.version&&service.state.fresh,
        {source:sourceRuntime,cold:service.state,sourceBrowser:client.info,coldBrowser:cold.info});
      const blank=await cold.read(captureExpression);check('FRESH_EMPTY_CONTEXT_'+size.width,blank.objects.gridSystems.length===0&&blank.fills.state.panelFills.length===0);
      await cold.read('('+observe.toString()+')()');await openFile(cold,file);
      await cold.wait(`!ReferenceWorkspace.busy&&!oc.busy&&document.querySelector('#projectFile').value===''&&ReferenceWorkspace.getProjectState().id===${JSON.stringify(saved.project.id)}`);
      const reopened=await cold.read(captureExpression);
      check('COLD_EXACT_NATIVE_'+size.width,reopened.world===saved.world&&same(reopened.objects.gridSystems,saved.objects.gridSystems)&&same(reopened.fills.state.panelFills,saved.fills.state.panelFills)&&same(reopened.attachments,saved.attachments));
      check('COLD_NO_SNAPSHOT_REPLAY_'+size.width,await cold.read(`!window.__pf4bColdRequests.some(row=>row.body?.schema==='panel-fill-snapshot-preview/1'||row.body?.operations?.some(op=>op.op==='export-fill-grid-snapshot')||row.body?.cmd?.startsWith('pf4b-')||row.url==='/panel-fill/snapshot/preview')`));
      await enterSource(cold,size.width);await fill(cold,'[data-pf-field="fillOrigin.0"]','-63');await cold.ctl('[data-pf-action="preview"]');
      await cold.wait('!!document.querySelector("[data-pf-action=\\"confirm\\"]")&&!document.querySelector("[data-pf-action=\\"confirm\\"]").disabled');
      await cold.ctl('[data-pf-action="confirm"]');await cold.wait('!!document.querySelector("[data-pf-status=\\"committed\\"]")&&!ReferenceWorkspace.busy&&!oc.busy');
      const fillEdited=await cold.read(captureExpression);
      check('COLD_SOURCE_EDIT_INDEPENDENT_'+size.width,fillEdited.fills.state.panelFills.at(0).definition.origin.at(0)===-63&&same(fillEdited.objects.gridSystems,reopened.objects.gridSystems));
      await openGrid(cold,reopened.objects.gridSystems.at(0).id);await fill(cold,'#igUPanel','103');await cold.ctl('#igSaveSource');await cold.wait('!!document.querySelector(".reference-impact[open]")');
      await cold.ctl('#impact-confirm');await cold.wait('!document.querySelector(".reference-impact[open]")&&!ReferenceWorkspace.busy&&!oc.busy');const gridEdited=await cold.read(captureExpression);
      check('COLD_GRID_EDIT_INDEPENDENT_'+size.width,gridEdited.objects.gridSystems.at(0).uDefinition.panel===103&&same(gridEdited.fills.state.panelFills,fillEdited.fills.state.panelFills));
      check('COLD_NO_BROWSER_EXCEPTIONS_'+size.width,cold.errors.length===0,cold.errors);await cold.screenshot('independent-after-cold-open');
      const receipt={viewport:size,service:service.state,browser:cold.info,reopened,fillEdited,gridEdited,errors:cold.errors};cases.push(receipt);fs.writeFileSync(path.join(caseDir,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');
    }finally{if(cold)await cold.close();if(service)await service.close();}
  }
  const result={schema:'pf4b-cold-diagnostic/1',acceptance:false,archive:{file,size:bytes.length,sha256:digest},checks,cases};
  fs.writeFileSync(path.join(directory,'cold-result.json'),JSON.stringify(result,null,2)+'\n');console.log('PF4B_COLD_RESULT '+JSON.stringify({schema:result.schema,acceptance:false,archive:result.archive,checks,cases:cases.map(row=>({viewport:row.viewport,service:row.service,browser:row.browser}))}));return result;
};
