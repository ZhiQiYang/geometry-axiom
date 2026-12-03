'use strict';
const {test}=require('node:test');
const {assert,clone,deferred,tick,sessionModule,shipping,host,connect}=require('./fixtures/h4_pf6_vm.cjs');
const {key,input,state,suggestion,preview}=require('./fixtures/h4_pf6_replies.cjs');
async function setup(options={}){
  const {Session}=sessionModule(),f=await host(),calls=[];
  const transport={post:async(route,body,origin,owner)=>{calls.push({route,body:clone(body),origin,owner});return options.post?options.post(route,body,origin,owner):route.endsWith('/suggest')?suggestion():preview();},
    command:async(command,origin)=>{calls.push({command,origin});return {ok:true,cancelled:true,history_changed:false,revision:'12'};}};
  const s=new Session({host:f.w,transport,boundaryId:1,fillId:1,revision:'12',snapshot:state(),sources:{}});
  connect(f,s);return {...f,s,calls,transport};
}
function waitForR14(h){const gate=deferred(),calls=[];h.env.window.InfiniteGridWorkspace={retireForExternalPreview(){calls.push('retire');return gate.promise;}};return {gate,calls};}
const unchanged=(h,before)=>assert.deepEqual({state:h.w.getProjectState(),undo:h.w.history.undo.length},before,'H4_PF6_HANDOFF_ZERO_WRITE');
const capture=h=>({state:h.w.getProjectState(),undo:h.w.history.undo.length});

for(const scenario of ['suggest-input','select-input','select-selection'])test('H4 PF6 late '+scenario+' reply cannot revive changed intent',async()=>{
  const gate=deferred(),isSelect=scenario.startsWith('select');
  const h=await setup({post:route=>route.endsWith('/select')===isSelect?gate.promise:suggestion()});
  if(isSelect){await h.s.suggest(clone(input));await h.s.select([key]);}
  const pending=isSelect?h.s.preview():h.s.suggest(clone(input));await tick();
  if(scenario.endsWith('selection'))h.s.selected=[];else h.s.input.A.value=28;
  gate.resolve(isSelect?preview():suggestion());await pending;
  assert.equal(h.s.confirmable,false,'H4_PF6_LATE_CHANGED_INTENT_NOT_CONFIRMABLE');assert.equal(h.s.phase,'cancelled','H4_PF6_LATE_CHANGED_INTENT_RETIRED');
  assert.deepEqual(h.calls.filter(row=>row.command).map(row=>row.command),isSelect?['pf6-cancel 7']:[],'H4_PF6_LATE_CHANGED_INTENT_EXACT_CLEANUP');assert.equal(h.s.pending,false);h.w.assertEditable();
});
for(const mode of ['suggest','select'])test('H4 PF6 unsent '+mode+' has no phantom receipt or stranded lease',async()=>{
  const h=await setup({post:route=>{if(mode==='select'&&route.endsWith('/suggest'))return suggestion();throw Object.assign(Error('not delivered'),{transport:true,sent:false});}});
  if(mode==='select'){await h.s.suggest(clone(input));await h.s.select([key]);}
  await assert.rejects(()=>mode==='select'?h.s.preview():h.s.suggest(clone(input)));
  assert.equal(h.s.pending,false,'H4_PF6_UNSENT_RELEASES_TOKENLESS_LEASE');assert.equal(h.s.pendingCommand,null,'H4_PF6_UNSENT_NO_PHANTOM_RECEIPT');assert.equal(h.s.phase,'rejected','H4_PF6_UNSENT_REMAINS_RETRYABLE');h.w.assertEditable();
});

test('H4 PF6 Session waits before acquiring and forwards its exact lease',async()=>{
  const h=await setup(),before=capture(h),wait=waitForR14(h);const pending=h.s.suggest(clone(input));await tick();
  assert.deepEqual(wait.calls,['retire'],'H4_PF6_SESSION_PREFLIGHT_REQUIRED');
  assert.equal(h.s.lease,null,'H4_PF6_WAIT_WITHOUT_LEASE');assert.equal(h.calls.length,0,'H4_PF6_WAIT_ZERO_DISPATCH');h.w.assertEditable();
  wait.gate.resolve({ok:true});await pending;
  assert.equal(h.calls[0].owner,h.s.lease,'H4_PF6_POST_EXACT_OWNER');h.w.assertTimberPreview(h.calls[0].owner);unchanged(h,before);await h.s.cancel();
});

for(const change of ['input','context','cancel'])test('H4 PF6 suggest rechecks '+change+' after retirement',async()=>{
  const h=await setup(),wait=waitForR14(h),value=clone(input);const pending=h.s.suggest(value);const settled=pending.catch(error=>error);await tick();
  if(change==='input')value.A.value=28;
  if(change==='context')h.w.history.frame={...h.w.history.frame};
  if(change==='cancel')await h.s.cancel();
  wait.gate.resolve({ok:true});await settled;
  assert.equal(h.calls.length,0,'H4_PF6_SUGGEST_RECHECK_'+change.toUpperCase());assert.equal(h.s.lease,null,'H4_PF6_STALE_PREPARATION_RELEASE');h.w.assertEditable();
});

for(const change of ['selection','input','context','cancel'])test('H4 PF6 select rechecks '+change+' after retirement',async()=>{
  const h=await setup();await h.s.suggest(clone(input));await h.s.select([key]);const before=h.calls.length,wait=waitForR14(h);
  const pending=h.s.preview(),settled=pending.catch(error=>error);await tick();
  if(change==='selection')h.s.selected=[];
  if(change==='input')h.s.input.A.value=28;
  if(change==='context')h.w.history.frame={...h.w.history.frame};
  if(change==='cancel')await h.s.cancel();
  wait.gate.resolve({ok:true});await settled;
  assert.equal(h.calls.filter(row=>row.route?.endsWith('/select')).length,0,'H4_PF6_SELECT_RECHECK_'+change.toUpperCase());
  assert.equal(h.calls.length,before,'H4_PF6_STALE_ZERO_CANCEL');assert.equal(h.s.lease,null,'H4_PF6_STALE_PREPARATION_RELEASE');h.w.assertEditable();
});

test('H4 PF6 definite PENDING releases only its new tokenless lease',async()=>{
  const h=await setup({post:route=>route.endsWith('/suggest')?suggestion():{ok:false,code:'PENDING',error:'foreign native candidate'}}),before=capture(h);
  await h.s.suggest(clone(input));await h.s.select([key]);await assert.rejects(()=>h.s.preview(),error=>error.code==='PENDING');
  assert.equal(h.s.pending,false,'H4_PF6_PENDING_RELEASES_NEW_LEASE');assert.equal(h.calls.filter(row=>row.command).length,0,'H4_PF6_PENDING_ZERO_FOREIGN_CANCEL');h.w.assertEditable();unchanged(h,before);
});

async function postHost(){
  const h=await setup(),app=shipping(h.env),requests=[];
  h.env.fetch=async(url,request)=>{requests.push({url,body:JSON.parse(request.body)});return {ok:true,headers:{get:()=>h.env.connection.session},json:async()=>suggestion()};};
  return {...h,app,requests};
}
test('H4 PF6 actual POST cannot borrow a same-kind owner',async()=>{
  const h=await postHost(),owner=h.w.beginTimberPreview('pf6');
  await assert.rejects(()=>h.app.panelFillBuilderPost('/panel-fill/builder/suggest',{schema:'test'},h.env.connection.session,{...owner}),undefined,'H4_PF6_POST_FORGED_OWNER_REJECTED');
  assert.equal(h.requests.length,0,'H4_PF6_POST_FORGED_OWNER_ZERO_SEND');h.w.assertTimberPreview(owner);h.w.finishTimberPreview(owner);
});
for(const change of ['session','connection','body','owner'])test('H4 PF6 actual POST rechecks '+change+' after retirement',async()=>{
  const h=await postHost(),owner=h.w.beginTimberPreview('pf6'),wait=waitForR14(h),body={schema:'test',input:{A:27}};
  const pending=h.app.panelFillBuilderPost('/panel-fill/builder/suggest',body,h.env.connection.session,owner),rejected=assert.rejects(()=>pending,undefined,'H4_PF6_POST_WAIT_REJECTS_'+change.toUpperCase());
  await tick();let replacement;
  if(change==='session')h.env.connection.session='replacement';
  if(change==='connection')h.env.connection.phase='error';
  if(change==='body')body.input.A=28;
  if(change==='owner'){h.w.finishTimberPreview(owner);replacement=h.w.beginTimberPreview('pf6');}
  wait.gate.resolve({ok:true});await rejected;assert.equal(h.requests.length,0,'H4_PF6_POST_RECHECK_'+change.toUpperCase());
  if(replacement)h.w.assertTimberPreview(replacement);h.w.finishTimberPreview(replacement||owner);
});

test('H4 PF6 malformed successful select keeps original receipt and lets another receipt settle',async()=>{
  const h=await setup(),app=shipping(h.env),rows=[],receipts=new Map();h.s.transport={post:(...args)=>app.panelFillBuilderPost(...args),command:command=>app.apiRequest(command)};
  let recoverable=false;
  h.env.fetch=async(url,request)=>{
    const body=JSON.parse(request.body),id=body.requestId||request.headers['X-Geometry-Request-Id'];rows.push({url,body,id});
    const answer=value=>({ok:true,headers:{get:key=>key==='X-Geometry-Session'?'h4-pf6-service':null},json:async()=>clone(value)});
    if(body.receipt)return answer({ok:true,result:receipts.get(body.receipt)});
    if(url.endsWith('/suggest'))return answer(suggestion());
    if(url.endsWith('/select')){receipts.set(id,{ok:true,preview:{phase:'SELECTED',token:null}});return answer(receipts.get(id));}
    if(body.cmd==='pf6-cancel 7')return answer({ok:true,cancelled:true,history_changed:false,revision:'12'});
    throw Error('unexpected dispatch '+JSON.stringify(body));
  };
  await h.s.suggest(clone(input));await h.s.select([key]);await assert.rejects(()=>h.s.preview());
  assert.equal(h.s.phase,'unknown','H4_PF6_MALFORMED_SELECT_STAYS_UNKNOWN');assert.equal(h.s.pending,true,'H4_PF6_MALFORMED_SELECT_RETAINS_OWNER');
  const select=rows.find(row=>row.url.endsWith('/select'));assert.ok(select.id,'H4_PF6_MALFORMED_ORIGINAL_REQUEST_ID');
  assert.equal(h.env.pendingApiResults.get(select.id),'pf6-select '+select.id,'H4_PF6_MALFORMED_RECEIPT_NOT_ACKED');
  receipts.set('other-result',{ok:true,history_changed:false,revision:'12'});h.env.pendingApiResults.set('other-result','pf6-cancel 99');h.env.pendingApiSessions.set('other-result','h4-pf6-service');
  await assert.rejects(()=>app.recoverApiResults(),undefined,'H4_PF6_INCOMPLETE_RECOVERY_REMAINS_PENDING');
  assert.equal(h.env.pendingApiResults.has('other-result'),false,'H4_PF6_MALFORMED_RECEIPT_CONTINUES');assert.equal(h.env.acknowledgedApiResults.has(select.id),false,'H4_PF6_MALFORMED_RECEIPT_NOT_ACKED');
  receipts.set(select.id,preview());h.env.connection.phase='loading';await app.recoverApiResults();
  assert.equal(h.s.pending,false,'H4_PF6_LATE_ORIGINAL_HANDLE_CLEANED');assert.equal(rows.filter(row=>row.body.cmd==='pf6-cancel 7').length,1,'H4_PF6_LATE_EXACT_CANCEL_ONCE');assert.equal(rows.filter(row=>row.url.endsWith('/select')).length,1,'H4_PF6_NO_REPLAY');h.w.assertEditable();
});

// Source: issue 128 comment 7326081726, independently replayed on this prefix.
{
'use strict';
// H4 PF6 App interleaving: real production JS and R14 provider; explicit Node
// transport fixtures. Native bridge and Chromium are separate acceptance gates.
const {test}=require('node:test'),assert=require('node:assert/strict');
const {clone,deferred,turn,reflect,sessionFixture,workspaceFixture,r14Provider,suggested}=require('./fixtures/h4_pf6_handoff_vm.cjs');

test('H4 PF6 actual Workspace waits for pinned R14 cleanup before suggest and preserves exact owner through select',async()=>{
  const p=await workspaceFixture(),gate=deferred(),r14=r14Provider(p,{owns:true,gate});
  const pending=reflect(p.s.suggest(p.data.input()));
  try{
    await turn();assert.deepEqual(r14.calls,['line cancel-preview'],'H4_PF6_R14_RETIREMENT_CALLED');
    assert.equal(p.s.lease,null,'H4_PF6_SUGGEST_ACQUIRES_AFTER_RETIREMENT');assert.equal(p.posts.length,0,'H4_PF6_SUGGEST_WAIT_ZERO_POST');
  }finally{gate.resolve({ok:true});}
  const result=await pending;assert.equal(result.error,undefined,'H4_PF6_R14_TO_SUGGEST_REACHABLE');
  assert.equal(r14.provider.hasOwner(),false,'H4_PF6_R14_LOCAL_OWNER_RETIRED');
  const owner=p.s.lease;assert.ok(owner,'H4_PF6_OWN_LEASE_CREATED');
  assert.equal(p.transportCalls[0].owner,owner,'H4_PF6_WORKSPACE_SUGGEST_FORWARDS_EXACT_OWNER');
  assert.equal(p.posts[0].headers['X-Geometry-Session'],'h4-pf6-service','H4_PF6_SUGGEST_WIRE_SESSION');
  assert.equal(p.posts[0].body.expectedRevision,'12','H4_PF6_SUGGEST_WIRE_REVISION');
  assert.match(p.posts[0].headers['X-Geometry-Request-Id'],/^[0-9a-f-]{36}$/,'H4_PF6_SUGGEST_WIRE_RECEIPT_ID');
  await p.s.select([p.data.key]);await p.s.preview();
  assert.equal(p.transportCalls.at(-1).owner,owner,'H4_PF6_WORKSPACE_SELECT_FORWARDS_EXACT_OWNER');
  assert.equal(p.transportCalls.at(-1).origin,p.env.connection.session,'H4_PF6_ORIGIN_SESSION_UNCHANGED');
  assert.equal(p.posts.at(-1).headers['X-Geometry-Session'],'h4-pf6-service','H4_PF6_SELECT_WIRE_SESSION');
  assert.equal(p.posts.at(-1).body.expectedRevision,'12','H4_PF6_SELECT_WIRE_REVISION');
  assert.ok(r14.retireCalls>=2,'H4_PF6_SELECT_USES_CENTRAL_HANDOFF');assert.equal(p.s.confirmable,true);
  await p.s.cancel();assert.deepEqual(p.commands.map(row=>row.command),['pf6-cancel 7'],'H4_PF6_EXACT_CANCEL_ONLY');p.w.assertEditable();
});

for(const phase of ['suggest','select']){
  const changes=phase==='suggest'?['session','context','revision','native-revision','input','cancel','retire']:['session','context','native-revision','input','selection','cancel','retire'];
  for(const change of changes)test('H4 PF6 '+phase+' rechecks '+change+' after awaiting R14 queue',async()=>{
    const p=await sessionFixture();if(phase==='select')await suggested(p);
    const r14=r14Provider(p),gate=r14.block(),input=p.data.input();let cancellation;
    const pending=reflect(phase==='suggest'?p.s.suggest(input):p.s.preview());
    try{
      await turn();assert.equal(p.posts.length,0,'H4_PF6_'+phase.toUpperCase()+'_AWAITS_RETIREMENT');
      if(change==='session')p.env.connection.session='h4-pf6-replaced';
      if(change==='context')p.w.history.frame={...p.w.history.frame,context:{...p.w.context()}};
      if(change==='revision')p.w.setEngineeringDraft({id:'h4-pf6-source-change',kind:'material',base_ref:null,data:{value:1},updated_at:'2026-12-01T00:00:00Z'});
      if(change==='native-revision')p.w.observeNativeRevision({revision:13});
      if(change==='input'){if(phase==='suggest')input.A.value=28;else p.s.input.A.value=28;}
      if(change==='selection')p.s.selected=[];
      if(change==='cancel')cancellation=reflect(p.s.cancel());
      if(change==='retire')p.s.retire();
    }finally{gate.resolve({ok:true});}
    await pending;if(cancellation)await cancellation;
    assert.equal(p.posts.length,0,'H4_PF6_POST_WAIT_RECHECK_'+phase+'_'+change);
    assert.equal(p.commands.length,0,'H4_PF6_PRE_DISPATCH_ZERO_CANCEL_'+phase+'_'+change);
    assert.equal(p.s.lease,null,'H4_PF6_PRE_DISPATCH_NO_STRANDED_LEASE_'+phase+'_'+change);
  });
}

for(const phase of ['suggest','select'])test('H4 PF6 '+phase+' PENDING without own token releases lease and never cancels foreign owner',async()=>{
  let reject=phase==='suggest';const p=await workspaceFixture({post:route=>reject?{ok:false,code:'PENDING',pendingOwner:'framing-template',error:'another exact owner remains'}:p.data.suggestion()});
  if(phase==='select'){await suggested(p);reject=true;}
  const outcome=await reflect(phase==='suggest'?p.s.suggest(p.data.input()):p.s.preview());
  assert.equal(outcome.error?.code,'PENDING','H4_PF6_NATIVE_PENDING_IS_REJECTION_'+phase);
  assert.equal(p.s.cleanupToken,null,'H4_PF6_PENDING_HAS_NO_OWN_TOKEN_'+phase);
  assert.equal(p.s.lease,null,'H4_PF6_PENDING_RELEASES_ONLY_REJECTED_LEASE_'+phase);
  assert.equal(p.s.pending,false,'H4_PF6_PENDING_NO_PERMANENT_LOCAL_BLOCK_'+phase);
  assert.deepEqual(p.commands,[],'H4_PF6_PENDING_ZERO_FOREIGN_CANCEL_'+phase);p.w.assertEditable();
});

test('H4 PF6 actual App POST rejects omitted and copied owner before dispatch',async()=>{
  const p=await workspaceFixture(),owner=p.w.beginTimberPreview('pf6'),body={schema:'panel-fill-builder-suggest/1',expectedRevision:'12',input:p.data.input(),pre:[],post:[]};
  for(const candidate of [undefined,{...owner}]){
    const result=await reflect(p.directPost('/panel-fill/builder/suggest',clone(body),p.env.connection.session,candidate));
    assert.equal(p.posts.length,0,'H4_PF6_APP_EXACT_OWNER_ZERO_POST');assert.ok(result.error,'H4_PF6_APP_KIND_IS_NOT_OWNER_AUTHORITY');
  }
  const result=await p.directPost('/panel-fill/builder/suggest',body,p.env.connection.session,owner);
  assert.equal(result.ok,true,'H4_PF6_APP_EXACT_OWNER_ALLOWED');assert.equal(p.posts.length,1);p.w.finishTimberPreview(owner);
});

for(const change of ['session','native-revision','input','selection','owner'])test('H4 PF6 actual App POST rechecks '+change+' after transport handoff await',async()=>{
  const p=await workspaceFixture(),owner=p.w.beginTimberPreview('pf6'),r14=r14Provider(p),gate=r14.block();
  const body={schema:'panel-fill-builder-select/1',expectedRevision:'12',setKey:'a'.repeat(64),generation:'1',selected:[p.data.key]};
  const pending=reflect(p.directPost('/panel-fill/builder/select',body,p.env.connection.session,owner));
  try{
    await turn();assert.equal(p.posts.length,0,'H4_PF6_POST_TRANSPORT_AWAITS_RETIREMENT');
    if(change==='session')p.env.connection.session='h4-pf6-replaced';
    if(change==='native-revision')p.w.observeNativeRevision({revision:13});
    if(change==='input')body.expectedRevision='13';
    if(change==='selection')body.selected=[];
    if(change==='owner'){p.w.finishTimberPreview(owner);p.w.beginTimberPreview('pf6');}
  }finally{gate.resolve({ok:true});}
  const result=await pending;assert.equal(p.posts.length,0,'H4_PF6_POST_TRANSPORT_RECHECK_'+change);
  assert.ok(result.error,'H4_PF6_POST_STALE_REFUSES_'+change);assert.equal(p.env.pendingApiResults.size,0,'H4_PF6_NOT_SENT_HAS_NO_FAKE_RECEIPT_'+change);
});

for(const phase of ['suggest','select','cancel'])test('H4 PF6 actual Workspace retirement preserves unknown '+phase+' until exact receipt',async()=>{
  let unknown=false;const p=await workspaceFixture({post:route=>{if(unknown)throw Error('H4 response unavailable');return route.endsWith('/suggest')?p.data.suggestion():p.data.preview();},command:command=>unknown?{ok:false,transport:true,command,error:'H4 cancellation reply unavailable'}:{ok:true,cancelled:true}});
  if(phase!=='suggest'){await suggested(p);if(phase==='cancel')await p.s.preview();}
  unknown=true;
  await reflect(phase==='suggest'?p.s.suggest(p.data.input()):phase==='select'?p.s.preview():p.s.cancel());
  assert.equal(p.s.phase,'unknown','H4_PF6_UNKNOWN_ENTERED_'+phase);
  const owner=p.s.lease,command=p.s.pendingCommand,posts=p.posts.length,commands=p.commands.length;
  await p.workspace.retireContext();await p.workspace.recoverRetired();
  assert.equal(p.workspace.isOpen,false);assert.equal(p.workspace.pending,true,'H4_PF6_RETIRED_UNKNOWN_STAYS_PENDING_'+phase);
  assert.equal(p.s.lease,owner,'H4_PF6_RETIRED_UNKNOWN_RETAINS_EXACT_LEASE_'+phase);
  assert.equal(p.s.pendingCommand,command,'H4_PF6_RETIRED_UNKNOWN_RETAINS_RECEIPT_'+phase);
  assert.equal(p.posts.length,posts,'H4_PF6_RETIRED_UNKNOWN_ZERO_RESEND_'+phase);assert.equal(p.commands.length,commands,'H4_PF6_RETIRED_UNKNOWN_ZERO_CANCEL_'+phase);
  assert.equal(await p.workspace.settleRecovered(command,{ok:false,code:'PENDING'},'foreign-session'),false,'H4_PF6_FOREIGN_RECEIPT_CANNOT_RETIRE_'+phase);
  unknown=false;p.env.connection.phase='ready';
  const result=phase==='select'?{ok:true,preview:{token:7}}:phase==='cancel'?{ok:true,cancelled:true}:{ok:false,code:'PENDING'};
  assert.equal(await p.workspace.settleRecovered(command,result,'h4-pf6-service'),true,'H4_PF6_ORIGINAL_RECEIPT_SETTLED_'+phase);
  assert.equal(p.workspace.pending,false,'H4_PF6_SETTLED_RETIREMENT_RELEASES_'+phase);assert.equal(p.s.lease,null);p.w.assertEditable();
  assert.equal(p.commands.some(row=>row.command==='line cancel-preview'),false,'H4_PF6_RETIREMENT_ZERO_TOKENLESS_CANCEL_'+phase);
});
}
