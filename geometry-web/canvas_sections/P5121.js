/* W1 stage-one canvas contract. Fixture setup uses native commands; framing,
 * SVG selection, inspection, history and list controls use trusted CDP input. */
'use strict';

function deniedSkeletonRead(){
  const original=window.fetch;
  let refused=0;
  window.fetch=function(...args){
    const resource=args[0],url=new URL(typeof resource==='string'?resource:resource.url,location.href);
    if(url.pathname==='/api'&&typeof args[1]?.body==='string'&&JSON.parse(args[1].body).cmd==='references'){
      refused++;
      return Promise.resolve(new Response(JSON.stringify({ok:false,error:'W1_TEST_REFERENCE_UNAVAILABLE'}),{headers:{'Content-Type':'application/json'}}));
    }
    return original.apply(this,args);
  };
  window.__w1ReadProbe={original,count:()=>refused};
}

module.exports=async ({send,eval_,click,dblclick,waitForUI,makeCheck,exceptionCount,expectNativeDialog})=>{
  console.log('=== P5121. W1 ordinary canvas confirmed framing ===');
  const check=makeCheck({prefix:'P5121 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error(value.__err);return value;};
  const call=(fn,...params)=>read('('+fn.toString()+')('+params.map(value=>JSON.stringify(value)).join(',')+')');
  const wait=expression=>waitForUI(expression,15000);
  // Preserve the same bounded wait, but let the owning named assertion report
  // an unmet UI condition. Transport/evaluation failures remain hard errors.
  const observed=async expression=>{
    try{await wait(expression);return {ready:true};}
    catch(error){if(!String(error.message).startsWith('UI condition timed out at '))throw error;return {ready:false,error:error.message};}
  };
  const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']',action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  const idle=()=>wait('!oc.busy&&!ReferenceWorkspace.busy&&connection.phase==="ready"');
  const dump=()=>read("(async()=>{const r=await apiRequest('dump');return {scene:r.text,undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length};})()");
  async function point(selector){
    return read('(()=>{const node=document.querySelector('+JSON.stringify(selector)+');if(!node)return null;node.scrollIntoView({block:"nearest",inline:"nearest"});const r=node.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;const hit=document.elementFromPoint(x,y);return {x,y,hit:r.width>0&&r.height>0&&!node.disabled&&node.contains(hit),width:r.width,height:r.height,top:hit?.id||hit?.tagName};})()');
  }
  async function ctl(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');
    await frame();
    const p=await point(selector);
    if(!p?.hit)throw Error('W1_P5121_CONTROL_REACHABLE '+selector+' '+JSON.stringify(p));
    await click(p.x,p.y);await frame();
  }
  async function key(name,code,vk,modifiers=0){
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  }
  async function choose(selector,value){
    const expected=String(value),index=await read('[...document.querySelector('+JSON.stringify(selector)+').options].findIndex(o=>o.value==='+JSON.stringify(expected)+')');
    if(index<0)throw Error('W1_P5121_REQUIRED_OPTION '+selector+' '+expected);
    await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);
    await wait('document.querySelector('+JSON.stringify(selector)+').value==='+JSON.stringify(expected));
  }
  const setWidth=(width,height)=>send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});
  async function openDrawer(selector,side){
    const shouldOpen=await read('document.getElementById('+JSON.stringify(selector.slice(1))+')?.getBoundingClientRect().width>0&&!document.body.classList.contains("drawer-'+side+'-open")');
    if(shouldOpen)await ctl(selector);
  }

  const sizes=await read('[innerWidth,innerHeight]');
  try{
    for(const [width,height] of [[1400,900],[390,844]]){
      await setWidth(width,height);await frame();
      await read('(async()=>{ resetSceneFocus(); await setView3(false);closePanels(); })()');
      const warning=await read("ReferenceWorkspace.context().dirty?'目前尚未保存的變更不會自動寫入檔案。':''");
      await ctl('#fileMenuBtn');
      await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+warning+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
      await idle();
      await read('('+async function fixture(){
        const r=await apiRequest('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301');
        if(!r.ok||r.preview)throw Error('W1_P5121_NATIVE_SOURCE '+JSON.stringify(r));
        const revision=(await apiRequest('engineering-read')).revision;
        const draft=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
          {op:'publish-material',value:{id:'w1-board',version:1,name:'W1 板材',kind:'panel',width:915,length:1830,thickness:'6'}},
          {op:'put-parameter',value:{id:91,name:'W1 X',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
        ]})})).json();
        if(!draft.ok||!draft.preview.valid)throw Error('W1_P5121_ENGINEERING_PREVIEW '+JSON.stringify(draft));
        const confirm=await apiRequest('engineering-confirm '+draft.preview.token);
        if(!confirm.ok||!await renderObjects())throw Error('W1_P5121_FIXTURE_COMMIT '+JSON.stringify(confirm));
      }.toString()+')()');
      await openDrawer('#toggleLeft','left');
      const face=await point('.object-row[data-kind="boundary"][data-id="1"]');
      if(!face?.hit)throw Error('W1_P5121_FACE_ROW '+JSON.stringify(face));
      await dblclick(face.x,face.y);
      await wait('oc.focus?.id===1&&oc.focus.t==="face"&&!document.getElementById("objectWorkspace").hidden');
      await openDrawer('#workspaceToggleRight','right');
      await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
      await wait('!!document.querySelector("[data-face-product-mode]:not(:disabled)")');
      await choose('[data-face-product-mode]','framing-fixed');
      await wait('!!document.querySelector("[data-ft-status=ready]")');
      await ctl(action('new'));await ctl(field('name'));await send('Input.insertText',{text:'W1 來源骨架'});
      await choose(field('corner'),'min-min');await choose(field('lengthAlong'),'v');await ctl(action('save'));
      await wait("ReferenceWorkspace.readFeatureAttachment('framing-template-recipes')?.recipes.length===1");
      await choose(field('on'),'1');await choose(field('panel'),'["w1-board",1]');
      await choose(field('threshold'),'91:1');await ctl(field('materials'));
      await ctl(action('preview'));await wait('!!document.querySelector("[data-ft-status=confirmable]")');
      await ctl(action('confirm'));await wait('!!document.querySelector("[data-ft-status=committed]")');await idle();
      await ctl(action('close'));await ctl('#workspaceBackButton');await wait('!oc.focus');await idle();

      const expected=await read('('+async function native(){
        const [s,r]=await Promise.all([apiRequest('surfaces'),apiRequest('references')]);
        const host=s.surfaces.find(row=>row.derived&&row.sourceBoundaryId===1);
        return {host,rows:r.timbers.filter(t=>t.geometry?.surface===host?.id).map(t=>({id:t.id,...t.geometry}))};
      }.toString()+')()');
      check('W1_NATIVE_EXACT_MEMBERS '+width,!!expected.host&&expected.rows.length===53,{native:expected.rows.length});
      // A full shard may leave the new project's cards several screenfuls away.
      // Use the ordinary list and inspector navigation before refining the hit
      // position. Locate also recovers a card from the compact-zoom range.
      await openDrawer('#toggleLeft','left');
      await ctl('.object-row[data-kind="boundary"][data-id="1"]');
      await openDrawer('#toggleRight','right');
      await ctl('#inspLocate');
      if(await read('innerWidth<=900&&document.body.classList.contains("drawer-left-open")'))await ctl('#toggleLeft');
      if(await read('innerWidth<=680&&document.body.classList.contains("drawer-right-open")'))await ctl('#toggleRight');
      const card='.ocard[data-kind="boundary"][data-id="1"]',hitSelector=card+' [data-skeleton-timber]';
      const exact=await read('[...document.querySelectorAll('+JSON.stringify(hitSelector)+')].map(node=>Number(node.dataset.skeletonTimber)).sort((a,b)=>a-b)');
      const ids=expected.rows.map(row=>row.id).sort((a,b)=>a-b);
      check('W1_SOURCE_CARD_DRAWS_ALL '+width,JSON.stringify(exact)===JSON.stringify(ids),{drawn:exact,native:ids});
      // Use the same interaction as the shipping canvas. Fitting includes every
      // card, so it can leave this particular wire drawing outside the hit area.
      for(let i=0;i<10;i++){
        const move=await call(function panToCard(selector){
          const viewport=document.querySelector('#ocv'),node=document.querySelector(selector);
          const view=viewport.getBoundingClientRect(),card=node?.getBoundingClientRect();
          if(!card)return null;
          const top=Math.max(view.top,0),bottom=Math.min(view.bottom,innerHeight);
          const minX=Math.max(view.left,0),maxX=Math.min(view.right,innerWidth);
          const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
          const dx=clamp((minX+maxX)/2-(card.left+card.width/2),-view.width*.35,view.width*.35);
          const dy=clamp(top+(bottom-top)*(innerWidth<=900?.32:.5)-(card.top+card.height/2),-(bottom-top)*.25,(bottom-top)*.25);
          if(Math.abs(dx)<2&&Math.abs(dy)<2)return {centered:true};
          for(const fy of [.5,.35,.65,.2,.8])for(const fx of [.5,.3,.7,.15,.85]){
            const x=minX+(maxX-minX)*fx,y=top+(bottom-top)*fy;
            const x2=clamp(x+dx,minX+2,maxX-2),y2=clamp(y+dy,top+2,bottom-2);
            if(viewport.contains(document.elementFromPoint(x,y))&&viewport.contains(document.elementFromPoint(x2,y2)))return {x,y,x2,y2};
          }
          return {blocked:true,bounds:[card.left,card.top,card.width,card.height]};
        },card);
        if(move?.centered)break;
        if(!move||move.blocked)throw Error('W1_P5121_CANVAS_PAN_HIT '+JSON.stringify(move));
        await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:move.x,y:move.y,button:'none',buttons:0});
        await send('Input.dispatchMouseEvent',{type:'mousePressed',x:move.x,y:move.y,button:'middle',buttons:4,clickCount:1});
        try{await send('Input.dispatchMouseEvent',{type:'mouseMoved',x:move.x2,y:move.y2,button:'middle',buttons:4});}
        finally{await send('Input.dispatchMouseEvent',{type:'mouseReleased',x:move.x2,y:move.y2,button:'middle',buttons:0,clickCount:1});}
        await frame();
      }
      const inView=await call(function cardInView(selector){
        const card=document.querySelector(selector).getBoundingClientRect();
        const view=document.querySelector('#ocv').getBoundingClientRect();
        const x=card.left+card.width/2,y=card.top+card.height/2;
        return {x,y,visible:x>=Math.max(0,view.left)&&x<Math.min(innerWidth,view.right)
          &&y>=Math.max(0,view.top)&&y<Math.min(innerHeight,view.bottom)};
      },card);
      check('W1_SOURCE_CARD_IN_VISIBLE_CANVAS '+width,inView.visible,inView);
      const hit = await call(function hitPoint(selector){
        const samples=[];
        const compact=(el)=>el&&[el.tagName,el.id,el.getAttribute('class'),el.closest('.ocard')?.dataset.kind,el.closest('.ocard')?.dataset.id];
        const metrics=node=>{const r=node.getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round);};
        for(const node of document.querySelectorAll(selector)){
          const r=node.getBoundingClientRect();
          for(const f of [.5,.42,.58,.35,.65,.28,.72]){
            const x=r.left+r.width*(r.width>=r.height?f:.5),y=r.top+r.height*(r.height>r.width?f:.5);
            if (x<0||x>=innerWidth||y<0||y>=innerHeight) continue;
            const target=document.elementFromPoint(x,y);
            if(target===node)return {point:{x,y,id:Number(node.dataset.skeletonTimber)}};
            if(f===.5&&samples.length<12)samples.push({id:node.dataset.skeletonTimber,rect:metrics(node),targets:document.elementsFromPoint(x,y).slice(0,7).map(compact)});
          }
        }
        return {point:null,canvas:metrics(document.querySelector('#ocv')),cards:[...document.querySelectorAll('.ocard')].map(el=>[compact(el),metrics(el)]),samples};
      },hitSelector);
      const spot=hit.point;
      check('W1_TRUSTED_PAINT_HIT_POINT '+width,!!spot,hit);
      await click(spot.x,spot.y);
      await openDrawer('#toggleRight','right');
      const inspector='#inspectorContent [data-skeleton-inspector]';
      const picked=await observed('!!document.querySelector('+JSON.stringify(inspector)+')');
      const readInspector=()=>call(function inspect(selector){
        const box=document.querySelector(selector),length=box?.querySelector('[data-skeleton-length]');
        const r=length?.getBoundingClientRect();
        return {id:Number(box?.dataset.skeletonInspector),mm:Number(length?.dataset.skeletonLength),text:length?.textContent,
          source:box?.querySelector('[data-skeleton-source]')?.dataset.skeletonSource,
          readonly:!!box&&!box.querySelector('input,select,textarea,[contenteditable=true]'),
          noBatch:!!box&&!/生成批次|配方版本/.test(box.textContent),
          visible:!!r&&r.width>0&&r.height>0&&length.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))};
      },inspector);
      const got=await readInspector(),want=expected.rows.find(row=>row.id===spot.id),host=expected.host;
      check('W1_PICK_EXACT_LENGTH_FORMAL_SOURCE_READONLY '+width,picked.ready&&got.id===want.id&&got.mm===want.length&&got.text===want.length+' mm'&&got.visible&&got.noBatch&&got.readonly&&
        got.source==='timber:'+want.id+'>placement:'+host.id+'>panel-fill:'+host.fillId+'>finish-surface:'+host.finishId+'>boundary:1',{got,want,picked});
      const before=await dump();await key('Delete','Delete',46);
      const afterDelete=await observed('!oc.busy&&!ReferenceWorkspace.busy&&connection.phase==="ready"');
      check('W1_DELETE_CANNOT_WRITE '+width,afterDelete.ready&&JSON.stringify(await dump())===JSON.stringify(before),afterDelete);
      const d='#mainFaceTechnicalDetails',list=d+' [data-skeleton-list]';
      check('W1_LIST_IN_EXISTING_DETAILS '+width,await read('!!document.querySelector('+JSON.stringify(list)+')'));
      if(!await read('document.querySelector('+JSON.stringify(d)+').open'))await ctl(d+' > summary');
      const second=expected.rows.find(row=>row.id!==spot.id);
      await ctl(list+' [data-skeleton-member="'+second.id+'"]');
      check('W1_LIST_STAYS_EXPANDED_AFTER_PICK '+width,await read('document.querySelector('+JSON.stringify(d)+').open')&&(await readInspector()).id===second.id);
      await call(deniedSkeletonRead);
      try{
        const ok=await read('renderObjects()');
        const denied=await read('({count:window.__w1ReadProbe.count(),card:!!document.querySelector('+JSON.stringify(card)+'),geometry:document.querySelectorAll('+JSON.stringify(hitSelector)+').length})');
        check('W1_REFERENCE_READ_FAILURE_OMITS_PROJECTION_ONLY '+width,ok&&denied.count===1&&denied.card&&denied.geometry===0,{denied});
      }finally{
        await read('window.fetch=window.__w1ReadProbe.original;delete window.__w1ReadProbe;void 0');
      }
      check('W1_READ_FAILURE_HAS_NO_WORLD_WRITE '+width,JSON.stringify(await dump())===JSON.stringify(before));
      await read('renderObjects()');await idle();
      check('W1_REAL_READ_RESTORES_NATIVE_MEMBERS '+width,await read('document.querySelectorAll('+JSON.stringify(hitSelector)+').length')===53);
    }
    check('W1_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions);
  }finally{
    await setWidth(sizes[0],sizes[1]);
  }
};

