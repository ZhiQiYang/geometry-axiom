/* P20551: R03 v1/v2 derived-host data through shipping UI controls.
 * Only initial source fixtures use native API writes. Generation, history,
 * card selection, Save and cold Open use trusted CDP input. No Chrome run is
 * claimed by authoring this driver. The original R03 generators are unchanged.
 */
'use strict';
const H=require('./cdp_helpers.js'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {isDeepStrictEqual:same}=require('node:util');
const {createArchiveHarness}=require('./cdp_bay_repeat_io.js');
const ASSERTIONS=Object.freeze([
  'V1_ENTRY','V1_CONFIRM_ONCE','V1_CONFIRM_NATIVE_BOUNDS','V1_CONFIRM_CARD_DIMENSIONS','V1_CONFIRM_INSPECTOR_DIMENSIONS','V1_CONFIRM_X_USAGE','V1_CONFIRM_USE_NAVIGATION','V1_CONFIRM_READONLY',
  'V1_UNDO_EXACT','V1_UNDO_HOST_ABSENT','V1_UNDO_X_USAGE','V1_REDO_EXACT','V1_REDO_NATIVE_BOUNDS','V1_REDO_CARD_DIMENSIONS','V1_REDO_INSPECTOR_DIMENSIONS','V1_REDO_X_USAGE','V1_REDO_USE_NAVIGATION','V1_REDO_READONLY',
  'V2_ENTRY','V2_CONFIRM_ONCE','V2_CONFIRM_NATIVE_BOUNDS','V2_CONFIRM_CARD_DIMENSIONS','V2_CONFIRM_INSPECTOR_DIMENSIONS','V2_CONFIRM_X_USAGE','V2_CONFIRM_USE_NAVIGATION','V2_CONFIRM_READONLY',
  'V2_UNDO_EXACT','V2_UNDO_HOST_ABSENT','V2_UNDO_X_USAGE','V2_REDO_EXACT','V2_REDO_NATIVE_BOUNDS','V2_REDO_CARD_DIMENSIONS','V2_REDO_INSPECTOR_DIMENSIONS','V2_REDO_X_USAGE','V2_REDO_USE_NAVIGATION','V2_REDO_READONLY',
  'SAVE_FILE','FRESH_CONTEXT','COLD_EXACT','COLD_NO_SEARCH',
  'V1_COLD_NATIVE_BOUNDS','V1_COLD_CARD_DIMENSIONS','V1_COLD_INSPECTOR_DIMENSIONS','V1_COLD_X_USAGE','V1_COLD_USE_NAVIGATION','V1_COLD_READONLY',
  'V2_COLD_NATIVE_BOUNDS','V2_COLD_CARD_DIMENSIONS','V2_COLD_INSPECTOR_DIMENSIONS','V2_COLD_X_USAGE','V2_COLD_USE_NAVIGATION','V2_COLD_READONLY','NO_EXCEPTIONS',
]);
const CASES=Object.freeze([
  {key:'V1',boundary:1,version:1,mode:'framing',parameter:90,height:2000,members:33},
  {key:'V2',boundary:2,version:2,mode:'framing-fixed',parameter:91,height:3301,members:53},
]);
const field=name=>'[data-ft-field='+JSON.stringify(name)+']';
const action=name=>'[data-ft-action='+JSON.stringify(name)+']';
const phase=name=>`!!document.querySelector('[data-ft-status="${name}"]')`;
const sceneExpression="apiRequest('dump').then(r=>r.text)";
const stateExpression="apiRequest('panel-fill-read').then(r=>{if(!r.ok)throw Error(JSON.stringify(r));return r.state;})";
function nativeHost(state,spec){
  const fills=state.panelFills.filter(row=>row.definition.threshold.parameterId===spec.parameter);
  if(fills.length!==1)throw Error('R03_DERIVED_EXACT_FILL '+spec.key+' '+fills.length);
  const fill=fills.at(0),hosts=state.derivedPlacements.filter(row=>row.definition.fillId===fill.definition.id);
  if(hosts.length!==1)throw Error('R03_DERIVED_EXACT_HOST '+spec.key+' '+hosts.length);
  const host=hosts.at(0),points=host.derived.components.flatMap(component=>component.outline);
  if(!points.length)throw Error('R03_DERIVED_NONEMPTY_HOST '+spec.key);
  const bounds=[Math.min(...points.map(p=>p.at(0))),Math.min(...points.map(p=>p.at(1))),Math.max(...points.map(p=>p.at(0))),Math.max(...points.map(p=>p.at(1)))];
  return {host,fill,bounds};
}
/* Observation is deliberately independent of oc.bbox and ParameterUI.usage.
 * Expected bounds come from native evaluated components, and X comes from the
 * persisted fill definition. UI values must equal those independent inputs. */
async function panCardIntoView({send,read,ctl},selector){
  // Selecting a parameter opens the existing first-visit lesson. Dismiss it
  // through its real control before choosing a middle-button canvas target.
  // Only observe DOM rectangles/state; never assign camera, card or DOM state.
  const controls='button,input,select,textarea,a,[role="button"],[contenteditable],.card-enter';
  const lesson=await read(`(()=>{const e=document.querySelector('#paramGridLesson');if(!e)return null;
    const r=e.getBoundingClientRect();return {open:!e.hidden&&e.classList.contains('is-open')&&r.width>0&&r.height>0};})()`);
  if(lesson?.open){
    await ctl('#paramGridLessonClose');
    const closed=await read(`(()=>{const e=document.querySelector('#paramGridLesson'),s=document.querySelector('#paramGridLessonStage');
      return !!e&&!!s&&!e.classList.contains('is-open')&&e.classList.contains('is-collapsed')&&s.hidden===true;})()`);
    if(closed!==true)throw Error('R205D_PAN_CONTROL_UNREACHABLE '+JSON.stringify({phase:'lesson-close',closed}));
  }
  for(let attempt=0;attempt<4;attempt++){
    const point=await read(`(()=>{const v=document.querySelector('#ocv'),e=document.querySelector(${JSON.stringify(selector)});
      if(!v||!e)return null;const r=v.getBoundingClientRect(),c=e.getBoundingClientRect();
      if(r.width<100||r.height<100||c.width<=0||c.height<=0)return null;
      const dx=Math.max(-r.width/2,Math.min(r.width/2,r.left+r.width/2-c.left-c.width/2)),dy=Math.max(-r.height/2,Math.min(r.height/2,r.top+r.height/2-c.top-c.height/2));
      const left=Math.max(0,r.left)+8,right=Math.min(innerWidth,r.right)-8,top=Math.max(0,r.top)+8,bottom=Math.min(innerHeight,r.bottom)-8;
      const x0=Math.max(left,left-dx),x1=Math.min(right,right-dx),y0=Math.max(top,top-dy),y1=Math.min(bottom,bottom-dy),blocked=[];
      if(x0>x1||y0>y1)return {dx,dy,clear:false,reason:'no-visible-pan-span'};
      for(const fy of [.5,.25,.75,0,1])for(const fx of [.5,.25,.75,0,1]){
        const x=x0+(x1-x0)*fx,y=y0+(y1-y0)*fy,hit=document.elementFromPoint(x,y);
        if(!hit||!v.contains(hit)||hit.closest(${JSON.stringify(controls)})){blocked.push({x,y,tag:hit?.tagName,id:hit?.id});continue;}
        return {x,y,dx,dy,clear:true};
      }
      return {dx,dy,clear:false,blocked};})()`);
    if(!point||!point.clear)throw Error('R205D_PAN_CONTROL_UNREACHABLE '+JSON.stringify(point));
    // Re-hit immediately before a press (also on the no-op path): the lesson
    // or another overlay must not replace the owner after candidate sampling.
    const press=await read(`(()=>{const v=document.querySelector('#ocv'),hit=document.elementFromPoint(${point.x},${point.y}),r=v?.getBoundingClientRect();
      return {clear:!!v&&!!hit&&v.contains(hit)&&!hit.closest(${JSON.stringify(controls)})&&
        ${point.x}>=Math.max(0,r.left)+8&&${point.x}<=Math.min(innerWidth,r.right)-8&&
        ${point.y}>=Math.max(0,r.top)+8&&${point.y}<=Math.min(innerHeight,r.bottom)-8&&
        ${point.x+point.dx}>=Math.max(0,r.left)+8&&${point.x+point.dx}<=Math.min(innerWidth,r.right)-8&&
        ${point.y+point.dy}>=Math.max(0,r.top)+8&&${point.y+point.dy}<=Math.min(innerHeight,r.bottom)-8,
        hit:hit?{tag:hit.tagName,id:hit.id}:null};})()`);
    if(!press?.clear)throw Error('R205D_PAN_CONTROL_UNREACHABLE '+JSON.stringify({phase:'press-hit',point,press}));
    if(Math.abs(point.dx)<0.5&&Math.abs(point.dy)<0.5)return;
    await send('Input.dispatchMouseEvent',{type:'mousePressed',x:point.x,y:point.y,button:'middle',buttons:4,clickCount:1});
    try{await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:point.x+point.dx,y:point.y+point.dy,button:'middle',buttons:4});}
    finally{await send('Input.dispatchMouseEvent',{type:'mouseReleased',x:point.x+point.dx,y:point.y+point.dy,button:'middle',buttons:0,clickCount:1});}
    await read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  }
}


// Only shipping drawer controls change UI state; geometry and selection remain
// owned by the original 53-assertion workflow. No camera/DOM state assignments.
async function panel({read,ctl},side,open){
  const state=await read(`({narrow:innerWidth<=900,face:!!oc.focus,composition:document.body.classList.contains('canvas-composition'),open:document.body.classList.contains('drawer-${side}-open')})`);
  if(!state.narrow)throw Error('R205D_NARROW_VIEWPORT_REQUIRED');
  // In the main composition view the selected object's inspector is a dock,
  // not a right drawer. Its real toggle/close controls are intentionally hidden.
  if(side==='right'&&state.composition&&!state.face)return;
  if(state.open===open)return;
  const selector=open?(state.face?(side==='left'?'#workspaceToggleLeft':'#workspaceToggleRight'):(side==='left'?'#toggleLeft':'#toggleRight')):
    (state.face?'#faceWorkspaceLayout ':'.sidebar-'+side+' ')+'[data-close-panel="'+side+'"]';
  await ctl(selector);
  await read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const after=await read(`document.body.classList.contains('drawer-${side}-open')`);
  if(after!==open)throw Error('R205D_NARROW_PANEL_STATE '+side+' '+open);
}
async function selectObject(context,selector){
  await panel(context,'left',true);
  await context.ctl(selector);
  await panel(context,'left',false);
}

// The mobile inspector is a real bottom dock. After the unchanged wide pan,
// move the observed card/label above the dock with trusted middle-button input.
// This only navigates the view; the visibility and read-only oracles stay exact.
async function panCardAboveDock({send,read},selector){
  const controls='button,input,select,textarea,a,[role="button"],[contenteditable],.card-enter';
  for(let attempt=0;attempt<4;attempt++){
    const point=await read(`(()=>{const v=document.querySelector('#ocv'),e=document.querySelector(${JSON.stringify(selector)}),dock=document.querySelector('.sidebar-right');
      if(!v||!e||!dock)return null;const r=v.getBoundingClientRect(),c=e.getBoundingClientRect(),d=dock.getBoundingClientRect();
      const left=Math.max(0,r.left)+8,right=Math.min(innerWidth,r.right)-8,top=Math.max(0,r.top)+8,bottom=Math.min(innerHeight,r.bottom,d.height>0?d.top-8:r.bottom)-8;
      const dy=Math.max(-r.height/2,Math.min(0,bottom-c.bottom));
      if(Math.abs(dy)<0.5)return {dy,done:true};
      if(c.height>bottom-top)return {dy,clear:false,reason:'card-does-not-fit-above-dock',card:c.toJSON(),dock:d.toJSON()};
      const y0=top-dy,y1=bottom,blocked=[];
      if(y0>y1)return {dy,clear:false,reason:'no-visible-pan-span'};
      for(const fy of [.5,.25,.75,0,1])for(const fx of [.5,.25,.75,0,1]){
        const x=left+(right-left)*fx,y=y0+(y1-y0)*fy,hit=document.elementFromPoint(x,y);
        if(!hit||!v.contains(hit)||hit.closest(${JSON.stringify(controls)})){blocked.push({x,y,tag:hit?.tagName,id:hit?.id});continue;}
        return {x,y,dy,clear:true};
      }
      return {dy,clear:false,blocked};})()`);
    if(point?.done)return;
    if(!point?.clear)throw Error('R205D_NARROW_DOCK_PAN_UNREACHABLE '+JSON.stringify(point));
    const clear=await read(`(()=>{const v=document.querySelector('#ocv'),hit=document.elementFromPoint(${point.x},${point.y});return !!v&&!!hit&&v.contains(hit)&&!hit.closest(${JSON.stringify(controls)});})()`);
    if(!clear)throw Error('R205D_NARROW_DOCK_PAN_UNREACHABLE press-hit');
    await send('Input.dispatchMouseEvent',{type:'mousePressed',x:point.x,y:point.y,button:'middle',buttons:4,clickCount:1});
    try{await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:point.x,y:point.y+point.dy,button:'middle',buttons:4});}
    finally{await send('Input.dispatchMouseEvent',{type:'mouseReleased',x:point.x,y:point.y+point.dy,button:'middle',buttons:0,clickCount:1});}
    await read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  }
}

async function observe({send,read,ctl,wait,check},spec,label){
  const before=await read(sceneExpression),native=nativeHost(await read(stateExpression),spec),prefix=spec.key+'_'+label;
  check(prefix+'_NATIVE_BOUNDS',same(native.bounds,[0,0,3740,spec.height])&&same(native.fill.definition.threshold,{parameterId:spec.parameter,fieldId:1})&&
    before.split('\n').filter(line=>line.startsWith('place ')&&line.includes(' on '+native.host.id+' ')).length===spec.members,native);
  await ctl('#zoomLevelButton');
  await selectObject({read,ctl},`.object-row[data-kind="placement"][data-id="${native.host.id}"]`);
  // Navigation only: v2's host sits beyond the initial canvas edge. Reuse the
  // reviewed middle-button pan (same hit checks/limits); the visibility oracle
  // below is unchanged.
  await panCardIntoView({send,read,ctl},`.ocard[data-kind="placement"][data-id="${native.host.id}"]`);
  await panCardAboveDock({send,read},`.ocard[data-kind="placement"][data-id="${native.host.id}"]`);
  const card=await read(`(()=>{const e=document.querySelector('.ocard[data-kind="placement"][data-id="${native.host.id}"]'),t=[...e.querySelectorAll('.ocard-body text')].find(n=>n.textContent.includes(' mm'));
    if(!t)return null;const r=t.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {text:t.textContent,visible:r.width>0&&r.height>0&&r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&!!hit&&e.contains(hit),rect:r.toJSON(),card:e.getBoundingClientRect().toJSON(),canvas:document.querySelector('#ocv').getBoundingClientRect().toJSON(),hit:hit?.outerHTML.slice(0,350),viewport:{width:innerWidth,height:innerHeight}};})()`);
  check(prefix+'_CARD_DIMENSIONS',card?.visible===true&&card.text.startsWith('3740×'+spec.height+' mm'),card);
  await panel({read,ctl},'right',true);
  const inspector=await read(`(()=>{const row=[...document.querySelectorAll('#inspectorContent .kv')].find(e=>e.querySelector('span')?.textContent==='外框尺寸'),e=row?.querySelector('b');
    if(!e)return null;const r=e.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {text:e.textContent,visible:r.width>0&&r.height>0&&r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&!!hit&&(e===hit||e.contains(hit))};})()`);
  check(prefix+'_INSPECTOR_DIMENSIONS',inspector?.visible===true&&inspector.text==='3740 × '+spec.height+' mm',inspector);
  await panel({read,ctl},'right',false);
  await selectObject({read,ctl},`.object-row[data-kind="parameter"][data-id="${spec.parameter}"]`);
  await panCardIntoView({send,read,ctl},`.ocard[data-kind="parameter"][data-id="${spec.parameter}"]`);
  await panCardAboveDock({send,read},`.ocard[data-kind="parameter"][data-id="${spec.parameter}"] > text:last-of-type`);
  const parameter=await read(`(()=>{const e=document.querySelector('.ocard[data-kind="parameter"][data-id="${spec.parameter}"]'),t=[...e.querySelectorAll('text')].find(n=>n.textContent.includes('處使用'));
    if(!t)return null;const r=t.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {text:t.textContent,visible:r.width>0&&r.height>0&&r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&!!hit&&e.contains(hit),rect:{left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height},hit:hit?{tag:hit.tagName,id:hit.id,kind:hit.closest('.ocard')?.dataset.kind,card:hit.closest('.ocard')?.dataset.id}:null,viewport:{width:innerWidth,height:innerHeight}};})()`);
  check(prefix+'_X_USAGE',parameter?.visible===true&&parameter.text==='1 個欄位 · 1 處使用',parameter);
  await panel({read,ctl},'right',true);
  await ctl('#paramUsage > summary');
  const uses=await read(`[...document.querySelectorAll('#paramUsage [data-param-use]')].map(e=>({target:e.dataset.paramUse,label:e.textContent}))`);
  const expectedUse={target:'boundary:'+spec.boundary,label:'鋪排 '+native.fill.definition.id+' · 承接門檻 X'};
  let navigation=null,navigationError=null;
  if(same(uses,[expectedUse])){
    // Follow the persisted use through the real button, not ParameterUI.jump
    // or direct selection writes. The expected target is the source boundary.
    try{
      await ctl('#paramUsage [data-param-use]');
      await panel({read,ctl},'right',false);
      await wait(`!oc.focus&&oc.sel?.kind==='boundary'&&oc.sel.id===${spec.boundary}&&!oc.busy&&!ReferenceWorkspace.busy`);
      await panCardAboveDock({send,read},`.ocard[data-kind="boundary"][data-id="${spec.boundary}"]`);
      navigation=await read(`(()=>{const card=document.querySelector('.ocard.selected[data-kind="boundary"][data-id="${spec.boundary}"]'),r=card?.getBoundingClientRect(),hit=r&&document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
        return {kind:oc.sel?.kind,id:oc.sel?.id,inspector:document.querySelector('#inspectorContent')?.dataset.redrawOwner,visible:!!r&&r.width>0&&r.height>0&&r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight&&!!hit&&card.contains(hit)};})()`);
    }catch(error){navigationError=String(error);}
  }
  check(prefix+'_USE_NAVIGATION',same(uses,[expectedUse])&&navigationError===null&&navigation?.kind==='boundary'&&navigation.id===spec.boundary&&navigation.inspector==='boundary:'+spec.boundary&&navigation.visible===true,{uses,expectedUse,navigation,navigationError});
  check(prefix+'_READONLY',await read(sceneExpression)===before);
  return native.host.id;
}
async function runNarrow({send,eval_:evaluate,sleep,click,dblclick,waitForUI,expectNativeDialog,exceptionCount}){
  const read=H.makeRead(evaluate),verdict=H.makeCheck({prefix:'P20551 ',throwOnFail:true}),seen=new Set();
  const check=(id,value,detail)=>{if(!ASSERTIONS.includes(id)||seen.has(id))throw Error('R03_DERIVED_ASSERTION_ID '+id);seen.add(id);verdict(id,value,detail);};
  const wait=expression=>waitForUI(expression,15000),key=H.makeKey({send,sleep});
  const ctl=H.makeCtl({eval_:read,sleep,click},{attempts:8,pollMs:50,settleMs:80,hitElement:true,before:selector=>wait('!!document.querySelector('+JSON.stringify(selector)+')')});
  const fill=H.makeFill({ctl,key,send,sleep},{afterMs:30}),history=H.makeHistoryOracle(read,'r03-derived-host'),initialExceptions=exceptionCount();
  async function choose(selector,value){const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('R03_DERIVED_OPTION '+selector+' '+value);await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(80);
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))throw Error('R03_DERIVED_TRUSTED_SELECT '+selector);}
  async function enter(spec){await panel({read,ctl},'left',true);const selector=`.object-row[data-kind="boundary"][data-id="${spec.boundary}"]`;await ctl(selector);
    const p=await read(`(()=>{const r=document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);await dblclick(p.x,p.y);
    await wait(`oc.focus?.t==='face'&&oc.focus.id===${spec.boundary}`);await panel({read,ctl},'right',true);await ctl('[data-fi-tab="prop"]');await ctl(`[data-face-settings="${spec.boundary}"]`);await ctl(`[data-panel-fill-open="${spec.boundary}"]`);
    await choose('[data-face-product-mode]',spec.mode);await wait(phase('ready'));}
  console.log('=== P20551. 派生宿主尺寸與參數使用處：v1／v2、確認／復原重做／真冷開 ===');
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:false});
  // An ordinary native reset alone would retain the earlier P2052 recipes.
  // Establish a new project through the existing confirmed UI before fixtures.
  await read('(async()=>{resetSceneFocus();await setView3(false);})()');
  const dirty=await read('ReferenceWorkspace.context().dirty');await ctl('#fileMenuBtn');
  await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
  await wait('!ReferenceWorkspace.busy&&!oc.busy');
  await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000','line surface 2 origin 6000 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}
    const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
      {op:'publish-material',value:{id:'r03-derived-board',version:1,name:'派生宿主核對板材',kind:'panel',width:915,length:1830,thickness:'6'}},
      {op:'put-parameter',value:{id:90,name:'派生 v1 X',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}},
      {op:'put-parameter',value:{id:91,name:'派生 v2 X',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
    ]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
  for(const spec of CASES){
    await enter(spec);await ctl(action('new'));await fill(field('name'),'派生宿主核對 '+spec.key);await choose(field('corner'),'min-min');await choose(field('lengthAlong'),'v');await ctl(action('save'));
    await wait(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name===${JSON.stringify('派生宿主核對 '+spec.key)}&&r.template.version===${spec.version})`);
    check(spec.key+'_ENTRY',await read(`document.querySelectorAll('[data-ft-workspace="${spec.boundary}"]').length===1&&document.querySelector('[data-face-product-mode]').value===${JSON.stringify(spec.mode)}`));
    await choose(field('on'),spec.boundary);await choose(field('panel'),'["r03-derived-board",1]');await choose(field('threshold'),spec.parameter+':1');await ctl(field('materials'));
    const before=await read(sceneExpression),beforeHistory=await history.capture();await ctl(action('preview'));await wait(phase('confirmable'));await ctl(action('confirm'));await wait(phase('committed'));
    // committed is set before the shipping confirm handler awaits renderObjects.
    // Its ordinary D12 first-layout canvas-pos write belongs to setup, not to
    // observe's read-only interval. Wait for the old, native persisted key;
    // never wait for a new derived marker, size or usage count before T's oracle.
    const generated=nativeHost(await read(stateExpression),spec);
    await wait(`oc.faces.some(f=>f.kind==='placement'&&f.id===${generated.host.id}&&f.hasPos)&&!oc.busy&&!ReferenceWorkspace.busy`);
    await wait(`apiRequest('dump').then(r=>r.ok&&r.text.split('\\n').some(line=>line.startsWith('canvas-pos placement ${generated.host.id} ')))`);
    const committed=await read(sceneExpression);check(spec.key+'_CONFIRM_ONCE',committed!==before&&await history.single(beforeHistory));
    await ctl(action('close'));await panel({read,ctl},'right',false);await ctl('#workspaceBackButton');await wait('!oc.focus&&!oc.busy&&!ReferenceWorkspace.busy');
    const hostId=await observe({send,read,ctl,wait,check},spec,'CONFIRM');
    await ctl('#btnUndo');await wait('!oc.busy&&!ReferenceWorkspace.busy');check(spec.key+'_UNDO_EXACT',await read(sceneExpression)===before);
    check(spec.key+'_UNDO_HOST_ABSENT',await read(`!document.querySelector('.ocard[data-kind="placement"][data-id="${hostId}"]')&&!document.querySelector('.object-row[data-kind="placement"][data-id="${hostId}"]')`));
    await panel({read,ctl},'right',false);
    await selectObject({read,ctl},`.object-row[data-kind="parameter"][data-id="${spec.parameter}"]`);
    check(spec.key+'_UNDO_X_USAGE',await read(`document.querySelector('.ocard[data-kind="parameter"][data-id="${spec.parameter}"]').textContent.includes('1 個欄位 · 0 處使用')`));
    await ctl('#btnRedo');await wait('!oc.busy&&!ReferenceWorkspace.busy');check(spec.key+'_REDO_EXACT',await read(sceneExpression)===committed);await observe({send,read,ctl,wait,check},spec,'REDO');
  }
  await coldOpen({send,read,ctl,check});check('NO_EXCEPTIONS',exceptionCount()===initialExceptions);
  if(!same([...seen].sort(),[...ASSERTIONS].sort()))throw Error('R03_DERIVED_ASSERTION_COVERAGE');
  // Reuse the already reviewed driver measurement/2 wire protocol. Section
  // ownership and the complete exact assertion list are still P20551-specific.
  console.log('R03A_BROWSER_SCOPE '+JSON.stringify({schema:'framing-template-jig-browser-scope/1',assertions:ASSERTIONS.length,subject:'derived-host-data/v1-v2',viewport:{width:390,height:844},isolation:'owned new service/profile; original parent world/project/storage unchanged',coldOpen:'new owned native service/session and new Chrome process/profile; original downloaded gcanvas; zero generator invocations',unrun:['physical touch','physical IME','assistive technology','derived-face member rendering (next slice)']}));
}

// P1284 -> P205 is an existing exact legacy gap. Run inside a separately owned
// service/profile so the gap's stateful predecessor and successor keep all their
// World, project and browser storage. The same existing archive harness owns and
// closes both this context and the workflow's subsequent real cold open.
module.exports=async helpers=>{
  const read=H.makeRead(helpers.eval_),ctl=H.makeCtl({eval_:read,sleep:helpers.sleep,click:helpers.click},
    {attempts:8,pollMs:50,settleMs:80,hitElement:true,before:selector=>helpers.waitForUI('!!document.querySelector('+JSON.stringify(selector)+')',15000)});
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,project:ReferenceWorkspace.getProjectState(),local:Object.entries(localStorage).sort(),session:Object.entries(sessionStorage).sort()}))()`);
  const before=await snapshot(),io=await createArchiveHarness({send:helpers.send,read,ctl});let isolated;
  try{
    isolated=await io.cold();
    const send=isolated.send,sleep=helpers.sleep;
    const click=async(x,y)=>{await send('Input.dispatchMouseEvent',{type:'mouseMoved',x,y});for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1});};
    const dblclick=async(x,y)=>{for(const clickCount of [1,2])for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount});};
    const expectNativeDialog=async(action,expected)=>{
      const waiting=isolated.once('Page.javascriptDialogOpening');await action();const actual=await waiting;
      if(actual.type!=='confirm'||actual.message!==expected.message||expected.accept!==true)throw Error('R205D_NARROW_NATIVE_DIALOG '+JSON.stringify(actual));
    };
    await runNarrow({send,eval_:isolated.read,sleep,click,dblclick,waitForUI:isolated.wait,expectNativeDialog,exceptionCount:()=>isolated.errors.length});
    if(isolated.errors.length)throw Error('R205D_NARROW_CONTEXT_EXCEPTIONS '+JSON.stringify(isolated.errors));
  }finally{
    try{await isolated?.close();}finally{await io.close();}
  }
  const after=await snapshot();
  if(!same(before,after))throw Error('R205D_NARROW_PARENT_CHANGED '+JSON.stringify({before,after}));
  console.log('R205D_NARROW_ISOLATION '+JSON.stringify({parentUnchanged:true,viewport:{width:390,height:844},service:isolated.info.service,browserPid:isolated.info.browserPid}));
};
module.exports.ASSERTIONS=ASSERTIONS;
module.exports.nativeHost=nativeHost;
module.exports.panCardIntoView=panCardIntoView;

async function coldOpen({send,read,ctl,check}){
  const before=await read(`(async()=>({world:(await apiRequest('dump')).text,recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()`),io=await createArchiveHarness({send,read,ctl});
  const savedSource=await read(`fetch('/runtime').then(r=>r.json())`);
  const out=process.env.GEOMETRY_FRAMING_JIG_ARTIFACT_DIR||path.join(os.tmpdir(),'geometry-tests','derived-host-narrow-ui');fs.mkdirSync(out,{recursive:true});let fresh;
  try{
    const saved=await io.save();check('SAVE_FILE',saved.completed===true&&saved.size>0);const bytes=fs.readFileSync(saved.file);fresh=await io.cold();
    if(savedSource.fresh!==true||fresh.info.service.pid===savedSource.pid||fresh.info.service.session===savedSource.session)
      throw Error('R205D_NARROW_COLD_NOT_INDEPENDENT '+JSON.stringify({savedSource,fresh:fresh.info.service}));
    check('FRESH_CONTEXT',fresh.info.service.pid!==fresh.info.sourceRuntime.pid&&fresh.info.service.session!==fresh.info.sourceRuntime.session&&fresh.info.browserPid>0&&await fresh.read(`!ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)`));
    await fresh.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:false});
    await fresh.open(saved.file);await fresh.wait(`!ReferenceWorkspace.busy&&ReferenceWorkspace.context().provenance?.kind==='file'`);
    const opened=await fresh.read(`(async()=>({world:(await apiRequest('dump')).text,recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()`);check('COLD_EXACT',same(opened,before));
    const generation=await fresh.read(`fetch('/framing-template/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'framing-template-read/2',boundaryId:2,template:GeometryFramingRecipes.POLICY_A_TEMPLATE})}).then(r=>r.json()).then(r=>r.generatorInvocations)`);check('COLD_NO_SEARCH',generation===0,{generatorInvocations:generation});
    await fresh.send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:false});
    for(const spec of CASES)await observe({send:fresh.send,read:fresh.read,ctl:fresh.ctl,wait:expression=>fresh.wait(expression,15000),check},spec,'COLD');
    if(fresh.errors.length)throw Error('R03_DERIVED_COLD_EXCEPTIONS '+JSON.stringify(fresh.errors));
    console.log('R03A_BROWSER_PACKAGE '+JSON.stringify({path:saved.file,bytes:bytes.length,sha256:require('node:crypto').createHash('sha256').update(bytes).digest('hex'),nativeService:fresh.info.service,sourceService:fresh.info.sourceRuntime,savedSourceService:savedSource,browserPid:fresh.info.browserPid,profile:fresh.info.profile}));
  }finally{try{await fresh?.close();}finally{await io.close();fs.cpSync(io.directory,path.join(out,path.basename(io.directory)),{recursive:true});}}
}
