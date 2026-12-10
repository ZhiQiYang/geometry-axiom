'use strict';
/* Y6 browser supplement: normal example-menu entry, trusted CDP input, actual
 * /model/space-preview, and the shipped error/retry controls. The producer's
 * existing rectangle example is the fixture; no active UI state is injected.
 * This section compares scene text, saved project/history data and history
 * identities. Exact native World/undo/redo memcmp is the separate W01–W10 gate.
 */
module.exports=async helpers=>{
  const {send,eval_,click,waitForUI,makeCheck,exceptionCount}=helpers;
  console.log('=== P4956. Y6 補高度拒絕訊息與正常介面恢復 ===');
  const check=makeCheck({prefix:'P4956 ',throwOnFail:true}),exceptions=exceptionCount(),results=[];
  const read=async expression=>{
    const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;
  };
  const key=async(key,code,windowsVirtualKeyCode,modifiers=0)=>{
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key,code,windowsVirtualKeyCode,modifiers});
  };
  const settle=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const shown=selector=>read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e?.getBoundingClientRect();return !!r&&r.width>0&&r.height>0&&!e.hidden&&getComputedStyle(e).visibility!=='hidden';})()`);
  async function control(selector){
    if(await read(`document.querySelector(${JSON.stringify(selector)})?.closest('#fileMenuPop')?.hidden===true`))await control('#fileMenuBtn');
    await read(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'center',inline:'nearest'});void 0`);await settle();
    const point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)return null;const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);return {x,y,visible:r.width>0&&r.height>0,disabled:!!e.disabled,reachable:hit===e||e.contains(hit)};})()`);
    check('CONTROL_REACH '+selector,!!point&&point.visible&&point.reachable&&!point.disabled,point);
    await click(point.x,point.y);await settle();
  }
  async function input(selector,value){
    await control(selector);await key('a','KeyA',65,2);await key('Backspace','Backspace',8);
    if(value)await send('Input.insertText',{text:value});
    await key('Tab','Tab',9);await settle();
    check('INPUT_VALUE '+selector,await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(value)}`));
  }
  const pin=()=>read(`(async()=>{
    const h=ReferenceWorkspace.history,r=await apiRequest('dump');if(!r.ok)throw Error('P4956 dump');
    const encode=value=>{const seen=new Map();return JSON.stringify(value,(_key,v)=>{
      if(v&&typeof v==='object'){if(seen.has(v))return {$ref:seen.get(v)};seen.set(v,seen.size);
        if(v instanceof Map)return {$map:[...v]};if(v instanceof Set)return {$set:[...v]};}return v;});};
    const formal=()=>encode({frame:h.frame,undo:h.undo,redo:h.redo,group:h.group,limit:h.limit,
      blockCoreRedo:h.blockCoreRedo,boundaryPreview:h.boundaryPreview??null});
    window.__p4956Pin={history:h,frame:h.frame,undo:h.undo.slice(),redo:h.redo.slice(),group:h.group,
      context:ReferenceWorkspace.context(),world:r.text,formal,bytes:formal(),revision:ReferenceWorkspace.getEvidenceState().nativeRevision};
    return true;
  })()`);
  const unchanged=async id=>{
    const result=await read(`(async()=>{const p=window.__p4956Pin,h=ReferenceWorkspace.history,r=await apiRequest('dump');
      const same=(a,b)=>a.length===b.length&&a.every((entry,i)=>entry===b[i]);return {
      scene:r.ok&&r.text===p.world,formal:p.formal()===p.bytes,
      history:h===p.history&&h.frame===p.frame&&h.group===p.group&&same(h.undo,p.undo)&&same(h.redo,p.redo),
      context:ReferenceWorkspace.context()===p.context,revision:ReferenceWorkspace.getEvidenceState().nativeRevision===p.revision};})()`);
    check(id+' SCENE_PROJECT_HISTORY_UNCHANGED',Object.values(result).every(value=>value===true),result);
  };
  try{
    for(const size of [{width:1400,height:900},{width:390,height:844}]){
      await send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:size.width<=560});await settle();
      await waitForUI(`connection.phase==='ready'&&!ReferenceWorkspace.getEvidenceState().blocked`);
      if(await read(`document.querySelector('#exampleMenuPop')?.hidden===true`))await control('#exampleMenuBtn');
      await control('#btnSpaceModelTrial');
      await waitForUI(`document.querySelector('#smWorkspace')?.open&&SpaceModelWorkspace.snapshot().phase==='preview'&&SpaceModelWorkspace.snapshot().sourceKind==='example'&&!SpaceModelWorkspace.snapshot().stale`,30000);
      check(size.width+' REAL_EXAMPLE_PREVIEW',await read(`SpaceModelWorkspace.snapshot().resultSummary?.closed===true&&SpaceModelWorkspace.snapshot().viewer?.triangleCount>0`));
      // Set the positive baseline through the real form, independently of the
      // service example's height and the UI's new-model height default.
      if(await shown('#smTabSetup'))await control('#smTabSetup');
      await input('#smHeight','3000');await control('#smPreview');
      await waitForUI(`SpaceModelWorkspace.snapshot().phase==='preview'&&!SpaceModelWorkspace.snapshot().stale`,30000);
      check(size.width+' EXPLICIT_3000_BASELINE',await read(`SpaceModelWorkspace.snapshot().resultSummary?.bottom===0&&SpaceModelWorkspace.snapshot().resultSummary?.top===3000`));
      for(const row of [
      {id:'Y6-W05',field:'#smBottom',bad:'',good:'0',where:'牆底標高',raw:'請明確填寫牆底標高；若從 z=0 起請填 0。圖面 z 是位置，不能代替牆底。'},
      {id:'Y6-W06',field:'#smHeight',bad:'0',good:'3000',where:'牆高',raw:'請填寫牆高（大於 0 的整數 mm）。'},
      ]){
      const label=size.width+' '+row.id;
      if(await shown('#smTabSetup'))await control('#smTabSetup');
      await input(row.field,row.bad);await pin();await control('#smPreview');
      await waitForUI(`SpaceModelWorkspace.snapshot().phase==='error'`);
      const state=await read(`(()=>{const status=document.querySelector('#smStatus'),message=status.textContent;
        const tops=['位置：','原因：','修改：'].map(label=>{const at=message.indexOf(label);if(at<0)return null;
          const range=document.createRange();range.setStart(status.firstChild,at);range.setEnd(status.firstChild,at+label.length);return range.getBoundingClientRect().top;});
        return {message,tops,whiteSpace:getComputedStyle(status).whiteSpace,
        focused:document.activeElement===document.querySelector(${JSON.stringify(row.field)}),
        retry:!document.querySelector('#smPreview').disabled,createDisabled:document.querySelector('#smCreate').disabled};})()`);
      check(label+' WHERE_WHY_FIX_RAW',state.message.includes('位置：')&&state.message.includes(row.where)&&state.message.includes('\n原因：')&&state.message.includes('\n修改：')&&state.message.includes('更新預覽')&&state.message.includes('診斷：')&&state.message.endsWith(row.raw)&&state.whiteSpace==='pre-wrap'&&state.tops.every(Number.isFinite)&&state.tops[0]<state.tops[1]&&state.tops[1]<state.tops[2],state);
      check(label+' FOCUS_AND_RETRY',state.focused&&state.retry&&state.createDisabled,state);
      await unchanged(label);
      await input(row.field,row.good);await control('#smPreview');
      await waitForUI(`SpaceModelWorkspace.snapshot().phase==='preview'&&!SpaceModelWorkspace.snapshot().stale`,30000);
      check(label+' REAL_PREVIEW_RECOVERS',await read(`SpaceModelWorkspace.snapshot().resultSummary?.closed===true&&SpaceModelWorkspace.snapshot().resultSummary?.bottom===0&&SpaceModelWorkspace.snapshot().resultSummary?.top===3000`));
      await unchanged(label+' RECOVERY');
      if(!await read(`document.querySelector('#smConfirmFaces').checked`))await control('#smConfirmFaces');
      check(label+' EXPLICIT_REVIEW_CAN_CONTINUE',await read(`!document.querySelector('#smCreate').disabled`));
      results.push({id:row.id,...size,status:'pass',entry:'normal-example-menu',repair:'trusted-keyboard-and-real-host-preview'});
      }
      await control('#smClose');
    }
    check('NO_NEW_BROWSER_EXCEPTION',exceptionCount()===exceptions);
  }finally{
    if(await read(`document.querySelector('#smWorkspace')?.open===true`))await control('#smClose');
    await read('delete window.__p4956Pin;void 0');
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
  console.log('P4956_RESULT '+JSON.stringify({schema:'geometry-y6-workflow-browser/1',expectedCases:['Y6-W05','Y6-W06'],
    expectedWidths:[1400,390],completed:results.length===4,cases:results,nativeByteObserver:'tests/test_y6_workflow_refusals.js'}));
};
