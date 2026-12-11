/* W3 / PF-4B App: only fixture setup uses native mutation commands.
 * Entry, inputs, preview/cancel/confirm, history and both later edits use real
 * Chromium pointer/keyboard input. Fetch observation copies request/response
 * data without replacing any product outcome. A separately labelled diagnostic
 * owns the true downloaded .gcanvas / fresh service / fresh profile round trip.
 */
'use strict';
const {isDeepStrictEqual:same}=require('node:util');

function installObserver() {
  const original=window.fetch,observer={records:[],clicks:[],active:0};
  const click=e=>{
    const el=e.target.closest('[data-pf4b-action],[data-pf-action],[data-pf-fill-actions] > summary,#igSaveSource,#impact-confirm');
    if(el)observer.clicks.push({trusted:e.isTrusted,action:el.getAttribute('data-pf4b-action')||el.getAttribute('data-pf-action')||el.id||'fill-actions'});
  };
  const wrapper=async(...args)=>{
    const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null;
    const row={url:url.pathname,body,headers:{version:req.headers.get('X-Geometry-Version'),session:req.headers.get('X-Geometry-Session'),requestId:req.headers.get('X-Geometry-Request-Id')}};
    if(req.method==='POST')observer.records.push(row);
    observer.active++;
    try{const response=await original(...args);if(req.method==='POST')row.reply=await response.clone().json().catch(()=>null);return response;}
    finally{observer.active--;}
  };
  document.addEventListener('click',click,true);window.fetch=wrapper;
  observer.close=()=>{document.removeEventListener('click',click,true);if(window.fetch===wrapper)window.fetch=original;};
  window.__p5073=observer;
}
function pinHistory(key) {
  const h=ReferenceWorkspace.history;
  (window.__p5073History ||= new Map()).set(key,{undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit});
  return key;
}
function historyMatches(key,mode) {
  const h=ReferenceWorkspace.history,b=window.__p5073History.get(key);
  if(!b||h.limit!==b.limit||h.group!==null)return false;
  if(mode==='same')return h.frame===b.frame&&h.undo.length===b.undo.length&&h.redo.length===b.redo.length&&
    h.undo.every((entry,i)=>entry===b.undo.at(i))&&h.redo.every((entry,i)=>entry===b.redo.at(i));
  const retained=b.undo.slice(Math.max(0,b.undo.length+1-b.limit));
  return h.redo.length===0&&h.undo.length===retained.length+1&&
    h.undo.slice(0,-1).every((entry,i)=>entry===retained.at(i))&&!b.undo.includes(h.undo.at(-1));
}
function gridDefinition(grid) {
  // Existing ordinary-object auto-layout writes only canvas presentation
  // metadata. Keep every other native leaf, including unknown future fields,
  // in the exact comparison; geometry/source identity is never normalized.
  const {cx,cy,hasPos,...definition}=grid;return definition;
}

module.exports=async helpers=>{
  const {send,eval_,sleep,click,dblclick,waitForUI,makeCheck,exceptionCount}=helpers;
  const rawCheck=makeCheck({prefix:'P5073 ',throwOnFail:false}),failures=[];let assertionSerial=0;
  class AppAssertion extends Error {}
  const check=(name,value,detail)=>{rawCheck(name+' #'+(++assertionSerial),value,detail);if(value!==true){failures.push({kind:'assertion',name:name.split(' ').at(0)});throw new AppAssertion(name);}};
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(value=>JSON.stringify(value)).join(',')+')');
  const wait=expression=>waitForUI(expression,15000);
  const key=async(name,code,vk,modifiers=0)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});};
  const point=async selector=>{
    let result=null;
    for(let attempt=0;attempt<8;attempt++){
      await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e?.scrollIntoView({block:'nearest',inline:'nearest'});})()`);await sleep(50);
      result=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)return null;const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,width:r.width,height:r.height,enabled:!e.disabled,hit:e.contains(document.elementFromPoint(x,y))};})()`);
      if(result?.enabled&&result.hit&&result.width>0&&result.height>0)break;
    }
    return result;
  };
  const ctl=async selector=>{
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');const disclosures=[];
    for(let attempt=0;attempt<8;attempt++){
      const summary=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});let closed;for(let p=e?.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS'&&!p.open)closed=p;const s=closed?.querySelector(':scope > summary');if(!s)return null;s.scrollIntoView({block:'nearest'});const r=s.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,hit:s.contains(document.elementFromPoint(x,y))};})()`);
      if(!summary)break;disclosures.push(summary);if(!summary.hit)break;await click(summary.x,summary.y);await sleep(80);
    }
    const p=await point(selector);
    check('PF4B_DOM_CONTROL_REACH '+selector,disclosures.every(summary=>summary.hit)&&!!p&&p.enabled&&p.hit&&p.width>0&&p.height>0,{point:p,disclosures});
    await click(p.x,p.y);await sleep(80);
  };
  const fill=async(selector,value)=>{await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await sleep(30);};
  const choose=async(selector,value)=>{
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(option=>option.value===${JSON.stringify(value)})`);
    check('PF4B_DOM_OPTION_EXISTS '+selector,index>=0,{value,index});await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(80);
    check('PF4B_DOM_EXPLICIT_VALUE '+selector,await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(value)}`));
  };
  const field=name=>'[data-pf4b-field='+JSON.stringify(name)+']',action=name=>'[data-pf4b-action='+JSON.stringify(name)+']';
  const wire=()=>read('window.__p5073.records');
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,revision:(await apiRequest('panel-fill-read')).revision,
    identity:await apiRequest('identity-read'),nextIds:await apiRequest('newid'),project:ReferenceWorkspace.getProjectState(),
    attachments:ReferenceWorkspace.context().featureAttachments}))()`);
  const native=()=>read(`(async()=>({objects:await apiRequest('objects'),fills:await apiRequest('panel-fill-read')}))()`);
  const settle=()=>wait('!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group');
  const startExceptions=exceptionCount();
  console.log('=== P5073. PF-4B 一般面入口與獨立快照 ===');
  async function setup() {
    // 300 x 300 source boundary; deliberately non-square panels and signed
    // origin. No grid, binding, derived host or timber is pre-existing.
    await read(`(async()=>{resetSceneFocus();await setView3(false);
      for(const command of ['reset','line boundary 8 outline 0,0 300,0 300,300 0,300 kind room_plan']){const r=await apiRequest(command);if(!r.ok)throw Error(JSON.stringify(r));}
      let revision=(await apiRequest('engineering-read')).revision;
      let r=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
        {op:'publish-material',value:{id:'pf4b-app-board',version:1,name:'PF-4B 83×127 毫米板',kind:'panel',width:83,length:127,thickness:'9'}},
        {op:'put-parameter',value:{id:90,name:'PF-4B 承接門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
      ]})})).json();if(!r.ok||!r.preview.valid)throw Error(JSON.stringify(r));
      r=await apiRequest('engineering-confirm '+r.preview.token);if(!r.ok)throw Error(JSON.stringify(r));
      revision=(await apiRequest('panel-fill-read')).revision;
      r=await(await fetch('/panel-fill/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'panel-fill-transaction/1',expectedRevision:revision,operations:[
        {op:'put-finish-surface',value:{id:1,name:'PF-4B 正式完成面',boundaryId:8,frame:{origin:[0,0,0],U:'+X',V:'+Y',N:'+Z'},structureSide:1,obstacles:[]}},
        {op:'put-panel-fill',value:{id:1,finishSurfaceId:1,panel:{id:'pf4b-app-board',version:1},lengthAlong:'v',origin:[-19,23],gap:3,pattern:'straight',threshold:{parameterId:90,fieldId:1}}}
      ]})})).json();if(!r.ok||!r.preview.valid)throw Error(JSON.stringify(r));
      r=await apiRequest('panel-fill-confirm '+r.preview.token);if(!r.ok)throw Error(JSON.stringify(r));
      const ledger=await apiRequest('identity-read');if(!ledger.active){r=await apiRequest('line identity-ledger activate');if(!r.ok)throw Error(JSON.stringify(r));}
      await renderObjects();})()`);
  }
  async function enterFace(width) {
    const selector='.object-row[data-kind="boundary"][data-id="8"]',row=await point(selector),toggle=row?.hit?null:await point('#toggleLeft');
    check('PF4B_DOM_OBJECT_LIST_ACCESS',row?.hit===true||!!toggle&&toggle.enabled&&toggle.hit&&toggle.width>0&&toggle.height>0,{row,toggle});
    if(!row?.hit){await click(toggle.x,toggle.y);await sleep(80);}await ctl(selector);const p=await point(selector);await dblclick(p.x,p.y);
    await wait('oc.focus?.t==="face"&&oc.focus.id===8');if(width<=900)await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="8"]');await ctl('[data-panel-fill-open="8"]');
    await wait('!!document.querySelector("[data-pf-workspace=\\"8\\"]")');
    await sourceReady();
    // The withdrawal baseline must fail here after a valid fixture and actual
    // face entry. It must never be counted as an import/timeout failure.
    check('PF4B_DOM_ENTRY '+width,await read(`document.querySelectorAll('[data-pf-action="grid-snapshot"]').length===1&&!!document.querySelector('[data-pf-action="grid-snapshot"][data-pf-fill-id="1"]')`));
    check('PF4B_DOM_REDUCED_ENTRY '+width,await read(`(()=>{const e=document.querySelector('[data-pf-action="grid-snapshot"]'),d=e.closest('[data-pf-fill-actions]');return !!d&&d.tagName==='DETAILS'&&d.querySelector(':scope > summary').textContent.includes('鋪排 #1')&&d.querySelectorAll('[data-pf-action="suggest-timbers"]').length===1&&document.querySelectorAll('[data-pf-action="suggest-timbers"]').length===1;})()`));
  }
  async function sourceReady() {
    await wait('!!document.querySelector("[data-pf-status]")&&document.querySelector("[data-pf-status]").dataset.pfStatus!=="loading"');
    const state=await read(`({phase:document.querySelector('[data-pf-status]')?.dataset.pfStatus,reason:document.querySelector('[data-pf-status]')?.textContent,fill:!!document.querySelector('[data-pf-fill-result="1"]')})`);
    if(state.phase!=='editing'||!state.fill)throw Error('PF4B fixture source read did not become ready: '+JSON.stringify(state));
    check('PF4B_DOM_SOURCE_READY',true,state);
  }
  async function openSnapshot() {
    await ctl('[data-pf-action="grid-snapshot"][data-pf-fill-id="1"]');await wait('!!document.querySelector("[data-pf4b-workspace]")');
  }
  async function preview() {
    await ctl(action('preview'));await wait('!!document.querySelector("[data-pf4b-action=\\"confirm\\"]")&&!document.querySelector("[data-pf4b-action=\\"confirm\\"]").disabled');
    const row=(await wire()).filter(record=>record.body?.schema==='panel-fill-snapshot-preview/1').at(-1);
    check('PF4B_DOM_PREVIEW_WIRE',row?.reply?.ok===true&&row.reply.preview?.valid===true&&
      same(Object.keys(row.body).sort(),['expectedRevision','input','schema'])&&typeof row.body.expectedRevision==='string'&&
      same(Object.keys(row.body.input).sort(),['fillId','gridId','mainAlong','name'])&&
      row.body.input.fillId===1&&row.body.input.mainAlong==='none'&&Number.isInteger(row.body.input.gridId)&&row.body.input.gridId>=0&&
      row.body.input.name===await read('document.querySelector("[data-pf4b-field=\\"name\\"]").value')&&
      !!row.headers.version&&!!row.headers.session&&!!row.headers.requestId,row);
    return row;
  }
  async function parentPanel() {
    if(await read('!!document.querySelector("[data-pf4b-workspace]")'))await ctl(action('close'));
    if(await read('!!document.querySelector("[data-pf-workspace]")'))await ctl('[data-pf-action="close"]');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="8"]');await ctl('[data-panel-fill-open="8"]');
    await wait('!!document.querySelector("[data-pf-workspace]")');await sourceReady();
  }
  async function editSourceFill(width) {
    if(await read('oc.focus?.t==="face"&&oc.focus.id===8'))await parentPanel();else await enterFace(width);
    await fill('[data-pf-field="fillOrigin.0"]','-47');await ctl('[data-pf-action="preview"]');
    await wait('!!document.querySelector("[data-pf-action=\\"confirm\\"]")&&!document.querySelector("[data-pf-action=\\"confirm\\"]").disabled');
    await ctl('[data-pf-action="confirm"]');await wait('!!document.querySelector("[data-pf-status=\\"committed\\"]")');await settle();
  }
  async function openGrid(id) {
    await ctl('[data-pf-action="close"]');await ctl('#workspaceBackButton');await wait('!oc.focus');
    if(await read('innerWidth<=900')){
      if(await read('document.body.classList.contains("drawer-right-open")'))await ctl('#toggleRight');
      if(!await read('document.body.classList.contains("drawer-left-open")'))await ctl('#toggleLeft');
    }
    await ctl('.object-row[data-kind="grid-system"][data-id="'+id+'"]');
    if(await read('innerWidth<=900')){
      if(await read('document.body.classList.contains("drawer-left-open")'))await ctl('#toggleLeft');
    }
    await ctl('#gridObjectOpen');
    await wait('!!document.querySelector("#infiniteGridWorkspace")?.open&&!!document.querySelector("#igUPanel")');
  }
  try {
    for(const size of [{width:390,height:844},{width:1400,height:900}]) {
      await send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:size.width===390});await setup();await call(installObserver);
      try {
        await enterFace(size.width);await openSnapshot();
        check('PF4B_DOM_EXPLICIT_INPUT '+size.width,await read(`document.querySelector('[data-pf4b-field="mainAlong"]').value===''&&document.querySelectorAll('[data-pf4b-workspace]').length===1&&document.querySelectorAll('[data-pf4b-action="confirm"]').length===1&&!document.querySelector('[data-pf-action="confirm"]')`));
        const before=await snapshot(),sourceBefore=await native(),cancelPin=await call(pinHistory,'cancel-'+size.width);
        await fill(field('name'),'獨立快照 '+size.width);await choose(field('mainAlong'),'none');const first=await preview(),candidate=first.reply.preview;
        const beforeGrids=candidate.before?.geometry?.gridSystems,afterGrids=candidate.after?.geometry?.gridSystems;
        check('PF4B_DOM_NATIVE_ORACLE '+size.width,Array.isArray(beforeGrids)&&beforeGrids.length===0&&afterGrids?.length===1&&
          afterGrids.at(0).mainAlong===null&&same(afterGrids.at(0).uDefinition,{source:'repeat-panel',panel:83,gap:3,anchor:-19,anchorExplicit:true})&&
          same(afterGrids.at(0).vDefinition,{source:'repeat-panel',panel:127,gap:3,anchor:23,anchorExplicit:true}),{beforeGrids,afterGrids});
        check('PF4B_DOM_READABLE_PREVIEW '+size.width,await read(`(()=>{const e=document.querySelector('[data-pf4b-preview]');return !!e&&[['u.panel','83'],['v.panel','127'],['u.gap','3'],['v.gap','3'],['u.anchor','-19'],['v.anchor','23']].every(([name,value])=>e.querySelector('[data-pf4b-value="'+name+'"]').textContent===value)&&e.textContent.includes('尚未寫入');})()`));
        check('PF4B_DOM_PREVIEW_ZERO '+size.width,same(await snapshot(),before)&&await call(historyMatches,cancelPin,'same'));
        await ctl(action('cancel'));await wait('!document.querySelector("[data-pf4b-workspace]")');
        check('PF4B_DOM_CANCEL_ZERO '+size.width,same(await snapshot(),before)&&await call(historyMatches,cancelPin,'same'));
        await openSnapshot();await fill(field('name'),'獨立快照 '+size.width);await choose(field('mainAlong'),'none');const selected=await preview(),grid=selected.reply.preview.after.geometry.gridSystems.at(0);
        check('PF4B_DOM_NEW_TOKEN '+size.width,selected.reply.preview.token!==candidate.token&&Number.isInteger(selected.reply.preview.token));
        check('PF4B_DOM_NARROW_LAYOUT '+size.width,await read('(()=>{const e=document.querySelector("[data-pf4b-workspace]");return e.scrollWidth<=e.clientWidth+1&&e.getBoundingClientRect().width<=innerWidth;})()'));
        const confirmPin=await call(pinHistory,'confirm-'+size.width),p=await point(action('confirm'));
        check('PF4B_DOM_CONFIRM_REACH '+size.width,!!p&&p.enabled&&p.hit,p);await dblclick(p.x,p.y);
        await wait('!!document.querySelector("[data-pf4b-status=\\"committed\\"]")');
        // committed is the native receipt state; the shipping App then awaits
        // ordinary card auto-layout. Observe its persisted presentation before
        // taking a single stable formal baseline for history/open assertions.
        await wait(`apiRequest('objects').then(r=>r.gridSystems.some(g=>g.id===${grid.id}&&g.hasPos===true))`);
        await sleep(200);await wait('window.__p5073.active===0');await settle();
        const after=await snapshot(),live=await native(),confirms=(await wire()).filter(row=>row.body?.cmd?.includes('confirm '+String(selected.reply.preview.token))),singleHistory=await call(historyMatches,confirmPin,'single'),formalGrid=live.objects.gridSystems.at(0);
        check('PF4B_DOM_CONFIRM_ONCE '+size.width,confirms.length===1&&confirms.at(0).reply?.ok===true&&
          typeof confirms.at(0).body.requestId==='string'&&confirms.at(0).body.session===selected.headers.session&&
          live.objects.gridSystems.length===1&&same(gridDefinition(formalGrid),gridDefinition(grid))&&
          after.revision===before.revision+1&&singleHistory,{confirms,grid:live.objects.gridSystems,candidateGrid:grid,revision:{before:before.revision,after:after.revision},singleHistory});
        const afterIds=new Map(Object.entries(after.nextIds));
        // D59 first-version identity keys do not cover ordinary D29 grids.
        // Even an active ledger therefore stays exact; only D29's id advances.
        check('PF4B_DOM_ONLY_GRID_ALLOCATOR '+size.width,before.identity.active===true&&same(after.identity,before.identity)&&
          same(Object.keys(after.nextIds).sort(),Object.keys(before.nextIds).sort())&&Object.entries(before.nextIds).every(([name,value])=>name==='gridSystem'?after.nextIds.gridSystem===grid.id+1:same(afterIds.get(name),value)),
          {beforeIdentity:before.identity,afterIdentity:after.identity,beforeIds:before.nextIds,afterIds:after.nextIds});
        check('PF4B_DOM_ORDINARY_INDEPENDENT '+size.width,same(live.fills.state.panelFills,sourceBefore.fills.state.panelFills)&&
          live.objects.gridBindings.length===0&&same(after.attachments,before.attachments)&&!after.world.includes('from-fill')&&!after.world.includes('export-fill-grid-snapshot'));
        check('PF4B_DOM_FORMAL_ID '+size.width,await read(`(()=>{const e=document.querySelector('[data-pf4b-formal-id]');return !!e&&e.getAttribute('data-pf4b-formal-id')===${JSON.stringify(String(grid.id))}&&e.textContent.includes('D29')&&e.textContent.includes('#'+${JSON.stringify(String(grid.id))});})()`));
        await ctl(action('open-grid'));await wait('!!document.querySelector("#infiniteGridWorkspace")?.open&&!!document.querySelector("#igUPanel")');
        const opened=await read(`({name:document.querySelector('#igName').value,panel:document.querySelector('#igUPanel').value})`),openWorld=(await snapshot()).world;
        check('PF4B_DOM_OPEN_EXISTING '+size.width,opened.name===grid.name&&opened.panel==='83'&&openWorld===after.world,
          {opened,expectedName:grid.name,worldSame:openWorld===after.world,addedLines:openWorld.split('\n').filter(line=>!after.world.split('\n').includes(line)),removedLines:after.world.split('\n').filter(line=>!openWorld.split('\n').includes(line))});
        await ctl('#igClose');await wait('!document.querySelector("#infiniteGridWorkspace")?.open');
        await ctl(await read('oc.focus?.t==="face"')?'#faceUndoButton':'#btnUndo');await settle();
        check('PF4B_DOM_UNDO '+size.width,(await snapshot()).world===before.world&&(await native()).objects.gridSystems.length===0);
        await ctl(await read('oc.focus?.t==="face"')?'#faceRedoButton':'#btnRedo');await settle();
        check('PF4B_DOM_REDO '+size.width,(await snapshot()).world===after.world&&same((await native()).objects.gridSystems.at(0),formalGrid));
        await editSourceFill(size.width);const sourceEdited=await native();
        check('PF4B_DOM_SOURCE_EDIT_INDEPENDENT '+size.width,same(sourceEdited.objects.gridSystems.at(0),formalGrid)&&
          sourceEdited.fills.state.panelFills.at(0).definition.origin.at(0)===-47&&
          !same(sourceEdited.fills.state.panelFills,sourceBefore.fills.state.panelFills));
        await openGrid(grid.id);await fill('#igUPanel','91');await ctl('#igSaveSource');await wait('!!document.querySelector(".reference-impact[open]")');
        await ctl('#impact-confirm');await wait('!document.querySelector(".reference-impact[open]")');await settle();const gridEdited=await native();
        check('PF4B_DOM_GRID_EDIT_INDEPENDENT '+size.width,gridEdited.objects.gridSystems.at(0).uDefinition.panel===91&&
          same(gridEdited.fills.state.panelFills,sourceEdited.fills.state.panelFills)&&gridEdited.objects.gridSystems.length===1);
        check('PF4B_DOM_TRUSTED_ACTIONS '+size.width,await read('window.__p5073.clicks.length>0&&window.__p5073.clicks.every(e=>e.trusted===true)'));
        await ctl('#igClose');await wait('!document.querySelector("#infiniteGridWorkspace")?.open');
        console.log('P5073_VIEWPORT_RESULT '+JSON.stringify({viewport:size,status:'passed',gridId:grid.id,sourceEdit:-47,gridPanelEdit:91}));
      } finally {await read('window.__p5073?.close();delete window.__p5073;delete window.__p5073History;void 0');}
    }
    check('PF4B_DOM_NO_EXCEPTIONS',exceptionCount()===startExceptions);
  } catch(error) {if(!(error instanceof AppAssertion))throw error;}
  console.log('P5073_SUITE_RESULT '+JSON.stringify({case:'P5073',status:failures.length?'failed':'passed',failures}));
  console.log('PF4B_APP_BROWSER_SCOPE '+JSON.stringify({schema:'pf4b-app-browser-scope/1',viewportCases:['390x844','1400x900'],
    fixture:'300x300 boundary; fixed 83x127 panel; gap3; signed origin[-19,23]; no pre-existing grid/host/binding',
    actualAppActions:'face entry, merged fill action, explicit fields, native preview, cancel, double-click confirm, undo/redo, edit source fill, edit ordinary D29',
    coldOpen:'not run by this strict module; separate diagnostic requires original downloaded .gcanvas and new native service/Chrome profile',
    unverified:['formal two-shard CI acceptance','Windows dialogs','physical touch','physical IME','assistive technology']}));
};
