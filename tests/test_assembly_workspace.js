/* Actual workspace script in a Node VM. DOM/transport are fakes, not browser E2E.
 * The real ContextHistory checks the shared local/native undo ordering.
 * GEOMETRY_TEST_ASSEMBLY_WORKSPACE allows checking the same assertions on a baseline.
 */
'use strict';
const {test:nodeTest}=require('node:test'),assert=require('node:assert/strict');
const test=(name,fn)=>nodeTest(name,{timeout:5000},fn);
const fs=require('node:fs'),vm=require('node:vm');
const {ContextHistory}=require('../geometry-web/project-store.js');
const copy=structuredClone;
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};};
const tick=()=>new Promise(r=>setImmediate(r));
const rule=()=>({id:1,version:1,name:'框',slots:[{id:1,name:'主支'},{id:2,name:'副支'}],members:[{id:1,slotId:1},{id:2,slotId:2},{id:3,slotId:2}],joints:[{id:1,kind:'end-to-side',scope:'one',targetMember:1,terminatedMember:2,end:'start',side:'+u',dir:'u'}]});
const draft=(id='draft-A')=>({id,kind:'rule',base_ref:null,data:rule(),updated_at:'2026-10-01T00:00:00.000Z'});
function fixture(options={}){
  const elements=new Map(),listeners=new Map(),calls=[],removed=[],gate=deferred();
  const element=id=>{if(!elements.has(id))elements.set(id,{id,disabled:false,hidden:false,innerHTML:'',textContent:'',dataset:{},classList:{toggle(){}},attrs:{},
    setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];},append(){},prepend(){},remove(){},
    addEventListener(name,fn){(this.handlers||={})[name]=fn;},querySelector:()=>null,querySelectorAll:()=>[],close(){this.open=false;},showModal(){this.open=true;}});return elements.get(id);};
  const dialog=element('dialog');dialog.open=true;dialog.querySelectorAll=selector=>selector==='button,input,select'?[...elements.values()].filter(e=>e!==dialog):[];
  for(const id of ['asmName','asmConfirm','asmPreview','asmCancel','asmClose','asmNewRule','projectSave','asmDiagram','asmStatus'])element(id);
  const history=new ContextHistory(()=>({id:crypto.randomUUID(),assemblyDrafts:[],models:[],faceProjections:new Map()}));
  const context=()=>history.frame.context;
  const frameTokens=new WeakMap(),token=()=>{if(!options.frameTokens)return context().id;if(!frameTokens.has(history.frame))frameTokens.set(history.frame,crypto.randomUUID());return frameTokens.get(history.frame);};
  context().assemblyDrafts=[draft(),draft('draft-B')];
  const notify=()=>listeners.get('project-info-changed')?.();
  const ref={escape:v=>String(v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'),context,
    getProjectState:()=>({contextToken:token()}),assertEditable(){},getAssemblyDrafts:()=>copy(context().assemblyDrafts),
    setAssemblyDraft(d,expectedToken){assert.equal(expectedToken,token());history.push(history.snapshot(),'local');const found=context().assemblyDrafts.some(x=>x.id===d.id);context().assemblyDrafts=context().assemblyDrafts.map(x=>x.id===d.id?copy(d):x);if(!found)context().assemblyDrafts.push(copy(d));notify();},
    removeAssemblyDraft(id,expectedToken,record=true){assert.equal(expectedToken,token());if(record)history.push(history.snapshot(),'local');removed.push(id);context().assemblyDrafts=context().assemblyDrafts.filter(d=>d.id!==id);notify();}};
  let result={ok:true},world={rules:[],bindings:[]},failRead=false,ids={assemblyRule:2,assemblyBinding:1};
  const env={GeometryApplication:options.application||require('../geometry-app/application.js'),ReferenceWorkspace:ref,structuredClone,crypto,Map,Set,console,AbortSignal,setTimeout,
    window:{ContextOperations:require('../geometry-web/context-operations.js'),confirm:options.confirm,addEventListener:(name,fn)=>listeners.set(name,fn)},document:{createElement:()=>dialog,body:{append(){}},getElementById:element},
    WorkspaceShell:{attach(){},detach(){},refresh(){}},placeStudioLesson(){},renderObjects:async()=>{},toast(){},connection:{phase:'ready'},
    apiRequest:async cmd=>{calls.push(cmd);if(cmd.startsWith('assembly-confirm ')){await gate.promise;history.observe(cmd,result);notify();return result;}
      if(cmd==='assembly-read'){if(failRead){failRead=false;env.connection.phase='error';return {ok:false,transport:true,error:'Refresh unavailable'};}return {ok:true,revision:1,state:copy(world)};}
      if(cmd==='engineering-read')return {ok:true,revision:1,state:{materials:[],parameters:[]}};
      if(cmd==='newid')return {ok:true,...ids};
      return {ok:true,specs:[]};}};
  let source=fs.readFileSync(process.env.GEOMETRY_TEST_ASSEMBLY_WORKSPACE||require.resolve('../geometry-web/assembly-workspace.js'),'utf8');
  source=source.replace('return {open,close,flush,card,inspector,remove,','return {test:{setState:x=>s=x,getState:()=>s,confirm,diagram,preview,previewCopy,render,safe,changed,newDraft,newInstance,assertRepeatPreview,violationWords,shownViolations},open,close,flush,card,inspector,remove,');
  vm.runInNewContext(source,env);const w=env.window.AssemblyWorkspace,t=w.test;
  const state={context:token(),generation:1,draft:copy(context().assemblyDrafts[0]),draftsRef:context().assemblyDrafts,read:{state:world},engineering:{parameters:[],materials:[],specs:[]},preview:{valid:true,token:'candidate-A'},rotation:0,zoom:1};t.setState(state);
  return {w,t,state,context,history,ref,calls,removed,gate,element,env,notify,notifyLocal:previousContextToken=>listeners.get('project-local-history')?.({detail:{previousContextToken,contextToken:token()}}),setResult:r=>result=r,setWorld:w=>world=w,captureWorld:()=>{state.read={revision:1,state:copy(world)};},setIds:v=>ids=v,failNextRead:()=>failRead=true};
}

const bindingValue=id=>({id,name:'配置',rule:{id:1,version:1},slots:[1,2].map(slotId=>({slotId,A:null,B:null,contactFace:null,orientation:null}))});
const instanceRule=()=>({...rule(),joints:[
  {id:1,kind:'end-to-side',scope:'one',targetMember:1,terminatedMember:2,end:'start',side:'+u',dir:'u'},
  {id:2,kind:'end-to-side',scope:'one',targetMember:3,terminatedMember:2,end:'finish',side:'-u',dir:'u'},
]});
function instanceFixture(options={}){
  const f=fixture(options),r={value:instanceRule(),fingerprint:'a'.repeat(64)},b={value:bindingValue(4),complete:true};
  f.setWorld({rules:[r],bindings:[b],instances:[]});f.setIds({assemblyInstance:7});
  return {...f,r,b};
}
test('R06 workspace selects and restores exact derived outer edge keys',()=>{
 const f=instanceFixture(),key=[['e3',0,1]],other=[['e1',0,1]],data={id:7,name:'derived',bindingId:4,
  rule:{id:1,version:1,fingerprint:'a'.repeat(64)},surfaceId:10,layout:'bay-repeat',
  primaries:[1,2].map(k=>({key:k,at:{kind:'outline-edge',edgeKey:k===1?key:other},
   ends:{start:{kind:'timber',id:100},finish:{kind:'timber',id:101}}})),
  secondaryLines:[{key:1,at:{kind:'guide',id:13}}],omit:[]};
 f.state.draft={id:'derived-draft',kind:'instance',base_ref:null,data,updated_at:'2026-11-02T00:00:00Z'};
 f.context().assemblyDrafts=[copy(f.state.draft)];f.state.draftsRef=f.context().assemblyDrafts;
 f.state.surfaces=[{id:10,outerEdges:[{axis:'v',edgeKey:key},{axis:'v',edgeKey:other}]}];
 f.state.references={guides:[],grids:[],timbers:[]};f.t.render();
 assert.ok(f.element('asmEditor').innerHTML.includes('外輪廓來源鍵'));
 f.element('asmPrimaryEdge1').handlers.change({target:{value:JSON.stringify(other)}});
 assert.deepEqual(copy(f.state.draft.data.primaries[0].at),{kind:'outline-edge',edgeKey:other},'KILLER[r06-r41:workspace-select]');
 f.w.flush();assert.deepEqual(f.context().assemblyDrafts[0].data.primaries[0].at,{kind:'outline-edge',edgeKey:other});
 f.t.render();assert.ok(f.element('asmEditor').innerHTML.includes('&quot;e1&quot;'));
});
test('actual instance creation consumes the template before ID allocation and preserves host provenance',async()=>{
  const seen=[],members=[{memberId:9,role:'custom',guideId:0,dir:'-v',depthSide:'-n',ends:{start:{kind:'timber',id:0},finish:{kind:'timber',id:0}}}];
  const f=instanceFixture({application:{woodworking:{assemblyInstanceMembers(r){seen.push(copy(r));assert.ok(!f.calls.includes('newid'));return copy(members);}}}});
  await f.t.newInstance(4);const d=f.state.draft;
  assert.deepEqual(seen,[f.r.value]);assert.deepEqual(copy(d.data.members),members);
  assert.equal(d.data.id,7);assert.equal(d.data.bindingId,4);assert.equal(d.data.name,'配置・角材');
  assert.deepEqual(copy(d.data.rule),{id:1,version:1,fingerprint:'a'.repeat(64)});
  assert.equal(d.data.surfaceId,0);assert.equal(d.base_ref,null);assert.equal(f.calls.filter(c=>c==='newid').length,1);
});
test('instance policy rejection preserves the old draft and preview before ID allocation',async()=>{
  for(const change of [r=>r.members.pop(),r=>r.joints[0].kind='ortho-split',r=>r.joints[1].terminatedMember=3,r=>r.joints[1].end='start']){
    const f=instanceFixture();change(f.r.value);f.setWorld({rules:[f.r],bindings:[f.b],instances:[]});
    const before=localSnapshot(f);await assert.rejects(f.t.newInstance(4),/首版只支援|副支必須/);
    assert.equal(localSnapshot(f),before);assert.ok(!f.calls.some(c=>c==='newid'||c.startsWith('assembly-cancel ')));
  }
});
test('editing saved instance data bypasses creation defaults and retains its exact fingerprint',async()=>{
  const f=instanceFixture({application:{woodworking:{assemblyInstanceMembers(){assert.fail('saved data must not receive creation defaults');}}}});
  const source={id:7,name:'已儲存',bindingId:4,rule:{id:1,version:1,fingerprint:'a'.repeat(64)},surfaceId:31,
    members:[{memberId:1,role:'primary',guideId:12,dir:'-v',depthSide:'-n',ends:{start:{kind:'timber',id:50},finish:{kind:'timber',id:51}}}]};
  const record={value:{source},fingerprint:'b'.repeat(64)};
  f.setWorld({rules:[f.r],bindings:[f.b],instances:[record]});await f.t.newInstance(4,record);
  assert.deepEqual(copy(f.state.draft.data),source);assert.deepEqual(copy(f.state.draft.base_ref),{id:7,fingerprint:record.fingerprint});
  f.state.draft.data.name='修改';assert.equal(source.name,'已儲存');assert.ok(!f.calls.includes('newid'));
});
test('late instance allocation discards its result after a local edit',async()=>{
  const f=instanceFixture(),gate=deferred(),original=f.env.apiRequest;
  f.env.apiRequest=async cmd=>{if(cmd==='newid')await gate.promise;return original(cmd);};
  const pending=f.t.newInstance(4);await tick();f.state.draft.data.name='後續編輯';f.state.generation++;
  const before=localSnapshot(f);gate.resolve();await pending;assert.equal(localSnapshot(f),before);
});
test('confirming and incomplete bindings do not request instance recipes or IDs',async()=>{
  for(const confirming of [false,true]){
    const f=instanceFixture({application:{woodworking:{assemblyInstanceMembers(){assert.fail('blocked creation must not request defaults');}}}});
    if(confirming){f.state.confirming={};await f.t.newInstance(4);assert.deepEqual(f.calls,[]);}
    else{f.b.complete=false;f.setWorld({rules:[f.r],bindings:[f.b],instances:[]});await assert.rejects(f.t.newInstance(4),/請先選齊材料配置/);}
    assert.ok(!f.calls.includes('newid'));
  }
});
test('actual binding switch consumes injected compatibility and endpoint policies',async()=>{
  const calls=[],template={...require('../geometry-app/application.js').woodworking,
    canRetargetAssemblyInstance(members,r){calls.push(['compatibility',copy(members),copy(r)]);return true;},
    assemblyInstanceEnd(r,end){calls.push(['endpoint',end]);return {kind:'member',memberId:end==='start'?71:73};}};
  const f=instanceFixture({application:{woodworking:template}});await f.t.newInstance(4);
  const b2={value:{...bindingValue(8),rule:{id:1,version:2}},complete:true},r2={value:{...instanceRule(),version:2},fingerprint:'c'.repeat(64)};
  f.state.read.state.bindings.push(b2);f.state.read.state.rules.push(r2);f.t.render();
  await f.element('asmInstanceBinding').handlers.change({target:{value:'8'}});
  assert.equal(f.state.draft.data.bindingId,8);assert.equal(f.state.draft.data.rule.fingerprint,r2.fingerprint);
  assert.deepEqual(copy(f.state.draft.data.members.find(m=>m.role==='secondary').ends),{start:{kind:'member',memberId:71},finish:{kind:'member',memberId:73}});
  assert.equal(calls[0][0],'compatibility');assert.deepEqual(calls.slice(1),[['endpoint','start'],['endpoint','finish']]);
});
function contextFixture(){
  const f=fixture(),record={value:rule(),fingerprint:'a'.repeat(64)};
  f.setWorld({capabilities:['assembly-rule-authoring/1'],rules:[record,{value:{...rule(),version:2},fingerprint:'b'.repeat(64)}],bindings:[]});
  f.selection={kind:'assembly-rule',id:1,version:1,fingerprint:record.fingerprint};return f;
}
const localSnapshot=f=>JSON.stringify({drafts:f.context().assemblyDrafts,active:f.state.draft,preview:f.state.preview,generation:f.state.generation,undo:f.history.undo.length,redo:f.history.redo.length});
test('context entry pins the displayed exact version and leaves all material input explicitly unset',async()=>{
  const f=contextFixture();assert.equal(await f.w.createBindingFromRule(f.selection,()=>true),true);
  const d=f.t.getState().draft;assert.equal(d.data.rule.id,1);assert.equal(d.data.rule.version,1);assert.equal(d.base_ref.fingerprint,'a'.repeat(64));
  assert.equal(d.binding_intent.mode,'create');assert.ok(d.data.slots.every(v=>v.A===null&&v.B===null&&v.contactFace===null&&v.orientation===null));
  assert.equal(f.calls.filter(c=>c==='newid').length,1);assert.equal(f.calls.filter(c=>c==='assembly-cancel candidate-A').length,1);
});
test('same tuple changed or missing context source rejects before old input flush token cancellation and native allocation',async()=>{
  for(const kind of ['changed','missing','invalid-pin','capability','unchecked']){
    const f=contextFixture();f.state.draft.data.name='未失焦舊輸入';
    const world={capabilities:['assembly-rule-authoring/1'],rules:[{value:rule(),fingerprint:'a'.repeat(64)}],bindings:[]};
    if(kind==='changed')world.rules[0].fingerprint='c'.repeat(64);
    if(kind==='missing')world.rules=[];
    if(kind==='invalid-pin')f.selection.fingerprint=null;
    if(kind==='capability')world.capabilities=['assembly-timber-generation/1'];
    if(kind==='unchecked')delete world.capabilities;
    f.setWorld(world);const before=localSnapshot(f);
    await assert.rejects(f.w.createBindingFromRule(f.selection,()=>true));
    assert.equal(localSnapshot(f),before);assert.equal(f.calls.filter(c=>c==='newid'||c.startsWith('assembly-cancel ')).length,0);
  }
});
test('a repeated rejected context entry keeps the original displayed fingerprint',async()=>{
  const f=contextFixture();f.setWorld({capabilities:['assembly-rule-authoring/1'],rules:[{value:rule(),fingerprint:'b'.repeat(64)}],bindings:[]});const before=localSnapshot(f);
  for(let i=0;i<2;i++)await assert.rejects(f.w.createBindingFromRule(f.selection,()=>true));
  assert.equal(localSnapshot(f),before);assert.equal(f.selection.fingerprint,'a'.repeat(64));assert.ok(!f.calls.includes('newid'));
});
test('late context entry discards results after selection project or old-owner edit changes',async()=>{
  for(const change of ['selection','project','edit','close-reopen']){
    const f=contextFixture(),gate=deferred(),original=f.env.apiRequest;let selected=true,held=false;
    f.env.apiRequest=async cmd=>{if(cmd==='assembly-read'&&!held){held=true;await gate.promise;}return original(cmd);};
    const pending=f.w.createBindingFromRule(f.selection,()=>selected);await tick();
    if(change==='selection')selected=false;
    if(change==='project')f.history.frame={context:{id:'different-project',assemblyDrafts:[draft('different-draft')],models:[],faceProjections:new Map()},ids:new Map()};
    if(change==='edit'){f.state.draft.data.name='後續輸入';f.state.generation++;}
    if(change==='close-reopen'){f.w.close();await f.w.open();}
    const before=JSON.stringify(f.context().assemblyDrafts),undo=f.history.undo.length;
    gate.resolve();assert.equal(await pending,false);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.history.undo.length,undo);assert.ok(!f.calls.includes('newid'));
  }
});
test('double context activation creates only one draft and one native ID request',async()=>{
  const f=contextFixture(),gate=deferred(),original=f.env.apiRequest;let held=false;
  f.env.apiRequest=async cmd=>{if(cmd==='assembly-read'&&!held){held=true;await gate.promise;}return original(cmd);};
  const first=f.w.createBindingFromRule(f.selection,()=>true);await tick();assert.equal(await f.w.createBindingFromRule(f.selection,()=>true),false);gate.resolve();assert.equal(await first,true);
  assert.equal(f.context().assemblyDrafts.filter(d=>d.kind==='binding').length,1);assert.equal(f.calls.filter(c=>c==='newid').length,1);
});
test('declining the existing leave gate preserves the old draft owner and pending token',async()=>{
  const f=contextFixture();f.env.window.DraftGate={ask:()=>false};const before=localSnapshot(f);
  assert.equal(await f.w.createBindingFromRule(f.selection,()=>true),false);assert.equal(localSnapshot(f),before);assert.equal(f.calls.filter(c=>c.startsWith('assembly-cancel ')).length,0);
});
function idFixture(kind,occupied,reserved,start){
  const f=fixture();f.state.draft=null;f.state.preview=null;
  const rules=kind==='rule'?occupied.map(id=>({value:{...rule(),id},fingerprint:'a'.repeat(64)})):[{value:rule(),fingerprint:'a'.repeat(64)}];
  f.setWorld({rules,bindings:kind==='binding'?occupied.map(id=>({value:bindingValue(id),fingerprint:'b'.repeat(64)})):[]});
  f.captureWorld();
  f.context().assemblyDrafts=reserved.map(id=>({id:'reserved-'+id,kind,base_ref:null,data:kind==='rule'?{...rule(),id}:bindingValue(id),updated_at:'2026-10-01T00:00:00Z'}));
  f.setIds({assemblyRule:start,assemblyBinding:start});return f;
}
test('new and copied rules/bindings skip interleaved native and draft IDs after uint32 wrap',async()=>{
  for(const kind of ['rule','binding'])for(const copied of [false,true]){
    const f=idFixture(kind,[2,4,0xffffffff],[1,3,5],1),source=copied&&kind==='rule'?{value:{...rule(),id:2},fingerprint:'a'.repeat(64)}:null;
    const before=JSON.stringify(f.context().assemblyDrafts);await f.t.newDraft(kind,source);
    assert.equal(f.state.draft.data.id,6);assert.equal(JSON.stringify(f.context().assemblyDrafts.slice(0,3)),before);
    if(kind==='binding')assert.equal(f.state.draft.binding_intent.mode,'create');
    if(source){assert.equal(source.value.id,2);assert.deepEqual(f.state.draft.data.joints,source.value.joints);}
  }
});
test('reserved MAX wraps to a positive free ID without exceeding uint32',async()=>{
  for(const kind of ['rule','binding']){const f=idFixture(kind,[1,3],[0xffffffff,2],0xffffffff);await f.t.newDraft(kind);assert.equal(f.state.draft.data.id,4);}
});
test('new rule versions retain identity, reserve draft versions and reject the version ceiling atomically',async()=>{
  const source={value:rule(),fingerprint:'a'.repeat(64)},f=idFixture('rule',[1],[1],2);
  f.context().assemblyDrafts[0].data.version=2;await f.t.newDraft('rule',source,true);
  assert.equal(f.state.draft.data.id,1);assert.equal(f.state.draft.data.version,3);assert.equal(f.state.draft.base_ref.fingerprint,source.fingerprint);
  f.context().assemblyDrafts[0].data.version=0xffffffff;
  const before=JSON.stringify(f.context().assemblyDrafts),active=f.state.draft.id;
  await assert.rejects(f.t.newDraft('rule',source,true),/版本已達上限/);
  assert.equal(f.state.draft.id,active);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);
});
test('local slot/member/joint controls wrap MAX without changing existing identities',async()=>{
  const f=fixture(),d=f.state.draft.data;
  d.slots=[{id:0xffffffff,name:'極限槽位'}];d.members=[{id:1,slotId:0xffffffff},{id:0xffffffff,slotId:0xffffffff}];
  d.joints=[{...d.joints[0],id:0xffffffff,targetMember:1,terminatedMember:0xffffffff}];f.t.render();
  for(const [button,list,id] of [['asmAddSlot','slots',1],['asmAddMember','members',2],['asmAddJoint','joints',1]]){
    await f.element(button).handlers.click();assert.equal(d[list].at(-1).id,id);assert.ok(d[list].some(item=>item.id===0xffffffff));
  }
});
test('a new or legacy binding draft never previews an update to a subsequently occupied ID',async()=>{
  for(const legacy of [false,true]){const f=idFixture('binding',[],[],1);await f.t.newDraft('binding');
    if(legacy)delete f.state.draft.binding_intent;
    f.setWorld({rules:[{value:rule()}],bindings:[{value:bindingValue(1)}]});
    const before=JSON.stringify(f.context().assemblyDrafts);f.env.fetch=()=>{throw Error('must not submit');};
    await assert.rejects(f.t.preview(),/身分已被占用/);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.state.preview,null);
  }
});
test('explicit binding edits keep identity and reject changed, removed or replaced source values',async()=>{
  for(const changed of ['changed','removed','replaced']){
    const f=idFixture('binding',[2],[],3),source={value:bindingValue(2)};await f.t.newDraft('binding',source);
    assert.equal(f.state.draft.data.id,2);assert.equal(f.state.draft.binding_intent.mode,'update');
    assert.deepEqual(f.state.draft.binding_intent.source,source.value);f.state.draft.data.name='編輯值';
    f.setWorld({rules:[{value:rule()}],bindings:changed==='removed'?[]:[{value:{...bindingValue(2),name:changed}}]});
    f.env.fetch=()=>{throw Error('must not submit');};await assert.rejects(f.t.preview(),/原始配置已變更或移除/);
    assert.equal(f.state.draft.data.name,'編輯值');assert.equal(f.state.preview,null);
  }
});
test('unchanged explicit binding edits and unoccupied legacy creations reach revision-scoped preview',async()=>{
  for(const editing of [false,true]){
    const f=idFixture('binding',editing?[2]:[],[],3);await f.t.newDraft('binding',editing?{value:bindingValue(2)}:null);
    if(!editing)delete f.state.draft.binding_intent;
    else f.state.draft.binding_intent.source=Object.fromEntries(Object.entries(f.state.draft.binding_intent.source).reverse());
    f.state.draft.data.name='確定編輯';let submitted;f.env.checkApiSession=()=>{};
    f.env.fetch=async(url,request)=>{submitted=JSON.parse(request.body);return {ok:true,json:async()=>({ok:true,preview:{token:'p',valid:true,impact:{schema:'candidate-geometry/1',timbers:[],guides:[]},before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})};};
    await f.t.preview();assert.equal(submitted.expectedRevision,1);assert.equal(submitted.operations[0].value.id,editing?2:3);assert.equal(f.state.preview.valid,true);
    assert.equal(submitted.operations[0].op,editing?'edit-binding':'create-binding');
    if(editing){assert.equal(submitted.operations[0].id,2);assert.equal(submitted.operations[0].expectedFingerprint,'b'.repeat(64));}
  }
});
test('missing native binding fingerprint refuses an explicit edit without submitting or discarding its draft',async()=>{
  const f=idFixture('binding',[2],[],3);await f.t.newDraft('binding',{value:bindingValue(2)});
  f.setWorld({rules:[{value:rule()}],bindings:[{value:bindingValue(2)}]});
  f.env.fetch=()=>{throw Error('must not submit');};const before=JSON.stringify(f.context().assemblyDrafts);
  await assert.rejects(f.t.preview(),/缺少配置來源指紋/);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.state.preview,null);
});

const publishedRule=(value=rule(),fingerprint='a'.repeat(64))=>({value,fingerprint});
test('binding creation rejects replaced or removed captured rules without changing the active draft or history',async()=>{
  for(const removed of [false,true]){
    const f=fixture(),source=publishedRule(),fresh=publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'b'.repeat(64));
    f.setWorld({rules:removed?[]:[fresh],bindings:[]});
    f.state.draft.data.name='尚未 flush 的原草稿';
    const before=JSON.stringify(f.context().assemblyDrafts),active=JSON.stringify(f.state.draft),preview=f.state.preview,history=f.history.undo.length;
    await assert.rejects(f.t.newDraft('binding',source),/原始規則版本已變更或移除/);
    assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(JSON.stringify(f.state.draft),active);
    assert.equal(f.history.undo.length,history);assert.equal(f.state.preview,preview);
    assert.ok(!f.calls.some(c=>c==='newid'||c.startsWith('assembly-preview')||c.startsWith('assembly-cancel')));
  }
});
test('binding creation refuses malformed fixed rule identities and absent native fingerprints',async()=>{
  const bad=[r=>r.value.id=0,r=>r.value.id=0x100000000,r=>r.value.id=1.5,r=>r.value.version=0,r=>r.value.version=0x100000000,
    r=>r.fingerprint=null,r=>r.fingerprint='a'.repeat(63),r=>r.fingerprint='A'.repeat(64),r=>r.fingerprint='z'.repeat(64),r=>r.fingerprint=['a'.repeat(64)]];
  for(const mutate of bad){const f=fixture(),source=publishedRule();mutate(source);f.setWorld({rules:[copy(source)],bindings:[]});
    const active=JSON.stringify(f.state.draft),before=JSON.stringify(f.context().assemblyDrafts);
    await assert.rejects(f.t.newDraft('binding',source),/固定規則來源不合法/);
    assert.equal(JSON.stringify(f.state.draft),active);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.history.undo.length,0);
  }
  const f=fixture();f.setWorld({rules:[{value:rule()}],bindings:[]});
  await assert.rejects(f.t.newDraft('binding'),/固定規則來源不合法/);
});
test('new binding drafts retain the exact fresh rule provenance for both selected and null-source creation',async()=>{
  for(const selected of [false,true]){const f=idFixture('binding',[],[],3),source=publishedRule();await f.t.newDraft('binding',selected?source:null);
    assert.deepEqual(copy(f.state.draft.base_ref),{id:1,version:1,fingerprint:source.fingerprint});
    assert.deepEqual(copy(f.state.draft.data.rule),{id:1,version:1});assert.equal(f.state.draft.binding_intent.mode,'create');
    for(const slot of f.state.draft.data.slots)for(const field of ['A','B','contactFace','orientation'])assert.equal(slot[field],null);
    const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
    const bytes=await P.pack('reset\n',{projectId:'fixed-binding',name:'組構',sources:[],faces:[],assemblyDrafts:{schema:P.ASSEMBLY_DRAFT_SCHEMA,records:[copy(f.state.draft)]}},new Map(),zip);
    const archive=await P.unpack(bytes,zip);assert.equal(archive.manifest.format,P.ASSEMBLY_FORMAT);
    assert.deepEqual(archive.manifest.assemblyDrafts.records[0],copy(f.state.draft));
  }
});
test('binding preview rejects changed, removed, or mismatched captured rule provenance before any submission',async()=>{
  for(const changed of ['replaced','removed','mismatched']){const f=idFixture('binding',[],[],3);await f.t.newDraft('binding',publishedRule());
    f.state.draft.data.name='保留配置';f.w.flush();
    const fresh=publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'b'.repeat(64));
    if(changed==='mismatched'){f.state.draft.data.rule.version=2;f.w.flush();f.setWorld({rules:[publishedRule(),publishedRule({...rule(),version:2})],bindings:[]});}
    else f.setWorld({rules:changed==='removed'?[]:[fresh],bindings:[]});
    const before=JSON.stringify(f.context().assemblyDrafts),active=JSON.stringify(f.state.draft),history=f.history.undo.length;
    let sends=0;f.env.fetch=()=>{sends++;throw Error('unexpected submission');};
    await assert.rejects(f.t.preview(),/材料配置的規則來源已變更或移除/);
    assert.equal(sends,0);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(JSON.stringify(f.state.draft),active);
    assert.equal(f.history.undo.length,history);assert.equal(f.state.preview,null);
  }
});
test('explicit binding rule mapping captures only the applied selection and persists provenance-only changes',async()=>{
  const f=idFixture('binding',[],[],3);await f.t.newDraft('binding',publishedRule());
  const old=copy(f.state.draft.base_ref),fresh=publishedRule(rule(),'b'.repeat(64));f.state.read.state.rules=[fresh];
  const before=JSON.stringify(f.state.draft.data);f.t.render();f.element('asmBindingRule').value='1:1';await f.element('asmBindingRule').handlers.change();
  assert.deepEqual(copy(f.state.draft.base_ref),old);await f.element('asmCancelMapping').handlers.click();assert.deepEqual(copy(f.state.draft.base_ref),old);
  f.element('asmBindingRule').value='1:1';await f.element('asmBindingRule').handlers.change();
  for(const slot of fresh.value.slots)f.element('asmMap'+slot.id).value=String(slot.id);
  await f.element('asmApplyMapping').handlers.click();
  assert.equal(JSON.stringify(f.state.draft.data),before);assert.deepEqual(copy(f.state.draft.base_ref),{id:1,version:1,fingerprint:fresh.fingerprint});
  assert.deepEqual(f.context().assemblyDrafts.find(d=>d.id===f.state.draft.id).base_ref,copy(f.state.draft.base_ref));
  f.setWorld({rules:[fresh],bindings:[]});let submitted;f.env.checkApiSession=()=>{};
  f.env.fetch=async(url,request)=>{submitted=JSON.parse(request.body);return {ok:true,json:async()=>({ok:true,preview:{token:'new',valid:true,impact:{schema:'candidate-geometry/1',timbers:[],guides:[]},before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})};};
  await f.t.preview();assert.equal(submitted.operations[0].op,'create-binding');assert.equal(f.state.preview.valid,true);
});
test('legacy null rule provenance still previews through native validation and existing binding edits keep their intent',async()=>{
  for(const edit of [false,true]){const f=idFixture('binding',edit?[2]:[],[],3);await f.t.newDraft('binding',edit?{value:bindingValue(2)}:null);
    f.state.draft.base_ref=null;f.state.draft.data.name='既有相容';let submitted;f.env.checkApiSession=()=>{};
    f.env.fetch=async(url,request)=>{submitted=JSON.parse(request.body);return {ok:true,json:async()=>({ok:true,preview:{token:'legacy',valid:true,impact:{schema:'candidate-geometry/1',timbers:[],guides:[]},before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})};};
    await f.t.preview();assert.equal(submitted.operations[0].op,edit?'edit-binding':'create-binding');
    if(edit){assert.equal(f.state.draft.binding_intent.mode,'update');assert.deepEqual(f.state.draft.binding_intent.source,bindingValue(2));}
  }
});
test('binding rule provenance accepts uint32 MAX and rejects malformed stored refs before preview submission',async()=>{
  const f=idFixture('binding',[],[],3),source=publishedRule({...rule(),id:0xffffffff,version:0xffffffff});f.setWorld({rules:[source],bindings:[]});
  await f.t.newDraft('binding',source);assert.deepEqual(copy(f.state.draft.base_ref),{id:0xffffffff,version:0xffffffff,fingerprint:source.fingerprint});
  for(const mutate of [ref=>ref.id=0,ref=>ref.version=0,ref=>ref.fingerprint='A'.repeat(64),ref=>ref.fingerprint=['a'.repeat(64)]]){
    const g=idFixture('binding',[],[],3);await g.t.newDraft('binding');mutate(g.state.draft.base_ref);g.w.flush();
    const before=JSON.stringify(g.context().assemblyDrafts);let sends=0;g.env.fetch=()=>{sends++;throw Error('unexpected submission');};
    await assert.rejects(g.t.preview(),/材料配置的規則來源已變更或移除/);assert.equal(sends,0);assert.equal(JSON.stringify(g.context().assemblyDrafts),before);
  }
});
test('explicit new-version mapping keeps typed sources and its fixed provenance through undo and redo',async()=>{
  const f=idFixture('binding',[],[],3),old=publishedRule(),fresh=publishedRule({...rule(),version:2,slots:[{id:7,name:'新主支'},{id:8,name:'新副支'}]},'b'.repeat(64));
  f.setWorld({rules:[old,fresh],bindings:[]});await f.t.newDraft('binding',old);
  f.state.draft.data.slots[0].A={kind:'parameter',parameterId:0,fieldId:0};f.state.draft.data.slots[1].B={kind:'material',id:4,version:2,field:'B'};f.w.flush();
  const previous=copy(f.state.draft);f.t.render();f.element('asmBindingRule').value='1:2';await f.element('asmBindingRule').handlers.change();
  f.element('asmMap7').value='1';f.element('asmMap8').value='2';await f.element('asmApplyMapping').handlers.click();
  const applied=copy(f.state.draft);assert.deepEqual(applied.data.rule,{id:1,version:2});assert.deepEqual(applied.base_ref,{id:1,version:2,fingerprint:fresh.fingerprint});
  assert.deepEqual(applied.data.slots[0].A,previous.data.slots[0].A);assert.deepEqual(applied.data.slots[1].B,previous.data.slots[1].B);
  assert.deepEqual(applied.data.slots.map(s=>s.slotId),[7,8]);
  assert.equal(f.history.step('undo'),true);f.notify();assert.deepEqual(copy(f.state.draft),previous);
  assert.equal(f.history.step('redo'),true);f.notify();assert.deepEqual(copy(f.state.draft),applied);
  const live=fixture({frameTokens:true}),initial=copy(live.state.draft);
  live.state.draft.data.name='follow local undo';live.w.flush();const edited=copy(live.state.draft),firstToken=live.state.context;
  assert.equal(live.history.step('undo'),true);live.notifyLocal(firstToken);live.notify();
  assert.equal(live.w.isOpen,true);assert.deepEqual(copy(live.state.draft),initial);assert.notEqual(live.state.context,firstToken);
  const undoToken=live.state.context;assert.equal(live.history.step('redo'),true);live.notifyLocal(undoToken);live.notify();
  assert.equal(live.w.isOpen,true);assert.deepEqual(copy(live.state.draft),edited);
  const originalContext=live.context();live.history.replace({id:'other-project',assemblyDrafts:[],models:[],faceProjections:new Map()});live.notify();assert.equal(live.w.isOpen,false);
  live.history.step('undo');assert.equal(live.context(),originalContext);live.notify();assert.equal(live.w.isOpen,false);
  const pending=fixture({frameTokens:true}),readGate=deferred(),request=pending.env.apiRequest;
  pending.state.draft.data.name='pending reopen';pending.w.flush();
  pending.env.apiRequest=cmd=>cmd==='assembly-read'?readGate.promise:request(cmd);
  const reopening=pending.w.open(),rejected=assert.rejects(reopening,/專案或工作區已切換/),pendingToken=pending.ref.getProjectState().contextToken;
  assert.equal(pending.history.step('undo'),true);pending.notifyLocal(pendingToken);pending.notify();
  assert.equal(pending.w.isOpen,false);readGate.resolve({ok:true,revision:1,state:{rules:[],bindings:[]}});await rejected;
  assert.equal(pending.w.isOpen,false);
});
test('late binding allocation after a project switch never inserts its captured rule into the new project',async()=>{
  const f=fixture(),source=publishedRule(),allocation=deferred(),original=f.env.apiRequest;f.setWorld({rules:[source],bindings:[]});
  f.env.apiRequest=async cmd=>{const result=await original(cmd);if(cmd==='newid')await allocation.promise;return result;};
  const oldContext=f.context(),before=JSON.stringify(oldContext.assemblyDrafts),pending=f.t.newDraft('binding',source);await tick();
  const next={id:'other-context',assemblyDrafts:[draft('unrelated')],models:[],faceProjections:new Map()};f.history.frame={context:next,ids:new Map()};f.notify();
  allocation.resolve();await pending;assert.equal(JSON.stringify(oldContext.assemblyDrafts),before);assert.deepEqual(next.assemblyDrafts,[draft('unrelated')]);
  assert.equal(f.history.undo.length,0);assert.equal(f.w.isOpen,false);
});

test('published binding edits reject changed captured rule contents before flushing or allocating',async()=>{
  for(const removed of [false,true]){
    const f=fixture(),source={value:bindingValue(2),fingerprint:'b'.repeat(64)},old=publishedRule();
    f.setWorld({rules:[old],bindings:[source]});f.captureWorld();
    f.state.draft.data.name='尚未 flush 的原草稿';
    const before=JSON.stringify(f.context().assemblyDrafts),active=JSON.stringify(f.state.draft),preview=f.state.preview;
    const replacement=publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'c'.repeat(64));
    f.setWorld({rules:removed?[]:[replacement],bindings:removed?[]:[copy(source)]});
    await assert.rejects(f.t.newDraft('binding',source),/固定規則版本已變更或移除/);
    assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(JSON.stringify(f.state.draft),active);
    assert.equal(f.history.undo.length,0);assert.equal(f.state.preview,preview);
    assert.ok(!f.calls.some(c=>c==='newid'||c.startsWith('assembly-cancel')||c.startsWith('assembly-preview')));
  }
});
test('published binding edits require a valid previously displayed native rule fingerprint',async()=>{
  for(const missing of [false,true]){
    const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64)};
    if(missing)f.state.read.state.rules=[];else f.state.read.state.rules[0].fingerprint=null;
    const before=JSON.stringify(f.context().assemblyDrafts);
    await assert.rejects(f.t.newDraft('binding',source),/固定規則來源不合法/);
    assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.history.undo.length,0);
    assert.equal(f.state.draft,null);assert.deepEqual(f.calls,[]);
  }
});
test('repeated published binding edit attempts retain the first captured rule despite fresh reads',async()=>{
  const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64)};
  f.setWorld({rules:[publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'c'.repeat(64))],bindings:[copy(source)]});
  const before=JSON.stringify(f.context().assemblyDrafts);
  for(let attempt=0;attempt<2;attempt++)await assert.rejects(f.t.newDraft('binding',source),/固定規則版本已變更或移除/);
  assert.equal(f.state.read.state.rules[0].fingerprint,'c'.repeat(64));
  assert.equal(f.state.draft,null);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.history.undo.length,0);
  assert.ok(!f.calls.some(c=>c==='newid'||c.startsWith('assembly-cancel')||c.startsWith('assembly-preview')));
});
test('published edit handlers pin the displayed rule before any refresh and reject repeated old UI clicks',async()=>{
  for(const refreshedBeforeClick of [false,true]){
    const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64),complete:false,effective:[]};
    f.setWorld({rules:[publishedRule()],bindings:[source]});f.captureWorld();
    f.state.record=f.state.read.state.bindings[0];f.state.kind='assembly-binding';f.t.render();
    const click=f.element('asmEdit').handlers.click,before=JSON.stringify(f.context().assemblyDrafts);
    const fresh=publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'c'.repeat(64));
    f.setWorld({rules:[fresh],bindings:[copy(source)]});if(refreshedBeforeClick)f.captureWorld();
    for(let attempt=0;attempt<2;attempt++){await click();assert.equal(f.state.draft,null);assert.match(f.element('asmStatus').textContent,/固定規則版本已變更或移除/);}
    assert.equal(JSON.stringify(f.context().assemblyDrafts),before);assert.equal(f.history.undo.length,0);
    assert.ok(!f.calls.some(c=>c==='newid'||c.startsWith('assembly-cancel')||c.startsWith('assembly-preview')));
    await f.w.open('assembly-binding',2);await f.element('asmEdit').handlers.click();
    const reopened=f.t.getState();assert.equal(reopened.draft.binding_intent.mode,'update');
    assert.deepEqual(copy(reopened.draft.base_ref),{id:1,version:1,fingerprint:fresh.fingerprint});
  }
});
test('a missing displayed rule fingerprint cannot be upgraded by retry but a fresh reopen can edit',async()=>{
  for(const missing of [false,true]){
    const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64),complete:false,effective:[]};
    const old=publishedRule();if(missing)f.setWorld({rules:[],bindings:[source]});else f.setWorld({rules:[{...old,fingerprint:null}],bindings:[source]});
    f.captureWorld();f.state.record=f.state.read.state.bindings[0];f.state.kind='assembly-binding';f.t.render();
    const click=f.element('asmEdit').handlers.click;
    await click();assert.match(f.element('asmStatus').textContent,/固定規則來源不合法/);
    f.setWorld({rules:[old],bindings:[source]});f.captureWorld();await click();
    assert.match(f.element('asmStatus').textContent,/固定規則來源不合法/);assert.equal(f.state.draft,null);
    assert.equal(f.history.undo.length,0);assert.deepEqual(f.calls,[]);
    await f.w.open('assembly-binding',2);await f.element('asmEdit').handlers.click();
    assert.deepEqual(copy(f.t.getState().draft.base_ref),{id:1,version:1,fingerprint:old.fingerprint});
  }
});
test('published binding edit provenance survives archive and rejects a same-value recreation with changed rule contents',async()=>{
  const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64)};
  await f.t.newDraft('binding',source);f.state.draft.data.name='保留編輯';f.w.flush();
  assert.deepEqual(copy(f.state.draft.binding_intent),{mode:'update',source:source.value});
  const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
  const bytes=await P.pack('reset\n',{projectId:'binding-edit',name:'固定編輯',sources:[],faces:[],assemblyDrafts:{schema:P.ASSEMBLY_DRAFT_SCHEMA,records:[copy(f.state.draft)]}},new Map(),zip);
  const archive=await P.unpack(bytes,zip);assert.deepEqual(archive.manifest.assemblyDrafts.records[0],copy(f.state.draft));
  const fresh=publishedRule({...rule(),joints:rule().joints.map(j=>({...j,side:'-u'}))},'c'.repeat(64));
  f.setWorld({rules:[fresh],bindings:[copy(source)]});
  const before=JSON.stringify(f.context().assemblyDrafts),active=JSON.stringify(f.state.draft),history=f.history.undo.length;
  let sends=0;f.env.fetch=()=>{sends++;throw Error('unexpected submission');};
  await assert.rejects(f.t.preview(),/材料配置的規則來源已變更或移除/);
  assert.deepEqual(copy(f.state.draft.base_ref),{id:1,version:1,fingerprint:'a'.repeat(64)});
  assert.equal(sends,0);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);
  assert.equal(JSON.stringify(f.state.draft),active);assert.equal(f.history.undo.length,history);assert.equal(f.state.preview,null);
});
test('explicit published binding version mapping updates its rule pin while retaining edit intent',async()=>{
  const f=idFixture('binding',[2],[],3),source={value:bindingValue(2),fingerprint:'b'.repeat(64)};
  const old=publishedRule(),fresh=publishedRule({...rule(),version:2},'c'.repeat(64));
  f.setWorld({rules:[old,fresh],bindings:[copy(source)]});await f.t.newDraft('binding',source);
  f.state.draft.data.slots[0].A={kind:'parameter',parameterId:0,fieldId:0};f.w.flush();
  f.t.render();f.element('asmBindingRule').value='1:2';await f.element('asmBindingRule').handlers.change();
  f.element('asmMap1').value='1';f.element('asmMap2').value='2';await f.element('asmApplyMapping').handlers.click();
  assert.deepEqual(copy(f.state.draft.base_ref),{id:1,version:2,fingerprint:fresh.fingerprint});
  assert.deepEqual(copy(f.state.draft.binding_intent),{mode:'update',source:source.value});
  assert.deepEqual(copy(f.state.draft.data.slots[0].A),{kind:'parameter',parameterId:0,fieldId:0});
  let submitted;f.env.checkApiSession=()=>{};
  f.env.fetch=async(url,request)=>{submitted=JSON.parse(request.body);return {ok:true,json:async()=>({ok:true,preview:{token:'mapped-edit',valid:true,impact:{schema:'candidate-geometry/1',timbers:[],guides:[]},before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})};};
  await f.t.preview();assert.equal(submitted.operations[0].op,'edit-binding');
  assert.deepEqual(submitted.operations[0].value.rule,{id:1,version:2});assert.equal(f.state.preview.valid,true);
});

test('confirm locks actual handlers, inputs, navigation and repeated clicks until reply',async()=>{
  const f=fixture(),pending=f.t.confirm();await tick();let entered=false;
  assert.equal(f.w.canCloseForRecovery,false);
  await f.t.safe(()=>entered=true)();const duplicate=f.t.confirm();f.w.close();await f.w.open();await f.w.remove('assembly-rule',1);
  assert.equal(entered,false);assert.equal(f.w.isOpen,true);assert.equal(f.element('asmName').disabled,true);assert.equal(f.element('asmClose').disabled,true);
  assert.equal(f.calls.filter(c=>c.startsWith('assembly-confirm ')).length,1);
  f.gate.resolve();await pending;await duplicate;assert.deepEqual(f.removed,['draft-A']);assert.deepEqual(f.context().assemblyDrafts.map(d=>d.id),['draft-B']);
  assert.equal(f.element('projectSave').disabled,false);assert.equal(f.history.undo.length,1);
  f.history.observe('line undo',{ok:true});assert.deepEqual(f.context().assemblyDrafts.map(d=>d.id),['draft-A','draft-B']);
  f.history.observe('line redo',{ok:true});assert.deepEqual(f.context().assemblyDrafts.map(d=>d.id),['draft-B']);
});
test('a same-workspace external draft switch never cleans the newly selected draft',async()=>{
  const f=fixture(),pending=f.t.confirm();await tick();f.state.draft=copy(f.context().assemblyDrafts[1]);f.state.generation++;
  f.gate.resolve();await pending;assert.deepEqual(f.removed,[]);assert.equal(f.state.draft.id,'draft-B');assert.equal(f.context().assemblyDrafts.length,2);
});
test('an external edit after submission survives both active and persisted content checks',async()=>{
  for(const active of [true,false]){const f=fixture(),pending=f.t.confirm();await tick();
    f.context().assemblyDrafts[0].data.name='後續修改';if(active){f.state.draft.data.name='後續修改';f.state.generation++;}
    f.gate.resolve();await pending;assert.deepEqual(f.removed,[]);assert.equal(f.context().assemblyDrafts[0].data.name,'後續修改');
    f.w.close();assert.equal(f.context().assemblyDrafts[0].data.name,'後續修改');await f.w.open();assert.equal(f.ref.getAssemblyDrafts()[0].data.name,'後續修改');}
});
test('late confirm in a replaced project does not delete or redraw the new context',async()=>{
  const f=fixture(),pending=f.t.confirm();await tick();f.history.frame={context:{id:'next',assemblyDrafts:[draft('new-context')],models:[],faceProjections:new Map()},ids:new Map()};f.notify();
  f.gate.resolve();await pending;assert.deepEqual(f.removed,[]);assert.equal(f.context().assemblyDrafts[0].id,'new-context');assert.equal(f.w.isOpen,false);
});
test('a rejected confirm preserves drafts, drops its old token and permits closing',async()=>{
  const f=fixture();f.setResult({ok:false,error:'STALE'});const pending=f.t.confirm();f.gate.resolve();await assert.rejects(pending,/STALE/);
  assert.equal(f.state.preview,null);assert.equal(f.context().assemblyDrafts.length,2);assert.equal(f.history.undo.length,0);assert.equal(f.element('projectSave').disabled,false);
  await f.t.confirm();assert.equal(f.calls.filter(c=>c.startsWith('assembly-confirm ')).length,1);f.w.close();assert.equal(f.w.isOpen,false);
});
test('an unresolved transport result keeps editing locked and never resends on recovery',async()=>{
  const f=fixture();f.setResult({ok:false,transport:true,error:'結果尚未確認'});f.env.connection.phase='error';const pending=f.t.confirm();f.gate.resolve();await tick();
  assert.equal(f.state.preview,null);assert.equal(f.element('asmName').disabled,true);assert.equal(f.context().assemblyDrafts.length,2);
  assert.equal(f.w.canCloseForRecovery,true);f.w.close();assert.equal(f.w.isOpen,false);assert.equal(f.w.canCloseForRecovery,false);
  f.env.connection.phase='ready';await pending;assert.equal(f.element('projectSave').disabled,false);assert.equal(f.state.preview,null);assert.deepEqual(f.removed,[]);
  await f.t.confirm();assert.equal(f.calls.filter(c=>c.startsWith('assembly-confirm ')).length,1);
});
test('known committed result plus refresh failure never claims its removed draft was retained',async()=>{
  const f=fixture();f.failNextRead();const pending=f.t.confirm();f.gate.resolve();await tick();
  assert.deepEqual(f.removed,['draft-A']);assert.equal(f.history.undo.length,1);
  assert.match(f.element('asmStatus').textContent,/已套用.*畫面更新失敗/);assert.doesNotMatch(f.element('asmStatus').textContent,/草稿仍保留|結果尚未確認/);
  f.env.connection.phase='ready';await pending;assert.match(f.element('asmStatus').textContent,/已套用且畫面已更新/);
  assert.equal(f.calls.filter(c=>c.startsWith('assembly-confirm ')).length,1);
});
test('endpoint and direction choices change drawn SVG attributes, not only text',()=>{
  const f=fixture(),draw=()=>{f.t.diagram();return f.element('asmDiagram').innerHTML;};
  const start=draw();f.state.draft.data.joints[0].end='finish';const finish=draw();
  assert.match(start,/<circle data-end="start" cx="48"/);assert.match(finish,/<circle data-end="start" cx="126"/);
  assert.match(start,/<line data-direction-axis="u" x1="0" y1="0" x2="30" y2="0"/);
  f.state.draft.data.joints[0].dir='v';assert.match(draw(),/<line data-direction-axis="v" x1="0" y1="0" x2="0" y2="30"/);
  const definition=JSON.stringify(f.state.draft.data);f.state.rotation=90;f.state.zoom=1.5;draw();assert.equal(JSON.stringify(f.state.draft.data),definition);
});
test('all four sides and ortho-split preserve exact occurrence and endpoint identities',()=>{
  const f=fixture();Object.assign(f.state.draft.data.joints[0],{kind:'ortho-split',continuousMember:1,splitMembers:[2,3]});
  for(const [side,opposite] of [['+u','-u'],['-u','+u'],['+v','-v'],['-v','+v']]){f.state.draft.data.joints[0].side=side;f.t.diagram();const svg=f.element('asmDiagram').innerHTML;
    assert.ok(svg.includes(`data-member="2" data-contact-end="finish" data-contact-side="${side}"`));assert.ok(svg.includes(`data-member="3" data-contact-end="start" data-contact-side="${opposite}"`));
    assert.ok(svg.includes('data-member="1" data-continuous="true"'));assert.ok(svg.includes('分段一'));assert.ok(svg.includes('分段二'));}
});

const literal=value=>({kind:'literal',value});
test('candidate impact renders external and transitive geometry without selecting instance members',()=>{
  const f=fixture(),geometry=(length,x)=>({surface:1,centerline:1000,length,u:x,v:987,dir:'+u',side:'+n',A:27,B:33,origin:[x,987,2500],axes:[[1,0,0],[0,1,0],[0,0,1]]});
  const p={valid:true,before:{rules:[],bindings:[],instances:[]},after:{rules:[],bindings:[],instances:[]},impact:{schema:'candidate-geometry/1',timbers:[
    {id:92,before:geometry(1973,514),after:geometry(1960,520)},
    {id:94,before:geometry(2960,2788),after:geometry(2960,2781)},
    {id:90,before:geometry(4000,0),after:geometry(4000,0)}],guides:[{id:6,before:{off:2774},after:{off:2767}}]}};
  const html=f.t.previewCopy(p);
  for(const expected of ['角材 #92（組構外）','角材 #94（組構外）','長度 1973 mm','長度 1960 mm','世界位置 514,987,2500','世界位置 520,987,2500','中心線 1000 mm','擺向 +u/+n','世界軸 1,0,0 / 0,1,0 / 0,0,1','未變更角材','定位線 #6'])assert.ok(html.includes(expected),expected);
  assert.equal((html.match(/角材 #92（組構外）/g)||[]).length,1);
});
test('missing complete native candidate refuses confirmation and preserves the draft',async()=>{
  const f=fixture();f.state.draft=copy(draft());f.context().assemblyDrafts[0]=copy(f.state.draft);
  f.env.checkApiSession=()=>{};
  const before=JSON.stringify(f.context().assemblyDrafts);
  f.env.fetch=async()=>({ok:true,json:async()=>({ok:true,preview:{token:'incomplete',valid:true,before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})});
  await assert.rejects(f.t.preview(),/缺少完整幾何預覽/);
  assert.equal(f.state.preview,null);assert.equal(f.element('asmConfirm').disabled,true);
  assert.ok(f.calls.includes('assembly-cancel incomplete'));
  assert.equal(JSON.stringify(f.context().assemblyDrafts),before);
});
test('source-only instance edit keeps unchanged owned geometry in the preview',()=>{
  const f=fixture(),geometry={surface:1,centerline:1500,length:1973,u:514,v:1487,dir:'+u',side:'+n',A:27,B:33,origin:[514,1487,2500],axes:[[1,0,0],[0,1,0],[0,0,1]]};
  const before={value:{source:{id:1,name:'原名稱'}},members:[{memberId:3,timberId:7,geometry}]},after=copy(before);after.value.source.name='新名稱';
  const html=f.t.previewCopy({valid:true,before:{rules:[],bindings:[],instances:[before]},after:{rules:[],bindings:[],instances:[after]},impact:{schema:'candidate-geometry/1',timbers:[{id:7,before:geometry,after:geometry}],guides:[]}});
  assert.match(html,/構件 #3 → 角材 #7/);assert.match(html,/沒有幾何變更/);assert.match(html,/長度 1973 mm/);assert.match(html,/世界位置 514,1487,2500/);
});
test('surface-only reassignment names both placements in the visible geometry diff',()=>{
  const f=fixture(),before={surface:1,centerline:1000,length:1960,u:520,v:987,dir:'+u',side:'+n',A:27,B:33,origin:[520,987,2500],axes:[[1,0,0],[0,1,0],[0,0,1]]},after={...before,surface:2};
  const html=f.t.previewCopy({valid:true,before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},impact:{schema:'candidate-geometry/1',timbers:[{id:92,before,after}],guides:[]}});
  assert.match(html,/承載面 #1.* → 承載面 #2/);assert.match(html,/角材 #92（組構外）/);assert.doesNotMatch(html,/未變更角材/);
});
// 2026-11-13 cloud L4 walk, finding 6: a project that already holds a single-layout
// (legacy) instance could not preview any repeated-bay instance, because its kept
// timbers carry the native legacy identity {memberId} and the repeat-preview guard
// only accepted primary/secondary identities.
function repeatPreviewWithLegacy({legacyLayout='single',identity={memberId:1},owner=1}={}){
  const legacy={value:{source:{id:1,name:'雙主支與端接副支',bindingId:1,...(legacyLayout==='single'?{}:{layout:legacyLayout}),members:[]}}};
  const repeat={value:{source:{id:2,name:'角材組合・角材',bindingId:1,layout:'bay-repeat',surfaceId:1,primaries:[],secondaryLines:[],omit:[]}}};
  return {valid:true,token:7,before:{rules:[],bindings:[],instances:[legacy]},after:{rules:[],bindings:[],instances:[legacy,repeat]},
    bayCells:[{instanceId:2,line:1,left:1,right:2,status:'generated',timberId:92,violations:[]}],
    impact:{schema:'candidate-geometry/1',guides:[],timbers:[
      {id:1,change:'kept',owner:{instance:owner,identity}},
      {id:92,change:'created',owner:{instance:2,identity:{secondary:{line:1,left:1,right:2}}}},
      {id:93,change:'created',owner:{instance:2,identity:{primary:1}}}]}};
}
test('repeated-bay preview accepts kept timbers of an existing single-layout instance',()=>{
  const f=fixture();
  assert.doesNotThrow(()=>f.t.assertRepeatPreview(repeatPreviewWithLegacy()));
  for(const id of [1,2,3]){const p=repeatPreviewWithLegacy({identity:{memberId:id}});assert.doesNotThrow(()=>f.t.assertRepeatPreview(p),'memberId '+id);}
});
test('legacy member identity is accepted only for a single-layout instance',()=>{
  const f=fixture(),incomplete=/所屬角材身分不完整/;
  for(const [label,options] of [
    ['owner is a repeated-bay instance',{legacyLayout:'bay-repeat'}],
    ['owner instance missing from both states',{owner:9}],
    ['memberId not a positive id',{identity:{memberId:0}}],
    ['empty identity',{identity:{}}],
  ])assert.throws(()=>f.t.assertRepeatPreview(repeatPreviewWithLegacy(options)),incomplete,label);
  const switched=repeatPreviewWithLegacy();switched.after.instances[0]={value:{...switched.after.instances[0].value,source:{...switched.after.instances[0].value.source,layout:'bay-repeat'}}};
  assert.throws(()=>f.t.assertRepeatPreview(switched),incomplete,'same instance id is single before and repeated after');
  const p=repeatPreviewWithLegacy();delete p.impact.timbers[0].change;
  assert.throws(()=>f.t.assertRepeatPreview(p),/角材增刪身分結果/,'kept rows still need a change');
});
// 2026-11-07 cloud L4 walk: the preview "來源" row echoed the raw source record.
test('instance source row names the picked references instead of the raw record',()=>{
  const f=fixture(),timber=id=>({id,kind:'timber'}),ends={start:timber(90),finish:timber(91)};
  const repeat={bindingId:1,id:1,layout:'bay-repeat',name:'角材組合・角材',omit:[{line:1,left:1,right:2}],surfaceId:1,
    rule:{fingerprint:'f'.repeat(64),id:1,version:1},
    primaries:[{at:{axis:'u',gridId:1,index:'0',kind:'grid-line'},ends,key:1},{at:{kind:'guide',id:3},ends,key:2}],
    secondaryLines:[{at:{axis:'v',gridId:1,index:'1',kind:'grid-line'},key:1}]};
  const added=f.t.previewCopy({valid:true,before:{rules:[],bindings:[],instances:[]},after:{rules:[],bindings:[],instances:[{value:{source:repeat},members:[]}]},impact:{schema:'candidate-geometry/1',timbers:[],guides:[]}});
  assert.match(added,/<span>來源<\/span>/);
  assert.match(added,/「角材組合・角材」 · 配置 #1 · 規則 #1 第 1 版 · 重複開間 · 承載面 #1/);
  assert.match(added,/主支 2 支：#1 主格 #1 的 u 線索引 0（端點 角材 #90 → 角材 #91）；#2 參考線 #3（端點 角材 #90 → 角材 #91）/);
  assert.match(added,/副支線 1 條：#1 主格 #1 的 v 線索引 1/);assert.match(added,/明示略過：副支線 #1／主支 #1 → #2/);
  assert.doesNotMatch(added,/bindingId|secondaryLines|&quot;|ffffffff/);
  const single={bindingId:2,id:3,name:'雙主支',rule:{id:1,version:2},members:[
    {memberId:1,role:'primary',guideId:1,dir:'+v',depthSide:'+n',ends},
    {memberId:3,role:'secondary',guideId:3,dir:'+u',depthSide:'+n',ends:{start:{id:null,kind:'timber'},finish:{id:null,kind:'timber'}}}]};
  const removed=f.t.previewCopy({valid:true,before:{rules:[],bindings:[],instances:[{value:{source:single},members:[]}]},after:{rules:[],bindings:[],instances:[]},impact:{schema:'candidate-geometry/1',timbers:[],guides:[]}});
  assert.match(removed,/這次會刪除「雙主支」與所屬角材/);
  assert.match(removed,/單一開間 · 構件 2 支：#1 主支 沿參考線 #1（端點 角材 #90 → 角材 #91）；#3 副支 沿參考線 #3<\/span>/);
  assert.doesNotMatch(removed,/memberId|未指定|&quot;/);
});
function diff(f,oldSource,newSource,oldValue=27,newValue=27,axis='A'){
  const binding={id:1,name:'配置',rule:{id:1,version:1},slots:[{slotId:1,A:literal(27),B:literal(33),contactFace:'A',orientation:'B'},{slotId:2,A:null,B:null,contactFace:null,orientation:null}]};
  const before={value:copy(binding),effective:[{slotId:1,A:{value:27},B:{value:33}}]},after=copy(before);before.value.slots[0][axis]=oldSource;after.value.slots[0][axis]=newSource;
  before.effective[0][axis]={value:oldValue};after.effective[0][axis]={value:newValue};
  return f.t.previewCopy({valid:true,before:{rules:[{value:rule()}],bindings:[before]},after:{rules:[{value:rule()}],bindings:[after]}});
}
test('same-value source switches show old/new typed IDs and fixed material versions',()=>{
  const f=fixture(),parameter={kind:'parameter',parameterId:7,fieldId:2},material={kind:'material',id:3,version:1,field:'A'},spec={kind:'spec',name:'W27'};
  for(const [a,b,oldText,newText] of [[literal(27),parameter,'直接數值','#7'],[parameter,{...parameter,parameterId:8},'#7','#8'],[parameter,{...parameter,fieldId:3},'#2','#3'],[literal(27),spec,'直接數值','W27'],[spec,literal(27),'W27','直接數值'],[literal(27),material,'直接數值','第 1 版'],[material,{...material,id:4},'#3','#4'],[material,{...material,version:2},'第 1 版','第 2 版']]){
    const text=diff(f,a,b);assert.ok(text.includes(oldText));assert.ok(text.includes(newText));assert.ok(text.includes('尺寸仍為 27 mm'));assert.ok(text.includes('主支 A 來源'));assert.ok(!text.includes('<span>主支</span><span>沒有改</span>'));}
});
test('source and value changes are separate for A/B, unset and complete no-op',()=>{
  const f=fixture(),parameter={kind:'parameter',parameterId:0,fieldId:0};
  assert.match(diff(f,literal(33),parameter,33,33,'B'),/主支 B 來源/);
  assert.match(diff(f,parameter,parameter,27,31),/截面 27×33 → 31×33 mm/);
  assert.match(diff(f,literal(27),parameter,27,31),/尺寸 27 → 31 mm/);
  assert.match(diff(f,null,literal(27),null,27),/尚未選擇 → 直接數值/);
  assert.match(diff(f,parameter,parameter),/正式內容不會改變/);
});
test('source names are escaped and identical names do not hide distinct identities',()=>{
  const f=fixture();f.state.engineering.parameters=[7,8].map(id=>({id,name:'<img src=x onerror="bad">',fields:[{id:2,name:'A & "B"'}]}));
  const text=diff(f,{kind:'parameter',parameterId:7,fieldId:2},{kind:'parameter',parameterId:8,fieldId:2});
  assert.ok(text.includes('#7'));assert.ok(text.includes('#8'));assert.ok(text.includes('&lt;img'));assert.ok(text.includes('&amp;'));assert.ok(text.includes('&quot;'));assert.ok(!text.includes('<img'));
});

// 2026-11-15 R21 cloud L4 finding 4.
const refusal=message=>({code:'ASSEMBLY_INVALID',clause:'I40/I41',message});
const refusalSummary=()=>({timber:0,clause:'I8',expected:'all world invariants pass',message:'candidate rejected'});
test('known rule and binding refusals read as sentences; the bare rejection summary is listed only when it is alone',()=>{
  const f=fixture(),shown=violations=>Array.from(f.t.shownViolations({violations}),f.t.violationWords);
  assert.deepEqual(shown([refusal('I40: joints 1 and 2 assign the same endpoint of member 2'),refusalSummary()]),['接合 #1 和接合 #2 都接在構件 #2 的同一端；一個端點只能有一個接合。']);
  assert.deepEqual(shown([refusal('I40: binding 1 refers to missing rule 1@1'),refusalSummary()]),['材料配置 #1 還需要規則 #1 的第 1 版；這一版不能刪，或先把配置改用別的版本。']);
  // A message outside the table keeps its code, clause and raw text.
  assert.deepEqual(shown([refusal('I41: rule 1@1 fingerprint mismatch'),refusalSummary()]),['ASSEMBLY_INVALID · I40/I41 · I41: rule 1@1 fingerprint mismatch']);
  assert.deepEqual(shown([refusalSummary()]),['核心拒絕這次變更，沒有附原因。']);
  assert.deepEqual(shown([]),[]);
  for(const [message,words] of [
    ['I40: joints 3 and 4 conflict at scope 左接合','接合 #3 和接合 #4 在交接區域「左接合」互相衝突。'],
    ['I40: joint 5 needs distinct existing members','接合 #5 的終止構件和目標構件要是兩個不同的構件。'],
    ['I40: joint 5 needs kind and stable junction scope','接合 #5 要選接合方式，並填交接區域識別。'],
    ['I40: joint 5 has missing target or invalid local side/direction','接合 #5 的目標構件、側面或走向還沒選對。'],
    ['I40: joint 5 has invalid endpoint definition','接合 #5 的終止端還沒選對。'],
    ['I40: joint 5 needs one continuous and two distinct split members','接合 #5（正交分段）要有一支連續構件和兩支不同的分段構件。'],
    ['I40: member 6 refers to a missing slot','構件 #6 指到不存在的槽位。'],
    ['I40: slot 7 needs a name; unknown fields are rejected','槽位 #7 要有名稱。'],
    ['I40/CAPACITY: rule 1 needs 1..8 unique slots, 1..12 unique members and 1..16 unique joints','一條規則要有 1～8 個槽位、1～12 個構件、1～16 個接合，編號不能重複。'],
    ['I40: binding 8 must explicitly map every fixed rule slot','材料配置 #8 要逐一對應規則的每個槽位。'],
  ])assert.equal(f.t.violationWords(refusal(message)),words,message);
  // A near miss is not rewritten, and an instance's own source labels stay in front.
  assert.equal(f.t.violationWords(refusal('I40: joints 1 and 2 assign the same endpoint of member 2 again')),'ASSEMBLY_INVALID · I40/I41 · I40: joints 1 and 2 assign the same endpoint of member 2 again');
  assert.equal(f.t.violationWords({instanceId:2,primaryKey:3,...refusal('I40: member 4 refers to a missing slot')}),'實例 #2 · 主支 #3 · 構件 #4 指到不存在的槽位。');
  assert.equal(f.t.violationWords({instanceId:2,...refusalSummary()}),'實例 #2 · 核心拒絕這次變更，沒有附原因。');
});
test('a refused preview lists the readable reason once and keeps the raw native violations in the debug details',async()=>{
  const f=fixture();f.state.draft=copy(draft());f.context().assemblyDrafts[0]=copy(f.state.draft);
  f.env.checkApiSession=()=>{};
  const violations=[refusal('I40: joints 1 and 2 assign the same endpoint of member 2'),refusalSummary()];
  f.env.fetch=async()=>({ok:true,json:async()=>({ok:true,preview:{token:'refused',valid:false,impact:{schema:'candidate-geometry/1',timbers:[],guides:[]},before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations}})});
  await f.t.preview();
  const html=f.element('asmPreviewResult').innerHTML,list=html.slice(html.indexOf('<ul>'),html.indexOf('</ul>'));
  assert.equal(list,'<ul><li>接合 #1 和接合 #2 都接在構件 #2 的同一端；一個端點只能有一個接合。</li>');
  assert.ok(html.includes('<h5>核心回報的原因</h5>'));
  assert.ok(html.includes('I40: joints 1 and 2 assign the same endpoint of member 2'));
  assert.ok(html.includes('candidate rejected'));
  assert.equal(f.element('asmConfirm').disabled,true);
});
// Issue #118 comment 7254359492 (static review of assembly-workspace.js).
// strictDrafts mirrors ReferenceWorkspace.setAssemblyDraft's real validator and
// 256-draft ceiling; reflectSelects models a browser recreating <select> on innerHTML.
const {validateAssemblyDraft}=require('../geometry-web/project-store.js');
function strictDrafts(f){
  const loose=f.ref.setAssemblyDraft;
  f.ref.setAssemblyDraft=(d,t)=>{validateAssemblyDraft(copy(d));if(!f.context().assemblyDrafts.some(x=>x.id===d.id)&&f.context().assemblyDrafts.length>=256)throw Error('單一專案最多 256 份組構草稿。');return loose(d,t);};
}
function reflectSelects(f,host='asmEditor'){
  const e=f.element(host);let html='';
  Object.defineProperty(e,'innerHTML',{get:()=>html,set(v){html=v;for(const m of v.matchAll(/<select id="([^"]+)"[^>]*>(.*?)<\/select>/gs)){const picked=m[2].match(/<option value="([^"]*)" selected>/)||m[2].match(/<option value="([^"]*)"/);f.element(m[1]).value=picked?picked[1]:'';}}});
}
test('#118-1 a rejected rule draft edit can still leave the workspace with the saved legal draft',async()=>{
  for(const leave of ['close','escape']){
    const f=fixture();strictDrafts(f);f.state.preview=null;f.t.render();
    const saved=JSON.stringify(f.context().assemblyDrafts),undo=f.history.undo.length;
    await f.element('asmName').handlers.input({target:{value:'x'.repeat(257)}});
    assert.match(f.element('asmStatus').textContent,/組構規則草稿結構不合法/);
    assert.equal(JSON.stringify(f.context().assemblyDrafts),saved);assert.equal(f.history.undo.length,undo);
    let error=null;try{if(leave==='close')f.w.close();else f.element('dialog').handlers.cancel({preventDefault(){}});}catch(e){error=e;}
    assert.equal(f.w.isOpen,false,`ASM_REJECTED_DRAFT_EDIT_CAN_CLOSE_WITHOUT_DISCARD:${leave}:${error?.message||''}`);
    assert.equal(JSON.stringify(f.context().assemblyDrafts),saved);
  }
});
test('#118-1 a rejected 257th draft keeps the previous draft active and closable',async()=>{
  const f=fixture();strictDrafts(f);f.state.preview=null;
  f.context().assemblyDrafts=Array.from({length:256},(_,i)=>{const d=draft('draft-'+i);d.data.id=100+i;return d;});
  f.state.draft=copy(f.context().assemblyDrafts[0]);f.state.draftsRef=f.context().assemblyDrafts;f.t.render();
  const saved=JSON.stringify(f.context().assemblyDrafts);
  await assert.rejects(f.t.newDraft('rule'),/最多 256 份/);
  assert.equal(JSON.stringify(f.context().assemblyDrafts),saved);
  assert.equal(f.state.draft?.id,'draft-0','ASM_REJECTED_NEW_DRAFT_KEEPS_PREVIOUS_DRAFT');
  let error=null;try{f.w.close();}catch(e){error=e;}
  assert.equal(f.w.isOpen,false,'ASM_REJECTED_NEW_DRAFT_CAN_CLOSE:'+(error?.message||''));
});
test('#118-followup-5 confirming discard reaches the prompt and closes with the saved draft',async()=>{
  let prompt='';const f=fixture({confirm:text=>{prompt=text;return true;}});strictDrafts(f);f.state.preview=null;f.t.render();
  const saved=JSON.stringify(f.context().assemblyDrafts);
  await f.element('asmName').handlers.input({target:{value:'x'.repeat(257)}});
  f.w.close();
  assert.match(prompt,/要捨棄未保存的編輯/,'ASM_CONFIRM_DISCARD_BRANCH_REACHED');
  assert.equal(f.w.isOpen,false);assert.equal(JSON.stringify(f.context().assemblyDrafts),saved);
});
test('#118-followup-5 cancelling discard keeps the rejected edit and workspace open',async()=>{
  let prompt='';const f=fixture({confirm:text=>{prompt=text;return false;}});strictDrafts(f);f.state.preview=null;f.t.render();
  const saved=JSON.stringify(f.context().assemblyDrafts),rejected='x'.repeat(257);
  await f.element('asmName').handlers.input({target:{value:rejected}});
  f.w.close();
  assert.match(prompt,/要捨棄未保存的編輯/,'ASM_CANCEL_DISCARD_BRANCH_REACHED');
  assert.equal(f.w.isOpen,true,'ASM_CANCEL_DISCARD_STAYS_IN_WORKSPACE');
  assert.equal(f.state.draft.data.name,rejected);assert.equal(JSON.stringify(f.context().assemblyDrafts),saved);
  assert.match(f.element('asmStatus').textContent,/未保存的編輯仍留在表單/);
});
test('#118-2 a rejected repeat retarget keeps the visible binding equal to the draft source',async()=>{
  const f=instanceFixture();reflectSelects(f);
  const ok={value:{...instanceRule(),members:[{id:1,slotId:1},{id:2,slotId:2},{id:3,slotId:1}]},fingerprint:'a'.repeat(64)},
    bad={value:{...instanceRule(),id:2},fingerprint:'c'.repeat(64)},b8={value:{...bindingValue(8),rule:{id:2,version:1}},complete:true};
  f.setWorld({rules:[ok,bad],bindings:[f.b,b8],instances:[]});f.captureWorld();
  const data={id:7,name:'repeat',bindingId:4,rule:{id:1,version:1,fingerprint:ok.fingerprint},surfaceId:10,layout:'bay-repeat',
    primaries:[1,2].map(key=>({key,at:{kind:'guide',id:key},ends:{start:{kind:'timber',id:100},finish:{kind:'timber',id:101}}})),
    secondaryLines:[{key:1,at:{kind:'guide',id:13}}],omit:[]};
  f.state.draft={id:'repeat-draft',kind:'instance',base_ref:null,data,updated_at:'2026-11-30T00:00:00Z'};
  f.context().assemblyDrafts=[copy(f.state.draft)];f.state.draftsRef=f.context().assemblyDrafts;
  f.state.surfaces=[{id:10,outerEdges:[]}];f.state.references={guides:[],grids:[],timbers:[]};f.t.render();
  f.state.preview={valid:true,token:'candidate-repeat'};
  const control=f.element('asmInstanceBinding');assert.equal(control.value,'4');
  const before=JSON.stringify(f.context().assemblyDrafts);
  control.value='8';await control.handlers.change({target:control,currentTarget:control});
  assert.match(f.element('asmStatus').textContent,/重複開間只支援/);
  assert.equal(f.state.draft.data.bindingId,4);assert.equal(JSON.stringify(f.context().assemblyDrafts),before);
  assert.equal(f.element('asmInstanceBinding').value,String(f.state.draft.data.bindingId),'ASM_REPEAT_REJECTED_RETARGET_KEEPS_VISIBLE_SOURCE_CONSISTENT');
});
test('#118-3 a committed confirm whose canvas refresh fails reports commit and incomplete view',async()=>{
  for(const failure of ['false','throw']){
    const f=fixture();f.t.render();
    f.env.renderObjects=async()=>{if(failure==='throw')throw Error('canvas refresh broke');return false;};
    const pending=f.element('asmConfirm').handlers.click({currentTarget:f.element('asmConfirm')});f.gate.resolve();await pending;
    assert.equal(f.calls.filter(c=>c.startsWith('assembly-confirm ')).length,1);assert.deepEqual(f.removed,['draft-A']);
    const status=f.element('asmStatus').textContent;
    assert.ok(/已套用/.test(status)&&/畫面.*(未|失敗)/.test(status),`ASM_COMMITTED_REFRESH_FAILURE_REPORTS_COMMIT_AND_INCOMPLETE_VIEW:${failure}:${status}`);
  }
});
test('#118-followup-1 committed non-transport failures name local recovery instead of reconnection',async()=>{
  for(const failure of ['source-changed','draft-remove']){
    const f=fixture();
    if(failure==='source-changed'){
      const original=f.env.apiRequest;
      f.env.apiRequest=async cmd=>{
        const result=await original(cmd);
        return cmd==='engineering-read'?{...result,revision:2}:result;
      };
    }else f.ref.removeAssemblyDraft=()=>{throw Error('draft removal broke');};
    const pending=f.t.confirm();f.gate.resolve();await pending;
    const status=f.element('asmStatus').textContent;
    assert.match(status,/已套用/);
    assert.match(status,failure==='source-changed'?/來源已變更/:/draft removal broke/);
    assert.doesNotMatch(status,/重新連線/,`ASM_COMMITTED_NONTRANSPORT_FAILURE_NOT_CONNECTION:${failure}:${status}`);
    assert.match(status,/重新開啟組構工作區/,`ASM_COMMITTED_NONTRANSPORT_FAILURE_HAS_LOCAL_RECOVERY:${failure}:${status}`);
  }
});
test('#118-4 a failed cancel is not reported as a completed cancel',async()=>{
  const f=fixture(),original=f.env.apiRequest;f.t.render();
  f.env.apiRequest=async cmd=>cmd.startsWith('assembly-cancel ')?(f.calls.push(cmd),{ok:false,error:'cancel did not reach native'}):original(cmd);
  await f.element('asmCancel').handlers.click({currentTarget:f.element('asmCancel')});await tick();
  assert.ok(f.calls.includes('assembly-cancel candidate-A'));
  assert.doesNotMatch(f.element('asmStatus').textContent,/已取消預覽/,'ASM_CANCEL_FAILURE_PRESERVES_CLEANUP_STATE');
});
test('#118-4 a failed cleanup cancel does not mask the original preview diagnostic',async()=>{
  const f=fixture(),original=f.env.apiRequest;f.state.preview=null;f.env.checkApiSession=()=>{};
  f.env.apiRequest=async cmd=>cmd.startsWith('assembly-cancel ')?(f.calls.push(cmd),{ok:false,error:'cancel did not reach native'}):original(cmd);
  f.env.fetch=async()=>({ok:true,json:async()=>({ok:true,preview:{token:'incomplete',valid:true,before:{rules:[],bindings:[]},after:{rules:[],bindings:[]},violations:[]}})});
  const error=await f.t.preview().then(()=>null,e=>e);
  assert.ok(f.calls.includes('assembly-cancel incomplete'));
  assert.match(error?.message||'',/缺少完整幾何預覽/,'ASM_CANCEL_FAILURE_KEEPS_PREVIEW_DIAGNOSTIC');
});
test('#118-followup-2 a reopened workspace explains its retained cleanup token',async()=>{
  const f=fixture(),original=f.env.apiRequest;
  f.env.apiRequest=async cmd=>cmd.startsWith('assembly-cancel ')?(f.calls.push(cmd),{ok:false,error:'background cancel failed'}):original(cmd);
  f.t.changed();await tick();
  assert.ok(f.calls.includes('assembly-cancel candidate-A'));
  f.w.close();f.element('asmStatus').textContent='';
  await f.w.open();
  assert.equal(f.element('asmPreview').hidden,true);
  assert.equal(f.element('asmCancel').hidden,false);
  const status=f.element('asmStatus').textContent;
  assert.match(status,/候選 candidate-A 尚未清理/);
  assert.match(status,/取消預覽.*重試/,`ASM_PENDING_CLEANUP_REOPEN_EXPLAINS_CANCEL_ONLY_STATE:${status}`);
});
test('#118-5 a stored rule draft with duplicate slot ids never yields one control that edits two slots',async()=>{
  const dup=draft('dup');dup.data.slots=[{id:1,name:'甲'},{id:1,name:'乙'}];dup.data.members=[];dup.data.joints=[];
  let accepted=true;try{validateAssemblyDraft(copy(dup));}catch{accepted=false;}
  if(!accepted)return;
  const f=fixture(),listeners=[],slot=f.element('asmSlot1');slot.addEventListener=(name,fn)=>{if(name==='input')listeners.push(fn);};
  f.context().assemblyDrafts=[copy(dup)];f.state.draft=copy(dup);f.state.draftsRef=f.context().assemblyDrafts;f.state.preview=null;f.t.render();
  for(const fn of listeners)await fn({target:{value:'丙'},currentTarget:slot});
  const names=f.state.draft.data.slots.map(v=>v.name);
  assert.ok(names.filter(n=>n==='丙').length<=1,'ASM_DUPLICATE_SLOT_ID_EDITS_ONE_SLOT:'+JSON.stringify(names));
});
test('#118-followup-3 asm-warning has an explicit visible warning style',()=>{
  const css=fs.readFileSync(require.resolve('../geometry-web/assembly-workspace.css'),'utf8');
  const warning=css.match(/\.asm-warning\{([^}]*)\}/);
  assert.ok(warning,'ASM_WARNING_HAS_EXPLICIT_STYLE');
  assert.match(warning[1],/\bcolor\s*:/,'ASM_WARNING_HAS_TEXT_CONTRAST');
  assert.match(warning[1],/(?:background|border(?:-left)?)\s*:/,'ASM_WARNING_HAS_VISIBLE_CONTAINER');
});
test('#118-6 switching a literal size to a typed source does not keep showing the superseded literal',async()=>{
  const f=fixture(),material={kind:'timber',id:'pine',version:1,name:'松木',A:40,B:90};
  f.state.read={revision:1,state:{rules:[{value:rule(),fingerprint:'a'.repeat(64)}],bindings:[]}};f.state.engineering={materials:[material],parameters:[],specs:[]};
  const b={id:'binding-draft',kind:'binding',base_ref:null,binding_intent:{mode:'create'},data:{...bindingValue(4),slots:[{slotId:1,A:{kind:'literal',value:27},B:null,contactFace:null,orientation:null},{slotId:2,A:null,B:null,contactFace:null,orientation:null}]},updated_at:'2026-11-30T00:00:00Z'};
  f.context().assemblyDrafts=[copy(b)];f.state.draft=copy(b);f.state.draftsRef=f.context().assemblyDrafts;f.state.preview=null;f.t.render();
  const source=f.element('asmSource1A'),value=f.element('asmValue1A');value.value='27';
  source.value=JSON.stringify({kind:'material',id:'pine',version:1,field:'A'});await source.onchange({currentTarget:source});
  assert.deepEqual(copy(f.state.draft.data.slots[0].A),{kind:'material',id:'pine',version:1,field:'A'});assert.equal(value.disabled,true);
  assert.notEqual(value.value,'27','ASM_TYPED_SOURCE_HIDES_SUPERSEDED_LITERAL');
});
test('#118-followup-4 switching a material source to literal seeds and saves a numeric value',async()=>{
  const f=fixture(),material={kind:'timber',id:'pine',version:1,name:'松木',A:40,B:90},data=bindingValue(4);
  data.slots[0].A={kind:'material',id:'pine',version:1,field:'A'};
  f.state.read={revision:1,state:{rules:[{value:rule(),fingerprint:'a'.repeat(64)}],bindings:[]}};f.state.engineering={materials:[material],parameters:[],specs:[]};
  const b={id:'binding-draft',kind:'binding',base_ref:null,binding_intent:{mode:'create'},data,updated_at:'2026-11-30T00:00:00Z'};
  f.context().assemblyDrafts=[copy(b)];f.state.draft=copy(b);f.state.draftsRef=f.context().assemblyDrafts;f.state.preview=null;f.t.render();
  const source=f.element('asmSource1A'),value=f.element('asmValue1A');source.value='literal';value.value='';
  await source.onchange({currentTarget:source,target:source});
  assert.equal(value.disabled,false);assert.equal(value.value,'40','ASM_MATERIAL_TO_LITERAL_SEEDS_CURRENT_DIMENSION');
  assert.deepEqual(copy(f.state.draft.data.slots[0].A),{kind:'literal',value:40});
  assert.deepEqual(copy(f.context().assemblyDrafts[0].data.slots[0].A),{kind:'literal',value:40},'ASM_MATERIAL_TO_LITERAL_SAVES_NUMERIC_VALUE');
  value.value='';await value.oninput({currentTarget:value,target:value});
  assert.equal(f.state.draft.data.slots[0].A,null,'ASM_EMPTY_LITERAL_IS_UNSET');
  assert.equal(f.context().assemblyDrafts[0].data.slots[0].A,null);
});
