/* H4 reload acceptance for the isolated cloud canvas runner.
 * Not executed in Chromium in this sandbox. Tested preview/cancel use trusted
 * controls; Page.reload destroys the actual page without sending cancel.
 */
'use strict';

module.exports = async helpers => {
  const {send, eval_, sleep, click, dblclick, waitForUI, makeCheck, exceptionCount, expectNativeDialog} = helpers;
  console.log('=== P5354. Z3 R03 退役候選釋放與重新進場取消 ===');
  const check=makeCheck({prefix:'P5354 ',throwOnFail:true});
  const initialExceptions=exceptionCount();
  const read=async expression=>{
    const value=await eval_(expression);
    if(value?.__err)throw Error('P5354 browser evaluation: '+value.__err);
    return value;
  };
  const wait=expression=>waitForUI(expression,15000);
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']';
  const action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  const phase=name=>`!!document.querySelector('[data-ft-status="${name}"]')`;
  async function key(name,code,vk,modifiers=0){
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  }
  // A control that has just been rendered can still be moving under a panel
  // or tab bar that is settling. Sample the same hit test a bounded number of
  // times (as P5353 does) and only then send the trusted click.
  async function ctl(selector){
    await wait(`!!document.querySelector(${JSON.stringify(selector)})`);
    let point=null;
    for(let attempt=0;attempt<16&&!point;attempt++){
      if(attempt)await sleep(70);
      point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)return null;e.scrollIntoView({block:'center'});if(e.disabled||e.closest('fieldset[disabled]'))return null;const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);return r.width>0&&r.height>0&&h&&(h===e||e.contains(h))?{x,y}:null;})()`);
    }
    if(!point)throw Error('P5354 control absent, disabled or obscured: '+selector);
    await click(point.x,point.y);await sleep(80);
  }
  // Page.reload returns before the old document is gone, and the new one
  // defines ReferenceWorkspace many scripts before app.js declares connection.
  // Mark the old document, wait for a different complete one, then wait for
  // the app (typeof-guarded) inside the original 150 ms + 15 s budget.
  async function reload(){
    await read('window.__h4ReloadOldDocument=true;void 0');
    await send('Page.reload',{ignoreCache:true});
    const deadline=Date.now()+15150;let fresh=false;
    while(!fresh&&Date.now()<deadline){
      try{fresh=await read(`window.__h4ReloadOldDocument!==true&&document.readyState==='complete'`);}
      catch(error){if(!/Execution context was destroyed|Cannot find context|Inspected target navigated/.test(error.message))throw error;}
      if(!fresh)await sleep(50);
    }
    if(!fresh)throw Error('P5354 reload did not reach a new complete document');
    await waitForUI("typeof ReferenceWorkspace!=='undefined'&&typeof connection!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&ReferenceWorkspace.getProjectInfo().recovery.state!=='pending'",Math.max(1,deadline-Date.now()));
  }
  // The module may follow others in the same page. An earlier module can end
  // with this tab's recovery identity in page memory differing from the
  // restored sessionStorage (P4549 clears the origin; slot isolation then puts
  // the earlier storage back under the live page), or with recovery disarmed
  // after a mismatch. A reload makes the document agree with tab storage, and
  // the File menu's new project is the App's own way to arm recovery again.
  async function freshProject(){
    await reload();
    await read('resetSceneFocus();void 0');
    const dirty=await read('ReferenceWorkspace.context().dirty');
    await ctl('#fileMenuBtn');
    await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+
      (dirty?'目前尚未保存的變更不會自動寫入檔案。':'')+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await wait('!oc.busy&&!ReferenceWorkspace.busy');
  }
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:value});await sleep(80);}
  async function choose(selector,value){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P5354 missing option '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);await sleep(80);
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))throw Error('P5354 trusted select failed: '+selector);
  }
  async function enter(){
    const selector='.object-row[data-kind="boundary"][data-id="1"]';
    await ctl(selector);
    const point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
    await dblclick(point.x,point.y);await wait("oc.focus?.t==='face'&&oc.focus.id===1");
    if(await read("innerWidth<=900&&document.querySelector('#workspaceToggleRight')?.getAttribute('aria-expanded')==='false'"))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
    await wait("!!document.querySelector('[data-face-product-mode]:not(:disabled)')");
    await choose('[data-face-product-mode]','framing');await wait(phase('ready'));
  }
  async function sources(){
    await choose(field('on'),'1');await choose(field('panel'),'["z3-canvas-board",1]');
    await choose(field('threshold'),'90:1');await ctl(field('materials'));
  }
  const wire=()=>read('window.__h4ReloadWire.records');
  async function preview(){
    await sources();await ctl(action('preview'));await wait(phase('confirmable'));
    const row=(await wire()).filter(r=>r.url==='/framing-template/preview').at(-1);
    if(!row?.reply?.ok||!row.reply.preview?.valid)throw Error('P5354 missing real preview reply');
    return row.reply;
  }
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,identity:await apiRequest('identity-read'),allocator:await apiRequest('newid'),engineering:await apiRequest('engineering-read'),recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND),project:ReferenceWorkspace.getProjectState()}))()`);
  const pinHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__h4ReloadHistory={undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame,group:h.group};return true;})()`);
  const unchangedHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__h4ReloadHistory,same=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z.at(i));return h.limit===b.limit&&h.frame===b.frame&&h.group===b.group&&same(h.undo,b.undo)&&same(h.redo,b.redo);})()`);
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const exactCancels=(rows,candidate)=>rows.filter(r=>r.body?.cmd==='framing-template-cancel '+candidate.preview.token+' '+candidate.ownerKey);
  const originalSize=await read('({width:innerWidth,height:innerHeight})');
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:1000,deviceScaleFactor:1,mobile:false});
  await freshProject();
  // Native calls only seed this isolated test fixture. All tested preview and
  // cancel requests below are sent by the production App after trusted input.
  await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 3320,3120 5000,3120 5000,7000 3320,7000']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'z3-canvas-board',version:1,name:'Z3 取消用板材',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'Z3 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
  await read(`(()=>{const original=window.fetch;window.__h4ReloadWire={original,records:[]};window.fetch=async(...args)=>{const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null,watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&(body?.cmd?.startsWith('framing-template-')||body?.receipt),row={url:url.pathname,body};if(watched)window.__h4ReloadWire.records.push(row);const response=await original(...args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};})()`);
  try{
    await enter();await fill(field('name'),'H4 頁面重載');await ctl(action('save'));
    await wait("ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name==='H4 頁面重載')");
    await read('(async()=>{await ReferenceWorkspace.persistSession();})()');
    const before=await snapshot(),first=await preview();
    check('REAL_UI_PREVIEW_PENDING',await read('FramingWorkspace.pending')&&first.preview.valid===true);
    check('NO_EXPLICIT_CANCEL_BEFORE_RELOAD',exactCancels(await wire(),first).length===0);
    await reload();
    const after=await snapshot();
    check('RELOAD_NATIVE_ZERO_WRITE',same(after.world,before.world)&&same(after.identity,before.identity)&&same(after.allocator,before.allocator)&&same(after.engineering,before.engineering));
    check('RELOAD_RESTORES_RECIPE',same(after.recipe,before.recipe));
    check('RELOAD_EDITOR_AVAILABLE',await read("(()=>{try{ReferenceWorkspace.assertEditable();return true;}catch(_){return false;}})()"));
  await read(`(()=>{const original=window.fetch;window.__h4ReloadWire={original,records:[]};window.fetch=async(...args)=>{const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null,watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&(body?.cmd?.startsWith('framing-template-')||body?.receipt),row={url:url.pathname,body};if(watched)window.__h4ReloadWire.records.push(row);const response=await original(...args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};})()`);
    await enter();const second=await preview();
    check('NEW_UI_PREVIEW_REACHABLE',second.preview.valid===true&&second.preview.token!==first.preview.token);
    await ctl(action('cancel'));await wait(phase('ready'));
    check('NEW_UI_EXACT_CANCEL',exactCancels(await wire(),second).length===1&&await read('!FramingWorkspace.pending'));
    const final=await snapshot();
    check('NEW_CANCEL_NATIVE_ZERO_WRITE',same(final.world,before.world)&&same(final.identity,before.identity)&&same(final.allocator,before.allocator)&&same(final.engineering,before.engineering));
    check('NO_EXCEPTIONS',exceptionCount()===initialExceptions);
    console.log('H4_RELOAD_BROWSER_SCOPE '+JSON.stringify({schema:'h4-reload-browser/1',trustedUI:['entry','recipe-save','preview','reentry','cancel'],reload:'CDP Page.reload without explicit cancellation',notCovered:['physical device','second real browser tab']}));
  }finally{
    await read('(()=>{if(window.__h4ReloadWire)window.fetch=window.__h4ReloadWire.original;delete window.__h4ReloadWire;delete window.__h4ReloadHistory;})()');
    await send('Emulation.setDeviceMetricsOverride',{width:originalSize.width,height:originalSize.height,deviceScaleFactor:1,mobile:false});
  }
};
