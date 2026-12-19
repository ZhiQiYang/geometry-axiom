'use strict';
// Shipping ReferenceWorkspace in the existing VM fixture. DOM, editor-lock and
// R14 retirement replies are explicit boundaries; this is not Chromium/native evidence.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const Settings=require('../geometry-web/cutting-settings.js');

const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function ready(options={}){
  const f=await fixture({session:'h4-service',...options});
  assert.equal(typeof f.w.prepareExternalPreview,'function','H4_PREFLIGHT_API_REQUIRED');
  assert.equal(typeof f.w.assertTimberPreviewKind,'function','H4_TYPED_LEASE_API_REQUIRED');
  f.w.observeNativeRevision({revision:7});return f;
}
function hold(f){
  const gate=deferred(),calls=[];
  f.env.window.InfiniteGridWorkspace={retireForExternalPreview(){calls.push('retire');return gate.promise;}};
  return {gate,calls};
}
function pin(f){return {frame:f.w.history.frame,project:f.w.getProjectState(),undo:f.w.history.undo.slice(),redo:f.w.history.redo.slice()};}
function unchanged(f,before){
  assert.equal(f.w.history.frame,before.frame,'H4_PREFLIGHT_FRAME_UNCHANGED');
  assert.deepEqual(f.w.getProjectState(),before.project,'H4_PREFLIGHT_PROJECT_UNCHANGED');
  assert.deepEqual(f.w.history.undo,before.undo,'H4_PREFLIGHT_UNDO_UNCHANGED');
  assert.deepEqual(f.w.history.redo,before.redo,'H4_PREFLIGHT_REDO_UNCHANGED');
}

test('H4 preflight waits for the real R14 public hook without acquiring a lease',async()=>{
  const f=await ready(),before=pin(f),{gate,calls}=hold(f);let dispatched=false;
  const request=f.w.prepareExternalPreview({kind:'pf6'}).then(()=>{dispatched=true;});
  await tick();assert.deepEqual(calls,['retire'],'H4_R14_PUBLIC_RETIRE_HOOK');
  assert.equal(dispatched,false,'H4_PREFLIGHT_R14_WAIT');
  f.w.assertEditable();unchanged(f,before);
  gate.resolve({ok:true,history_changed:false});await request;
  assert.equal(dispatched,true,'H4_PREFLIGHT_AFTER_RETIREMENT');
  f.w.assertEditable();unchanged(f,before);
});

test('H4 absence of the optional R14 module does not create a local owner',async()=>{
  const f=await ready(),before=pin(f);
  await f.w.prepareExternalPreview({kind:'framing-template'});f.w.assertEditable();unchanged(f,before);
  const owner=f.w.beginTimberPreview();assert.equal(owner.kind,'timber-edit','H4_DEFAULT_TIMBER_KIND');
  f.w.assertTimberPreviewKind('timber-edit');f.w.finishTimberPreview(owner);
});

for(const pending of ['preview','confirmation','native-operation'])test('H4 existing '+pending+' rejects before R14 retirement',async()=>{
  const f=await ready(),{gate,calls}=hold(f),before=pin(f);let release;
  gate.resolve({ok:true});
  if(pending==='preview'){const owner=f.w.beginTimberPreview('framing-template');release=()=>f.w.finishTimberPreview(owner);}
  if(pending==='confirmation'){const owner=f.w.beginAssemblyConfirmation();release=()=>f.w.finishAssemblyConfirmation(owner);}
  if(pending==='native-operation')release=f.w.beginNativeOperation('line boundary 9 outline 0,0 10,0 10,10 0,10');
  try{await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf6'}),undefined,'H4_PENDING_'+pending.toUpperCase().replaceAll('-','_'));}
  finally{release();}
  assert.deepEqual(calls,[],'H4_PENDING_ZERO_RETIRE_'+pending);unchanged(f,before);f.w.assertEditable();
});

test('H4 only an exact existing owner can prepare without cancelling itself',async()=>{
  const f=await ready(),owner=f.w.beginTimberPreview('pf6'),before=pin(f),{gate,calls}=hold(f);
  let selfCancels=0;f.env.window.TimberEdit={beforeWorldMutation(){selfCancels++;throw Error('H4_SELF_CANCEL_FORBIDDEN');}};
  const request=f.w.prepareExternalPreview({kind:'pf6',owner});await tick();
  f.w.assertTimberPreview(owner);assert.throws(()=>f.w.assertEditable(),/候選/,'H4_OWNER_STAYS_SHARED');
  gate.resolve({ok:true});await request;
  assert.deepEqual(calls,['retire']);assert.equal(selfCancels,0,'H4_NO_OWNER_SELF_CANCEL');
  f.w.assertTimberPreview(owner);unchanged(f,before);f.w.finishTimberPreview(owner);f.w.assertEditable();
});

test('H4 a forged same-kind object cannot borrow or release the existing lease',async()=>{
  const f=await ready(),owner=f.w.beginTimberPreview('pf6'),forged={...owner},{gate,calls}=hold(f);
  gate.resolve({ok:true});
  await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf6',owner:forged}),undefined,'H4_EXACT_OWNER_REQUIRED');
  await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf6'}),undefined,'H4_KIND_ALONE_IS_NOT_OWNER');
  f.w.finishTimberPreview(forged);f.w.assertTimberPreview(owner);
  assert.deepEqual(calls,[],'H4_FOREIGN_OWNER_ZERO_RETIRE');f.w.finishTimberPreview(owner);
  await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf6',owner}),undefined,'H4_RETIRED_OWNER_REJECTED');
});

test('H4 owner kind cannot be relabelled by a different preview entry',async()=>{
  const f=await ready(),owner=f.w.beginTimberPreview('pf6'),{gate,calls}=hold(f);
  gate.resolve({ok:true});
  await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf4b',owner}),undefined,'H4_OWNER_KIND_REQUIRED');
  assert.throws(()=>f.w.assertTimberPreviewKind('pf4b'),undefined,'H4_TYPED_CONFIRM_GUARD');
  assert.deepEqual(calls,[]);f.w.assertTimberPreview(owner);f.w.finishTimberPreview(owner);
});

test('H4 rejected or unknown R14 retirement does not dispatch the new preview',async()=>{
  for(const mode of ['rejected-result','unknown-result']){
    const f=await ready(),{gate}=hold(f);let dispatched=false;
    const request=f.w.prepareExternalPreview({kind:'pf4b'}).then(()=>{dispatched=true;});
    const failure=assert.rejects(()=>request,undefined,'H4_R14_RETIREMENT_'+mode);
    if(mode==='rejected-result')gate.resolve({ok:false,error:'original R14 candidate still pending'});
    else gate.reject(Error('original R14 result unknown'));
    await failure;assert.equal(dispatched,false,'H4_FAILED_RETIREMENT_ZERO_DISPATCH');f.w.assertEditable();
  }
});

const staleCases={
  context:f=>{f.w.history.frame.context={...f.w.context()};},
  frame:f=>{f.w.history.frame={...f.w.history.frame};},
  projectRevision:f=>f.w.changed(1),
  nativeRevision:f=>f.w.observeNativeRevision({revision:8}),
  session:f=>{f.env.connection.session='h4-replacement-service';}
};
for(const [name,change]of Object.entries(staleCases))test('H4 waiting retirement rechecks '+name,async()=>{
  const f=await ready(),{gate}=hold(f);let dispatched=false;
  const request=f.w.prepareExternalPreview({kind:'pf6'}).then(()=>{dispatched=true;});
  const failure=assert.rejects(()=>request,error=>error.code==='PREVIEW_STALE','H4_RECHECK_'+name.toUpperCase());
  await tick();change(f);gate.resolve({ok:true});await failure;
  assert.equal(dispatched,false,'H4_STALE_ZERO_DISPATCH_'+name);f.w.assertEditable();
});

for(const name of ['connection','busy','confirmation','native-operation'])test('H4 waiting retirement rechecks '+name+' gate',async()=>{
  const f=await ready(),{gate}=hold(f);let dispatched=false,release=()=>{};
  const request=f.w.prepareExternalPreview({kind:'pf6'}).then(()=>{dispatched=true;});
  const failure=assert.rejects(()=>request,undefined,'H4_RECHECK_GATE_'+name);
  await tick();
  if(name==='connection')f.env.connection.phase='error';
  if(name==='busy')f.env.oc.busy=true;
  if(name==='confirmation'){const owner=f.w.beginAssemblyConfirmation();release=()=>f.w.finishAssemblyConfirmation(owner);}
  if(name==='native-operation')release=f.w.beginNativeOperation('line grid 1 on 1');
  gate.resolve({ok:true});await failure;release();
  assert.equal(dispatched,false,'H4_PENDING_AFTER_WAIT_ZERO_DISPATCH_'+name);
});

test('H4 retirement cannot replace an exact owner with another object of the same kind',async()=>{
  const f=await ready(),owner=f.w.beginTimberPreview('pf6'),{gate}=hold(f);
  const request=f.w.prepareExternalPreview({kind:'pf6',owner});
  const failure=assert.rejects(()=>request,undefined,'H4_OWNER_RECHECK_AFTER_WAIT');
  await tick();f.w.finishTimberPreview(owner);const replacement=f.w.beginTimberPreview('pf6');
  gate.resolve({ok:true});await failure;f.w.assertTimberPreview(replacement);f.w.finishTimberPreview(replacement);
});

test('H4 editor lease is checked before and after retirement',async()=>{
  const navigator={locks:{request(name,options,callback){void callback(null);return Promise.resolve();}}};
  const f=await ready({navigator}),{gate,calls}=hold(f);let dispatched=false;
  const request=f.w.prepareExternalPreview({kind:'pf6'}).then(()=>{dispatched=true;});
  const failure=assert.rejects(()=>request,undefined,'H4_EDITOR_RECHECK_AFTER_WAIT');
  await tick();await f.w.restoreSession();gate.resolve({ok:true});await failure;
  assert.equal(dispatched,false,'H4_READONLY_ZERO_DISPATCH');
  await assert.rejects(()=>f.w.prepareExternalPreview({kind:'pf6'}),undefined,'H4_EDITOR_CHECK_BEFORE_RETIRE');
  assert.deepEqual(calls,['retire'],'H4_READONLY_ZERO_ADDITIONAL_RETIRE');
});

test('H4 PF6 and #533 cutting settings use the same editable lease',async()=>{
  const f=await ready(),owner=f.w.beginTimberPreview('pf6'),stamp=f.w.getProjectState().contextToken;
  const before=f.w.readFeatureAttachment(Settings.KIND);
  await f.w.prepareExternalPreview({kind:'pf6',owner});
  assert.throws(()=>f.w.setFeatureAttachment(Settings.KIND,Settings.empty(),stamp),/候選/,'H4_CUTTING_SETTINGS_SHARE_LEASE');
  assert.deepEqual(f.w.readFeatureAttachment(Settings.KIND),before,'H4_CUTTING_PENDING_ZERO_WRITE');
  f.w.finishTimberPreview(owner);f.w.setFeatureAttachment(Settings.KIND,Settings.empty(),stamp);
  assert.deepEqual(JSON.parse(JSON.stringify(f.w.readFeatureAttachment(Settings.KIND))),Settings.empty(),'H4_CUTTING_AFTER_OWNER_FINISH');
});
