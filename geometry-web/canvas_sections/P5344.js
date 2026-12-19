/* G2-4: native confirmed-host fixture; actual CDP selection, disclosure,
 * scrolling and clicks at 1400/390 px. No product-state or DOM-style edits. */
'use strict';

module.exports=async({send,eval_,click,waitForUI,makeCheck,exceptionCount,expectNativeDialog})=>{
  console.log('=== P5344. G2 骨架清單的卡片狀態與既有控制 ===');
  const check=makeCheck({prefix:'P5344 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async code=>{const value=await eval_(code);if(value?.__err)throw Error(value.__err);return value;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(value=>JSON.stringify(value)).join(',')+')');
  const wait=code=>waitForUI(code,15000);
  const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const snapshot=()=>read('(async()=>({scene:(await apiRequest("dump")).text,revision:(await apiRequest("engineering-read")).revision,undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length}))()');
  const details='#mainFaceTechnicalDetails';
  async function point(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');
    await read('document.querySelector('+JSON.stringify(selector)+').scrollIntoView({block:"nearest",inline:"nearest"});void 0');
    await frame();
    return call(function hit(selector){
      const node=document.querySelector(selector),r=node.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;
      return {x,y,visible:r.width>0&&r.height>0&&r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth,
        hit:!node.disabled&&node.contains(document.elementFromPoint(x,y)),top:document.elementFromPoint(x,y)?.id||null};
    },selector);
  }
  async function ctl(selector){
    const p=await point(selector);
    if(!p.hit)throw Error('G2_W1_CONTROL_REACHABLE '+selector+' '+JSON.stringify(p));
    await click(p.x,p.y);await frame();
  }
  async function drawer(side){
    const selector=side==='left'?'#toggleLeft':'#toggleRight';
    if(await read('document.querySelector('+JSON.stringify(selector)+').getBoundingClientRect().width>0&&!document.body.classList.contains('+JSON.stringify('drawer-'+side+'-open')+')'))await ctl(selector);
  }
  async function select(kind,id){
    await drawer('left');await ctl('.object-row[data-kind="'+kind+'"][data-id="'+id+'"]');
    // Narrow layouts keep the left list drawer over the inspector (same rule as P5121).
    if(await read('innerWidth<=900&&document.body.classList.contains("drawer-left-open")'))await ctl('#toggleLeft');
    await drawer('right');
    await wait('oc.sel?.kind==='+JSON.stringify(kind)+'&&oc.sel.id==='+id);
  }
  const isOpen=()=>read('document.querySelector('+JSON.stringify(details)+')?.open===true');
  const sizes=await read('[innerWidth,innerHeight]');
  try{
    for(const [width,height]of [[1400,900],[390,844]]){
      await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});await frame();
      await read('(async()=>{resetSceneFocus();await setView3(false);closePanels();})()');
      const warning=await read('ReferenceWorkspace.context().dirty?"目前尚未保存的變更不會自動寫入檔案。":""');
      await ctl('#fileMenuBtn');
      await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+warning+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
      await wait('!oc.busy&&!ReferenceWorkspace.busy&&connection.phase==="ready"');
      const native=await call(async function fixture(){
        const ok=async command=>{const r=await apiRequest(command);if(!r.ok||r.preview)throw Error('G2_W1_NATIVE_FIXTURE '+command+' '+JSON.stringify(r));return r;};
        await ok('line surface 8 origin 0 0 2500 u +x v +y outline 0,0 1000,0 1000,300 0,300');
        const commit=async(family,operations)=>{
          const revision=(await ok(family+'-read')).revision;
          const reply=await(await fetch('/'+family+'/preview',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({schema:family+'-transaction/1',expectedRevision:revision,operations})})).json();
          if(!reply.ok||!reply.preview?.valid)throw Error('G2_W1_NATIVE_TRANSACTION '+JSON.stringify(reply));
          await ok(family+'-confirm '+reply.preview.token);
        };
        await commit('engineering',[
          {op:'publish-material',value:{id:'g2-w1-board',version:1,name:'G2 板材',kind:'panel',width:915,length:1830,thickness:'9'}},
          {op:'put-parameter',value:{id:90,name:'G2 門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
        ]);
        await commit('panel-fill',[
          {op:'put-finish-surface',value:{id:1,name:'G2 完成面',boundaryId:8,frame:{origin:[0,0,2500],U:'+X',V:'+Y',N:'+Z'},structureSide:1,obstacles:[]}},
          {op:'put-panel-fill',value:{id:1,finishSurfaceId:1,panel:{id:'g2-w1-board',version:1},lengthAlong:'v',origin:[-815,-100],gap:0,pattern:'straight',threshold:{parameterId:90,fieldId:1}}},
          {op:'put-derived-placement',value:{id:10,fillId:1,h:30}}
        ]);
        const hex=value=>[...new TextEncoder().encode(JSON.stringify(value))].map(byte=>byte.toString(16).padStart(2,'0')).join('');
        for(const line of ['timber 1 27 30 role boundary','timber 2 27 30 role boundary',
          'place 1 on 10 at-face key-hex:'+hex([['e0',0,1]])+' +u +n',
          'place 2 on 10 at-face key-hex:'+hex([['e2',0,1]])+' +u +n',
          'spec center 105','guide 1 10 v spec:center','timber 3 30 30 role primary','place 3 on 10 at-line guide 1 between t1 t2 +v +n'])await ok('line '+line);
        if(await renderObjects()!==true)throw Error('G2_W1_NATIVE_RENDER');
        return {surfaces:(await ok('surfaces')).surfaces,timbers:(await ok('references')).timbers};
      });
      check('G2_W1_NATIVE_CONFIRMED_HOST '+width,native.surfaces.some(s=>s.id===10&&s.derived&&s.sourceBoundaryId===8)&&
        native.timbers.length===3&&native.timbers.every(t=>t.geometry?.surface===10));
      await select('boundary',8);
      check('G2_W1_SOURCE_DEFAULT_CLOSED '+width,!await isOpen());
      await ctl(details+' > summary');await ctl('[data-skeleton-member="3"]');
      check('G2_W1_LIST_PICK_PRESERVES_OPEN '+width,await isOpen()&&await read('document.querySelector("[data-skeleton-inspector]")?.dataset.skeletonInspector==="3"'));
      const before=await snapshot();
      // Formerly author-only diagnostics: retain both hit tests and exercise
      // the controls. Clicking a summary or focusing an unchanged field is read-only.
      const position='#inspectorContent details.ib-row > summary',edge='#inspectorContent .edge-list input[data-edge-len]';
      const positionHit=await point(position),positionBefore=await read('document.querySelector('+JSON.stringify(position)+').parentElement.open');
      check('G2_W1_EXISTING_POSITION_CONTROL_REACHABLE '+width,positionHit.visible&&positionHit.hit,positionHit);
      await click(positionHit.x,positionHit.y);await frame();
      check('G2_W1_EXISTING_POSITION_CONTROL_RESPONDS '+width,await read('document.querySelector('+JSON.stringify(position)+').parentElement.open')!==positionBefore);
      await ctl(position);
      const edgeHit=await point(edge);
      check('G2_W1_EXISTING_EDGE_CONTROL_REACHABLE '+width,edgeHit.visible&&edgeHit.hit,edgeHit);
      await click(edgeHit.x,edgeHit.y);await frame();
      check('G2_W1_EXISTING_EDGE_CONTROL_FOCUSES '+width,await read('document.activeElement===document.querySelector('+JSON.stringify(edge)+')'));
      await select('placement',10);
      check('G2_W1_OTHER_CARD_DEFAULT_CLOSED '+width,!await isOpen());
      await ctl(details+' > summary');
      await select('boundary',8);
      check('G2_W1_RETURN_SOURCE_REMEMBERS_OPEN '+width,await isOpen());
      await ctl(details+' > summary');
      await select('placement',10);
      check('G2_W1_CLOSING_SOURCE_KEEPS_HOST_OPEN '+width,await isOpen());
      check('G2_W1_DISCLOSURES_AND_EXISTING_CONTROLS_ZERO_WRITE '+width,JSON.stringify(await snapshot())===JSON.stringify(before));
    }
    check('G2_W1_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions);
  }finally{
    await send('Emulation.setDeviceMetricsOverride',{width:sizes.at(0),height:sizes.at(1),deviceScaleFactor:1,mobile:false});
  }
};
