/* W4 / #57: native authority for the live R14 candidate overlay.
 * Fixture creation, editing, confirmation, cancellation and history use real
 * App controls. The deliberate transport interventions are labelled:
 * NATIVE_REPLY_AUTHORITY changes one returned endpoint; LATE_REPLY holds one
 * genuine response until its editor has been discarded; LATE_PREPARE holds an
 * auto-prepare response while another real raw input is accepted; EXTERNAL_OWNER delays
 * a cancel before native delivery, then exercises an external apiRequest prepare
 * (an integration fault test, not a normal App interaction). None writes World.
 * A candidate fragment is measured by the existing Canvas section workflow.
 */
'use strict';
const {isDeepStrictEqual: same} = require('node:util');

function expectedSegments(reply) {
  const q=reply.query, cells=q.cells||[q], out=[];
  for(const cell of cells)for(const line of cell.lines||[])for(const segment of line.segments)
    out.push({rule:cell.ruleKey,cell:cell.cell,axis:line.axis,index:line.innerIndex,segment});
  return out;
}
function canonical(rows) {
  return rows.map(row=>JSON.stringify({rule:row.rule,cell:row.cell,axis:row.axis,index:row.index,segment:row.segment})).sort();
}
function singleHistoryStep(before,after,limit) {
  const kept=before.slice(Math.max(0,before.length+1-limit));
  return after.length===Math.min(before.length+1,limit)&&after.length===kept.length+1&&
    after.slice(0,-1).every((entry,i)=>entry===kept.at(i))&&!before.includes(after.at(-1));
}

module.exports = async helpers => {
  const {send,eval_,sleep,click,waitForUI,expectNativeDialog,makeCheck,exceptionCount}=helpers;
  console.log('=== P574. W4 R14 確認前原生候選子線疊圖 ===');
  const check=makeCheck({prefix:'P574 ',throwOnFail:true});
  const redCheck=makeCheck({prefix:'P574 ',throwOnFail:false});
  const initialErrors=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const wait=expression=>waitForUI(expression,15000);
  const settle=()=>wait('!oc.busy&&!ReferenceWorkspace.busy');
  const key=async(keyName,code,vk,modifiers=0)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:keyName,code,windowsVirtualKeyCode:vk,modifiers});};
  const ctl=async selector=>{
    let point;
    for(let attempt=0;attempt<12;attempt++){
      await read(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'center',inline:'nearest'});void 0`);
      await sleep(35);
      point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing control '+${JSON.stringify(selector)});const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,hit=document.elementFromPoint(x,y);return {x,y,w:r.width,h:r.height,hit:e.contains(hit),disabled:!!e.disabled,blocker:hit?{tag:hit.tagName,id:hit.id,owner:hit.closest('[id]')?.id,classes:String(hit.className),text:hit.textContent.slice(0,180),html:hit.outerHTML.slice(0,600)}:null};})()`);
      if(point.hit&&point.w&&point.h&&!point.disabled)break;
    }
    if(!point.hit||!point.w||!point.h||point.disabled){
      const shot=await send('Page.captureScreenshot',{format:'png'});
      console.log('P574_SCREENSHOT '+JSON.stringify({width:await read('innerWidth'),view:'entry-blocked',pngBase64:shot.result.data}));
      throw Error('W4 entry control unreachable '+selector+' '+JSON.stringify(point));
    }
    await click(point.x,point.y);await sleep(60);
  };
  const fill=async(selector,value)=>{
    const observed=await read('window.__w4Wire?.inputs.length??null');
    await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await sleep(35);
    if(observed!==null){
      const receipt=await read(`(()=>{const p=window.__w4Wire,events=p.inputs.slice(${observed});return {ok:events.length===1&&events.every(e=>e.trusted&&e.target===${JSON.stringify(selector.slice(1))}&&p.oneLocal(e.before,e.after,'編輯網格草稿')),width:innerWidth,sequence:p.inputs.length,events:events.map(e=>({target:e.target,trusted:e.trusted,before:e.before?.undo.length,after:e.after.undo.length,action:e.after.undo.at(-1)?.action,kind:e.after.undo.at(-1)?.kind,nativeAdded:e.before?e.after.undo.filter(entry=>!e.before.undo.includes(entry)&&entry.kind!=='local').length:null}))};})()`);
      check(`W4_RAW_INPUT_ONE_LOCAL_HISTORY ${receipt.width} ${selector} #${receipt.sequence}`,receipt.ok,receipt);
    }
  };
  const query=cmd=>read(`apiRequest(${JSON.stringify(cmd)}).then(r=>{if(!r.ok)throw Error(JSON.stringify(r));return r;})`);
  const dump=async()=>(await query('dump')).text;
  const objects=()=>query('objects');
  const leave=async()=>{if(await read(`!!$('infiniteGridWorkspace')?.open`))await ctl('#igClose');};
  const impact=()=>wait(`!!document.querySelector('.reference-impact[open]')`);
  const confirm=async()=>{await ctl('#impact-confirm');await wait(`!document.querySelector('.reference-impact[open]')`);await settle();};
  const cancelImpact=async()=>{await ctl('.reference-impact[open] .impact-actions button:first-child');await wait(`!document.querySelector('.reference-impact[open]')`);await settle();};
  const discard=async()=>{
    const observed=await read(`(()=>{const p=window.__w4Wire;if(!p)return false;p.discardBefore=p.snapshot();p.discardPreviewUnchanged=p.sameHistory(window.__w4History,p.discardBefore);return true;})()`);
    await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');await wait(`!$('infiniteGridWorkspace').open`);
    if(observed){
      const receipt=await read(`(()=>{const p=window.__w4Wire,after=p.snapshot(),before=p.discardBefore;window.__w4History=after;return {ok:p.discardPreviewUnchanged&&p.oneLocal(before,after,'捨棄網格編輯草稿'),width:innerWidth,sequence:++p.discards,previewUnchanged:p.discardPreviewUnchanged,before:before.undo.length,after:after.undo.length,action:after.undo.at(-1)?.action,kind:after.undo.at(-1)?.kind,nativeAdded:after.undo.filter(entry=>!before.undo.includes(entry)&&entry.kind!=='local').length};})()`);
      check(`W4_DISCARD_ONE_LOCAL_HISTORY ${receipt.width} #${receipt.sequence}`,receipt.ok,receipt);
    }
  };
  const newProject=async()=>{
    await leave();const dirty=await read('ReferenceWorkspace.context().dirty');await ctl('#fileMenuBtn');
    await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await settle();
  };
  const openSource=async id=>{
    await leave();
    const entry=await read(`(()=>{const card=document.querySelector('.ocard[data-kind="grid-system"][data-id="${id}"]'),r=card?.getBoundingClientRect(),hit=r?document.elementFromPoint(r.x+r.width/2,r.y+r.height/2):null;return {width:innerWidth,selected:oc.sel?.kind==='grid-system'&&oc.sel.id===${id}&&!!document.querySelector('#gridInlineInspector[data-gi-kind="source"] #gridObjectOpen'),right:document.body.classList.contains('drawer-right-open'),left:document.body.classList.contains('drawer-left-open'),cardHit:!!card?.contains(hit),blocker:hit?{tag:hit.tagName,id:hit.id,classes:String(hit.className)}:null};})()`);
    console.log('P574_ENTRY_STATE '+JSON.stringify(entry));
    if(!entry.selected){
      if(entry.right)await ctl('#toggleRight');else if(entry.left)await ctl('#toggleLeft');
      await key('f','KeyF',70);await ctl(`.ocard[data-kind="grid-system"][data-id="${id}"]`);
    }
    await wait(`!!$('gridObjectOpen')`);await ctl('#gridObjectOpen');
    await wait(`$('infiniteGridWorkspace')?.open&&!!$('igRuleAdd')&&!$('igRuleAdd').disabled`);
  };
  const selectZero=async()=>{
    await read(`$('igGridView').scrollIntoView({block:'center'});void 0`);await sleep(60);
    const point=await read(`(()=>{const view=$('igGridView'),at=(a,i)=>view.querySelector('[data-ig-axis="'+a+'"][data-ig-index="'+i+'"]'),u0=at('u',0),u1=at('u',1),v0=at('v',0),v1=at('v',1);if(!u0||!u1||!v0||!v1)throw Error('W4 exact fixture cell is not visible');const p=view.createSVGPoint();p.x=(+u0.getAttribute('x1')+(+u1.getAttribute('x1')))/2;p.y=(+v0.getAttribute('y1')+(+v1.getAttribute('y1')))/2;const q=p.matrixTransform(view.getScreenCTM());return {x:q.x,y:q.y};})()`);
    await click(point.x,point.y);
    await wait(`$('igInfoCell').textContent.includes('(0, 0)')&&$('igGridView').querySelectorAll('[data-ig-source-rule]').length===7`);
  };
  const captureHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__w4History={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit};return {undo:h.undo.length,redo:h.redo.length,limit:h.limit};})()`);
  const unchangedHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__w4History,same=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z[i]);return h.frame===b.frame&&h.limit===b.limit&&same(h.undo,b.undo)&&same(h.redo,b.redo);})()`);
  const oneHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__w4History;return h.limit===b.limit&&h.group===null&&h.redo.length===0&&(${singleHistoryStep.toString()})(b.undo,h.undo,h.limit);})()`);
  const readOverlay=()=>read(`([...document.querySelectorAll('#igGridView [data-ig-candidate-line]')].map(n=>({rule:Number(n.dataset.igCandidateLine),cell:n.dataset.igCell.split(','),axis:n.dataset.igAxis,index:Number(n.dataset.igInnerIndex),segment:JSON.parse(n.dataset.igSegment),pixels:['x1','y1','x2','y2'].map(a=>Number(n.getAttribute(a))),stroke:n.getAttribute('stroke'),dash:n.getAttribute('stroke-dasharray'),ref:n.dataset.igRuleRef})))`);
  const screenshot=async(width,view,selector)=>{
    await read(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'center'});void 0`);await sleep(60);
    const shot=await send('Page.captureScreenshot',{format:'png'});
    // The registry's pure module interface has no filesystem access. Preserve
    // the unedited CDP PNG bytes in stdout; the invoking evidence runner saves them.
    console.log('P574_SCREENSHOT '+JSON.stringify({width,view,pngBase64:shot.result.data}));
  };
  const sourceLines=()=>read(`([...document.querySelectorAll('#igGridView [data-ig-source-rule]')].map(n=>({rule:n.dataset.igSourceRule,pixels:['x1','y1','x2','y2'].map(a=>n.getAttribute(a)),stroke:n.getAttribute('stroke'),dash:n.getAttribute('stroke-dasharray')})))`);
  const note=()=>read(`$('igCandidateNote')?.textContent||''`);
  const lastCandidate=()=>read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('grid-rule-candidate-query ')&&r.data?.ok&&r.data.candidate.side==='after').at(-1)||null`);
  const until=async(name,expression,{allowRed=false}={})=>{
    let expired=false;
    try{await wait(expression);}catch(error){if(!String(error.message).startsWith('UI condition timed out at '))throw error;expired=true;}
    const observed=await read(`({ok:!!(${expression}),note:$('igCandidateNote')?.textContent||'',status:$('igStatus')?.textContent||'',lines:document.querySelectorAll('[data-ig-candidate-line]').length,wire:window.__w4Wire?.records.map(r=>({cmd:r.cmd,ok:r.data?.ok,code:r.data?.code}))})`);
    (allowRed?redCheck:check)(name,!expired&&observed.ok,{expired,...observed});
    return !expired&&observed.ok;
  };
  const candidateReady=()=>`document.querySelectorAll('#igGridView [data-ig-candidate-line]').length===7&&!!window.__w4Wire.records.filter(r=>r.cmd.startsWith('grid-rule-candidate-query ')&&r.data?.ok&&r.data.candidate.side==='after').at(-1)`;
  const installWire=()=>read(`(()=>{
    const original=window.fetch,p=window.__w4Wire={records:[],sent:[],inputs:[],discards:0,mode:'observe',held:false,prepareHeld:false,cancelHeld:false,injected:null};
    p.snapshot=()=>{const h=ReferenceWorkspace.history;return {undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit,group:h.group};};
    p.sameHistory=(before,after)=>!!before&&before.frame===after.frame&&before.limit===after.limit&&before.undo.length===after.undo.length&&before.redo.length===after.redo.length&&before.undo.every((entry,i)=>entry===after.undo[i])&&before.redo.every((entry,i)=>entry===after.redo[i]);
    p.oneLocal=(before,after,action)=>!!before&&before.frame===after.frame&&before.limit===after.limit&&after.group===null&&after.redo.length===0&&(${singleHistoryStep.toString()})(before.undo,after.undo,after.limit)&&after.undo.at(-1).kind==='local'&&after.undo.at(-1).action===action;
    const observes=event=>event.target instanceof HTMLInputElement&&!!event.target.closest('#infiniteGridWorkspace');
    const beforeInput=event=>{if(observes(event))p.beforeInput={target:event.target,before:p.snapshot()};};
    const afterInput=event=>{if(!observes(event))return;const entry={target:event.target.id,trusted:event.isTrusted,before:p.beforeInput?.target===event.target?p.beforeInput.before:null,after:p.snapshot()};p.inputs.push(entry);window.__w4History=entry.after;p.beforeInput=null;};
    document.addEventListener('beforeinput',beforeInput,true);document.addEventListener('input',afterInput);
    window.__w4Restore=()=>{window.fetch=original;document.removeEventListener('beforeinput',beforeInput,true);document.removeEventListener('input',afterInput);};
    window.fetch=async(...args)=>{
      const body=String(args[0])==='/api'?JSON.parse(args[1]?.body||'{}'):{};
      const cmd=body.cmd||'',observed=cmd.startsWith('grid-rule-candidate-query ')||cmd.startsWith('line preview grid-system ')||cmd.startsWith('line confirm ')||cmd.startsWith('line cancel-preview');
      if(cmd==='line cancel-preview'&&p.mode==='hold-cancel-send'){
        p.mode='observe';p.cancelHeld=true;await new Promise(resolve=>{p.releaseCancelSend=resolve;});
      }
      if(observed)p.sent.push(cmd);
      const response=await original(...args);
      if(!observed)return response;
      const decode=response.json.bind(response);response.json=async()=>{
        const data=await decode(),row={cmd,original:JSON.parse(JSON.stringify(data)),data:null};
        if(cmd.startsWith('line preview grid-system ')&&data.ok&&p.mode==='hold-prepare'){
          p.mode='observe';p.prepareHeld=true;await new Promise(resolve=>{p.releasePrepare=resolve;});
        }
        if(cmd.startsWith('grid-rule-candidate-query ')&&data.ok&&data.candidate.side==='after'){
          if(p.mode==='skew'){
            const cells=data.query.cells||[data.query],cell=cells.find(c=>c.lines.some(l=>l.axis==='u'&&l.segments.length));
            const line=cell?.lines.find(l=>l.axis==='u'&&l.segments.length);
            if(!line)throw Error('W4 native reply intervention found no u segment');
            line.segments[0][1][0]+=17;
            p.injected={rule:cell.ruleKey,cell:cell.cell,axis:line.axis,index:line.innerIndex,segment:JSON.parse(JSON.stringify(line.segments[0]))};
            p.mode='observe';
          }else if(p.mode==='hold'){
            p.mode='observe';p.held=true;await new Promise(resolve=>{p.release=resolve;});
          }
        }
        row.data=JSON.parse(JSON.stringify(data));p.records.push(row);return data;
      };return response;
    };return true;
  })()`);
  const restoreWire=()=>read(`window.__w4Restore?.();delete window.__w4Restore;delete window.__w4Wire;delete window.__w4History;delete window.__w4External;void 0`);

  for(const width of [1400,390]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
    await newProject();await ctl('#emptyNewGridSystem');await wait(`!!$('igName')&&!$('igName').disabled`);
    await fill('#igName',`W4 native overlay ${width}`);await ctl('input[name="igUSource"][value="repeat-panel"]');
    await fill('#igUPanel','915');await fill('#igUGap','2');await fill('#igUAnchor','0');await fill('#igVStep','400');await fill('#igVPhase','0');
    await ctl('#igSaveSource');await impact();await confirm();await wait(`!!$('igRuleAdd')&&!$('igRuleAdd').disabled`);
    // A source without child rules still uses the explicit preview action.
    // Keep P70's original exact wording while the W4 overlay path says confirm.
    const withoutRulesWorld=await dump(),withoutRulesSource=(await objects()).gridSystems.at(0);
    await fill('#igUAnchor','1');
    const withoutRules=await read(`({state:$('igStateText').textContent,pill:$('igSourcePill').textContent,candidateLines:$('igGridView').querySelectorAll('[data-ig-candidate-line]').length})`);
    redCheck(`W4_NO_RULES_AWAITS_PREVIEW ${width}`,withoutRulesSource.rules.length===0&&withoutRules.state==='有變更，尚未預覽'&&withoutRules.pill==='已變更'&&withoutRules.candidateLines===0&&(await dump())===withoutRulesWorld,withoutRules);
    await screenshot(width,'no-rule-status','#igStateText');
    await discard();await openSource(withoutRulesSource.id);
    await ctl('#igRuleAdd');await fill('#igRuleName','W4 七等分');await fill('#igRuleU','7');await fill('#igRuleV','2');
    await ctl('#igRulePreview');await impact();await confirm();await wait(`!!$('igRuleAdd')&&!$('igRuleAdd').disabled`);
    const source=(await objects()).gridSystems.at(0),sid=source.id;
    const baselineQuery=await query(`grid-rule-query system ${sid} rule 1 cell 0 0`);
    check(`W4_REAL_UI_FIXTURE ${width}`,source.uDefinition.panel===915&&source.uDefinition.gap===2&&source.rules.at(0).divisions.join('/')==='7/2'&&baselineQuery.lines.length===7);
    console.log('P574_SETUP '+JSON.stringify({width,step:'select-native-cell'}));
    await selectZero();const baseline=await dump();
    console.log('P574_SETUP '+JSON.stringify({width,step:'pin-history'}));
    await captureHistory();await installWire();
    console.log('P574_SETUP '+JSON.stringify({width,step:'edit-panel'}));
    try{
      await fill('#igUPanel','922');
      if(!await until(`W4_AUTO_NATIVE_CANDIDATE ${width}`,candidateReady(),{allowRed:true})){
        await discard();continue;
      }
      let latest=await lastCandidate(),overlay=await readOverlay();
      const candidateState=await read(`$('igStateText').textContent`);
      check(`W4_CANDIDATE_AWAITS_CONFIRMATION ${width}`,candidateState==='有變更，尚未確認',{state:candidateState});
      check(`W4_PANEL_NATIVE_SEGMENTS ${width}`,latest.data.source.uDefinition.panel===922&&latest.data.metrics.u.pitch===924&&same(canonical(overlay),canonical(expectedSegments(latest.data))),{latest,overlay});
      const confirmed=await sourceLines();
      check(`W4_DISTINCT_CONFIRMED_AND_CANDIDATE ${width}`,confirmed.length===7&&overlay.every(l=>l.ref==='none'&&l.dash&&l.stroke!==confirmed.at(0).stroke)&&confirmed.every(l=>!l.dash||l.dash==='none'));
      check(`W4_PREVIEW_ZERO_WRITE ${width}`,(await dump())===baseline&&await unchangedHistory());

      const panelToken=latest.data.candidate.token;await fill('#igUGap','9');
      await until(`W4_GAP_NATIVE_CANDIDATE ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.gap===9`);
      latest=await lastCandidate();overlay=await readOverlay();
      check(`W4_GAP_NATIVE_SEGMENTS ${width}`,latest.data.metrics.u.pitch===931&&latest.data.candidate.token!==panelToken&&same(canonical(overlay),canonical(expectedSegments(latest.data))),{latest,overlay});
      await fill('#igUAnchor','37');
      await until(`W4_ANCHOR_NATIVE_CANDIDATE ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===37`);
      latest=await lastCandidate();overlay=await readOverlay();
      check(`W4_ANCHOR_NATIVE_SEGMENTS ${width}`,same(canonical(overlay),canonical(expectedSegments(latest.data)))&&latest.data.source.uDefinition.anchor===37,{latest,overlay});
      await screenshot(width,'source-fields','#igUAnchor');await screenshot(width,'candidate-lines','#igGridView');

      const cancelledToken=latest.data.candidate.token,impactDrawing=await sourceLines();
      await ctl('#igSaveSource');await impact();await cancelImpact();
      check(`W4_IMPACT_CANCEL_ZERO_WRITE ${width}`,(await readOverlay()).length===0&&same(await sourceLines(),impactDrawing)&&await read(`$('igUAnchor').value==='37'`)&&(await dump())===baseline&&await unchangedHistory());
      await fill('#igUAnchor','38');
      await until(`W4_AFTER_CANCEL_EDIT_B ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===38`);
      await fill('#igUAnchor','37');
      await until(`W4_AFTER_CANCEL_RETURN_A ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===37`);
      latest=await lastCandidate();overlay=await readOverlay();
      check(`W4_CANCELLED_INPUT_REPREPARES ${width}`,latest.data.candidate.token!==cancelledToken&&same(canonical(overlay),canonical(expectedSegments(latest.data)))&&(await dump())===baseline&&await unchangedHistory(),{cancelledToken,latest:latest.data.candidate});

      await fill('#igUGap','8');
      await until(`W4_INVALID_QUANTITY_REASON ${width}`,`$('igCandidateNote')?.textContent.includes('u')&&$('igCandidateNote').textContent.includes('930')&&$('igCandidateNote').textContent.includes('7')&&$('igCandidateNote').textContent.includes('無法整除')`);
      check(`W4_INVALID_KEEPS_CONFIRMED_ZERO_WRITE ${width}`,(await readOverlay()).length===0&&(await sourceLines()).length===7&&(await dump())===baseline&&await unchangedHistory(),{note:await note()});
      // A rejected automatic preview has released its native lease. A real
      // explicit preview must revalidate while keeping raw, World and history.
      const rejectedRaw=await read(`JSON.stringify(ReferenceWorkspace.readGridDrafts())`);
      const rejectedPreviews=await read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('line preview grid-system ')).length`);
      await ctl('#igSaveSource');await impact();
      const rejectedPreview=await read(`({confirmDisabled:$('impact-confirm').disabled,violation:!!document.querySelector('.impact-violation'),previewDelta:window.__w4Wire.records.filter(r=>r.cmd.startsWith('line preview grid-system ')).length-${rejectedPreviews},rawUnchanged:JSON.stringify(ReferenceWorkspace.readGridDrafts())===${JSON.stringify(rejectedRaw)}})`);
      rejectedPreview.worldUnchanged=(await dump())===baseline;rejectedPreview.historyUnchanged=await unchangedHistory();
      redCheck(`W4_REJECTED_PREVIEW_REVALIDATES ${width}`,rejectedPreview.confirmDisabled&&rejectedPreview.violation&&rejectedPreview.previewDelta===1&&rejectedPreview.rawUnchanged&&rejectedPreview.worldUnchanged&&rejectedPreview.historyUnchanged,rejectedPreview);
      await cancelImpact();
      await fill('#igUGap','9');await until(`W4_RECOVER_FROM_INVALID ${width}`,candidateReady());

      await read(`window.__w4Wire.mode='skew';void 0`);await fill('#igUAnchor','50');
      await until(`W4_NATIVE_REPLY_INTERVENTION ${width}`,`!!window.__w4Wire.injected&&document.querySelectorAll('[data-ig-candidate-line]').length===7`);
      const injected=await read('window.__w4Wire.injected');overlay=await readOverlay();
      const injectedLine=overlay.find(l=>l.rule===injected.rule&&same(l.cell,injected.cell)&&l.axis===injected.axis&&l.index===injected.index);
      check(`W4_NATIVE_REPLY_AUTHORITY ${width}`,!!injectedLine&&same(injectedLine.segment,injected.segment)&&injectedLine.pixels.at(0)!==injectedLine.pixels.at(2),{injected,injectedLine});
      await fill('#igUAnchor','61');
      await until(`W4_RESTORE_NATIVE_REPLY ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===61`);
      latest=await lastCandidate();overlay=await readOverlay();
      check(`W4_LAST_PREVIEW_IS_NATIVE ${width}`,same(canonical(overlay),canonical(expectedSegments(latest.data)))&&(await dump())===baseline&&await unchangedHistory());
      const prepared=await read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('line preview grid-system ')).length`);
      await ctl('#igSaveSource');await impact();
      check(`W4_CONFIRM_REUSES_LAST_TOKEN ${width}`,await read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('line preview grid-system ')).length===${prepared}`));
      await confirm();
      const confirms=await read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('line confirm '))`);
      check(`W4_CONFIRM_SUBMITS_FINAL_TOKEN ${width}`,confirms.length===1&&confirms.at(0).cmd===`line confirm ${latest.data.candidate.token}`&&confirms.at(0).data.ok,{confirms,finalToken:latest.data.candidate.token});
      const live=await query(latest.cmd.replace(/^grid-rule-candidate-query reference \d+ side after /,'grid-rule-query '));
      check(`W4_CONFIRMED_EQUALS_LAST_CANDIDATE ${width}`,same(live,latest.data.query),{live,last:latest.data.query});
      check(`W4_SINGLE_HISTORY ${width}`,await oneHistory());
      check(`W4_COMMIT_REMOVES_CANDIDATE ${width}`,(await readOverlay()).length===0);
      const committed=await dump();await leave();await ctl('#btnUndo');await settle();
      check(`W4_UNDO ${width}`,(await dump())===baseline);await ctl('#btnRedo');await settle();
      check(`W4_REDO ${width}`,(await dump())===committed);

      await openSource(sid);await selectZero();const originalDrawing=await sourceLines();await captureHistory();
      await fill('#igUAnchor','72');await until(`W4_CANCEL_HAS_CANDIDATE ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===72`);
      await discard();await openSource(sid);await selectZero();
      check(`W4_CANCEL_WORLD_HISTORY ${width}`,(await dump())===committed&&await unchangedHistory());
      check(`W4_CANCEL_RESTORES_DRAWING ${width}`,(await readOverlay()).length===0&&same(await sourceLines(),originalDrawing)&&await read(`$('igUAnchor').value==='61'`));

      await read(`window.__w4Wire.mode='hold';window.__w4Wire.held=false;void 0`);await fill('#igUAnchor','84');
      await until(`W4_LATE_REPLY_HELD ${width}`,`window.__w4Wire.held===true`);
      await discard();await read(`window.__w4Wire.release();void 0`);await sleep(150);await settle();
      await openSource(sid);await selectZero();
      check(`W4_LATE_REPLY_CANNOT_REVIVE ${width}`,(await readOverlay()).length===0&&(await dump())===committed&&await unchangedHistory()&&same(await sourceLines(),originalDrawing));

      await read(`window.__w4Wire.mode='hold-prepare';window.__w4Wire.prepareHeld=false;void 0`);await fill('#igUAnchor','85');
      await until(`W4_LATE_PREPARE_HELD ${width}`,`window.__w4Wire.prepareHeld===true`);
      await fill('#igUAnchor','86');
      await read(`window.__w4Wire.releasePrepare();void 0`);
      await until(`W4_LATE_PREPARE_USES_LATEST_INPUT ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===86`);
      const afterLatePrepare=await lastCandidate();
      check(`W4_LATE_PREPARE_ZERO_EXTRA_HISTORY ${width}`,same(canonical(await readOverlay()),canonical(expectedSegments(afterLatePrepare.data)))&&(await dump())===committed&&await unchangedHistory());
      await discard();await openSource(sid);await selectZero();

      // Integration fault intervention: the external prepare below enters
      // apiRequest directly; fixture/edit/confirm/discard above use real UI.
      await fill('#igUAnchor','91');
      await until(`W4_EXTERNAL_OWNER_HAS_OLD_CANDIDATE ${width}`,candidateReady()+`&&window.__w4Wire.records.filter(r=>r.data?.candidate?.side==='after').at(-1)?.data.source.uDefinition.anchor===91`);
      const oldOwner=await lastCandidate(),externalCommand=await read(`window.__w4Wire.records.filter(r=>r.cmd.startsWith('line preview grid-system ')).at(-1).cmd`);
      const sentBefore=await read(`window.__w4Wire.sent.filter(cmd=>cmd===${JSON.stringify(externalCommand)}).length`);
      await read(`(()=>{window.__w4Wire.mode='hold-cancel-send';window.__w4Wire.cancelHeld=false;const external=window.__w4External={done:false};external.promise=apiRequest(${JSON.stringify(externalCommand)}).then(result=>{external.result=result;external.done=true;});})()`);
      await until(`W4_EXTERNAL_OWNER_CANCEL_HELD ${width}`,`window.__w4Wire.cancelHeld===true`);
      await sleep(150);
      check(`W4_EXTERNAL_OWNER_WAITS_FOR_CANCEL ${width}`,await read(`!window.__w4External.done&&window.__w4Wire.sent.filter(cmd=>cmd===${JSON.stringify(externalCommand)}).length===${sentBefore}`));
      await read(`window.__w4Wire.releaseCancelSend();void 0`);
      await until(`W4_EXTERNAL_OWNER_PREPARED ${width}`,`window.__w4External.done===true`);
      const external=await read('window.__w4External.result');
      check(`W4_EXTERNAL_OWNER_NEW_TOKEN ${width}`,external.ok&&external.preview?.valid&&external.preview.token!==oldOwner.data.candidate.token,{external,oldToken:oldOwner.data.candidate.token});
      const foreignQuery=await query(`grid-rule-candidate-query reference ${external.preview.token} side after system ${sid} rule 1 cell 0 0`);
      check(`W4_EXTERNAL_OWNER_SURVIVES_LATE_CANCEL ${width}`,foreignQuery.candidate.token===external.preview.token&&foreignQuery.query.lines.length===7&&(await readOverlay()).length===0&&(await dump())===committed&&await unchangedHistory(),{candidate:foreignQuery.candidate});
      await query('line cancel-preview');await discard();await openSource(sid);await selectZero();
      check(`W4_EXTERNAL_OWNER_CLEANUP_ZERO_WRITE ${width}`,(await readOverlay()).length===0&&(await dump())===committed&&await unchangedHistory()&&same(await sourceLines(),originalDrawing));
      check(`W4_NO_HORIZONTAL_OVERFLOW ${width}`,await read(`$('infiniteGridWorkspace').scrollWidth<=$('infiniteGridWorkspace').clientWidth+1`));
      console.log('P574_NATIVE_EVIDENCE '+JSON.stringify({width,system:sid,lastCandidate:latest.data,confirmed:live,intervention:injected}));
      await leave();
    }finally{
      await read(`window.__w4Wire?.release?.();window.__w4Wire?.releasePrepare?.();window.__w4Wire?.releaseCancelSend?.();void 0`);await restoreWire();
    }
    // Reproduce P87's 600/7 rule rejection and observe each original operand
    // after the automatic preview has finished, without changing P87 itself.
    await newProject();await ctl('#emptyNewGridSystem');await wait(`!!$('igName')&&!$('igName').disabled`);
    await fill('#igName',`W4 rejected rule ${width}`);await ctl('#igSaveSource');await impact();await confirm();
    await wait(`!!$('igRuleAdd')&&!$('igRuleAdd').disabled`);
    await ctl('#igRuleAdd');await fill('#igRuleU','7');await fill('#igRuleV','2');
    await wait(`$('igCandidateNote')?.textContent.includes('600')&&$('igCandidateNote').textContent.includes('7')&&$('igCandidateNote').textContent.includes('無法整除')`);
    const ruleRejectedWorld=await dump();await captureHistory();
    const ruleRejectedRaw=await read(`JSON.stringify(ReferenceWorkspace.readGridDrafts())`);
    await read(`window.__w4RejectedApi=apiRequest;window.__w4RejectedWrites=[];apiRequest=async function(cmd,...rest){if(cmd.startsWith('line '))__w4RejectedWrites.push(cmd);return __w4RejectedApi(cmd,...rest);};void 0`);
    try{
      await ctl('#igRulePreview');await impact();
      const rejectedRule=await read(`({confirmDisabled:$('impact-confirm').disabled,violation:!!document.querySelector('.impact-violation'),manualNativePreview:__w4RejectedWrites.some(cmd=>cmd.startsWith('line preview grid-source-rule ')),writes:__w4RejectedWrites.slice(),rawUnchanged:JSON.stringify(ReferenceWorkspace.readGridDrafts())===${JSON.stringify(ruleRejectedRaw)}})`);
      rejectedRule.worldUnchanged=(await dump())===ruleRejectedWorld;rejectedRule.historyUnchanged=await unchangedHistory();
      redCheck(`W4_REJECTED_RULE_PREVIEW_REVALIDATES ${width}`,rejectedRule.confirmDisabled&&rejectedRule.violation&&rejectedRule.manualNativePreview&&rejectedRule.rawUnchanged&&rejectedRule.worldUnchanged&&rejectedRule.historyUnchanged,rejectedRule);
      await cancelImpact();
    }finally{
      await read(`apiRequest=__w4RejectedApi;delete window.__w4RejectedApi;delete window.__w4RejectedWrites;delete window.__w4History;void 0`);
    }
    await ctl('#igRuleCancel');await leave();
  }
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});await newProject();
  check('W4_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialErrors);
};
