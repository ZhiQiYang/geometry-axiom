'use strict';
// Targeted host protocol tests. The candidate and transport are explicit test
// inputs; these tests do not claim native geometry, HTTP delivery or Chromium.
// Live native candidate/World/history proof is a separate Z3 test suite.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs'),vm=require('node:vm');
const ROOT=process.env.Z3_TEST_ROOT||path.resolve(__dirname,'..');
const {fixture}=require(path.join(ROOT,'tests/fixtures/reference_workspace_vm.cjs'));
const {Session}=require(process.env.GEOMETRY_TEST_FRAMING_SESSION||path.join(ROOT,'geometry-web/framing-template-session.js'));
const F=require(path.join(ROOT,'geometry-web/framing-recipes.js'));
const OWNER='e'.repeat(64),TOKEN=41;
const CONFIRM='framing-template-confirm '+TOKEN+' '+OWNER;
const CANCEL='framing-template-cancel '+TOKEN+' '+OWNER;

async function pending(deliver){
  const f=await fixture(),calls=[];f.env.connection.session='z3-original-service';
  const transport={post(){throw Error('Z3_NO_NEW_PREVIEW_DURING_CLEANUP');},command:async command=>{
    calls.push(command);return deliver(command,f);
  }};
  const s=new Session({host:f.w,transport,boundaryId:1});
  s.lease=f.w.beginTimberPreview();f.w.bindTimberPreview(s.lease,TOKEN);
  s.candidate={token:TOKEN};s.ownerKey=OWNER;s.phase='confirmable';
  const pin={frame:f.w.history.frame,undo:f.w.history.undo.slice(),redo:f.w.history.redo.slice(),project:f.w.getProjectState()};
  return {...f,s,calls,pin};
}
function unchanged(f){
  assert.equal(f.w.history.frame,f.pin.frame,'Z3_HOST_FRAME_IDENTITY');
  assert.deepEqual(f.w.history.undo,f.pin.undo,'Z3_HOST_UNDO_EXACT');
  assert.deepEqual(f.w.history.redo,f.pin.redo,'Z3_HOST_REDO_EXACT');
  assert.deepEqual(f.w.getProjectState(),f.pin.project,'Z3_HOST_PROJECT_UNCHANGED');
}
function retained(f){
  assert.equal(f.s.candidate?.token,TOKEN,'Z3_RETAIN_EXACT_TOKEN');
  assert.equal(f.s.ownerKey,OWNER,'Z3_RETAIN_EXACT_OWNER');
  assert.ok(f.s.lease,'Z3_RETAIN_SESSION_LEASE');
  assert.throws(()=>f.w.assertEditable(),/候選|確認/,'Z3_RETAIN_ACTUAL_HOST_LEASE');
}

test('Z3 host unsent confirmation has cleanup but no fictitious receipt',async()=>{
  const f=await pending(async command=>command===CONFIRM?{ok:false,transport:true,sent:false,error:'connection gate'}:{ok:true,history_changed:false});
  await f.s.confirm();assert.equal(f.s.phase,'cleanup-required','Z3_UNSENT_CONFIRM_NOT_UNKNOWN');
  assert.equal(f.s.pendingCommand,null,'Z3_UNSENT_NO_RECEIPT');retained(f);
  await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/,'Z3_NO_RECONFIRM');
  await assert.rejects(()=>f.s.preview(),/FT_PENDING/,'Z3_NO_PREVIEW_OVER_CLEANUP');
  await f.s.cancel();assert.deepEqual(f.calls,[CONFIRM,CANCEL]);assert.equal(f.s.pending,false);f.w.assertEditable();unchanged(f);
});

test('Z3 host unsent cancellation remains retryable exact cleanup',async()=>{
  let attempts=0;const f=await pending(async command=>{assert.equal(command,CANCEL);return ++attempts===1?{ok:false,transport:true,sent:false,error:'offline'}:{ok:true,history_changed:false};});
  await assert.rejects(()=>f.s.cancel(),/FT_CANCEL_NOT_SENT/);
  assert.equal(f.s.phase,'cleanup-required');assert.equal(f.s.pendingCommand,null);retained(f);
  await f.s.cancel();assert.deepEqual(f.calls,[CANCEL,CANCEL]);assert.equal(f.s.pending,false);f.w.assertEditable();unchanged(f);
});

test('Z3 host unverified empty service epoch never sends or discards old candidate',async()=>{
  const f=await pending(()=>{throw Error('Z3_OLD_TOKEN_MUST_NOT_BE_SENT');});f.env.connection.session='';
  await assert.rejects(()=>f.s.cancel(),/FT_STALE/);assert.equal(f.calls.length,0);retained(f);unchanged(f);
});

test('Z3 host verified replacement epoch retires a known unsubmitted candidate without sending old token',async()=>{
  const f=await pending(()=>{throw Error('Z3_OLD_TOKEN_MUST_NOT_BE_SENT');});f.env.connection.session='z3-verified-replacement';
  const r=await f.s.cancel();assert.equal(r.expired,true,'Z3_EPOCH_RETIRE_PROOF');assert.equal(f.calls.length,0);
  assert.equal(f.s.pending,false);assert.equal(f.s.candidate,null);f.w.assertEditable();unchanged(f);
});

test('Z3 host unknown sent confirmation is not cleared by epoch replacement or foreign receipt',async()=>{
  const f=await pending(()=>({ok:false,transport:true,sent:true,error:'sent response lost'}));
  await f.s.confirm();assert.equal(f.s.phase,'unknown');f.env.connection.session='z3-verified-replacement';
  await assert.rejects(()=>f.s.cancel(),/FT_PENDING/);await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);
  assert.equal(f.s.settleRecovered(CONFIRM,{ok:true,history_changed:true}),false,'Z3_FOREIGN_EPOCH_RECEIPT_REJECTED');
  assert.equal(f.s.phase,'unknown');assert.deepEqual(f.calls,[CONFIRM]);retained(f);unchanged(f);
});

test('Z3 host transport stale flag overrides native-looking terminal code',async()=>{
  const f=await pending(async(command,host)=>{
    if(command===CANCEL)return {ok:true,history_changed:false};
    const lease=host.w.beginTimberConfirmation(TOKEN,command);
    host.w.finishAssemblyConfirmation(lease);
    return {ok:false,code:'STALE',stale:true,error:'request rejected before native dispatch'};
  });
  await f.s.confirm();assert.equal(f.s.phase,'cleanup-required');retained(f);
  await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);await f.s.cancel();assert.deepEqual(f.calls,[CONFIRM,CANCEL]);unchanged(f);
});

test('Z3 host only native terminal consumption releases after rejected confirmation',async()=>{
  for(const code of ['STALE','NATIVE_INVALID','TOKEN']){
    const f=await pending(async(command,host)=>{const lease=host.w.beginTimberConfirmation(TOKEN,command);host.w.finishAssemblyConfirmation(lease);return {ok:false,code,error:'native terminal rejection'};});
    await f.s.confirm();assert.equal(f.s.phase,'rejected');assert.equal(f.s.pending,false);assert.equal(f.s.candidate,null);f.w.assertEditable();unchanged(f);
  }
});

test('Z3 host pre-dispatch stale rejection retains actual lease while confirm capability is revoked',async()=>{
  const f=await pending(async(command,host)=>{
    if(command===CANCEL)return {ok:true,history_changed:false};
    const lease=host.w.beginTimberConfirmation(TOKEN,command);host.w.finishAssemblyConfirmation(lease);
    return {ok:false,code:'TOKEN',stale:true,error:'non-native refusal before dispatch'};
  });
  await f.s.confirm();assert.equal(f.s.phase,'cleanup-required');retained(f);
  await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);await f.s.cancel();assert.deepEqual(f.calls,[CONFIRM,CANCEL]);f.w.assertEditable();unchanged(f);
});

test('Z3 host rejected cancellation retains cleanup ownership and cannot re-confirm',async()=>{
  let attempts=0;const f=await pending(async command=>{assert.equal(command,CANCEL);return ++attempts===1?{ok:false,code:'REJECTED',error:'non-terminal cancellation refusal'}:{ok:true,history_changed:false};});
  await assert.rejects(()=>f.s.cancel(),/REJECTED/);retained(f);assert.equal(f.s.phase,'cleanup-required');
  assert.equal(f.s.pendingCommand,null);await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);
  await f.s.cancel();assert.deepEqual(f.calls,[CANCEL,CANCEL]);assert.equal(f.s.pending,false);f.w.assertEditable();unchanged(f);
});

async function workspacePending(tracked){
  const f=await fixture(),calls=[];f.env.connection.session='z3-wrapper-service';let captured;
  class CapturedSession extends Session{constructor(options){super(options);captured=this;}}
  const registry=new Map([['unrelated-operation','engineering-confirm 8']]);
  const reply={ok:true,schema:'framing-template-read-result/1',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[1680,0],[1680,3880],[0,3880]],holes:0,placements:[{id:1,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...F.TEMPLATE,scope:'rectangle-common-policy',defaults:{...F.DEFAULTS}},sources:{panels:[],parameters:[]}};
  Object.assign(f.env,{ReferenceWorkspace:f.w,acknowledgedApiResults:new Set(),pendingApiResults:registry,
    apiRequest:async command=>{
      calls.push(command);if(command===CANCEL)return {ok:true,history_changed:false};
      assert.equal(command,CONFIRM);if(tracked)registry.set('z3-exact-operation',command);
      // Exercise the shipping wrapper's inferred delivery classification; do
      // not pre-label sent:false/true in this API result.
      return {ok:false,transport:true,error:tracked?'sent reply uncertain':'early connection gate'};
    },
    connectionFailed:message=>{throw Error('Z3_WRAPPER_UNEXPECTED_CONNECTION_FAILURE '+message);},
    readApiReceipt:async()=>{throw Error('Z3_WRAPPER_MUST_NOT_INVENT_RECEIPT');},
    fetch:async url=>{assert.equal(url,'/framing-template/read');return {ok:true,headers:{get:key=>key==='X-Geometry-Session'?f.env.connection.session:null},json:async()=>reply};}
  });
  f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={Session:CapturedSession};f.env.document.querySelector=()=>null;
  const filename=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
  vm.runInNewContext(fs.readFileSync(filename,'utf8'),f.env,{filename});
  const workspace=f.env.window.FramingWorkspace;assert.equal(await workspace.open(1,null,1),true);
  const s=captured;s.lease=f.w.beginTimberPreview();f.w.bindTimberPreview(s.lease,TOKEN);s.candidate={token:TOKEN};s.ownerKey=OWNER;s.phase='confirmable';
  const pin={frame:f.w.history.frame,undo:f.w.history.undo.slice(),redo:f.w.history.redo.slice(),project:f.w.getProjectState()};
  return {...f,s,calls,pin,workspace,registry};
}

test('Z3 actual Workspace wrapper turns untracked transport error into cancellable not-sent',async()=>{
  const f=await workspacePending(false),r=await f.s.confirm();
  assert.equal(r.sent,false,'Z3_WORKSPACE_UNTRACKED_HAS_NO_RECEIPT');assert.equal(f.s.phase,'cleanup-required');assert.equal(f.s.pendingCommand,null);retained(f);
  await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);await f.s.cancel();
  assert.deepEqual(f.calls,[CONFIRM,CANCEL]);assert.deepEqual([...f.registry.values()],['engineering-confirm 8']);f.w.assertEditable();unchanged(f);
});

test('Z3 actual Workspace wrapper keeps tracked transport error unknown without resend',async()=>{
  const f=await workspacePending(true),r=await f.s.confirm();
  assert.notEqual(r.sent,false,'Z3_WORKSPACE_TRACKED_REMAINS_UNCERTAIN');assert.equal(f.s.phase,'unknown');assert.equal(f.s.pendingCommand,CONFIRM);retained(f);
  await assert.rejects(()=>f.s.confirm(),/FT_NOT_CONFIRMABLE/);await assert.rejects(()=>f.s.cancel(),/FT_PENDING/);
  assert.deepEqual(f.calls,[CONFIRM]);assert.equal(f.registry.get('z3-exact-operation'),CONFIRM);unchanged(f);
});
