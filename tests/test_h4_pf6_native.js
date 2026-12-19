'use strict';
// A real bridge, shipping PF6/R03 Sessions, actual ReferenceWorkspace and App
// POST/receipt/history functions. DOM and HTTP response framing are ports.
// The separate P1286 module owns Chromium evidence; this is not browser proof.
const {test}=require('node:test');
const {assert,clone,sessionModule,shipping,connect}=require('./fixtures/h4_pf6_vm.cjs');
const {Bridge,scheduleEntry}=require('./fixtures/h4_pf6_native.cjs');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const F=require('../geometry-web/framing-recipes.js'),R03=require('../geometry-web/framing-template-session.js');
const input={fillId:1,A:{kind:'literal',value:27},B:{kind:'literal',value:30},roles:{u:'secondary',v:'primary'}};
async function seed(b){
  await b.ok('reset');await b.ok('identity-epoch '+'17'.repeat(16));
  for(const command of ['surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000',
    'surface 2 origin 6000 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000',
    'boundary 8 outline 0,0 300,0 300,300 0,300 kind room_plan','timber 200 27 33 role boundary','place 200 on 2 at-face e0 +u +n'])await b.ok('line '+command);
  const rev=(await b.ok('engineering-read')).revision;
  const material=await b.packet('engineering-preview',{schema:'engineering-transaction/1',expectedRevision:rev,operations:[
    {op:'publish-material',value:{id:'pf-board',version:1,name:'PF6測試板',kind:'panel',width:100,length:100,thickness:'9'}},
    {op:'publish-material',value:{id:'h4-board',version:1,name:'R03測試板',kind:'panel',width:915,length:1830,thickness:'6'}},
    {op:'put-parameter',value:{id:90,name:'承接門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]});
  assert.ok(material.ok&&material.preview.valid,'H4_PF6_NATIVE_SEED_MATERIAL');await b.ok('engineering-confirm '+material.preview.token);
  const current=await b.ok('panel-fill-read'),panel=await b.packet('panel-fill-preview',{schema:'panel-fill-transaction/1',expectedRevision:current.revision,operations:[
    {op:'put-finish-surface',value:{id:1,name:'PF6完成面',boundaryId:8,frame:{origin:[0,0,0],U:'+X',V:'+Y',N:'+Z'},structureSide:1,obstacles:[]}},
    {op:'put-panel-fill',value:{id:1,finishSurfaceId:1,panel:{id:'pf-board',version:1},lengthAlong:'v',origin:[0,0],gap:3,pattern:'straight',threshold:{parameterId:90,fieldId:1}}}]});
  assert.ok(panel.ok&&panel.preview.valid,'H4_PF6_NATIVE_SEED_FILL');await b.ok('panel-fill-confirm '+panel.preview.token);await b.ok('line identity-ledger activate');
}
async function page(b){
  const f=await fixture({session:'h4-pf6-service',api:cmd=>b.ask(cmd)});f.env.ReferenceWorkspace=f.w;const app=shipping(f.env),calls=[],receipts=new Map();
  f.env.fetch=async(url,request)=>{
    const body=JSON.parse(request.body),id=body.requestId||request.headers['X-Geometry-Request-Id'];calls.push({url,body:clone(body),id});let result;
    if(body.receipt)result={ok:true,result:receipts.get(body.receipt)};
    else if(url.endsWith('/suggest'))result=await b.packet('pf6-suggest',body);
    else if(url.endsWith('/select'))result=await b.packet('pf6-select',body);
    else if(url==='/api')result=await b.ask(body.cmd);
    else throw Error('unexpected production route '+url);
    if(id)receipts.set(id,result);return {ok:true,headers:{get:name=>name==='X-Geometry-Session'?'h4-pf6-service':null},json:async()=>result};
  };
  const read=await b.ok('panel-fill-read');f.w.observeNativeRevision(read);return {...f,app,calls};
}
async function r03(b,p){
  const s=new R03.Session({host:p.w,boundaryId:1,transport:{post:(url,body)=>b.packet(url.endsWith('/read')?'framing-template-read':'framing-template-preview',body),command:cmd=>p.app.apiRequest(cmd)}});
  await s.open();s.save(F.create('h4-pf6-recipe','H4 PF6交錯'));s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'h4-board',version:1},threshold:{parameterId:90,fieldId:1}});return s;
}
async function pf6(b,p){
  const {Session}=sessionModule(),r=await b.ok('panel-fill-read');
  const s=new Session({host:p.w,transport:{post:(...args)=>p.app.panelFillBuilderPost(...args),command:cmd=>p.app.apiRequest(cmd)},boundaryId:8,fillId:1,revision:String(r.revision),snapshot:r.uiContract.state,sources:r.sources});connect(p,s);return s;
}
async function selectAll(s){await s.suggest(clone(input));await s.select(s.suggestions.entries.filter(row=>row.selectable&&row.valid).map(row=>row.key));return s.preview();}

test('H4 PF6 native App and R03 share one lease and material-list save resumes after exact cancel',{timeout:180000},async()=>{
  sessionModule();const b=new Bridge();try{
    await seed(b);const p=await page(b),framing=await r03(b,p),s=await pf6(b,p),before=await b.formal(),undo=p.w.history.undo.length;
    await framing.preview();const calls=p.calls.length;
    await assert.rejects(()=>s.suggest(clone(input)),undefined,'H4_PF6_R03_OWNER_BLOCKS_APP');assert.equal(p.calls.length,calls,'H4_PF6_R03_ZERO_POST');
    assert.equal((await framing.cancel()).cancelled,true,'H4_PF6_R03_EXACT_CANCEL');
    await selectAll(s);assert.equal(s.confirmable,true,'H4_PF6_AFTER_R03_CANCEL_REACHABLE');
    await assert.rejects(()=>framing.preview(),undefined,'H4_PF6_OWNER_BLOCKS_R03');
    const references=await b.ok('references'),schedule=scheduleEntry(b,p,references);assert.equal(await schedule.open(),true,'H4_PF6_SCHEDULE_READ_REACHABLE');
    assert.deepEqual([...schedule.snapshot().ids],[200],'H4_PF6_SCHEDULE_EXCLUDES_PREVIEW');schedule.elements.get('#cuttingSave').onclick();
    assert.equal(p.w.readFeatureAttachment(schedule.Settings.KIND),null,'H4_PF6_SCHEDULE_SAVE_BLOCKED');assert.equal(p.w.history.undo.length,undo,'H4_PF6_PENDING_ZERO_HISTORY');p.w.assertTimberPreview(s.lease,s.cleanupToken);
    await s.cancel();assert.equal(p.calls.filter(row=>/^pf6-cancel /.test(row.body.cmd)).length,1,'H4_PF6_EXACT_NATIVE_CANCEL_ONCE');p.w.assertEditable();
    assert.deepEqual(await b.formal(),before,'H4_PF6_CROSS_NATIVE_ZERO_WRITE');await framing.preview();assert.equal(framing.phase,'confirmable','H4_PF6_NEXT_R03_REACHABLE');await framing.cancel();
    schedule.elements.get('#cuttingSave').onclick();assert.deepEqual(clone(p.w.readFeatureAttachment(schedule.Settings.KIND)),schedule.Settings.empty(),'H4_PF6_SCHEDULE_SAME_SAVE_RESUMES');assert.equal(p.w.history.undo.length,undo+1,'H4_PF6_SCHEDULE_ONE_HOST_HISTORY');
    assert.deepEqual(await b.formal(),before,'H4_PF6_CROSS_NATIVE_ZERO_WRITE');
  }finally{await b.stop('pf6-r03-schedule');}
});

test('H4 PF6 native PENDING releases tokenless local owner and preserves a foreign R03 candidate',{timeout:180000},async()=>{
  sessionModule();const b=new Bridge();try{
    await seed(b);const p=await page(b),framing=await r03(b,p),payload=framing.payload(),s=await pf6(b,p),before=await b.formal(),undo=p.w.history.undo.length;
    await s.suggest(clone(input));await s.select(s.suggestions.entries.filter(row=>row.selectable&&row.valid).map(row=>row.key));
    const foreign=await b.packet('framing-template-preview',payload);assert.ok(foreign.ok&&foreign.preview.valid,'H4_PF6_NATIVE_FOREIGN_OWNER');
    await assert.rejects(()=>s.preview(),error=>error.code==='PENDING','H4_PF6_NATIVE_PENDING_OBSERVED');
    assert.equal(s.pending,false,'H4_PF6_NATIVE_PENDING_RELEASES_NEW_LEASE');p.w.assertEditable();
    assert.equal(p.calls.filter(row=>/^pf6-cancel /.test(row.body.cmd)).length,0,'H4_PF6_NATIVE_PENDING_ZERO_FOREIGN_CANCEL');
    const cancel=await b.ok('framing-template-cancel '+foreign.preview.token+' '+foreign.ownerKey);assert.equal(cancel.cancelled,true,'H4_PF6_FOREIGN_ORIGINAL_TOKEN_REMAINS');
    await selectAll(s);assert.equal(s.confirmable,true,'H4_PF6_PENDING_NEXT_PREVIEW_REACHABLE');await s.cancel();
    assert.equal(p.w.history.undo.length,undo,'H4_PF6_NATIVE_PENDING_ZERO_HISTORY');assert.deepEqual(await b.formal(),before,'H4_PF6_NATIVE_PENDING_ZERO_WRITE');
  }finally{await b.stop('pf6-foreign-pending');}
});

test('H4 PF6 native App commits one batch and shipping undo redo restore the whole selection',{timeout:180000},async()=>{
  sessionModule();const b=new Bridge();try{
    await seed(b);const p=await page(b),s=await pf6(b,p),before=(await b.ok('dump')).text,undo=p.w.history.undo.length;
    await selectAll(s);const selected=s.selected.slice(),created=s.candidate.createdDefinitions.map(row=>row.tempKey).sort();assert.ok(selected.length>1,'H4_PF6_NATIVE_MULTIPLE_EXPLICIT_KEYS');
    const result=await s.confirm();assert.equal(result.ok,true,'H4_PF6_NATIVE_APP_CONFIRM');assert.equal(p.w.history.undo.length,undo+1,'H4_PF6_NATIVE_ONE_HOST_HISTORY');
    const after=(await b.ok('dump')).text;assert.notEqual(after,before,'H4_PF6_NATIVE_BATCH_WRITTEN');assert.deepEqual(result.actionReceipt.idMap.map(row=>row.tempKey).sort(),created,'H4_PF6_NATIVE_FORMAL_ID_RECEIPT');
    assert.equal((await p.app.apiRequest('line undo')).ok,true,'H4_PF6_NATIVE_UNDO');assert.equal((await b.ok('dump')).text,before,'H4_PF6_NATIVE_UNDO_WHOLE_BATCH');
    assert.equal((await p.app.apiRequest('line redo')).ok,true,'H4_PF6_NATIVE_REDO');assert.equal((await b.ok('dump')).text,after,'H4_PF6_NATIVE_REDO_WHOLE_BATCH');assert.equal(p.w.history.undo.length,undo+1,'H4_PF6_NATIVE_REDO_ONE_HISTORY');
  }finally{await b.stop('pf6-one-history');}
});

// Source: issue 128 comment 7326081726, independently replayed on this prefix.
{
'use strict';
// Actual PF6 Session/Workspace/App POST + central ReferenceWorkspace + real
// pinned R14 provider + real native bridge. Node VM/transport ports, not Chrome
// or an HTTP server. No native response is substituted with a canned result.
const {test}=require('node:test'),assert=require('node:assert/strict');
const {deferred,turn,reflect}=require('./fixtures/h4_pf6_handoff_vm.cjs');
const {Bridge,seed,page,input,allSelected,r14,foreignR03}=require('./fixtures/h4_pf6_interleave_native.cjs');

test('H4 PF6 native pinned R14 retires before actual App suggest and select dispatch',{timeout:180000},async()=>{
  const b=new Bridge();try{
    const read=await seed(b),p=await page(b,read),before=await b.formal(),firstGate=deferred(),first=await r14(b,p,firstGate);
    const pending=reflect(p.s.suggest(input()));let waitingError;
    try{await turn();assert.deepEqual(first.calls,['line cancel-preview'],'H4_PF6_NATIVE_R14_SUGGEST_RETIRES');assert.equal(p.posts.length,0,'H4_PF6_NATIVE_SUGGEST_ZERO_POST_DURING_RETIREMENT');assert.equal(p.s.lease,null,'H4_PF6_NATIVE_SUGGEST_NO_PREMATURE_LEASE');}catch(error){waitingError=error;}finally{firstGate.resolve();}
    const outcome=await pending;if(waitingError)throw waitingError;assert.equal(outcome.error,undefined,'H4_PF6_NATIVE_R14_TO_SUGGEST_REACHABLE');
    assert.equal(first.provider.hasOwner(),false);assert.ok(p.s.suggestions?.valid&&p.s.suggestions.appView.completeForScope);
    const owner=p.s.lease,keys=p.s.suggestions.entries.filter(e=>e.valid&&e.selectable).map(e=>e.key);assert.ok(keys.length>0);await p.s.select(keys);
    const secondGate=deferred(),second=await r14(b,p,secondGate),count=p.posts.length,preview=reflect(p.s.preview());waitingError=null;
    try{await turn();assert.deepEqual(second.calls,['line cancel-preview'],'H4_PF6_NATIVE_R14_SELECT_RETIRES');assert.equal(p.posts.length,count,'H4_PF6_NATIVE_SELECT_ZERO_POST_DURING_RETIREMENT');assert.equal(p.s.lease,owner,'H4_PF6_NATIVE_SELECT_RETAINS_OWN_EXACT_LEASE');}catch(error){waitingError=error;}finally{secondGate.resolve();}
    const selected=await preview;if(waitingError)throw waitingError;assert.equal(selected.error,undefined,'H4_PF6_NATIVE_R14_TO_SELECT_REACHABLE');
    assert.equal(second.provider.hasOwner(),false);assert.equal(p.s.confirmable,true,'H4_PF6_NATIVE_ACTUAL_APP_CONFIRMABLE');
    const token=p.s.cleanupToken;assert.equal(token,String(selected.value.token),'H4_PF6_NATIVE_EXACT_CLEANUP_TOKEN');assert.match(token,/^[1-9][0-9]*$/);assert.ok(BigInt(token)<=4294967295n);await p.s.cancel();
    assert.deepEqual(p.commands.map(row=>row.command),['pf6-cancel '+token],'H4_PF6_NATIVE_ONLY_OWN_EXACT_CANCEL');p.w.assertEditable();
    assert.deepEqual(await b.formal(),before,'H4_PF6_NATIVE_R14_HANDOFF_ZERO_FORMAL_WRITE');
    console.log('H4_PF6_NATIVE '+JSON.stringify({case:'r14-to-suggest-select',retirements:first.calls.length+second.calls.length,posts:p.wire.map(v=>v.mode),exactOwnerAtDispatch:true,formalUnchanged:true}));
  }finally{await b.stop('r14-to-suggest-select');}
});

for(const phase of ['suggest','select'])test('H4 PF6 native '+phase+' PENDING releases only new lease and leaves foreign R03 cancel reachable',{timeout:180000},async()=>{
  const b=new Bridge();try{
    const read=await seed(b),p=await page(b,read);if(phase==='select')await allSelected(p);
    const before=await b.formal(),foreign=await foreignR03(b),count=p.posts.length;
    const outcome=await reflect(phase==='suggest'?p.s.suggest(input()):p.s.preview());
    assert.equal(p.posts.length,count+1,'H4_PF6_NATIVE_PENDING_DISPATCH_REACHED_'+phase);
    assert.equal(p.wire.at(-1).result.code,'PENDING','H4_PF6_NATIVE_REAL_PENDING_'+phase);
    assert.equal(outcome.error?.code,'PENDING','H4_PF6_NATIVE_PENDING_NOT_TRANSPORT_UNKNOWN_'+phase);
    assert.equal(p.s.cleanupToken,null);assert.equal(p.s.lease,null,'H4_PF6_NATIVE_PENDING_RELEASES_LOCAL_LEASE_'+phase);
    assert.equal(p.s.pending,false,'H4_PF6_NATIVE_PENDING_NO_PERMANENT_LOCAL_BLOCK_'+phase);assert.deepEqual(p.commands,[],'H4_PF6_NATIVE_PENDING_ZERO_FOREIGN_CANCEL_'+phase);p.w.assertEditable();
    const cancelled=await b.ok('framing-template-cancel '+foreign.preview.token+' '+foreign.ownerKey);assert.equal(cancelled.cancelled,true,'H4_PF6_NATIVE_FOREIGN_EXACT_CANCEL_RETAINED_'+phase);
    await allSelected(p);await p.s.preview();assert.equal(p.s.confirmable,true,'H4_PF6_NATIVE_NEXT_PREVIEW_REACHABLE_'+phase);await p.s.cancel();
    assert.deepEqual(await b.formal(),before,'H4_PF6_NATIVE_PENDING_ZERO_FORMAL_WRITE_'+phase);
    console.log('H4_PF6_NATIVE '+JSON.stringify({case:'pending-'+phase,rejection:'PENDING',released:true,foreignExactCancel:true,nextPreview:'confirmable',formalUnchanged:true}));
  }finally{await b.stop('pending-'+phase);}
});

for(const phase of ['suggest','select','cancel'])test('H4 PF6 native retirement keeps unknown '+phase+' until original actual receipt',{timeout:180000},async()=>{
  const b=new Bridge();try{
    const read=await seed(b),p=await page(b,read),before=await b.formal();
    if(phase!=='suggest'){await allSelected(p);if(phase==='cancel')await p.s.preview();}
    p.control.drop=phase;await reflect(phase==='suggest'?p.s.suggest(input()):phase==='select'?p.s.preview():p.s.cancel());
    assert.equal(p.s.phase,'unknown','H4_PF6_NATIVE_LOST_REPLY_ENTERS_UNKNOWN_'+phase);assert.equal(p.control.receipt?.ok,true,'H4_PF6_NATIVE_RECEIPT_FROM_ACTUAL_PROCESSING_'+phase);
    const owner=p.s.lease,command=p.s.pendingCommand,dispatches=p.posts.length,commands=p.commands.length,rows=b.rows.length;
    await p.workspace.retireContext();await p.workspace.recoverRetired();assert.equal(p.workspace.isOpen,false);
    assert.equal(p.workspace.pending,true,'H4_PF6_NATIVE_UNKNOWN_RETIREMENT_PENDING_'+phase);assert.equal(p.s.lease,owner);assert.equal(p.s.pendingCommand,command);
    assert.equal(b.rows.length,rows,'H4_PF6_NATIVE_UNKNOWN_ZERO_NATIVE_RESEND_'+phase);assert.equal(p.posts.length,dispatches);assert.equal(p.commands.length,commands);
    assert.equal(await p.workspace.settleRecovered(command,p.control.receipt,'different-service'),false,'H4_PF6_NATIVE_FOREIGN_SESSION_RECEIPT_REJECTED_'+phase);
    p.control.drop=null;p.env.connection.phase='ready';
    assert.equal(await p.workspace.settleRecovered(command,p.control.receipt,'h4-pf6-service'),true,'H4_PF6_NATIVE_ORIGINAL_RECEIPT_SETTLED_'+phase);
    assert.equal(p.s.lease,null);assert.equal(p.workspace.pending,false);p.w.assertEditable();
    if(phase==='select')assert.deepEqual(p.commands.map(row=>row.command),['pf6-cancel '+p.control.receipt.preview.token],'H4_PF6_NATIVE_RETIREMENT_EXACT_SELECT_CANCEL');
    if(phase==='cancel')assert.equal(p.commands.length,commands,'H4_PF6_NATIVE_CANCEL_RECEIPT_NO_RESEND');
    assert.equal(p.commands.some(row=>row.command==='line cancel-preview'),false,'H4_PF6_NATIVE_RETIREMENT_ZERO_TOKENLESS_CANCEL');
    assert.deepEqual(await b.formal(),before,'H4_PF6_NATIVE_RETIRED_RECEIPT_ZERO_FORMAL_WRITE_'+phase);
    console.log('H4_PF6_NATIVE '+JSON.stringify({case:'retired-unknown-'+phase,retained:true,foreignReceiptRejected:true,originalNativeReceiptSettled:true,resend:false,formalUnchanged:true}));
  }finally{await b.stop('retired-unknown-'+phase);}
});
}
