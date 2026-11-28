/* W7 / R03: one explicitly selected, wall-parallel, through RC beam.
 * Fixtures use native declarations. Project entry, saved recipes, source
 * selection, preview/cancel/confirm and history use trusted Chromium input.
 * The v2 seed is created by its normal Session.preview/confirm path before
 * any beam exists. No raw preview is attached to an App confirmation lease.
 */
'use strict';
const {isDeepStrictEqual:same}=require('node:util');
const POLICY='927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15';
const PANEL={id:'w7-browser-board',version:1},THRESHOLD={parameterId:90,fieldId:1};
const field=name=>'[data-ft-field='+JSON.stringify(name)+']';
const action=name=>'[data-ft-action='+JSON.stringify(name)+']';
const ordered=rows=>rows.sort((a,b)=>JSON.stringify(a).localeCompare(JSON.stringify(b)));
function members(rows,xOffset=0){
  return ordered(rows.map(m=>({kind:m.kind,role:m.role,rect:m.rect,length:m.length,A:m.A,B:m.B,
    geometry:{length:m.geometry?.length,A:m.geometry?.A,B:m.geometry?.B,dir:m.geometry?.dir,
      side:m.geometry?.side,origin:m.geometry?.origin?.map((v,i)=>v-(i===0?xOffset:0)),axes:m.geometry?.axes}})));
}
module.exports=async helpers=>{
  const {send,eval_,sleep,click,dblclick,waitForUI,makeCheck,expectNativeDialog,exceptionCount}=helpers;
  const check=makeCheck({prefix:'P2057 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async expression=>{const value=await eval_(expression);if(value?.__err)throw Error('P2057 browser: '+value.__err);return value;};
  const wait=expression=>waitForUI(expression,15000);
  const idle=()=>wait('!oc.busy&&!ReferenceWorkspace.busy&&connection.phase==="ready"&&(!window.__w7Wire||window.__w7Wire.pending===0)');
  const frames=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  async function key(name,code,vk,modifiers=0){for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});}
  async function point(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');let p;
    for(let attempt=0;attempt<8;attempt++){
      await read(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({block:'center',inline:'nearest'});void 0`);await frames();
      p=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;return {x,y,width:r.width,height:r.height,hit:e.contains(document.elementFromPoint(x,y)),disabled:e.matches(':disabled')};})()`);
      if(p.width>0&&p.height>0&&p.hit&&!p.disabled)return p;
      await sleep(50);
    }
    throw Error('P2057 unreachable '+selector+' '+JSON.stringify(p));
  }
  async function ctl(selector){const p=await point(selector);await click(p.x,p.y);await frames();}
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await frames();}
  async function choose(selector,value){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P2057 missing explicit option '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);
    await wait(`document.querySelector(${JSON.stringify(selector)})?.value===${JSON.stringify(String(value))}`);
  }
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,recipes:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND),project:ReferenceWorkspace.getProjectState()}))()`);
  let serial=0;
  async function historyPin(){const id='w7-'+(++serial);await read(`(()=>{const h=ReferenceWorkspace.history;(window.__w7History ||= new Map()).set(${JSON.stringify(id)},{undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit});})()`);return id;}
  const historyUnchanged=id=>read(`(()=>{const h=ReferenceWorkspace.history,p=window.__w7History.get(${JSON.stringify(id)}),same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b.at(i));return h.frame===p.frame&&h.limit===p.limit&&same(h.undo,p.undo)&&same(h.redo,p.redo);})()`);
  const historySingle=id=>read(`(()=>{const h=ReferenceWorkspace.history,p=window.__w7History.get(${JSON.stringify(id)}),retained=p.undo.slice(Math.max(0,p.undo.length+1-p.limit));return h.limit===p.limit&&h.group===null&&h.redo.length===0&&h.undo.length===Math.min(p.undo.length+1,p.limit)&&h.undo.length===retained.length+1&&h.undo.slice(0,-1).every((v,i)=>v===retained.at(i))&&!p.undo.includes(h.undo.at(-1));})()`);
  async function enter(bid,mode='framing-beam'){
    if(await read('innerWidth<=900&&!document.body.classList.contains("drawer-left-open")'))await ctl('#toggleLeft');
    const row='.object-row[data-kind="boundary"][data-id="'+bid+'"]';await ctl(row);const p=await point(row);await dblclick(p.x,p.y);
    await wait(`oc.focus?.t==='face'&&oc.focus.id===${bid}&&!oc.busy`);
    if(await read('innerWidth<=900&&!document.body.classList.contains("drawer-right-open")'))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="'+bid+'"]');await ctl('[data-panel-fill-open="'+bid+'"]');
    await wait('!!document.querySelector("[data-face-product-mode]:not(:disabled)")');
    check(mode==='framing-beam'?'ENTRY_BEAM_MODE_AVAILABLE':'UI_SEED_MODE_AVAILABLE',await read(`document.querySelectorAll('[data-face-product-mode] option[value="${mode}"]').length===1`));
    await choose('[data-face-product-mode]',mode);await wait(`!!document.querySelector('[data-ft-status="ready"]')`);
    check(mode==='framing-beam'?'ENTRY_UNIQUE':'UI_SEED_ENTRY_UNIQUE',await read(`document.querySelectorAll('[data-ft-workspace="${bid}"]').length===1&&document.querySelectorAll('[data-ft-action="confirm"]').length===1&&document.querySelector('[data-face-product-mode]').value===${JSON.stringify(mode)}`));
  }
  async function closeWorkspace(){await ctl(action('close'));if(await read('innerWidth<=900&&document.body.classList.contains("drawer-right-open")'))await ctl('#faceWorkspaceLayout [data-close-panel="right"]');}
  async function leave(){await closeWorkspace();await ctl('#workspaceBackButton');await wait('!oc.focus&&!oc.busy');}
  async function selectSources(fixture,beamMode=true){
    await choose(field('on'),fixture.id);await choose(field('panel'),'["w7-browser-board",1]');await choose(field('threshold'),'90:1');
    if(beamMode)await choose(field('obstacles'),fixture.beam===null?'none':'b'+fixture.beam);
    if(!await read(`document.querySelector('[data-ft-field="materials"]').checked`))await ctl(field('materials'));
  }
  async function preview(){
    await ctl(action('preview'));
    try{await wait(`!!document.querySelector('[data-ft-status="confirmable"]')`);}
    catch(error){
      console.log('R03BEAM_PREVIEW_DIAGNOSTIC '+JSON.stringify(await read(`(()=>{const s=document.querySelector('[data-ft-status]');return {status:s?.dataset.ftStatus,reason:s?.textContent,fields:[...document.querySelectorAll('[data-ft-field]')].map(e=>({field:e.dataset.ftField,value:e.type==='checkbox'?e.checked:e.value,disabled:e.matches(':disabled')})),actions:window.__w7Wire.actions.slice(-8),wire:window.__w7Wire.rows.slice(-3)};})()`)));throw error;
    }
    await idle();return read('window.__w7Wire.rows.filter(r=>r.url==="/framing-template/preview").at(-1)');
  }
  async function newSurface(ordinal,bottom=null){
    return read(`(async()=>{const before=(await apiRequest('dump')).text,free=await apiRequest('newid 1');if(!free.ok||!Array.isArray(free.surfaces)||free.surfaces.length!==1)throw Error('newid surfaces contract');const id=free.surfaces[0],x=${ordinal}*10000;if(before.split('\\n').some(line=>new RegExp('^(boundary|placement|derived-placement) '+id+' ').test(line)))throw Error('surface id occupied');let result=await apiRequest('line surface '+id+' origin '+x+' 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301');if(!result.ok)throw Error(JSON.stringify(result));const bottom=${JSON.stringify(bottom)},beam=bottom===null?null:free.beam;if(beam!==null){result=await apiRequest('line beam '+beam+' along x from '+x+' to '+(x+3740)+' at 1650 width 100 depth '+(2800-bottom)+' top 2800');if(!result.ok)throw Error(JSON.stringify(result));}await renderObjects();return {id,x,beam,bottom,before,after:(await apiRequest('dump')).text};})()`);
  }
  async function saveRecipe(name,version){
    await ctl(action('new'));await fill(field('name'),name);await choose(field('corner'),'min-min');await choose(field('lengthAlong'),'v');
    const before=await snapshot(),pin=await historyPin();await ctl(action('save'));
    await wait(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name===${JSON.stringify(name)}&&r.template.version===${version})`);
    check(name+' SAVE_INTENT_ONLY',(await snapshot()).world===before.world&&await historySingle(pin));
  }
  async function assertTable(label,p){
    const table=await read(`[...document.querySelectorAll('[data-ft-member-row]')].map(row=>[...row.cells].map(c=>c.textContent))`);
    check(label+' TABLE_NATIVE_VALUES',table.length===p.members.length&&table.every((row,i)=>row.at(1)===p.members.at(i).rect.join(', ')&&row.at(2)===String(p.members.at(i).length)&&row.at(3)===p.members.at(i).A+' × '+p.members.at(i).B));
    check(label+' LAYOUT',await read(`(()=>{const e=document.querySelector('[data-ft-workspace]');return e.scrollWidth<=e.clientWidth+1&&e.getBoundingClientRect().width<=innerWidth&&[...e.querySelectorAll('input,select,button')].filter(c=>!c.disabled).every(c=>c.getBoundingClientRect().width>0);})()`));
  }
  async function assertSession(label,receipt,pin){
    const wire=await read('({rows:window.__w7Wire.rows,session:connection.session,actions:window.__w7Wire.actions})');
    const confirms=wire.rows.filter(row=>row.body?.cmd?.startsWith('framing-template-confirm '+receipt.reply.preview.token+' '));
    check(label+' SESSION_CONFIRM',typeof receipt.requestId==='string'&&receipt.requestId.length>0&&receipt.session===wire.session&&confirms.length===1&&confirms.at(0).body.cmd==='framing-template-confirm '+receipt.reply.preview.token+' '+receipt.reply.ownerKey&&typeof confirms.at(0).body.requestId==='string'&&confirms.at(0).body.session===receipt.session&&confirms.at(0).reply.ok===true&&await historySingle(pin));
  }
  console.log('=== P2057. R03 單直樑：兩層、明選來源、兩寬 UI 與原生交易 ===');
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});await frames();await key('Escape','Escape',27);
  const oldProject=await read('ReferenceWorkspace.getProjectState().id'),dirty=await read('ReferenceWorkspace.getProjectState().dirty');
  await ctl('#fileMenuBtn');await expectNativeDialog(()=>ctl('#btnNewProject'),{accept:true,message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+(dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？'});
  await wait(`!oc.focus&&!oc.busy&&!ReferenceWorkspace.busy&&ReferenceWorkspace.getProjectState().id!==${JSON.stringify(oldProject)}&&ReferenceWorkspace.context().provenance.kind==='new'`);
  if(await read(`document.querySelector('#btnCanvasView').getAttribute('aria-pressed')!=='true'`))await ctl('#btnCanvasView');await idle();
  await read(`(async()=>{const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'w7-browser-board',version:1,name:'W7 明選測試板',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'W7 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
  await read(`(()=>{const original=window.fetch,p=window.__w7Wire={original,rows:[],pending:0,actions:[]};p.onClick=e=>{const b=e.target.closest?.('[data-ft-action]');if(b)p.actions.push({action:b.dataset.ftAction,trusted:e.isTrusted});};document.addEventListener('click',p.onClick,true);window.fetch=async(...args)=>{const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null,watch=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&body?.cmd?.startsWith('framing-template-');if(!watch)return original(...args);const row={url:url.pathname,body,requestId:req.headers.get('X-Geometry-Request-Id'),session:req.headers.get('X-Geometry-Session')};p.rows.push(row);p.pending++;try{const response=await original(...args);row.reply=await response.clone().json();return response;}finally{p.pending--;}};})()`);
  let ordinal=0,retained=null;
  try{
    const seed=await newSurface(ordinal++);await enter(seed.id,'framing-fixed');await saveRecipe('W7 既有 v2 種子',2);await selectSources(seed,false);
    const seedBefore=await snapshot(),seedPin=await historyPin(),seedReceipt=await preview(),baseline=seedReceipt.reply.preview;
    check('UI_SEED_V2_BASELINE',baseline.template.version===2&&baseline.members.length===53&&same(baseline.sources,{panel:PANEL,threshold:THRESHOLD})&&same(baseline.marks,[363,730,1097,1464,2198,2565,2932,3117]));
    check('UI_SEED_PREVIEW_ZERO',same(await snapshot(),seedBefore)&&await historyUnchanged(seedPin));
    await ctl(action('confirm'));await wait(`!!document.querySelector('[data-ft-status="committed"]')&&!window.FramingWorkspace.pending`);await idle();await assertSession('UI_SEED',seedReceipt,seedPin);
    await read(`(async()=>{window.__w7SeedLines=(await apiRequest('dump')).text.trim().split('\\n');})()`);await leave();
    for(const width of [1400,390]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});await frames();
      for(const item of [{name:'none',bottom:null},{name:'touch',bottom:2539},{name:'split',bottom:2400}]){
        const label=width+' '+item.name,f=await newSurface(ordinal++,item.bottom);check(label+' SOURCE_PRESERVED',f.before.trim().split('\n').every(line=>f.after.split('\n').includes(line)));
        await enter(f.id);check(label+' SOURCES_EXPLICIT',await read(`['on','panel','threshold','obstacles'].every(k=>document.querySelector('[data-ft-field="'+k+'"]').value==='')&&!document.querySelector('[data-ft-field="materials"]').checked`));
        await saveRecipe('W7 '+label,7);await selectSources(f);const before=await snapshot(),pin=await historyPin(),receipt=await preview(),p=receipt.reply.preview;
        const wantedSources={panel:PANEL,threshold:THRESHOLD,obstacles:f.beam===null?[]:['b'+f.beam]};
        check(label+' POLICY_AND_SOURCES',p.template.version===7&&p.template.policyFingerprint===POLICY&&same(receipt.body.sources,wantedSources)&&same(p.sources,wantedSources));
        if(f.beam===null)check(label+' NO_IMPLICIT_WORLD_BEAM',p.beam===null);
        else{
          const split=item.name==='split',components=split?[[0,0,3740,1600],[0,1700,3740,3301]]:[[0,0,3740,3301]];
          check(label+' NATIVE_BEAM_LAYERS',p.beam.ref==='b'+f.beam&&p.beam.mode===(split?'split':'clear')&&p.beam.panelIntersects===split&&p.beam.timberIntersects===split&&same(p.beam.projectedRect,[0,1600,3740,1700])&&same(p.beam.components,components));
          check(label+' UI_NATIVE_BEAM',await read(`(()=>{const e=document.querySelector('[data-ft-beam]'),s=document.querySelector('[data-ft-beam-result]');return e?.getAttribute('data-ft-beam')===${JSON.stringify('b'+f.beam)}&&e?.getAttribute('data-ft-beam-mode')===${JSON.stringify(split?'split':'clear')}&&e?.getAttribute('x')==='0'&&e?.getAttribute('y')==='1600'&&e?.getAttribute('width')==='3740'&&e?.getAttribute('height')==='100'&&s?.textContent.includes(${JSON.stringify('b'+f.beam)});})()`));
        }
        if(item.name!=='split')check(label+' EXACT_V2_EVERY_MEMBER',same(members(p.members,f.x),members(baseline.members))&&same(p.seams,baseline.seams)&&same(p.marks,baseline.marks),{actual:members(p.members,f.x),expected:members(baseline.members),seams:p.seams,marks:p.marks});
        else{
          check(label+' BOTH_REGIONS_AND_NO_RC_OVERLAP',p.members.some(m=>m.rect.at(3)<=1600)&&p.members.some(m=>m.rect.at(1)>=1700)&&p.members.every(m=>m.rect.at(3)<=1600||m.rect.at(1)>=1700));
          check(label+' GLOBAL_GRID_RETAINED',same(p.seams,baseline.seams)&&same(p.marks,baseline.marks),{actual:{seams:p.seams,marks:p.marks},expected:{seams:baseline.seams,marks:baseline.marks}});
          check(label+' PRIMARY_EACH_FULL_SPAN',p.members.filter(m=>m.role==='primary').every(m=>m.rect.at(1)===27&&m.rect.at(3)===1573||m.rect.at(1)===1727&&m.rect.at(3)===3274));
        }
        await assertTable(label,p);check(label+' PREVIEW_ZERO',same(await snapshot(),before)&&await historyUnchanged(pin));
        await ctl(action('cancel'));await wait(`!!document.querySelector('[data-ft-status="ready"]')`);await idle();check(label+' CANCEL_ZERO',same(await snapshot(),before)&&await historyUnchanged(pin));
        await selectSources(f);const second=await preview(),commitPin=await historyPin();check(label+' SAME_CANDIDATE',second.reply.preview.token!==p.token&&same(second.reply.preview.members,p.members)&&second.reply.preview.definitionFingerprint===p.definitionFingerprint);
        await ctl(action('confirm'));await wait(`!!document.querySelector('[data-ft-status="committed"]')&&!window.FramingWorkspace.pending`);await idle();const committed=await snapshot();await assertSession(label,second,commitPin);
        const native=await read('apiRequest("engineering-read")'),live=await read('apiRequest("panel-fill-read")');
        check(label+' FORMAL_DEFINITIONS',native.definition_sha256===second.reply.preview.definitionFingerprint&&['finish-surface ','panel-fill ','derived-placement ','from-fill'].every(s=>committed.world.includes(s))&&same(committed.recipes,before.recipes)&&live.ok===true);
        await closeWorkspace();await ctl('#faceUndoButton');await idle();await wait(`(async()=>(await apiRequest('dump')).text===${JSON.stringify(before.world)})()`);check(label+' UNDO_EXACT',(await snapshot()).world===before.world);
        await ctl('#faceRedoButton');await idle();await wait(`(async()=>(await apiRequest('dump')).text===${JSON.stringify(committed.world)})()`);check(label+' REDO_EXACT',(await snapshot()).world===committed.world&&same((await snapshot()).recipes,committed.recipes));
        check(label+' SEED_UNCHANGED',await read(`(async()=>{const now=(await apiRequest('dump')).text.split('\\n');return window.__w7SeedLines.every(line=>now.filter(x=>x===line).length===1);})()`));
        // Leave one actual v7 result for the independent formal-archive runner.
        // Other candidates are removed by their verified single Undo, preserving
        // the v2 seed and avoiding artificial capacity from cumulative fixtures.
        if(width!==390||item.name!=='split'){
          await ctl('#faceUndoButton');await idle();await wait(`(async()=>(await apiRequest('dump')).text===${JSON.stringify(before.world)})()`);check(label+' CLEANUP_UNDO_EXACT',(await snapshot()).world===before.world&&same((await snapshot()).recipes,before.recipes));
        }else retained={boundaryId:f.id,beamId:f.beam,preview:p,world:committed.world,recipes:committed.recipes};
        await ctl('#workspaceBackButton');await wait('!oc.focus&&!oc.busy');
      }
      const f=await newSurface(ordinal++,2538);await enter(f.id);await saveRecipe('W7 '+width+' 木層單獨侵入',7);await selectSources(f);const before=await snapshot(),pin=await historyPin();
      await ctl(action('preview'));await wait(`!!document.querySelector('[data-ft-status="rejected"]')`);await idle();
      const rejection=await read(`({text:document.querySelector('[data-ft-status]').textContent,disabled:document.querySelector('[data-ft-action="confirm"]').disabled,reply:window.__w7Wire.rows.filter(r=>r.url==='/framing-template/preview').at(-1)?.reply})`);
      check(width+' WOOD_ONLY_REJECT_ZERO',rejection.disabled===true&&rejection.text.includes('BEAM_LAYER_MISMATCH')&&rejection.text.includes('2538')&&rejection.reply?.ok===false&&same(await snapshot(),before)&&await historyUnchanged(pin),rejection);
      await ctl(action('cancel'));await leave();
    }
    check('TRUSTED_MUTATION_CONTROLS',await read(`window.__w7Wire.actions.length>0&&window.__w7Wire.actions.every(e=>e.trusted)`));
    check('NO_BROWSER_EXCEPTION',exceptionCount()===initialExceptions);
    const final=await snapshot();
    console.log('R03BEAM_BROWSER_SCOPE '+JSON.stringify({schema:'r03-beam-browser-scope/1',widths:[1400,390],height:2500,beamCases:['none','touch2539','split2400','woodOnly2538'],seed:'v2 through normal App session',archive:'separate tests/diagnostics/r03_beam_canvas_extension.cjs',unrun:['physical touch','Windows','automatic beam bottom and side generation']}));
    return {retained,final};
  }finally{
    await read(`(()=>{if(window.__w7Wire){document.removeEventListener('click',window.__w7Wire.onClick,true);window.fetch=window.__w7Wire.original;delete window.__w7Wire;}delete window.__w7SeedLines;delete window.__w7History;})()`);
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
