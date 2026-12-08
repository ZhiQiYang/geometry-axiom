/* H6: real browser controls with an injected I/O layer. The download API has
 * no disk acknowledgement; this module deliberately denies disk downloads.
 * Native and Node are exercised separately. Chromium execution is pending. */
'use strict';
module.exports=async({send,eval_,click,waitForUI,makeCheck,exceptionCount})=>{
 console.log('=== P5356. H6 專案保存與場景匯出寫入失敗可見、下載不冒充磁碟確認 ===');
 const check=makeCheck({prefix:'P5356 ',throwOnFail:true}),initialExceptions=exceptionCount();
 const read=async code=>{const result=await eval_(code);if(result?.__err)throw Error(result.__err);return result;};
 const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
 async function press(selector){
  await waitForUI('!!document.querySelector('+JSON.stringify(selector)+')',15000);
  const point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,hit:!e.disabled&&r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))};})()`);
  check('CONTROL_REACHABLE '+selector,point.hit,point);await click(point.x,point.y);await frame();
 }
 const snapshot=()=>read(`(async()=>{const dump=await apiRequest('dump-deidentified');if(!dump.ok)throw Error(dump.error);return JSON.stringify({scene:dump.text,state:ReferenceWorkspace.getProjectState(),savedAt:ReferenceWorkspace.context().provenance.lastSavedAt});})()`);
 await read(`(()=>{
  if(window.__h6WriteIO)throw Error('H6 observer already owned');
  const click=HTMLAnchorElement.prototype.click,create=URL.createObjectURL,revoke=URL.revokeObjectURL,picker=Object.getOwnPropertyDescriptor(window,'showSaveFilePicker');
  const io=window.__h6WriteIO={mode:'none',attempts:0,aborts:0,created:0,revoked:0};
  URL.createObjectURL=function(blob){const url=create.call(URL,blob);io.created++;return url;};
  URL.revokeObjectURL=function(url){io.revoked++;return revoke.call(URL,url);};
  HTMLAnchorElement.prototype.click=function(){if(this.download==='canvas_export.scene'){io.attempts++;if(io.mode==='download')throw Error('H6下載寫入層拒絕');}return click.call(this);};
  Object.defineProperty(window,'showSaveFilePicker',{configurable:true,writable:true,value:async()=>({createWritable:async()=>{
   io.attempts++;if(io.mode==='create')throw Error('H6建立寫入層拒絕');
   return {write:async()=>{if(io.mode==='write')throw Error('H6寫入層拒絕');},close:async()=>{if(io.mode==='close')throw Error('H6關閉寫入層拒絕');},abort:async()=>{io.aborts++;}};
  }})});
  io.restore=()=>{HTMLAnchorElement.prototype.click=click;URL.createObjectURL=create;URL.revokeObjectURL=revoke;if(picker)Object.defineProperty(window,'showSaveFilePicker',picker);else delete window.showSaveFilePicker;delete window.__h6WriteIO;};return true;
 })()`);
 await send('Browser.setDownloadBehavior',{behavior:'deny'});
 try{
  for(const width of [1280,390]){
   await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});await frame();
   const before=await snapshot();
   for(const mode of ['create','write','close']){
    const seq=await read(`(()=>{__h6WriteIO.mode=${JSON.stringify(mode)};__h6WriteIO.aborts=0;return ReferenceWorkspace.saveOutcome.seq;})()`);
    await press('#projectBar [data-project-action="save"]');
    await waitForUI(`!ReferenceWorkspace.busy&&ReferenceWorkspace.saveOutcome.seq>${seq}`,15000);
    check('PROJECT_FAILURE_VISIBLE '+mode+' '+width,await read(`ReferenceWorkspace.saveOutcome.ok===false&&document.getElementById('status').textContent.includes('專案未保存')`));
    check('PROJECT_FAILURE_ZERO_WRITE '+mode+' '+width,(await snapshot())===before);
    check('PROJECT_OWNED_ABORT '+mode+' '+width,await read('__h6WriteIO.aborts')===(mode==='create'?0:1));
   }
   await read("__h6WriteIO.mode='download';__h6WriteIO.attempts=0;__h6WriteIO.created=0;__h6WriteIO.revoked=0");
   if(await read("document.getElementById('fileMenuPop').hidden"))await press('#fileMenuBtn');
   await press('#btnExport');await waitForUI('__h6WriteIO.attempts===1',15000);await frame();
   check('SCENE_DOWNLOAD_FAILURE_VISIBLE '+width,await read("document.getElementById('status').textContent.includes('匯出失敗')&&document.getElementById('status').textContent.includes('H6下載寫入層拒絕')"));
   check('SCENE_DOWNLOAD_FAILURE_URL_RELEASED '+width,await read('__h6WriteIO.created===1&&__h6WriteIO.revoked===1'));
   check('SCENE_DOWNLOAD_FAILURE_ZERO_WRITE '+width,(await snapshot())===before);
   await read("__h6WriteIO.mode='none';__h6WriteIO.attempts=0");
   if(await read("document.getElementById('fileMenuPop').hidden"))await press('#fileMenuBtn');
   await press('#btnExport');await waitForUI('__h6WriteIO.attempts===1',15000);await frame();
   check('DOWNLOAD_IS_NOT_DISK_ACK '+width,await read("(()=>{const text=document.getElementById('status').textContent;return text.includes('下載')&&text.includes('確認')&&!text.includes('已保存')&&!text.includes('已匯出');})()"));
   check('DOWNLOAD_HANDOFF_ZERO_WRITE '+width,(await snapshot())===before);
  }
  check('NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions);
 }finally{
  await read('window.__h6WriteIO?.restore();void 0');
  await send('Browser.setDownloadBehavior',{behavior:'default'});
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
 }
};
