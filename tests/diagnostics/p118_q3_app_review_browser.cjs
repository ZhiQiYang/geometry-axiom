'use strict';
// #118 review comment 7254871739 (geometry-web/app.js, third quarter).
//
// Diagnostic browser gate, not a registered suite: it lives under tests/diagnostics/
// so tests/run_all.py, the canvas shard golden and every suite receipt stay unchanged.
// It starts its own serve.py (private feedback directory) on the given native bridge
// and its own headless Chrome, drives the real page (real app.js, real native bridge),
// and compares the native `dump`, `boundary` and `references` readbacks.
//
//   GEOMETRY_TEST_BRIDGE=<compiled web_bridge> [GEOMETRY_CHROME=/usr/bin/google-chrome] \
//     node tests/diagnostics/p118_q3_app_review_browser.cjs [--case Q3-1,Q3-2,...]
//
// Exit 0 only when every named assertion holds.  Each failing assertion prints its
// marker (APP_Q3_...), the user operation, the intended result, the command actually
// sent to native, and what native stored.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),net=require('node:net');
const {spawn,execFileSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
const CHROME=process.env.GEOMETRY_CHROME||'/usr/bin/google-chrome';
const PYTHON=process.env.PYTHON||'python3';
const caseArg=(()=>{const i=process.argv.indexOf('--case');return i>0?new Set(process.argv[i+1].split(',')):null;})();
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const freePort=()=>new Promise((res,rej)=>{const s=net.createServer();s.on('error',rej);s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>res(p));});});

let server,chrome,ws,mid=0;const pending=new Map();let failures=0,passes=0;const exceptions=[];
function check(marker,ok,detail){
  if(ok===true){passes++;console.log('PASS '+marker);}
  else{failures++;console.log('RED  '+marker+'\n     '+JSON.stringify(detail));}
}
function send(method,params={}){
  const id=++mid;ws.send(JSON.stringify({id,method,params}));
  return new Promise((resolve,reject)=>pending.set(id,{resolve,reject}));
}
async function evaluate(expression){
  const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
  if(r.exceptionDetails)throw Error('page exception: '+JSON.stringify(r.exceptionDetails.exception?.description||r.exceptionDetails.text));
  return r.result.value;
}
async function waitFor(expression,ms=20000){
  const end=Date.now()+ms;
  while(Date.now()<end){if(await evaluate(`!!(${expression})`))return true;await delay(50);}
  throw Error('timeout waiting for '+expression);
}
async function start(){
  const bridge=process.env.GEOMETRY_TEST_BRIDGE;
  if(!bridge)throw Error('GEOMETRY_TEST_BRIDGE is required (compile geometry-web/web_bridge.c into a private directory)');
  // Chrome's DevTools socket path must stay short: keep the profile directly under /tmp.
  const profile=fs.mkdtempSync('/tmp/q3c-'),feedback=fs.mkdtempSync(path.join(os.tmpdir(),'p118q3-fb-'));
  const port=await freePort(),cdpPort=await freePort();
  server=spawn(PYTHON,['geometry-web/serve.py',String(port)],{cwd:ROOT,stdio:['ignore','pipe','pipe'],env:{...process.env,GEOMETRY_BRIDGE:bridge,GEOMETRY_FEEDBACK_DIR:feedback}});
  let log='';server.stdout.on('data',b=>log+=b);server.stderr.on('data',b=>log+=b);
  for(let i=0;;i++){try{if((await fetch(`http://127.0.0.1:${port}/runtime`)).ok)break;}catch(_){}
    if(server.exitCode!==null||i>300)throw Error('serve.py did not start: '+log);await delay(100);}
  chrome=spawn(CHROME,['--headless=new','--disable-gpu','--no-first-run','--no-sandbox',`--remote-debugging-port=${cdpPort}`,'--window-size=1400,900',`--user-data-dir=${profile}`,'about:blank'],{stdio:['ignore','ignore','pipe']});
  chrome.stderr.on('data',()=>{});
  let target;
  for(let i=0;;i++){try{const list=await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json();target=list.find(t=>t.type==='page');if(target)break;}catch(_){}
    if(i>300)throw Error('chrome did not start');await delay(100);}
  ws=new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j;});
  ws.onmessage=m=>{const d=JSON.parse(m.data);
    if(d.id&&pending.has(d.id)){const p=pending.get(d.id);pending.delete(d.id);d.error?p.reject(Error(JSON.stringify(d.error))):p.resolve(d.result);}
    else if(d.method==='Runtime.exceptionThrown')exceptions.push(d.params.exceptionDetails?.exception?.description||d.params.exceptionDetails?.text);};
  await send('Runtime.enable');await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  await send('Page.addScriptToEvaluateOnNewDocument',{source:`(()=>{
    let pending=0,last=performance.now();const original=window.fetch.bind(window);
    window.fetch=(...args)=>{pending++;last=performance.now();return original(...args).finally(()=>{pending--;last=performance.now();});};
    window.__q3Settle=async ms=>{await new Promise(r=>setTimeout(r,ms||0));const end=performance.now()+8000;
      while(performance.now()<end){if(pending===0&&!oc.busy&&performance.now()-last>=150)return;await new Promise(r=>setTimeout(r,40));}};
  })()`});
  await send('Page.navigate',{url:`http://127.0.0.1:${port}/`});
  await waitFor(`typeof api==='function'&&typeof oc==='object'&&connection.phase==='ready'`,30000);
  return {profile,feedback};
}
async function stop(dirs){
  try{ws?.close();}catch(_){}
  for(const child of [chrome,server])if(child&&child.exitCode===null){const done=new Promise(r=>child.once('exit',r));child.kill('SIGTERM');await Promise.race([done,delay(3000)]);if(child.exitCode===null)child.kill('SIGKILL');}
  for(const d of Object.values(dirs||{}))fs.rmSync(d,{recursive:true,force:true});
}
/* Fresh world: native reset, then the page re-reads everything. */
const RESET=`await api('line reset');for(const k of Object.keys(fe.feats))delete fe.feats[k];`;

const CASES={};
module.exports={CASES};

/* Independent integer cell oracle (does not call feRectBool): material area and
   point membership of an orthogonal face, from the native loops alone. */
const ORACLE=`
  const inLoop=(x,y,vs)=>{let c=false;for(let i=0,j=vs.length-1;i<vs.length;j=i++){const A=vs[i],B=vs[j];
    if((A[1]>y)!==(B[1]>y)&&x<(B[0]-A[0])*(y-A[1])/(B[1]-A[1])+A[0])c=!c;}return c;};
  const material=(loops,x,y)=>inLoop(x,y,loops[0].verts)&&!loops.slice(1).some(l=>inLoop(x,y,l.verts));
  const area=loops=>{const xs=[...new Set(loops.flatMap(l=>l.verts.map(p=>p[0])))].sort((a,b)=>a-b),
    ys=[...new Set(loops.flatMap(l=>l.verts.map(p=>p[1])))].sort((a,b)=>a-b);let s=0;
    for(let i=0;i+1<xs.length;i++)for(let j=0;j+1<ys.length;j++)
      if(material(loops,(xs[i]+xs[i+1])/2,(ys[j]+ys[j+1])/2))s+=(xs[i+1]-xs[i])*(ys[j+1]-ys[j]);return s;};
  const sent=[];const originalApi=window.__q3OriginalApi||(window.__q3OriginalApi=api);
  api=async(cmd,...rest)=>{if(/^line boundary /.test(cmd))sent.push(cmd);return originalApi(cmd,...rest);};
  const restoreApi=()=>{api=originalApi;};
`;

/* Q3-1: deleting / resizing a subtractive feature must restore only the material it
   actually removed, never the part of its rectangle that was already a hole. */
CASES['Q3-1']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{${ORACLE}
    try{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 1000,0 1000,1000 0,1000 hole 200,200 400,200 400,400 200,400');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    const base=(await api('boundary 1')).loops, baseDump=(await api('dump')).text;
    const out={baseArea:area(base),baseHoleAt300:!material(base,300,300)};
    /* user: opening tool, drag from (500,500) to (250,250) */
    feSetTool('hole');
    const svg=$('faceEditorSvg');
    await feDown({x:500,y:500},{target:svg,clientX:0,clientY:0,button:0});
    feMove({x:250,y:250},{clientX:0,clientY:0});
    await feUp({x:250,y:250},{target:svg,clientX:0,clientY:0});
    await window.__q3Settle(200);
    const cut=(await api('boundary 1')).loops;
    out.cutSent=sent.splice(0);out.cutArea=area(cut);out.feats=(fe.feats[1]||[]).map(f=>({type:f.type,op:f.op,rect:f.rect}));
    /* user: 形狀 tab → this feature row → 刪除（還原這個特徵） */
    fiShowTab('shape');await window.__q3Settle(100);
    const row=document.querySelector('#faceInspectorContent [data-feat] [data-feat-del]');
    out.deleteButton=!!row;
    row?.click();await window.__q3Settle(300);
    const after=(await api('boundary 1')).loops;
    out.deleteSent=sent.splice(0);out.afterArea=area(after);out.afterHoleAt300=!material(after,300,300);
    out.afterLoops=after.map(l=>l.verts);out.afterDump=(await api('dump')).text;out.baseDump=baseDump;
    out.afterSameAsBase=JSON.stringify(after.map(l=>l.verts))===JSON.stringify(base.map(l=>l.verts));
    out.featsAfter=(fe.feats[1]||[]).length;
    /* resize path: same start, recreate the overlapping opening, then change its width */
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 1000,0 1000,1000 0,1000 hole 200,200 400,200 400,400 200,400');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    feSetTool('hole');
    await feDown({x:500,y:500},{target:$('faceEditorSvg'),clientX:0,clientY:0,button:0});
    feMove({x:250,y:250},{clientX:0,clientY:0});
    await feUp({x:250,y:250},{target:$('faceEditorSvg'),clientX:0,clientY:0});
    await window.__q3Settle(200);sent.splice(0);
    fiShowTab('shape');await window.__q3Settle(100);
    const w=document.querySelector('#faceInspectorContent [data-feat] [data-feat-num="dx"]');
    out.resizeSide=document.querySelector('#faceInspectorContent [data-feat] [data-feat-side="ax"]')?.value;
    out.resizeFrom=w&&w.value;
    /* move the opening to x 600..850 (distance from the left edge 250→600): it no longer touches the old hole */
    if(w){w.value='600';w.dispatchEvent(new Event('change'));}
    await window.__q3Settle(300);
    const resized=(await api('boundary 1')).loops;
    out.resizeSent=sent.splice(0);out.resizedHoleAt300=!material(resized,300,300);out.resizedArea=area(resized);
    out.resizedFeat=(fe.feats[1]||[]).map(f=>f.rect);
    out.resizedLoops=resized.map(l=>l.verts);
    return out;
    }finally{restoreApi();}
  })()`);
  console.log('Q3-1 observed: '+JSON.stringify({...r,afterDump:undefined,baseDump:undefined}));
  check('APP_Q3_FEATURE_FIXTURE (base face 1000x1000 with hole 200..400, area 960000)',r.baseArea===960000&&r.baseHoleAt300,r);
  check('APP_Q3_FEATURE_OPENING_CREATED (drag 500,500→250,250 merges into one hole; material area 920000)',
    r.cutArea===920000&&r.feats.length===1,{cutSent:r.cutSent,cutArea:r.cutArea,feats:r.feats});
  check('APP_Q3_FEATURE_DELETE_RESTORES_ONLY_OWN_DELTA (delete restores the original 200..400 hole exactly)',
    r.deleteButton&&r.afterHoleAt300&&r.afterArea===960000&&r.afterSameAsBase,
    {operation:'形狀頁 → 特徵列「刪除」',intent:'outline 0..1000 with hole 200..400 (area 960000)',
     sentToNative:r.deleteSent,nativeStored:r.afterLoops,area:r.afterArea,holeAt300:r.afterHoleAt300});
  check('APP_Q3_FEATURE_DELETE_DUMP_EQUALS_BASELINE (native dump after delete equals the pre-opening dump)',r.afterDump===r.baseDump,
    {before:r.baseDump,after:r.afterDump});
  check('APP_Q3_FEATURE_RESIZE_SETUP (feature measured from the left edge, moved to 600..850)',
    r.resizeSide==='left'&&JSON.stringify(r.resizedFeat)==='[[600,250,850,500]]',{side:r.resizeSide,from:r.resizeFrom,feat:r.resizedFeat});
  check('APP_Q3_FEATURE_RESIZE_KEEPS_PRIOR_HOLE (moving the opening away keeps the original hole; area 897500)',
    r.resizedHoleAt300===true&&r.resizedArea===897500,
    {operation:'形狀頁 → 特徵距左 '+r.resizeFrom+'→600',sentToNative:r.resizeSent,nativeStored:r.resizedLoops,feat:r.resizedFeat});
};

/* Q3-3: an emptied "keep" field or a fractional typed dimension must be refused with
   zero native writes, never coerced into another integer geometry. */
const CORNER_SETUP=`
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 1000,0 1000,1000 0,1000');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    feSetTool('select');
    const hit=document.querySelector('[data-face-hit="v:0:0"]');
    await feDown({x:0,y:0},{target:hit,clientX:0,clientY:0});
    await feUp({x:0,y:0},{target:hit,clientX:0,clientY:0});
    document.querySelector('#feActionBar [data-fe-act="op:corner"]').click();
    const field=k=>document.querySelector('#feOpPanel [data-fe-param="'+k+'"]');
    const keep=k=>document.querySelector('#feOpPanel [data-fe-keep="'+k+'"]');
    const type=(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'));};
    const before=(await api('dump')).text;sent.splice(0);
`;
CASES['Q3-3']=async({evaluate,check})=>{
  const run=body=>evaluate(`(async()=>{${ORACLE}
    try{${CORNER_SETUP}${body}}finally{restoreApi();}})()`);
  const finish=`document.querySelector('#feOpApply').click();await window.__q3Settle(300);
    const after=(await api('dump')).text;
    return {sent:sent.splice(0),before,after,unchanged:after===before,opKept:!!fe.op&&fe.op.type==='corner',
      area:area((await api('boundary 1')).loops),keepU:keep('w')?.value,w:field('w')?.value,d:field('d')?.value};`;
  const a=await run(`type(field('d'),'200');type(keep('w'),'');${finish}`);
  console.log('Q3-3 A observed: '+JSON.stringify(a));
  check('APP_Q3_EMPTY_KEEP_REJECT_ZERO_WRITE (清空「留 u 邊」後按套用：零寫入)',a.unchanged&&a.sent.length===0,
    {operation:'1000×1000 面，點 (0,0) 凸角 → 切角，切 v 邊 b=200，刪除「留 u 邊」全部文字 → 套用',
     intent:'欄位未填完，不應提交',sentToNative:a.sent,nativeStored:a.after});
  check('APP_Q3_EMPTY_KEEP_RETAINS_OPERATION (拒絕後切角操作仍在)',a.opKept,{opKept:a.opKept});
  const b=await run(`type(field('w'),'300.4');type(field('d'),'200');${finish}`);
  console.log('Q3-3 B observed: '+JSON.stringify(b));
  check('APP_Q3_FRACTIONAL_DIMENSION_REJECT_ZERO_WRITE (切 u 邊 a=300.4：不提交、不默改成 300)',b.unchanged&&b.sent.length===0,
    {operation:'切角 a=300.4, b=200 → 套用',intent:'小數 mm 不是合法鍵入尺寸',sentToNative:b.sent,nativeStored:b.after});
  const c=await run(`type(field('w'),'300');type(field('d'),'200');
    document.querySelector('#feOpApply').click();await window.__q3Settle(300);
    const cutArea=area((await api('boundary 1')).loops);
    await doUndoRedo('undo');await window.__q3Settle(200);
    return {sent:sent.splice(0).filter(x=>!/undo/.test(x)),area:cutArea,undone:(await api('dump')).text===before};`);
  console.log('Q3-3 C observed: '+JSON.stringify(c));
  check('APP_Q3_INTEGER_CORNER_CONTROL (a=300, b=200 切角面積減 60000、一步復原)',
    c.sent.length===1&&c.area===940000&&c.undone===true,{sent:c.sent,area:c.area,undone:c.undone});
  /* feature row: an emptied distance must not move the feature onto the edge */
  const d=await evaluate(`(async()=>{${ORACLE}
    try{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 1000,0 1000,1000 0,1000');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    feSetTool('hole');
    await feDown({x:300,y:300},{target:$('faceEditorSvg'),clientX:0,clientY:0,button:0});
    feMove({x:500,y:500},{clientX:0,clientY:0});
    await feUp({x:500,y:500},{target:$('faceEditorSvg'),clientX:0,clientY:0});
    await window.__q3Settle(200);
    fiShowTab('shape');await window.__q3Settle(100);
    const before=(await api('dump')).text;sent.splice(0);
    const dx=document.querySelector('#faceInspectorContent [data-feat] [data-feat-num="dx"]');
    const from=dx&&dx.value;
    dx.value='';dx.dispatchEvent(new Event('change'));await window.__q3Settle(300);
    const after=(await api('dump')).text;
    return {from,sent:sent.splice(0),before,after,unchanged:after===before};
    }finally{restoreApi();}})()`);
  console.log('Q3-3 D observed: '+JSON.stringify(d));
  check('APP_Q3_FEATURE_EMPTY_DISTANCE_REJECT_ZERO_WRITE (特徵列清空距左：不把孔移到邊上)',d.unchanged&&d.sent.length===0,
    {operation:'形狀頁 → 特徵距左 '+d.from+'→（清空）',sentToNative:d.sent,nativeStored:d.after});
};

/* Q3-2: clicking the grid ruler while the draft's native preview is still pending
   must not replace the explicit coordinates with the single new line. */
CASES['Q3-2']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{
    const originalRequest=window.__q3OriginalRequest||(window.__q3OriginalRequest=apiRequest);
    const held=[];let hold=false;
    apiRequest=(cmd,...rest)=>{if(hold&&/^grid-preview /.test(cmd))return new Promise(resolve=>held.push(()=>originalRequest(cmd,...rest).then(resolve)));return originalRequest(cmd,...rest);};
    const sentLines=[];const originalApi=window.__q3OriginalApi||(window.__q3OriginalApi=api);
    api=async(cmd,...rest)=>{if(/^line /.test(cmd))sentLines.push(cmd);return originalApi(cmd,...rest);};
    try{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 4000,0 4000,3000 0,3000');
    await api('line grid 1 on 1 main-along v u 500 1500 v 600 1200');
    await renderObjects();await enterFocus('face',1);fiShowTab('components');await window.__q3Settle(100);
    document.querySelector('[data-grid-id="1"] .grid-layer-open').click();await window.__q3Settle(200);
    const out={tool:fe.tool,source:$('gridUSource').value,initial:$('gridU').value};
    const before=(await api('dump')).text;sentLines.splice(0);
    hold=true;
    /* user types the third coordinate */
    $('gridU').value='500 1500 2500';$('gridU').dispatchEvent(new Event('input'));
    for(let i=0;i<200&&!held.length;i++)await new Promise(r=>setTimeout(r,20));
    out.pendingHeld=held.length;out.previewNull=fe.gridPreview===null;
    /* user clicks the u ruler at 3500 while the reply is pending */
    const ruler=document.querySelector('[data-grid-ruler="u"]');
    out.rulerPresent=!!ruler;
    if(ruler){
      const svg=$('faceEditorSvg').getBoundingClientRect(), box=ruler.getBoundingClientRect();
      const clientX=svg.left+fe.panX+3500*fe.zoom, clientY=box.top+box.height/2;
      out.rulerHit=ruler.contains(document.elementFromPoint(clientX,clientY))||document.elementFromPoint(clientX,clientY)===ruler;
      ruler.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,clientX,clientY,button:0}));
    }
    out.afterPendingClick=$('gridU').value;
    hold=false;while(held.length)held.shift()();
    await window.__q3Settle(500);
    out.afterRelease=$('gridU').value;
    if(!/(^|\\s)3500(\\s|$)/.test($('gridU').value)){
      const ruler2=document.querySelector('[data-grid-ruler="u"]');
      const svg=$('faceEditorSvg').getBoundingClientRect(), box=ruler2.getBoundingClientRect();
      ruler2.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,clientX:svg.left+fe.panX+3500*fe.zoom,clientY:box.top+box.height/2,button:0}));
      await window.__q3Settle(500);out.retried=true;
    }
    out.draft=$('gridU').value;out.preview=fe.gridPreview&&fe.gridPreview.u;
    out.noWriteBeforeApply=(await api('dump')).text===before&&sentLines.length===0;
    $('gridCreate').click();await window.__q3Settle(600);
    const confirm=document.querySelector('.reference-impact[open] #impact-confirm');if(confirm&&!confirm.disabled){confirm.click();await window.__q3Settle(500);}
    const g=(await api('references')).grids.find(g=>g.id===1);
    out.sent=sentLines.splice(0);out.savedU=g&&g.u;out.savedV=g&&g.v;out.mainAlong=g&&g.mainAlong;
    return out;
    }finally{apiRequest=originalRequest;api=originalApi;}
  })()`);
  console.log('Q3-2 observed: '+JSON.stringify(r));
  check('APP_Q3_GRID_RULER_PENDING_FIXTURE (grid tool, explicit u, preview reply held)',
    r.tool==='grid'&&r.source==='explicit'&&r.initial==='500 1500'&&r.pendingHeld>0&&r.previewNull&&r.rulerPresent&&r.rulerHit,r);
  check('APP_Q3_GRID_RULER_PENDING_ADD_PRESERVES_ALL_COORDINATES (pending 中點邊尺：原三筆座標不得遺失)',
    /^500 1500 2500( 3500)?$/.test(r.afterPendingClick),
    {operation:'網格 1 明寫 u 改為「500 1500 2500」，回覆前點 u 邊尺 3500',intent:'u = 500 1500 2500 3500',
     draftAfterClick:r.afterPendingClick});
  check('APP_Q3_GRID_RULER_FINAL_FOUR_LINES (套用後原生 u=[500,1500,2500,3500]、v 與主支保留)',
    JSON.stringify(r.savedU)==='[500,1500,2500,3500]'&&JSON.stringify(r.savedV)==='[600,1200]'&&r.mainAlong==='v'&&r.noWriteBeforeApply,
    {sentToNative:r.sent,nativeStored:{u:r.savedU,v:r.savedV,mainAlong:r.mainAlong},noWriteBeforeApply:r.noWriteBeforeApply});
};

/* Q3-7: a legal placement with id 0 is a placed face; the guide tool must start. */
CASES['Q3-7']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{
    const toasts=[];const originalToast=window.__q3OriginalToast||(window.__q3OriginalToast=toast);
    toast=(m,...rest)=>{toasts.push(String(m));return originalToast(m,...rest);};
    try{
    ${RESET}
    await api('line boundary 1 outline 0,0 4000,0 4000,3000 0,3000');
    await api('line placement 0 on boundary 1 origin 0 0 0 u +x v +y');
    await api('line boundary 2 outline 5000,0 6000,0 6000,1000 5000,1000');
    await api('line spec q3guide 1000');   /* a legal named source for the guide to snap to */
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    const out={sid:feSid(1),surfaces:(await api('surfaces')).surfaces?.map(s=>s.id)};
    const before=(await api('references')).guides.length;
    const button=document.querySelector('[data-face-tool="guide"]');
    out.buttonDisabled=button?button.disabled:null;
    feSetTool('guide');out.tool=fe.tool;
    /* drag a horizontal guide from (500,1000) to (3000,1000) */
    if(fe.tool==='guide'){
      await feDown({x:500,y:1000},{target:$('faceEditorSvg'),clientX:0,clientY:0,button:0});
      feMove({x:3000,y:1000},{clientX:0,clientY:0});
      await feUp({x:3000,y:1000},{target:$('faceEditorSvg'),clientX:0,clientY:0});
      await window.__q3Settle(300);
    }
    const guides=(await api('references')).guides;
    out.created=guides.length-before;out.guides=guides.map(g=>({id:g.id,surface:g.surface??g.on??g.sid,axis:g.axis,off:g.off??g.offset}));
    out.toasts=toasts.splice(0);
    /* control: an unplaced face is still refused */
    await leaveFocus();await enterFocus('face',2);await window.__q3Settle(100);
    feSetTool('guide');out.controlTool=fe.tool;out.controlToasts=toasts.splice(0);
    return out;
    }finally{toast=originalToast;}
  })()`);
  console.log('Q3-7 observed: '+JSON.stringify(r));
  check('APP_Q3_PLACEMENT_ZERO_FIXTURE (native placement 0 exists and hosts boundary 1)',r.sid===0,r);
  check('APP_Q3_PLACEMENT_ZERO_GUIDE_CAN_START (placement 0 上參考線工具可啟用並建立參考線)',
    r.buttonDisabled===false&&r.tool==='guide'&&r.created===1&&r.guides[0]?.surface===0,
    {operation:'放置在 placement 0 的面 → 參考線工具 → 拖一條水平線',intent:'建立 host=0 的參考線',
     buttonDisabled:r.buttonDisabled,tool:r.tool,toasts:r.toasts,created:r.created,guides:r.guides});
  check('APP_Q3_UNPLACED_GUIDE_STILL_REFUSED (游離面仍拒絕參考線)',r.controlTool!=='guide',{tool:r.controlTool,toasts:r.controlToasts});
};

/* Q3-6: an apply that native refuses (here: the user cancels the I8a impact preview)
   must leave the operation panel, its values and the selected edge in place. */
CASES['Q3-6']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 2000,0 2000,1000 0,1000');
    await api('line timber 1 27 33 role boundary');
    await api('line place 1 on 1 at-face e0 +u +n');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    feSetTool('select');
    const hit=document.querySelector('[data-face-hit="e:0:0"]');
    await feDown({x:1000,y:0},{target:hit,clientX:0,clientY:0});
    await feUp({x:1000,y:0},{target:hit,clientX:0,clientY:0});
    document.querySelector('#feActionBar [data-fe-act="op:notch"]').click();
    const w=document.querySelector('#feOpPanel [data-fe-param="w"]'),d=document.querySelector('#feOpPanel [data-fe-param="d"]');
    w.value='400';w.dispatchEvent(new Event('input'));d.value='150';d.dispatchEvent(new Event('input'));
    const before=(await api('dump')).text;
    const out={opBefore:fe.op&&{type:fe.op.type,edge:fe.op.edge,w:fe.op.params.w,d:fe.op.params.d},selBefore:fe.sel&&{kind:fe.sel.kind}};
    document.querySelector('#feOpApply').click();
    let dialog=false;
    for(let i=0;i<200;i++){if(document.querySelector('.reference-impact[open] #impact-cancel')){dialog=true;break;}await new Promise(r=>setTimeout(r,25));}
    out.dialog=dialog;
    document.querySelector('.reference-impact[open] #impact-cancel')?.click();
    await window.__q3Settle(300);
    out.unchanged=(await api('dump')).text===before;
    out.opAfter=fe.op&&{type:fe.op.type,edge:fe.op.edge,w:fe.op.params.w,d:fe.op.params.d};
    out.selAfter=fe.sel&&{kind:fe.sel.kind};
    out.panelVisible=!!$('feOpPanel')&&!$('feOpPanel').hidden;
    return out;
  })()`);
  console.log('Q3-6 observed: '+JSON.stringify(r));
  check('APP_Q3_SHAPE_APPLY_REFUSAL_FIXTURE (I8a preview opened and cancel left native unchanged)',r.dialog&&r.unchanged,r);
  check('APP_Q3_SHAPE_APPLY_REFUSAL_RETAINS_EDIT (取消影響預覽後凹口面板、w/d 與所選邊保留)',
    JSON.stringify(r.opAfter)===JSON.stringify(r.opBefore)&&!!r.selAfter&&r.panelVisible,
    {operation:'選邊 e0 → 凹口 w=400 d=150 → 套用 → 影響預覽「取消」',intent:'保留可修正的操作',
     before:r.opBefore,after:r.opAfter,selAfter:r.selAfter,panelVisible:r.panelVisible});
};

/* Q3-5: a shape commit of face A whose presentation went stale (the user switched to
   face B while A's re-read was still pending) must not clear B's draft or tool. */
CASES['Q3-5']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{
    const originalRequest=window.__q3OriginalRequest||(window.__q3OriginalRequest=apiRequest);
    let armed=false,held=null;
    apiRequest=(cmd,...rest)=>{
      if(armed===2&&!held&&!/^line /.test(cmd))return new Promise(resolve=>{held=()=>originalRequest(cmd,...rest).then(resolve);});
      const p=originalRequest(cmd,...rest);
      if(armed===1&&/^line boundary 1 /.test(cmd))p.then(()=>{armed=2;});
      return p;};
    try{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 400,0 400,300 0,300');
    await api('line surface 2 origin 0 0 1000 u +x v +y outline 0,0 400,0 400,300 0,300');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    const historyBefore=(await api('dump')).text;
    feSetTool('redraw');
    for(const p of [[50,50],[350,50],[350,250],[50,250]])await feDown({x:p[0],y:p[1]},{target:$('faceEditorSvg'),clientX:0,clientY:0});
    armed=1;
    const commit=feDraftTryClose();
    for(let i=0;i<400&&!held;i++)await new Promise(r=>setTimeout(r,10));
    const out={heldRead:!!held};
    out.committedA=JSON.stringify((await originalRequest('boundary 1')).loops?.[0]?.verts);
    /* user moves on to face B and starts a new outline draft there */
    await leaveFocus();await enterFocus('face',2);
    feSetTool('redraw');
    await feDown({x:100,y:100},{target:$('faceEditorSvg'),clientX:0,clientY:0});
    out.bBefore={edit:oc.edit&&oc.edit.bid,tool:fe.tool,pts:fe.draft.pts.length};
    armed=false;held&&held();await commit;await window.__q3Settle(300);
    out.bAfter={edit:oc.edit&&oc.edit.bid,tool:fe.tool,pts:fe.draft.pts.length};
    out.aStill=JSON.stringify((await api('boundary 1')).loops?.[0]?.verts);
    return out;
    }finally{apiRequest=originalRequest;}
  })()`);
  console.log('Q3-5 observed: '+JSON.stringify(r));
  check('APP_Q3_LATE_SHAPE_COMMIT_FIXTURE (A committed, its re-read held, user moved to B and drew one point)',
    r.heldRead&&r.committedA==='[[50,50],[350,50],[350,250],[50,250]]'&&r.bBefore.edit===2&&r.bBefore.tool==='redraw'&&r.bBefore.pts===1,r);
  check('APP_Q3_LATE_SHAPE_COMMIT_CANNOT_CLEAR_NEXT_DRAFT (A 晚到成功不得清掉 B 的草稿與工具)',
    r.bAfter.edit===2&&r.bAfter.tool==='redraw'&&r.bAfter.pts===1,
    {operation:'A 面重畫外環閉合 → 重讀未回前切到 B 面、重畫點一點 → A 回覆完成',before:r.bBefore,after:r.bAfter});
  check('APP_Q3_LATE_SHAPE_COMMIT_KEPT (A 的正式提交保留，不重送不撤銷)',r.aStill===r.committedA,{a:r.aStill});
};

/* Q3-4: changing only the side of a placed timber through the legacy edit form
   currently sends delete + re-declare + place (a different transaction than an edit). */
CASES['Q3-4']=async({evaluate,check})=>{
  const r=await evaluate(`(async()=>{
    const sent=[];const originalRequest=window.__q3OriginalRequest||(window.__q3OriginalRequest=apiRequest);
    apiRequest=(cmd,...rest)=>{sent.push(cmd);return originalRequest(cmd,...rest);};
    try{
    ${RESET}
    await api('line surface 1 origin 0 0 0 u +x v +y outline 0,0 2000,0 2000,1000 0,1000');
    await api('line timber 1 27 33 role boundary');
    await api('line place 1 on 1 at-face e0 +u +n');
    await renderObjects();await enterFocus('face',1);await window.__q3Settle(100);
    fiShowTab('components');
    fe.timberSelection=new Set([1]);fe.sel={kind:'timber',id:1};feSyncOverlays();renderFaceInspector();drawFaceEditor();
    await window.__q3Settle(200);
    const side=$('tbEditSide'),out={form:!!$('tbEditForm'),sideOptions:side?[...side.options].map(o=>o.value):null,sideBefore:side&&side.value,anchor:$('tbEditAnchor')?.value};
    const before=(await api('dump')).text;sent.splice(0);
    if(side){side.value=[...side.options].map(o=>o.value).find(v=>v!==side.value);out.sideNew=side.value;side.dispatchEvent(new Event('change'));}
    $('tbEditApply')?.click();
    for(let i=0;i<200;i++){if(document.querySelector('.reference-impact[open] #impact-confirm')||!oc.busy&&sent.some(c=>/^line /.test(c)))break;await new Promise(r=>setTimeout(r,25));}
    const confirm=document.querySelector('.reference-impact[open] #impact-confirm');out.dialog=!!confirm;
    if(confirm&&!confirm.disabled)confirm.click();
    await window.__q3Settle(400);
    out.sent=sent.filter(c=>!/^(objects|references|surfaces|boundary \\d+$|dump|guides|timbers|grids|history|undo-state|newid)/.test(c)).slice(0,20);
    out.after=(await api('dump')).text;out.before=before;
    return out;
    }finally{apiRequest=originalRequest;}
  })()`);
  console.log('Q3-4 observed: '+JSON.stringify(r));
  check('APP_Q3_LEGACY_REPOSITION_FIXTURE (legacy edit form present; side changed)',r.form&&!!r.sideNew&&r.sideNew!==r.sideBefore,r);
  check('APP_Q3_LEGACY_REPOSITION_NOT_DELETE_RECREATE (只改厚度朝向不得以 delete timber 冒充就地編輯)',
    !r.sent.some(c=>/delete timber 1\b/.test(c)),
    {operation:'選角材 1 → 舊表單「厚度朝」'+r.sideBefore+'→'+r.sideNew+' → 套用變更',sentToNative:r.sent,nativeStored:r.after});
};

async function main(){
  const dirs=await start();
  try{
    for(const [name,run] of Object.entries(CASES)){
      if(caseArg&&!caseArg.has(name))continue;
      console.log('=== '+name+' ===');
      try{await run({evaluate,waitFor,check});}
      catch(error){check(name+'_HARNESS',false,String(error&&error.stack||error));}
      try{await evaluate(`(async()=>{if(oc.focus)await leaveFocus();await window.__q3Settle(100);})()`);}catch(_){}
    }
  }finally{await stop(dirs);}
  if(exceptions.length)console.log('page exceptions: '+JSON.stringify(exceptions));
  console.log(`RESULT pass=${passes} red=${failures}`);
  process.exitCode=failures?1:0;
}
if(require.main===module)setImmediate(()=>main().catch(e=>{console.error(e);process.exitCode=2;}));
