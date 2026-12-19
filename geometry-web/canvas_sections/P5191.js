/* U1 / #519: a real R03 confirmation reaches the existing source-face schedule,
 * cutting settings, purchased counts and CSV. Native APIs only build the empty
 * source/material fixture and observe results. Tested actions use CDP input.
 * Downloads are real Chromium downloads; DOM.setFileInputFiles reopens the
 * actual .gcanvas file. This is same-process reopen, NOT a cold-process claim.
 */
'use strict';
const {openSourceInspector}=require('../../tests/diagnostics/source_face_inspector.cjs');
const {randomUUID,createHash}=require('node:crypto');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {isDeepStrictEqual:same}=require('node:util');

function installObservation(){
  if(window.__p5191)throw Error('P5191 observer already installed');
  const p=window.__p5191={requests:[],downloads:[],urls:new Map(),opened:[]};
  const nativeFetch=window.fetch,nativeURL=URL.createObjectURL,nativeClick=HTMLAnchorElement.prototype.click;
  const picker=Object.getOwnPropertyDescriptor(window,'showSaveFilePicker');
  // Exercise the shipping download fallback, as the existing archive harness
  // does. The download itself and all bytes still come from the product.
  Object.defineProperty(window,'showSaveFilePicker',{configurable:true,writable:true,value:undefined});
  window.fetch=async(...args)=>{
    const request=new Request(...args),url=new URL(request.url);
    const body=request.method==='POST'?await request.clone().json().catch(()=>null):null;
    const row={url:url.pathname,body},watched=url.pathname==='/view/read'||url.pathname.startsWith('/framing-template/')||
      url.pathname==='/api'&&body?.cmd?.startsWith('framing-template-');
    if(watched)p.requests.push(row);
    const response=await nativeFetch(...args);
    if(watched)row.reply=await response.clone().json().catch(()=>null);
    return response;
  };
  URL.createObjectURL=blob=>{const url=nativeURL.call(URL,blob);p.urls.set(url,blob);return url;};
  HTMLAnchorElement.prototype.click=function(){
    const blob=p.urls.get(this.href);
    if(this.download&&blob)p.downloads.push({name:this.download,blob,bytes:blob.size});
    return nativeClick.call(this);
  };
  const input=document.createElement('input');input.type='file';input.hidden=true;input.id='p5191DiskProbe';document.body.append(input);
  const opened=event=>{const file=event.target.files?.item(0);if(file)p.opened.push({name:file.name,bytes:file.size});};
  document.getElementById('projectFile').addEventListener('change',opened,true);
  p.restore=()=>{
    window.fetch=nativeFetch;URL.createObjectURL=nativeURL;HTMLAnchorElement.prototype.click=nativeClick;
    if(picker)Object.defineProperty(window,'showSaveFilePicker',picker);else delete window.showSaveFilePicker;
    document.getElementById('projectFile').removeEventListener('change',opened,true);input.remove();delete window.__p5191;
  };
}

// CSV reader is test-owned; it does not call CuttingPlan.csv or its verifier.
function parseCSV(text){
  const rows=[];let row=[],field='',quoted=false;
  for(let i=text.charCodeAt(0)===0xfeff?1:0;i<text.length;i++){
    const c=text.at(i);
    if(quoted){if(c==='"'&&text.at(i+1)==='"'){field+='"';i++;}else if(c==='"')quoted=false;else field+=c;}
    else if(c==='"')quoted=true;
    else if(c===','){row.push(field);field='';}
    else if(c==='\n'){row.push(field.replace(/\r$/,''));rows.push(row);row=[];field='';}
    else field+=c;
  }
  if(quoted||field||row.length)throw Error('P5191 malformed exported CSV');
  const header=rows.shift();
  if(!header||new Set(header).size!==header.length)throw Error('P5191 malformed CSV header');
  return rows.map(values=>new Map(header.map((name,i)=>[name,values.at(i)])));
}

function csvFacts(text,native){
  const rows=parseCSV(text),pieces=rows.filter(r=>r.get('row_kind')==='piece'),ends=rows.filter(r=>r.get('row_kind')==='end');
  const byId=new Map(native.map(t=>[t.id,t])),ids=pieces.map(r=>Number(r.get('timber_id'))).sort((a,b)=>a-b);
  const exact=pieces.every(r=>{const t=byId.get(Number(r.get('timber_id')));return t&&
    Number(r.get('surface_id'))===t.geometry.surface&&Number(r.get('finished_length_mm'))===t.geometry.length&&
    Number(r.get('cut_length_mm'))===t.geometry.length&&r.get('section_mm')===t.geometry.A+'x'+t.geometry.B&&
    r.get('plan_status')==='COMPLETE'&&Number(r.get('allowance_mm'))===0;});
  const stockKeys=new Set(pieces.map(r=>r.get('stock_type_key')+':'+r.get('stock_label')));
  const endKeys=ends.map(r=>r.get('stock_type_key')+':'+r.get('stock_label'));
  const newStocks=ends.filter(row=>{
    const label=/^S([1-9]\d*)-N[1-9]\d*$/.exec(row.get('stock_label'));
    return label?.[1]===row.get('stock_type_key');
  }).length;
  const conservation=ends.every(end=>{
    const key=end.get('stock_type_key')+':'+end.get('stock_label');
    const cuts=pieces.filter(r=>r.get('stock_type_key')+':'+r.get('stock_label')===key)
      .sort((a,b)=>Number(a.get('seq'))-Number(b.get('seq')));
    let cursor=Number(end.get('head_trim_mm'));
    const intervals=cuts.every((piece,i)=>{
      if(i)cursor+=Number(piece.get('kerf_mm'));
      const start=Number(piece.get('start_mm')),finish=Number(piece.get('end_mm'));
      const valid=start===cursor&&finish-start===Number(piece.get('cut_length_mm'));cursor=finish;return valid;
    });
    return cuts.length>0&&intervals&&cursor+Number(end.get('tail_consumed_mm'))+Number(end.get('leftover_mm'))===Number(end.get('stock_length_mm'));
  });
  return {ids,exact,conservation,newStocks,oneEndPerStock:ends.length===stockKeys.size&&new Set(endKeys).size===stockKeys.size&&endKeys.every(key=>stockKeys.has(key))&&newStocks===stockKeys.size,
    bytes:Buffer.byteLength(text,'utf8'),sha256:createHash('sha256').update(text).digest('hex')};
}

// Observe painted native geometry without moving it or changing hit testing.
// A visible inspector or an offscreen SVG owner alone is not a successful locate.
function observeLocatedMember(id){
  const native=window.__p5191.requests.filter(row=>row.url==='/view/read').at(-1)?.reply;
  const nativeOwner=native?.ops?.some(op=>op.op!=='text'&&op.owner?.kind==='timber'&&op.owner.id===id)===true;
  const viewport=document.getElementById('cv').getBoundingClientRect(),samples=[];
  const nodes=[...document.querySelectorAll('#world [data-owner-kind="timber"][data-owner-id="'+id+'"][data-schedule-located="'+id+'"]')]
    .filter(node=>node.tagName.toLowerCase()!=='text');
  for(const node of nodes){
    const rect=node.getBoundingClientRect(),style=getComputedStyle(node);
    const left=Math.max(0,viewport.left,rect.left),right=Math.min(innerWidth,viewport.right,rect.right),
      top=Math.max(0,viewport.top,rect.top),bottom=Math.min(innerHeight,viewport.bottom,rect.bottom);
    if(right<=left||bottom<=top||style.display==='none'||style.visibility!=='visible'||Number(style.opacity)===0)continue;
    for(const xPart of [.1,.25,.5,.75,.9])for(const yPart of [.1,.25,.5,.75,.9]){
      const x=left+(right-left)*xPart,y=top+(bottom-top)*yPart,hit=document.elementFromPoint(x,y);
      const sample={x,y,tag:node.tagName,view:node.closest('[data-view-id]')?.dataset.viewId,
        bounds:{left:rect.left,top:rect.top,width:rect.width,height:rect.height},
        top:hit?.id||hit?.tagName||null,uncovered:hit===node||node.contains(hit)};
      if(sample.uncovered)return {id,nativeOwner,nodes:nodes.length,visible:true,sample};
      if(samples.length<6)samples.push(sample);
    }
  }
  return {id,nativeOwner,nodes:nodes.length,visible:false,samples};
}

function observeLocatedProperties(){
  const node=document.getElementById('workspaceProperties');
  if(!node)return {exists:false};
  const rect=node.getBoundingClientRect(),style=getComputedStyle(node);
  return {exists:true,kind:node.dataset.propertiesKind,id:Number(node.dataset.propertiesId),
    host:Number(node.dataset.placementId),readonly:node.dataset.readonly,text:node.textContent,
    visible:rect.width>0&&rect.height>0&&rect.right>0&&rect.bottom>0&&rect.left<innerWidth&&rect.top<innerHeight&&
      style.display!=='none'&&style.visibility==='visible'&&Number(style.opacity)>0};
}

module.exports=async helpers=>{
  const {send,eval_,sleep,click,dblclick,waitForUI,makeCheck,exceptionCount,expectNativeDialog}=helpers;
  console.log('=== P5191. U1 下角材確認到來源面料單與採購匯出 ===');
  const check=makeCheck({prefix:'P5191 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async code=>{const value=await eval_(code);if(value?.__err)throw Error(value.__err);return value;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(a=>JSON.stringify(a)).join(',')+')');
  const wait=code=>waitForUI(code,15000);
  const hitTarget=selector=>read(`(()=>{
    const node=document.querySelector(${JSON.stringify(selector)}),r=node?.getBoundingClientRect();
    if(!r||!r.width||!r.height)return {hit:false};
    const top=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
    return {hit:node.contains(top),top:top?.id||top?.tagName,width:r.width,height:r.height};
  })()`);
  const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const visible=selector=>read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e?.getBoundingClientRect();return !!r&&r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight&&!e.hidden&&getComputedStyle(e).visibility==='visible';})()`);
  async function point(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');let result;
    for(let attempt=0;attempt<16;attempt++){
      result=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'nearest',inline:'nearest'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return {x,y,w:r.width,h:r.height,disabled:e.disabled===true,hit:r.width>0&&r.height>0&&x>=0&&y>=0&&x<innerWidth&&y<innerHeight&&e.contains(document.elementFromPoint(x,y))};})()`);
      if(result.hit&&!result.disabled)return result;await sleep(70);
    }
    throw Error('P5191 unreachable control '+selector+' '+JSON.stringify(result));
  }
  async function ctl(selector){
    if(await read(`document.querySelector(${JSON.stringify(selector)})?.closest('#fileMenuPop')?.hidden===true`))await ctl('#fileMenuBtn');
    const p=await point(selector);await click(p.x,p.y);await sleep(80);await frame();
  }
  const key=async(name,code,vk,modifiers=0)=>{
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  };
  async function fill(selector,text){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text});await sleep(30);}
  async function choose(selector,value,opens=null){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P5191 missing option '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(80);await frame();
    if(opens){await wait(`document.querySelector(${JSON.stringify(opens)})?.open===true`);return;}
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))throw Error('P5191 trusted select did not choose '+selector);
  }
  async function rightPanel(){
    await wait("!document.getElementById('objectWorkspace').hidden&&!document.getElementById('faceWorkspaceLayout').hidden");
    await openSourceInspector({read,wait,send,click,sleep,frame});
    await wait("document.querySelector('#faceInspectorTabs').getBoundingClientRect().width>0");
  }
  async function sourceFace(){
    if(await read('view3'))await ctl('#btnCanvasView');
    await wait('!view3&&!oc.focus');
    const selector='.object-row[data-kind="boundary"][data-id="1"]';
    if(!await visible(selector))await ctl('#toggleLeft');
    const p=await point(selector);await dblclick(p.x,p.y);await wait("oc.focus?.t==='face'&&oc.focus.id===1");await rightPanel();
  }
  async function schedule(){await rightPanel();await ctl('[data-fi-tab="components"]');await ctl('[data-component-tab="timber"]');await frame();}
  const scheduleRows=()=>read(`[...document.querySelectorAll('.timber-schedule-row')].map(r=>({id:Number(r.dataset.timberId),text:r.innerText,pick:r.querySelector('[data-schedule-timber]')?.getAttribute('aria-label')}))`);
  const state=()=>read(`(async()=>({world:(await apiRequest('dump')).text,settings:ReferenceWorkspace.readFeatureAttachment('cutting-settings'),recipes:ReferenceWorkspace.readFeatureAttachment('framing-template-recipes'),revision:ReferenceWorkspace.getProjectState().revision,dirty:ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length}))()`);
  const values=timbers=>timbers.map(t=>({id:t.id,role:t.role,geometry:t.geometry})).sort((a,b)=>a.id-b.id);
  const allGeometry=rows=>rows.map(row=>JSON.stringify({role:row.role,geometry:row.geometry})).sort();
  async function setFile(selector,file){
    const doc=await send('DOM.getDocument',{depth:0}),node=await send('DOM.querySelector',{nodeId:doc.result.root.nodeId,selector});
    if(!node.result.nodeId)throw Error('P5191 file input absent '+selector);
    await send('DOM.setFileInputFiles',{nodeId:node.result.nodeId,files:[file]});
  }
  async function downloaded(directory,suffix,after){
    await wait(`window.__p5191.downloads.slice(${after}).some(row=>row.name.endsWith(${JSON.stringify(suffix)}))`);
    const observed=await read(`(async()=>{const rows=window.__p5191.downloads.slice(${after}).filter(row=>row.name.endsWith(${JSON.stringify(suffix)}));if(rows.length!==1)throw Error('P5191 duplicate download');const r=rows.at(0),bytes=new Uint8Array(await r.blob.arrayBuffer()),hash=await crypto.subtle.digest('SHA-256',bytes);return {name:r.name,bytes:bytes.length,sha256:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')};})()`);
    const file=join(directory,observed.name),deadline=Date.now()+20000;let actual=null;
    // This input has no product handler. It reads the real download solely to
    // check completion and original bytes before the ordinary Open command.
    while(Date.now()<deadline){
      await setFile('#p5191DiskProbe',file);
      actual=await read(`(async()=>{const f=document.getElementById('p5191DiskProbe').files.item(0);if(!f||f.size===0)return null;try{const bytes=await f.arrayBuffer(),hash=await crypto.subtle.digest('SHA-256',bytes);return {bytes:bytes.byteLength,sha256:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')};}catch{return null;}})()`);
      if(actual?.bytes===observed.bytes&&actual.sha256===observed.sha256)return {...observed,file};await sleep(100);
    }
    throw Error('P5191 actual download incomplete '+JSON.stringify({observed,actual,file}));
  }
  async function freshFixture(width){
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:1000,deviceScaleFactor:1,mobile:width===390});
    await frame();
    const warning=await read(`ReferenceWorkspace.context().dirty?'目前尚未保存的變更不會自動寫入檔案。':''`);
    await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+warning+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await wait('!ReferenceWorkspace.busy&&!oc.busy&&!oc.focus');
    await read(`(async()=>{
      resetSceneFocus();await setView3(false);closePanels();
      const r=await apiRequest('line surface 1 origin 0 0 2500 u +x v +y outline 3320,3120 5000,3120 5000,7000 3320,7000');if(!r.ok||r.preview)throw Error('P5191 source fixture '+JSON.stringify(r));
      const revision=(await apiRequest('engineering-read')).revision;
      const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
        {op:'publish-material',value:{id:'u1-board',version:1,name:'U1 板材',kind:'panel',width:915,length:1830,thickness:'6'}},
        {op:'put-parameter',value:{id:90,name:'U1 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();
      if(!p.ok||!p.preview.valid)throw Error('P5191 engineering fixture '+JSON.stringify(p));
      const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error('P5191 fixture confirm '+JSON.stringify(c));
      if(await renderObjects()!==true)throw Error('P5191 fixture render');
    })()`);
  }
  const receipts=[];
  await call(installObservation);
  try{
    for(const width of [1400,390]){
      await freshFixture(width);
      const directory=join(tmpdir(),'geometry-u1-'+randomUUID());
      await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:directory,eventsEnabled:true});
      const field=name=>'[data-ft-field='+JSON.stringify(name)+']',action=name=>'[data-ft-action='+JSON.stringify(name)+']';
      await sourceFace();await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
      await wait("!!document.querySelector('[data-face-product-mode]:not(:disabled)')");await choose('[data-face-product-mode]','framing');await wait(`!!document.querySelector('[data-ft-status="ready"]')`);
      await fill(field('name'),'U1 來源面料單 '+width);await ctl(action('save'));
      await wait("ReferenceWorkspace.readFeatureAttachment('framing-template-recipes')?.recipes.length===1");
      await choose(field('on'),'1');await choose(field('panel'),'["u1-board",1]');await choose(field('threshold'),'90:1');await ctl(field('materials'));
      const before=await state();await ctl(action('preview'));await wait(`!!document.querySelector('[data-ft-status="confirmable"]')`);
      const preview=await read(`window.__p5191.requests.filter(r=>r.url==='/framing-template/preview').at(-1).reply.preview`);
      check('U1_PREVIEW_REAL_MEMBERS '+width,preview.members.length>0&&same(await state(),before),{members:preview.members.length});
      await ctl(action('confirm'));await wait(`!!document.querySelector('[data-ft-status="committed"]')`);
      const confirmed=await read("apiRequest('references')"),native=confirmed.timbers,ids=native.map(t=>t.id).sort((a,b)=>a-b);
      check('U1_CONFIRM_NATIVE_GEOMETRY '+width,confirmed.ok===true&&native.length===preview.members.length&&native.every(t=>t.geometry?.surface!==1)&&same(allGeometry(native),allGeometry(preview.members)),{ids,hosts:[...new Set(native.map(t=>t.geometry.surface))]});
      await ctl(action('close'));await schedule();
      let rows=await scheduleRows();
      // T-only stops at the original product defect, rather than timing out
      // while looking for a control that the zero-row UI never created.
      check('U1_SOURCE_FACE_HAS_GENERATED_ROWS '+width,same(rows.map(r=>r.id).sort((a,b)=>a-b),ids),{actual:rows.map(r=>r.id),expected:ids});
      check('U1_SOURCE_ROWS_EXACT_DIMENSIONS '+width,rows.every(row=>{const t=native.find(n=>n.id===row.id);return row.pick==='定位角材 '+t.id&&row.text.includes('L '+t.geometry.length+' × A '+t.geometry.A+' × B '+t.geometry.B+' mm');}));
      const generated=await state();await ctl('#faceUndoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');await schedule();
      check('U1_UNDO_REMOVES_SCHEDULE '+width,(await scheduleRows()).length===0&&(await read("apiRequest('references')")).timbers.length===0&&(await state()).world===before.world);
      await ctl('#faceRedoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');await schedule();rows=await scheduleRows();
      check('U1_REDO_RESTORES_IDENTITIES '+width,same(rows.map(r=>r.id).sort((a,b)=>a-b),ids)&&same(values((await read("apiRequest('references')")).timbers),values(native))&&(await state()).world===generated.world);

      await choose('#timberScheduleOrder','cutting','#cuttingDialog');
      check('U1_CUTTING_DIALOG_REACHABLE '+width,await read(`(()=>{const r=document.getElementById('cuttingDialog').getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight;})()`));
      await ctl('#cuttingAddStock');
      for(const [label,text]of [['名稱','U1 角材'],['截面 A mm','27'],['截面 B mm','33'],['新料長度 mm','6000'],['原廠端修整 mm','0']])await fill('#cuttingStocks fieldset:first-child input[aria-label='+JSON.stringify(label)+']',text);
      await choose('#cuttingStocks fieldset:first-child select[aria-label="材料鍵"]','unset');
      for(const [name,text]of [['kerf','3'],['allowance','0'],['minRemnant','300']])await fill('#cuttingGlobals [data-setting='+JSON.stringify(name)+']',text);
      await ctl('#cuttingSave');await wait("document.getElementById('cuttingStatus').textContent==='裁切設定已保存。'");
      const calculationBefore=await state();await ctl('#cuttingCalculate');
      await wait("document.getElementById('cuttingStatus').textContent.startsWith('COMPLETE')");
      // Train 3 (b): a derived host column reads 面 N 的鋪排（承載面 S） (D4 :124, D42 :867, R50 :2706);
      // the actual host id S must still equal the native timber surface.
      const planRows=await read(`[...document.querySelectorAll('[data-cutting-timber]')].map(r=>[...r.cells].map(c=>c.textContent))`);
      check('U1_CUTTING_USES_ACTUAL_HOSTS '+width,same(planRows.map(r=>Number(r.at(0))).sort((a,b)=>a-b),ids)&&planRows.every(row=>{const t=native.find(n=>n.id===Number(row.at(0)));const host=/^面 \d+ 的鋪排（承載面 (\d+)）$/.exec(row.at(1));return (host?Number(host[1]):Number(row.at(1)))===t.geometry.surface&&Number(row.at(2))===t.geometry.length&&Number(row.at(3))===t.geometry.length;}),{rows:planRows});
      const downloadStart=await read('window.__p5191.downloads.length');await ctl('#cuttingExport');
      const csvDownload=await downloaded(directory,'.csv',downloadStart),csv=await read(`(async()=>new TextDecoder('utf-8',{ignoreBOM:true}).decode(await window.__p5191.downloads.slice(${downloadStart}).find(r=>r.name.endsWith('.csv')).blob.arrayBuffer()))()`),facts=csvFacts(csv,native);
      check('U1_PURCHASE_CSV_EXACT '+width,facts.exact&&facts.conservation&&facts.oneEndPerStock&&facts.newStocks>0&&same(facts.ids,ids)&&facts.bytes===csvDownload.bytes&&facts.sha256===csvDownload.sha256&&await read(`document.getElementById('cuttingPlan').textContent.includes('新料需購入 ${facts.newStocks} 支')`),facts);
      check('U1_CALCULATE_EXPORT_ZERO_WRITE '+width,same(await state(),calculationBefore));
      await ctl('#cuttingDialog [aria-label="關閉裁切與採購"]');

      // Two different actual rows traverse the same native typed locator; all
      // rows' IDs and dimensions were checked above, without guessed host IDs.
      for(const timber of [native.at(0),native.at(-1)]){
        const locateBefore=await state();await ctl('[data-schedule-timber="'+timber.id+'"]');
        await wait(`document.querySelector('#workspaceProperties')?.dataset.propertiesId==='${timber.id}'`);
        await wait(`!!document.querySelector('#world [data-owner-kind="timber"][data-owner-id="${timber.id}"][data-schedule-located="${timber.id}"]')`);await frame();
        const member=await call(observeLocatedMember,timber.id),located=await call(observeLocatedProperties);
        const propertiesMatch=properties=>properties.exists&&properties.kind==='timber'&&properties.id===timber.id&&
          properties.host===timber.geometry.surface&&properties.readonly==='true'&&
          properties.text.includes('截面 '+timber.geometry.A+' × '+timber.geometry.B+' mm · 長度 '+timber.geometry.length+' mm');
        check('U1_ROW_LOCATES_NATIVE_MEMBER '+width+' '+timber.id,member.nativeOwner&&member.visible&&
          propertiesMatch(located)&&(width===390||located.visible)&&same(await state(),locateBefore),{member,properties:located});
        if(width===390){
          // The existing inspector drawer can cover most of a phone canvas.
          // Keep the member visible first, then use the ordinary inspector entry.
          await ctl('#toggleRight');await wait("document.body.classList.contains('drawer-right-open')");
          const reopenedProperties=await call(observeLocatedProperties);
          check('U1_LOCATED_PROPERTIES_ENTRY '+width+' '+timber.id,
            propertiesMatch(reopenedProperties)&&reopenedProperties.visible&&same(await state(),locateBefore),reopenedProperties);
          const closeSelector='.sidebar-right [data-close-panel="right"]';
          const close=await hitTarget(closeSelector),feedback=await hitTarget('#fbButton');
          check('U1_NARROW_INSPECTOR_CLOSE_HIT '+width+' '+timber.id,
            close.hit&&feedback.hit&&feedback.width>=44&&feedback.height>=44,{close,feedback});
          await ctl(closeSelector);
          await wait("!document.body.classList.contains('drawer-right-open')");await frame();
          const uncovered=await call(observeLocatedMember,timber.id);
          check('U1_LOCATED_MEMBER_AFTER_PROPERTIES '+width+' '+timber.id,
            uncovered.nativeOwner&&uncovered.visible&&same(await state(),locateBefore),uncovered);
        }
        await sourceFace();await schedule();
      }
      const archiveBefore=await state(),saveStart=await read('window.__p5191.downloads.length');await ctl('#projectBar [data-project-action="save"]');
      const archive=await downloaded(directory,'.gcanvas',saveStart);
      check('U1_SAVE_REAL_PACKAGE '+width,archive.bytes>0&&archiveBefore.world===(await state()).world,archive);
      await send('Page.setInterceptFileChooserDialog',{enabled:true});
      try{
        const open=()=>ctl('#btnOpenProject');
        if(await read('ReferenceWorkspace.context().dirty'))await expectNativeDialog(open,{message:'目前專案有尚未保存的變更。要離開目前專案嗎？',accept:true});else await open();
        await setFile('#projectFile',archive.file);
        await wait("!ReferenceWorkspace.busy&&ReferenceWorkspace.context().provenance?.kind==='file'&&document.getElementById('projectFile').value===''");
      }finally{await send('Page.setInterceptFileChooserDialog',{enabled:false});}
      const reopened=await state(),reopenedNative=await read("apiRequest('references')");await sourceFace();await schedule();
      check('U1_FILE_REOPEN_SCHEDULE_EXACT '+width,reopened.world===archiveBefore.world&&same(reopened.settings,archiveBefore.settings)&&same(reopened.recipes,archiveBefore.recipes)&&same(values(reopenedNative.timbers),values(native))&&same((await scheduleRows()).map(r=>r.id).sort((a,b)=>a-b),ids)&&await read(`window.__p5191.opened.at(-1).bytes===${archive.bytes}`));
      await choose('#timberScheduleOrder','cutting','#cuttingDialog');await ctl('#cuttingCalculate');await wait("document.getElementById('cuttingStatus').textContent.startsWith('COMPLETE')");
      check('U1_REOPEN_PROCUREMENT_REACHABLE '+width,await read(`document.getElementById('cuttingPlan').textContent.includes('新料需購入 ${facts.newStocks} 支')`)&&same((await read(`[...document.querySelectorAll('[data-cutting-timber]')].map(r=>Number(r.dataset.cuttingTimber))`)).sort((a,b)=>a-b),ids));
      await ctl('#cuttingDialog [aria-label="關閉裁切與採購"]');await ctl('#workspaceBackButton');await wait('!oc.focus');
      receipts.push({width,members:ids.length,newStocks:facts.newStocks,csv:csvDownload,archive,reopen:'real file; same service and browser process'});
    }
    check('U1_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions);
    console.log('P5191_RESULT '+JSON.stringify({status:'passed',receipts,unrun:['new service/browser cold open','OS native file dialogs','physical touch','PDF/R13/D07 upstream flow','existing-R02 reuse','source-face skeleton overlay','derived-host workspace']}));
  }finally{
    await read("window.__p5191?.restore();void 0");
    await send('Page.setInterceptFileChooserDialog',{enabled:false});
    await send('Browser.setDownloadBehavior',{behavior:'default'});
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
