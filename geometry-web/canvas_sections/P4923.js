/* Z3 / #492. Browser acceptance draft: run only in the isolated canvas runner.
 * UI entry, normal close refusal, reopening and cancellation use trusted input.
 * resetSceneFocus() is an explicit lifecycle fault injection, not a claim that
 * the ordinary Back control permits navigation while a candidate is pending.
 * No product function, reply, candidate, World or history is substituted.
 */
'use strict';

module.exports = async helpers => {
  const {send, eval_, sleep, click, dblclick, waitForUI, makeCheck, exceptionCount} = helpers;
  console.log('=== P4923. Z3 R03 退役候選釋放與重新進場取消 ===');
  const check=makeCheck({prefix:'P4923 ',throwOnFail:true});
  const initialExceptions=exceptionCount();
  const read=async expression=>{
    const value=await eval_(expression);
    if(value?.__err)throw Error('P4923 browser evaluation: '+value.__err);
    return value;
  };
  const wait=expression=>waitForUI(expression,15000);
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']';
  const action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  const phase=name=>`!!document.querySelector('[data-ft-status="${name}"]')`;
  async function key(name,code,vk,modifiers=0){
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  }
  async function ctl(selector){
    await wait(`!!document.querySelector(${JSON.stringify(selector)})`);
    const point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'center'});if(e.disabled||e.closest('fieldset[disabled]'))return null;const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);return r.width>0&&r.height>0&&h&&(h===e||e.contains(h))?{x,y}:null;})()`);
    if(!point)throw Error('P4923 control absent, disabled or obscured: '+selector);
    await click(point.x,point.y);await sleep(80);
  }
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:value});await sleep(80);}
  async function choose(selector,value){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P4923 missing option '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);await sleep(80);
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))throw Error('P4923 trusted select failed: '+selector);
  }
  async function enter(){
    const selector='.object-row[data-kind="boundary"][data-id="1"]';
    // The narrow object library is a drawer. Both Back and retirement close it.
    if(await read("innerWidth<=900&&document.querySelector('#toggleLeft')?.getAttribute('aria-expanded')==='false'")){
      await ctl('#toggleLeft');
      await wait("document.querySelector('#toggleLeft')?.getAttribute('aria-expanded')==='true'");
    }
    await ctl(selector);
    const point=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
    await dblclick(point.x,point.y);await wait("oc.focus?.t==='face'&&oc.focus.id===1&&!document.getElementById('objectWorkspace').hidden&&!document.getElementById('faceWorkspaceLayout').hidden");
    if(await read("innerWidth<=900&&document.querySelector('#workspaceToggleRight')?.getAttribute('aria-expanded')==='false'"))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
    await wait("!!document.querySelector('[data-face-product-mode]:not(:disabled)')");
    await choose('[data-face-product-mode]','framing');await wait(phase('ready'));
  }
  async function sources(){
    await choose(field('on'),'1');await choose(field('panel'),'["z3-canvas-board",1]');
    await choose(field('threshold'),'90:1');await ctl(field('materials'));
  }
  const wire=()=>read('window.__z3CanvasWire.records');
  async function preview(){
    await sources();await ctl(action('preview'));await wait(phase('confirmable'));
    const row=(await wire()).filter(r=>r.url==='/framing-template/preview').at(-1);
    if(!row?.reply?.ok||!row.reply.preview?.valid)throw Error('P4923 missing real preview reply');
    return row.reply;
  }
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,identity:await apiRequest('identity-read'),allocator:await apiRequest('newid'),engineering:await apiRequest('engineering-read'),recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND),project:ReferenceWorkspace.getProjectState()}))()`);
  const pinHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__z3CanvasHistory={undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame,group:h.group};return true;})()`);
  const unchangedHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__z3CanvasHistory,same=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z.at(i));return h.limit===b.limit&&h.frame===b.frame&&h.group===b.group&&same(h.undo,b.undo)&&same(h.redo,b.redo);})()`);
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const exactCancels=(rows,candidate)=>rows.filter(r=>r.body?.cmd==='framing-template-cancel '+candidate.preview.token+' '+candidate.ownerKey);
  const originalSize=await read('({width:innerWidth,height:innerHeight})');
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:1000,deviceScaleFactor:1,mobile:false});
  // Native calls only seed this isolated test fixture. All tested preview and
  // cancel requests below are sent by the production App after trusted input.
  await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 3320,3120 5000,3120 5000,7000 3320,7000']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'z3-canvas-board',version:1,name:'Z3 取消用板材',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'Z3 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
  await read(`(()=>{const original=window.fetch;window.__z3CanvasWire={original,records:[]};window.fetch=async(...args)=>{const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null,watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&(body?.cmd?.startsWith('framing-template-')||body?.receipt),row={url:url.pathname,body};if(watched)window.__z3CanvasWire.records.push(row);const response=await original(...args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};})()`);
  try{
    await enter();await fill(field('name'),'Z3 退役與取消');await ctl(action('save'));
    await wait("ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name==='Z3 退役與取消')");
    await ctl(action('close'));await ctl('#workspaceBackButton');await wait('!oc.focus');
    for(const size of [{label:'WIDE',width:1280,height:1000,mobile:false},{label:'NARROW',width:390,height:844,mobile:true}]){
      await send('Emulation.setDeviceMetricsOverride',{width:size.width,height:size.height,deviceScaleFactor:1,mobile:size.mobile});
      await enter();
      check(size.label+'_ENTRY',await read("document.querySelectorAll('[data-ft-workspace=\"1\"]').length===1&&!!document.querySelector('[data-ft-action=\"cancel\"]')"));
      const before=await snapshot();await pinHistory();const first=await preview();
      await ctl(action('close'));
      check(size.label+'_CLOSE_BLOCKED',await read("FramingWorkspace.pending&&FramingWorkspace.isOpen&&!!document.querySelector('[data-ft-action=\"cancel\"]:not(:disabled)')"));
      // Exercise the actual retirement lifecycle with a known native token.
      // The ordinary close path above correctly refuses to navigate away.
      await read('(async()=>{resetSceneFocus();await renderObjects();})()');
      await wait('!FramingWorkspace.pending&&!FramingWorkspace.isOpen&&!oc.focus');
      const cancelled=exactCancels(await wire(),first);
      check(size.label+'_RETIRED_EXACT_CANCEL',cancelled.length===1&&cancelled.at(0).reply?.ok===true&&await read("(()=>{try{ReferenceWorkspace.assertEditable();return true;}catch(_){return false;}})()"));
      check(size.label+'_RETIRED_ZERO',same(await snapshot(),before)&&await unchangedHistory());
      await enter();const second=await preview();
      await ctl(action('cancel'));await wait(phase('ready'));
      check(size.label+'_REOPEN_CANCEL_ACCESSIBLE',second.preview.token!==first.preview.token&&exactCancels(await wire(),second).length===1&&await read('!FramingWorkspace.pending'));
      check(size.label+'_UI_CANCEL_ZERO',same(await snapshot(),before)&&await unchangedHistory()&&!(await wire()).some(r=>r.body?.cmd?.startsWith('framing-template-confirm ')));
      await ctl(action('close'));await ctl('#workspaceBackButton');await wait('!oc.focus');
    }
    check('NO_EXCEPTIONS',exceptionCount()===initialExceptions);
    console.log('P4923_SCOPE '+JSON.stringify({schema:'z3-r03-retirement-browser-scope/1',widths:[1280,390],trustedUI:['entry','recipe-save','preview','normal-close-refusal','reentry','cancel'],lifecycleFaultInjection:'resetSceneFocus() with a settled known candidate',unchanged:['World','definition graphs','identity ledger','next id','recipe attachment','project state','history entry identities and cursor'],notCovered:['native consumption error classification','lost confirmation receipt','service restart','physical touch','physical IME']}));
  }finally{
    await read('(()=>{if(window.__z3CanvasWire)window.fetch=window.__z3CanvasWire.original;delete window.__z3CanvasWire;delete window.__z3CanvasHistory;})()');
    await send('Emulation.setDeviceMetricsOverride',{width:originalSize.width,height:originalSize.height,deviceScaleFactor:1,mobile:false});
  }
};
