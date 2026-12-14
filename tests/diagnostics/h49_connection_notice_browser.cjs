/* H4-9 B3 author diagnostic (real Chromium). Not a registered browser section or CI evidence;
 * the CI-level pin is N9_* in tests/test_pf5_space_face.js.
 *
 * While the connection is blocked the reconnect notice joins the topmost modal dialog. Dialogs
 * close in many ways (own button, Esc/cancel, programmatic close(), close()+remove(), remove()
 * alone). This walk blocks the connection with a real offline network, closes the host each way
 * and requires: the notice is still in the document, 「重新連線」 can be hit, and recovery works
 * without a reload. At narrow widths the notice must not cover the host's own close control.
 *
 * Fixture preparation (scene lines, focus) is explicit page.evaluate; every action under test is
 * real mouse/keyboard input. Run against a service this run owns, at BOTH sizes:
 *   APP_URL=http://127.0.0.1:PORT/ VW=1400 VH=900 node tests/diagnostics/h49_connection_notice_browser.cjs --out DIR
 *   APP_URL=http://127.0.0.1:PORT/ VW=390  VH=844 node tests/diagnostics/h49_connection_notice_browser.cjs --out DIR
 * ONLY=datum,esc,stack,chooser,chooser-esc,room,room-esc,space limits the cases. GEOMETRY_CHROME may select a binary.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {chromium}=require('playwright');
const URL_=process.env.APP_URL;if(!URL_)throw Error('APP_URL is required (a service owned by this run)');
const VW=Number(process.env.VW||1400),VH=Number(process.env.VH||900);
const outAt=process.argv.indexOf('--out'),OUT=path.resolve(outAt>=0?process.argv[outAt+1]:path.join(os.tmpdir(),'h49-connection-notice'));
const ONLY=(process.env.ONLY||'').split(',').filter(Boolean),wanted=name=>!ONLY.length||ONLY.includes(name);
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const R={viewport:[VW,VH],url:URL_,checks:[],cases:{}};
const check=(code,pass,evidence={})=>{R.checks.push({code,pass:!!pass,...evidence});console.log((pass?'PASS ':'FAIL ')+code+' '+JSON.stringify(evidence).slice(0,360));return !!pass;};
let page,cdp;
const offline=on=>cdp.send('Network.emulateNetworkConditions',{offline:on,latency:0,downloadThroughput:-1,uploadThroughput:-1});
const until=async(expression,ms=30000)=>{const end=Date.now()+ms;while(Date.now()<end){if(await page.evaluate(expression).catch(()=>false))return true;await delay(150);}return false;};
// Where the notice is and whether a real click at the retry button's centre lands on it.
const notice=()=>page.evaluate(()=>{
  const n=document.getElementById('connectionNotice'),b=document.getElementById('connectionRetry');
  const modals=[...document.querySelectorAll('dialog[open]')].filter(d=>d.matches(':modal')).map(d=>d.id||d.className);
  if(!n||!b)return {inDocument:false,modals,phase:connection.phase};
  const r=b.getBoundingClientRect(),h=r.width?document.elementFromPoint(r.left+r.width/2,r.top+r.height/2):null;
  return {inDocument:n.isConnected&&b.isConnected,parent:n.parentElement.id||n.parentElement.className||n.parentElement.tagName,hidden:n.hidden,retryHidden:b.hidden,
    retryHit:!!h&&b.contains(h),hit:h?h.tagName+'#'+h.id:null,retryFocused:document.activeElement===b,modals,phase:connection.phase,
    rect:(q=>[q.left,q.top,q.width,q.height].map(Math.round))(n.getBoundingClientRect())};
});
// Is this control of the host reachable by a real click (in view after scrolling its own scroller, not covered)?
const reachable=selector=>page.evaluate(s=>{
  const e=document.querySelector(s);if(!e)return {present:false};
  e.scrollIntoView({block:'nearest'});
  const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,h=document.elementFromPoint(x,y),n=document.getElementById('connectionNotice');
  return {present:true,hit:!!h&&e.contains(h),coveredByNotice:!!h&&!!n&&n.contains(h),at:h?h.tagName+'#'+h.id:null,rect:[r.left,r.top,r.width,r.height].map(Math.round),disabled:e.disabled===true};
},selector);
async function click(selector){
  const box=await page.evaluate(s=>{const e=document.querySelector(s);if(!e)return null;e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2};},selector);
  if(!box)throw Error('missing '+selector);
  await page.mouse.click(box.x,box.y);await delay(250);
}
async function type(selector,text){await click(selector);await page.keyboard.press('Control+A');await page.keyboard.type(String(text));}
async function shot(name){fs.mkdirSync(path.join(OUT,'screens'),{recursive:true});await page.screenshot({path:path.join(OUT,'screens',`${VW}-${name}.png`)});}
async function fixture(lines,face=null){
  await offline(false);
  await page.evaluate(async({lines,face})=>{
    for(const d of document.querySelectorAll('dialog[open]')){d.close();if(d.matches('#datum-manager,#guide-editor,.reference-impact,#gridDraftChooser'))d.remove();}
    if(connection.phase!=='ready')await recoverConnection();
    resetSceneFocus();await setView3(false);closePanels();
    for(const command of ['reset',...lines.map(l=>'line '+l)]){const r=await apiRequest(command);if(!r.ok)throw Error(command+' '+JSON.stringify(r));}
    await renderObjects();if(face!==null)await enterFocus('face',face);
  },{lines,face});
  await until("connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy");await delay(300);
  await lessons();
}
// First-use teaching cards sit over the canvas; dismiss them like a user would have earlier.
async function lessons(){
  for(let i=0;i<4;i++){const dismiss=await page.evaluate(()=>{const b=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='知道了'&&e.getClientRects().length)||document.querySelector('.guidance-dismiss');if(!b||!b.getClientRects().length)return false;b.click();return true;});if(!dismiss)break;await delay(150);}
}
// After the host is gone: the notice must be in the document, on the page or in a still-open modal, and hittable.
async function survives(prefix,expectParent){
  await delay(400);const state=await notice();
  check(prefix+'_NOTICE_SURVIVES',state.inDocument&&!state.hidden&&state.phase!=='ready',state);
  check(prefix+'_RETRY_HITTABLE',state.inDocument&&!state.retryHidden&&state.retryHit,state);
  if(expectParent)check(prefix+'_NOTICE_HOST',state.parent===expectParent,{parent:state.parent,expected:expectParent,modals:state.modals});
  return state;
}
async function recover(prefix,{keyboard=false}={}){
  await offline(false);
  const before=await notice();
  if(keyboard)await page.keyboard.press('Enter');
  else if(before.inDocument&&before.retryHit)await click('#connectionRetry');
  const ready=await until("connection.phase==='ready'",25000);
  const after=await page.evaluate(()=>{let call='ok';try{showConnectionState();}catch(e){call=String(e);}
    const n=document.getElementById('connectionNotice');
    return {phase:connection.phase,call,appInert:document.getElementById('app').inert,blocked:document.body.classList.contains('connection-blocked'),
      noticeInDocument:!!n&&n.isConnected,noticeHidden:n?n.hidden:null,parent:n?.parentElement?.tagName||null,hostClassLeft:document.querySelectorAll('.connection-notice-host').length};});
  check(prefix+'_RECOVERS_WITHOUT_RELOAD',ready&&after.phase==='ready'&&after.call==='ok'&&!after.appInert&&!after.blocked&&after.noticeInDocument&&after.noticeHidden===true&&after.parent==='BODY'&&after.hostClassLeft===0,{ready,...after});
}
const narrow=()=>VW<=900;
// Same native preparation as project_audit_test.js: a local guide with one timber on it, so moving the guide needs an impact confirmation.
const LOCAL=['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','timber 90 20 33 role boundary','place 90 on 1 at-face e0 +u +n',
  'timber 91 20 33 role boundary','place 91 on 1 at-face e2 +u +n','spec local_x 1000','spec moved_x 1200','guide 0 1 v spec:local_x',
  'timber 0 27 33 role custom priority 7','place 0 on 1 at-line guide 0 through 600 +v +n'];
async function roomCase(esc){
  const P=esc?'ROOM_ESC':'ROOM';
    await fixture([]);
    const pdf=fs.readFileSync(path.join(__dirname,'../fixtures/issue77-two-rooms.pdf')).toString('base64');
    await page.evaluate(async base64=>{
      const created=await api('line boundary 1 outline 1000,1000 5000,1000 5000,4000 1000,4000');if(!created.ok)throw new Error(created.error);
      await renderObjects();
      const bytes=Uint8Array.from(atob(base64),ch=>ch.charCodeAt(0));
      const source=await ReferenceWorkspace.sourceFromFile(new File([bytes],'issue77-two-rooms.pdf',{type:'application/pdf'}));
      ReferenceWorkspace.context().sources.set(source.meta.id,source);
      const sheet={id:crypto.randomUUID(),sourceId:source.meta.id,page:1,imgW:600,imgH:400,crop:[0,0,600,400],mmPerPx:20,x:0,y:0,rot:0,opacity:.5,locked:false,
        calibration:{points:[[50,300],[250,300]],distanceMm:4000,inputValue:4000,inputUnit:'mm'},reviewRequired:false,records:[]};
      await ReferenceWorkspace.preparePage(sheet,source);ReferenceWorkspace.addPage(1,sheet);
      await enterFocus('face',1);fiShowTab('underlay');
    },pdf);
    const rightDrawer=async open=>{if(await page.evaluate(want=>innerWidth<=900&&document.body.classList.contains('drawer-right-open')!==want,open))await page.evaluate(()=>document.getElementById('workspaceToggleRight').click());await delay(300);};
    await delay(500);await lessons();
    await rightDrawer(true);await until("!!document.getElementById('roomNew')");
    await page.evaluate(()=>document.getElementById('roomNew').click());
    await until("RoomCollectionWorkspace.controller.state().rooms.length===1",20000);
    await page.evaluate(()=>document.getElementById('roomNew').click());await delay(400);await rightDrawer(false);
    await page.evaluate(()=>{document.getElementById('faceSnapToggle').checked=false;feFit([0,0,12000,8000]);});
    for(const point of [[6600,1000],[10600,1000],[10600,4000],[6600,4000]]){
      const at=await page.evaluate(([x,y])=>{const r=document.getElementById('faceEditorSvg').getBoundingClientRect();return {x:r.left+x*fe.zoom+fe.panX,y:r.top+y*fe.zoom+fe.panY};},point);
      await page.mouse.click(at.x,at.y);await delay(120);
    }
    const drafted=await page.evaluate(()=>fe.draft?.pts?.length||0);await shot(P.toLowerCase()+'-drafted');
    await page.evaluate(()=>document.getElementById('faceDraftFinish').click());
    const open=await until("!!document.querySelector('dialog[open] #roomConfirm')",20000);
    if(!check(P+'_CONFIRM_DIALOG_OPEN',drafted===4&&open,{drafted,open}))return;
    await offline(true);
    if(esc)await page.keyboard.press('Escape');else await click('#roomCancel');
    const blocked=await until("connection.phase==='error'",60000);
    const gone=await until("!document.getElementById('roomConfirm')",20000);
    check(P+'_DIALOG_CLOSED_ITSELF',blocked&&gone,{blocked,gone});
    await survives(P,'app-shell-host');await shot(P.toLowerCase()+'-after-close');
    await recover(P);
}
const cases={
  // dialog.close(); dialog.remove() from the dialog's own 關閉 button.
  async datum(){
    await fixture([]);
    await page.evaluate(()=>document.getElementById('btnDatums').click());await until("!!document.querySelector('#datum-manager[open] #datum-spec-name')");await delay(600);
    await type('#datum-spec-name','h1');await type('#datum-spec-value','100');
    await offline(true);
    await click('#datum-spec-form button[type=submit]');
    const blocked=await until("connection.phase==='error'",60000);await delay(400);
    const inside=await notice();await shot('datum-blocked');
    check('DATUM_BLOCKED_NOTICE_IN_HOST',blocked&&inside.parent==='datum-manager'&&inside.retryHit,inside);
    const close=await reachable('#datum-close');
    check('DATUM_HOST_CLOSE_NOT_COVERED',close.present&&close.hit&&!close.coveredByNotice,close);
    await click('#datum-close');
    check('DATUM_HOST_REMOVED',await page.evaluate(()=>!document.getElementById('datum-manager')),{});
    await survives('DATUM_CLOSE','app-shell-host');await shot('datum-after-close');
    await recover('DATUM_CLOSE');
  },
  // Esc with focus on 「重新連線」: cancel -> close() -> remove(); focus must come back to the retry button.
  async esc(){
    await fixture([]);
    await page.evaluate(()=>document.getElementById('btnDatums').click());await until("!!document.querySelector('#datum-manager[open] #datum-spec-name')");await delay(600);
    await type('#datum-spec-name','h2');await type('#datum-spec-value','200');
    await offline(true);
    await click('#datum-spec-form button[type=submit]');
    await until("connection.phase==='error'",60000);await delay(400);
    await page.evaluate(()=>document.getElementById('connectionRetry')?.focus());
    await page.keyboard.press('Escape');await delay(400);
    check('ESC_HOST_REMOVED',await page.evaluate(()=>!document.getElementById('datum-manager')),{});
    const state=await survives('ESC','app-shell-host');
    check('ESC_FOCUS_RETURNS_TO_RETRY',state.retryFocused===true,{retryFocused:state.retryFocused});
    await recover('ESC',{keyboard:true});
  },
  // Two modals: reference-impact over guide-editor. A failed confirm closes and removes the impact
  // dialog by itself; the notice must fall back to the next modal, then to the page.
  async stack(){
    await fixture(LOCAL,1);
    if(await page.evaluate(()=>innerWidth<=900&&!document.body.classList.contains('drawer-left-open')&&!!document.getElementById('workspaceToggleLeft')))await page.evaluate(()=>document.getElementById('workspaceToggleLeft').click());
    await until("!!document.querySelector('[data-edit-guide=\"0\"]')");await delay(300);
    await page.evaluate(()=>document.querySelector('[data-edit-guide="0"]').click());
    await until("!!document.querySelector('#guide-editor[open]')");
    await type('#guide-editor-expression','spec:moved_x');
    await click('#guide-editor-apply');
    const impact=await until("!!document.querySelector('.reference-impact[open] #impact-confirm')&&!document.getElementById('impact-confirm').disabled",20000);
    check('STACK_IMPACT_OVER_EDITOR',impact&&(await notice()).modals.join(',')==='guide-editor,reference-impact',{modals:(await notice()).modals});
    await offline(true);
    await click('#impact-confirm');
    const blocked=await until("connection.phase==='error'",60000);
    const gone=await until("!document.querySelector('.reference-impact')",20000);await delay(400);
    check('STACK_IMPACT_CLOSED_ITSELF',blocked&&gone,{blocked,gone});
    await survives('STACK_IMPACT_GONE','guide-editor');await shot('stack-impact-gone');
    const close=await reachable('#guide-editor-close');
    check('STACK_EDITOR_CLOSE_NOT_COVERED',close.present&&close.hit&&!close.coveredByNotice,close);
    await until("!document.getElementById('guide-editor-close')?.disabled",20000);
    await click('#guide-editor-close');
    check('STACK_EDITOR_REMOVED',await page.evaluate(()=>!document.getElementById('guide-editor')),{});
    await survives('STACK_EDITOR_GONE','app-shell-host');
    await recover('STACK');
  },
  // gridDraftChooser: its buttons close()+remove(); Esc only remove()s (no close()).
  async chooser(){await chooserCase(false);},
  async 'chooser-esc'(){await chooserCase(true);},
  // 房間集合確認框: 取消 (button or Esc) first withdraws the native preview; when that request
  // fails the connection blocks while the dialog is still open, and its own finally block
  // then closes and removes it. (確認套用 removes the dialog before it sends anything.)
  // Same preparation as tests/test_issue77_browser.js (shared source page, one associated room).
  async room(){await roomCase(false);},
  async 'room-esc'(){await roomCase(true);},
  // A persistent dialog that closes without being removed (空間建模); at narrow widths its 返回畫布 must stay reachable.
  async space(){
    await fixture([]);
    await page.evaluate(()=>SpaceModelWorkspace.openExample());
    await until("document.querySelector('#smWorkspace').open&&SpaceModelWorkspace.snapshot().phase==='ready'");await delay(500);
    await offline(true);
    await page.evaluate(()=>{void apiRequest('objects');});   // fixture: any read failing while this dialog is open
    const blocked=await until("connection.phase==='error'",60000);await delay(400);
    const inside=await notice();await shot('space-blocked');
    check('SPACE_BLOCKED_NOTICE_IN_HOST',blocked&&inside.parent==='smWorkspace'&&inside.retryHit,inside);
    const close=await reachable('#smClose');
    check('SPACE_HOST_CLOSE_NOT_COVERED',close.present&&close.hit&&!close.coveredByNotice,close);
    await click('#smClose');
    check('SPACE_HOST_CLOSED',await page.evaluate(()=>!document.getElementById('smWorkspace').open),{});
    await survives('SPACE_CLOSE','app-shell-host');
    await recover('SPACE_CLOSE');
  },
};
async function chooserCase(esc){
  const P=esc?'CHOOSER_ESC':'CHOOSER';
  await fixture([]);
  // One unfinished grid draft, written by the product itself through its own workspace.
  await page.evaluate(()=>window.InfiniteGridWorkspace.create());
  await until("document.querySelector('#infiniteGridWorkspace')?.open===true");await delay(800);
  await type('#igName','草稿 '+(esc?'B':'A'));await delay(600);
  const drafted=await until("ReferenceWorkspace.readGridDrafts().drafts.length>0",15000);
  await click('#igClose');await delay(500);
  if(await page.evaluate(()=>!!document.querySelector('#igDiscardConfirmation')))await page.evaluate(()=>{const b=[...document.querySelectorAll('#igDiscardConfirmation button')].find(e=>/保留|稍後|草稿/.test(e.textContent)&&!/捨棄|放棄/.test(e.textContent))||document.querySelector('#igDiscardConfirmation button');b.click();});
  await until("!document.querySelector('#infiniteGridWorkspace')?.open",15000);
  const drafts=await page.evaluate(()=>ReferenceWorkspace.readGridDrafts().drafts.length);
  if(!check(P+'_FIXTURE_HAS_DRAFT',drafted&&drafts>0,{drafts}))return;
  await offline(true);
  await page.evaluate(()=>window.InfiniteGridWorkspace.create());   // opens the chooser; its own read then fails offline
  const open=await until("document.getElementById('gridDraftChooser')?.open===true",10000);
  const blocked=await until("connection.phase==='error'",60000);await delay(400);
  const inside=await notice();await shot((esc?'chooser-esc':'chooser')+'-blocked');
  check(P+'_BLOCKED_NOTICE_IN_HOST',open&&blocked&&inside.parent==='gridDraftChooser'&&inside.retryHit,inside);
  if(esc){
    await page.evaluate(()=>document.getElementById('connectionRetry')?.focus());
    await page.keyboard.press('Escape');await delay(400);
  }else{
    const cancel=await page.evaluate(()=>{const b=[...document.querySelectorAll('#gridDraftChooser button')].filter(e=>!e.closest('#connectionNotice')).at(-1);b.id=b.id||'h49ChooserCancel';return b.textContent.trim();});
    const close=await reachable('#h49ChooserCancel');
    check(P+'_HOST_CLOSE_NOT_COVERED',cancel==='取消'&&close.present&&close.hit&&!close.coveredByNotice,{cancel,...close});
    await click('#h49ChooserCancel');
  }
  check(P+'_HOST_REMOVED',await page.evaluate(()=>!document.getElementById('gridDraftChooser')),{});
  await survives(P,'app-shell-host');
  await recover(P,{keyboard:esc});
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.GEOMETRY_CHROME||undefined,args:['--no-sandbox']});
  try{
    const context=await browser.newContext({viewport:{width:VW,height:VH},deviceScaleFactor:1});
    page=await context.newPage();cdp=await context.newCDPSession(page);await cdp.send('Network.enable');
    R.errors=[];page.on('pageerror',e=>R.errors.push(String(e)));page.on('dialog',d=>d.accept(d.type()==='prompt'?(d.defaultValue()||'房間 A'):undefined));
    R.version=await browser.version();
    for(const [name,run] of Object.entries(cases)){
      if(!wanted(name))continue;
      const from=R.checks.length;
      // Every case starts from a fresh page, so one case that needs a reload cannot hide the next.
      await offline(false);await page.goto(URL_,{waitUntil:'networkidle'});await until("connection.phase==='ready'");
      // `app-shell-host` names the page itself in the checks below.
      await page.evaluate(()=>{document.body.id=document.body.id||'app-shell-host';});
      try{await run();}catch(error){check(name.toUpperCase()+'_CASE_COMPLETED',false,{error:String(error&&error.stack||error).slice(0,600)});await shot(name+'-ERROR').catch(()=>{});}
      R.cases[name]=R.checks.slice(from).every(c=>c.pass);
    }
    const typeErrors=R.errors.filter(e=>/TypeError/.test(e));
    check('NO_PAGE_TYPEERROR',typeErrors.length===0,{typeErrors:typeErrors.slice(0,3)});
  }finally{await browser.close();}
})().catch(error=>{R.fatal=String(error&&error.stack||error);}).finally(()=>{
  fs.mkdirSync(OUT,{recursive:true});fs.writeFileSync(path.join(OUT,`h49-connection-notice-${VW}.json`),JSON.stringify(R,null,1)+'\n');
  const failed=R.checks.filter(c=>!c.pass).map(c=>c.code);
  console.log('CHECKS',R.checks.length,'FAILED',failed.length,failed.join(','),R.fatal||'');
  process.exitCode=failed.length||R.fatal?1:0;
});
