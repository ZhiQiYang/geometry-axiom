/* H2/W8 real App route. Fixture setup alone uses native commands. All face,
 * recipe/source selection, preview, cancel, confirm and history use trusted
 * Chromium controls. This module is staged, not evidence of a browser run. */
'use strict';
const fixture=require('../../tests/fixtures/framing_template_batch_canvas.json');
const {isDeepStrictEqual:same}=require('node:util');
module.exports=async helpers=>{
  const {send,eval_,click,dblclick,waitForUI,makeCheck,exceptionCount}=helpers;
  const judge=makeCheck({prefix:'P2058 ',throwOnFail:true}),seen=new Set(),initialExceptions=exceptionCount();
  const read=async expression=>{const r=await eval_(expression);if(r?.__err)throw Error(r.__err);return r;};
  const wait=e=>waitForUI(e,15000),settle=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const phase=p=>`!!document.querySelector('[data-ftb-status="${p}"]')`;
  const field=n=>'[data-ft-field='+JSON.stringify(n)+']',action=n=>'[data-ftb-action='+JSON.stringify(n)+']';
  const values=rows=>rows.map(row=>JSON.stringify(row)).sort();
  async function key(name,code,vk,modifiers=0){for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});}
  async function ctl(selector){
    await wait(`!!document.querySelector(${JSON.stringify(selector)})`);
    await read(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'nearest',inline:'nearest'});void 0`);await settle();
    await wait(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e?.getBoundingClientRect();return !!r&&r.width>0&&r.height>0&&!e.disabled&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));})()`);
    const p=await read(`(()=>{const r=document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);await click(p.x,p.y);await settle();
  }
  async function choose(selector,value){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('H2_BATCH_OPTION_MISSING '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);
    await wait(`document.querySelector(${JSON.stringify(selector)})?.value===${JSON.stringify(String(value))}`);
  }
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await settle();}
  async function enterFace(bid,mode){
    if(await read(`innerWidth<=900&&document.querySelector('#toggleLeft')?.getAttribute('aria-expanded')==='false'`))await ctl('#toggleLeft');
    const selector=`.object-row[data-kind="boundary"][data-id="${bid}"]`;await ctl(selector);
    const p=await read(`(()=>{const r=document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);await dblclick(p.x,p.y);await wait(`oc.focus?.t==='face'&&oc.focus.id===${bid}`);
    if(await read(`innerWidth<=900&&document.querySelector('#workspaceToggleRight')?.getAttribute('aria-expanded')==='false'`))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl(`[data-face-settings="${bid}"]`);await ctl(`[data-panel-fill-open="${bid}"]`);await wait(`!!document.querySelector('[data-face-product-mode]:not(:disabled)')`);
    await choose('[data-face-product-mode]',mode);await wait(mode==='framing-batch'?phase('ready'):`!!document.querySelector('[data-ft-status="ready"]')`);
  }
  async function leaveBatch(){await ctl(action('close'));if(await read(`innerWidth<=900&&document.body.classList.contains('drawer-right-open')`))await ctl('#workspaceToggleRight');await ctl('#workspaceBackButton');await wait('!oc.focus');}
  async function addFace(id,recipe){await choose('[data-ftb-field="face"]',id);await choose('[data-ftb-field="recipe"]',recipe);await ctl(action('add'));await wait(`!!document.querySelector('[data-ftb-row="${id}"]')&&${phase('ready')}`);}
  async function sources(id){const pre=`[data-ftb-row="${id}"] `;await choose(pre+'[data-ftb-field="on"]',id);await choose(pre+'[data-ftb-field="panel"]','["h2-batch-board",1]');await choose(pre+'[data-ftb-field="threshold"]','90:1');await ctl(pre+'[data-ftb-field="materials"]');}
  const wire=()=>read('__p2058.records');
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND),revision:ReferenceWorkspace.getProjectState().revision,identity:await apiRequest('identity-read'),newid:await apiRequest('newid')}))()`);
  async function capture(name){return read(`(()=>{const h=ReferenceWorkspace.history;__p2058.history.set(${JSON.stringify(name)},{undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame});return ${JSON.stringify(name)};})()`);}
  const unchanged=name=>read(`(()=>{const h=ReferenceWorkspace.history,b=__p2058.history.get(${JSON.stringify(name)}),eq=(a,z)=>a.length===z.length&&a.every((e,i)=>e===z.at(i));return h.limit===b.limit&&h.frame===b.frame&&eq(h.undo,b.undo)&&eq(h.redo,b.redo);})()`);
  const single=name=>read(`(()=>{const h=ReferenceWorkspace.history,b=__p2058.history.get(${JSON.stringify(name)}),retained=b.undo.slice(Math.max(0,b.undo.length+1-h.limit));return h.limit===b.limit&&h.group===null&&h.redo.length===0&&h.undo.length===retained.length+1&&h.undo.slice(0,-1).every((e,i)=>e===retained.at(i))&&!b.undo.includes(h.undo.at(-1))&&h.undo.at(-1).kind==='core';})()`);
  async function preview(){await ctl(action('preview'));await wait(phase('confirmable'));return (await wire()).filter(r=>r.url==='/framing-template/batch-preview').at(-1);}
  console.log('=== P2058. 下角材多面整批正常工作階段 ===');
  for(const size of [{width:1400,height:1000},{width:390,height:844}]){
    const check=(name,value,detail)=>{const id=size.width+' '+name;if(seen.has(id))throw Error('H2_BATCH_DUPLICATE_ASSERTION '+id);seen.add(id);judge(id,value,detail);};
    await send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:size.width<=560});await settle();
    await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000','line surface 2 origin 8000 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000','line surface 3 origin 16000 0 2500 u +x v +y outline 0,0 3700,0 3700,2000 0,2000']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'h2-batch-board',version:1,name:'整批明選板材',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
    await read(`(()=>{if(window.__p2058)throw Error('H2_BATCH_OBSERVER_ALREADY_INSTALLED');const original=window.fetch,log=window.__p2058={original,records:[],history:new Map()};window.fetch=async(...args)=>{const request=new Request(...args),url=new URL(request.url),body=request.method==='POST'?await request.clone().json().catch(()=>null):null,watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&body?.cmd?.startsWith('framing-template-'),row={url:url.pathname,body,requestId:request.headers.get('X-Geometry-Request-Id'),session:request.headers.get('X-Geometry-Session')};if(watched)log.records.push(row);const response=await original(...args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};return true;})()`);
    try{
      await enterFace(1,'framing');
      const recipes=[];
      for(const [version,mode]of [[1,'framing'],[2,'framing-fixed']]){
        if(version===2){await choose('[data-face-product-mode]',mode);await wait(`!!document.querySelector('[data-ft-status="ready"]')`);}
        await ctl('[data-ft-action="new"]');const name='整批 '+size.width+' v'+version;await fill(field('name'),name);await ctl('[data-ft-action="save"]');
        await wait(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name===${JSON.stringify(name)})`);
        recipes.push(await read(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND).recipes.find(r=>r.name===${JSON.stringify(name)}).id`));
      }
      const beforeRead=await snapshot(),readHistory=await capture('read');
      check('NORMAL_MODE_OPTION',await read(`[...document.querySelector('[data-face-product-mode]').options].some(o=>o.value==='framing-batch')`));
      await choose('[data-face-product-mode]','framing-batch');await wait(phase('ready'));
      check('NATIVE_READ_ZERO',same(await snapshot(),beforeRead)&&await unchanged(readHistory));
      const native=(await wire()).filter(r=>r.body?.cmd==='framing-template-batch-read').at(-1)?.reply;
      check('ALL_NATIVE_CAPACITIES',native?.ok===true&&same(native.templates,['flat-ceiling/1','flat-ceiling/2'])&&await read(`(()=>{const r=${JSON.stringify(native)},e=document.querySelector('[data-ftb-capacity]');return e&&Object.entries(r.resources).every(([name,v])=>{const cells=e.querySelector('[data-ftb-resource="'+name+'"]').cells;return cells[1].textContent===String(v.used)&&cells[2].textContent===String(v.limit);});})()`));
      check('NO_AUTO_SELECTED_FACE',await read(`document.querySelector('[data-ftb-field="face"]').value===''&&document.querySelector('[data-ftb-field="recipe"]').value===''&&document.querySelectorAll('[data-ftb-row]').length===0`));
      await addFace(1,recipes[0]);await addFace(2,recipes[1]);
      check('EACH_SOURCE_EXPLICIT',await read(`[...document.querySelectorAll('[data-ftb-row]')].every(row=>['on','panel','threshold'].every(name=>row.querySelector('[data-ftb-field="'+name+'"]').value==='')&&!row.querySelector('[data-ftb-field="materials"]').checked)`));
      await sources(1);await sources(2);const before=await snapshot(),history=await capture('preview'),first=await preview(),p=first.reply.preview;
      check('EXACT_TUPLE_REQUEST',same(first.body.faces.map(f=>[f.boundaryId,f.on,f.template.id,f.template.version]),[[1,1,'flat-ceiling',1],[2,2,'flat-ceiling',2]])&&first.body.faces.every(f=>same(f.sources,{panel:{id:'h2-batch-board',version:1},threshold:{parameterId:90,fieldId:1}})));
      check('OWNED_REQUEST_RECEIPT',typeof first.requestId==='string'&&first.requestId.length>0&&typeof first.session==='string'&&first.session.length>0&&/^[a-f0-9]{64}$/.test(first.reply.ownerKey));
      check('UNIFIED_ORACLE_EVERY_FACE',p.faces.every((row,index)=>{const e=fixture.faces.at(index).expected;return same(values(row.preview.members.map(m=>[m.kind.split(':')[0],m.role,m.rect,m.length])),values(e.members))&&same(row.preview.seams,e.seams)&&same(row.preview.marks,e.marks);}),{actual:p.faces,expected:fixture.faces});
      check('NATIVE_COMPLETE_CANDIDATE',p.valid&&p.countsComplete&&p.failedFace===null&&p.faces.length===2&&p.addedMembers===p.faces.reduce((sum,row)=>sum+row.memberCount,0)&&p.faces.every(row=>row.preview.token===p.token&&row.preview.supportComplete&&row.preview.support.every(s=>s.supported)));
      const table=await read(`[...document.querySelectorAll('[data-ftb-member]')].map(row=>({key:row.dataset.ftbMember,cells:[...row.cells].map(c=>c.textContent)}))`);
      check('EVERY_MEMBER_VISIBLE',table.length===p.addedMembers&&table.every(row=>{const [i,j]=row.key.split(':').map(Number),m=p.faces.at(i).preview.members.at(j);return same(row.cells,[m.kind,m.rect.join(', '),String(m.length),m.A+' × '+m.B]);}));
      check('PREVIEW_ZERO',same(await snapshot(),before)&&await unchanged(history));await ctl(action('cancel'));await wait(phase('ready'));
      check('CANCEL_ZERO',same(await snapshot(),before)&&await unchanged(history)&&(await wire()).filter(r=>r.body?.cmd==='framing-template-batch-cancel '+p.token+' '+first.reply.ownerKey).length===1&&!(await wire()).some(r=>r.body?.cmd?.startsWith('framing-template-batch-confirm ')));
      await sources(1);await sources(2);const second=await preview(),commit=await capture('confirm');await ctl(action('confirm'));await wait(phase('committed'));const after=await snapshot(),confirms=(await wire()).filter(r=>r.body?.cmd?.startsWith('framing-template-batch-confirm '));
      check('ONE_OWNED_CONFIRM_ONE_HISTORY',confirms.length===1&&confirms[0].body.cmd==='framing-template-batch-confirm '+second.reply.preview.token+' '+second.reply.ownerKey&&typeof confirms[0].body.requestId==='string'&&confirms[0].body.session===second.session&&await single(commit));
      check('TWO_ORDINARY_CHAINS',after.world.split('\n').filter(l=>l.startsWith('panel-fill ')).length===2&&after.world.split('\n').filter(l=>l.startsWith('derived-placement ')).length===2&&same(after.recipe,before.recipe));
      await ctl(action('close'));if(await read(`innerWidth<=900&&document.body.classList.contains('drawer-right-open')`))await ctl('#workspaceToggleRight');await ctl('#faceUndoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');check('ONE_UNDO_ALL_FACES',(await snapshot()).world===before.world&&same((await snapshot()).recipe,before.recipe));await ctl('#faceRedoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');check('ONE_REDO_ALL_FACES',(await snapshot()).world===after.world&&same((await snapshot()).recipe,after.recipe));
      // Restore the two unframed source faces through real undo; the following
      // refusal must preserve this redo branch, not reuse an already-framed face.
      await ctl('#faceUndoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');
      await ctl('#workspaceBackButton');await wait('!oc.focus');await enterFace(1,'framing-batch');await addFace(1,recipes[0]);await addFace(3,recipes[1]);await sources(1);await sources(3);
      const rejectBefore=await snapshot(),rejectHistory=await capture('rejection');await ctl(action('preview'));await wait(phase('rejected'));const refused=(await wire()).filter(r=>r.url==='/framing-template/batch-preview').at(-1).reply;
      check('LATER_FACE_REJECTS_WHOLE_BATCH',refused.ok===false&&refused.preview.failedFace===1&&refused.preview.faces[1].boundaryId===3&&same(await snapshot(),rejectBefore)&&await unchanged(rejectHistory)&&await read(`document.querySelector('[data-ftb-summary="1"]').getAttribute('aria-current')==='true'&&document.querySelector('[data-ftb-action="confirm"]').disabled`));
      check('VIEWPORT_LAYOUT',await read(`(()=>{const e=document.querySelector('[data-ftb-workspace]');return innerWidth===${size.width}&&e.scrollWidth<=e.clientWidth+1&&e.getBoundingClientRect().width<=innerWidth&&[...e.querySelectorAll('input,select,button')].filter(c=>!c.disabled).every(c=>c.getBoundingClientRect().width>0);})()`));
      await ctl(action('cancel'));await leaveBatch();
      const guideLimit=await read(`(async()=>{const r=await apiRequest('framing-template-batch-read');if(!r.ok)throw Error(JSON.stringify(r));const target=r.resources.guides.limit-7,needed=target-r.resources.guides.used;if(needed<0)throw Error('H2_BATCH_GUIDE_FIXTURE_NOT_ENOUGH_ROOM');let a=await apiRequest('line spec h2_batch_capacity_fixture 100');if(!a.ok)throw Error(JSON.stringify(a));for(let i=0;i<needed;i++){a=await apiRequest('line guide '+(100+i)+' 1 u spec:h2_batch_capacity_fixture');if(!a.ok)throw Error(JSON.stringify(a));}await renderObjects();return r.resources.guides.limit;})()`);
      await enterFace(1,'framing-batch');await addFace(1,recipes[0]);await addFace(2,recipes[1]);await sources(1);await sources(2);
      const capBefore=await snapshot(),capHistory=await capture('capacity');await ctl(action('preview'));await wait(phase('rejected'));const cap=(await wire()).filter(r=>r.url==='/framing-template/batch-preview').at(-1).reply,failed=cap.preview.faces.at(1);
      check('NATIVE_FIRST_RESOURCE_OVERFLOW',cap.code==='CAPACITY'&&cap.preview.failedFace===1&&cap.preview.countsComplete===true&&failed.resource==='guides'&&failed.required===guideLimit+1&&failed.limit===guideLimit&&await read(`document.querySelector('[data-ftb-summary="1"]').textContent.includes(${JSON.stringify((guideLimit+1)+'／'+guideLimit)})&&document.querySelector('[data-ftb-summary="1"]').getAttribute('aria-current')==='true'`)&&same(await snapshot(),capBefore)&&await unchanged(capHistory));
      await ctl(action('cancel'));await leaveBatch();
    }finally{await read(`(()=>{if(window.__p2058){window.fetch=__p2058.original;delete window.__p2058;}return true;})()`);}
  }
  judge('NO_EXCEPTIONS',exceptionCount()===initialExceptions);
  console.log('H2_BATCH_BROWSER_SCOPE '+JSON.stringify({schema:'h2-batch-browser-scope/1',assertions:seen.size+1,viewports:[390,1400],oracle:fixture.oracle,unrun:['physical touch','physical IME','assistive technology']}));
};
