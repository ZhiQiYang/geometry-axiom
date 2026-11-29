'use strict';

const {controlProbe, controlWithinClip} = require('../../tests/diagnostics/r16_control_probe.cjs');

// W2: use only trusted CDP input for scrolling and operating controls. Geometry,
// clipping and hit-testing are read together; no focus or auto-scroll to reveal.
module.exports = async ({send, eval_, sleep, click, drag, waitForUI, makeCheck, exceptionCount}) => {
  console.log('=== P1232. W2 網格設定的真實捲動與鍵盤順序 ===');
  const check = makeCheck({prefix:'P1232 ', throwOnFail:false});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error(value.__err);
    return value;
  };
  const call = (fn, ...args) => read(`(${fn.toString()})(${args.map(x=>JSON.stringify(x)).join(',')})`);
  const probe = selector => call(controlProbe, selector);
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
    for (const xFrac of [0.5,0.25,0.75]) {
      for (const yFrac of direction>0?[0.8,0.6,0.4]:[0.2,0.4,0.6]) {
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
    for (let step=0; !ready && p.rect?.height>0 && step<maxSteps; step++) {
      const direction = p.rect.top < p.effectiveClip.top ? -1 : 1;
      const point = owner ? await launchPoint(owner,direction) :
        await launchPoint('.ig-settings',direction) || await launchPoint('#igHeightDock',direction);
      if (!point) break;
      const deficit = direction<0?p.clipDeficit.top:p.clipDeficit.bottom;
      const dy = direction*Math.max(36,Math.min(200,Math.ceil(deficit)+18));
      await scroll(point,dy);
      const g = await geometry();
      steps.push({hit:point.hit,owner:point.owner,x:point.x,y:point.y,dy,dock:g.dock.top,layout:g.layout.top});
      ({p,ready}=await observe());
      if (steps.length>=3 && steps.slice(-3).every(s=>s.dock===g.dock.top&&s.layout===g.layout.top)) break;
    }
    return {ready,before,steps,after:await geometry(),target:{selector,rect:p.rect,clip:p.effectiveClip,
      disabled:p.disabled,hits:p.points?.map(({hit,hitTarget})=>[hit,hitTarget?.id||hitTarget?.tag])}};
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
    await waitForUI(`$('infiniteGridWorkspace')?.open && !!$('igGridView')?.dataset.igCamera && !ReferenceWorkspace.busy`);
  }
  async function closeGrid() {
    if (await read(`!!$('infiniteGridWorkspace')?.open`)) {
      await visibleClick('#igDiscardDraft');
      await visibleClick('#igDiscardConfirm');
      await waitForUI(`!$('infiniteGridWorkspace')?.open`);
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
    for (const [width,height] of [[390,844],[320,568]]) {
      for (const input of ['wheel','touch']) {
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
            if (passed) await focusOrder(label);
          } finally {
            await closeGrid();
          }
        }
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
