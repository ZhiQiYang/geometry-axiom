/* Z4 first slice: real 1400/390 px rule-editor refusals and recovery.
 * Run only through cdp_test.js on its dedicated native service/profile.
 * No fixture replaces a response, product handler, dialog or history entry.
 * The fetch observer only clones replies; every user action uses CDP input.
 * Chromium execution/count/cost are pending official capture, not supplied here.
 */
'use strict';

module.exports = async helpers => {
  const {send,eval_,sleep,click,waitForUI,expectNativeDialog,makeCheck,exceptionCount}=helpers;
  console.log('=== P4924. 拒絕訊息、取消零寫入與真 UI 修正續行 ===');
  const check=makeCheck({prefix:'P4924 ',throwOnFail:true});
  const exceptionsBefore=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const wait=expression=>waitForUI(expression,20000);
  const settled=()=>wait('!oc.busy&&!ReferenceWorkspace.busy');
  const impact=()=>wait(`!!document.querySelector('.reference-impact[open]')`);
  const key=async(name,code,vk,modifiers=0)=>{
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  };
  // Same bounded reachability budget as the existing P87 rule-editor path.
  // Do not require cdp_helpers.js: its screenshot dependency uses fs, which
  // is outside the independently registered module's admitted source subset.
  const ctl=async selector=>{
    let point;
    for(let attempt=0;attempt<12;attempt++){
      await read(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'center',inline:'nearest'});void 0`);
      await sleep(70);
      point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing P4924 control '+${JSON.stringify(selector)});const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,width:r.width,height:r.height,disabled:!!e.disabled,hit:e.contains(document.elementFromPoint(x,y))};})()`);
      if(point.hit&&!point.disabled&&point.width>0&&point.height>0)break;
    }
    if(!point?.hit||point.disabled||point.width<=0||point.height<=0)throw Error('P4924 unreachable control '+selector+' '+JSON.stringify(point));
    await click(point.x,point.y);await sleep(100);
  };
  const fill=async(selector,value)=>{await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await sleep(35);};
  const query=command=>read(`apiRequest(${JSON.stringify(command)}).then(r=>{if(!r.ok)throw Error(JSON.stringify(r));return r;})`);
  const dump=async()=>(await query('dump')).text;
  const objects=()=>query('objects');
  const raw=()=>read(`JSON.stringify(ReferenceWorkspace.readGridDrafts())`);
  const capture=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__p4924Pin={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit,group:h.group,bytes:JSON.stringify([h.undo,h.redo])};return true;})()`);
  const unchanged=()=>read(`(()=>{const h=ReferenceWorkspace.history,p=window.__p4924Pin,same=(a,b)=>a.length===b.length&&a.every((entry,i)=>entry===b.at(i));return h.frame===p.frame&&h.limit===p.limit&&h.group===p.group&&same(h.undo,p.undo)&&same(h.redo,p.redo)&&JSON.stringify([h.undo,h.redo])===p.bytes;})()`);
  const oneStep=()=>read(`(()=>{const h=ReferenceWorkspace.history,p=window.__p4924Pin,retained=p.undo.slice(Math.max(0,p.undo.length+1-h.limit));return h.group===null&&h.limit===p.limit&&h.redo.length===0&&h.undo.length===Math.min(p.undo.length+1,h.limit)&&h.undo.length===retained.length+1&&h.undo.slice(0,-1).every((entry,i)=>entry===retained.at(i))&&!p.undo.includes(h.undo.at(-1));})()`);
  const confirm=async()=>{await ctl('#impact-confirm');await wait(`!document.querySelector('.reference-impact[open]')`);await settled();};
  const cancel=async()=>{await ctl('#impact-cancel');await wait(`!document.querySelector('.reference-impact[open]')`);await settled();};
  const newProject=async()=>{
    check('ENTRY_NO_ABANDONED_IMPACT',!await read(`!!document.querySelector('.reference-impact[open]')`));
    if(await read(`!!$('infiniteGridWorkspace')?.open`))await ctl('#igClose');
    const dirty=await read('ReferenceWorkspace.context().dirty');
    await ctl('#fileMenuBtn');
    await expectNativeDialog(()=>ctl('#btnNewProject'),{
      message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await settled();await wait('oc.gridSystems.length===0');
  };
  const beginObservation=()=>read(`(()=>{if(window.__p4924Wire)throw Error('P4924 observer already installed');const original=window.fetch,p=window.__p4924Wire={original,replies:[]};window.fetch=async function(...args){const response=await original.apply(window,args);try{const u=new URL(typeof args.at(0)==='string'?args.at(0):args.at(0).url,location.href),cmd=JSON.parse(args.at(1)?.body||'{}').cmd;if(u.pathname==='/api'&&typeof cmd==='string'&&cmd.startsWith('line preview grid-source-rule '))p.replies.push({cmd,result:await response.clone().json()});}catch(error){p.observationError=String(error);}return response;};return true;})()`);
  const stopObservation=()=>read(`(()=>{if(window.__p4924Wire){window.fetch=window.__p4924Wire.original;delete window.__p4924Wire;}delete window.__p4924Pin;return true;})()`);
  const inspect=code=>read(`(()=>{const dialog=document.querySelector('.reference-impact[open]'),item=dialog?.querySelector('[data-refusal-code="${code}"]'),response=window.__p4924Wire.replies.at(-1),issue=response?.result?.preview?.violations?.find(v=>String(v.actual||'').includes(${JSON.stringify(code)}));return {text:item?.textContent||'',raw:issue?.actual||'',details:[...dialog.querySelectorAll('details.impact-diagnostic')].map(e=>({text:e.textContent,open:e.open})),confirmDisabled:!!document.getElementById('impact-confirm')?.disabled,observerError:window.__p4924Wire.observationError||null};})()`);
  const readable=code=>read(`(()=>{const e=document.querySelector('[data-refusal-code="${code}"]');if(!e)return false;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'&&e.scrollWidth<=e.clientWidth+1&&r.left>=0&&r.right<=innerWidth;})()`);

  const fixture=command=>read(`(async()=>{
    let r=await apiRequest('line '+${JSON.stringify(command)});
    if(r.preview?.valid)r=await apiRequest('line confirm '+r.preview.token);
    if(!r.ok||r.preview)throw Error(JSON.stringify(r));
    return true;
  })()`);
  const focusStatus='[data-rule-focus-status]';
  const canvasStatus='#feRuleDensity';
  const queryLayout=selector=>read(`(()=>{
    const e=document.querySelector(${JSON.stringify(selector)}),text=e?.textContent||'';
    const style=e&&getComputedStyle(e),lineHeads=['位置：','原因：','修改：','診斷：','原文：'];
    if(!e||!e.getClientRects().length||style.visibility!=='visible')return {text,visible:false,rows:[]};
    if(e.matches('[data-rule-focus-status]'))e.scrollIntoView({block:'center'});
    const node=e.firstChild,range=document.createRange();
    const rows=lineHeads.map(head=>{
      const i=text.indexOf(head);
      if(i<0||node?.nodeType!==Node.TEXT_NODE)return null;
      range.setStart(node,i);range.setEnd(node,i+head.length);
      const r=range.getBoundingClientRect();
      return {top:r.top,bottom:r.bottom,left:r.left,right:r.right};
    });
    let left=0,top=0,right=innerWidth,bottom=innerHeight;
    for(let ancestor=e;ancestor;ancestor=ancestor.parentElement){
      const r=ancestor.getBoundingClientRect(),s=getComputedStyle(ancestor);
      const x=r.left+ancestor.clientLeft,y=r.top+ancestor.clientTop;
      if(s.overflowX!=='visible'){left=Math.max(left,x);right=Math.min(right,x+ancestor.clientWidth);}
      if(s.overflowY!=='visible'){top=Math.max(top,y);bottom=Math.min(bottom,y+ancestor.clientHeight);}
      if(s.position==='fixed')break;
    }
    range.selectNodeContents(e);
    const visible=e.scrollWidth<=e.clientWidth+1&&[...range.getClientRects()].every(r=>
      r.left>=left&&r.right<=right&&r.top>=top&&r.bottom<=bottom);
    return {text,visible,rows};
  })()`);
  const queryOutsideRule=async width=>{
    // A separate source with one specified cell; the rule must miss (1, 0).
    // Native setup is not the action under test. Both app exits come from
    // clicking the real "完整定位這一格" button with the native bridge online.
    await fixture('boundary 1 outline 0,0 1200,0 1200,800 0,800');
    const boundary=await query('boundary 1');
    await fixture('placement 1 on boundary 1 origin 0 0 0 u +x v +y');
    await fixture('grid-system 71 name-hex 5a342063656c6c main-along none u repeat 0 600 v repeat 0 400');
    await fixture('grid-source-rule 71 create name-hex 63656c6c selector cell 0 0 divide 3 2');
    await fixture('grid-binding 71 on-boundary 1 from-system 71 vertex outer 0 geometry-hash '+boundary.geometryFingerprint+' cell 0 0 anchor 0 1 0 1');
    await fixture('grid 71 on 1 from-binding 71');
    await read('renderObjects().then(()=>true)');
    if(width===390&&!await read(`document.body.classList.contains('drawer-left-open')`))await ctl('#toggleLeft');
    await ctl('#objectList .object-row[data-kind="boundary"][data-id="1"]');
    if(width===390){
      if(await read(`document.body.classList.contains('canvas-composition')`)){
        if(await read(`document.body.classList.contains('drawer-left-open')`))await ctl('#toggleLeft');
      }else if(!await read(`document.body.classList.contains('drawer-right-open')`))await ctl('#toggleRight');
    }
    await ctl('#inspEnter');await wait('GridRuleLines.entries().some(l=>l.segments.length)');
    if(width===390&&!await read(`document.body.classList.contains('drawer-right-open')`))await ctl('#workspaceToggleRight');
    await ctl('#faceInspectorTabs [data-fi-tab="components"]');
    await ctl('[data-component-tab="grid"]');
    await wait(`!!document.querySelector('[data-rule-exact]')`);
    await fill('#gridRuleCellI','1');
    const before=await dump();await capture();
    await ctl('[data-rule-exact]');
    const rawError='I25a: SELECTOR_MISS source 71 rule 1';
    await wait(`document.querySelector('${focusStatus}')?.textContent.includes(${JSON.stringify(rawError)})&&$('feRuleDensity')?.textContent.includes(${JSON.stringify(rawError)})`);
    const focus=await queryLayout(focusStatus);
    if(width===390)await ctl('#workspaceToggleRight');
    const canvas=await queryLayout(canvasStatus);
    check(width+'_QUERY_REFUSAL_ZERO_WRITE',(await dump())===before&&await unchanged());
    if(width===390&&await read(`document.body.classList.contains('drawer-left-open')`))await ctl('#workspaceToggleLeft');
    await ctl('#workspaceBackButton');await settled();
    return {width,focus,canvas};
  };
  const split=({text,visible,rows})=>visible&&
    /^位置：來源 71／規則 1／主格 \(1, 0\)\n原因：[^\n]+\n修改：[^\n]+\n診斷：SELECTOR_MISS · I25a\n原文：I25a: SELECTOR_MISS source 71 rule 1$/.test(text)&&
    rows.every((row,i)=>i===0||row.top>rows.at(i-1).top&&Math.abs(row.left-rows.at(0).left)<=1);

  try{
    const layouts=[];
    for(const width of [1400,390]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
      await newProject();await beginObservation();
      await ctl('#emptyNewGridSystem');await wait(`!!$('igName')&&!$('igName').disabled`);
      await fill('#igName','Z4 refusal '+width);await ctl('#igSaveSource');await impact();await confirm();
      const source=(await objects()).gridSystems.at(0),sid=source.id;
      check(width+'_REAL_SOURCE',source.uDefinition.step===600&&source.vDefinition.step===400&&source.rules.length===0);
      await ctl('#igRuleAdd');await fill('#igRuleName','Z4 exact split');await fill('#igRuleU','7');await fill('#igRuleV','2');
      const before=await dump(),draft=await raw();await capture();await ctl('#igRulePreview');await impact();
      const exact=await inspect('DIVISION_NOT_EXACT');
      check(width+'_DIVISION_WHERE_WHY_FIX',exact.text.includes('來源 '+sid)&&exact.text.includes('規則 1')&&exact.text.includes('不能被目前的等分數整除')&&exact.text.includes('子線必須落在整數毫米')&&exact.text.includes('修改 u／v 等分數'),exact.text);
      check(width+'_DIVISION_NATIVE_RAW_PRESERVED',exact.observerError===null&&exact.raw.includes('I25a: DIVISION_NOT_EXACT source '+sid+' rule 1')&&exact.details.some(d=>d.text.includes(exact.raw)&&d.open===false),exact);
      check(width+'_DIVISION_CONFIRM_DISABLED',exact.confirmDisabled);
      check(width+'_DIVISION_MESSAGE_READABLE',await readable('DIVISION_NOT_EXACT'));
      check(width+'_DIVISION_PREVIEW_ZERO_WRITE',(await dump())===before&&await unchanged());
      await cancel();
      check(width+'_DIVISION_CANCEL_PRESERVES_DRAFT_WORLD_HISTORY',(await dump())===before&&(await raw())===draft&&await unchanged()&&(await objects()).gridSystems.at(0).nextRuleKey===1);
      await fill('#igRuleU','3');await capture();await ctl('#igRulePreview');await impact();
      check(width+'_CORRECTED_CANDIDATE_CONFIRMABLE',await read(`!$('impact-confirm').disabled`));
      await confirm();
      const accepted=(await objects()).gridSystems.at(0);
      check(width+'_CORRECTED_COMMIT_ONE_STEP',accepted.rules.length===1&&accepted.rules.at(0).ruleKey===1&&accepted.rules.at(0).divisions.join('/')==='3/2'&&accepted.nextRuleKey===2&&await oneStep());
      await ctl('#igRuleAdd');await fill('#igRuleName','Z4 overlapping range');
      const overlapWorld=await dump(),overlapDraft=await raw();await capture();await ctl('#igRulePreview');await impact();
      const overlap=await inspect('RULE_OVERLAP');
      check(width+'_OVERLAP_WHERE_WHY_FIX',overlap.text.includes('來源 '+sid)&&overlap.text.includes('規則 1、2')&&overlap.text.includes('涵蓋同一主格')&&overlap.text.includes('保留其中一條')&&overlap.text.includes('修改規則範圍'),overlap.text);
      check(width+'_OVERLAP_NATIVE_RAW_PRESERVED',overlap.observerError===null&&overlap.raw.includes('I25a: RULE_OVERLAP source '+sid+' rules 1/2')&&overlap.details.some(d=>d.text.includes(overlap.raw)&&d.open===false),overlap);
      check(width+'_OVERLAP_CONFIRM_DISABLED',overlap.confirmDisabled);
      check(width+'_OVERLAP_MESSAGE_READABLE',await readable('RULE_OVERLAP'));
      check(width+'_OVERLAP_PREVIEW_ZERO_WRITE',(await dump())===overlapWorld&&await unchanged());
      await cancel();
      check(width+'_OVERLAP_CANCEL_ZERO_WRITE',(await dump())===overlapWorld&&(await raw())===overlapDraft&&await unchanged()&&(await objects()).gridSystems.at(0).nextRuleKey===2);
      await ctl('#igRuleCancel');
      await ctl('[data-ig-rule-key="1"] [data-ig-rule-action="edit"]');await fill('#igRuleName','Z4 recovered '+width);await capture();
      await ctl('#igRulePreview');await impact();await confirm();
      const recovered=(await objects()).gridSystems.at(0);
      check(width+'_REJECTION_RELEASES_NEXT_REAL_EDIT',recovered.rules.length===1&&recovered.rules.at(0).name==='Z4 recovered '+width&&recovered.rules.at(0).ruleKey===1&&recovered.nextRuleKey===2&&await oneStep());
      await ctl('#igClose');await settled();await stopObservation();
      layouts.push(await queryOutsideRule(width));
    }
    console.log('P4924_QUERY_LAYOUT '+JSON.stringify(layouts.map(({width,focus,canvas})=>({width,focus:split(focus),canvas:split(canvas)}))));
    check('Z4_GRID_QUERY_FOCUS_VISIBLE_LINES',layouts.every(({focus})=>split(focus)),layouts.map(({width,focus})=>({width,...focus})));
    check('Z4_GRID_QUERY_CANVAS_VISIBLE_LINES',layouts.every(({canvas})=>split(canvas)),layouts.map(({width,canvas})=>({width,...canvas})));
    check('NO_NEW_BROWSER_EXCEPTION',exceptionCount()===exceptionsBefore);
  }finally{
    await stopObservation();
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
