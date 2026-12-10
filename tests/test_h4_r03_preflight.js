'use strict';
// Shipping Session and Workspace transport; presentation is a VM fixture.
// Native geometry is exercised separately by test_z3_native_session.js.
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const ROOT=path.resolve(__dirname,'..');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const S=require(process.env.GEOMETRY_TEST_FRAMING_SESSION||path.join(ROOT,'geometry-web/framing-template-session.js'));
const F=require('../geometry-web/framing-recipes.js');
const deferred=()=>{let resolve;const promise=new Promise(r=>{resolve=r;});return {resolve,promise};};
const sources=()=>({panel:{id:'h4-board',version:1},threshold:{parameterId:90,fieldId:1}});
const read=()=>({ok:true,schema:'framing-template-read-result/1',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[1680,0],[1680,3880],[0,3880]],holes:0,placements:[{id:1,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...F.TEMPLATE,scope:'rectangle-common-policy',defaults:{...F.DEFAULTS}},sources:{panels:[{id:'h4-board',version:1,kind:'panel',width:915,length:1830,thickness:'9'}],parameters:[{id:90,fields:[{id:1,type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}]}});
const candidate=()=>({ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',token:41,valid:true,revision:'7',members:[{handle:1,kind:'boundary',role:'boundary',rect:[0,0,27,3880],length:3880,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:S.DEFINITION_CHAIN,sources:sources(),supportComplete:true,support:[]}});
async function ready(options={}){
  const f=await fixture({session:'h4-r03'}),calls=[];
  const transport={post:async(url,body,session,owner)=>{
    calls.push({url,body,session,owner});return url.endsWith('/read')?read():(options.reply||candidate());
  },command:async cmd=>{calls.push({cmd});return {ok:true,cancelled:true,history_changed:false};}};
  const s=new S.Session({host:f.w,transport,boundaryId:1});await s.open();s.save(F.create('h4-recipe','H4'));
  s.selectSource(1,{boundary:'rc',timber:'literal'},sources());calls.length=0;
  return {...f,s,calls};
}

test('H4_R03_WAIT_BEFORE_ACQUIRE waits for R14 retirement before lease and POST',async()=>{
  const f=await ready(),gate=deferred();let retired=0;
  f.env.window.InfiniteGridWorkspace={retireForExternalPreview:()=>{retired++;return gate.promise;}};
  const pending=f.s.preview();
  await Promise.resolve();assert.equal(retired,1,'H4_R03_RETIREMENT_REQUESTED');
  assert.equal(f.s.lease,null,'H4_R03_WAIT_HAS_NO_LEASE');assert.equal(f.calls.length,0,'H4_R03_WAIT_ZERO_POST');f.w.assertEditable();
  gate.resolve();await pending;assert.equal(f.calls.length,1);assert.equal(f.calls[0].owner,f.s.lease,'H4_R03_EXACT_OWNER_PROPAGATED');
  assert.equal(f.calls[0].session,'h4-r03');await f.s.cancel();f.w.assertEditable();
});

for(const change of ['cancel','input','revision','session'])test('H4_R03_WAIT_RECHECK_'+change+' refuses stale intent without POST',async()=>{
  const f=await ready(),gate=deferred();f.env.window.InfiniteGridWorkspace={retireForExternalPreview:()=>gate.promise};
  const pending=f.s.preview(),rejection=assert.rejects(pending,/失效|變更|取消|工作|FT_STALE/);
  await Promise.resolve();
  if(change==='cancel')await f.s.cancel();
  if(change==='input')f.s.currentRecipe.name='changed while waiting';
  if(change==='revision')f.w.observe('line boundary 1 outline 0,0 20,0 20,20 0,20',{ok:true,history_changed:true});
  if(change==='session')f.env.connection.session='replaced';
  gate.resolve();await rejection;assert.equal(f.calls.length,0,'H4_R03_STALE_ZERO_POST_'+change);assert.equal(f.s.lease,null,'H4_R03_STALE_NO_LEASE_'+change);
});

test('H4_R03_PENDING_NO_TOKEN releases only the rejected local lease and never cancels a peer',async()=>{
  const f=await ready({reply:{ok:false,code:'PENDING',error:'peer retains candidate'}});
  await assert.rejects(()=>f.s.preview(),/PENDING/);assert.equal(f.s.lease,null);f.w.assertEditable();
  assert.equal(f.calls.length,1);assert.equal(f.calls[0].url,'/framing-template/preview');
  assert.equal(f.calls.filter(row=>row.cmd).length,0,'H4_R03_REFUSAL_ZERO_CANCEL');
});

test('H4_R03_POST_EXACT_OWNER actual Workspace transport refuses a same-kind stranger after wait',async()=>{
  const f=await fixture({session:'h4-post'}),calls=[];
  const src=fs.readFileSync(process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js'),'utf8');
  const start=src.indexOf('  async function post('),end=src.indexOf('\n  const transport=',start);
  assert.ok(start>=0&&end>start);
  Object.assign(f.env,{ReferenceWorkspace:f.w,acknowledgedApiResults:new Set(),pendingApiResults:new Map(),
    fetch:async(url,request)=>{calls.push({url,request});return {ok:true,headers:{get:()=>f.env.connection.session},json:async()=>candidate()};},
    readApiReceipt:async()=>{throw Error('H4_UNSENT_NO_RECEIPT');},connectionFailed:()=>assert.fail('H4_UNSENT_NO_CONNECTION_FAILURE')});
  vm.runInNewContext(src.slice(start,end)+'\nglobalThis.actualPost=post;',f.env);
  const owner=f.w.beginTimberPreview('framing-template'),stranger={...owner};
  await assert.rejects(()=>f.env.actualPost('/framing-template/preview',{test:true},'h4-post',stranger),/候選|租約|owner|失效/);
  assert.equal(calls.length,0,'H4_R03_FOREIGN_ZERO_POST');f.w.assertTimberPreview(owner);f.w.finishTimberPreview(owner);
});

// Exercise the registered Workspace input/click/mode handlers, not direct
// mutations of Session.currentRecipe. Presentation ports are VM fixtures;
// the production Workspace, Session, coordinator and HTTP wrapper execute.
async function workspaceInputFixture(){
  const f=await fixture({session:'h4-r03-ui'}),calls=[],gate=deferred(),sessions=[],previews=[];
  let region=null,html='';
  function element(dataset={},parent=null){
    const listeners=new Map();
    return {dataset,parentNode:parent,value:'',checked:false,disabled:false,textContent:'',isConnected:true,
      addEventListener(name,handler){if(!listeners.has(name))listeners.set(name,[]);listeners.get(name).push(handler);},
      fire(name,event){for(const handler of listeners.get(name)||[])handler(event);},
      focus(){},setAttribute(name){if(name==='disabled')this.disabled=true;},
      closest(selector){return selector==='[data-ft-action]'&&this.dataset.ftAction?this:null;},
      contains(){return false;},
      // Element.remove(): detach from the parent so later queries no longer find it.
      remove(){this.parentNode?.removeChild(this);}};
  }
  function makeRegion(){
    const result=element(),controls=new Map();
    result.removeChild=node=>{
      for(const [selector,child] of controls)if(child===node)controls.set(selector,null);
      node.parentNode=null;node.isConnected=false;return node;
    };
    result.querySelector=selector=>{
      if(!controls.has(selector)){
        const action=selector.match(/^\[data-ft-action="([^"]+)"\]$/)?.[1];
        const node=element(action?{ftAction:action}:{},result);
        if(action)node.disabled=/\bdisabled\b/.test(html.match(new RegExp('data-ft-action="'+action+'"([^>]*)>'))?.[1]||'');
        if(selector==='[data-face-product-mode]')node.disabled=/\bdisabled\b/.test(html.match(/<select data-face-product-mode([^>]*)>/)?.[1]||'');
        controls.set(selector,node);
      }
      return controls.get(selector);
    };
    return result;
  }
  const pane={id:'h4-prop-pane',querySelector:selector=>selector==='[data-ft-workspace]'?region:null};
  Object.defineProperty(pane,'innerHTML',{get:()=>html,set:value=>{html=value;region=makeRegion();}});
  class CapturedSession extends S.Session{
    constructor(options){super(options);sessions.push(this);}
    preview(...args){const promise=super.preview(...args);previews.push(promise);promise.catch(()=>{});return promise;}
  }
  Object.assign(f.env,{ReferenceWorkspace:f.w,acknowledgedApiResults:new Set(),pendingApiResults:new Map(),
    apiRequest:async cmd=>{calls.push({cmd});return {ok:true,cancelled:true,history_changed:false};},
    readApiReceipt:async()=>{throw Error('H4_UI_UNSENT_HAS_NO_RECEIPT');},
    connectionFailed:message=>{throw Error('H4_UI_UNEXPECTED_CONNECTION_FAILURE '+message);},
    fetch:async(url,request)=>{
      const body=JSON.parse(request.body);calls.push({url,body});let result=candidate();
      if(url.endsWith('/read')){
        result=read();
        if(body.template){result.schema='framing-template-read-result/'+body.template.version;result.generator={...body.template,scope:S.profile(body.template).scope,defaults:{...F.DEFAULTS}};result.sources.beams=[];}
      }
      return {ok:true,headers:{get:()=>f.env.connection.session},json:async()=>result};
    }});
  f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={...S,Session:CapturedSession};
  f.env.document.querySelector=selector=>selector==='#faceInspectorContent [data-fi-pane="prop"]'?pane:null;
  const filename=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
  vm.runInNewContext(fs.readFileSync(filename,'utf8'),f.env,{filename});
  const workspace=f.env.window.FramingWorkspace;
  const event=target=>({target,preventDefault(){},stopPropagation(){}});
  const click=action=>{
    const button=region.querySelector(`[data-ft-action="${action}"]`);
    assert.equal(button.disabled,false,'H4_UI_ACTION_ENABLED_'+action);
    region.fire('click',event(button));
  };
  const input=(field,value,{select=false,checkbox=false}={})=>{
    const target={dataset:{ftField:field},value,checked:checkbox?value:false,tagName:select?'SELECT':'INPUT',type:checkbox?'checkbox':'text'};
    region.fire(select||checkbox?'change':'input',event(target));
  };
  const mode=value=>{
    const control=region.querySelector('[data-face-product-mode]');
    assert.equal(control.disabled,false,'H4_UI_MODE_ENABLED_DURING_PREFLIGHT');control.value=value;control.fire('change',event(control));
  };
  assert.equal(await workspace.open(1,null,'framing'),true);
  click('save');await Promise.resolve();
  input('on','1',{select:true});input('panel','["h4-board",1]',{select:true});input('threshold','90:1',{select:true});input('materials',true,{checkbox:true});
  calls.length=0;f.env.window.InfiniteGridWorkspace={retireForExternalPreview:()=>gate.promise};
  return {f,workspace,calls,gate,sessions,previews,click,input,mode,
    previewRequests:()=>calls.filter(call=>call.url==='/framing-template/preview')};
}

for(const change of ['close','mode','recipe','source'])test('H4_R03_WORKSPACE_WAIT_'+change+' retires the real UI intent before any POST',async()=>{
  const h=await workspaceInputFixture(),original=h.sessions[0];
  h.click('preview');const pending=h.previews[0];await Promise.resolve();
  assert.ok(pending,'H4_UI_REAL_PREVIEW_ACTION');
  assert.equal(h.previewRequests().length,0,'H4_UI_INITIAL_WAIT_ZERO_POST');
  if(change==='close')h.click('close');
  if(change==='mode')h.mode('framing-beam');
  if(change==='recipe')h.input('defaults.gap',String(F.DEFAULTS.gap+1));
  if(change==='source')h.input('materials',false,{checkbox:true});
  h.gate.resolve();await pending.catch(()=>{});await new Promise(resolve=>setImmediate(resolve));
  assert.equal(h.previewRequests().length,0,'H4_UI_CHANGED_INTENT_ZERO_POST_'+change);
  assert.equal(original.lease,null,'H4_UI_CHANGED_INTENT_NO_LEASE_'+change);
  assert.equal(h.calls.filter(call=>call.cmd).length,0,'H4_UI_UNSENT_INTENT_NO_CANCEL_'+change);
  h.f.w.assertEditable();
  if(change==='close')assert.equal(h.workspace.isOpen,false,'H4_UI_CLOSED_STAYS_CLOSED');
  if(change==='mode'){
    assert.equal(h.sessions.at(-1).template.version,7,'H4_UI_BEAM_MODE_STAYS_EXPLICIT');
    assert.equal(h.workspace.isOpen,true,'H4_UI_NEW_MODE_STAYS_OPEN');
  }
});
