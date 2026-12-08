'use strict';
/* D09 discovery: ordinary App controls, exact native sources, 390/1400 paint.
 * This module intentionally uses an explicit wheel-to-top for the layout
 * matrix; it does NOT call that cold-open evidence. The separate fresh-profile
 * driver tests a real saved archive before any wheel, click or expansion. */
const os=require('node:os'),path=require('node:path');
const {controlProbe,controlWithinClip}=require('../../tests/diagnostics/r16_control_probe.cjs');
module.exports=async helpers=>{
  const {send,eval_,sleep,click,waitForUI,expectNativeDialog,exceptionCount,makeCheck}=helpers;
  console.log('=== P4549. D09 已套用覆寫的首屏摘要與明示檢視 ===');
  const check=makeCheck({prefix:'P4549 ',throwOnFail:true});
  const errors=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(value=>JSON.stringify(value)).join(',')+')');
  const idle=()=>waitForUI("connection.phase==='ready'&&!ReferenceWorkspace.busy&&!oc.busy",20000);
  const ready=()=>waitForUI("$('ewWorkspace')?.open&&!$('ewPreview').disabled&&!$('ewContent').inert&&$('ewStatus').textContent.startsWith('已讀取目前工程。')&&$('ewStatus').dataset.kind!=='error'",20000);
  const settle=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const ctl=async selector=>{
    await read('document.querySelector('+JSON.stringify(selector)+')?.scrollIntoView({block:"nearest",inline:"nearest"});void 0');
    let probe;
    for(let i=0;i<16;i++){
      await settle();probe=await call(controlProbe,selector);
      if(controlWithinClip(probe))break;await sleep(70);
    }
    if(!controlWithinClip(probe))throw Error('P4549 unreachable control '+selector+' '+JSON.stringify(probe));
    await click(probe.points.at(0).x,probe.points.at(0).y);await sleep(100);await settle();
  };
  const key=async(keyName,code,vk,modifiers=0)=>{
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:keyName,code,windowsVirtualKeyCode:vk,modifiers});
  };
  const field='#ewField-application-targets-1-overrides-gap-';
  const choose=async(selector,value)=>{
    const choices=await read('Array.from(document.querySelector('+JSON.stringify(selector)+').options).filter(o=>!o.disabled).map(o=>o.value)');
    if(!choices.includes(value))throw Error('P4549 missing native select option '+value);
    await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<choices.indexOf(value);i++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);
    await waitForUI('document.querySelector('+JSON.stringify(selector)+')?.value==='+JSON.stringify(value),20000);
  };
  const dump=()=>read("apiRequest('dump').then(r=>{if(!r.ok)throw Error('native dump rejected');return r.text;})");
  const pin=()=>read("(()=>{const h=ReferenceWorkspace.history;window.__p4549History={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit};return {undo:h.undo.length,redo:h.redo.length};})()");
  const sameHistory=()=>read("(()=>{const h=ReferenceWorkspace.history,b=window.__p4549History;return h.frame===b.frame&&h.limit===b.limit&&h.undo.length===b.undo.length&&h.redo.length===b.redo.length&&h.undo.every((entry,i)=>entry===b.undo[i])&&h.redo.every((entry,i)=>entry===b.redo[i]);})()");
  const open=async()=>{await ctl('#fileMenuBtn');await ctl('#btnEngineeringSpecs');await ready();};
  const preview=async()=>{await ctl('#ewPreview');await waitForUI("!$('ewReview').hidden&&!!$('ewReviewed')&&!$('ewContent').inert",20000);};
  try{
    // Only fixture setup closes any preceding test workspace. Every editing,
    // preview, cancellation, confirmation and inspection below uses real input.
    await read('(async()=>{EngineeringWorkspace.close();resetSceneFocus();await setView3(false);return true;})()');
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
    await ctl('#fileMenuBtn');
    const dirty=await read('ReferenceWorkspace.context().dirty');
    await expectNativeDialog(()=>ctl('#btnNewProject'),{accept:true,message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？'});
    await idle();await ctl('#fileMenuBtn');await ctl('#exampleMenuBtn');await ctl('#btnEngineeringExample');await ready();
    await ctl('#ewContent details:has(> .ew-override '+field+'mode) > summary');await choose(field+'mode','literal');
    await ctl(field+'value');await key('a','KeyA',65,2);await send('Input.insertText',{text:'4'});await key('Tab','Tab',9);
    const original=await dump();await pin();await preview();
    check('D09_DISCOVERY_PREVIEW_ZERO_WRITE',await dump()===original&&await sameHistory());
    await ctl('#ewCancelPreview');check('D09_DISCOVERY_CANCEL_ZERO_WRITE',await dump()===original&&await sameHistory());
    await preview();const beforeConfirm=await pin();
    check('D09_DISCOVERY_REVIEW_REQUIRED',await read("$('ewConfirm').disabled"));
    await ctl('#ewReviewed');await ctl('#ewConfirm');
    await waitForUI("$('ewReview').hidden&&$('ewStatus').dataset.kind==='success'&&!$('ewContent').inert",20000);
    const committed=await dump();
    check('D09_DISCOVERY_SINGLE_CONFIRM',await read('ReferenceWorkspace.history.undo.length')===beforeConfirm.undo+1&&await read('ReferenceWorkspace.history.redo.length')===0);
    check('D09_DISCOVERY_NATIVE_SOURCE',await read("apiRequest('engineering-read').then(r=>{const a=r.state.applications.find(a=>a.placement_id===1);return a.overrides.gap.kind==='literal'&&a.overrides.gap.value===4;})"));
    await ctl('#ewClose');await ctl('#btnUndo');check('D09_DISCOVERY_UNDO',await dump()===original);
    await ctl('#btnRedo');check('D09_DISCOVERY_REDO',await dump()===committed);
    for(const width of [390,1400]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});await settle();
      await open();const before=await dump();await pin();
      const editor=await read("(()=>{const r=document.querySelector('#ewContent .ew-editor').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()");
      await send('Input.dispatchMouseEvent',{type:'mouseWheel',x:editor.x,y:editor.y,deltaX:0,deltaY:-10000});
      await waitForUI("document.querySelector('#ewContent .ew-editor').scrollTop===0",20000);await settle();
      const probe=await call(controlProbe,'#ewOverrideOverview > summary');
      const observation=await read("(()=>{const d=$('ewOverrideOverview');return {text:d?.querySelector('summary').textContent,open:d?.open,face:Number(d?.dataset.ewFaceCount),object:Number(d?.dataset.ewObjectCount),width:innerWidth,height:innerHeight,scrollTop:document.querySelector('#ewContent .ew-editor').scrollTop};})()");
      console.log('P4549_LAYOUT '+JSON.stringify({width,probe,observation,mode:'explicit-wheel-to-top'}));
      check('D09_DISCOVERY_PAINT_'+width,controlWithinClip(probe)&&probe.rect.height>=44&&observation.width===width&&observation.height===(width===390?844:900),{probe,observation});
      check('D09_DISCOVERY_VALUE_'+width,observation.text.includes('明設 4 mm')&&observation.face>=1,observation);
      check('D09_DISCOVERY_OPEN_ZERO_WRITE_'+width,await dump()===before&&await sameHistory());
      if(!observation.open)await ctl('#ewOverrideOverview > summary');
      await ctl('[data-ew-reveal-overrides="face"]');
      const revealed=await call(controlProbe,field+'value');
      check('D09_DISCOVERY_EXPLICIT_REVEAL_'+width,controlWithinClip(revealed)&&revealed.active&&await read('document.querySelector('+JSON.stringify(field+'value')+').value')==='4',revealed);
      check('D09_DISCOVERY_REVEAL_ZERO_WRITE_'+width,await dump()===before&&await sameHistory());
      await preview();check('D09_DISCOVERY_UNEDITED_PREVIEW_'+width,await read("$('ewReview').querySelectorAll('.ew-diff').length===0"));
      await ctl('#ewCancelPreview');check('D09_DISCOVERY_UNEDITED_CANCEL_'+width,await dump()===before&&await sameHistory());
      await ctl('#ewClose');
    }
    // Build each pure direction override through the ordinary form. There is
    // deliberately no gap or role-field override for reveal to fall back to.
    for(const direction of [{field:'mainAlong',value:'v'},{field:'longAxis',value:'u'}]){
      await open();
      const faceDetails='[data-ew-face-overrides]';
      if(!await read('document.querySelector('+JSON.stringify(faceDetails)+').open'))await ctl(faceDetails+' > summary');
      await choose(field+'mode','inherit');
      await choose('#ewField-application-targets-1-longAxis',direction.field==='longAxis'?direction.value:'inherit');
      await choose('#ewField-application-targets-1-mainAlong',direction.field==='mainAlong'?direction.value:'inherit');
      const before=await dump(),history=await pin(),editedDrafts=await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())');
      await preview();
      check('D09_DIRECTION_PREVIEW_ZERO_WRITE '+direction.field,await dump()===before&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===editedDrafts);
      await ctl('#ewCancelPreview');
      check('D09_DIRECTION_CANCEL_ZERO_WRITE '+direction.field,await dump()===before&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===editedDrafts);
      await preview();await ctl('#ewReviewed');await ctl('#ewConfirm');
      await waitForUI("$('ewReview').hidden&&$('ewStatus').dataset.kind==='success'&&!$('ewContent').inert",20000);
      const applied=await read("apiRequest('engineering-read').then(r=>{if(!r.ok)throw Error('native read rejected');return r.state.applications.find(a=>a.placement_id===1);})");
      check('D09_DIRECTION_NATIVE_SOURCE '+direction.field,Object.keys(applied.overrides).length===0&&
        applied.mainAlong===(direction.field==='mainAlong'?direction.value:null)&&applied.longAxis===(direction.field==='longAxis'?direction.value:null),applied);
      check('D09_DIRECTION_SINGLE_CONFIRM '+direction.field,await read('ReferenceWorkspace.history.undo.length')===history.undo+1&&await read('ReferenceWorkspace.history.redo.length')===0);
      const committedDirection=await dump();await ctl('#ewClose');
      for(const width of [390,1400]){
        await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});await settle();
        const drafts=await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())');await pin();await open();
        check('D09_DIRECTION_OPEN_ZERO_WRITE '+direction.field+' '+width,await dump()===committedDirection&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===drafts);
        if(await read('document.querySelector('+JSON.stringify(faceDetails)+').open'))await ctl(faceDetails+' > summary');
        const editor=await read("(()=>{const r=document.querySelector('#ewContent .ew-editor').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()");
        await send('Input.dispatchMouseEvent',{type:'mouseWheel',...editor,deltaX:0,deltaY:-10000});
        await waitForUI("document.querySelector('#ewContent .ew-editor').scrollTop===0",20000);await settle();
        const overview=await read("(()=>{const d=$('ewOverrideOverview');return {open:d.open,face:Number(d.dataset.ewFaceCount),object:Number(d.dataset.ewObjectCount),text:d.querySelector('summary').textContent};})()");
        check('D09_DIRECTION_OVERVIEW '+direction.field+' '+width,overview.face===1&&overview.object===0&&overview.text.includes(direction.field==='mainAlong'?'主支長度方向':'面材長邊對應'),overview);
        if(!overview.open)await ctl('#ewOverrideOverview > summary');
        await ctl('[data-ew-reveal-overrides="face"]');
        const target='#ewField-application-targets-1-'+direction.field,probe=await call(controlProbe,target);
        const detail=await read("(()=>{const e=document.activeElement,closed=[];for(let d=e.closest('details');d;d=d.parentElement?.closest('details'))if(!d.open)closed.push(d.querySelector('summary')?.textContent);return {field:e.dataset.ewField,value:e.value,closed,faceDetailsOpen:document.querySelector('[data-ew-face-overrides]').open};})()");
        console.log('P4549_DIRECTION_UI '+JSON.stringify({direction,width,overview,probe,detail}));
        check('D09_DISCOVERY_REVEAL_DIRECTION_TARGET '+direction.field+' '+width,controlWithinClip(probe)&&probe.active&&
          detail.field==='application.targets.1.'+direction.field&&detail.value===direction.value&&detail.closed.length===0&&!detail.faceDetailsOpen,{probe,detail});
        check('D09_DIRECTION_REVEAL_ZERO_WRITE '+direction.field+' '+width,await dump()===committedDirection&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===drafts);
        await preview();check('D09_DIRECTION_UNEDITED_PREVIEW '+direction.field+' '+width,await read("$('ewReview').querySelectorAll('.ew-diff').length===0"));
        await ctl('#ewCancelPreview');
        check('D09_DIRECTION_UNEDITED_CANCEL '+direction.field+' '+width,await dump()===committedDirection&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===drafts);
        await ctl('#ewClose');
      }
    }
    // Author a fixed material reference through the face form itself. An
    // existing saved reference, an object override or an injected native scene
    // cannot satisfy this precondition. The current head has no such option;
    // keep that product gap red and leave every downstream check in this T.
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});await settle();await open();
    const material=await read("apiRequest('engineering-read').then(r=>{if(!r.ok)throw Error('native read rejected');return r.state.materials.find(m=>m.id==='example-timber-27x33'&&m.version===1);})");
    check('D09_MATERIAL_EXISTING_VERSION',material?.id==='example-timber-27x33'&&material.version===1&&material.A===27&&material.B===33,material);
    const primary='#ewField-application-targets-1-overrides-primaryA-',faceDetails='[data-ew-face-overrides]';
    if(!await read('document.querySelector('+JSON.stringify(faceDetails)+').open'))await ctl(faceDetails+' > summary');
    await choose(field+'mode','inherit');await choose('#ewField-application-targets-1-longAxis','inherit');await choose('#ewField-application-targets-1-mainAlong','inherit');
    const primaryDetails='#ewContent details:has(> .ew-override '+primary+'mode)';
    if(!await read('document.querySelector('+JSON.stringify(primaryDetails)+').open'))await ctl(primaryDetails+' > summary');
    const materialOptions=await read('Array.from(document.querySelector('+JSON.stringify(primary+'mode')+').options).map(o=>({value:o.value,label:o.textContent,disabled:o.disabled}))');
    console.log('P4549_FIXED_MATERIAL_UI '+JSON.stringify({material,primary,materialOptions}));
    check('D09_DISCOVERY_FIXED_MATERIAL_UI_AVAILABLE',materialOptions.some(o=>o.value==='material'&&!o.disabled),{primary,materialOptions});
    await choose(primary+'mode','material');await choose(primary+'value',JSON.stringify([material.id,material.version]));
    // A is fixed by the face field; if the normal form also exposes a material
    // field selector, choose A with the same real native-select input path.
    if(await read('!!document.querySelector('+JSON.stringify(primary+'field')+')'))await choose(primary+'field','A');
    const materialBefore=await dump(),materialHistory=await pin(),materialDrafts=await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())');
    await preview();
    check('D09_MATERIAL_PREVIEW_ZERO_WRITE',await dump()===materialBefore&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===materialDrafts);
    await ctl('#ewCancelPreview');
    check('D09_MATERIAL_CANCEL_ZERO_WRITE',await dump()===materialBefore&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===materialDrafts);
    await preview();check('D09_MATERIAL_REVIEW_REQUIRED',await read("$('ewConfirm').disabled"));
    await ctl('#ewReviewed');await ctl('#ewConfirm');
    await waitForUI("$('ewReview').hidden&&$('ewStatus').dataset.kind==='success'&&!$('ewContent').inert",20000);
    const materialCommitted=await dump();
    const materialState=()=>read("apiRequest('engineering-read').then(r=>{if(!r.ok)throw Error('native read rejected');return {application:r.state.applications.find(a=>a.placement_id===1),material:r.state.materials.find(m=>m.id==='example-timber-27x33'&&m.version===1)};})");
    const exactMaterial=state=>{const a=state?.application,s=a?.overrides?.['primary.A'],m=state?.material;return !!s&&Object.keys(a.overrides).join(',')==='primary.A'&&a.longAxis===null&&a.mainAlong===null&&Object.keys(s).sort().join(',')==='field,id,kind,version'&&s.kind==='material'&&s.id===material.id&&s.version===material.version&&s.field==='A'&&m?.A===27&&m.B===33;};
    const confirmedMaterial=await materialState();
    check('D09_MATERIAL_NATIVE_FIXED_TUPLE',exactMaterial(confirmedMaterial),confirmedMaterial);
    check('D09_MATERIAL_SINGLE_CONFIRM',await read('ReferenceWorkspace.history.undo.length')===materialHistory.undo+1&&await read('ReferenceWorkspace.history.redo.length')===0);
    await ctl('#ewClose');await ctl('#btnUndo');check('D09_MATERIAL_UNDO',await dump()===materialBefore);
    await ctl('#btnRedo');check('D09_MATERIAL_REDO',await dump()===materialCommitted&&exactMaterial(await materialState()));

    // Save uses the existing qa_cdp headless download fallback. The bytes come
    // from the real Save button, then the real project chooser consumes that
    // file. No scene/snapshot or application state is manufactured by this T.
    const downloadPath=path.join(os.tmpdir(),'p4549-fixed-material-'+Date.now()+'-'+Math.random().toString(16).slice(2));
    const savedName=await read('ReferenceWorkspace.context().name.replace(/[\\\\/:*?"<>|]/g,"_")+".gcanvas"'),savedPath=path.join(downloadPath,savedName);
    await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath,eventsEnabled:true});
    await read('try{delete window.showSaveFilePicker;}catch(e){}try{Object.defineProperty(window,"showSaveFilePicker",{value:undefined,configurable:true});}catch(e){}void 0');
    await ctl('#projectBar [data-project-action="save"]');
    await waitForUI('!ReferenceWorkspace.busy&&ReferenceWorkspace.context().downloaded',20000);
    // Read the actual downloaded file through a diagnostic File input. This is
    // file transport only; it has no product handler and never changes World.
    await read('(()=>{const e=document.createElement("input");e.type="file";e.id="__p4549SavedArchive";e.hidden=true;document.body.append(e);return true;})()');
    const savedDocument=await send('DOM.getDocument'),savedInput=await send('DOM.querySelector',{nodeId:savedDocument.result.root.nodeId,selector:'#__p4549SavedArchive'});
    let savedArchive=null;
    for(let attempt=0;attempt<150;attempt++){
      await send('DOM.setFileInputFiles',{nodeId:savedInput.result.nodeId,files:[savedPath]});
      savedArchive=await read('(async()=>{const f=document.querySelector("#__p4549SavedArchive").files[0];if(!f||f.size<=1000)return null;const bytes=await f.arrayBuffer();return {name:f.name,bytes:bytes.byteLength,sha256:Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),n=>n.toString(16).padStart(2,"0")).join("")};})()');
      if(savedArchive)break;await sleep(100);
    }
    console.log('P4549_FIXED_MATERIAL_ARCHIVE '+JSON.stringify({savedPath,savedArchive}));
    check('D09_MATERIAL_REAL_SAVE_ARCHIVE',savedArchive?.name===savedName&&savedArchive.bytes>1000&&/^[a-f0-9]{64}$/.test(savedArchive.sha256),savedArchive);
    await read('document.querySelector("#__p4549SavedArchive").remove();void 0');
    const sourceURL=await read('location.href'),sourceOrigin=new URL(sourceURL).origin;
    for(const width of [390,1400]){
      await ctl('#fileMenuBtn');const dirtyMaterial=await read('ReferenceWorkspace.context().dirty');
      await expectNativeDialog(()=>ctl('#btnNewProject'),{accept:true,message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirtyMaterial?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？'});await idle();
      check('D09_MATERIAL_COLD_NATIVE_EMPTY '+width,await dump()==='');
      // A new document realm plus cleared origin storage is a cold reload in
      // this original CDP process, not evidence of a separate Chrome profile.
      await send('Page.navigate',{url:'about:blank'});await waitForUI('location.href==="about:blank"',20000);
      await send('Storage.clearDataForOrigin',{origin:sourceOrigin,storageTypes:'all'});
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
      // The new realm is still parsing scripts right after navigate; wait with
      // the same typeof-guarded readiness probe as the harness start-up before
      // reading app globals (a bare connection.phase throws ReferenceError).
      await send('Page.navigate',{url:sourceURL});
      await waitForUI("typeof api==='function'&&typeof oc==='object'&&typeof ReferenceWorkspace==='object'&&connection.phase==='ready'",20000);await idle();await settle();
      check('D09_MATERIAL_COLD_NEW_REALM '+width,await read('!("__p4549History" in window)')&&await dump()==='');
      await send('Page.setInterceptFileChooserDialog',{enabled:true});
      try{
        await ctl('#fileMenuBtn');await ctl('#btnOpenProject');
        const doc=await send('DOM.getDocument'),input=await send('DOM.querySelector',{nodeId:doc.result.root.nodeId,selector:'#projectFile'});
        await send('DOM.setFileInputFiles',{nodeId:input.result.nodeId,files:[savedPath]});
      }finally{await send('Page.setInterceptFileChooserDialog',{enabled:false});}
      await waitForUI("!ReferenceWorkspace.busy&&apiRequest('dump').then(r=>r.ok&&r.text==="+JSON.stringify(materialCommitted)+')',20000);await idle();
      const coldState=await materialState();
      check('D09_MATERIAL_COLD_FIXED_TUPLE '+width,await dump()===materialCommitted&&exactMaterial(coldState),coldState);
      const coldDrafts=await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())');await pin();await open();
      // First screen is observed before any wheel, summary click or expansion.
      const coldProbe=await call(controlProbe,'#ewOverrideOverview > summary');
      const landing=await read("(()=>{const d=$('ewOverrideOverview'),e=document.querySelector('#ewContent .ew-editor');return {width:innerWidth,height:innerHeight,windowY:scrollY,contentY:$('ewContent').scrollTop,editorY:e.scrollTop,open:d.open,face:Number(d.dataset.ewFaceCount),object:Number(d.dataset.ewObjectCount),text:d.querySelector('summary').textContent};})()");
      console.log('P4549_FIXED_MATERIAL_COLD '+JSON.stringify({width,mode:'new-realm-cleared-origin-storage',coldProbe,landing,coldState}));
      check('D09_MATERIAL_COLD_FIRST_SCREEN '+width,landing.width===width&&landing.height===(width===390?844:900)&&landing.windowY===0&&landing.contentY===0&&landing.editorY===0&&!landing.open&&controlWithinClip(coldProbe)&&coldProbe.rect.height>=44,{coldProbe,landing});
      check('D09_MATERIAL_COLD_SUMMARY '+width,landing.face===1&&landing.object===0&&landing.text.includes('主支 A')&&landing.text.includes(material.name)&&landing.text.includes('v'+material.version),landing);
      check('D09_MATERIAL_COLD_OPEN_ZERO_WRITE '+width,await dump()===materialCommitted&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===coldDrafts);
      await ctl('#ewOverrideOverview > summary');await ctl('[data-ew-reveal-overrides="face"]');
      const materialProbe=await call(controlProbe,primary+'mode');
      const materialControl=await read('(()=>{const e=document.querySelector('+JSON.stringify(primary+'mode')+'),closed=[];for(let d=e.closest("details");d;d=d.parentElement?.closest("details"))if(!d.open)closed.push(d.querySelector("summary")?.textContent);return {field:document.activeElement.dataset.ewField,mode:e.value,hasValue:!!document.querySelector('+JSON.stringify(primary+'value')+'),label:e.closest(".ew-override").textContent,closed};})()');
      console.log('P4549_FIXED_MATERIAL_REVEAL '+JSON.stringify({width,materialProbe,materialControl}));
      check('D09_DISCOVERY_REVEAL_MATERIAL_TARGET '+width,controlWithinClip(materialProbe)&&materialProbe.active&&materialControl.field==='application.targets.1.overrides.primaryA.mode'&&materialControl.mode==='saved'&&!materialControl.hasValue&&materialControl.closed.length===0&&materialControl.label.includes(material.name)&&materialControl.label.includes('v'+material.version),{materialProbe,materialControl});
      check('D09_MATERIAL_REVEAL_ZERO_WRITE '+width,await dump()===materialCommitted&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===coldDrafts&&exactMaterial(await materialState()));
      await preview();check('D09_MATERIAL_UNEDITED_PREVIEW '+width,await read("$('ewReview').querySelectorAll('.ew-diff').length===0")&&await dump()===materialCommitted&&await sameHistory());
      await ctl('#ewCancelPreview');check('D09_MATERIAL_UNEDITED_CANCEL '+width,await dump()===materialCommitted&&await sameHistory()&&await read('JSON.stringify(ReferenceWorkspace.getEngineeringDrafts())')===coldDrafts&&exactMaterial(await materialState()));
      await ctl('#ewClose');
    }
    check('D09_DISCOVERY_NO_EXCEPTIONS',exceptionCount()===errors);
  }finally{
    await read('delete window.__p4549History;EngineeringWorkspace.close();void 0');
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
