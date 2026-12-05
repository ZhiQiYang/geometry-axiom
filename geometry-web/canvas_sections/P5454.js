/* R54: a committed change made from the grid binding workspace reopens the
 * target's existing non-orphan draft as the same draft. It never mints a fresh
 * draftId beside it (D57: at most one per committed target; the collection
 * then refuses the new editor's input). Three commit paths reach reopen():
 * keyed boundary edit, apply to a bearing surface, and detach a main grid.
 * Native declarations build the empty fixture only. Every tested action uses
 * trusted Chromium input. Named retractions (geometry-web/grid-system-workspace.js
 * reopen()):
 *   r54_reopen_fresh_draft        `open(draft?{...target,draft}:target, true)`
 *                                 -> `open(target, true)`; killed by
 *                                 BOUNDARY_REOPEN_SAME_DRAFT (and the other
 *                                 two *_REOPEN_SAME_DRAFT / *_INPUT_SAVED).
 *   r54_reopen_hides_stale_reason `if(!draft)status(` -> `status(`; killed by
 *                                 BOUNDARY_STALE_SHOWN.
 */
'use strict';
module.exports=async helpers=>{
  const {send,eval_,sleep,click,waitForUI,makeCheck,expectNativeDialog,exceptionCount}=helpers;
  const check=makeCheck({prefix:'P5454 '}),initialExceptions=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error('P5454 browser: '+value.__err);return value;};
  const wait=(expression,ms=20000)=>waitForUI(expression,ms);
  const holds=async(expression,ms=8000)=>{try{await waitForUI(expression,ms);return true;}catch(error){return false;}};
  const frames=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  async function key(name,code,vk,modifiers=0){for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});}
  async function point(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');let p;
    for(let attempt=0;attempt<10;attempt++){
      await read(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'center',inline:'nearest'});void 0`);await frames();
      p=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+Math.min(r.height/2,18);return {x,y,width:r.width,height:r.height,hit:e.contains(document.elementFromPoint(x,y)),disabled:e.matches(':disabled')};})()`);
      if(p.width>0&&p.height>0&&p.hit&&!p.disabled)return p;
      await sleep(60);
    }
    throw Error('P5454 unreachable '+selector+' '+JSON.stringify(p));
  }
  async function ctl(selector){const p=await point(selector);await click(p.x,p.y);await frames();}
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await frames();await sleep(120);}
  async function choose(selector,value){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P5454 missing option '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);
    await wait(`document.querySelector(${JSON.stringify(selector)})?.value===${JSON.stringify(String(value))}`);
  }
  const ready='document.getElementById("infiniteGridWorkspace")?.open&&!document.getElementById("infiniteGridWorkspace").classList.contains("ig-busy")';
  const drafts=base=>read(`(()=>{const c=ReferenceWorkspace.readGridDrafts();return {editor:document.getElementById('infiniteGridWorkspace')?.dataset.draftId??null,note:document.getElementById('igDraftNote')?.textContent??null,
    rows:c.drafts.filter(d=>d.intent==='edit'&&d.baseRef&&d.baseRef.kind+':'+d.baseRef.id===${JSON.stringify(base)}).map(d=>({draftId:d.draftId,igCellI:d.rawForm.igCellI,igCellJ:d.rawForm.igCellJ,orphan:c.orphans.includes(d.draftId)}))};})()`);
  async function fixture(withGrid){
    return read(`(async()=>{
      const commit=async line=>{let r=await apiRequest('line '+line);if(r.preview){if(!r.preview.valid)throw Error(JSON.stringify(r));r=await apiRequest('line confirm '+r.preview.token);}if(!r.ok)throw Error(line+' '+JSON.stringify(r));};
      const free=await apiRequest('newid 2');if(!free.ok||!Array.isArray(free.surfaces)||free.surfaces.length!==2)throw Error('newid surfaces contract');
      const [boundary,placement]=free.surfaces,dump=(await apiRequest('dump')).text;
      for(const id of free.surfaces)if(dump.split('\\n').some(line=>new RegExp('^(boundary|placement|derived-placement|surface) '+id+' ').test(line)))throw Error('surface id occupied');
      await commit('boundary '+boundary+' outline 100,200 1300,200 1300,1000 100,1000');
      const system=(await apiRequest('newid')).gridSystem;await commit('grid-system '+system+' name-hex 5235342072656f70656e main-along none u repeat 0 600 v repeat 0 400');
      const hash=(await apiRequest('boundary '+boundary)).geometryFingerprint,binding=(await apiRequest('newid')).gridBinding;
      await commit('grid-binding '+binding+' on-boundary '+boundary+' from-system '+system+' vertex outer 0 geometry-hash '+hash+' cell 0 0 anchor 0 1 0 1');
      await commit('placement '+placement+' on boundary '+boundary+' origin 0 0 0 u +x v +y');
      let grid=null;if(${withGrid}){grid=(await apiRequest('newid')).grid;await commit('grid '+grid+' on '+placement+' from-binding '+binding);}
      await renderObjects();return {boundary,placement,binding,grid};
    })()`);
  }
  async function reopenCase(label,act){
    const f=await fixture(label==='DETACH'),base='grid-binding:'+f.binding;
    await ctl('#btnZoom');await ctl(`.ocard[data-kind="grid-binding"][data-id="${f.binding}"]`);await wait(`!!document.getElementById('gridObjectOpen')`);await ctl('#gridObjectOpen');
    await wait(ready+'&&!document.getElementById("igCellI").disabled&&!!document.getElementById("igKeyedVertices")?.firstElementChild');
    // A retained draft: its raw input equals the committed binding again, so
    // no requireOnlyDraft guard stops the commit below.
    await fill('#igCellI','5');await fill('#igCellI','0');
    const before=await drafts(base),saved=before.rows.at(0);
    check(label+'_DRAFT_RETAINED',before.rows.length===1&&saved.draftId===before.editor&&saved.igCellI==='0'&&!saved.orphan,before);
    const undo=await read('ReferenceWorkspace.history.undo.length');
    await act(f);
    await wait('!!document.querySelector(".reference-impact[open] #impact-confirm:not(:disabled)")');await ctl('.reference-impact[open] #impact-confirm');
    await wait(ready+`&&!document.querySelector('.reference-impact[open]')&&ReferenceWorkspace.history.undo.length===${undo+1}&&!document.getElementById('igCellI').disabled&&!!document.getElementById('igKeyedVertices')?.firstElementChild`);await sleep(300);
    const after=await drafts(base);
    check(label+'_REOPEN_SAME_DRAFT',after.editor===saved.draftId&&after.rows.length===1&&after.rows.at(0).draftId===saved.draftId&&after.rows.at(0).igCellI==='0',{saved,after});
    // D57: the keyed edit changed the draft's boundary source, so it is stale.
    if(label==='BOUNDARY')check('BOUNDARY_STALE_SHOWN',await holds('!document.getElementById("igRepinDraft")?.hidden&&document.getElementById("igDraftNote")?.textContent==="草稿已過期；原始輸入保留，請明選重新取得基底或來源後再預覽。"'),await drafts(base));
    await fill('#igCellJ','3');
    const typed=await drafts(base);
    check(label+'_INPUT_SAVED',typed.rows.length===1&&typed.rows.at(0).draftId===saved.draftId&&typed.editor===saved.draftId&&typed.rows.at(0).igCellJ==='3'&&typed.note!=='同目標已有非孤兒網格草稿。',typed);
    await ctl('#igClose');await wait('!document.getElementById("infiniteGridWorkspace")?.open');
  }
  console.log('=== P5454. R54 提交後重開同一份網格草稿 ===');
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});await frames();await key('Escape','Escape',27);
  const oldProject=await read('ReferenceWorkspace.getProjectState().id'),dirty=await read('ReferenceWorkspace.getProjectState().dirty');
  await ctl('#fileMenuBtn');await expectNativeDialog(()=>ctl('#btnNewProject'),{accept:true,message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？'});
  await wait(`!oc.focus&&!oc.busy&&!ReferenceWorkspace.busy&&ReferenceWorkspace.getProjectState().id!==${JSON.stringify(oldProject)}&&ReferenceWorkspace.context().provenance.kind==='new'`);
  if(await read(`document.querySelector('#btnCanvasView').getAttribute('aria-pressed')!=='true'`))await ctl('#btnCanvasView');
  await reopenCase('BOUNDARY',async()=>{await ctl('#igKeyedEditor > summary');await fill('#igGrowLeft','120');await ctl('#igGrowBoundary');await ctl('#igSaveBoundary');});
  await reopenCase('APPLY',async f=>{await choose('#igSurface',f.placement);await ctl('#igApplyBinding');});
  await reopenCase('DETACH',async f=>{await ctl(`[data-ig-detach="${f.grid}"]`);});
  check('NO_BROWSER_EXCEPTION',exceptionCount()===initialExceptions);
};
