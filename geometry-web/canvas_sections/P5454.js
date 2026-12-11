/* R54: a committed change made from the grid binding workspace reopens the
 * target's existing non-orphan draft as the same draft. It never mints a fresh
 * draftId beside it (D57 :1108: at most one per committed target; the
 * collection then refuses the new editor's input). For an existing binding,
 * keyed boundary edit and apply reach reopen() through reopenSameDraft().
 * Detach opens its own draft directly (and falls back to reopen() if none
 * remains). A new binding's keyed boundary edit retains its selected create
 * draft through reopenSameDraft(); that separate path is covered by
 * tests/diagnostics/r01_new_binding_reopen_vm.cjs (VM, not this browser suite).
 * Native declarations build the empty fixture only. Every tested action uses
 * trusted Chromium input. Named retractions (geometry-web/grid-system-workspace.js
 * reopen()):
 *   r54_reopen_fresh_draft        `open(draft?{...target,draft}:target, true)`
 *                                 -> `open(target, true)`; killed by
 *                                 BOUNDARY_REOPEN_SAME_DRAFT and
 *                                 APPLY_REOPEN_SAME_DRAFT / *_INPUT_SAVED.
 *                                 Detach's direct open is not this mutation.
 *   r54_reopen_hides_stale_reason `if(!draft)status(` -> `status(`; killed by
 *                                 BOUNDARY_STALE_SHOWN.
 *   r54v_any_target               drop `&&matchesDraft(d,target)`; killed by
 *                                 CROSS_FRESH_EDITOR (R54 :2737).
 *   r54v_any_intent               drop `d.intent==='edit'&&`; killed by
 *                                 CROSS_FRESH_EDITOR (a create draft of the
 *                                 same source is another target, R54 :2737).
 *   r54v_prefer_other             `d.draftId===s.draftId` -> `!==`; killed by
 *                                 APPLY_SELF_PREFERRED.
 *   r54v_pick_last                `live.find(d=>d.draftId===s.draftId)||live[0]`
 *                                 -> `live.at(-1)`; killed by
 *                                 APPLY_SELF_PREFERRED.
 *   r54v_orphan                   drop `!c.orphans.includes(d.draftId)&&`;
 *                                 killed by ORPHAN_NOT_REOPENED (R54 :2737).
 * Line numbers are 公理層.md after CRLF->LF.
 * D57 :1108 allows at most one live draft per target, so no reachable state
 * holds two. APPLY_SELF_PREFERRED therefore wraps readGridDrafts for the one
 * call made directly by reopen() and puts a same-target copy of the own draft
 * first and another last, so picking a row by position fails either way;
 * every other caller sees the real collection.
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
  const all=()=>read(`(()=>{const c=ReferenceWorkspace.readGridDrafts();return {editor:document.getElementById('infiniteGridWorkspace')?.dataset.draftId??null,
    drafts:c.drafts.map(d=>JSON.stringify(d)).sort(),ids:c.drafts.map(d=>d.draftId).sort(),orphans:[...c.orphans].sort(),
    edits:c.drafts.filter(d=>d.intent==='edit'&&d.baseRef).map(d=>({draftId:d.draftId,base:d.baseRef.kind+':'+d.baseRef.id,igCellJ:d.rawForm.igCellJ,orphan:c.orphans.includes(d.draftId)}))};})()`);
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
      await renderObjects();return {boundary,placement,binding,system,hash,grid};
    })()`);
  }
  async function openBinding(id){
    await ctl('#btnZoom');await ctl(`.ocard[data-kind="grid-binding"][data-id="${id}"]`);
    // The previous inspector's button can still be in the DOM; wait for this binding's own.
    await wait(`document.getElementById('gridObjectOpen')?.closest('section')?.querySelector('h2')?.textContent==='網格配置 ${id}'`);await ctl('#gridObjectOpen');
    await wait(ready+'&&!document.getElementById("igCellI").disabled&&!!document.getElementById("igKeyedVertices")?.firstElementChild');
  }
  const closeWorkspace=async()=>{await ctl('#igClose');await wait('!document.getElementById("infiniteGridWorkspace")?.open');};
  // The undo list is capped, so a new last undo entry (not its length) marks the commit.
  // strict=false: a wrongly reopened draft (another target or an orphan) may
  // never show the binding form, so only the commit itself is awaited and the
  // named assertion below reports the wrong editor.
  async function confirmImpact(strict=true){
    await wait('!!document.querySelector(".reference-impact[open] #impact-confirm:not(:disabled)")');
    await read('window.__p5454Last=ReferenceWorkspace.history.undo.at(-1);true');await ctl('.reference-impact[open] #impact-confirm');
    const committed=ready+`&&!document.querySelector('.reference-impact[open]')&&ReferenceWorkspace.history.undo.at(-1)!==window.__p5454Last`,form=`&&!document.getElementById('igCellI').disabled&&!!document.getElementById('igKeyedVertices')?.firstElementChild`;
    if(strict)await wait(committed+form);else{await wait(committed);await holds(committed+form);}
    await sleep(300);
  }
  // Only the readGridDrafts call made directly by reopen() sees same-target
  // copies of the own draft placed first and last (see the header).
  const armSelfDecoy=own=>read(`(()=>{const original=ReferenceWorkspace.readGridDrafts,own=${JSON.stringify(own)};window.__p5454Self={hits:0,decoy:null};
    window.__p5454Restore=()=>{ReferenceWorkspace.readGridDrafts=original;delete window.__p5454Restore;};
    ReferenceWorkspace.readGridDrafts=function(...args){const c=original.apply(this,args),caller=String(new Error().stack).split('\\n').at(2)||'';
      if(!/^\\s*at reopen \\(/.test(caller))return c;const mine=c.drafts.find(d=>d.draftId===own);if(!mine)return c;
      const copy=()=>{const d=JSON.parse(JSON.stringify(mine));d.draftId=crypto.randomUUID();return d;},decoy=copy(),last=copy();
      window.__p5454Self.hits++;window.__p5454Self.decoy=decoy.draftId;window.__p5454Self.last=last.draftId;
      return {...c,drafts:[decoy,...c.drafts,last]};};return true;})()`);
  async function reopenCase(label,act){
    const f=await fixture(label==='DETACH'),base='grid-binding:'+f.binding;
    await openBinding(f.binding);
    // A retained draft: its raw input equals the committed binding again, so
    // no requireOnlyDraft guard stops the commit below.
    await fill('#igCellI','5');await fill('#igCellI','0');
    const before=await drafts(base),saved=before.rows.at(0);
    check(label+'_DRAFT_RETAINED',before.rows.length===1&&saved.draftId===before.editor&&saved.igCellI==='0'&&!saved.orphan,before);
    if(label==='APPLY')await armSelfDecoy(saved.draftId);
    await act(f);
    try{await confirmImpact();}finally{if(label==='APPLY')await read('window.__p5454Restore?.();true');}
    const after=await drafts(base);
    check(label+'_REOPEN_SAME_DRAFT',after.editor===saved.draftId&&after.rows.length===1&&after.rows.at(0).draftId===saved.draftId&&after.rows.at(0).igCellI==='0',{saved,after});
    // R54 :2736 "開啟同一份": the own draft wins over any other same-target row.
    if(label==='APPLY'){const self=await read('window.__p5454Self');check('APPLY_SELF_PREFERRED',self.hits===1&&!!self.decoy&&after.editor===saved.draftId&&after.editor!==self.decoy,{self,after});}
    // D57 :1101: the keyed edit changed the draft's boundary source, so it is stale.
    if(label==='BOUNDARY')check('BOUNDARY_STALE_SHOWN',await holds('!document.getElementById("igRepinDraft")?.hidden&&document.getElementById("igDraftNote")?.textContent==="草稿已過期；原始輸入保留，請明選重新取得基底或來源後再預覽。"'),await drafts(base));
    await fill('#igCellJ','3');
    const typed=await drafts(base);
    check(label+'_INPUT_SAVED',typed.rows.length===1&&typed.rows.at(0).draftId===saved.draftId&&typed.editor===saved.draftId&&typed.rows.at(0).igCellJ==='3'&&typed.note!=='同目標已有非孤兒網格草稿。',typed);
    await closeWorkspace();
  }
  // R54 :2736/:2737: another target's draft never opens for this target, and
  // R54 :2738: input to this target's draft leaves the other drafts alone. Two
  // other targets carry drafts: binding A (edit) and a new binding of B's own
  // source (create). B itself has none, so the reopen starts a new editor and
  // the first input creates B's own draft.
  async function crossCase(){
    const a=await fixture(false);
    await openBinding(a.binding);await fill('#igCellI','5');await fill('#igCellI','0');await closeWorkspace();
    const f=await fixture(false),base='grid-binding:'+f.binding;
    await ctl('#btnZoom');await ctl(`.ocard[data-kind="grid-system"][data-id="${f.system}"]`);await wait(`!!document.getElementById('gridObjectNewBinding')`);await ctl('#gridObjectNewBinding');
    await wait(ready+'&&!document.getElementById("igCellI").disabled');await fill('#igCellI','7');
    const created=await read(`ReferenceWorkspace.readGridDrafts().drafts.find(d=>d.draftId===document.getElementById('infiniteGridWorkspace').dataset.draftId)`);
    await closeWorkspace();
    const before=await all();
    check('CROSS_FIXTURE',created?.intent==='create'&&created.rawForm.igSystem===String(f.system)&&before.ids.includes(created.draftId)&&
      before.edits.some(d=>d.base==='grid-binding:'+a.binding&&!d.orphan)&&!before.edits.some(d=>d.base===base),{created,before});
    await openBinding(f.binding);
    await choose('#igSurface',f.placement);await ctl('#igApplyBinding');await confirmImpact(false);
    const after=await all();
    const fresh=!!after.editor&&!before.ids.includes(after.editor)&&!after.edits.some(d=>d.base===base);
    check('CROSS_FRESH_EDITOR',fresh,{editor:after.editor,before:before.ids,edits:after.edits});
    check('CROSS_OTHERS_KEPT',JSON.stringify(after.drafts)===JSON.stringify(before.drafts)&&JSON.stringify(after.orphans)===JSON.stringify(before.orphans),{before,after});
    // Typing into another target's draft would overwrite it, so input is only sent to a fresh editor.
    if(fresh)await fill('#igCellJ','3');
    const typed=await all(),mine=typed.edits.filter(d=>d.base===base);
    check('CROSS_INPUT_NEW_DRAFT',fresh&&mine.length===1&&mine.at(0).draftId===typed.editor&&mine.at(0).igCellJ==='3'&&!before.ids.includes(typed.editor)&&
      before.drafts.every(d=>typed.drafts.includes(d)),{fresh,typed,before:before.ids});
    await closeWorkspace();
  }
  // R54 :2737: an orphan draft does not open for a new object with the same
  // id. Native declarations build the fixture: delete the binding (the draft
  // becomes an orphan, D57 :1102) and declare a new binding under the same id
  // (D57 :1103: the orphan does not belong to that new object).
  async function orphanCase(){
    const f=await fixture(false),base='grid-binding:'+f.binding;
    await openBinding(f.binding);await fill('#igCellI','5');await fill('#igCellI','0');
    const orphan=(await drafts(base)).rows.at(0);await closeWorkspace();
    await read(`(async()=>{
      const commit=async line=>{let r=await apiRequest('line '+line);if(r.preview){if(!r.preview.valid)throw Error(JSON.stringify(r));r=await apiRequest('line confirm '+r.preview.token);}if(!r.ok)throw Error(line+' '+JSON.stringify(r));};
      await commit('delete grid-binding ${f.binding}');
      await commit('grid-binding ${f.binding} on-boundary ${f.boundary} from-system ${f.system} vertex outer 0 geometry-hash ${f.hash} cell 0 0 anchor 0 1 0 1');
      await renderObjects();return true;})()`);
    await openBinding(f.binding);
    const before=await all();
    check('ORPHAN_FIXTURE',!!orphan&&before.orphans.includes(orphan.draftId)&&before.ids.includes(orphan.draftId)&&before.editor!==orphan.draftId&&
      !before.edits.some(d=>d.base===base&&!d.orphan),{orphan,before});
    await choose('#igSurface',f.placement);await ctl('#igApplyBinding');await confirmImpact(false);
    const after=await all();
    check('ORPHAN_NOT_REOPENED',!!after.editor&&after.editor!==orphan?.draftId&&!before.ids.includes(after.editor),{orphan,editor:after.editor});
    // D57 :1110: the orphan stays as it was (no rebinding, no deletion).
    check('ORPHAN_KEPT',JSON.stringify(after.drafts)===JSON.stringify(before.drafts)&&JSON.stringify(after.orphans)===JSON.stringify(before.orphans),{before,after});
    await closeWorkspace();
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
  await crossCase();
  await orphanCase();
  check('NO_BROWSER_EXCEPTION',exceptionCount()===initialExceptions);
};
