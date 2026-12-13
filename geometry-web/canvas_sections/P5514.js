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
  const select=async(selector,value)=>{
    const options=await read(`Array.from(document.querySelector(${JSON.stringify(selector)}).options).map(o=>o.value)`),index=options.indexOf(String(value));
    if(index<0)throw Error('P5514 option '+selector+' '+value);await ctl(selector);
    await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await frames();
    if(await read(`document.querySelector(${JSON.stringify(selector)}).value`)!==String(value))throw Error('P5514 select '+selector);};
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
    const views=[...o.querySelectorAll('svg.ig-candidate-view')].map(v=>({sides:[...new Set([...v.querySelectorAll('line')].map(l=>l.dataset.candidateSide))].sort().join('+'),
      title:v.querySelector(':scope > title')?.textContent??null,aria:v.getAttribute('aria-label'),
      rect:(r=>r?[+r.getAttribute('x'),+r.getAttribute('y'),+r.getAttribute('width'),+r.getAttribute('height')]:null)(v.querySelector('rect.ig-candidate-cell'))}));
    const defs=(o.closest('dialog').querySelector('.impact-definitions')?.textContent||'').replace(/\\s+/g,' ');
    return {state:o.dataset.candidateState,token:+o.dataset.candidateToken,rule:o.dataset.candidateRule,cell:o.dataset.candidateCell,beforeCell:o.dataset.candidateBeforeCell??null,views,
      region:o.getAttribute('aria-label'),candidateDefs:defs.slice(defs.lastIndexOf('候選來源')),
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
  // Same oracle at cell (i,j): pitch 917 shifts u, pitch 400 shifts v; v splits 400 into n parts.
  const at=(i,n,j=0)=>({u:U.map(c=>c+917*i),v:Array.from({length:n-1},(_,k)=>400*j+400/n*(k+1)),lo:916+917*i,hi:1833+917*i,top:400*j,bottom:400*j+400});
  const geometryAt=(rows,{u,v,lo,hi,top,bottom},label)=>{
    const ru=rows.filter(l=>l.axis==='u'),rv=rows.filter(l=>l.axis==='v');
    check(label,JSON.stringify(ru.map(l=>[l.index,l.c]))===JSON.stringify(u.map((c,k)=>[k,c]))&&JSON.stringify(rv.map(l=>[l.index,l.c]))===JSON.stringify(v.map((c,k)=>[k,c]))&&
      ru.every(l=>JSON.stringify(l.seg)===JSON.stringify([l.c,top,l.c,bottom]))&&rv.every(l=>JSON.stringify(l.seg)===JSON.stringify([lo,l.c,hi,l.c])),{rows,u,v,lo,hi,top,bottom});
  };
  // D19a: a selector is all-cells or one cell. Literal wording the overlay must use for each.
  const ALL=c=>`每個主格（以 cell (${c.join(', ')}) 為例）`,ONE=c=>`指定 cell (${c.join(', ')})`;
  // Text, <title> and aria-label of every figure must name the same range.
  const named=(e,names,kinds)=>JSON.stringify(e.views.map(v=>[v.title,v.aria]))===JSON.stringify(names.map((name,k)=>[name,`來源 31／rule 1 · ${name} · ${kinds.at(k)}`]));
  // Fixture only: isolated native scene. PANEL source 31; surface 3 + timber 0
  // exist solely so a foreign timber-edit candidate can be prepared later.
  const seed=(extra=[])=>read(`(async()=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();
    if(window.InfiniteGridWorkspace?.isOpen)InfiniteGridWorkspace.close(true,true);
    if(!(await apiRequest('reset')).ok)throw Error('P5514 reset');
    for(const line of ['grid-system 31 name-hex 5235 main-along none u repeat-panel 915 gap 2 from 0 v repeat 0 400',
      'surface 3 origin 0 0 5000 u +x v +y outline 0,0 1000,0 1000,1000 0,1000','timber 0 27 20 role boundary','place 0 on 3 at-face e0 +u +n',...${JSON.stringify(extra)}]){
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
      // The overlay sits after the dialog's actions: opening it never pushes
      // confirm/cancel out of reach (1400×900 needs no scroll to click them).
      const layout=await read(`(()=>{const d=document.querySelector('dialog.reference-impact[open]');d.scrollTop=0;const r=d.getBoundingClientRect(),
        a=d.querySelector('.impact-actions').getBoundingClientRect(),o=d.querySelector('.ig-candidate-overlay').getBoundingClientRect(),
        box=id=>d.querySelector(id).getBoundingClientRect(),seen=b=>b.width>0&&b.top>=Math.max(0,r.top)&&b.bottom<=Math.min(innerHeight,r.bottom)&&b.left>=0&&b.right<=innerWidth;
        return {actionsBeforeOverlay:o.top>=a.bottom-0.5,confirm:seen(box('#impact-confirm')),cancel:seen(box('#impact-cancel')),
          confirmY:[box('#impact-confirm').top,box('#impact-confirm').bottom],dialog:[r.top,r.bottom],vh:innerHeight};})()`);
      check(tag+'_ACTIONS_BEFORE_OVERLAY',layout.actionsBeforeOverlay,layout);
      if(width===1400)check(tag+'_ACTIONS_VISIBLE_WITHOUT_SCROLL',layout.confirm&&layout.cancel,layout);
      let o=await overlay();const reads=candidateReads(await log());
      check(tag+'_OVERLAY_READS_OWN_TOKEN_ONCE',reads.length===1&&reads.at(0)===`grid-rule-candidate-query reference ${o.token} side after system 31 rule 1 cell 0 0`&&o.rule==='1'&&o.cell==='0,0',{reads,o});
      geometry(o.after,tag+'_OVERLAY');
      check(tag+'_OVERLAY_CELL_RECT',JSON.stringify(o.rect)==='[916,0,917,400]'&&o.before.length===0,o);
      check(tag+'_OVERLAY_NATIVE_METRICS',o.text.includes('u：917 mm，7 等分，每份 131 mm；v：400 mm，2 等分，每份 200 mm')&&o.text.includes('不能用來放材或建立參考線'),o.text);
      check(tag+'_OVERLAY_NO_FORMAL_PICK',o.picks===0,o);
      check(tag+'_OVERLAY_REGION_NAMED',o.region==='候選子線 · 尚未寫入',o.region);
      check(tag+'_CREATE_ALL_CELLS_NAMED_AS_EXAMPLE',(await log()).some(c=>c.startsWith('line preview grid-source-rule 31 create ')&&c.includes(' selector all-cells '))&&
        o.text.startsWith(ALL(['0','0'])+'：實線為候選子線；')&&named(o,[ALL(['0','0'])],['候選子線'])&&o.candidateDefs.includes('每個主格'),o);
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
      check(tag+'_DELETE_ALL_CELLS_NAMED_AS_EXAMPLE',(await source()).rules[0].selector.kind==='all-cells'&&
        o.text.startsWith(ALL(['0','0'])+'：確認後移除虛線所示的子線。')&&named(o,[ALL(['0','0'])],['目前子線']),o);
      await cancelDialog();
      check(tag+'_DELETE_CANCEL_KEEPS_RULE',(await source()).rules.length===1);
      await ctl('#igRuleCancel');
      if(await read(`!!$('igDiscardDraft')&&!$('igDiscardDraft').disabled`)){await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');}
      else await read('InfiniteGridWorkspace.close(true,true);true');
      await waitForUI(`!$('infiniteGridWorkspace').open`,15000);await frames();
      // 8. Valid edits (I25a: a selector change is a legal edit). Fixture: the
      // rule is seeded natively; the edit itself is real input. Each side is
      // read in a cell its own rule covers; nothing is written.
      // expect.before/after: the cell each side is read in ('PICK' = the main cell
      // clicked on the canvas); expect.scope: literal range wording of each side.
      const edit=async(name,rule,input,expect)=>{
        await seed([rule]);await openSource();
        await waitForUI(`${idle}&&!!document.querySelector('[data-ig-rule-key="1"] [data-ig-rule-action="edit"]')`,15000);
        let picked=null;
        if(expect.pick){
          // Real pointer click on another main cell of the workspace canvas.
          const p=await read(`(()=>{const v=$('igGridView');v.scrollIntoView({block:'center',inline:'nearest'});const r=v.getBoundingClientRect();return {x:r.left+r.width*.62,y:r.top+r.height*.58};})()`);
          await frames();await click(p.x,p.y);await sleep(200);await frames();
          picked=(await read(`document.querySelector('#igGridView [data-ig-selected]')?.dataset.igSelected??null`))?.split(',')??null;
          check(tag+name+'_FIXTURE_PICKED_ANOTHER_MAIN_CELL',!!picked&&picked.length===2&&picked.join()!==expect.pick.not.join(),picked);
          if(expect.before==='PICK')expect.before=picked;
          if(expect.after==='PICK')expect.after=picked;
          expect.scope=expect.scope(picked);
        }
        await ctl('[data-ig-rule-key="1"] [data-ig-rule-action="edit"]');await input();
        const w=await dump();await read('window.__p5514.log.length=0;true');
        await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
        await until(tag+name+'_READY',ready);
        const e=await overlay(),r=candidateReads(await log());
        check(tag+name+'_READS_OWN_CELLS',r.length===2&&r[0]===`grid-rule-candidate-query reference ${e.token} side before system 31 rule 1 cell ${expect.before.join(' ')}`&&
          r[1]===`grid-rule-candidate-query reference ${e.token} side after system 31 rule 1 cell ${expect.after.join(' ')}`&&
          e.cell===expect.after.join(',')&&e.beforeCell===expect.before.join(','),{r,e});
        geometryAt(e.before,at(+expect.before[0],expect.n[0],+expect.before[1]),tag+name+'_BEFORE_DASHED');
        geometryAt(e.after,at(+expect.after[0],expect.n[1],+expect.after[1]),tag+name+'_AFTER_SOLID');
        const split=expect.before.join()!==expect.after.join();
        check(tag+name+'_VIEWS',JSON.stringify(e.views.map(v=>v.sides))===JSON.stringify(split?['before','after']:['after+before'])&&
          e.views.every((v,k)=>{const c=split&&k===0?expect.before:expect.after;return JSON.stringify(v.rect)===JSON.stringify([at(+c[0],2).lo,400*+c[1],917,400]);}),e.views);
        // The range is named from each side's selector (D19a), never from the
        // cell that happened to be queried; "範圍改變" follows the selectors.
        const [was,now]=expect.scope,changed=was!==now;
        const lead=changed?`範圍改變：原範圍為${was}，候選範圍為${now}；`:`${now}：`;
        check(tag+name+'_TEXT',e.text.includes(`v：400 mm，${expect.n[1]} 等分，每份 ${400/expect.n[1]} mm`)&&
          e.text.startsWith(lead+(split?'左圖虛線為目前子線，右圖實線為候選子線；':'虛線為目前子線，實線為候選子線；'))&&
          e.text.includes('範圍改變')===changed&&!/範圍 cell \(|SELECTOR_MISS|I25a/.test(e.text),{text:e.text,lead});
        check(tag+name+'_FIGURES_NAMED_BY_SELECTOR',named(e,split?[`原範圍：${was}`,`候選範圍：${now}`]:[changed?`原範圍：${was}；候選範圍：${now}`:now],
          split?['目前子線','候選子線']:['目前與候選子線']),e.views);
        check(tag+name+'_AGREES_WITH_DEFINITIONS',e.candidateDefs.includes(now.startsWith('每個主格')?'：每個主格；':`：${now}；`),e.candidateDefs);
        if(width===390)check(tag+name+'_FITS_NARROW',await read(`(()=>{const d=document.querySelector('dialog.reference-impact[open]'),r=d.getBoundingClientRect();
          return [...d.querySelectorAll('.ig-candidate-view')].every(v=>{const b=v.getBoundingClientRect();return b.width>0&&b.left>=r.left-1&&b.right<=r.right+1;})&&document.documentElement.scrollWidth<=innerWidth;})()`));
        await cancelDialog();check(tag+name+'_ZERO_WRITE',(await dump())===w&&(await source()).rules.length===1);
        await ctl('#igRuleCancel');
        if(await read(`!!$('igDiscardDraft')&&!$('igDiscardDraft').disabled`)){await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');}
        else await read('InfiniteGridWorkspace.close(true,true);true');
        await waitForUI(`!$('infiniteGridWorkspace').open`,15000);await frames();
      };
      await edit('_EDIT_MOVE_CELL','grid-source-rule 31 create name-hex 41 selector cell 0 0 divide 7 2',
        ()=>fill('#igRuleCellI','1'),{before:['0','0'],after:['1','0'],n:[2,2],scope:[ONE(['0','0']),ONE(['1','0'])]});
      await edit('_EDIT_CELL_TO_ALL','grid-source-rule 31 create name-hex 41 selector cell 1 0 divide 7 2',
        async()=>{await select('#igRuleSelector','all-cells');await fill('#igRuleV','4');},{before:['1','0'],after:['1','0'],n:[2,4],scope:[ONE(['1','0']),ALL(['1','0'])]});
      await edit('_EDIT_ALL_TO_CELL','grid-source-rule 31 create name-hex 41 selector all-cells divide 7 2',
        async()=>{await select('#igRuleSelector','cell');await fill('#igRuleCellI','1');await fill('#igRuleCellJ','0');await fill('#igRuleV','4');},{before:['1','0'],after:['1','0'],n:[2,4],scope:[ALL(['1','0']),ONE(['1','0'])]});
      await edit('_EDIT_DIVISIONS','grid-source-rule 31 create name-hex 41 selector cell 0 0 divide 7 2',
        ()=>fill('#igRuleV','4'),{before:['0','0'],after:['0','0'],n:[2,4],scope:[ONE(['0','0']),ONE(['0','0'])]});
      // 8b. Another main cell is selected on the canvas first. It is only a
      // display sample: a cell that a selector names outranks it, and an
      // all-cells side shown in it is still called 每個主格 (D19a, R32).
      await edit('_PICKED_CELL_TO_ALL','grid-source-rule 31 create name-hex 41 selector cell 1 0 divide 7 2',
        ()=>select('#igRuleSelector','all-cells'),{pick:{not:['1','0']},before:['1','0'],after:['1','0'],n:[2,2],scope:()=>[ONE(['1','0']),ALL(['1','0'])]});
      await edit('_PICKED_ALL_TO_CELL','grid-source-rule 31 create name-hex 41 selector all-cells divide 7 2',
        async()=>{await select('#igRuleSelector','cell');await fill('#igRuleCellI','1');await fill('#igRuleCellJ','0');},{pick:{not:['1','0']},before:['1','0'],after:['1','0'],n:[2,2],scope:()=>[ALL(['1','0']),ONE(['1','0'])]});
      await edit('_PICKED_ALL_DIVISIONS','grid-source-rule 31 create name-hex 41 selector all-cells divide 7 2',
        ()=>fill('#igRuleV','4'),{pick:{not:['0','0']},before:'PICK',after:'PICK',n:[2,4],scope:picked=>[ALL(picked),ALL(picked)]});
      check(tag+'_NO_UNCAUGHT_EXCEPTIONS',exceptionCount()===exceptions);
    }
    // 9. A viewport tall enough that the dialog is not height-capped (at 900 the
    // 85vh cap alone hides a growing box): only the overlay's fixed height keeps
    // the buttons still when the lines and the longer status text arrive.
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:1400,deviceScaleFactor:1,mobile:false});
    await seed();await recorder();await openSource();
    await ctl('#igRuleAdd');await fill('#igRuleName','R14 疊圖');await fill('#igRuleU','7');await fill('#igRuleV','2');
    await gate();await ctl('#igRulePreview');await waitForUI(dialogOpen,15000);
    await until('TALL_LAYOUT_LOADING',`document.querySelector('dialog.reference-impact[open] .ig-candidate-overlay')?.dataset.candidateState==='loading'`);
    const tallRect=`(()=>{const d=document.querySelector('dialog.reference-impact[open]'),r=d.getBoundingClientRect(),o=d.querySelector('.ig-candidate-overlay').getBoundingClientRect(),
      box=id=>{const b=d.querySelector(id).getBoundingClientRect();return [b.left,b.top,b.right,b.bottom];},seen=b=>b[2]>b[0]&&b[1]>=Math.max(0,r.top)&&b[3]<=Math.min(innerHeight,r.bottom);
      return {confirm:box('#impact-confirm'),cancel:box('#impact-cancel'),overlay:[o.top,o.bottom],dialog:[r.top,r.bottom],vh:innerHeight,scroll:[d.scrollHeight,d.clientHeight],
        uncapped:d.scrollHeight<=d.clientHeight+1&&r.top>0&&r.bottom<innerHeight,visible:seen(box('#impact-confirm'))&&seen(box('#impact-cancel'))};})()`;
    const t0=await read(tallRect);await release();await until('TALL_LAYOUT_READY',ready);await frames();const t1=await read(tallRect);
    check('TALL_FIXTURE_DIALOG_NOT_HEIGHT_CAPPED',t0.uncapped&&t1.uncapped&&t1.vh===1400,{t0,t1});
    check('TALL_LINES_DO_NOT_MOVE_ACTIONS',JSON.stringify([t0.confirm,t0.cancel,t0.overlay,t0.dialog])===JSON.stringify([t1.confirm,t1.cancel,t1.overlay,t1.dialog]),{t0,t1});
    check('TALL_ACTIONS_VISIBLE_WITHOUT_SCROLL',t0.visible&&t1.visible,{t0,t1});
    await cancelDialog();await ctl('#igRuleCancel');
    if(await read(`!!$('igDiscardDraft')&&!$('igDiscardDraft').disabled`)){await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');}
    else await read('InfiniteGridWorkspace.close(true,true);true');
    await waitForUI(`!$('infiniteGridWorkspace').open`,15000);await frames();
    check('TALL_NO_UNCAUGHT_EXCEPTIONS',exceptionCount()===exceptions);
  }finally{
    await release().catch(()=>{});await restore().catch(()=>{});
    await send('Emulation.clearDeviceMetricsOverride').catch(()=>{});
  }
};
