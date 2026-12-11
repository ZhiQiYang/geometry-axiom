'use strict';
/* R14 / #514 redesign: overlay of native candidate child lines inside the grid
 * editor's own I8a impact dialog (D19a, I8a, R32), under the H4-01 exclusive
 * preview policy. Fixture construction (native reset/seed lines, the foreign
 * timber-edit candidate and the replacing ordinary preview) is labelled; every
 * measured rule action uses real pointer clicks and key input. A transport
 * recorder only observes commands and can delay candidate reads; it never
 * edits a reply. Coordinates are checked against literal oracle values. */
module.exports=async helpers=>{
  const {send,eval_,click,sleep,waitForUI,makeCheck,exceptionCount}=helpers;
  console.log('=== P5514. R14 確認前候選子線疊圖與 H4-01 預覽仲裁 ===');
  const check=makeCheck({prefix:'P5514 ',throwOnFail:true}),exceptions=exceptionCount();
  const read=async expression=>{const r=await eval_(expression);if(r?.__err)throw Error('P5514 evaluate '+r.__err);return r;};
  const frames=()=>read('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))');
  const key=async(name,code,vk,modifiers=0)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});};
  const ctl=async selector=>{
    const p=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e||e.disabled)return null;e.scrollIntoView({block:'center',inline:'nearest'});const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,h:r.height};})()`);
    if(!p||!p.w||!p.h)throw Error('P5514 control unavailable '+selector);
    await frames();await click(p.x,p.y);await sleep(60);await frames();
  };
  const fill=async(selector,value)=>{await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await frames();
    if(await read(`document.querySelector(${JSON.stringify(selector)}).value`)!==String(value))throw Error('P5514 field input '+selector);};
  const api=cmd=>read(`apiRequest(${JSON.stringify(cmd)})`);
  const dump=async()=>{const r=await api('dump');if(!r.ok)throw Error('P5514 dump');return r.text;};
  const source=async()=>(await api('objects')).gridSystems.find(s=>s.id===31);
  const historyCount=()=>read(`(()=>{const h=ReferenceWorkspace.history;return JSON.stringify([h.undo.length,h.redo.length]);})()`);
  const dialogOpen=`!!document.querySelector('dialog.reference-impact[open]')`;
  const idle=`$('infiniteGridWorkspace')?.open&&!$('infiniteGridWorkspace').classList.contains('ig-busy')&&!oc.busy`;
  const overlay=()=>read(`(()=>{const o=document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay');if(!o)return null;
    const lines=side=>[...o.querySelectorAll('line.ig-candidate-'+side)].map(l=>({axis:l.dataset.candidateAxis,index:+l.dataset.candidateIndex,c:+l.dataset.candidateCoordinate,
      seg:[+l.getAttribute('x1'),+l.getAttribute('y1'),+l.getAttribute('x2'),+l.getAttribute('y2')]}));
    const cell=o.querySelector('rect.ig-candidate-cell');
    return {state:o.dataset.candidateState,token:+o.dataset.candidateToken,rule:o.dataset.candidateRule,cell:o.dataset.candidateCell,
      text:o.querySelector('[data-candidate-status]').textContent,before:lines('before'),after:lines('after'),
      rect:cell?[+cell.getAttribute('x'),+cell.getAttribute('y'),+cell.getAttribute('width'),+cell.getAttribute('height')]:null,
      picks:o.querySelectorAll('[data-face-hit],[data-rule-line-key],[data-ig-rule-ref],button').length};})()`);
  const log=()=>read('window.__p5514.log.slice()');
  const candidateReads=rows=>rows.filter(c=>c.startsWith('grid-rule-candidate-query '));
  // Literal oracle (independent of the code under test): panel 915 + gap 2,
  // anchor 0 → pitch 917; cell (0,0) spans u 916…1833 and v 0…400; 7×2 split.
  const U=[1047,1178,1309,1440,1571,1702],V=[200];
  const geometry=(rows,label)=>{
    const u=rows.filter(l=>l.axis==='u'),v=rows.filter(l=>l.axis==='v');
    check(label+'_COORDINATES',JSON.stringify(u.map(l=>l.c))===JSON.stringify(U)&&JSON.stringify(v.map(l=>l.c))===JSON.stringify(V)&&
      JSON.stringify(u.map(l=>l.index))==='[0,1,2,3,4,5]'&&JSON.stringify(v.map(l=>l.index))==='[0]',rows);
    check(label+'_FULL_CELL_SEGMENTS',u.every(l=>JSON.stringify(l.seg)===JSON.stringify([l.c,0,l.c,400]))&&v.every(l=>JSON.stringify(l.seg)===JSON.stringify([916,200,1833,200])),rows);
  };
  // Fixture only: isolated native scene. PANEL source 31; surface 3 + timber 0
  // exist solely so a foreign timber-edit candidate can be prepared later.
  const seed=()=>read(`(async()=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();
    if(window.InfiniteGridWorkspace?.isOpen)InfiniteGridWorkspace.close(true,true);
    if(!(await apiRequest('reset')).ok)throw Error('P5514 reset');
    for(const line of ['grid-system 31 name-hex 5235 main-along none u repeat-panel 915 gap 2 from 0 v repeat 0 400',
      'surface 3 origin 0 0 5000 u +x v +y outline 0,0 1000,0 1000,1000 0,1000','timber 0 27 20 role boundary','place 0 on 3 at-face e0 +u +n']){
      let r=await apiRequest('line '+line);if(r.preview){if(!r.preview.valid)throw Error('P5514 seed preview '+line);r=await apiRequest('line confirm '+r.preview.token);}
      if(!r.ok)throw Error('P5514 seed '+JSON.stringify(r));}
    if(!await renderObjects())throw Error('P5514 render');setOcTool('select');return true;})()`);
  const recorder=()=>read(`(()=>{if(!window.__p5514Original)window.__p5514Original=window.apiRequest;const original=window.__p5514Original;
    window.__p5514={log:[],gate:null,release:null};
    window.apiRequest=function(cmd,...rest){window.__p5514.log.push(cmd);const gate=window.__p5514.gate;
      if(gate&&typeof cmd==='string'&&cmd.startsWith('grid-rule-candidate-query '))return gate.then(()=>original.call(this,cmd,...rest));
      return original.call(this,cmd,...rest);};return true;})()`);
  const restore=()=>read(`(()=>{if(window.__p5514Original)window.apiRequest=window.__p5514Original;delete window.__p5514Original;delete window.__p5514;return true;})()`);
  const gate=()=>read(`(()=>{window.__p5514.gate=new Promise(r=>window.__p5514.release=r);return true;})()`);
  const release=()=>read(`(()=>{const r=window.__p5514.release;window.__p5514.gate=null;window.__p5514.release=null;r?.();return true;})()`);
  const openSource=async()=>{await read('InfiniteGridWorkspace.openSystem(31);true');await waitForUI(`${idle}&&!!$('igRuleAdd')&&!$('igRuleAdd').disabled`,15000);await frames();};
  const cancelDialog=async()=>{await ctl('#impact-cancel');await waitForUI(`!(${dialogOpen})&&${idle}`,15000);await frames();};
  const hook=()=>read('Promise.resolve(window.InfiniteGridWorkspace.retireForExternalPreview?.()).then(r=>r===undefined?null:r)');
  const until=async(name,expression)=>{let ok=true;try{await waitForUI(expression,15000);}catch(error){if(!String(error.message).startsWith('UI condition timed out'))throw error;ok=false;}
    check(name,ok,ok?undefined:await read(`({dialog:${dialogOpen},overlay:document.querySelector('.ig-candidate-overlay')?.dataset.candidateState??null,status:$('igStatus')?.textContent??null})`));};
  const ready=`document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')?.dataset.candidateState==='ready'`;
  const stale=token=>api(`grid-rule-candidate-query reference ${token} side after system 31 rule 1 cell 0 0`);

  try{
    for(const width of [1400,390]){
      const tag=String(width);
      await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===390});
      await seed();await recorder();await openSource();
      await ctl('#igRuleAdd');await fill('#igRuleName','R14 疊圖');await fill('#igRuleU','7');await fill('#igRuleV','2');
      const world=await dump(),counts=await historyCount();

      // 1. Explicit preview → overlay from the same native candidate.
      await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      await until(tag+'_OVERLAY_READY',ready);
      let o=await overlay();const reads=candidateReads(await log());
      check(tag+'_OVERLAY_READS_OWN_TOKEN_ONCE',reads.length===1&&reads.at(0)===`grid-rule-candidate-query reference ${o.token} side after system 31 rule 1 cell 0 0`&&o.rule==='1'&&o.cell==='0,0',{reads,o});
      geometry(o.after,tag+'_OVERLAY');
      check(tag+'_OVERLAY_CELL_RECT',JSON.stringify(o.rect)==='[916,0,917,400]'&&o.before.length===0,o);
      check(tag+'_OVERLAY_NATIVE_METRICS',o.text.includes('u：917 mm，7 等分，每份 131 mm；v：400 mm，2 等分，每份 200 mm')&&o.text.includes('不能用來放材或建立參考線'),o.text);
      check(tag+'_OVERLAY_NO_FORMAL_PICK',o.picks===0,o);
      check(tag+'_PREVIEW_AND_READ_ZERO_WRITE',(await dump())===world&&(await source()).nextRuleKey===1&&(await source()).rules.length===0&&(await historyCount())===counts);
      const held=await hook();
      check(tag+'_HOLD_REFUSES_EXTERNAL_PREVIEW',held?.ok===false&&held.code==='PENDING'&&held.pendingOwner==='grid-rule-preview'&&/網格工作區有候選待確認/.test(held.error),held);
      const external=await read(`ReferenceWorkspace.prepareExternalPreview({kind:'timber-edit'}).then(()=>'resolved',e=>e.message)`);
      check(tag+'_CENTRAL_PREFLIGHT_REJECTS_WHILE_HELD',external!=='resolved',external);
      const stillReadable=await stale(o.token);
      check(tag+'_HOLD_KEEPS_OWN_CANDIDATE',stillReadable.ok===true&&stillReadable.candidate?.token===o.token,stillReadable);
      if(width===390){const fit=await read(`(()=>{const d=document.querySelector('dialog.reference-impact[open]'),v=d.querySelector('.ig-candidate-view').getBoundingClientRect(),r=d.getBoundingClientRect();return {ok:v.width>0&&v.left>=r.left-1&&v.right<=r.right+1&&document.documentElement.scrollWidth<=innerWidth,v:[v.left,v.right],r:[r.left,r.right],sw:document.documentElement.scrollWidth};})()`);
        check(tag+'_OVERLAY_FITS_NARROW',fit.ok,fit);}
      await cancelDialog();
      check(tag+'_CANCEL_REMOVES_OVERLAY_AND_RELEASES_HOLD',!(await read(`!!document.querySelector('.ig-candidate-overlay')`))&&(await hook())?.ok===true&&(await dump())===world&&(await historyCount())===counts);
      const after=await stale(o.token);
      check(tag+'_CANCELLED_TOKEN_UNREADABLE',after.ok===false&&after.code==='CANDIDATE_STALE',after);

      // 2. Late reply after the dialog settled is dropped.
      await gate();await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      await until(tag+'_OVERLAY_LOADING_WHILE_READ_PENDING',`document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')?.dataset.candidateState==='loading'`);
      await cancelDialog();await release();await sleep(300);await frames();
      check(tag+'_LATE_REPLY_DROPPED',await read(`document.querySelectorAll('.ig-candidate-overlay,.ig-candidate-after').length===0`)&&(await dump())===world);

      // 2b. Lines arriving must not move the dialog buttons under the pointer.
      await gate();await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      await until(tag+'_LAYOUT_LOADING',`document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')?.dataset.candidateState==='loading'`);
      const actionsRect=`JSON.stringify(document.querySelector('dialog.reference-impact[open] #impact-cancel').getBoundingClientRect())`;
      const r0=await read(actionsRect);await release();await until(tag+'_LAYOUT_READY',ready);await frames();const r1=await read(actionsRect);
      check(tag+'_LINES_DO_NOT_MOVE_ACTIONS',r0===r1,{r0,r1});
      await cancelDialog();

      // 3. Replaced candidate (fixture: another ordinary preview soft-replaces it) → stale, no lines.
      await read('window.__p5514.log.length=0;true');await gate();await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      const own=(await overlay()).token;
      const replacing=await api('line preview spec p5514 1');
      check(tag+'_FIXTURE_REPLACING_PREVIEW',replacing.preview?.token>own,replacing);
      await release();
      await until(tag+'_REPLACED_CANDIDATE_STALE',`document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')?.dataset.candidateState==='stale'`);
      o=await overlay();
      check(tag+'_REPLACED_CANDIDATE_NOT_DRAWN',o.after.length===0&&o.before.length===0&&o.rect===null&&o.text.includes('候選已失效'),o);
      await cancelDialog();
      check(tag+'_REPLACED_ZERO_WRITE',(await dump())===world&&(await historyCount())===counts);

      // 4. Foreign exclusive owner (fixture: timber-edit candidate) → native PENDING; no read, no cancel.
      const foreign=await read(`(async()=>{const revision=(await apiRequest('engineering-read')).revision;
        const r=await fetch('/timber-edit/preview',{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion},
          body:JSON.stringify({schema:'timber-edit-transaction/1',boundaryId:3,expectedRevision:String(revision),operations:[{op:'update-timber-fields',id:0,fields:{B:{mode:'direct',value:25}}}]})});
        return r.json();})()`);
      check(tag+'_FIXTURE_FOREIGN_TIMBER_CANDIDATE',foreign.ok===true&&foreign.preview?.valid===true&&Number.isInteger(foreign.preview.token),foreign);
      await read('window.__p5514.log.length=0;true');
      await ctl('#igRulePreview');await waitForUI(`${idle}&&window.__p5514.log.some(c=>c.startsWith('line preview '))`,15000);await frames();
      const status=await read(`$('igStatus').textContent`),cmds=await log();
      check(tag+'_FOREIGN_OWNER_PENDING_NO_DIALOG',!(await read(dialogOpen))&&/角材編輯候選待確認/.test(status),{status,cmds});
      check(tag+'_FOREIGN_OWNER_NOT_READ_OR_CANCELLED',candidateReads(cmds).length===0&&!cmds.some(c=>/cancel/.test(c))&&cmds.some(c=>c.startsWith('line preview grid-source-rule 31 create')),cmds);
      check(tag+'_FOREIGN_OWNER_HOOK_FREE',(await hook())?.ok===true);
      const foreignCancel=await api('timber-edit-cancel '+foreign.preview.token);
      check(tag+'_FOREIGN_CANDIDATE_INTACT',foreignCancel.ok===true&&foreignCancel.cancelled===true&&(await dump())===world,foreignCancel);

      // 5. Confirm the create; the live rule equals the overlaid candidate.
      await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      await until(tag+'_CONFIRM_OVERLAY_READY',ready);
      const confirmed=(await overlay()).after;
      await ctl('#impact-confirm');await waitForUI(`!(${dialogOpen})`,15000);await waitForUI(idle,15000);
      const live=await api('grid-rule-query system 31 rule 1 cell 0 0');
      check(tag+'_CONFIRMED_EQUALS_OVERLAY',(await source()).rules.length===1&&live.ok&&JSON.stringify(live.lines.map(l=>[l.axis,l.innerIndex,l.coordinate]))===JSON.stringify(confirmed.map(l=>[l.axis,l.index,l.c]))&&live.lines.every(l=>l.ref===null),{live,confirmed});
      await waitForUI(`${idle}&&!!document.querySelector('[data-ig-rule-key="1"] [data-ig-rule-action="edit"]')`,15000);

      // 6. Invalid candidate draws nothing (no JS-made candidate).
      await ctl('[data-ig-rule-key="1"] [data-ig-rule-action="edit"]');await fill('#igRuleU','6');
      await read('window.__p5514.log.length=0;true');const invalidWorld=await dump();
      await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);await sleep(200);
      check(tag+'_INVALID_CANDIDATE_NO_OVERLAY',await read(`$('impact-confirm').disabled&&!document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')`)&&candidateReads(await log()).length===0);
      await cancelDialog();await ctl('#igRuleCancel');
      check(tag+'_INVALID_ZERO_WRITE',(await dump())===invalidWorld);

      // 7. Delete: before lines dashed, after side reports QUERY_NOT_FOUND.
      await waitForUI(`${idle}&&!!document.querySelector('[data-ig-rule-key="1"] [data-ig-rule-action="delete"]')`,15000);
      await ctl('[data-ig-rule-key="1"] [data-ig-rule-action="delete"]');await read('window.__p5514.log.length=0;true');
      await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
      await until(tag+'_DELETE_OVERLAY_READY',ready);
      o=await overlay();const deleteReads=candidateReads(await log());
      geometry(o.before,tag+'_DELETE_BEFORE');
      check(tag+'_DELETE_SHOWS_REMOVAL',o.after.length===0&&o.text.includes('確認後移除')&&deleteReads.length===2&&deleteReads.at(0).includes(' side before ')&&deleteReads.at(1).includes(' side after '),{o,deleteReads});
      await cancelDialog();
      check(tag+'_DELETE_CANCEL_KEEPS_RULE',(await source()).rules.length===1);
      await ctl('#igRuleCancel');
      if(await read(`!!$('igDiscardDraft')&&!$('igDiscardDraft').disabled`)){await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');}
      else await read('InfiniteGridWorkspace.close(true,true);true');
      await waitForUI(`!$('infiniteGridWorkspace').open`,15000);await frames();
      check(tag+'_NO_UNCAUGHT_EXCEPTIONS',exceptionCount()===exceptions);
    }
  }finally{
    await release().catch(()=>{});await restore().catch(()=>{});
    await send('Emulation.clearDeviceMetricsOverride').catch(()=>{});
  }
};
