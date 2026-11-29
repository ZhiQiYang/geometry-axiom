'use strict';

const {controlProbe, controlWithinClip} = require('../../tests/diagnostics/r16_control_probe.cjs');

// W2: use only trusted CDP input for scrolling and operating controls. Geometry,
// clipping and hit-testing are read together; no focus or auto-scroll to reveal.
module.exports = async ({send, eval_, sleep, click, drag, waitForUI, makeCheck, exceptionCount}) => {
  console.log('=== P1232. W2 網格設定的真實捲動與鍵盤順序 ===');
  const check = makeCheck({prefix:'P1232 ', throwOnFail:false, detailWhenPassing:true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error(value.__err);
    return value;
  };
  const call = (fn, ...args) => read(`(${fn.toString()})(${args.map(x=>JSON.stringify(x)).join(',')})`);
  const probe = async selector => {
    const p=await call(controlProbe,selector);
    // A field-reference select is intentionally transparent over visible
    // chrome. Require its visible backing and all five real hits.
    if (/^#ig[UV](Step|Phase|Panel|Gap|Anchor|Stagger)Source$/.test(selector) &&
        p.computed?.opacity==='0' && p.fullyInsideClip && p.points.every(point=>point.hit)) {
      const backing=await call(controlProbe,`.ig-pf-main:has(${selector}) .ig-pf-box`);
      if (backing.visible) return {...p,visible:true,reachable:true};
    }
    return p;
  };
  const q = selector => `document.querySelector(${JSON.stringify(selector)})`;
  const geometry = () => read(`(()=>{
    const layout=document.querySelector('.ig-layout'), dock=$('igHeightDock'), svg=$('igGridView');
    const scroll=e=>({top:e.scrollTop,max:e.scrollHeight-e.clientHeight,overflow:getComputedStyle(e).overflowY});
    return {layout:scroll(layout),dock:scroll(dock),viewport:[innerWidth,innerHeight],
      dockOverscroll:[getComputedStyle(dock).overscrollBehaviorX,getComputedStyle(dock).overscrollBehaviorY],
      canvasTouch:getComputedStyle(svg).touchAction, canvasHeight:svg.getBoundingClientRect().height,
      headerHeight:layout.getBoundingClientRect().top};
  })()`);
  const settle = () => read('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))');
  const key = async (name, code, vk, modifiers=0) => {
    for (const type of ['rawKeyDown','keyUp']) await send('Input.dispatchKeyEvent',
      {type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  };
  let method = 'wheel';
  async function tap(x,y) {
    if (method === 'wheel') return click(x,y);
    await send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
    await send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  }
  async function visibleClick(selector) {
    const p = await probe(selector);
    if (!controlWithinClip(p)) throw Error('W2 setup/control not hittable: '+JSON.stringify(p));
    await tap(p.points[0].x,p.points[0].y);
    await settle();
  }
  const viewport = async (width,height) => {
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width<761});
    await send('Emulation.setTouchEmulationEnabled',{enabled:method==='touch',...(method==='touch'?{maxTouchPoints:1}:{})});
    await settle();
  };
  // Pick a point in the middle of the visible dock, never the thin space by
  // the scrollbar. After leaving the preview, use visible settings instead.
  const launchPoint = (owner, direction) => call((owner,direction)=>{
    const e=document.querySelector(owner), layout=document.querySelector('.ig-layout');
    const r=e.getBoundingClientRect(), l=layout.getBoundingClientRect();
    const t=Math.max(l.top,r.top,0)+4,b=Math.min(l.bottom,r.bottom,innerHeight)-4;
    const left=Math.max(0,r.left),right=Math.min(r.right,innerWidth);
    const columns=owner==='#igHeightDock'?[0.5,0.25,0.75]:[0.5,0.25,0.75,0.05];
    for (const xFrac of columns) {
      for (const yFrac of direction>0?[0.8,0.6,0.4,0.9,0.2]:[0.2,0.4,0.6,0.1,0.8]) {
        const x=Math.round(left+(right-left)*xFrac), y=Math.round(t+(b-t)*yFrac);
        const hit=document.elementFromPoint(x,y);
        if (b-t>=36&&e.contains(hit)&&!hit.closest('svg,textarea,select,input[type=number]'))
          return {x,y,hit:hit.id||hit.getAttribute('class')||hit.tagName,owner,
            room:Math.floor(direction>0?y-l.top:l.bottom-y)};
      }
    }
    return null;
  },owner,direction);
  async function scroll(point, dy) {
    const {x,y} = point;
    if (method==='wheel') {
      await send('Input.dispatchMouseEvent',{type:'mouseWheel',x,y,deltaX:0,deltaY:dy});
    } else {
      const distance = Math.sign(dy)*Math.min(Math.abs(dy)+16,point.room-3);
      await send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
      for (let i=1;i<=6;i++) {
        await sleep(14);
        await send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x,y:y-distance*i/6}]});
      }
      // Release after stopping so a fling cannot carry the target past us.
      await sleep(100);
      await send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    }
    await settle();
  }
  async function reach(selector, owner, maxSteps=24) {
    const before=await geometry(), steps=[];
    const observe = async () => {
      const p = await probe(selector);
      return {p, ready:controlWithinClip(p)};
    };
    let {p,ready}=await observe();
    let layoutTop=before.layout.top;
    for (let step=0; !ready && p.rect?.height>0 && step<maxSteps; step++) {
      const direction = p.rect.top < p.effectiveClip.top ? -1 : 1;
      const point = owner && layoutTop===before.layout.top ? await launchPoint(owner,direction) :
        await launchPoint('.ig-settings',direction) || await launchPoint('#igHeightDock',direction) ||
        await launchPoint('#igResultSection',direction);
      if (!point) break;
      const deficit = direction<0?p.clipDeficit.top:p.clipDeficit.bottom;
      const dy = direction*Math.max(36,Math.min(200,Math.ceil(deficit)+18));
      await scroll(point,dy);
      const g = await geometry();
      layoutTop=g.layout.top;
      steps.push({hit:point.hit,owner:point.owner,x:point.x,y:point.y,dy,dock:g.dock.top,layout:g.layout.top});
      ({p,ready}=await observe());
      if (steps.length>=3 && steps.slice(-3).every(s=>s.dock===g.dock.top&&s.layout===g.layout.top)) break;
    }
    return {ready,before,steps,after:await geometry(),target:{selector,rect:p.rect,clip:p.effectiveClip,
      disabled:p.disabled,hits:p.points?.map(({hit,hitTarget})=>[hit,hitTarget?.id||hitTarget?.tag])}};
  }
  async function control(selector, label) {
    const target=await reach(selector);
    check(`W2_SETTING_REACH ${label} ${selector}`,target.ready,target);
    if (!target.ready) throw Error(`W2_SETTING_REACH ${label} ${selector}`);
    await visibleClick(selector);
  }
  const value = selector => read(`${q(selector)}.value`);
  async function fill(selector, text, label) {
    const prior = await value(selector);
    await control(selector,label);
    await key('a','KeyA',65,2);
    await send('Input.insertText',{text:String(text)});
    await settle();
    const actual=await value(selector);
    check(`W2_SETTING_CHANGE ${label} ${selector}`,actual===String(text)&&actual!==prior,{prior,actual,text});
  }
  async function radio(group, choice, label) {
    await control(`${group} label:has(input[value="${choice}"])`,label);
    const checked = await read(`${q(group)}.querySelector('input:checked').value`);
    check(`W2_SETTING_RADIO ${label} ${group} ${choice}`,checked===choice,{checked,choice});
  }
  async function select(selector, choice, label) {
    // The select must be reached by the chosen scroll gesture *before* any
    // keyboard input. Use the native select's arrow/Enter handling.
    const index=await read(`[...${q(selector)}.options].filter(o=>!o.disabled).findIndex(o=>o.value===${JSON.stringify(choice)})`);
    if (index<0) throw Error(`No enabled option ${selector}=${choice}`);
    await control(selector,label);
    await key('Home','Home',36);
    for (let i=0;i<index;i++) await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);
    await settle();
    const actual=await value(selector);
    check(`W2_SETTING_SELECT ${label} ${selector}`,actual===choice,{actual,choice});
  }
  async function returnToPreview(label) {
    const before=await geometry(), steps=[];
    for (let i=0;i<24;i++) {
      const g=await geometry();
      if (g.layout.top===0) break;
      const point=await launchPoint('.ig-settings',-1)||await launchPoint('#igHeightDock',-1);
      if (!point) break;
      await scroll(point,-Math.min(240,g.layout.top+20));
      const after=await geometry();
      steps.push({...point,dock:after.dock.top,layout:after.layout.top});
    }
    const after=await geometry(), svg=await probe('#igGridView');
    check(`W2_RETURN_TO_PREVIEW ${label}`,before.layout.top>0&&after.layout.top===0&&svg.points[0].hit,
      {before,after,steps,canvasHit:svg.points[0].hit});
  }
  const dump = () => read(`apiRequest('dump').then(r=>{if(!r.ok)throw Error(r.error);return r.text;})`);
  // Fixtures are the only writes made outside trusted browser input. Use the
  // ordinary native declarations; every action under test is through controls.
  const fixtureIds = {card:710, source:711, mapped:712, alternate:713, surface:714, binding:715};
  async function seedFixtures(addBinding=false) {
    await call(async (ids,addBinding)=>{
      const world=await apiRequest('objects');
      const surfaces=await apiRequest('surfaces');
      if (!world.ok || !surfaces.ok) throw Error('W2 could not inspect fixture ID namespaces');
      const reserved=Object.values(ids);
      const occupied=[...world.faces,...world.gridSystems,...world.gridBindings,...world.parameters,...surfaces.surfaces]
        .filter(row=>reserved.includes(row.id));
      if (occupied.some(row=>!addBinding||![ids.card,ids.mapped].includes(row.id)))
        throw Error('W2 reserved fixture IDs are not free');
      if (addBinding) {
        for (const line of [
          `grid-system ${ids.source} name-hex 573220736f75726365 main-along none u repeat 0 600 v repeat 0 400`,
          `grid-system ${ids.alternate} name-hex 573220616c7465726e617465 main-along none u repeat 0 1200 v repeat 0 800`,
          `surface ${ids.surface} origin 0 0 2500 u +x v +y outline 100,200 2500,200 2500,1800 100,1800`,
          `boundary-vertex-keys ${ids.surface} outer 1 2 3 4 next-key 5`,
          `grid-binding ${ids.binding} on-boundary ${ids.surface} from-system ${ids.source} vertex-key 1 cell 0 0 anchor 0 1 0 1`
        ]) {
          let r=await apiRequest('line '+line);
          if (r.preview?.valid) r=await apiRequest('line confirm '+r.preview.token);
          if (!r.ok || r.preview) throw Error('W2 fixture '+line+' '+r.error);
        }
      } else {
        const initial=await apiRequest('engineering-read');
        const p=await EngineeringAdapter.preview({expectedRevision:initial.revision,operations:[
          {op:'put-parameter',value:{id:ids.card,name:'W2 lengths',fields:[
            {id:3,name:'600 mm',type:'dimension',input:'600'},
            {id:8,name:'400 mm',type:'dimension',input:'400'}]}},
          {op:'put-grid-system',value:{id:ids.mapped,name:'W2 mapped',mainAlong:'none',
            u:'repeat 0 card',v:'repeat 0 card',cardReference:{parameterId:ids.card,uFieldId:3,vFieldId:8}}}
        ]});
        if (!p.valid || !(await EngineeringAdapter.confirm({token:p.token})).ok) throw Error('W2 card fixture failed');
      }
      if (!await renderObjects()) throw Error('W2 fixture render failed');
      return true;
    },fixtureIds,addBinding);
  }
  async function openCard(kind,id) {
    await key('Escape','Escape',27);
    await key('f','KeyF',70);
    await settle();
    const card=`.ocard[data-kind="${kind}"][data-id="${id}"]`;
    const p=await probe(card);
    if (!p.points?.[0].hit) throw Error('W2 fixture card center not hittable '+JSON.stringify(p));
    await tap(p.points[0].x,p.points[0].y);
    await waitForUI(`!!$('gridObjectOpen')`);
    await visibleClick('#gridObjectOpen');
    await waitForUI(`$('infiniteGridWorkspace')?.open && !!$('igGridView')?.dataset.igCamera &&
      !oc.busy && !ReferenceWorkspace.busy && $('igDiscardDraft')?.disabled===false &&
      ($('igBindingForm').hidden || ($('igVertex').options.length>1 && $('igSurface').options.length>1))`);
  }
  async function previewCancel(action,label) {
    const scene=await dump();
    await control(action,label);
    await waitForUI(`!!document.querySelector('.reference-impact[open]')`);
    check(`W2_CANDIDATE_PREVIEW ${label} ${action}`,await read(`!$('impact-confirm').disabled`)&&await dump()===scene);
    await visibleClick('#impact-cancel');
    await waitForUI(`!document.querySelector('.reference-impact[open]') && !oc.busy && !ReferenceWorkspace.busy`);
    check(`W2_CANDIDATE_CANCEL ${label} ${action}`,await dump()===scene);
  }
  async function cardSettings(label) {
    await select('#igCard',String(fixtureIds.card),label);
    await select('#igCardU','3',label);
    await select('#igCardV','8',label);
    await control('#igCardSwap',label);
    check(`W2_CARD_SWAP ${label}`,await value('#igCardU')==='8'&&await value('#igCardV')==='3');
    await select('#igCard','',label);
  }
  async function savedSettings(label) {
    await openCard('grid-system',fixtureIds.mapped);
    try {
      await control('#igCardUnbind > summary',label);
      for (const mode of ['Parameter','Direct']) await previewCancel('#igCardUnbind'+mode,label);
    } finally { await closeGrid(); }
    await openCard('grid-system',fixtureIds.source);
    try {
      await control('#igRuleAdd',label);
      await fill('#igRuleName','W2 signed cell',label);
      await select('#igRuleSelector','cell',label);
      for (const [field,text] of [['CellI',-1],['CellJ',1],['U',2],['V',4]]) await fill('#igRule'+field,text,label);
      await previewCancel('#igRulePreview',label);
      await control('#igRuleCancel',label);
      check(`W2_RULE_DISCARD ${label}`,await read(`$('igRuleEditor').hidden`));
      const name=`W2 published ${label}`;
      await fill('#igName',name,label);
      await control('#igSaveSource',label);
      await waitForUI(`!!document.querySelector('.reference-impact[open]')`);
      await visibleClick('#impact-confirm');
      await waitForUI(`!document.querySelector('.reference-impact[open]') && !oc.busy &&
        !ReferenceWorkspace.busy && $('igTitle')?.textContent===${JSON.stringify(name)}`);
      const saved=await call(async id=>(await apiRequest('objects')).gridSystems.find(row=>row.id===id)?.name,fixtureIds.source);
      check(`W2_SAVE_CONFIRMED ${label}`,saved===name,{saved,name});
    } finally { await closeGrid(); }
    await openCard('grid-binding',fixtureIds.binding);
    try {
      await select('#igSystem',String(fixtureIds.alternate),label);
      await select('#igBoundary','',label);
      await select('#igBoundary',String(fixtureIds.surface),label);
      const keys=await read(`[...$('igVertex').options].map(o=>o.value).filter(Boolean)`);
      await select('#igVertex',keys.at(1),label);
      await fill('#igCellI','-2',label);
      await fill('#igCellJ','1',label);
      await control('#igLocateCell',label);
      check(`W2_LOCATE_CELL ${label}`,await read(`!!$('igGridView').querySelector('[data-ig-cell="-2,1"]')`));
      for (const u of [0,1,2]) for (const v of [0,1,2]) {
        const anchor=`[data-ig-anchor="${u},${v}"]`;
        await control(anchor,label);
        check(`W2_ANCHOR ${label} ${u},${v}`,await read(`${q(anchor)}.getAttribute('aria-pressed')==='true'`));
      }
      await control('.ig-rational > summary',label);
      for (const [field,text] of [['UN',1],['UD',3],['VN',1],['VD',4]]) await fill('#igAnchor'+field,text,label);
      await previewCancel('#igSaveBinding',label);
      // Discard the edited configuration before the independent apply/edge cases.
    } finally { await closeGrid(); }
    await openCard('grid-binding',fixtureIds.binding);
    try {
      await select('#igSurface',String(fixtureIds.surface),label);
      await previewCancel('#igApplyBinding',label);
      await select('#igSurface','',label);
      await control('#igKeyedEditor > summary',label);
      await fill('#igKey1U',90,label);
      // Keep the keyed edge orthogonal when changing its two vertices.
      await fill('#igKey4U',90,label);
      await previewCancel('#igSaveBoundary',label);
      for (const [side,text] of [['Left',10],['Right',20],['Top',30],['Bottom',40]]) await fill('#igGrow'+side,text,label);
      await control('#igGrowBoundary',label);
      const corners=await read(`[1,2,3,4].map(k=>[$('igKey'+k+'U').valueAsNumber,$('igKey'+k+'V').valueAsNumber])`);
      check(`W2_GROW_APPLIED_TO_DRAFT ${label}`,JSON.stringify(corners)==='[[90,170],[2520,170],[2520,1840],[90,1840]]',corners);
      await previewCancel('#igSaveBoundary',label);
      await control('#igDiscardDraft',label);
      await visibleClick('#igDiscardCancel');
      check(`W2_KEEP_DRAFT ${label}`,await value('#igKey1V')==='170');
    } finally { await closeGrid(); }
    await openCard('grid-binding',fixtureIds.binding);
    try {
      await control('#igEditSource',label);
      // Both forms are mounted, even in binding mode. A name value alone
      // cannot tell that the asynchronous source navigation has rendered.
      await waitForUI(`$('igSourceForm')?.hidden===false && $('igBindingForm')?.hidden===true && $('igDiscardDraft')?.disabled===false`);
      check(`W2_BACK_TO_SOURCE ${label}`,await value('#igName')===`W2 published ${label}`);
    } finally { await closeGrid(); }
  }
  async function dimension(selector,text,label) {
    await select(selector+'Source',`${fixtureIds.card}:3`,label);
    check(`W2_PARAMETER_FIELD ${label} ${selector}`,await read(`${q(selector)}.readOnly`)&&await value(selector)==='600');
    await select(selector+'Source','',label);
    await fill(selector,text,label);
  }
  async function sourceSettings(label) {
    const scene=await dump();
    await cardSettings(label);
    await fill('#igName','W2 phone source',label);
    for (const axis of ['U','V']) {
      const base='#ig'+axis, lower=axis.toLowerCase();
      await radio(base+'Source','none',label);
      await radio(base+'Source','repeat',label);
      await dimension(base+'Step',axis==='U'?800:480,label);
      await dimension(base+'Phase',axis==='U'?10:-20,label);
      await radio(base+'Source','repeat-panel',label);
      for (const [field,text] of [['Panel',650],['Gap',20],['Anchor',30]]) await dimension(base+field,text,label);
      await control(`[data-ig-add-stagger="${lower}"]`,label);
      await dimension(base+'Stagger',40,label);
      await control(`[data-ig-remove-stagger="${lower}"]`,label);
      check(`W2_REMOVE_STAGGER ${label} ${axis}`,(await probe(base+'Stagger')).rect?.height===0&&await value(base+'Stagger')==='');
    }
    await radio('#igMainAlong','v',label);
    await control('#igTrial > summary',label);
    await control('#igTrialEnabled',label);
    check(`W2_TRIAL_ENABLED ${label}`,await read(`$('igTrialEnabled').checked && !!$('igGridView').querySelector('[data-ig-trial-boundary]')`));
    for (const [field,text] of [['Width',2600],['Height',1900],['X',60],['Y',80],['Offset',10]]) await fill('#igTrial'+field,text,label);
    await select('#igTrialDirection','both',label);
    await select('#igTrialAlign','min',label);
    const nextFace=await read(`[...$('igTrialFace').options].find(o=>o.value!=='0'&&o.value!==$('igTrialFace').value)?.value`);
    await select('#igTrialFace',nextFace,label);
    // Return from the lowest edited controls to the name and then to preview.
    const back=await reach('#igName');
    check(`W2_RETURN_TO_NAME ${label}`,back.ready&&back.after.layout.top<back.before.layout.top,back);
    await returnToPreview(label);
    const camera=await read(`$('igGridView').dataset.igCamera`);
    await control('#igTrialFit',label);
    const trial=await read(`({camera:$('igGridView').dataset.igCamera,rect:$('igGridView').querySelector('[data-ig-trial-boundary]')?.getAttribute('data-ig-trial-boundary')})`);
    check(`W2_TRIAL_FIT ${label}`,trial.camera!==camera&&trial.rect==='60,80,2660,1980',trial);
    await control('#igSaveSource',label);
    await waitForUI(`!!document.querySelector('.reference-impact[open]')`);
    check(`W2_SOURCE_PREVIEW ${label}`,await read(`!$('impact-confirm').disabled`)&&await dump()===scene);
    await visibleClick('#impact-cancel');
    await waitForUI(`!document.querySelector('.reference-impact[open]') && !ReferenceWorkspace.busy`);
    check(`W2_SOURCE_CANCEL ${label}`,await dump()===scene);
  }
  async function focusOrder(label) {
    await visibleClick('#igName');
    const start = await read('document.activeElement.id');
    await key('Tab','Tab',9);
    const next = await read('document.activeElement.id');
    await key('Tab','Tab',9,8);
    const back = await read('document.activeElement.id');
    const domOrder = await read(`!!($('igName').compareDocumentPosition($('igCard')) & Node.DOCUMENT_POSITION_FOLLOWING)`);
    check(`W2_FOCUS_ORDER ${label}`,start==='igName'&&next==='igCard'&&back==='igName'&&domOrder,{start,next,back,domOrder});
  }
  async function openGrid() {
    if (await read('innerWidth===320')) {
      // At this height the library's quick-entry card is itself in a nested
      // scroller. Use the existing mobile Create menu for the same action.
      await visibleClick('#mobileCreateObject');
      await visibleClick('#btnQuickGrid');
    } else {
      if (!controlWithinClip(await probe('#btnNewGridSystem'))) await visibleClick('#toggleLeft');
      await visibleClick('#btnNewGridSystem');
    }
    if (await read(`!!$('gridDraftChooser')?.open`))
      await visibleClick('#gridDraftChooser button:not([data-draft-id]):nth-last-child(2)');
    await waitForUI(`$('infiniteGridWorkspace')?.open && !!$('igGridView')?.dataset.igCamera &&
      !ReferenceWorkspace.busy && $('igDiscardDraft')?.disabled===false`);
  }
  async function closeGrid() {
    if (await read(`!!$('infiniteGridWorkspace')?.open`)) {
      await waitForUI(`!oc.busy && !ReferenceWorkspace.busy && $('igDiscardDraft')?.disabled===false`);
      await visibleClick('#igDiscardDraft');
      await visibleClick('#igDiscardConfirm');
      await waitForUI(`!$('infiniteGridWorkspace')?.open`);
      // Give the existing 600 ms recovery debounce time to persist the
      // discard before the next first-visit reload can restore a draft.
      await sleep(850);
    }
  }
  const lessonKey='geometry-tool-lessons-v1';
  const priorLesson=await read(`localStorage.getItem(${JSON.stringify(lessonKey)})`);
  const resetLesson = async () => {
    await call((key,prior)=>{
      const seen=prior===null?[]:JSON.parse(prior);
      localStorage.setItem(key,JSON.stringify(seen.filter(item=>item!=='grid:infinite-first')));
      return true;
    },lessonKey,priorLesson);
    // Guidance caches seen lessons at load time; reload to start a first visit.
    const oldTime=await read('performance.timeOrigin');
    await send('Page.reload');
    await waitForUI(`performance.timeOrigin!==${oldTime} && typeof ReferenceWorkspace!=='undefined' &&
      typeof connection!=='undefined' && connection.phase==='ready' && !ReferenceWorkspace.busy && ReferenceWorkspace.getProjectInfo().recovery.state!=='pending'`);
  };
  try {
    await seedFixtures();
    const sizes=[[390,844],[320,568]], inputs=['wheel','touch'];
    let allChains=true;
    for (const [width,height] of sizes) {
      for (const input of inputs) {
        for (const teaching of [true,false]) {
          method=input;
          const label=`${width}x${height} ${input} ${teaching?'teaching':'normal'}`;
          await viewport(width,height);
          await resetLesson();
          await openGrid();
          try {
            if (!teaching) await visibleClick('#igWorkspaceLesson [data-guidance-dismiss]');
            const lesson=await read(`!$('igWorkspaceLesson').hidden`);
            check(`W2_INITIAL_STATE ${label}`,lesson===teaching,{lesson,teaching});
            const transition=await reach('#igName','#igHeightDock');
            const passed = transition.ready && transition.before.viewport.join('x')===`${width}x${height}` &&
              transition.before.layout.top===0 && transition.after.layout.top>0 && transition.steps.length>0;
            check(`W2_MOBILE_VERTICAL_CHAIN ${label}`,passed,transition);
            allChains &&= passed;
            if (passed) {
              await focusOrder(label);
              await sourceSettings(label);
            }
          } finally {
            await closeGrid();
          }
        }
      }
    }
    if (allChains) {
      // Add binding review views only after the first-visit reload matrix.
      await seedFixtures(true);
      for (const [width,height] of sizes) for (const input of inputs) {
        method=input;
        await viewport(width,height);
        await savedSettings(`${width}x${height} ${input} existing`);
      }
    }
    method='wheel';
    await viewport(1400,900);
    await openGrid();
    try {
      const before=await geometry();
      check('W2_DESKTOP_HEIGHT_AND_CONTAINMENT',before.canvasHeight===900-before.headerHeight&&
        before.dockOverscroll.join(' ')==='contain contain'&&before.canvasTouch==='none',before);
      const p=await probe('#igGridView'), {x,y}=p.points[0];
      const camera=()=>read(`$('igGridView').dataset.igCamera`);
      const initial=await camera();
      await send('Input.dispatchMouseEvent',{type:'mouseWheel',x,y,deltaX:0,deltaY:-120});
      await settle();const zoom=await camera();
      await drag(x,y,x+45,y+30);await settle();const pan=await camera();
      check('W2_DESKTOP_ZOOM_AND_PAN',initial!==zoom&&zoom!==pan&&(await geometry()).layout.top===0,{initial,zoom,pan});
      await focusOrder('1400x900');
    } finally {
      await closeGrid();
    }
  } finally {
    await call((key,value)=>{if(value===null)localStorage.removeItem(key);else localStorage.setItem(key,value);return true;},lessonKey,priorLesson);
    await send('Emulation.setTouchEmulationEnabled',{enabled:false});
    await send('Emulation.clearDeviceMetricsOverride');
  }
  check('W2_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions,{before:initialExceptions,after:exceptionCount()});
};
