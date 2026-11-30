'use strict';
// Execute the shipped ParameterUI closure, including pending, mayLeave and
// confirmation locking. Only native outcomes, DOM nodes and delayed reads are
// finite host fixtures; the independent browser gate proves actual navigation.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(process.env.GEOMETRY_PARAMETER_CONFIRM_SOURCE||path.join(__dirname,'../geometry-web/parameters.js'),'utf8').split('\n/* GEO-227')[0];
const exportStart='return {value,formatDefinition:expression';
assert.equal(source.split(exportStart).length,2,'one shipped ParameterUI export boundary');
const executable=source.replace(exportStart,'return {__confirmationTest:{confirm,getState:()=>state,setState:value=>{state=value;}},value,formatDefinition:expression');
function deferred(){let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};}
function node(id,disabled=false){
  const attributes=new Map(),classes=new Set();
  return {id,disabled,value:'',textContent:'',dataset:{},attributes,children:[],
    setAttribute:(key,value)=>attributes.set(key,String(value)),removeAttribute:key=>attributes.delete(key),
    hasAttribute:key=>attributes.has(key),addEventListener(){},querySelector:()=>null,
    querySelectorAll(){return this.children;},classList:{toggle:(key,on)=>on?classes.add(key):classes.delete(key)},scrollIntoView(){}};
}
function editor(){
  const controls=[node('paramConfirm'),node('paramName'),node('paramDisabled',true)];
  const root=node('parameterEditor');root.children=controls;
  return {root,controls,nodes:new Map([[root.id,root],...controls.map(n=>[n.id,n]),['paramStatus',node('paramStatus')],['btnNewParameter',node('btnNewParameter')]])};
}
function harness({hold=null,renderFailure=null,nativeFailure=false,hasCard=true,realAdapter=false,adapterRefreshFailure=null,face=false,layoutResult={ok:true}}={}){
  let context={id:'same-project'},activeEditor=editor(),nativeReject=nativeFailure;
  const originalEditor=activeEditor,entered=deferred(),release=deferred(),calls=[],effects=[],notices=[],listeners=new Map();
  let confirms=0,commits=0,renderCount=0,adapterRefreshes=0,gate;
  const nativeReceipt={ok:true,revision:2};
  const oc={parameters:[],parameterCreating:true,navigationSequence:4,focus:null,edit:null,sel:null,selection:[]};
  const s={context,card:{id:0,name:'Raw 001',fields:[{id:1,name:'width',type:'dimension',input:' 00150 '}]},
    fresh:true,changed:true,busy:false,previewRequest:null,preview:{valid:true,token:'original-preview'},draftPos:{cx:120,cy:90}};
  const pause=async stage=>{if(hold===stage){entered.resolve();await release.promise;}};
  const sandbox={structuredClone,console,oc,connection:{session:'native-session'},clearTimeout(){},setTimeout:()=>1,
    window:{addEventListener:(name,fn)=>listeners.set(name,fn),confirm:()=>false,DraftGate:{register:fn=>gate=fn}},
    document:{getElementById:id=>activeEditor.nodes.get(id)||null,addEventListener(){}},
    ReferenceWorkspace:{escape:value=>value,context:()=>context},
    EngineeringAdapter:{confirm:async({token})=>{confirms++;calls.push(['confirm',token]);await pause('confirm');if(nativeReject)throw Error('native rejected');commits++;},cancel:async()=>{}},
    api:async command=>{calls.push(['api',command]);await pause('layout');return layoutResult;},
    renderObjects:()=>{renderCount++;calls.push(['render']);if(renderFailure==='sync')throw Error('render failed synchronously');
      if(renderFailure==='async')return Promise.reject(Error('render failed asynchronously'));
      return pause('render').then(()=>renderFailure==='false'?false:renderFailure==='undefined'?undefined:true);},
    ocFind:(kind,id)=>hasCard?{kind,id}:null,
    selectObject:(kind,id)=>{effects.push(['select',kind,id]);oc.navigationSequence++;oc.sel={kind,id};oc.selection=[oc.sel];},
    centerOnNode:(kind,id)=>effects.push(['center',kind,id]),renderInspector:()=>effects.push(['inspector']),
    ocSetSelection:value=>{oc.selection=value;oc.sel=value[0]||null;},toast:(...args)=>notices.push(args)};
  if(realAdapter){
    // Load the real adapter as well: its confirm promise includes an internal
    // refresh after native acceptance. No adapter result/error is rewritten.
    const contexts=new WeakMap();let contextCount=0;
    sandbox.ReferenceWorkspace.getProjectState=()=>{
      if(!contexts.has(context))contexts.set(context,'context-'+(++contextCount));
      return {id:context.id,contextToken:contexts.get(context),revision:1};
    };
    sandbox.EngineeringWorkspace={configure(){}};
    activeEditor.nodes.set('btnEngineeringExample',node('btnEngineeringExample'));
    sandbox.apiRequest=async command=>{
      assert.match(command,/^engineering-confirm [1-9]\d*$/);
      confirms++;calls.push(['native',command]);await pause('confirm');
      if(nativeReject)return {ok:false,error:'native rejected'};
      commits++;return nativeReceipt;
    };
    const refresh=kind=>{
      adapterRefreshes++;calls.push(['adapter-refresh',kind]);
      if(adapterRefreshFailure==='sync')throw Error('adapter refresh failed synchronously');
      return pause('adapter-refresh').then(()=>{
        if(adapterRefreshFailure==='async')throw Error('adapter refresh failed asynchronously');
        return true;
      });
    };
    sandbox.refreshActive=()=>refresh('canvas');sandbox.feAfterChange=()=>refresh('face');
    if(face)oc.edit={bid:1};
    const adapterSource=fs.readFileSync(process.env.GEOMETRY_PARAMETER_ADAPTER_SOURCE||path.join(__dirname,'../geometry-web/engineering-adapter.js'),'utf8');
    vm.runInNewContext(adapterSource,sandbox,{filename:'engineering-adapter.production.js'});
    sandbox.EngineeringAdapter=sandbox.window.EngineeringAdapter;s.preview.token='1';
  }
  vm.runInNewContext(executable,sandbox,{filename:'parameters.production.js'});
  const ui=sandbox.window.ParameterUI,seam=ui.__confirmationTest;seam.setState(s);
  function replace(kind){
    // Expire each ownership premise independently. A replaced draft/context
    // need not also increment navigation to invalidate the former receipt.
    const target={kind:'boundary',id:8};if(kind==='navigation')oc.navigationSequence++;
    oc.focus={t:'face',id:8};oc.edit={bid:8};oc.sel=target;oc.selection=[target];
    if(kind==='context'||kind==='same-ID context draft')context={id:'same-project'};
    let replacement=null;
    if(kind==='draft'||kind==='same-ID context draft'){
      replacement={...s,context,card:{id:0,name:'Replacement raw',fields:[{id:1,name:'new field',type:'dimension',input:'=1/0'}]},busy:false,preview:null};
      activeEditor=editor();activeEditor.nodes.get('paramName').value='Replacement raw';seam.setState(replacement);oc.parameterCreating=true;
    }
    return {replacement,editor:activeEditor,focus:oc.focus,selection:oc.sel,sequence:oc.navigationSequence};
  }
  return {s,ui,seam,oc,calls,effects,notices,originalEditor,entered:entered.promise,release:()=>release.resolve(),reject:error=>release.reject(error),
    confirm:()=>seam.confirm(s),replace,gate:intent=>gate(intent),allowNative:()=>{nativeReject=false;},adapter:sandbox.EngineeringAdapter,nativeReceipt,
    get confirms(){return confirms;},get commits(){return commits;},get renderCount(){return renderCount;},get adapterRefreshes(){return adapterRefreshes;},get activeEditor(){return activeEditor;}};
}
async function untilHeld(h,pending){await Promise.race([h.entered,pending.then(()=>{throw Error('confirmation returned before the requested held phase');})]);}
function unlocked(h,retired=false){
  assert.equal(h.s.busy,false);assert.equal(h.originalEditor.root.hasAttribute('aria-busy'),false);
  if(retired){
    assert.ok(h.originalEditor.controls.every(control=>control.disabled),'retired ownerless raw controls cannot accept more input');
    assert.equal(h.ui.pending,false);assert.equal(h.ui.mayLeave(),true,'the completed operation no longer blocks navigation');
  }else assert.equal(h.originalEditor.controls[1].disabled,false,'previously enabled raw input is released');
  assert.equal(h.originalEditor.controls[2].disabled,true,'an originally disabled control stays disabled');
}
function foreignPreserved(h,owner){
  assert.deepEqual(h.effects,[],'late confirmation cannot select, center or render the replacement owner');
  assert.equal(h.oc.focus,owner.focus);assert.equal(h.oc.sel,owner.selection);assert.equal(h.oc.navigationSequence,owner.sequence);
  if(owner.replacement){
    assert.equal(h.seam.getState(),owner.replacement);assert.equal(h.oc.parameterCreating,true);
    assert.equal(owner.replacement.card.fields[0].input,'=1/0');assert.equal(h.activeEditor.nodes.get('paramName').value,'Replacement raw');
    assert.equal(h.activeEditor.controls[0].disabled,false,'old unlock cannot modify the replacement controls');
  }
}

test('confirmation remains pending and rejects leaving or duplicate native submission through every held phase',async()=>{
  for(const hold of ['confirm','layout','render']){
    const h=harness({hold}),pending=h.confirm();
    try{
      await untilHeld(h,pending);
      assert.equal(h.s.busy,true,hold);assert.equal(h.ui.pending,true,hold+': pending covers final presentation refresh');
      assert.equal(h.ui.mayLeave(),false,hold+': cannot leave a settling confirmation');
      assert.equal(h.gate({selection:[{kind:'boundary',id:8}]}),false,hold+': shipped DraftGate rejects face entry');
      assert.equal(h.gate({selection:[{kind:'parameter',id:0}]}),false,hold+': same-card selection cannot retire a busy confirmation owner');
      await h.confirm();assert.equal(h.confirms,1,hold+': no duplicate native confirm');assert.deepEqual(h.effects,[]);
    }finally{h.release();await pending;}
    unlocked(h);assert.equal(h.ui.pending,false);assert.equal(h.commits,1);
    assert.deepEqual(h.effects,[['select','parameter',0],['center','parameter',0]]);
  }
});
for(const hold of ['confirm','layout','render'])test(`a new owner during held ${hold} keeps its raw draft, selection and navigation`,async()=>{
  for(const kind of ['draft','same-ID context draft','context','navigation']){
    const h=harness({hold}),pending=h.confirm();let owner;
    try{await untilHeld(h,pending);owner=h.replace(kind);}finally{h.release();await pending;}
    unlocked(h,kind==='navigation');foreignPreserved(h,owner);assert.equal(h.commits,1);assert.equal(h.confirms,1);
    if(hold==='confirm')assert.equal(h.calls.filter(c=>c[0]==='api').length,0,'retired owner cannot place the committed card in a replacement project');
    if(hold!=='render')assert.equal(h.renderCount,0,'retired owner cannot refresh the replacement canvas');
  }
});
test('current-owner success preserves the native ID0 draft position and settles before selecting once',async()=>{
  for(const hasCard of [true,false]){
    const h=harness({hasCard});await h.confirm();unlocked(h);
    assert.equal(h.commits,1);assert.equal(h.confirms,1);assert.equal(h.renderCount,1);
    assert.deepEqual(h.calls,[['confirm','original-preview'],['api','line canvas-pos parameter 0 120 90'],['render']]);
    assert.deepEqual(h.effects,hasCard?[['select','parameter',0],['center','parameter',0]]:[['inspector']]);
    assert.equal(h.seam.getState(),null);assert.equal(h.ui.pending,false);assert.equal(h.oc.parameterCreating,false);
  }
});
for(const renderFailure of ['sync','async'])test(`committed native state is never reconfirmed after a ${renderFailure} render failure`,async()=>{
  const h=harness({renderFailure});await h.confirm();unlocked(h,true);
  assert.equal(h.commits,1);assert.deepEqual(h.effects,[]);assert.equal(h.ui.pending,false);assert.equal(h.oc.parameterCreating,false);
  assert.equal(h.seam.getState(),null,'only the already committed old draft is retired');
  assert.ok(h.notices.some(n=>n[1]==='error'&&n[0].includes('已套用')),'the presentation error must not misreport a failed native commit');
  await h.confirm();assert.equal(h.confirms,1,'the old confirm closure cannot resubmit its consumed native token');
});
test('a failed old render releases its controls without clearing a replacement draft',async()=>{
  const h=harness({hold:'render'}),pending=h.confirm();let owner;
  try{await untilHeld(h,pending);owner=h.replace('same-ID context draft');}finally{h.reject(Error('late render failure'));await pending;}
  unlocked(h);foreignPreserved(h,owner);assert.equal(h.commits,1);assert.equal(h.confirms,1);
  assert.deepEqual(h.notices,[],'old errors cannot replace the new owner presentation');
});
test('native rejection preserves authored raw input and requires a new preview before retry',async()=>{
  const h=harness({nativeFailure:true}),raw=structuredClone(h.s.card);await h.confirm();unlocked(h);
  assert.equal(h.commits,0);assert.equal(h.confirms,1);assert.equal(h.renderCount,0);assert.deepEqual(h.effects,[]);
  assert.equal(h.seam.getState(),h.s);assert.deepEqual(h.s.card,raw);assert.equal(h.ui.pending,true);
  assert.equal(h.s.preview,null);assert.equal(h.activeEditor.nodes.get('paramConfirm').disabled,true);
  assert.equal(h.gate({selection:[{kind:'parameter',id:0}]}),true,'an idle same-card selection keeps its normal editing permission');
  assert.equal(h.seam.getState(),h.s);assert.deepEqual(h.s.card,raw,'same-card permission does not discard authored input');
  await h.confirm();assert.equal(h.confirms,1,'rejected preview is not a retry capability');
  h.allowNative();h.s.preview={valid:true,token:'fresh-preview'};await h.confirm();unlocked(h);
  assert.equal(h.confirms,2);assert.equal(h.commits,1);assert.equal(h.ui.pending,false);
  assert.deepEqual(h.calls.filter(c=>c[0]==='confirm'),[['confirm','original-preview'],['confirm','fresh-preview']]);
});

function committedPresentationFailure(h){
  unlocked(h,true);assert.equal(h.confirms,1);assert.equal(h.commits,1);assert.deepEqual(h.effects,[]);
  assert.equal(h.seam.getState(),null);assert.equal(h.ui.pending,false);assert.equal(h.oc.parameterCreating,false);assert.equal(h.s.preview,null);
  assert.ok(h.notices.some(n=>n[1]==='error'&&n[0].includes('已套用')),'committed work must be distinguished from a native rejection');
  const status=h.activeEditor.nodes.get('paramStatus').textContent;
  assert.ok(status.includes('已套用'));assert.ok(!status.includes('正在套用'),'the settled error cannot leave a permanent in-progress message');
}
test('real adapter preserves the exact successful native receipt across refresh and context-check failures',async()=>{
  for(const options of [{adapterRefreshFailure:'sync'},{adapterRefreshFailure:'async',face:true},
    {hold:'confirm'},{hold:'adapter-refresh'}]){
    const h=harness({realAdapter:true,...options});let caught;
    const pending=h.adapter.confirm({token:'1'}).catch(error=>{caught=error;});
    if(options.hold){try{await untilHeld(h,pending);h.replace('context');}finally{h.release();}}
    await pending;
    assert.ok(caught,'the refresh/retired-context failure is still reported');
    assert.equal(caught.engineeringConfirmation,h.nativeReceipt,'the error retains the actual accepted native result');
    assert.ok(caught.cause);assert.equal(caught.message,caught.cause.message);
    assert.equal(h.commits,1);assert.equal(h.confirms,1);
    if(options.hold==='confirm')assert.equal(h.adapterRefreshes,0,'a retired context is refused before its refresh');
  }
});
test('native acceptance followed by real adapter refresh failure retires only the committed parameter draft',async()=>{
  for(const face of [false,true])for(const adapterRefreshFailure of ['sync','async']){
    const h=harness({realAdapter:true,face,adapterRefreshFailure});await h.confirm();
    committedPresentationFailure(h);assert.equal(h.adapterRefreshes,1);assert.equal(h.renderCount,0);
    assert.equal(h.calls.filter(c=>c[0]==='api').length,0,'layout is not submitted after the adapter reports failed settlement');
    await h.confirm();assert.equal(h.confirms,1,'an already accepted token cannot be confirmed again');
  }
});
test('real adapter native rejection has no confirmation receipt and retains the original authored draft',async()=>{
  const direct=harness({realAdapter:true,nativeFailure:true});
  await assert.rejects(direct.adapter.confirm({token:'1'}),error=>{
    assert.equal(error.engineeringConfirmation,undefined);assert.match(error.message,/native rejected/);return true;
  });
  assert.equal(direct.commits,0);assert.equal(direct.adapterRefreshes,0);
  const h=harness({realAdapter:true,nativeFailure:true}),raw=structuredClone(h.s.card);await h.confirm();unlocked(h);
  assert.equal(h.confirms,1);assert.equal(h.commits,0);assert.equal(h.adapterRefreshes,0);assert.equal(h.renderCount,0);
  assert.equal(h.seam.getState(),h.s);assert.deepEqual(h.s.card,raw);assert.equal(h.ui.pending,true);assert.equal(h.oc.parameterCreating,true);
  assert.equal(h.s.preview,null);assert.deepEqual(h.effects,[]);assert.deepEqual(h.notices,[]);
  assert.match(h.activeEditor.nodes.get('paramStatus').textContent,/native rejected/);
  await h.confirm();assert.equal(h.confirms,1);
});
test('a held real adapter refresh that later rejects cannot erase or report into a replacement raw draft',async()=>{
  for(const kind of ['draft','same-ID context draft']){
    const h=harness({realAdapter:true,hold:'adapter-refresh',adapterRefreshFailure:'async'}),pending=h.confirm();let owner;
    try{
      await untilHeld(h,pending);assert.equal(h.ui.pending,true);assert.equal(h.ui.mayLeave(),false);assert.equal(h.commits,1);
      owner=h.replace(kind);
    }finally{h.release();await pending;}
    unlocked(h);foreignPreserved(h,owner);assert.equal(h.confirms,1);assert.equal(h.commits,1);assert.equal(h.renderCount,0);
    assert.deepEqual(h.notices,[]);assert.equal(h.activeEditor.nodes.get('paramStatus').textContent,'');
  }
});
test('real adapter and parameter refresh both complete before current-owner success selects once',async()=>{
  for(const face of [false,true]){
    const h=harness({realAdapter:true,face,hold:'adapter-refresh'}),pending=h.confirm();
    try{await untilHeld(h,pending);assert.equal(h.ui.pending,true);assert.equal(h.ui.mayLeave(),false);assert.equal(h.renderCount,0);}
    finally{h.release();await pending;}
    unlocked(h);assert.equal(h.confirms,1);assert.equal(h.commits,1);assert.equal(h.adapterRefreshes,1);assert.equal(h.renderCount,1);
    assert.deepEqual(h.calls,[['native','engineering-confirm 1'],['adapter-refresh',face?'face':'canvas'],['api','line canvas-pos parameter 0 120 90'],['render']]);
    assert.deepEqual(h.effects,[['select','parameter',0],['center','parameter',0]]);
    assert.equal(h.ui.pending,false);assert.equal(h.oc.parameterCreating,false);assert.equal(h.seam.getState(),null);
  }
});
test('false or undefined final render results report the committed presentation failure without selecting',async()=>{
  for(const renderFailure of ['false','undefined']){
    const h=harness({renderFailure});await h.confirm();committedPresentationFailure(h);
    await h.confirm();assert.equal(h.confirms,1);
  }
});
test('navigation-only retirement suppresses late errors from either committed refresh stage',async()=>{
  for(const realAdapter of [false,true]){
    const h=harness({realAdapter,hold:realAdapter?'adapter-refresh':'render'}),pending=h.confirm();let owner;
    try{await untilHeld(h,pending);owner=h.replace('navigation');}finally{h.reject(Error('late ownerless refresh error'));await pending;}
    unlocked(h,true);foreignPreserved(h,owner);assert.equal(h.commits,1);assert.equal(h.confirms,1);
    assert.deepEqual(h.notices,[]);assert.equal(h.seam.getState(),null);assert.equal(h.ui.pending,false);
  }
});

// Issue #118 review of parameters.js: the shipped editor closure (render,
// legacy spec save, package import, impact rows, confirm/discard) runs with a
// finite DOM and host doubles. Parameter payloads below are byte-for-byte
// native engineering-read/engineering-preview rows (geometry-core/parameters.inc
// field shape); JS never evaluates them.
const mm=n=>({num:String(n),den:'1',unit:'mm'});
const nativeCard=(id,name,fields)=>({id,name,nextFieldId:fields.length+1,fields});
const literalField=(id,name,n,type='dimension')=>({id,name,type,expression:{den:'1',num:String(n),op:'literal',unit:type==='dimension'?'mm':'1'},value:{num:String(n),den:'1',unit:type==='dimension'?'mm':'1'}});
const refField=(id,name,parameterId,fieldId,value)=>({id,name,type:'dimension',expression:{fieldId,op:'ref',parameterId},value});
function editorHarness({cards,specs=[]}){
  const nodes=new Map(),calls=[],notices=[],listeners=new Map();
  const context={id:'same-project'};
  function element(id=null,selectors=[]){
    const own={},children=new Map(),events=new Map(),classes=new Set();
    const n={id,value:'',disabled:false,textContent:'',innerHTML:'',hidden:false,readOnly:false,dataset:{},attributes:new Map(),parent:null,rows:null,selectors:new Set(selectors),
      setAttribute(k,v){this.attributes.set(k,String(v));},removeAttribute(k){this.attributes.delete(k);},hasAttribute(k){return this.attributes.has(k);},
      addEventListener(type,fn){if(!events.has(type))events.set(type,[]);events.get(type).push(fn);},
      dispatch(type,event){for(const fn of events.get(type)||[])fn(event);},
      matches(sel){return sel.split(',').some(part=>this.selectors.has(part.trim()));},
      closest(sel){let x=this;while(x){if(x.matches(sel))return x;x=x.parent;}return null;},
      querySelector(sel){
        if(sel.startsWith('#'))return this.innerHTML.includes(`id="${sel.slice(1)}"`)?byId(sel.slice(1)):null;
        if(this.rows&&sel==='[data-error]')return null;
        if(!children.has(sel)){const c=element(null,[sel]);c.parent=this;children.set(sel,c);}return children.get(sel);
      },
      querySelectorAll(sel){return sel==='[data-param-field]'&&this.rows?this.rows:[];},
      classList:{toggle:(k,on)=>on?classes.add(k):classes.delete(k),add:k=>classes.add(k),remove:k=>classes.delete(k),contains:k=>classes.has(k)},
      scrollIntoView(){},focus(){},select(){},setSelectionRange(){},insertAdjacentHTML(){},remove(){},click(){}};
    return n;
  }
  function byId(id){if(id==='draftLayer')return null;if(!nodes.has(id))nodes.set(id,element(id,['#'+id]));return nodes.get(id);}
  const pane=element('inspectorContent');
  const oc={parameters:cards.map(card=>({id:card.id,card})),gridSystems:[],parameterUses:[],navigationSequence:1,focus:null,selection:[],parameterCreating:false};
  let emit=null,previews=[],cancels=[],read=null;
  const sandbox={structuredClone,console,oc,clearTimeout(){},setTimeout:()=>1,innerWidth:1200,
    window:{addEventListener:(name,fn)=>listeners.set(name,fn),confirm:()=>false,DraftGate:{register(){}}},
    document:{getElementById:byId,addEventListener(){},querySelector:()=>null},
    ReferenceWorkspace:{escape:value=>String(value),context:()=>context,cancelEvidenceConfirmation(){}},
    apiRequest:async command=>{calls.push(['apiRequest',command]);
      if(command==='references')return {ok:true,specs};
      if(command==='engineering-read')return {ok:true,revision:7,state:{parameters:read||cards}};
      throw Error('unexpected '+command);},
    EngineeringAdapter:{
      preview:({operations})=>{const entry={operations,...deferred()};previews.push(entry);calls.push(['preview',operations]);return entry.promise;},
      cancel:async({token})=>{cancels.push(token);calls.push(['cancel',token]);return {ok:true};},
      confirm:async({token})=>{calls.push(['confirm',token]);return {ok:true};}},
    emitLine:text=>{calls.push(['emitLine',text]);emit=deferred();return emit.promise;},
    refreshActive:async()=>{calls.push(['refreshActive']);},
    renderObjects:async()=>true,renderInspector:()=>calls.push(['renderInspector']),ocSetSelection(){},ocFind:()=>null,
    appendSectionProfileImpact(){},paintDraft(){},toast:(...args)=>notices.push(args)};
  vm.runInNewContext(executable,sandbox,{filename:'parameters.production.js'});
  const ui=sandbox.window.ParameterUI,seam=ui.__confirmationTest;
  function open(id){
    const card=oc.parameters.find(o=>o.id===id).card;ui.render(pane,{id,card});
    // One DOM row per authored field, initialised from the shipped raw text.
    const root=byId('parameterEditor'),s=seam.getState();
    root.rows=s.card.fields.map(f=>{const row=element(null,['[data-param-field]']);row.parent=root;row.dataset.paramField=String(f.id);row.rows=true;
      row.querySelector('[data-name]').value=f.name;row.querySelector('[data-type]').value=f.type;row.querySelector('[data-input]').value=f.input;return row;});
    return s;
  }
  function type(text,fieldIndex=0){
    const root=byId('parameterEditor'),input=root.rows[fieldIndex].querySelector('[data-input]');input.value=text;root.dispatch('input',{target:input});
  }
  const flush=async()=>{for(let i=0;i<20;i++)await Promise.resolve();};
  return {ui,seam,oc,calls,notices,byId,open,type,flush,pane,
    setRead:value=>{read=value;},
    get emit(){return emit;},get previews(){return previews;},get cancels(){return cancels;},
    definitionChanged:()=>listeners.get('geometry-definition-changed')(),
    statusText:()=>byId('paramStatus').querySelector('[data-status-text]').textContent};
}
const cardA=nativeCard(1,'A',[literalField(1,'x',11)]),cardB=nativeCard(2,'B',[literalField(1,'y',5)]);

test('PARAM_LEGACY_LATE_SUCCESS_PRESERVES_ACCEPTED_RAW: a late legacy spec success cannot erase raw accepted while it was pending',async()=>{
  const h=editorHarness({cards:[cardA],specs:[{name:'TestSpec',value:20}]}),s=h.open(1);await h.flush();
  h.byId('paramSpec').value='TestSpec';h.byId('paramSpecValue').value='21';
  const saving=h.byId('paramSpecSave').onclick();await h.flush();
  assert.deepEqual(h.calls.filter(c=>c[0]==='emitLine'),[['emitLine','spec TestSpec 21']]);
  h.type('27');
  assert.equal(s.changed,true,'the editor accepted the raw edit while the spec update was pending');
  assert.equal(s.card.fields[0].input,'27');
  h.definitionChanged();h.emit.resolve(true);await saving;
  assert.equal(h.seam.getState(),s,'PARAM_LEGACY_LATE_SUCCESS_PRESERVES_ACCEPTED_RAW: the accepted draft owner survives the unrelated spec success');
  assert.equal(s.card.fields[0].input,'27','PARAM_LEGACY_LATE_SUCCESS_PRESERVES_ACCEPTED_RAW: accepted raw 27 is still present');
  assert.equal(h.ui.pending,true,'the surviving draft still blocks silent navigation');
});
test('PARAM_LEGACY_LATE_SUCCESS_KEEPS_NEW_OWNER: a late legacy spec success from card A cannot clear card B opened meanwhile',async()=>{
  const h=editorHarness({cards:[cardA,cardB],specs:[{name:'TestSpec',value:20}]});h.open(1);await h.flush();
  h.byId('paramSpec').value='TestSpec';h.byId('paramSpecValue').value='21';
  const saving=h.byId('paramSpecSave').onclick();await h.flush();
  assert.equal(h.ui.mayLeave(),true,'an unchanged editor may be left while the spec request is pending');
  const replacement=h.open(2);h.type('9');assert.equal(replacement.changed,true);
  h.definitionChanged();h.emit.resolve(true);await saving;
  assert.equal(h.seam.getState(),replacement,'PARAM_LEGACY_LATE_SUCCESS_KEEPS_NEW_OWNER: the old spec handler cannot retire a different editor owner');
  assert.equal(replacement.card.fields[0].input,'9');
});

function pkg(id,name,n){return {schema:'geometry-parameters/1',cards:[{id,name,nextFieldId:2,fields:[{id:1,name:'v',type:'dimension',expression:{op:'literal',num:String(n),den:'1',unit:'mm'}}]}]};}
function packageFile(name,body,hold=false){const gate=deferred();return {name,size:body.length,gate,text:()=>hold?gate.promise:Promise.resolve(body)};}
function importPreview(token,card){return {valid:true,token,before:{parameters:[cardA]},after:{parameters:[cardA,card]},diagnostics:[],redeclaredReferences:[]};}
test('PARAM_IMPORT_LATEST_FILE_WINS: an earlier package read finishing late cannot replace the later selected package candidate',async()=>{
  const h=editorHarness({cards:[cardA]}),s=h.open(1);await h.flush();
  const first=packageFile('A.json',JSON.stringify(pkg(101,'A101',101)),true),second=packageFile('B.json',JSON.stringify(pkg(202,'B202',202)));
  const readingFirst=h.byId('paramFile').onchange({target:{files:[first]}});
  const readingSecond=h.byId('paramFile').onchange({target:{files:[second]}});await readingSecond;await h.flush();
  assert.equal(h.previews.length,1);assert.equal(h.previews[0].operations[0].value.cards[0].id,202);
  h.previews[0].resolve(importPreview('202',nativeCard(202,'B202',[literalField(1,'v',202)])));await h.flush();
  assert.equal(s.preview?.token,'202','the later selected package is the displayed candidate');
  first.gate.resolve(JSON.stringify(pkg(101,'A101',101)));await readingFirst;await h.flush();
  assert.deepEqual(h.previews.map(p=>p.operations[0].value.cards[0].id),[202],'PARAM_IMPORT_LATEST_FILE_WINS: the superseded file read must not submit its own preview');
  assert.equal(s.preview?.token,'202','PARAM_IMPORT_LATEST_FILE_WINS: the later package candidate remains confirmable');
  assert.deepEqual(h.cancels,[],'PARAM_IMPORT_LATEST_FILE_WINS: the later candidate is not cancelled by the earlier read');
});
test('PARAM_IMPORT_STALE_PARSE_ERROR_IS_SILENT: a superseded unreadable package cannot overwrite the later candidate status',async()=>{
  const h=editorHarness({cards:[cardA]}),s=h.open(1);await h.flush();
  const first=packageFile('A.json','',true),second=packageFile('B.json',JSON.stringify(pkg(202,'B202',202)));
  const readingFirst=h.byId('paramFile').onchange({target:{files:[first]}});
  await h.byId('paramFile').onchange({target:{files:[second]}});await h.flush();
  h.previews[0].resolve(importPreview('202',nativeCard(202,'B202',[literalField(1,'v',202)])));await h.flush();
  const shown=h.statusText();assert.equal(s.preview?.token,'202');
  first.gate.resolve('{not json');await readingFirst;await h.flush();
  assert.equal(h.statusText(),shown,'PARAM_IMPORT_STALE_PARSE_ERROR_IS_SILENT: the superseded read cannot replace the current status');
});

// Captured from the native bridge at c788e9cb: A.x=B.x=100 mm, C.x=@1:1 rebound to @2:1; D.n count 2 -> ratio 2.
const nativeA=nativeCard(1,'A',[literalField(1,'x',100)]),nativeB=nativeCard(2,'B',[literalField(1,'x',100)]);
const nativeC=nativeCard(3,'C',[refField(1,'x',1,1,mm(100))]),reboundC=nativeCard(3,'C',[refField(1,'x',2,1,mm(100))]);
const nativeD=nativeCard(4,'D',[literalField(1,'n',2,'count')]),retypedD=nativeCard(4,'D',[literalField(1,'n',2,'ratio')]);
const geometry={grids:[],gridSystems:[],datums:[],guides:[],timbers:[]};
const parameterPreview=(token,before,after)=>({valid:true,token,before:{parameters:before,...geometry},after:{parameters:after,...geometry},diagnostics:[],redeclaredReferences:[]});
test('PARAM_IMPACT_EQUAL_VALUE_REBIND_SHOWS_BOTH_IDENTITIES: an equal-value rebind lists the old and new source identities',async()=>{
  const all=[nativeA,nativeB,nativeC,nativeD],h=editorHarness({cards:all});h.open(3);await h.flush();
  const previewing=h.byId('paramPreview').onclick();await h.flush();
  h.previews[0].resolve(parameterPreview('31',all,[nativeA,nativeB,reboundC,nativeD]));await previewing;
  const impact=h.byId('paramResult').innerHTML;
  assert.match(impact,/C\.x/,'the rebound field is listed');
  assert.ok(impact.includes('#1:1'),'PARAM_IMPACT_EQUAL_VALUE_REBIND_SHOWS_BOTH_IDENTITIES: old source A.x #1:1 is shown: '+impact);
  assert.ok(impact.includes('#2:1'),'PARAM_IMPACT_EQUAL_VALUE_REBIND_SHOWS_BOTH_IDENTITIES: new source B.x #2:1 is shown: '+impact);
});
test('PARAM_IMPACT_EQUAL_VALUE_RETYPE_SHOWS_BOTH_TYPES: a count to ratio change with the same exact value lists both types',async()=>{
  const all=[nativeA,nativeB,nativeC,nativeD],h=editorHarness({cards:all});h.open(4);await h.flush();
  const previewing=h.byId('paramPreview').onclick();await h.flush();
  h.previews[0].resolve(parameterPreview('41',all,[nativeA,nativeB,nativeC,retypedD]));await previewing;
  const impact=h.byId('paramResult').innerHTML,row=impact.split('<li>').find(x=>x.includes('D.n'))||'';
  assert.ok(row,'the retyped field is listed');
  assert.ok(row.includes('數量')&&row.includes('比例'),'PARAM_IMPACT_EQUAL_VALUE_RETYPE_SHOWS_BOTH_TYPES: old count and new ratio types are shown: '+row);
});

test('PARAM_UNSENT_CONFIRM_RETIRES_NATIVE_CANDIDATE: a candidate whose confirm was never sent is cancelled natively once the editor gives it up',async()=>{
  const h=editorHarness({cards:[cardA]}),s=h.open(1);await h.flush();
  const previewing=h.byId('paramPreview').onclick();await h.flush();
  h.previews[0].resolve(parameterPreview('51',[cardA],[nativeCard(1,'A',[literalField(1,'x',12)])]));await previewing;
  assert.equal(s.preview?.token,'51');
  // The evidence preflight (EvidenceLinksApp is absent here) refuses before
  // engineering-confirm is submitted, so the native candidate is still live.
  s.evidenceAdoption={plan:{parameterId:1,fieldId:1}};
  await h.seam.confirm(s);
  assert.deepEqual(h.calls.filter(c=>c[0]==='confirm'),[],'engineering-confirm was never sent');
  h.ui.discard(s);await h.flush();
  assert.deepEqual(h.cancels,['51'],'PARAM_UNSENT_CONFIRM_RETIRES_NATIVE_CANDIDATE: the abandoned native candidate is cancelled');
});
test('PARAM_CONFIRMED_LAYOUT_REFUSAL_NOT_SUCCESS: a refused draft-position write after native acceptance is reported, not shown as complete success',async()=>{
  const h=harness({layoutResult:{ok:false,error:'canvas-pos refused'}});await h.confirm();
  assert.equal(h.commits,1);assert.equal(h.confirms,1);
  assert.deepEqual(h.calls.slice(0,2),[['confirm','original-preview'],['api','line canvas-pos parameter 0 120 90']]);
  assert.ok(!h.notices.some(n=>n[1]==='success'),'PARAM_CONFIRMED_LAYOUT_REFUSAL_NOT_SUCCESS: no unqualified success after the position write was refused');
  assert.ok(h.notices.some(n=>n[0].includes('canvas-pos refused')),'PARAM_CONFIRMED_LAYOUT_REFUSAL_NOT_SUCCESS: the refused position write is reported');
  await h.confirm();assert.equal(h.confirms,1,'the consumed token is never confirmed again');
});
