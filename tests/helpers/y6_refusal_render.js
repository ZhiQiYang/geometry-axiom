'use strict';
/* Genuine bridge replies enter the shipped Session and workspace renderer.
 * Transport replay and the finite DOM are explicit test boundaries; this is
 * not an HTTP/Chromium or end-to-end input-gesture receipt. Native rejection,
 * cancellation, repair and bitwise history checks run in the Python caller. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {createDOM}=require('../_model_update_dom.js');
const {fixture}=require('../fixtures/reference_workspace_vm.cjs');
const root=process.env.GEOMETRY_Y6_UI_ROOT||path.resolve(__dirname,'../..');
const copy=value=>JSON.parse(JSON.stringify(value));

function primaryText(node){
  if(!node||node.tagName==='DETAILS'||node.hidden)return '';
  return node._text+node.children.map(primaryText).join('\n');
}
function historyBytes(w){
  // Compare the actual host's complete persisted data, all effective undo/redo
  // frames and metadata. Provider functions/PDF runtime handles are not data.
  const replacer=(_key,value)=>value instanceof Map?{map:[...value]}:
    value instanceof Set?{set:[...value]}:value instanceof Uint8Array?{bytes:[...value]}:value;
  const h=w.history;
  return Buffer.from(JSON.stringify({frame:h.frame,undo:h.undo,redo:h.redo,group:h.group,
    blockCoreRedo:h.blockCoreRedo,project:w.getProjectState()},replacer));
}
async function environment(input){
  const f=await fixture(),{env,w}=f,{document,Element}=createDOM();
  const originalMatch=Element.prototype.matches;
  Element.prototype.matches=function(selector){
    if(selector.includes(','))return selector.split(',').some(part=>this.matches(part.trim()));
    const parts=selector.trim().split(/\s+/);if(parts.length>1){
      if(!this.matches(parts.pop()))return false;
      for(let at=this.parentNode;at;at=at.parentNode)if(at.matches(parts.join(' ')))return true;
      return false;
    }
    if(selector.startsWith('.'))return (this.getAttribute('class')||'').split(/\s+/).includes(selector.slice(1));
    const tagged=/^([a-z]+)(\[.*\])$/.exec(selector);
    if(tagged)return this.tagName.toLowerCase()===tagged[1]&&originalMatch.call(this,tagged[2]);
    return originalMatch.call(this,selector);
  };
  Element.prototype.closest=function(selector){for(let at=this;at;at=at.parentNode)if(at.matches(selector))return at;return null;};
  Element.prototype.contains=function(node){return node===this||this.descendants().includes(node);};
  Element.prototype.removeAttribute=function(name){delete this.attributes[name];if(['disabled','hidden','open','checked'].includes(name))this[name]=false;};
  Element.prototype.hasAttribute=function(name){return Object.hasOwn(this.attributes,name);};
  document.querySelector=selector=>document.body.querySelector(selector);
  const getId=document.getElementById;document.getElementById=id=>getId(id)||f.element(id);
  document.addEventListener=()=>{};
  const inspector=document.createElement('div');inspector.setAttribute('id','faceInspectorContent');
  const pane=document.createElement('div');pane.setAttribute('data-fi-pane','prop');inspector.append(pane);document.body.append(inspector);
  Object.assign(env,env.window,{document,setTimeout,clearTimeout,queueMicrotask,AbortSignal,crypto,console});
  env.window=env;env.ReferenceWorkspace=w;env.connection={phase:'ready',session:'y6-session'};
  env.pendingApiResults=new Map();env.acknowledgedApiResults=new Set();
  env.checkApiSession=()=>{};env.renderObjects=async()=>{};env.feAfterChange=async()=>{};
  env.renderFaceInspector=()=>{};env.ReferenceWorkspace.present=()=>{};
  const calls=[],state={read:input.read,response:input.reply};
  env.fetch=async(url,options)=>{
    calls.push({url,body:JSON.parse(options.body)});
    const result=url==='/framing-template/read'?state.read:state.response;
    return {ok:true,headers:{get:key=>key==='X-Geometry-Session'?'y6-session':null},json:async()=>copy(result)};
  };
  env.apiRequest=async command=>{
    calls.push({command});
    // #560 PanelFillAdapter.read() also reads the native surfaces list.
    const replies={'panel-fill-read':state.read,'engineering-read':input.engineering,objects:input.objects,newid:input.newid,surfaces:input.surfaces};
    if(Object.hasOwn(replies,command))return copy(replies[command]);
    if(/^(framing-template|panel-fill)-cancel /.test(command))return {ok:true,history_changed:false};
    throw Error('Y6_UNEXPECTED_COMMAND '+command);
  };
  const load=name=>vm.runInContext(fs.readFileSync(path.join(root,'geometry-web',name),'utf8'),env,{filename:name,timeout:3000});
  if(fs.existsSync(path.join(root,'geometry-web/native-workflow-refusals.js')))load('native-workflow-refusals.js');
  return {env,w,document,pane,state,calls,load};
}
function observe(f,input,selector){
  const region=f.pane.querySelector(selector),rawNodes=region.querySelectorAll('[data-y6-native-raw]');
  const raw=rawNodes.find(node=>node.textContent===input.raw),all=region.textContent;
  // Old main may show the native raw only in its original uncollapsed block.
  return {text:primaryText(region),raw:raw?.textContent??(all.includes(input.raw)?input.raw:null),
    rawCollapsed:!!raw&&!!raw.closest('details')&&!raw.closest('details').open,
    allText:all,confirmDisabled:region.querySelector(input.kind==='framing'?'[data-ft-action="confirm"]':'[data-pf-action="confirm"]').disabled};
}
async function framing(input,f){
  const {env,w,load,state,pane,calls}=f;load('framing-recipes.js');load('framing-template-session.js');
  const Real=env.GeometryFramingSession.Session;let session;
  env.GeometryFramingSession={...env.GeometryFramingSession,Session:class extends Real{constructor(options){super(options);session=this;}}};
  load('framing-template-workspace.js');
  const W=env.FramingWorkspace,request=input.request,bid=request.boundaryId;
  assert.equal(request.template.id,'flat-ceiling','Y6_NATIVE_CASE_TEMPLATE_ID');
  assert.equal(request.template.version,1,'Y6_NATIVE_CASE_TEMPLATE_VERSION');
  assert.equal(await W.open(bid,null,'framing'),true,'Y6_REAL_FRAMING_OPEN');
  const F=env.GeometryFramingRecipes;
  function select(request,read){
    // The native caller exercises invalid version/value inputs. For UI replay,
    // use legal explicit selections and replay the exact native refusal. This
    // does not claim that UI preflight permits an absent material version.
    const panel=read.sources.panels.map(row=>row.value||row).find(row=>row.kind==='panel');
    const card=read.sources.parameters.find(row=>row.fields.some(field=>field.type==='dimension'));
    const field=card.fields.find(field=>field.type==='dimension');
    session.save(F.create('y6-consumer','Y6 測試配方',{
      ...request.parameters,panelWidth:panel.width,panelLength:panel.length},request.layout,request.template.version));
    session.selectSource(request.on,request.material,{panel:{id:panel.id,version:panel.version},threshold:{parameterId:card.id,fieldId:field.id}});
  }
  select(request,input.read);const before=historyBytes(w);
  await assert.rejects(()=>session.preview(),error=>error.message===input.reply.code+'：'+input.raw,'Y6_REAL_FRAMING_REJECTION');
  W.render(pane,bid,true);const shown=observe(f,input,'[data-ft-workspace]');
  shown.hostHistoryUnchanged=before.equals(historyBytes(w));assert(shown.hostHistoryUnchanged,'Y6_REAL_HOST_ZERO_WRITE');
  assert.equal(session.pending,false,'Y6_REFUSAL_RELEASED_HOST_LEASE');assert(shown.confirmDisabled,'Y6_REJECTION_CANNOT_CONFIRM');
  const name=pane.querySelector('[data-ft-field="name"]');name.value='Y6 修正配方';await name.dispatch('input');
  assert.equal(pane.querySelector('[data-y6-native-diagnostic]'),null,'Y6_EDIT_RETIRES_OLD_FRAMING_DIAGNOSTIC');
  assert(before.equals(historyBytes(w)),'Y6_EDIT_IS_DRAFT_ONLY');
  await session.cancel();state.read=input.recoveryRead;state.response=input.recovery;
  await session.open();select(input.recoveryRequest,input.recoveryRead);await session.preview();W.render(pane,bid,true);
  shown.recoveryEnabled=!pane.querySelector('[data-ft-action="confirm"]').disabled;
  assert(shown.recoveryEnabled,'Y6_REPAIRED_REAL_CONSUMER_CONFIRMABLE');await session.cancel();
  shown.cancelReachable=!session.pending;shown.requests=calls;
  return shown;
}
async function panel(input,f){
  const {env,w,load,state,pane,calls}=f;load('panel-fill-adapter.js');
  const Real=env.PanelFillAdapter.Session;let session;
  env.PanelFillAdapter={...env.PanelFillAdapter,Session:class extends Real{constructor(...args){super(...args);session=this;}}};
  load('panel-fill-workspace.js');
  const bid=input.read.uiContract.state.finishSurfaces[0].boundaryId,W=env.PanelFillWorkspace;
  assert.equal(await W.open(bid,null),true,'Y6_REAL_PANEL_OPEN');
  const before=historyBytes(w);
  try{await session.preview(copy(input.operations));}catch(error){assert.equal(session.phase,'invalid','Y6_STRICT_CONTRACT_REJECTION');}
  W.render(pane,bid,true);const shown=observe(f,input,'[data-pf-workspace]');
  shown.hostHistoryUnchanged=before.equals(historyBytes(w));assert(shown.hostHistoryUnchanged,'Y6_REAL_HOST_ZERO_WRITE');
  assert(shown.confirmDisabled,'Y6_REJECTION_CANNOT_CONFIRM');
  const name=pane.querySelector('[data-pf-field="name"]');name.value='Y6 修正完成面名稱';await name.dispatch('input');
  assert.equal(pane.querySelector('[data-y6-native-message]'),null,'Y6_EDIT_RETIRES_OLD_PANEL_DIAGNOSTIC');
  assert(before.equals(historyBytes(w)),'Y6_EDIT_IS_DRAFT_ONLY');
  assert.equal(W.close(),true,'Y6_REJECTED_PANEL_CLOSE_REACHABLE');state.read=input.recoveryRead;state.response=input.recovery;
  assert.equal(await W.open(bid,null),true,'Y6_REPAIRED_PANEL_REOPEN');
  await session.preview(copy(input.recoveryOperations));W.render(pane,bid,true);
  shown.recoveryEnabled=!pane.querySelector('[data-pf-action="confirm"]').disabled;
  assert(shown.recoveryEnabled,'Y6_REPAIRED_REAL_CONSUMER_CONFIRMABLE');shown.cancelReachable=W.close();
  assert(shown.cancelReachable,'Y6_REPAIRED_CANCEL_REACHABLE');shown.requests=calls;
  return shown;
}
(async()=>{
  const input=JSON.parse(fs.readFileSync(0,'utf8')),before=JSON.stringify(input),f=await environment(input);
  const shown=input.kind==='framing'?await framing(input,f):await panel(input,f);
  shown.replyUnchanged=JSON.stringify(input)===before;
  process.stdout.write(JSON.stringify(shown)+'\n');
})().catch(error=>{process.stderr.write(error.stack+'\n');process.exitCode=1;});
