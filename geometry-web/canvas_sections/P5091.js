/* V1: one project, three real ceiling frames, at both supported test widths.
 * Only the room/material fixture uses the native API. Recipe, source choices,
 * preview, cancel, confirm, undo and redo use trusted CDP input on shipping UI.
 * This module has no filesystem or process capabilities. The ordinary section
 * measurement collector owns its log, count and cost receipt.
 */
'use strict';

module.exports = async helpers => {
  const {send, eval_, sleep, click, dblclick, waitForUI, makeCheck, exceptionCount} = helpers;
  const check = makeCheck({prefix:'P5091 ', throwOnFail:true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error('P5091 browser evaluation: '+value.__err);
    return value;
  };
  const wait = expression => waitForUI(expression, 15000);
  const settle = () => read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const key = async (keyName, code, vk, modifiers=0) => {
    for (const type of ['keyDown','keyUp'])
      await send('Input.dispatchKeyEvent', {type, key:keyName, code, windowsVirtualKeyCode:vk, modifiers});
  };
  const point = async selector => {
    let probe;
    for (let attempt=0; attempt<16; attempt++) {
      await read(`document.querySelector(${JSON.stringify(selector)})?.scrollIntoView({block:'center',inline:'nearest'});void 0`);
      await settle();
      probe = await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)return {exists:false};const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);return {exists:true,x,y,width:r.width,height:r.height,hit:!!h&&e.contains(h),disabled:!!e.disabled};})()`);
      if (probe.exists && probe.width>0 && probe.height>0 && probe.hit && !probe.disabled) return probe;
      await sleep(70);
    }
    throw Error('P5091_CONTROL_UNREACHABLE '+selector+' '+JSON.stringify(probe));
  };
  const ctl = async selector => {const p=await point(selector);await click(p.x,p.y);await sleep(80);await settle();};
  const fill = async (selector,value) => {await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});};
  const choose = async (selector,value) => {
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P5091_OPTION_MISSING '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);
    for(let n=0;n<index;n++)await key('ArrowDown','ArrowDown',40);
    await key('Enter','Enter',13);await sleep(80);
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))
      throw Error('P5091_TRUSTED_SELECT '+selector);
  };
  const field=name=>'[data-ft-field="'+name+'"]';
  const action=name=>'[data-ft-action="'+name+'"]';
  const phase=name=>`!!document.querySelector('[data-ft-status="${name}"]')`;
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,project:ReferenceWorkspace.getProjectState(),recipe:ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)}))()`);
  const pinHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__p5091History={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit};return true;})()`);
  const historyUnchanged=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__p5091History,same=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z.at(i));return h.frame===b.frame&&h.limit===b.limit&&same(h.undo,b.undo)&&same(h.redo,b.redo);})()`);
  const historySingle=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__p5091History,retained=b.undo.slice(Math.max(0,b.undo.length+1-b.limit));return h.limit===b.limit&&h.group===null&&h.redo.length===0&&h.undo.length===retained.length+1&&h.undo.slice(0,-1).every((entry,i)=>entry===retained.at(i))&&!b.undo.includes(h.undo.at(-1));})()`);
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const memberPlan=rows=>rows.map(m=>[m.kind,m.role,m.rect,m.length,m.A,m.B]);
  const count=(scene,kind)=>scene.split('\n').filter(line=>line.startsWith(kind+' ')).length;
  const wire=()=>read('window.__p5091Wire.records');
  const sources=async bid=>{await choose(field('on'),bid);await choose(field('panel'),'["v1-board",1]');await choose(field('threshold'),'90:1');await ctl(field('materials'));};

  async function enter(bid){
    const selector='.object-row[data-kind="boundary"][data-id="'+bid+'"]';
    if(await read(`innerWidth<=900&&document.querySelector('#toggleLeft')?.getAttribute('aria-expanded')==='false'`))await ctl('#toggleLeft');
    const p=await point(selector);await dblclick(p.x,p.y);await wait(`oc.focus?.t==='face'&&oc.focus.id===${bid}`);
    if(await read(`innerWidth<=900&&document.querySelector('#workspaceToggleRight')?.getAttribute('aria-expanded')==='false'`))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="'+bid+'"]');await ctl('[data-panel-fill-open="'+bid+'"]');
    await wait(`!!document.querySelector('[data-face-product-mode]:not(:disabled)')`);await choose('[data-face-product-mode]','framing-fixed');await wait(phase('ready'));
  }
  async function leave(){await ctl(action('close'));await ctl('#workspaceBackButton');await wait('!oc.focus');}
  async function preview(label){
    await ctl(action('preview'));
    await wait(`${phase('confirmable')}||${phase('rejected')}||${phase('unknown')}`);
    const status=await read(`({phase:document.querySelector('[data-ft-status]')?.dataset.ftStatus,message:document.querySelector('[data-ft-status]')?.textContent})`);
    const receipt=(await wire()).filter(row=>row.url==='/framing-template/preview').at(-1);
    check(label+'_PREVIEW_CONFIRMABLE',status.phase==='confirmable'&&receipt?.reply?.ok===true,{status,reply:receipt?.reply});
    return receipt.reply.preview;
  }
  console.log('=== P5091. V1 同一專案三面下角材與兩寬 UI ===');
  try {
    for(const size of [{width:1400,height:900},{width:390,height:844}]){
      const prefix='W'+size.width;
      await send('Emulation.setDeviceMetricsOverride',{...size,deviceScaleFactor:1,mobile:size.width<=560});await settle();
      await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301','line surface 2 origin 10000 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301','line surface 3 origin 20000 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301']){const r=await apiRequest(cmd);if(!r.ok)throw Error(JSON.stringify(r));}const revision=(await apiRequest('engineering-read')).revision,p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'v1-board',version:1,name:'V1 915×1830×6',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'V1 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();if(!p.ok||!p.preview.valid)throw Error(JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error(JSON.stringify(c));await renderObjects();})()`);
      await read(`(()=>{window.__p5091Wire?.restore();const original=window.fetch,log=window.__p5091Wire={records:[],restore:()=>{window.fetch=original;}};window.fetch=async(...args)=>{const request=new Request(...args),url=new URL(request.url),body=request.method==='POST'?await request.clone().json().catch(()=>null):null,row={url:url.pathname,body},watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&body?.cmd?.startsWith('framing-template-');if(watched)log.records.push(row);const response=await original(...args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};})()`);
      const initial=(await snapshot()).world;
      check(prefix+'_FIXTURE',count(initial,'boundary')===3&&count(initial,'guide')===0&&count(initial,'timber')===0,{boundaries:count(initial,'boundary'),guides:count(initial,'guide'),timbers:count(initial,'timber')});
      let canonicalMembers=null,canonicalMarks=null,lastBefore=null,lastAfter=null;
      for(const bid of [1,2,3]){
        const label=prefix+'_FACE'+bid;
        await enter(bid);
        if(bid===1){await fill(field('name'),'V1 三面共用配方 '+size.width);await ctl(action('save'));await wait(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name===${JSON.stringify('V1 三面共用配方 '+size.width)})`);}
        await sources(bid);const before=await snapshot();await pinHistory();const first=await preview(label);
        if(canonicalMembers===null){canonicalMembers=memberPlan(first.members);canonicalMarks=first.marks;}
        check(label+'_FULL_MEMBERS_SUPPORT',first.members.length===53&&same(first.marks,[363,730,1097,1464,2198,2565,2932,3117])&&first.supportComplete===true&&first.support.length>0&&first.support.every(row=>row.supported===true)&&same(memberPlan(first.members),canonicalMembers)&&same(first.marks,canonicalMarks),{members:first.members.length,marks:first.marks,supportComplete:first.supportComplete});
        check(label+'_PREVIEW_ZERO',same(await snapshot(),before)&&await historyUnchanged());
        if(bid===3){
          await ctl(action('cancel'));await wait(phase('ready'));
          check(label+'_CANCEL_ZERO',same(await snapshot(),before)&&await historyUnchanged());
          await sources(bid);const again=await preview(label+'_RETRY');
          check(label+'_RETRY_EXACT',again.token!==first.token&&same(again.members,first.members)&&same(again.marks,first.marks));
        }
        const requests=(await wire()).filter(row=>row.url==='/framing-template/preview').length;
        await ctl(action('confirm'));await wait(`${phase('committed')}||${phase('rejected')}`);
        const after=await snapshot(),status=await read(`document.querySelector('[data-ft-status]')?.textContent`);
        check(label+'_CONFIRMED',await read(phase('committed'))&&await historySingle(),status);
        check(label+'_FULL_COUNTS',count(after.world,'guide')===8*bid&&count(after.world,'timber')===53*bid&&count(after.world,'grid')===bid,{guides:count(after.world,'guide'),timbers:count(after.world,'timber'),grids:count(after.world,'grid')});
        check(label+'_NO_SECOND_SEARCH',(await wire()).filter(row=>row.url==='/framing-template/preview').length===requests);
        const layout=await read(`(()=>{const e=document.querySelector('[data-ft-workspace]');return {width:innerWidth,pane:e.getBoundingClientRect().width,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth,rows:e.querySelectorAll('[data-ft-member-row]').length,status:document.querySelector('[data-ft-status]')?.dataset.ftStatus};})()`);
        check(label+'_VISIBLE_UI',layout.width===size.width&&layout.pane>0&&layout.pane<=size.width&&layout.scrollWidth<=layout.clientWidth+1&&layout.status==='committed',layout);
        console.log('P5091_COMMIT '+JSON.stringify({width:size.width,face:bid,guides:count(after.world,'guide'),timbers:count(after.world,'timber'),history:after.project,world:after.world}));
        await read(`document.querySelector('[data-ft-status]').scrollIntoView({block:'center'});void 0`);await settle();await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
        lastBefore=before;lastAfter=after;
        if(bid<3)await leave();
      }
      await ctl(action('close'));await ctl('#faceUndoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');
      check(prefix+'_UNDO_THIRD',(await snapshot()).world===lastBefore.world&&count((await snapshot()).world,'guide')===16);
      await ctl('#faceRedoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');
      check(prefix+'_REDO_THIRD',(await snapshot()).world===lastAfter.world&&count((await snapshot()).world,'guide')===24);
      await ctl('#workspaceBackButton');await wait('!oc.focus');
      check(prefix+'_THREE_FACES',count((await snapshot()).world,'guide')===24&&count((await snapshot()).world,'timber')===159);
    }
    check('NO_NEW_BROWSER_EXCEPTION',exceptionCount()===initialExceptions);
  } finally {
    await read(`(()=>{window.__p5091Wire?.restore();delete window.__p5091Wire;delete window.__p5091History;})()`);
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
