'use strict';
/* H5/W2: trusted wheel/touch reachability. P1231/P4541 stay unchanged.
 * No programmatic focus or scroll establishes arrival. */
const {controlProbe,controlWithinClip}=require('../../tests/diagnostics/r16_control_probe.cjs');
const {scrollProbe,pointProbe,pointWithinScrollOwner}=require('../../tests/diagnostics/w2_scroll_probe.cjs');
module.exports=async helpers=>{
  const {send,eval_,click,sleep,waitForUI,makeCheck,exceptionCount,expectNativeDialog}=helpers;
  console.log('=== P5355. W2 完整網格的窄螢幕自然捲動 ===');
  const check=makeCheck({prefix:'P5355 ',throwOnFail:true}),exceptions=exceptionCount();
  const read=async expression=>{const r=await eval_(expression);if(r?.__err)throw Error('P5355 evaluate '+r.__err);return r;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(x=>JSON.stringify(x)).join(',')+')');
  const frames=()=>read('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))');
  const key=async(name,code,vk,modifiers=0)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});};
  let gesture='wheel',tag='';
  // Every physical start must pass immediately. Report the three checks
  // once per matrix case: scroll inertia can change the number of moves.
  let starts;
  const verifyStart=(name,ok,details)=>{
    if(!ok)check(name+' '+tag,false,details);
    if(name==='W2_GESTURE_HIT')starts.W2_GESTURE_HIT++;
    else if(name==='W2_GESTURE_START_HIT')starts.W2_GESTURE_START_HIT++;
    else if(name==='W2_GESTURE_START_DOCK')starts.W2_GESTURE_START_DOCK++;
    else throw Error('P5355 unexpected gesture guard '+name);
  };
  const gestureAt=async(origin,delta,initialDock=false)=>{
    starts.total++;
    verifyStart('W2_GESTURE_HIT',origin.insideLayout&&!origin.insideCanvas&&origin.room>=32,origin);
    const distance=gesture==='touch'?Math.sign(delta)*Math.min(Math.abs(delta),origin.room*.7,140):0,
      start=origin.y+distance/2,requireDock=initialDock||origin.owner==='dock';
    const actual=await call(pointProbe,origin.x,start);
    console.log('P5355_GESTURE_START '+JSON.stringify({tag,gesture,delta,requireDock,origin,actual}));
    verifyStart('W2_GESTURE_START_HIT',pointWithinScrollOwner(actual),actual);
    if(requireDock)starts.required++;
    if(requireDock)verifyStart('W2_GESTURE_START_DOCK',pointWithinScrollOwner(actual,true),actual);
    if(gesture==='wheel')await send('Input.dispatchMouseEvent',{type:'mouseWheel',x:origin.x,y:origin.y,deltaX:0,deltaY:delta});
    else{
      await send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:origin.x,y:start,id:0}]});
      for(let i=1;i<=6;i++){await send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:origin.x,y:start-distance*i/6,id:0}]});await sleep(16);}
      await send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    }
    await sleep(70);await frames();
  };
  const reach=async(selector,label=selector,initialDock=false)=>{
    let p,returnToDock;
    for(let attempt=0;attempt<60;attempt++){
      p=await call(controlProbe,selector);const state=await call(scrollProbe,selector);
      console.log('P5355_SCROLL '+JSON.stringify({tag,label,gesture,attempt,state,control:p}));
      // The fit button can be fully visible before the dock has enough
      // room for the return gesture. Keep scrolling back to the preview
      // until both the button and a real dock origin are reachable.
      returnToDock=selector==='#igFit'&&!state.origin.insideDock;
      if(controlWithinClip(p)&&!returnToDock)break;
      if(!p.exists||!p.rect?.width||!p.rect?.height)break;
      const delta=returnToDock?-Math.min(220,Math.max(80,state.layoutY)):
        Math.max(-220,Math.min(220,p.rect.top-(state.top+12)));
      let origin=state.origin;
      // When only a sliver of settings has entered the viewport, keep
      // using the reserved column between the dock and the settings.
      // Probe that lane afresh, and still verify the actual offset start.
      if(origin.owner==='settings'&&origin.room<32&&state.dock&&state.settings){
        const top=Math.max(state.top,state.dock.bottom)+8,bottom=Math.min(state.bottom,state.settings.top)-8;
        if(bottom-top>=32){
          const center=await call(pointProbe,(state.dock.left+state.dock.right)/2,(top+bottom)/2);
          origin={...center,owner:'reserved-column',room:bottom-top};
        }
      }
      await gestureAt(origin,Math.abs(delta)<18?(p.rect.top<state.top?-40:40):delta,initialDock&&attempt===0);
    }
    check('W2_MOBILE_VERTICAL_CHAIN '+tag+' '+label,controlWithinClip(p)&&!returnToDock,p);return p;
  };
  const ctl=async(selector)=>{const p=await reach(selector);await click(p.points.at(0).x,p.points.at(0).y);await sleep(80);await frames();};
  const fill=async(selector,value)=>{await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await frames();check('W2_FIELD_EDIT '+tag+' '+selector,await read(`document.querySelector(${JSON.stringify(selector)}).value`)===String(value));};
  const select=async(selector,value)=>{
    const options=await read(`Array.from(document.querySelector(${JSON.stringify(selector)}).options).map(o=>({value:o.value,disabled:o.disabled}))`);
    const available=options.filter(o=>!o.disabled),index=available.findIndex(o=>o.value===String(value));
    check('W2_REAL_OPTION '+tag+' '+selector,index>=0,{value,options});
    if(/^#ig[UV](Step|Phase|Panel|Gap|Anchor|Stagger)Source$/.test(selector)){
      // The painted control is the parameter icon/name. The transparent
      // native select above it must receive all five actual pointer hits.
      await reach('.ig-pf-main:has(select'+selector+')',selector);
      const face=await call(controlProbe,'.ig-pf-main:has(select'+selector+') .ig-pf-ref');
      const native=await call(controlProbe,selector);
      const point=face.points?.at(0);
      check('W2_REFERENCE_BUTTON '+tag+' '+selector,face.visible&&face.fullyInsideClip&&
        native.exists&&!native.disabled&&native.fullyInsideClip&&native.points.length===5&&
        native.points.every(p=>p.hit)&&await call((sel,x,y)=>document.elementFromPoint(x,y)===document.querySelector(sel),
          selector,point.x,point.y),{face,native});
      await click(point.x,point.y);await sleep(80);await frames();
    }else await ctl(selector);
    await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await frames();
    check('W2_SELECTED_VALUE '+tag+' '+selector,await read(`document.querySelector(${JSON.stringify(selector)}).value`)===String(value));
  };
  // At phone widths the main toolbar is a one-row scrollport. This is
  // fixture navigation, before the first measured gesture inside the grid.
  const outside=async selector=>{
    let p=await call(controlProbe,selector);
    for(let n=0;n<8&&!controlWithinClip(p);n++){
      const clip=p.clips?.find(c=>c.overflowY==='auto'&&c.scrollHeight>c.clientHeight&&
        (p.rect.top<c.top||p.rect.bottom>c.bottom));
      if(!clip)break;
      const x=(clip.left+clip.right)/2,y=(clip.top+clip.bottom)/2;
      const hit=await call((sel,x,y)=>{
        const node=document.elementFromPoint(x,y);
        for(let e=document.querySelector(sel)?.parentElement;e;e=e.parentElement)
          if(e.scrollHeight>e.clientHeight&&getComputedStyle(e).overflowY==='auto'&&e.contains(node))return true;
        return false;
      },selector,x,y);
      if(!hit)break;
      const deltaY=Math.round((p.rect.top+p.rect.bottom)/2-y);
      await send('Input.dispatchMouseEvent',{type:'mouseWheel',x,y,deltaX:0,deltaY});
      await sleep(100);await frames();p=await call(controlProbe,selector);
    }
    check('W2_ENTRY '+tag+' '+selector,controlWithinClip(p),p);
    await click(p.points.at(0).x,p.points.at(0).y);await sleep(80);await frames();
  };
  const dump=()=>read(`apiRequest('dump').then(r=>{if(!r.ok)throw Error('W2 dump');return r.text;})`);
  const history=()=>read(`(()=>{const h=ReferenceWorkspace.history;return {undo:h.undo.length,redo:h.redo.length,ids:[...h.frame.ids]};})()`);
  const unchanged=async(label,before)=>check('W2_WORLD_UNCHANGED '+tag+' '+label,(await dump())===before);
  const cancel=async(selector,before)=>{
    await ctl(selector);await waitForUI(`!!document.querySelector('dialog.reference-impact[open]')`);
    await key('Escape','Escape',27);await waitForUI(`!document.querySelector('dialog.reference-impact[open]')&&!$('infiniteGridWorkspace').classList.contains('ig-busy')`);
    await unchanged(selector,before);
  };
  const discard=async()=>{await ctl('#igDiscardDraft');await outside('#igDiscardConfirm');await waitForUI(`!$('infiniteGridWorkspace').open`);};
  const enter=async(kind)=>{
    // A previous selection moves the zoom row out of the dock into a
    // fixed inspector. Return to the ordinary canvas before fitting again.
    if(await read("document.body.classList.contains('canvas-has-inspector')")){
      await key('Escape','Escape',27);await frames();
      await waitForUI("!document.body.classList.contains('canvas-has-inspector')");
    }
    if(kind==='new'){
      const visible=await call(controlProbe,'#btnNewGridSystem');if(!controlWithinClip(visible))await outside('#toggleLeft');
      await outside('#btnNewGridSystem');
    }else{
      await outside('#btnZoom');await outside('.ocard[data-kind="'+(kind==='binding'?'grid-binding':'grid-system')+'"][data-id="'+(kind==='binding'?'32':kind==='card'?'33':'31')+'"]');
      await waitForUI(`!!$('gridObjectOpen')&&!ReferenceWorkspace.busy`);await outside('#gridObjectOpen');
    }
    await waitForUI(`$('infiniteGridWorkspace')?.open&&!$('infiniteGridWorkspace').classList.contains('ig-busy')&&!ReferenceWorkspace.busy`);await frames();
  };
  const reload=async()=>{
    await read('window.__p5355Reload=true;void 0');await send('Page.reload');
    const deadline=Date.now()+20000;let loaded=false;
    while(Date.now()<deadline){try{loaded=await read(`window.__p5355Reload!==true&&document.readyState==='complete'`);}catch(e){
      if(!/Execution context was destroyed|Cannot find context|Inspected target navigated/.test(e.message))throw e;
    }if(loaded)break;await sleep(50);}
    check('W2_RELOAD_READY '+tag,loaded);
    await waitForUI(`typeof ReferenceWorkspace!=='undefined'&&typeof connection!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&ReferenceWorkspace.getProjectInfo().recovery.state!=='pending'`);
  };
  // Isolated fixture construction only; every measured entry uses App controls.
  const seed=async()=>read(`(async()=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();resetSceneFocus();await setView3(false);closePanels();
    if(!(await apiRequest('reset')).ok)throw Error('W2 reset');
    for(const line of ['surface 1 origin 0 0 2500 u +x v +y outline 0,0 2400,0 2400,2400 0,2400',
      'boundary-vertex-keys 1 outer 1 2 3 4 next-key 5',
      'grid-system 31 name-hex 5732 main-along u u repeat 0 400 v repeat 0 600',
      'grid-binding 32 on-boundary 1 from-system 31 vertex-key 1 cell 0 0 anchor 0 1 0 1']){
      let r=await apiRequest('line '+line);if(r.preview){if(!r.preview.valid)throw Error('W2 seed preview');r=await apiRequest('line confirm '+r.preview.token);}if(!r.ok)throw Error(JSON.stringify(r));}
    const revision=(await apiRequest('engineering-read')).revision;
    const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
      {op:'put-parameter',value:{id:10,name:'W2 長度卡',fields:[{id:3,name:'寬',type:'dimension',input:'400'},{id:8,name:'長',type:'dimension',input:'600'}]}},
      {op:'put-grid-system',value:{id:33,name:'W2 卡引用',mainAlong:'none',cardReference:{parameterId:10,uFieldId:3,vFieldId:8},u:'repeat 0 card',v:'repeat 0 card'}}]})})).json();
    if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));if(!(await apiRequest('engineering-confirm '+p.preview.token)).ok)throw Error('W2 parameters');
    if(!await renderObjects())throw Error('W2 render');setOcTool('select');return true;})()`);
  const firstArrival=async(teaching,before)=>{
    const start=await call(scrollProbe,'#igName'),counts=await history(),name=await call(controlProbe,'#igName');
    check('W2_INITIAL_DOCK '+tag,start.origin.insideDock&&start.layoutY===0&&!controlWithinClip(name),{start,name});
    check('W2_TEACHING_STATE '+tag,await read(`!$('igWorkspaceLesson').hidden`)===teaching);
    await reach('#igName','首次只靠手勢到名稱',true);
    check('W2_NO_ARRIVAL_HISTORY '+tag,JSON.stringify(await history())===JSON.stringify(counts));await unchanged('first-arrival',before);
    await ctl('#igName');await key('Tab','Tab',9);check('W2_TAB_ORDER '+tag,await read(`document.activeElement.id==='igCard'`));
    await key('Tab','Tab',9,8);check('W2_SHIFT_TAB_ORDER '+tag,await read(`document.activeElement.id==='igName'`));
    const {result:ax}=await send('Accessibility.getFullAXTree');
    check('W2_ACCESSIBILITY_TREE '+tag,Array.isArray(ax?.nodes)&&ax.nodes.length>0);
    console.log('P5355_ACCESSIBILITY '+JSON.stringify({tag,nodes:ax.nodes.filter(n=>n.name?.value==='長度來源'||n.name?.value==='名稱')}));
    check('W2_ACCESSIBILITY_CONTROLS '+tag,ax.nodes.some(n=>n.role?.value==='textbox'&&n.name?.value==='名稱')&&ax.nodes.some(n=>n.role?.value==='combobox'&&n.name?.value==='長度來源'));
    check('W2_DOM_ORDER '+tag,await read(`!!($('igName').compareDocumentPosition($('igCard'))&Node.DOCUMENT_POSITION_FOLLOWING)`));
  };
  const sourceWalk=async(before)=>{
    // Rules use their own clean editor before ordinary source edits.
    await ctl('#igRuleAdd');await fill('#igRuleName','W2 規則');await select('#igRuleSelector','cell');
    await fill('#igRuleCellI','1');await fill('#igRuleCellJ','2');await fill('#igRuleU','2');await fill('#igRuleV','3');
    await cancel('#igRulePreview',before);await ctl('#igRuleCancel');
    check('W2_RULE_CANCEL '+tag,await read(`$('igRuleEditor').hidden`));
    await fill('#igName','W2 尚未套用');await select('#igCard','10');await select('#igCardU','3');await select('#igCardV','8');
    await ctl('#igCardSwap');check('W2_CARD_SWAP '+tag,await read(`$('igCardU').value==='8'&&$('igCardV').value==='3'`));await select('#igCard','');
    for(const axis of ['u','v']){
      const p='#ig'+axis.toUpperCase();
      await ctl(p+'Source label:has(input[value="none"])');check('W2_NONE '+tag+' '+axis,await read(`$('ig${axis.toUpperCase()}Source').value==='none'`));
      await ctl(p+'Source label:has(input[value="repeat"])');await fill(p+'Step','500');await fill(p+'Phase','7');
      for(const field of ['Step','Phase']){await select(p+field+'Source','10:3');await select(p+field+'Source','');}
      await ctl(p+'Source label:has(input[value="repeat-panel"])');
      for(const [field,value] of [['Panel','600'],['Gap','4'],['Anchor','9']]){
        await fill(p+field,value);await select(p+field+'Source','10:3');await select(p+field+'Source','');await fill(p+field,value);
      }
      await ctl('[data-ig-add-stagger="'+axis+'"]');await fill(p+'Stagger','12');await select(p+'StaggerSource','10:3');await select(p+'StaggerSource','');
      await ctl('[data-ig-remove-stagger="'+axis+'"]');check('W2_STAGGER_REMOVE '+tag+' '+axis,await read(`$('ig${axis.toUpperCase()}Stagger').value===''`));
      await ctl(p+'Source label:has(input[value="repeat"])');await fill(p+'Step',axis==='u'?'400':'600');await fill(p+'Phase','0');
    }
    for(const value of ['none','v','u']){await ctl('#igMainAlong label:has(input[value="'+value+'"])');check('W2_MAIN_AXIS '+tag+' '+value,await read(`$('igMainAlong').value`)===value);}
    await ctl('#igTrial > summary');await ctl('label:has(> #igTrialEnabled)');
    for(const [field,value] of [['Width','1800'],['Height','1200'],['X','25'],['Y','35'],['Offset','6']])await fill('#igTrial'+field,value);
    await select('#igTrialFace','27');await select('#igTrialDirection','both');await select('#igTrialAlign','min');
    await ctl('#igTrialFit');await waitForUI(`!!document.querySelector('[data-ig-trial-boundary]')`);
    check('W2_TRIAL_RECT '+tag,await read(`document.querySelector('[data-ig-trial-boundary]').getAttribute('data-ig-trial-boundary')==='25,35,1825,1235'`));
    await reach('#igName','從設定底部回到名稱');await ctl('#igFit');
    const returned=await call(scrollProbe,'#igName');check('W2_RETURN_TO_PREVIEW '+tag,returned.origin.insideDock,returned);
    await cancel('#igSaveSource',before);await discard();await unchanged('source-discard',before);
  };
  const bindingWalk=async(before)=>{
    await enter('binding');await reach('#igSystem');await select('#igSystem','31');await select('#igBoundary','1');await select('#igVertex','outer:1');
    await fill('#igCellI','2');await fill('#igCellJ','3');await ctl('#igLocateCell');
    for(const u of [0,1,2])for(const v of [0,1,2]){
      await ctl('[data-ig-anchor="'+u+','+v+'"]');
      check('W2_ANCHOR '+tag+' '+u+','+v,await read(`Number($('igAnchorUN').value)/Number($('igAnchorUD').value)===${u}/2&&Number($('igAnchorVN').value)/Number($('igAnchorVD').value)===${v}/2`));
    }
    await ctl('.ig-rational > summary');for(const [field,value] of [['UN','1'],['UD','3'],['VN','2'],['VD','3']])await fill('#igAnchor'+field,value);
    await cancel('#igSaveBinding',before);await discard();
    // Reopen a clean binding before boundary/application previews.
    await enter('binding');await reach('#igSystem');await ctl('#igKeyedEditor > summary');
    await fill('#igKey1U','-10');check('W2_KEYED_VERTEX_EDIT '+tag,await read(`$('igKey1U').value==='-10'`));await fill('#igKey1U','0');
    for(const [side,value] of [['Left','10'],['Right','20'],['Top','30'],['Bottom','40']])await fill('#igGrow'+side,value);
    const vertices=await read(`Array.from($('igKeyedVertices').querySelectorAll('input')).map(e=>[e.id,e.value])`);
    await ctl('#igGrowBoundary');const grown=await read(`Array.from($('igKeyedVertices').querySelectorAll('input')).map(e=>[e.id,e.value])`);
    check('W2_GROW_BUTTON_EFFECT '+tag,JSON.stringify(grown)!==JSON.stringify(vertices),{vertices,grown});
    const expected=[['igKey1U','-10'],['igKey1V','-30'],['igKey2U','2420'],['igKey2V','-30'],['igKey3U','2420'],['igKey3V','2440'],['igKey4U','-10'],['igKey4V','2440']];
    check('W2_GROW_FOUR_SIDES '+tag,JSON.stringify(grown)===JSON.stringify(expected),{expected,grown});
    await cancel('#igSaveBoundary',before);
    // Handle the real confirmation before any frame/evaluation wait.
    const close=await reach('#igClose');
    await expectNativeDialog(()=>click(close.points.at(0).x,close.points.at(0).y),{
      message:'邊界頂點或承載面套用尚未確認。返回會捨棄這些設定；來源／配置原始輸入仍保留。確定返回？',accept:true});
    await waitForUI(`!$('infiniteGridWorkspace').open`);
    await enter('binding');await select('#igSurface','1');await cancel('#igApplyBinding',before);await select('#igSurface','');
    await ctl('#igEditSource');await waitForUI(`!$('igSourceForm').hidden`);await reach('#igName');await ctl('#igClose');await unchanged('binding-roundtrip',before);
  };
  const storage='geometry-tool-lessons-v1',prior=await call(k=>localStorage.getItem(k),storage);
  try{
    for(const size of [{width:390,height:844},{width:320,height:568}])for(const input of ['wheel','touch'])for(const teaching of [true,false]){
      starts={total:0,required:0,W2_GESTURE_HIT:0,W2_GESTURE_START_HIT:0,W2_GESTURE_START_DOCK:0};
      gesture=input;tag=size.width+'x'+size.height+'-'+input+'-'+(teaching?'教學':'正常');
      await call((k,show)=>{const seen=JSON.parse(localStorage.getItem(k)||'[]').filter(x=>x!=='grid:infinite-first');if(!show)seen.push('grid:infinite-first');localStorage.setItem(k,JSON.stringify(seen));return true;},storage,teaching);
      await reload();await send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:true});await send('Emulation.setTouchEmulationEnabled',{enabled:input==='touch'});await sleep(220);await frames();
      await seed();const before=await dump();await enter('source');await firstArrival(teaching,before);await sourceWalk(before);
      await enter('new');await fill('#igName','W2 新來源草稿');await cancel('#igSaveSource',before);await discard();
      for(const mode of ['Direct','Parameter']){
        await enter('card');await ctl('#igCardUnbind > summary');await cancel('#igCardUnbind'+mode,before);await ctl('#igClose');
      }
      await bindingWalk(before);
      check('W2_GESTURE_HIT '+tag,starts.total>0&&starts.W2_GESTURE_HIT===starts.total,starts);
      check('W2_GESTURE_START_HIT '+tag,starts.W2_GESTURE_START_HIT===starts.total,starts);
      check('W2_GESTURE_START_DOCK '+tag,starts.required>0&&starts.W2_GESTURE_START_DOCK===starts.required,starts);
      console.log('P5355_MATRIX_COMPLETE '+tag+' '+JSON.stringify(starts));
    }
    tag='1400x900-control';gesture='wheel';await send('Emulation.setTouchEmulationEnabled',{enabled:false});await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});await sleep(220);await enter('source');
    const desktop=await call(scrollProbe,'#igName');check('W2_DESKTOP_CONTAINMENT '+tag,desktop.dockStyle.x==='contain'&&desktop.dockStyle.y==='contain',desktop);
    const height=await read(`(()=>{const c=document.querySelector('.ig-canvas').getBoundingClientRect();return {height:c.height,expected:innerHeight-parseFloat(getComputedStyle($('infiniteGridWorkspace')).getPropertyValue('--r123h-dialog-header'))};})()`);
    check('W2_PREVIEW_HEIGHT '+tag,height.height===height.expected,height);
    const zoom=await read(`$('igZoom').textContent`);await outside('#igZoomIn');check('W2_ZOOM_RETAINED '+tag,await read(`$('igZoom').textContent`)!==zoom);await outside('#igFit');await outside('#igClose');
    check('W2_NO_RUNTIME_EXCEPTION',exceptionCount()===exceptions,{before:exceptions,after:exceptionCount()});
  }finally{
    await read(`(()=>{InfiniteGridWorkspace.close(true);return true;})()`);
    await call((k,value)=>{if(value===null)localStorage.removeItem(k);else localStorage.setItem(k,value);return true;},storage,prior);
    await send('Emulation.setTouchEmulationEnabled',{enabled:false});await send('Emulation.clearDeviceMetricsOverride');await reload();
  }
};
