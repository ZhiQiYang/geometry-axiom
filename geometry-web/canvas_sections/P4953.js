/* Y3 / #495. UNRUN Chromium acceptance draft for the isolated canvas runner.
 * A real HTTP/native caller creates the R03 candidate WITHOUT a browser host
 * lease. This is explicit cross-client fixture injection, not a normal UI route
 * to opening two exclusive workspaces. Engineering entry/edit/preview/retry and
 * its own cancellation use trusted CDP Input. No product function, candidate,
 * response, World or history is substituted. The fetch observer forwards the
 * original arguments and Response; it reads clones only and is restored below.
 */
'use strict';

module.exports = async helpers => {
  const {send, eval_, sleep, click, waitForUI, expectNativeDialog, makeCheck, exceptionCount} = helpers;
  console.log('=== P4953. Y3 工程預覽顯示原候選歸屬、保留草稿並可重試 ===');
  const check = makeCheck({prefix:'P4953 ', throwOnFail:true});
  const initialExceptions = exceptionCount();
  const read = async expression => {
    const value = await eval_(expression);
    if (value?.__err) throw Error('P4953 browser evaluation: '+value.__err);
    return value;
  };
  const wait = expression => waitForUI(expression, 15000);
  const field = name => '[data-ew-field='+JSON.stringify('material.'+name)+']';
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const isSettlement = row => /(?:confirm|cancel)/.test(row.body?.cmd || '');
  async function key(name, code, vk, modifiers=0) {
    for (const type of ['keyDown','keyUp'])
      await send('Input.dispatchKeyEvent', {type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  }
  async function ctl(selector) {
    await wait(`!!document.querySelector(${JSON.stringify(selector)})`);
    const point = await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:'center'});if(e.disabled||e.closest('fieldset[disabled],[inert]'))return null;const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);return r.width>0&&r.height>0&&h&&(h===e||e.contains(h))?{x,y}:null;})()`);
    if (!point) throw Error('P4953 control absent, disabled or obscured: '+selector);
    await click(point.x, point.y); await sleep(80);
  }
  async function fill(selector, value) {
    await ctl(selector); await key('a','KeyA',65,2);
    await send('Input.insertText', {text:String(value)}); await sleep(80);
    if (!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))
      throw Error('P4953 trusted input did not retain text: '+selector);
  }
  const wire = () => read('window.__y3CanvasP4953.ui');
  const fixtureWire = () => read('window.__y3CanvasP4953.fixture');
  const draft = () => read(`({saved:ReferenceWorkspace.getEngineeringDrafts(),fields:Object.fromEntries([...document.querySelectorAll('#ewWorkspace [data-ew-field^="material."]')].map(e=>[e.dataset.ewField,e.value]))})`);
  const snapshot = () => read(`(async()=>{const result={};for(const cmd of ['dump','identity-read','newid','engineering-read']){const r=await apiRequest(cmd);if(!r.ok)throw Error('P4953 observation failed: '+JSON.stringify(r));result[cmd]=r;}return {...result,project:ReferenceWorkspace.getProjectState(),drafts:ReferenceWorkspace.getEngineeringDrafts()};})()`);
  const pinHistory = () => read(`(()=>{const h=ReferenceWorkspace.history;window.__y3CanvasP4953.history={undo:h.undo.slice(),redo:h.redo.slice(),limit:h.limit,frame:h.frame,group:h.group};return true;})()`);
  const unchangedHistory = () => read(`(()=>{const h=ReferenceWorkspace.history,b=window.__y3CanvasP4953.history,equal=(a,z)=>a.length===z.length&&a.every((entry,i)=>entry===z[i]);return h.limit===b.limit&&h.frame===b.frame&&h.group===b.group&&equal(h.undo,b.undo)&&equal(h.redo,b.redo);})()`);
  const status = () => read(`(()=>{const e=document.querySelector('#ewStatus'),r=e.getBoundingClientRect(),s=getComputedStyle(e),range=document.createRange();range.selectNodeContents(e);const boxes=[...range.getClientRects()],hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {text:e.textContent,kind:e.dataset.kind,role:e.getAttribute('role'),visible:s.display!=='none'&&s.visibility==='visible'&&Number(s.opacity)>0&&r.width>0&&r.height>0&&boxes.length>0&&boxes.every(b=>b.left>=0&&b.right<=innerWidth+1&&b.top>=0&&b.bottom<=innerHeight+1)&&!!hit&&(hit===e||e.contains(hit)),rect:{x:r.x,y:r.y,width:r.width,height:r.height},viewport:{width:innerWidth,height:innerHeight}};})()`);
  // The fixture uses the original fetch, bypassing the UI observer but logging
  // its own original replies. It deliberately never invokes beginTimberPreview.
  const external = (url, body) => read(`(async()=>{const p=window.__y3CanvasP4953,body=${JSON.stringify(body)},url=${JSON.stringify(url)},response=await p.originalFetch.call(window,url,{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion},body:JSON.stringify(body),signal:AbortSignal.timeout(30000)});checkApiSession(response);const reply=await response.json();p.fixture.push({actor:'external-native-fixture',url,body,httpStatus:response.status,reply});if(!response.ok)throw Error('P4953 fixture HTTP '+response.status);return reply;})()`);
  const externalCommand = command => external('/api', {cmd:command});
  async function acquireForeignOwner() {
    const source = await external('/framing-template/read', {schema:'framing-template-read/1',boundaryId:1});
    if (!source.ok) throw Error('P4953 external R03 source: '+JSON.stringify(source));
    const reply = await external('/framing-template/preview', {
      schema:'framing-template-generate/1', expectedRevision:source.revision,
      contextKey:source.contextKey, definitionFingerprint:source.definitionFingerprint,
      boundaryId:1, on:1,
      template:{id:'flat-ceiling',version:1,policyFingerprint:'21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'},
      parameters:{panelWidth:915,panelLength:1830,gap:2,timberWidth:27,timberDepth:33,maxSecondarySpacing:367},
      sources:{panel:{id:'y3-canvas-board',version:1},threshold:{parameterId:90,fieldId:1}},
      layout:{corner:'min-min',lengthAlong:'v'}, material:{boundary:'rc',timber:'literal'}
    });
    if (!reply.ok || !reply.preview?.valid || !Number.isInteger(reply.preview.token) || !reply.ownerKey)
      throw Error('P4953 external R03 did not create a real candidate: '+JSON.stringify(reply));
    return reply;
  }
  async function editDraft(label) {
    await ctl('#fileMenuBtn'); await ctl('#btnEngineeringSpecs');
    await wait("document.querySelector('#ewWorkspace')?.open&&!document.querySelector('#ewPreview')?.disabled");
    await ctl('#ewWorkspace .ew-nav [data-ew-section="materials"]');
    // If another isolated section left a material draft, discard it through
    // its real UI before this case's baseline; never mutate private state.
    if (await read("!!document.querySelector('#ewWorkspace [data-ew-discard=\"material\"]')")) {
      await expectNativeDialog(()=>ctl('#ewWorkspace [data-ew-discard="material"]'), {
        message:'捨棄這份未發布草稿？已發布版本與工程不會改變。',accept:true});
      await wait("!document.querySelector('#ewWorkspace [data-ew-discard=\"material\"]')");
    }
    await ctl('#ewWorkspace [data-ew-new-material="panel"]');
    await fill(field('name'),'Y3 待處理提示 '+label);
    await fill(field('width'),'913'); await fill(field('length'),'1827'); await fill(field('thickness'),'6');
    await wait(`ReferenceWorkspace.getEngineeringDrafts().some(r=>r.id==='engineering-workspace-material'&&r.data.name===${JSON.stringify('Y3 待處理提示 '+label)}&&String(r.data.width)==='913'&&String(r.data.length)==='1827')`);
  }
  const originalSize = await read("(()=>{if(window.__y3CanvasP4953)throw Error('P4953 observer already exists');return {width:innerWidth,height:innerHeight};})()");
  let foreignOwner = null, ownEngineeringToken = null, failure = null;
  const cleanupErrors = [];
  try {
    await send('Emulation.setDeviceMetricsOverride', {width:1400,height:1000,deviceScaleFactor:1,mobile:false});
    // Real native fixture seeding, explicitly outside the tested UI workflow.
    // Its legitimate formal writes precede every zero-write/history baseline.
    await read(`(async()=>{resetSceneFocus();await setView3(false);for(const cmd of ['reset','line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000']){const r=await apiRequest(cmd);if(!r.ok)throw Error('P4953 seed: '+JSON.stringify(r));}const revision=(await apiRequest('engineering-read')).revision,response=await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[{op:'publish-material',value:{id:'y3-canvas-board',version:1,name:'Y3 原生來源板材',kind:'panel',width:915,length:1830,thickness:'6'}},{op:'put-parameter',value:{id:90,name:'Y3 原生承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})});checkApiSession(response);const p=await response.json();if(!response.ok||!p.ok||!p.preview?.valid)throw Error('P4953 seed preview: '+JSON.stringify(p));const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error('P4953 seed confirm: '+JSON.stringify(c));await renderObjects();})()`);
    await read(`(()=>{const p=window.__y3CanvasP4953={originalFetch:window.fetch,ui:[],fixture:[],input:[]};p.observeInput=event=>{const e=event.target;if(!e?.closest?.('#ewWorkspace,#fileMenuBtn,#btnEngineeringSpecs'))return;const button=e.closest('button');p.input.push({type:event.type,trusted:event.isTrusted,id:button?.id||e.id,field:e.dataset?.ewField||null,section:button?.dataset.ewSection||null,newMaterial:button?.dataset.ewNewMaterial||null});};document.addEventListener('click',p.observeInput,true);document.addEventListener('input',p.observeInput,true);window.fetch=async(...args)=>{const req=new Request(...args),url=new URL(req.url),body=req.method==='POST'?await req.clone().json().catch(()=>null):null,watched=req.method==='POST'&&(url.pathname==='/api'||url.pathname==='/engineering/preview'||url.pathname.startsWith('/framing-template/')),row={actor:'production-browser',url:url.pathname,body};if(watched)p.ui.push(row);const response=await p.originalFetch.apply(window,args);if(watched){row.httpStatus=response.status;row.reply=await response.clone().json().catch(()=>null);}return response;};return true;})()`);
    for (const size of [{label:'WIDE',width:1400,height:1000,mobile:false},{label:'NARROW',width:390,height:844,mobile:true}]) {
      await send('Emulation.setDeviceMetricsOverride', {width:size.width,height:size.height,deviceScaleFactor:1,mobile:size.mobile});
      const fixtureStart = (await fixtureWire()).length;
      foreignOwner = await acquireForeignOwner();
      check(size.label+'_REAL_EXTERNAL_OWNER_WITHOUT_BROWSER_LEASE', await read("(()=>{try{ReferenceWorkspace.assertEditable();return !FramingWorkspace.pending;}catch(_){return false;}})()"));
      const uiStart = (await wire()).length;
      const inputStart = await read('window.__y3CanvasP4953.input.length');
      await editDraft(size.label);
      const editedInput = await read(`window.__y3CanvasP4953.input.slice(${inputStart})`);
      check(size.label+'_TRUSTED_ENTRY_AND_DRAFT_EDIT', ['fileMenuBtn','btnEngineeringSpecs'].every(id=>editedInput.some(e=>e.type==='click'&&e.id===id&&e.trusted))&&editedInput.some(e=>e.type==='click'&&e.section==='materials'&&e.trusted)&&editedInput.some(e=>e.type==='click'&&e.newMaterial==='panel'&&e.trusted)&&['name','width','length','thickness'].every(name=>editedInput.some(e=>e.type==='input'&&e.field==='material.'+name&&e.trusted)));
      // Draft editing legitimately updates project metadata. Only subsequent
      // rejected preview, exact cleanup and retry/cancel are zero-write claims.
      const beforeDraft = await draft(), before = await snapshot(); await pinHistory();
      await ctl('#ewPreview');
      await wait(`window.__y3CanvasP4953.ui.slice(${uiStart}).some(r=>r.url==='/engineering/preview'&&r.reply)&&!document.querySelector('#ewPreview').disabled`);
      const rejectedRows = (await wire()).slice(uiStart);
      const rejected = rejectedRows.filter(r=>r.url==='/engineering/preview');
      check(size.label+'_NATIVE_PENDING_OWNER', rejected.length===1&&rejected[0].reply.ok===false&&rejected[0].reply.code==='PENDING'&&rejected[0].reply.pendingOwner==='framing-template'&&!rejected[0].reply.preview);
      const shown = await status();
      check(size.label+'_ACTIONABLE_STATUS_VISIBLE', shown.viewport.width===size.width&&shown.viewport.height===size.height&&shown.visible&&shown.role==='status'&&shown.kind==='error'&&shown.text===rejected[0].reply.error&&shown.text.includes('平釘天花骨架')&&shown.text.includes('確認')&&shown.text.includes('取消')&&shown.text.includes('原操作'));
      check(size.label+'_REJECTION_PRESERVES_DRAFT', same(beforeDraft,await draft())&&await read("!document.querySelector('#ewPreview').hidden&&document.querySelector('#ewConfirm').hidden&&document.querySelector('#ewCancelPreview').hidden"));
      check(size.label+'_NO_FOREIGN_SETTLEMENT', !rejectedRows.some(isSettlement));
      check(size.label+'_REJECTION_ZERO_WRITE', same(before,await snapshot())&&await unchangedHistory());

      const original = foreignOwner;
      const released = await externalCommand('framing-template-cancel '+original.preview.token+' '+original.ownerKey);
      check(size.label+'_ORIGINAL_EXACT_CANCEL_SUCCEEDS', released.ok===true&&released.cancelled===true&&released.history_changed===false);
      foreignOwner = null;
      check(size.label+'_EXTERNAL_CANCEL_ZERO_WRITE', same(before,await snapshot())&&await unchangedHistory()&&same(beforeDraft,await draft()));

      const retryStart = (await wire()).length;
      await ctl('#ewPreview');
      await wait(`window.__y3CanvasP4953.ui.slice(${retryStart}).some(r=>r.url==='/engineering/preview'&&r.reply)&&!document.querySelector('#ewCancelPreview').hidden&&!document.querySelector('#ewPreview').disabled`);
      const retried = (await wire()).slice(retryStart).filter(r=>r.url==='/engineering/preview');
      const accepted = retried[0]?.reply;
      ownEngineeringToken = accepted?.preview?.token ?? null;
      check(size.label+'_RETRY_CREATES_OWN_NATIVE_CANDIDATE', retried.length===1&&accepted.ok===true&&accepted.preview?.valid===true&&Number.isInteger(ownEngineeringToken)&&ownEngineeringToken!==original.preview.token);
      check(size.label+'_RETRY_USES_RETAINED_FORM', retried[0].body.operations.some(op=>op.op==='publish-material'&&op.value.name==='Y3 待處理提示 '+size.label&&op.value.width===913&&op.value.length===1827)&&same(beforeDraft,await draft()));
      await ctl('#ewCancelPreview');
      await wait(`window.__y3CanvasP4953.ui.slice(${retryStart}).some(r=>r.body?.cmd===${JSON.stringify('engineering-cancel ')}+${ownEngineeringToken}&&r.reply)&&!document.querySelector('#ewPreview').hidden&&document.querySelector('#ewCancelPreview').hidden`);
      const testedRows = (await wire()).slice(uiStart), settlements = testedRows.filter(isSettlement);
      check(size.label+'_UI_CANCELS_ONLY_OWN_CANDIDATE', settlements.length===1&&settlements[0].body.cmd==='engineering-cancel '+ownEngineeringToken&&settlements[0].reply.ok===true&&settlements[0].reply.cancelled===true);
      ownEngineeringToken = null;
      check(size.label+'_UI_CANCEL_ZERO_WRITE_AND_DRAFT_RETAINED', same(before,await snapshot())&&await unchangedHistory()&&same(beforeDraft,await draft()));
      const input = await read(`window.__y3CanvasP4953.input.slice(${inputStart})`);
      check(size.label+'_TRUSTED_PREVIEW_RETRY_CANCEL', input.filter(e=>e.type==='click'&&e.id==='ewPreview'&&e.trusted).length===2&&input.some(e=>e.type==='click'&&e.id==='ewCancelPreview'&&e.trusted));
      console.log('P4953_EVIDENCE '+JSON.stringify({label:size.label,viewport:{width:size.width,height:size.height},status:shown,draftBefore:beforeDraft,draftAfter:await draft(),externalRequests:(await fixtureWire()).slice(fixtureStart),uiRequests:testedRows.filter(r=>r.url==='/engineering/preview'||isSettlement(r)),trustedInput:input,formalAndHistoryUnchanged:true}));
      await ctl('#ewClose'); await wait("!document.querySelector('#ewWorkspace').open");
    }
    check('NO_EXCEPTIONS', exceptionCount()===initialExceptions);
    console.log('P4953_SCOPE '+JSON.stringify({schema:'y3-pending-owner-browser-scope/1',widths:[1400,390],trustedUI:['engineering-menu-entry','material-draft-edit','preview-refusal','same-draft-preview-retry','own-candidate-cancel'],fixtureInjection:'real same-origin HTTP/native R03 caller retaining token+ownerKey outside the current browser host lease; seed and original-owner cancel are not UI claims',observation:'fetch forwards original args and Response; clone-only recording plus passive trusted input listeners; finally restored',zeroWriteBaseline:'after legitimate UI draft edits; compare formal World/identity/newid/engineering/project/drafts and history entry identities/cursor',notCovered:['normal UI route to two exclusive owners','two physical browser clients','R11/R17/PF6 visible messages','lost response','service restart','physical touch or physical IME','all cross-feature interleavings']}));
  } catch (error) {
    failure = error;
  } finally {
    // Failure cleanup uses only a known exact fixture capability. It is not
    // counted as the UI cancellation under test and never resets the World.
    if (foreignOwner) {
      try { const r=await externalCommand('framing-template-cancel '+foreignOwner.preview.token+' '+foreignOwner.ownerKey);if(!r.ok||r.cancelled!==true)cleanupErrors.push('external owner cleanup not confirmed: '+JSON.stringify(r)); }
      catch (error) { cleanupErrors.push(String(error)); }
    }
    if (ownEngineeringToken) {
      try { const r=await externalCommand('engineering-cancel '+ownEngineeringToken);if(!r.ok||r.cancelled!==true)cleanupErrors.push('engineering cleanup not confirmed: '+JSON.stringify(r)); }
      catch (error) { cleanupErrors.push(String(error)); }
    }
    try { await read(`(()=>{const p=window.__y3CanvasP4953;if(p){window.fetch=p.originalFetch;document.removeEventListener('click',p.observeInput,true);document.removeEventListener('input',p.observeInput,true);}delete window.__y3CanvasP4953;return true;})()`); }
    catch (error) { cleanupErrors.push(String(error)); }
    try { await send('Emulation.setDeviceMetricsOverride',{width:originalSize.width,height:originalSize.height,deviceScaleFactor:1,mobile:false}); }
    catch (error) { cleanupErrors.push(String(error)); }
    if (cleanupErrors.length) console.error('P4953_CLEANUP_FAILURE '+JSON.stringify(cleanupErrors));
  }
  if (failure) throw failure;
  if (cleanupErrors.length) throw Error('P4953 cleanup was not fully confirmed');
};
