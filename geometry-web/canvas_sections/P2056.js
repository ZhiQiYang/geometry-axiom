/* X5 real Chromium module. Setup is explicit fixture work through the public
 * N1 editor, project importer and ordinary native inputs. The old v2 skeleton
 * is prepared/bound/confirmed by the shipping Session owner. All tested new
 * recipe/source edits, preview/cancel/confirm, history and archive controls use
 * trusted CDP input. This module does not claim a completed browser run.
 */
'use strict';
const {isDeepStrictEqual:same}=require('node:util');
const {randomUUID}=require('node:crypto');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {waitForExpectedNavigation}=require('../cdp_navigation.js');
const golden=require('../../tests/fixtures/r03_rc_column_canvas.json');

module.exports=async helpers=>{
  const {send,eval_,sleep,click,dblclick,waitForUI,makeCheck,exceptionCount}=helpers;
  const check=makeCheck({prefix:'P2056 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async expression=>{const r=await eval_(expression);if(r?.__err)throw Error('P2056 browser evaluation: '+r.__err);return r;};
  const call=(fn,...args)=>read('('+fn.toString()+')('+args.map(v=>JSON.stringify(v)).join(',')+')');
  const wait=expression=>waitForUI(expression,20000);
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']',action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  const phase=name=>'!!document.querySelector(\'[data-ft-status="'+name+'"]\')';
  const key=async(name,code,vk,modifiers=0)=>{for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});};
  async function ctl(selector){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');
    for(let attempt=0;attempt<8;attempt++){
      const closed=await call(async selector=>{const e=document.querySelector(selector);let ancestor=null;for(let p=e?.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS'&&!p.open)ancestor=p;const summary=ancestor?.querySelector(':scope > summary');if(!summary)return null;summary.scrollIntoView({block:'center'});await new Promise(resolve=>requestAnimationFrame(resolve));const r=summary.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return {x,y,hit:summary.contains(document.elementFromPoint(x,y))};},selector);
      if(!closed)break;if(!closed.hit)throw Error('P2056 obstructed details summary '+selector);await click(closed.x,closed.y);await sleep(50);
    }
    for(let attempt=0;attempt<8;attempt++){
      const point=await call(async selector=>{const e=document.querySelector(selector);if(!e)return null;e.scrollIntoView({block:'center',inline:'nearest'});await new Promise(resolve=>requestAnimationFrame(resolve));const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return {x,y,width:r.width,height:r.height,disabled:!!e.disabled,hit:e.contains(document.elementFromPoint(x,y))};},selector);
      if(point?.width>0&&point.height>0&&!point.disabled&&point.hit){await click(point.x,point.y);await sleep(60);return point;}await sleep(50);
    }
    throw Error('P2056 control not visible/hittable '+selector);
  }
  async function fill(selector,value){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text:String(value)});await sleep(30);}
  async function choose(selector,value){
    const index=await call((selector,value)=>[...document.querySelector(selector).options].findIndex(o=>o.value===String(value)),selector,value);
    if(index<0)throw Error('P2056 explicit option unavailable '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(80);
    if(!await call((selector,value)=>document.querySelector(selector).value===String(value),selector,value))throw Error('P2056 select refused trusted input '+selector);
  }
  async function reload(label){
    const marker='P2056-'+randomUUID(),script=await send('Page.addScriptToEvaluateOnNewDocument',{source:'window.__cdpExpectedNavigationMarker='+JSON.stringify(marker)+';window.__x5OriginalSavePicker=window.showSaveFilePicker;window.showSaveFilePicker=undefined;'});
    try{await send('Page.reload',{});await waitForExpectedNavigation({evaluate:read,marker,label,condition:"typeof apiRequest==='function'&&typeof ReferenceWorkspace!=='undefined'&&typeof GeometryReconstructionRcAdapter!=='undefined'&&connection.phase==='ready'&&!ReferenceWorkspace.busy&&ReferenceWorkspace.getProjectInfo().recovery.state!=='pending'"});}
    finally{await send('Page.removeScriptToEvaluateOnNewDocument',{identifier:script.result.identifier});}
  }
  async function observeWire(){await read(`(()=>{const original=window.fetch,wire=window.__x5Wire={original,records:[]};window.fetch=async(...args)=>{const request=new Request(...args),url=new URL(request.url),body=request.method==='POST'?await request.clone().json().catch(()=>null):null,watched=url.pathname.startsWith('/framing-template/')||url.pathname==='/api'&&body?.cmd?.startsWith('framing-template-'),row={url:url.pathname,body};if(watched)wire.records.push(row);const response=await original.apply(window,args);if(watched)row.reply=await response.clone().json().catch(()=>null);return response;};return true;})()`);}
  const wire=()=>read('window.__x5Wire.records');
  const snapshot=()=>read(`(async()=>({world:(await apiRequest('dump')).text,features:structuredClone(ReferenceWorkspace.context().featureAttachments),project:ReferenceWorkspace.getProjectState()}))()`);
  const pinHistory=()=>read(`(()=>{const h=ReferenceWorkspace.history;window.__x5History={undo:h.undo.slice(),redo:h.redo.slice(),frame:h.frame,limit:h.limit};return true;})()`);
  const historyUnchanged=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__x5History,equal=(x,y)=>x.length===y.length&&x.every((e,i)=>e===y.at(i));return h.frame===b.frame&&h.limit===b.limit&&equal(h.undo,b.undo)&&equal(h.redo,b.redo);})()`);
  const historySingle=()=>read(`(()=>{const h=ReferenceWorkspace.history,b=window.__x5History,kept=b.undo.slice(Math.max(0,b.undo.length+1-b.limit));return h.limit===b.limit&&h.group===null&&h.redo.length===0&&h.undo.length===kept.length+1&&h.undo.slice(0,-1).every((e,i)=>e===kept.at(i))&&!b.undo.includes(h.undo.at(-1));})()`);

  async function fixture(width){
    return call(async(width,record)=>{
      // Deliberate fixture preparation, not a claim that the N1 form was typed.
      const R=GeometryReconstructionData,F=GeometryFramingRecipes,P=GeometryProject;
      let data=R.edit(R.empty(),{type:'create',kind:'rc-column',name:record.name});
      const fields=Object.fromEntries(Object.entries(record.fields).map(([key,value])=>[key,{raw:value.raw,unit:value.unit,basis:value.basis}]));
      data=R.edit(data,{type:'edit',id:'rd-1',fields,spaceId:null});
      for(const name of Object.keys(record.fields))data=R.edit(data,{type:'confirm',id:'rd-1',field:name});
      const projectName='P2056-'+width+'-'+crypto.randomUUID(),projectId=crypto.randomUUID();
      const scene='reset\nsurface 1 origin 10000 0 3500 u +x v +y outline 3320,3120 5000,3120 5000,7000 3320,7000\n';
      const bytes=await P.pack(scene,{projectId,name:projectName,sources:[],faces:[],featureAttachments:{schema:P.Features.SCHEMA,records:[P.Features.record(R.KIND,data)]}},new Map(),fflate);
      await ReferenceWorkspace.importBytes(bytes,projectName+'.gcanvas');resetSceneFocus();await setView3(false);
      const material='p2056-board-'+width,parameter=90,revision=(await apiRequest('engineering-read')).revision;
      const prepared=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:material,version:1,name:'X5 明選測試板',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:parameter,name:'X5 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();
      if(!prepared.ok||!prepared.preview.valid)throw Error('P2056 fixture material '+JSON.stringify(prepared));const engineering=await apiRequest('engineering-confirm '+prepared.preview.token);if(!engineering.ok)throw Error(JSON.stringify(engineering));
      // Existing v2 skeleton uses the same begin/bind/confirm owner as the UI.
      const transport={post:async(path,body)=>{const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion},body:JSON.stringify(body)});checkApiSession(response);return response.json();},command:command=>apiRequest(command)};
      const old=new GeometryFramingSession.Session({host:ReferenceWorkspace,transport,boundaryId:1,template:F.POLICY_A_TEMPLATE});
      await old.open();old.save(F.create('p2056-old-v2','已存在的固定治具骨架',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'u'},F.POLICY_A_TEMPLATE));
      old.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:material,version:1},threshold:{parameterId:parameter,fieldId:1}});
      const oldPreview=await old.preview(),oldCommit=await old.confirm();if(!oldCommit.ok||old.phase!=='committed')throw Error('P2056 fixture v2 owner failed '+JSON.stringify(oldCommit));
      const objects=await apiRequest('objects'),placements=await apiRequest('surfaces'),occupied=new Set([...objects.faces,...placements.surfaces].map(item=>item.id));
      const allocated=await apiRequest('newid 1');if(!allocated.ok||allocated.surfaces.length!==1)throw Error('P2056 official newid failed');
      const bid=allocated.surfaces.at(0);if(occupied.has(bid))throw Error('P2056 official fresh surface collides with old derived host');
      const surface=await apiRequest('line surface '+bid+' origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301');if(!surface.ok)throw Error(JSON.stringify(surface));
      const source=new Map(Object.entries(data.records.at(0).fields)),value=name=>source.get(name).confirmation.value,column=allocated.column;
      const rc=await apiRequest('line column '+column+' at '+value('x')+' '+value('y')+' size '+value('width')+' '+value('depth')+' z '+value('bottom')+' '+value('top'));if(!rc.ok)throw Error(JSON.stringify(rc));
      await renderObjects();return {width,bid,column,material,parameter,projectId,projectName,recordId:'rd-1',occupied:[...occupied],oldPreview,oldCommit};
    },width,golden.record);
  }
  async function enter(f){
    if(f.width===390&&await read("document.body.classList.contains('drawer-right-open')"))await ctl('#toggleRight');
    if(f.width===390&&!await read("document.body.classList.contains('drawer-left-open')"))await ctl('#toggleLeft');
    if(f.width===1400&&await read("document.body.classList.contains('canvas-library-collapsed')"))await ctl('#btnCollapseLibrary');
    await ctl('#searchInput');await key('a','KeyA',65,2);await key('Backspace','Backspace',8);await ctl('#filterAll');
    const selector='.object-row[data-kind="boundary"][data-id="'+f.bid+'"]',point=await ctl(selector);await dblclick(point.x,point.y);
    await wait('oc.focus?.t===\'face\'&&oc.focus.id==='+f.bid);
    if(f.width===390&&!await read("document.body.classList.contains('drawer-right-open')"))await ctl('#workspaceToggleRight');
    await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="'+f.bid+'"]');await ctl('[data-panel-fill-open="'+f.bid+'"]');
    await wait("!!document.querySelector('[data-face-product-mode]:not(:disabled)')");await choose('[data-face-product-mode]','framing-rc-column');await wait(phase('ready'));
  }
  async function sources(f){await choose(field('on'),f.bid);await choose(field('panel'),JSON.stringify([f.material,1]));await choose(field('threshold'),f.parameter+':1');await choose(field('rc.c'+f.column),f.recordId);await ctl(field('materials'));}
  async function preview(){await ctl(action('preview'));await wait(phase('confirmable'));return (await wire()).filter(row=>row.url==='/framing-template/preview').at(-1);}
  // Compare every core member kind/role and exact geometry. G mark metadata is
  // not a claimed equivalence: native distinguishes secondary mark/seam kinds.
  // R⟨FT2⟩ W-C2 product kinds column:parallel／column:perpendicular map to G's rc_parallel／boundary namespace.
  const gKind=kind=>kind==='column:parallel'?'rc_parallel':kind==='column:perpendicular'?'boundary':kind;
  function members(rows){return rows.map(row=>JSON.stringify([gKind(row.kind).split(':').at(0),row.role,row.rect,row.length])).sort();}
  async function archive(f,before){
    const directory=join(tmpdir(),'geometry-x5-p2056-'+randomUUID()),file=join(directory,f.projectName+'.gcanvas');
    await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:directory,eventsEnabled:true});
    const outcome=await read('ReferenceWorkspace.saveOutcome.seq');await ctl('#projectBar [data-project-action="save"]');
    await wait('!ReferenceWorkspace.busy&&ReferenceWorkspace.saveOutcome.seq>'+outcome+'&&ReferenceWorkspace.saveOutcome.ok===true');
    // Inspect the actual Chrome-downloaded file through a file input. No fs,
    // in-memory writable, reconstructed ZIP or product save mock is used.
    await read(`(()=>{const input=document.createElement('input');input.id='x5DownloadedFile';input.type='file';input.hidden=true;document.body.appendChild(input);return true;})()`);
    const doc=await send('DOM.getDocument',{}),probe=await send('DOM.querySelector',{nodeId:doc.result.root.nodeId,selector:'#x5DownloadedFile'});
    let saved=null;const deadline=Date.now()+20000;
    while(Date.now()<deadline){
      await send('DOM.setFileInputFiles',{nodeId:probe.result.nodeId,files:[file]});
      saved=await read(`(async()=>{const f=document.querySelector('#x5DownloadedFile').files.item(0);if(!f||f.size===0)return null;const bytes=new Uint8Array(await f.arrayBuffer()),p=await GeometryProject.unpack(bytes,fflate),hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');return {name:f.name,size:f.size,hash,scene:p.scene,format:p.manifest.format,features:p.manifest.featureAttachments.records,projectId:p.manifest.projectId};})()`);
      if(saved)break;await sleep(100);
    }
    check('DOWNLOADED_GCANVAS '+f.width,!!saved&&saved.size>0&&saved.format==='geometry-canvas/21'&&saved.scene===before.world&&same(saved.features,before.features),saved);
    const generation=await call(async bid=>{const response=await fetch('/framing-template/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'framing-template-read/2',boundaryId:bid,template:GeometryFramingRecipes.RC_COLUMN_TEMPLATE})});return (await response.json()).generatorInvocations;},f.bid);
    await reload('P2056 actual downloaded project reopen');await observeWire();
    const oldToken=await read('ReferenceWorkspace.getProjectState().contextToken');
    await send('Page.setInterceptFileChooserDialog',{enabled:true});await ctl('#fileMenuBtn');await ctl('#btnOpenProject');
    const newDoc=await send('DOM.getDocument',{}),input=await send('DOM.querySelector',{nodeId:newDoc.result.root.nodeId,selector:'#projectFile'});
    await send('DOM.setFileInputFiles',{nodeId:input.result.nodeId,files:[file]});
    await wait('!ReferenceWorkspace.busy&&ReferenceWorkspace.context().provenance?.kind===\'file\'&&ReferenceWorkspace.getProjectState().contextToken!=='+JSON.stringify(oldToken));
    const opened=await snapshot();check('DOCUMENT_REOPEN_EXACT '+f.width,opened.world===before.world&&same(opened.features,before.features)&&await read('ReferenceWorkspace.context().id==='+JSON.stringify(f.projectId)),{project:opened.project,archive:saved.hash});
    const requests=await wire(),afterGeneration=await call(async bid=>{const r=await fetch('/framing-template/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'framing-template-read/2',boundaryId:bid,template:GeometryFramingRecipes.RC_COLUMN_TEMPLATE})});return (await r.json()).generatorInvocations;},f.bid);
    check('REOPEN_NO_REGEN '+f.width,requests.every(row=>row.url!=='/framing-template/preview')&&afterGeneration===generation&&await read('!FramingWorkspace.isOpen'),{generation,afterGeneration,requests});
    console.log('P2056_ARCHIVE '+JSON.stringify({width:f.width,file,bytes:saved.size,sha256:saved.hash,scope:'new document; same owned native service and Chrome process'}));
    await send('Page.setInterceptFileChooserDialog',{enabled:false});
  }

  console.log('=== P2056. X5 N1 明選柱來源、完整 G 骨架與真新面 ===');
  try{
    for(const width of [1400,390]){
      await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
      await reload('P2056 independent viewport fixture');const f=await fixture(width);await observeWire();
      check('OLD_V2_OWNER_AND_FRESH_FACE '+width,f.oldCommit.ok===true&&f.oldCommit.history_changed===true&&f.oldPreview.template.version===2&&f.bid!==1&&!f.occupied.includes(f.bid),{fresh:f.bid,occupied:f.occupied,oldToken:f.oldPreview.token});
      await enter(f);
      check('RC_ENTRY_ONE_SELECTOR_PER_COLUMN '+width,await read(`document.querySelector('[data-face-product-mode]').value==='framing-rc-column'&&document.querySelectorAll('[data-ft-field^="rc.c"]').length===1&&document.querySelector('[data-ft-field="rc.c${f.column}"]')?.tagName==='SELECT'&&document.querySelectorAll('.ft-scope').length===1`));
      check('RC_SOURCES_BLANK '+width,await read(`['on','panel','threshold','rc.c${f.column}'].every(name=>document.querySelector('[data-ft-field="'+name+'"]').value==='')&&!document.querySelector('[data-ft-field="materials"]').checked`));
      await fill(field('name'),'X5 明選柱 '+width);await choose(field('lengthAlong'),'v');const intent=await snapshot();await pinHistory();await ctl(action('save'));
      await wait(`ReferenceWorkspace.readFeatureAttachment(GeometryFramingRecipes.KIND)?.recipes.some(r=>r.name==='X5 明選柱 ${width}')`);
      check('SAVE_INTENT_ONE_HISTORY '+width,(await snapshot()).world===intent.world&&await historySingle());
      await sources(f);const before=await snapshot();await pinHistory();const first=await preview(),p=first.reply.preview;
      const expectedPin=await call(async id=>{const R=GeometryReconstructionData,record=ReferenceWorkspace.readFeatureAttachment(R.KIND).records.find(r=>r.id===id),digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(R.canonical(record)));return Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');},f.recordId);
      check('DIRECT_N1_PIN '+width,first.body.sources.rc.length===1&&same(first.body.sources.rc.at(0).adapter,golden.adapter)&&first.body.sources.rc.at(0).target==='c'+f.column&&first.body.sources.rc.at(0).recordFingerprint===expectedPin&&same(p.sources,first.body.sources)&&p.sources.rc.at(0).adapter.provenance.at(0).worldIdentity==='unproven');
      check('G_ALL_74_MEMBERS '+width,p.members.length===golden.memberCount&&golden.memberCount===74&&same(members(p.members),members(golden.members)),{actual:members(p.members),expected:members(golden.members)});
      const solids=p.members.map(m=>{const g=m.geometry,vertices=[];for(const i of [0,1])for(const j of [0,1])for(const k of [0,1])vertices.push([0,1,2].map(d=>g.origin.at(d)+i*g.length*g.axes.at(0).at(d)+j*g.A*g.axes.at(1).at(d)+k*g.B*g.axes.at(2).at(d)));return {rect:m.rect,bounds:[...[0,1,2].map(d=>Math.min(...vertices.map(v=>v.at(d)))),...[0,1,2].map(d=>Math.max(...vertices.map(v=>v.at(d))))],A:g.A,B:g.B,side:g.side};});
      check('NATIVE_R41_LAYER_VERTICES '+width,solids.every(s=>same(s.bounds,[s.rect.at(0),s.rect.at(1),2506,s.rect.at(2),s.rect.at(3),2539])&&s.A===27&&s.B===33&&s.side==='+n')&&p.supportComplete===true&&p.support.every(s=>s.supported===true),solids);
      const rows=await read(`[...document.querySelectorAll('[data-ft-member-row]')].map(row=>Array.from(row.cells,cell=>cell.textContent))`);
      check('VISIBLE_74_ROWS '+width,rows.length===74&&rows.every((row,i)=>row.at(1)===p.members.at(i).rect.join(', ')&&row.at(2)===String(p.members.at(i).length)&&row.at(3)===p.members.at(i).A+' × '+p.members.at(i).B)&&await read('document.querySelectorAll(\'[data-ft-member]\').length===74'));
      const layout=await read(`(()=>{const r=document.querySelector('[data-ft-workspace]'),b=r.getBoundingClientRect();return {width:b.width,scroll:r.scrollWidth,client:r.clientWidth,document:document.documentElement.scrollWidth,viewport:innerWidth};})()`);
      console.log('P2056_LAYOUT '+JSON.stringify({width,layout}));check('LAYOUT_FITS '+width,layout.width>0&&layout.width<=width&&layout.scroll<=layout.client+1&&layout.document<=width+1,layout);
      check('PREVIEW_ZERO '+width,same(await snapshot(),before)&&await historyUnchanged());
      await ctl(action('cancel'));await wait(phase('ready'));check('CANCEL_ZERO '+width,same(await snapshot(),before)&&await historyUnchanged()&&(await wire()).filter(row=>row.body?.cmd==='framing-template-cancel '+p.token+' '+first.reply.ownerKey).length===1);
      await sources(f);const second=await preview(),next=second.reply.preview;check('NEW_TOKEN_SAME_74 '+width,next.token!==p.token&&same(members(next.members),members(p.members)));
      await pinHistory();const searches=(await wire()).filter(row=>row.url==='/framing-template/preview').length;await ctl(action('confirm'));await wait(phase('committed'));const committed=await snapshot();
      const confirms=(await wire()).filter(row=>row.body?.cmd?.startsWith('framing-template-confirm ')),native=await read("apiRequest('engineering-read')");
      check('CONFIRM_ONE_HISTORY '+width,await historySingle()&&confirms.length===1&&confirms.at(0).body.cmd==='framing-template-confirm '+next.token+' '+second.reply.ownerKey&&confirms.at(0).reply.transaction_id===next.token&&native.definition_sha256===next.definitionFingerprint&&(await wire()).filter(row=>row.url==='/framing-template/preview').length===searches);
      check('FORMAL_RC_NO_ADOPTION_RECEIPT '+width,committed.world.includes('obstacles c'+f.column+' ')&&same(committed.features.find(r=>r.kind==='reconstruction-data'),before.features.find(r=>r.kind==='reconstruction-data'))&&committed.features.find(r=>r.kind==='reconstruction-data').value.records.every(r=>!Object.hasOwn(r,'receipt')));
      await ctl(action('close'));const beforeUndo=await snapshot();await ctl('#faceUndoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');const undone=await snapshot();
      console.log('P2056_HISTORY '+JSON.stringify({width,phaseLabels:{before:'確認前',committed:'確認後',beforeUndo:'復原前',undone:'復原後'},confirmationAndBeforeUndoAreIdentical:same(committed,beforeUndo),before,committed,beforeUndo,undone}));
      check('UNDO_WHOLE_COLUMN_GROUP '+width,undone.world===before.world&&same(undone.features,committed.features));
      await ctl('#faceRedoButton');await wait('!oc.busy&&!ReferenceWorkspace.busy');const redone=await snapshot();check('REDO_WHOLE_COLUMN_GROUP '+width,redone.world===committed.world&&same(redone.features,committed.features));
      if(width===390&&await read("document.body.classList.contains('drawer-right-open')"))await ctl('#workspaceToggleRight');await ctl('#workspaceBackButton');await wait('!oc.focus');
      await archive(f,redone);
    }
    check('NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions,{before:initialExceptions,after:exceptionCount()});
    console.log('P2056_SCOPE '+JSON.stringify({schema:'x5-rc-column-browser-scope/1',widths:[1400,390],input:'real N1 editor API fixture; tested selectors by trusted CDP',oracle:'literal original G constructor + independent checker, all 74 members',archive:'actual Chrome download, DOM file chooser and document reopen',unverified:['new native service / new Chrome process cold open','manual typing of N1 observations','physical touch / IME','anchorage or structural safety']}));
  }finally{
    await read(`(()=>{if(window.__x5Wire){window.fetch=window.__x5Wire.original;delete window.__x5Wire;}if(Object.hasOwn(window,'__x5OriginalSavePicker')){window.showSaveFilePicker=window.__x5OriginalSavePicker;delete window.__x5OriginalSavePicker;}document.querySelector('#x5DownloadedFile')?.remove();delete window.__x5History;return true;})()`);
    await send('Page.setInterceptFileChooserDialog',{enabled:false});await send('Browser.setDownloadBehavior',{behavior:'default'});await send('Emulation.setDeviceMetricsOverride',{width:1382,height:804,deviceScaleFactor:1,mobile:false});
  }
};
