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
const S=require(process.env.GEOMETRY_TEST_FRAMING_SESSION||path.join(ROOT,'geometry-web/framing-template-session.js')), {Session}=S;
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
  s.lease=f.w.beginTimberPreview('framing-template');f.w.bindTimberPreview(s.lease,TOKEN);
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
  f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={...S,Session:CapturedSession};f.env.document.querySelector=()=>null;
  const filename=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
  vm.runInNewContext(fs.readFileSync(filename,'utf8'),f.env,{filename});
  const workspace=f.env.window.FramingWorkspace;assert.equal(await workspace.open(1,null,'framing'),true);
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

function editorLock(available=true){
  const requests=[];
  return {requests,navigator:{locks:{request(name,options,callback){
    requests.push({name,options});void callback(available?{name}:null);return Promise.resolve();
  }}}};
}

test('T9 editor-lock owner retires one abandoned native candidate once per page and service session',async()=>{
  const lock=editorLock(),calls=[];
  const f=await fixture({navigator:lock.navigator,session:'t9-service',
    api:async command=>{calls.push(command);assert.equal(command,'preview-recover-exclusive');
      return {ok:true,recovered:true,pendingOwner:'framing-template',history_changed:false};}});
  await f.w.restoreSession();
  const first=await f.w.recoverExclusivePreview(),second=await f.w.recoverExclusivePreview();
  assert.equal(first.recovered,true,'T9_ORPHAN_RECOVERED');
  assert.equal(first.pendingOwner,'framing-template','T9_ORPHAN_OWNER_REPORTED');
  assert.equal(second.skipped,true,'T9_RECOVERY_ONCE_PER_PAGE_SESSION');
  assert.deepEqual(calls,['preview-recover-exclusive'],'T9_NO_DUPLICATE_RECOVERY_COMMAND');
  assert.equal(lock.requests.length,1);assert.equal(lock.requests[0].options.ifAvailable,true);
});

test('T9 readonly tab never clears another tab native candidate',async()=>{
  const lock=editorLock(false),calls=[];
  const f=await fixture({navigator:lock.navigator,session:'t9-service',
    api:async command=>{calls.push(command);return {ok:true,recovered:true};}});
  await f.w.restoreSession();
  const result=await f.w.recoverExclusivePreview();
  assert.equal(result.skipped,true,'T9_READONLY_RECOVERY_SKIPPED');
  assert.deepEqual(calls,[],'T9_READONLY_NEVER_SENDS_RECOVERY');
});

test('T9 unknown recovery result remains retryable and app orders it before object reads',async()=>{
  const lock=editorLock(),calls=[];let attempt=0;
  const f=await fixture({navigator:lock.navigator,session:'t9-retry',
    api:async command=>{calls.push(command);return ++attempt===1
      ?{ok:false,transport:true,error:'recovery result unknown'}
      :{ok:true,recovered:false,pendingOwner:null,history_changed:false};}});
  await f.w.restoreSession();
  await assert.rejects(()=>f.w.recoverExclusivePreview(),/recovery result unknown/);
  assert.equal((await f.w.recoverExclusivePreview()).recovered,false,'T9_IDEMPOTENT_RETRY');
  assert.equal((await f.w.recoverExclusivePreview()).skipped,true,'T9_RETRY_RESULT_CACHED_AFTER_SUCCESS');
  assert.deepEqual(calls,['preview-recover-exclusive','preview-recover-exclusive']);
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/app.js'),'utf8');
  const restore=source.indexOf('await ReferenceWorkspace.restoreSession();');
  const recover=source.indexOf('await ReferenceWorkspace.recoverExclusivePreview();',restore);
  const objects=source.indexOf('const loaded = await renderObjects',restore);
  assert.ok(restore>=0&&restore<recover&&recover<objects,'T9_APP_RECOVERS_AFTER_LOCK_BEFORE_OBJECT_READ');
});

const receiptSources=()=>({panel:{id:'receipt-board',version:1},threshold:{parameterId:90,fieldId:1}});
const receiptRead=()=>({ok:true,schema:'framing-template-read-result/1',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[1680,0],[1680,3880],[0,3880]],holes:0,placements:[{id:1,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...F.TEMPLATE,scope:'rectangle-common-policy',defaults:{...F.DEFAULTS}},sources:{panels:[{id:'receipt-board',version:1,kind:'panel',width:915,length:1830,thickness:'9'}],parameters:[{id:90,fields:[{id:1,type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}]}});
const receiptCandidate=()=>({ok:true,ownerKey:OWNER,preview:{schema:'framing-template-preview/1',token:TOKEN,valid:true,revision:'7',members:[{handle:1,kind:'boundary',role:'boundary',rect:[0,0,27,3880],length:3880,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:S.DEFINITION_CHAIN,sources:receiptSources(),supportComplete:true,support:[]}});
const malformedPreviewCases=[
  ['missing-token',r=>{delete r.preview.token;}],['zero-token',r=>{r.preview.token=0;}],
  ['overflow-token',r=>{r.preview.token=4294967296;}],['fraction-token',r=>{r.preview.token=1.5;}],
  ['string-token',r=>{r.preview.token=String(TOKEN);}],['missing-owner',r=>{delete r.ownerKey;}],
  ['invalid-owner',r=>{r.ownerKey='E'.repeat(64);}]
];

async function receiptSession(reply){
  const f=await fixture({session:'h4-receipt-service'}),calls=[];
  const transport={post:async(url,body)=>{calls.push({url,body});return url.endsWith('/read')?receiptRead():reply;},
    command:async cmd=>{calls.push({cmd});return {ok:true,cancelled:true,history_changed:false};}};
  const s=new Session({host:f.w,transport,boundaryId:1});await s.open();s.save(F.create('receipt-recipe','Receipt'));
  s.selectSource(1,{boundary:'rc',timber:'literal'},receiptSources());calls.length=0;
  return {...f,s,calls};
}

for(const [name,corrupt] of malformedPreviewCases)test('H4_R03_MALFORMED_SESSION_'+name+' retains the unresolved lease without a guessed cancel',async()=>{
  const reply=receiptCandidate();corrupt(reply);const f=await receiptSession(reply);
  await assert.rejects(()=>f.s.preview(),/FT_PREVIEW/);
  assert.equal(f.s.phase,'unknown','H4_R03_MALFORMED_SUCCESS_STAYS_UNKNOWN_'+name);
  assert.ok(f.s.lease,'H4_R03_MALFORMED_SUCCESS_RETAINS_LEASE_'+name);
  assert.throws(()=>f.w.assertEditable(),/候選|確認/);
  assert.equal(f.calls.filter(call=>call.cmd).length,0,'H4_R03_MALFORMED_SUCCESS_ZERO_CANCEL_'+name);
  await assert.rejects(()=>f.s.cancel(),/FT_PENDING/);
});

test('H4_R03_MALFORMED_RECEIPT keeps command and owner until corrected exact cleanup arrives',async()=>{
  const f=await receiptSession(receiptCandidate()),command='framing-template-preview original-request';
  f.s.lease=f.w.beginTimberPreview('framing-template');const lease=f.s.lease;
  f.s.phase='unknown';f.s.pendingCommand=command;
  for(const [,corrupt] of malformedPreviewCases){
    const malformed=receiptCandidate();corrupt(malformed);
    await assert.rejects(()=>f.s.settlePreviewReceipt(command,malformed),/預覽|回執|FT_PREVIEW/);
    assert.equal(f.s.phase,'unknown','H4_R03_BAD_RECEIPT_REMAINS_UNKNOWN');
    assert.equal(f.s.lease,lease,'H4_R03_BAD_RECEIPT_RETAINS_EXACT_LEASE');
    assert.equal(f.s.pendingCommand,command,'H4_R03_BAD_RECEIPT_RETAINS_EXACT_COMMAND');
    assert.equal(f.calls.filter(call=>call.cmd).length,0,'H4_R03_BAD_RECEIPT_NEVER_GUESSES_CANCEL');
  }
  assert.equal(await f.s.settlePreviewReceipt(command,receiptCandidate()),true);
  assert.deepEqual(f.calls.filter(call=>call.cmd).map(call=>call.cmd),[CANCEL],'H4_R03_CORRECTED_RECEIPT_CANCELS_ONCE');
  assert.equal(f.s.pending,false);f.w.assertEditable();
});

test('H4_R03_CLEANUP_UINT32_BOUNDARIES valid cleanup survives an invalid display contract',async()=>{
  for(const token of [1,4294967295]){
    const reply=receiptCandidate();reply.preview.token=token;delete reply.preview.members;
    const f=await receiptSession(reply);await assert.rejects(()=>f.s.preview(),/FT_PREVIEW_CONTRACT/);
    assert.deepEqual(f.calls.filter(call=>call.cmd).map(call=>call.cmd),[`framing-template-cancel ${token} ${OWNER}`]);
    assert.equal(f.s.pending,false);f.w.assertEditable();
  }
});

test('H4_R03_MALFORMED_CLEANUP_UNKNOWN keeps the exact cancel receipt pending without resending',async()=>{
  const reply=receiptCandidate();delete reply.preview.members;
  const f=await receiptSession(reply);
  f.s.transport.command=async cmd=>{f.calls.push({cmd});return {ok:false,transport:true,sent:true,error:'cleanup response lost'};};
  await assert.rejects(()=>f.s.preview(),/FT_PREVIEW_CONTRACT/);
  assert.equal(f.s.phase,'unknown','H4_R03_UNKNOWN_CLEANUP_PHASE_PRESERVED');
  assert.equal(f.s.pendingCommand,CANCEL,'H4_R03_UNKNOWN_CLEANUP_EXACT_COMMAND');
  assert.ok(f.s.lease);assert.equal(f.s.candidate.token,TOKEN);assert.equal(f.s.ownerKey,OWNER);
  await assert.rejects(()=>f.s.cancel(),/FT_PENDING/);
  assert.deepEqual(f.calls.filter(call=>call.cmd).map(call=>call.cmd),[CANCEL],'H4_R03_UNKNOWN_CLEANUP_NOT_RESENT');
  assert.equal(f.s.settleRecovered(CANCEL,{ok:true,cancelled:true,history_changed:false}),true);
  assert.equal(f.s.pending,false);f.w.assertEditable();
});

test('H4_R03_LATE_PREVIEW_CLEANUP_UNKNOWN preserves the cancel receipt and unresolved status',async()=>{
  const f=await receiptSession(receiptCandidate());let deliver,reached;
  const delayed=new Promise(resolve=>{deliver=resolve;}),dispatched=new Promise(resolve=>{reached=resolve;});
  f.s.transport.post=async(url,body)=>{f.calls.push({url,body});reached();return delayed;};
  f.s.transport.command=async cmd=>{f.calls.push({cmd});return {ok:false,transport:true,sent:true,error:'late cleanup response lost'};};
  const pending=f.s.preview();await dispatched;
  f.w.observe('line boundary 1 outline 0,0 4000,0 4000,3000 0,3000',{ok:true,history_changed:true});
  deliver(receiptCandidate());await assert.rejects(()=>pending,/FT_STALE/);
  assert.equal(f.s.phase,'unknown','H4_R03_LATE_CLEANUP_UNKNOWN_PRESERVED');
  assert.equal(f.s.pendingCommand,CANCEL,'H4_R03_LATE_CLEANUP_EXACT_COMMAND');
  assert.ok(f.s.lease);assert.equal(f.s.candidate.token,TOKEN);assert.equal(f.s.ownerKey,OWNER);
  assert.doesNotMatch(f.s.reason,/已取消/,'H4_R03_LATE_CLEANUP_REASON_NOT_RESOLVED');
  assert.match(f.s.reason,/未明|核對原回執/,'H4_R03_LATE_CLEANUP_REASON_STILL_PENDING');
  await assert.rejects(()=>f.s.cancel(),/FT_PENDING/);
  assert.deepEqual(f.calls.filter(call=>call.cmd).map(call=>call.cmd),[CANCEL],'H4_R03_LATE_CLEANUP_NOT_RESENT');
  assert.equal(f.s.settleRecovered(CANCEL,{ok:true,cancelled:true,history_changed:false}),true);
  assert.equal(f.s.pending,false);f.w.assertEditable();
});

async function receiptWorkspace({lostResponse=false,lookupComplete=false}={}){
  const f=await fixture({session:'h4-workspace-receipt'}),calls=[],lookups=[],failures=[],registry=new Map(),acks=new Set();let s;
  class CapturedSession extends Session{constructor(options){super(options);s=this;}}
  const malformed=receiptCandidate();delete malformed.preview.token;
  Object.assign(f.env,{ReferenceWorkspace:f.w,pendingApiResults:registry,acknowledgedApiResults:acks,
    apiRequest:async cmd=>{calls.push({cmd});return {ok:true,cancelled:true,history_changed:false};},
    connectionFailed:message=>{failures.push(message);f.env.connection.phase='error';},
    readApiReceipt:async id=>{lookups.push(id);return lookupComplete?receiptCandidate():malformed;},
    fetch:async(url,request)=>{
      calls.push({url,request});
      if(url.endsWith('/preview')&&lostResponse)throw TypeError('Injected lost preview response');
      return {ok:true,headers:{get:()=>f.env.connection.session},json:async()=>url.endsWith('/read')?receiptRead():malformed};
    }});
  f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={...S,Session:CapturedSession};f.env.document.querySelector=()=>null;
  const filename=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
  vm.runInNewContext(fs.readFileSync(filename,'utf8'),f.env,{filename});
  assert.equal(await f.env.window.FramingWorkspace.open(1,null,'framing'),true);
  s.save(F.create('workspace-receipt','Receipt'));s.selectSource(1,{boundary:'rc',timber:'literal'},receiptSources());calls.length=0;
  return {...f,s,calls,lookups,failures,registry,acks};
}

for(const lostResponse of [false,true])test('H4_R03_MALFORMED_POST_'+(lostResponse?'lookup':'direct')+' keeps its original receipt ID unacknowledged',async()=>{
  const f=await receiptWorkspace({lostResponse});await assert.rejects(()=>f.s.preview());
  const posts=f.calls.filter(call=>call.url?.endsWith('/preview'));assert.equal(posts.length,1,'H4_R03_MALFORMED_PREVIEW_NOT_RESENT');
  const id=posts[0].request.headers['X-Geometry-Request-Id'];
  assert.equal(f.s.phase,'unknown','H4_R03_POST_UNKNOWN');assert.ok(f.s.lease,'H4_R03_POST_RETAINS_LEASE');
  assert.equal(f.registry.get(id),'framing-template-preview '+id,'H4_R03_POST_PRESERVES_RECEIPT_ID');
  assert.equal(f.s.pendingCommand,f.registry.get(id),'H4_R03_POST_SESSION_OWNS_SAME_RECEIPT');
  assert.equal(f.acks.has(id),false,'H4_R03_MALFORMED_POST_NOT_ACKNOWLEDGED');
  assert.deepEqual(f.lookups,[id],'H4_R03_POST_LOOKS_UP_ONLY_ORIGINAL_REQUEST');
  assert.equal(f.calls.filter(call=>call.cmd).length,0);assert.throws(()=>f.w.assertEditable(),/候選|確認/);
});

test('H4_R03_MALFORMED_POST_CORRECTED_LOOKUP acknowledges only a complete original receipt',async()=>{
  const f=await receiptWorkspace({lookupComplete:true});await f.s.preview();
  const posts=f.calls.filter(call=>call.url?.endsWith('/preview'));assert.equal(posts.length,1);
  const id=posts[0].request.headers['X-Geometry-Request-Id'];
  assert.deepEqual(f.lookups,[id],'H4_R03_DIRECT_MALFORMED_MUST_BE_RECOVERED');
  assert.equal(f.registry.size,0);assert.equal(f.acks.has(id),true);assert.equal(f.s.phase,'confirmable');
  await f.s.cancel();assert.equal(f.calls.filter(call=>call.cmd===CANCEL).length,1);f.w.assertEditable();
});

const {fixture:appReceiptFixture}=require(path.join(ROOT,'tests/fixtures/evidence_adoption_host.cjs'));
function appReceiptState(f){
  vm.runInContext('globalThis.h4ReceiptState={pending:pendingApiResults,acks:acknowledgedApiResults};',f.env);
  return f.env.h4ReceiptState;
}
function receiptReplies(f,results,lookups){
  const original=f.env.fetch;
  f.env.fetch=async(url,request)=>{
    const body=JSON.parse(request.body);
    if(!body.receipt)return original(url,request);
    lookups.push(body.receipt);assert.ok(results.has(body.receipt),'H4_R03_RECEIPT_ID_KNOWN');
    return {ok:true,headers:{get:()=> 'test-session'},json:async()=>({ok:true,result:results.get(body.receipt)})};
  };
}

test('H4_R03_RECOVERY_MALFORMED_CONTINUES other receipts without observing or acknowledging the bad one',async()=>{
  const native=[],f=appReceiptFixture({native:async cmd=>{native.push(cmd);return {ok:true,cancelled:true,history_changed:false};}}),state=appReceiptState(f),lookups=[];
  const badId='bad-framing-receipt',badCommand='framing-template-preview '+badId,goodId='good-line-receipt',goodCommand='line # recovered companion';
  const malformed=receiptCandidate();delete malformed.ownerKey;
  const results=new Map([[badId,malformed],[goodId,{ok:true,history_changed:false}]]);receiptReplies(f,results,lookups);
  const s=new Session({host:f.w,transport:{command:cmd=>f.api(cmd)},boundaryId:1});s.lease=f.w.beginTimberPreview('framing-template');
  const lease=s.lease;s.phase='unknown';s.pendingCommand=badCommand;
  f.env.window.FramingWorkspace={settleRecovered:(cmd,result)=>s.settlePreviewReceipt(cmd,result),isRecoveryCancel:cmd=>cmd===CANCEL};
  const observed=[],observe=f.w.observe;f.w.observe=(cmd,result)=>{observed.push(cmd);return observe(cmd,result);};
  state.pending.set(badId,badCommand);state.pending.set(goodId,goodCommand);
  await assert.rejects(()=>f.recover(),/骨架|回執|候選/);
  assert.deepEqual(lookups,[badId,goodId],'H4_R03_RECOVERY_REACHES_SECOND_RECEIPT');
  assert.equal(observed.includes(badCommand),false,'H4_R03_BAD_RECEIPT_NOT_OBSERVED');
  assert.equal(observed.includes(goodCommand),true,'H4_R03_GOOD_RECEIPT_OBSERVED');
  assert.equal(state.pending.get(badId),badCommand,'H4_R03_BAD_RECEIPT_STAYS_PENDING');assert.equal(state.acks.has(badId),false);
  assert.equal(state.pending.has(goodId),false);assert.equal(state.acks.has(goodId),true);
  assert.equal(s.phase,'unknown');assert.equal(s.pendingCommand,badCommand);assert.equal(s.lease,lease);assert.deepEqual(native,[]);
  results.set(badId,receiptCandidate());await f.recover();
  assert.deepEqual(native,[CANCEL],'H4_R03_RECOVERY_CORRECTED_EXACT_CANCEL_ONCE');
  assert.equal(state.pending.size,0);
  assert.ok(f.requests.find(request=>request.cmd===CANCEL)?.ack.includes(badId),'H4_R03_CORRECTED_RECEIPT_ACK_SENT_WITH_EXACT_CANCEL');
  assert.equal(s.pending,false);f.w.assertEditable();
});

test('H4_R03_RECOVERY_MALFORMED_NO_ABORT defers history abort while any preview receipt is incomplete',async()=>{
  const native=[],f=appReceiptFixture({native:async cmd=>{native.push(cmd);return {ok:true,history_changed:false};}}),state=appReceiptState(f),lookups=[];
  f.w.observe('line history-begin',{ok:true,history_changed:false});const group=f.w.history.group;assert.ok(group);
  const id='incomplete-before-abort',malformed=receiptCandidate();malformed.preview.token=4294967296;
  state.pending.set(id,'framing-template-preview '+id);receiptReplies(f,new Map([[id,malformed]]),lookups);
  await assert.rejects(()=>f.recover(),/骨架|回執|候選/);
  assert.deepEqual(native,[],'H4_R03_INCOMPLETE_RECEIPT_NO_HISTORY_ABORT');
  assert.equal(f.w.history.group,group,'H4_R03_INCOMPLETE_RECEIPT_PRESERVES_GROUP');
  assert.equal(state.pending.has(id),true);assert.equal(state.acks.has(id),false);
});
