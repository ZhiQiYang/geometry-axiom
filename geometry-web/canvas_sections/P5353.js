'use strict';
/* H3: framing confirmation, native face hit, explicit saved-model update,
 * 3D selection, undo/redo and workspace reentry at both widths.
 * Cold file/process reopen is h3_walk_flow.cjs. Chromium: 未驗. */
const H3 = require('../h3_space_flow_test.js');
module.exports = async helpers => {
  const {send,eval_,sleep,click,waitForUI,makeCheck,exceptionCount,expectNativeDialog}=helpers;
  console.log('=== P5353. H3 面內與 3D 同支骨架 ===');
  const checked=makeCheck({prefix:'P5353 ',throwOnFail:false}),initialExceptions=exceptionCount();
  let width=1400;
  const check=(id,pass,evidence)=>checked(id+'_'+width,pass,evidence);
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const wait=async expression=>{
    try{return await waitForUI(expression,15000);}
    catch(error){
      const status=await read(`(()=>{const e=document.querySelector('#muDialog[open] #muStatus');
        return e&&{kind:e.dataset.kind,text:e.textContent,update:window.ModelUpdateApp?.snapshot()};})()`);
      if(status)console.log('H3_UPDATE_STATUS',JSON.stringify(status));
      throw error;
    }
  };
  const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const idle=()=>wait('!oc.busy&&!ReferenceWorkspace.busy');
  const visible=selector=>read('(()=>{const r=document.querySelector('+JSON.stringify(selector)+')?.getBoundingClientRect();return !!r&&r.width>0&&r.height>0;})()');
  /* The browser history is a bounded window (history.limit). Once it is full
   * every commit also drops the oldest entry, so the stack length stays put
   * and "length + 1" cannot tell zero, one or two recorded steps apart. undo
   * is therefore the net number of recorded steps (pushed minus popped),
   * followed by entry identity: equal to the length while nothing has been
   * dropped, and still exactly +1 per commit after that. An entry may leave
   * the front only while the window is full; a drop below the limit would
   * hide a lost step from the net count, so it aborts. The pinned entries
   * stay in the page; JSON copies cannot prove identity. Test-only. */
  const state=()=>read(`(async()=>{
    const h=ReferenceWorkspace.history,now=h.undo.slice(),pin=window.__p5353History||{entries:[],dropped:0};
    const k=pin.entries.length&&now.length?pin.entries.indexOf(now.at(0)):0;
    if(k<0)throw Error('H3_HISTORY_NOT_TRACEABLE');
    if(k>0&&now.length!==h.limit)throw Error('H3_HISTORY_DROPPED_BELOW_LIMIT');
    let kept=0;while(kept<now.length&&k+kept<pin.entries.length&&now.at(kept)===pin.entries.at(k+kept))kept++;
    if(now.slice(kept).some(entry=>pin.entries.includes(entry)))throw Error('H3_HISTORY_NOT_TRACEABLE');
    window.__p5353History={entries:now,dropped:pin.dropped+k};
    return {scene:(await apiRequest("dump")).text,undo:pin.dropped+k+now.length,redo:h.redo.length};})()`);
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']';
  const action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  async function key(name,code,vk,modifiers=0){
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  }
  async function point(selector){
    await read('document.querySelector('+JSON.stringify(selector)+')?.scrollIntoView({block:"nearest",inline:"nearest"});void 0');
    await frame();
    return read('(()=>{const e=document.querySelector('+JSON.stringify(selector)+'),r=e?.getBoundingClientRect();if(!r)return null;const x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);return {x,y,width:r.width,height:r.height,hit:!!h&&e.contains(h),disabled:!!e.disabled};})()');
  }
  async function ctl(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');
    const drawer=await read('(()=>{if(innerWidth>900)return null;const e=document.querySelector('+JSON.stringify(selector)+');const id=e.closest(".sidebar-left")?"toggleLeft":e.closest(".inner-panel")?"workspaceToggleRight":e.closest(".sidebar-right")?"toggleRight":null;if(id==="workspaceToggleRight")return document.body.classList.contains("drawer-right-open")?null:"#"+id;return id&&document.getElementById(id)?.getAttribute("aria-expanded")!=="true"?"#"+id:null;})()');
    if(drawer&&drawer!==selector)await ctl(drawer);
    let p;
    for(let attempt=0;attempt<16;attempt++){p=await point(selector);if(p?.hit&&p.width>0&&p.height>0&&!p.disabled)break;await sleep(70);}
    if(!(p?.hit&&p.width>0&&p.height>0&&!p.disabled))throw Error('H3_CONTROL_REACHABLE '+selector+' '+JSON.stringify(p));
    await click(p.x,p.y);await frame();
  }
  async function choose(selector,value){
    const text=String(value),index=await read('[...document.querySelector('+JSON.stringify(selector)+').options].findIndex(option=>option.value==='+JSON.stringify(text)+')');
    if(index<0)throw Error('H3_REQUIRED_OPTION '+selector+' '+text);
    await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);await frame();
    await wait('document.querySelector('+JSON.stringify(selector)+').value==='+JSON.stringify(text));
    // The placement value changes before its native source reads finish.
    // Wait for the fieldset, then let H3 compare the entire candidate list.
    if(selector==='#muPlacement')await wait(`!!document.querySelector('#muDialog[open][aria-busy="false"] #muChoices:not([hidden]):enabled')&&document.querySelector('#muPlacement').value===${JSON.stringify(text)}`);
  }
  async function checkbox(selector,value){
    if(await read('document.querySelector('+JSON.stringify(selector)+').checked')!==value)await ctl(selector);
  }
  async function enterSource(){
    if(await read('oc.focus?.t==="face"&&oc.edit?.bid===1&&!oc.edit.readonly'))return;
    const selector='.object-row[data-kind="boundary"][data-id="1"]';
    await ctl(selector);const p=await point(selector);
    if(!p?.hit)throw Error('H3_SOURCE_ROW_NOT_HITTABLE');
    await send('Input.dispatchMouseEvent',{type:'mousePressed',x:p.x,y:p.y,button:'left',clickCount:2});
    await send('Input.dispatchMouseEvent',{type:'mouseReleased',x:p.x,y:p.y,button:'left',clickCount:2});
    await wait('oc.focus?.t==="face"&&oc.edit?.bid===1&&!oc.edit.readonly');await idle();
  }
  async function openBuild(){
    await enterSource();await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-fp-build]');
    await wait('document.querySelector("#smWorkspace")?.open===true&&SpaceModelWorkspace.snapshot().phase==="ready"');
    if(await visible('#smTabSetup'))await ctl('#smTabSetup');
  }
  const d={read,wait,click:ctl,choose,checkbox,state,check,openBuild,
    shot:async name=>{if(helpers.capture)await helpers.capture(name+'-'+width);},
    undo:async()=>{await ctl('#faceUndoButton');await idle();},redo:async()=>{await ctl('#faceRedoButton');await idle();}};
  async function fixture(){
    await read('resetSceneFocus();void 0');
    const dirty=await read('ReferenceWorkspace.context().dirty');await ctl('#fileMenuBtn');
    await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+
      (dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await idle();
    await read(`(async()=>{resetSceneFocus();await setView3(false);
      const r=await apiRequest('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000');
      if(!r.ok)throw Error('H3_NATIVE_INPUT '+JSON.stringify(r));
      const revision=(await apiRequest('engineering-read')).revision;
      const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
        {op:'publish-material',value:{id:'h3-board',version:1,name:'H3 原生板材',kind:'panel',width:915,length:1830,thickness:'6'}},
        {op:'put-parameter',value:{id:90,name:'H3 承接門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
      ]})})).json();
      if(!p.ok||!p.preview.valid)throw Error('H3_ENGINEERING_PREVIEW '+JSON.stringify(p));
      const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error('H3_ENGINEERING_CONFIRM '+JSON.stringify(c));await renderObjects();})()`);
  }
  async function oldModel(){
    await openBuild();
    if(await read('!document.getElementById("smProjectionCallout").hidden'))await ctl('#smConfirmProjection');
    await ctl('#smBottomZero');await wait('!document.querySelector("#smPreview").disabled');await ctl('#smPreview');
    await wait('SpaceModelWorkspace.snapshot().phase==="preview"');
    await checkbox('#smConfirmFaces',true);await ctl('#smCreate');
    await wait('ReferenceWorkspace.getSpaceModels().length===1');
    const records=await H3.modelRecords(d);
    check('H3_OLD_EMPTY_MODEL_CREATED',records.length===1&&(records.at(0).input.timbers||[]).length===0);
    await ctl('#smClose');return records;
  }
  async function confirmFraming(){
    await enterSource();await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
    await choose('[data-face-product-mode]','framing');await wait('!!document.querySelector("[data-ft-status=ready]")');
    await ctl(action('new'));await ctl(field('name'));await key('a','KeyA',65,2);await send('Input.insertText',{text:'H3 同支骨架 '+width});
    await choose(field('corner'),'min-min');await choose(field('lengthAlong'),'v');await ctl(action('save'));
    await choose(field('on'),'1');await choose(field('panel'),'["h3-board",1]');await choose(field('threshold'),'90:1');
    await checkbox(field('materials'),true);await ctl(action('preview'));await wait('!!document.querySelector("[data-ft-status=confirmable]")');
    const before=await state();await ctl(action('confirm'));await wait('!!document.querySelector("[data-ft-status=committed]")');await idle();
    const after=await state();
    check('H3_FRAMING_ONE_HISTORY',after.scene!==before.scene&&after.undo===before.undo+1&&after.redo===0);
    await ctl(action('close'));
  }
  async function readNative(){
    return read(`(async()=>{const s=await apiRequest('surfaces'),r=await apiRequest('references');
      if(!s.ok||!r.ok)throw Error('H3_NATIVE_READ_REQUIRED');
      const host=s.surfaces.find(row=>row.derived&&row.sourceBoundaryId===1);
      return {host,rows:r.timbers.filter(row=>row.geometry?.surface===host?.id)};})()`);
  }
  async function facePick(native){
    await enterSource();
    if(await read('innerWidth<=900&&document.body.classList.contains("drawer-right-open")'))await ctl('#workspaceToggleRight');
    const ids=H3.sortedIds(native.rows),drawn=await read('[...document.querySelectorAll("#faceEditorSvg [data-face-skeleton-timber]")].map(node=>Number(node.dataset.faceSkeletonTimber)).sort((a,b)=>a-b)');
    check('H3_FACE_ALL_NATIVE_IDS',ids.length===33&&H3.same(drawn,ids),{drawn,ids});
    const spot=await read(`(()=>{for(const node of document.querySelectorAll('#faceEditorSvg [data-face-skeleton-timber]')){
      const r=node.getBoundingClientRect();for(const f of [.5,.4,.6,.3,.7,.2,.8]){
        const x=r.left+r.width*(r.width>=r.height?f:.5),y=r.top+r.height*(r.height>r.width?f:.5);
        if(x>0&&x<innerWidth&&y>0&&y<innerHeight&&document.elementFromPoint(x,y)===node)return {id:Number(node.dataset.faceSkeletonTimber),x,y};
      }}return null;})()`);
    check('H3_FACE_TRUSTED_PAINT_HIT',!!spot,spot);
    if(!spot)throw Error('H3_FACE_TRUSTED_PAINT_HIT');
    const before=await state();await click(spot.x,spot.y);await frame();
    const got=await read(`(()=>{const el=document.querySelector('#faceInspectorContent [data-face-skeleton-length]'),r=el?.getBoundingClientRect();
      return {id:Number(el?.closest('[data-face-skeleton-inspector]')?.dataset.faceSkeletonInspector),L:Number(el?.dataset.faceSkeletonLength),text:el?.textContent.trim(),
        visible:!!r&&r.width>0&&r.height>0&&el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))};})()`);
    const want=native.rows.find(row=>row.id===spot.id);
    check('H3_FACE_PICK_EXACT_NATIVE_LENGTH',!!want&&got.id===want.id&&got.L===want.geometry.length&&got.text===want.geometry.length+' mm'&&got.visible,{got,want});
    await key('Delete','Delete',46);await idle();
    check('H3_FACE_INSPECTION_DELETE_ZERO_WRITE',H3.same(await state(),before));
    // Delete leaves the read-only member selected. Use the visible return
    // control before opening the source face settings for the saved model.
    await ctl('#faceInspectorContent [data-face-skeleton-clear]');
    await wait(`!document.querySelector('#faceInspectorContent [data-face-skeleton-inspector]')&&!!document.querySelector('#faceInspectorContent [data-face-settings="1"]')`);
    return want;
  }
  async function pick3D(record,want){
    const before=await state(),records=await H3.modelRecords(d);
    await H3.openStored(d,record.id,false);if(await visible('#smTabPreview'))await ctl('#smTabPreview');
    const details='#smTimberReviewList [data-source-inspector]';
    if(!await read('document.querySelector('+JSON.stringify(details)+')?.open'))await ctl(details+' > summary');
    const selector='#smTimberReviewList [data-snapshot-select="'+want.id+'"]';
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');
    await ctl('[data-sm-view="top"]');await checkbox('#smShowSpace',false);await checkbox('#smShowWalls',false);
    await checkbox('#smShowTimbers',true);await ctl(selector);
    const selected=()=>read('SpaceModelWorkspace.snapshot().viewer.selection');
    check('H3_SNAPSHOT_ROW_LOCATES_SAME_FACE_MEMBER',(await selected())?.id===want.id,{id:want.id});
    // Read geometry only through the public saved viewer snapshot. Every
    // candidate is an actual CDP click; no private viewer or injected geometry.
    const canvas=await point('#smCanvas');
    check('H3_3D_CANVAS_REACHABLE',!!canvas?.hit&&canvas.width>0&&canvas.height>0,canvas);
    if(!canvas?.hit)throw Error('H3_3D_CANVAS_REACHABLE');
    let cleared=false;
    for(const y of [-.44,.44,-.32,.32]){
      for(const x of [-.44,.44,-.32,.32]){
        await click(canvas.x+x*canvas.width,canvas.y+y*canvas.height);await frame();
        if((await selected())===null){cleared=true;break;}
      }
      if(cleared)break;
    }
    check('H3_3D_CLICK_EMPTY_CLEARS_SELECTION',cleared);
    if(!cleared)throw Error('H3_3D_CLICK_EMPTY_CLEARS_SELECTION');
    let hit=null;
    for(const offset of [0,-4,4,-8,8,-12,12]){
      for(const cross of [0,-4,4,-8,8,-12,12]){
        const x=canvas.x+offset,y=canvas.y-4+cross;
        const uncovered=await read('document.elementFromPoint('+x+','+y+')===document.getElementById("smCanvas")');
        if(!uncovered)continue;
        await click(x,y);await frame();
        if((await selected())?.id===want.id){hit={x,y,id:want.id};break;}
      }
      if(hit)break;
    }
    const shown=await read('(()=>{const e=document.querySelector('+JSON.stringify(selector)+'),r=e?.getBoundingClientRect();return {id:Number(e?.dataset.snapshotSelect),selected:e?.getAttribute("aria-pressed"),text:e?.textContent,visible:!!r&&r.width>0&&r.height>0&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))};})()');
    check('H3_TRUSTED_3D_CLICK_SELECTS_SAME_ID_AND_NATIVE_LENGTH',!!hit&&shown.id===want.id&&shown.selected==='true'&&shown.visible&&
      shown.text.includes('完成 L '+want.geometry.length+' mm')&&shown.text.includes('A '+want.geometry.A+' × B '+want.geometry.B),{hit,shown,native:want});
    await d.shot('same-member-face-and-3d');await ctl('#smClose');
    check('H3_3D_PICK_WORKSPACE_ZERO_WRITE',H3.same(await state(),before)&&H3.same(await H3.modelRecords(d),records));
  }
  const size=await read('[innerWidth,innerHeight]');
  try{
    for(const viewport of [1400,390]){
      width=viewport;
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});await frame();
      check('H3_VIEWPORT',await read('innerWidth')===width);
      await fixture();const before=await oldModel();await confirmFraming();
      const native=await readNative();
      check('H3_NATIVE_CONFIRMED_FRAMING_33',native.host?.derived===true&&native.rows.length===33,{host:native.host?.id,count:native.rows.length});
      const want=await facePick(native);
      const result=await H3.runSpaceChecks(d,before,native.rows);
      if(!result.record||result.error)throw Error('H3_SPACE_UPDATE_REQUIRED '+result.error);
      await pick3D(result.record,want);
      check('H3_NO_PAGE_OVERFLOW',await read('document.documentElement.scrollWidth<=innerWidth'));
      await ctl('#workspaceBackButton');await wait('!oc.focus');
    }
    checked('H3_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions,{before:initialExceptions,after:exceptionCount()});
  }finally{
    await send('Emulation.setDeviceMetricsOverride',{width:size.at(0),height:size.at(1),deviceScaleFactor:1,mobile:false});
    await read('delete window.__p5353History;void 0');
  }
};
