'use strict';
// #118 review comment 7253033779 (geometry-web/app.js, fourth quarter): items 1-3.
//
// Diagnostic, not a registered suite: it lives under tests/diagnostics/ so that
// tests/run_all.py (which only enumerates tests/*.js|*.cjs|*.mjs) and the CI
// browser/native matrices do not pick it up, and no existing suite receipt,
// golden count or mutation judge changes.  Run it explicitly:
//
//   GEOMETRY_TEST_BRIDGE=<compiled web_bridge> node --test tests/diagnostics/p118_q4_app_review.cjs
//
// The product functions are sliced verbatim from geometry-web/app.js and run in a
// Node VM.  Only the transport for one named command is replaced (item 1); every
// other command reaches a private serve.py + real native bridge, and World state is
// compared through the native `dump` text, its definition_sha256 and the undo history.
// The native `revision` is logged but not compared: it is a monotonic change counter
// (undo/redo and an aborted history group also advance it, current_geometry.c
// history_undo/history_redo), so it does not identify World content.
//
// Item 1 asserts the atomicity the sibling objNewPolyFace path already states
// ("邊界與畫布位置同一交易") and I8 requires.  Items 2 and 3 pin the reviewer's
// proposed field contract; 公理層.md has no clause for UI form coercion, so their red
// markers record observed behaviour pending a decision (see the #118 report).
const {test,before,after}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm'),net=require('node:net');
const {spawn,execFileSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
const APP=fs.readFileSync(path.join(ROOT,'geometry-web/app.js'),'utf8');
function slice(start,end){
  const a=APP.indexOf(start);assert.ok(a>=0,'app.js anchor not found: '+start);
  const b=APP.indexOf(end,a+start.length);assert.ok(b>a,'app.js end anchor not found: '+end);
  return APP.slice(a,b);
}
const SRC={
  vertsStr:slice('function vertsStr(pts)','\n')+'\n',
  emitFace:slice('async function objEmitFace(pts) {','/* ---- 事件 ---- */'),
  mutate:slice('async function mutate(lines, opts) {','/* 快速六面盒對話框'),
  axis:slice('const AXIS_VEC = {','};')+'};\n',
  placeForm:slice('function bindPlaceForm(pane, bid) {','/* 投影面板'),
  planSize:slice('/* 平面示意尺寸:預設下拉 + 自訂輸入(Q3) */',"$(\"rcSubmit\").addEventListener('pointerdown'"),
};

let server,base,temporary,log='';
async function ask(cmd){
  const r=await fetch(base+'/api',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cmd})});
  return r.json();
}
async function world(){const d=await ask('dump');assert.equal(d.ok,true,JSON.stringify(d));return {text:d.text,sha:d.definition_sha256,revision:d.revision};}
/* A committed sentinel is the newest history record before the scenario; one undo
   after the scenario must remove it, unless the scenario left its own record. */
const SENTINEL='boundary 900 outline 0,0 10,0 10,10 0,10';
async function sentinel(){const r=await ask('line '+SENTINEL);assert.equal(r.ok,true,JSON.stringify(r));}
async function undoRemovesSentinel(){
  const u=await ask('line undo');assert.equal(u.ok,true,JSON.stringify(u));
  return !(await world()).text.split('\n').includes(SENTINEL);
}
async function reset(){
  const r=await (await fetch(base+'/upload',{method:'POST',body:''})).json();
  assert.equal(r.ok,true,JSON.stringify(r));
}
before(async()=>{
  const bridge=process.env.GEOMETRY_TEST_BRIDGE||execFileSync(process.env.PYTHON||'python3',['-c','from tests._bridge import find_bridge; print(find_bridge())'],{cwd:ROOT,encoding:'utf8'}).trim();
  temporary=fs.mkdtempSync(path.join(os.tmpdir(),'p118q4-'));
  const port=await new Promise((resolve,reject)=>{const p=net.createServer();p.on('error',reject);p.listen(0,'127.0.0.1',()=>{const n=p.address().port;p.close(()=>resolve(n));});});
  base='http://127.0.0.1:'+port;
  server=spawn(process.env.PYTHON||'python3',['geometry-web/serve.py',String(port)],{cwd:ROOT,stdio:['ignore','pipe','pipe'],
    env:{...process.env,GEOMETRY_BRIDGE:bridge,GEOMETRY_FEEDBACK_DIR:temporary}});
  server.stdout.on('data',b=>log+=b);server.stderr.on('data',b=>log+=b);
  for(let i=0;;i++){
    try{if((await fetch(base+'/runtime')).ok)break;}catch(_){}
    if(server.exitCode!==null||i>=150)throw new Error('private service did not start: '+log);
    await new Promise(r=>setTimeout(r,100));
  }
});
after(async()=>{
  if(server&&server.exitCode===null){const done=new Promise(r=>server.once('exit',r));server.kill('SIGTERM');await done;}
  if(temporary)fs.rmSync(temporary,{recursive:true,force:true});
});

/* ---------- item 1: objEmitFace ---------- */
function emitFaceEnv(inject){
  const statuses=[],toasts=[],sent=[];
  const node=()=>({hidden:true,classList:{add(){},remove(){}}});
  const env={
    statuses,toasts,sent,pendingSlot:null,innerWidth:1400,
    oc:{busy:false},
    document:{body:{classList:{add(){},remove(){}}},activeElement:null},
    $:()=>node(),setTimeout,clearTimeout,
    api:async cmd=>{sent.push(cmd);const injected=inject(cmd);if(injected)return injected();return ask(cmd);},
    setStatus:t=>statuses.push(String(t)),toast:t=>toasts.push(String(t)),
    renderObjects:async()=>{},selectObject:()=>true,enterFocus:async()=>{},openPanel(){},
  };
  vm.createContext(env);
  vm.runInContext(SRC.vertsStr+SRC.mutate+SRC.emitFace,env,{filename:'app.js:objEmitFace'});
  return env;
}
const RECT=[[100,200],[4100,200],[4100,3200],[100,3200]];
const SECOND_STEP=cmd=>/^line canvas-pos boundary /.test(cmd);
for(const [label,failure] of [
  ['native ok:false',()=>({ok:false,code:'INJECTED',error:'INJECTED canvas-pos rejection'})],
  ['transport throw',()=>{throw new Error('INJECTED transport loss');}],
]){
  test(`P118 Q4 item 1: objEmitFace second step fails (${label})`,async()=>{
    await reset();await sentinel();
    const pre=await world();
    const env=emitFaceEnv(cmd=>SECOND_STEP(cmd)?failure:null);
    let thrown=null;
    try{await env.objEmitFace(RECT);}catch(error){thrown=error;}
    const post=await world();
    const reached=env.sent.some(SECOND_STEP);
    console.log(JSON.stringify({case:label,sent:env.sent,thrown:thrown&&thrown.message,statuses:env.statuses,
      before:{revision:pre.revision,text:pre.text},after:{revision:post.revision,text:post.text}}));
    assert.equal(reached,true,'P118_Q4_OBJEMITFACE_INJECTION_REACHED (the second step was actually attempted)');
    assert.deepEqual({text:post.text,sha:post.sha},{text:pre.text,sha:pre.sha},
      'P118_Q4_OBJEMITFACE_SECOND_STEP_FAILURE_IS_ATOMIC (native dump and definition hash unchanged)');
    assert.equal(await undoRemovesSentinel(),true,'P118_Q4_OBJEMITFACE_FAILURE_LEAVES_NO_HISTORY (next undo reaches the sentinel)');
    assert.equal(env.statuses.some(s=>s.startsWith('✓')),false,'P118_Q4_OBJEMITFACE_NO_FALSE_SUCCESS');
  });
}
test('P118 Q4 item 1 control: objEmitFace success still writes boundary and canvas-pos',async()=>{
  await reset();
  const pre=await world(),env=emitFaceEnv(()=>null);
  await env.objEmitFace(RECT);
  const post=await world();
  assert.match(post.text,/^boundary \d+ outline 100,200 4100,200 4100,3200 100,3200$/m,'P118_Q4_CONTROL_BOUNDARY_WRITTEN');
  assert.match(post.text,/^canvas-pos boundary \d+ 100 200$/m,'P118_Q4_CONTROL_CANVAS_POS_WRITTEN');
  assert.ok(post.revision>pre.revision);
  assert.equal(env.statuses.filter(s=>s.startsWith('✓')).length,1,'P118_Q4_CONTROL_ONE_SUCCESS_STATUS');
  /* one Ctrl+Z restores the pre-creation World */
  const u=await ask('line undo');assert.equal(u.ok,true,JSON.stringify(u));
  assert.equal((await world()).text,pre.text,'P118_Q4_CONTROL_SINGLE_UNDO_RESTORES');
});

/* ---------- item 2: placement origin ---------- */
function element(value){
  const handlers={};
  return {value,disabled:false,dataset:{},className:'',textContent:'',
    addEventListener(type,fn){(handlers[type]??=[]).push(fn);},
    async fire(type){for(const fn of handlers[type]||[])await fn({type});}};
}
function placeEnv(fields){
  const sent=[],toasts=[];
  const nodes={'#placeOX':element(fields.x),'#placeOY':element(fields.y),'#placeOZ':element(fields.z),
    '#placeU':element('+x'),'#placeV':element('+y'),'#placeSubmit':element(''),'#placeValid':element('')};
  const pane={querySelector:s=>s==='.place-block'?{dataset:{placementId:''}}:nodes[s]||null,querySelectorAll:()=>[]};
  const env={sent,toasts,pendingSlot:null,PLACE_PRESETS:{},updatePlaceValid(){},
    oc:{surfs:[],spaces:[],focus:null},
    toast:t=>toasts.push(String(t)),
    api:async cmd=>{sent.push(cmd);return ask(cmd);},
    emitLine:async line=>{sent.push('line '+line);const r=await ask('line '+line);return r.ok;},
    mutate:async()=>{throw new Error('slot path not exercised');},
    renderObjects:async()=>{},renderInspector(){},feSetTool(){},feLoadGuides:async()=>{},
    drawFaceEditor(){},renderFaceLayers(){},renderFaceInspector(){},enterFocus:async()=>{},setStatus(){},fe:{}};
  vm.createContext(env);
  vm.runInContext(SRC.axis+SRC.placeForm,env,{filename:'app.js:bindPlaceForm'});
  env.bindPlaceForm(pane,1);
  return {env,nodes};
}
for(const raw of ['','abc','12.6']){
  test(`P118 Q4 item 2: placement origin x = ${JSON.stringify(raw)}`,async()=>{
    await reset();
    const b=await ask('line boundary 1 outline 0,0 1000,0 1000,1000 0,1000');assert.equal(b.ok,true,JSON.stringify(b));
    const pre=await world(),{env,nodes}=placeEnv({x:raw,y:'0',z:'2500'});
    await nodes['#placeSubmit'].fire('click');
    const post=await world();
    const placement=env.sent.filter(c=>/^line placement /.test(c));
    console.log(JSON.stringify({x:raw,sent:env.sent,toasts:env.toasts,revision:[pre.revision,post.revision],
      placementAfter:post.text.split('\n').filter(l=>/^placement /.test(l))}));
    assert.deepEqual(placement,[],'P118_Q4_PLACEMENT_ORIGIN_REJECTS_COERCION (no placement line sent)');
    assert.deepEqual({text:post.text,sha:post.sha},{text:pre.text,sha:pre.sha},
      'P118_Q4_PLACEMENT_ORIGIN_WORLD_UNCHANGED');
  });
}

/* ---------- item 3: RC custom size ---------- */
function sizeEnv(kind,choice){
  const nodes={};
  for(const id of ['planColSize','planColCustom','planBeamSize','planBeamW','planBeamD','rcW','rcD'])nodes[id]=element('');
  nodes.planColSize.value=kind==='column'?choice:'350x600';
  nodes.planBeamSize.value=kind==='beam'?choice:'600';
  nodes.planColCustom.value='450';nodes.planBeamW.value='300';nodes.planBeamD.value='500';
  const env={$:id=>nodes[id]||null,rcContext:{floating:true,mode:'create'},rcKind:kind};
  vm.createContext(env);
  vm.runInContext(SRC.planSize,env,{filename:'app.js:planSize'});
  return {env,nodes};
}
const SIZE_CASES=[
  ['column','planColCustom','',  'cleared'],
  ['column','planColCustom','49','49'],
  ['beam',  'planBeamW',    '',  'cleared width'],
  ['beam',  'planBeamD',    '',  'cleared depth'],
  ['beam',  'planBeamW',    '49','width 49'],
];
for(const [kind,id,raw,label] of SIZE_CASES){
  test(`P118 Q4 item 3: RC ${kind} custom ${label}`,async()=>{
    const {env,nodes}=sizeEnv(kind,'custom');
    await nodes[kind==='column'?'planColSize':'planBeamSize'].fire('change');
    nodes[id].value=raw;await nodes[id].fire('input');
    const side=kind==='column'?env.planColSide():env.planBeamDims();
    const dimension=id==='planBeamD'?'rcD':'rcW';
    console.log(JSON.stringify({kind,field:id,typed:raw,planValue:side,rcW:nodes.rcW.value,rcD:nodes.rcD.value}));
    const substituted=String(nodes[dimension].value)!==raw;
    assert.equal(substituted,false,
      `P118_Q4_RC_CUSTOM_SIZE_REQUIRES_EXPLICIT_VALUE (${dimension} must stay the typed ${JSON.stringify(raw)}, not ${nodes[dimension].value})`);
  });
}
