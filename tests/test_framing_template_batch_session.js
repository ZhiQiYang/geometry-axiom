'use strict';
// Controlled protocol replies exercise the real host/history/attachment code.
// Native geometry, independent oracle and Chromium have separate suites.
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const F=require('../geometry-web/framing-recipes.js'),S=require('../geometry-web/framing-template-session.js');
const clone=v=>structuredClone(v),key=t=>t.id+'/'+t.version;
const SOURCE={panel:{id:'h2-batch-board',version:1},threshold:{parameterId:90,fieldId:1}};
const MATERIAL={boundary:'rc',timber:'literal'},OWNER='e'.repeat(64),SCENE='boundary 1 outline 0,0 3740,0 3740,2000 0,2000\n';
function batchModule(){const file=process.env.GEOMETRY_TEST_BATCH_SESSION||path.join(__dirname,'../geometry-web/framing-template-batch-session.js');assert.ok(fs.existsSync(file),'H2_BATCH_SESSION_AVAILABLE');return require(file);}
function nativeRead(){return {ok:true,history_changed:false,schema:'framing-template-batch-read/1',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),maxFaces:13,templates:['flat-ceiling/1','flat-ceiling/2'],boundaries:[1,2,3],resources:Object.fromEntries(['timbers','guides','placements','grids','finishSurfaces','panelFills','derivedPlacements','namedValues'].map((name,i)=>[name,{used:i,limit:name==='timbers'?512:name==='guides'?29:13}]))};}
function faceRead(body){const template=body.template||F.TEMPLATE,version=template.version;return {ok:true,schema:'framing-template-read-result/'+version,revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:body.boundaryId,outer:[[0,0],[3740,0],[3740,2000],[0,2000]],holes:0,placements:[{id:body.boundaryId,frame:{origin:[body.boundaryId*8000,0,2500],u:'+x',v:'+y'}}]},generator:{...template,scope:version===1?'rectangle-common-policy':'rectangle-fixed-jig-no-retreat',defaults:clone(F.DEFAULTS)},sources:{panels:[{...SOURCE.panel,name:'測試板',kind:'panel',width:915,length:1830,thickness:'6',fingerprint:'a'.repeat(64)}],parameters:[{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}]}};}
function candidate(body){return {ok:true,history_changed:false,ownerKey:OWNER,preview:{schema:'framing-template-batch-preview/1',token:41,revision:'7',valid:true,existingMembers:0,addedMembers:body.faces.length,totalMembers:body.faces.length,capacity:512,countsComplete:true,failedFace:null,faces:body.faces.map((face,index)=>({index,boundaryId:face.boundaryId,on:face.on,memberCount:1,cumulativeMembers:index+1,code:'OK',error:'',preview:{schema:'framing-template-preview/1',token:41,valid:true,revision:'7',...(face.template.version===2?{template:clone(face.template),definitionFingerprint:'f'.repeat(64)}:{}),members:[{handle:index+1,kind:'boundary',role:'boundary',rect:[0,0,27,2000],length:2000,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:clone(S.DEFINITION_CHAIN),sources:clone(SOURCE),supportComplete:true,support:[]}}))}};}
async function ready(options={}){
  const B=batchModule(),f=await fixture();f.env.connection.session='h2-batch-session';
  const saver=new S.Session({host:f.w,transport:{},boundaryId:1});saver.restore();
  for(const version of [1,2]){saver.restore();saver.save(F.create('batch-'+version,'矩形 '+version,clone(F.DEFAULTS),{corner:'min-min',lengthAlong:'v'},F.TEMPLATES.find(t=>key(t)==='flat-ceiling/'+version)));}
  const calls=[],state={world:SCENE,commits:0,leases:0};
  const begin=f.w.beginTimberPreview.bind(f.w);f.w.beginTimberPreview=(...args)=>{state.leases++;return begin(...args);};
  const transport={command:async command=>{
    calls.push([command]);
    if(command==='framing-template-batch-read')return options.batchRead?options.batchRead():nativeRead();
    if(options.command){const result=await options.command(command);if(result!==undefined)return result;}
    if(command.startsWith('framing-template-batch-confirm ')){
      state.commits++;state.world+='timber 3\ntimber 4\n';const result={ok:true,history_changed:true};
      const stamp=f.w.beginTimberConfirmation(command.split(' ')[1],command);f.w.observe(command,result);f.w.finishAssemblyConfirmation(stamp);return result;
    }
    return {ok:true,history_changed:false,cancelled:true};
  },post:async(url,body)=>{
    calls.push([url,clone(body)]);
    if(url==='/framing-template/read')return options.faceRead?options.faceRead(body):faceRead(body);
    assert.equal(url,'/framing-template/batch-preview','H2_BATCH_OWNED_PREVIEW_ROUTE');
    return options.preview?options.preview(body):candidate(body);
  }};
  const s=new B.BatchSession({host:f.w,transport});await s.open();
  if(options.select!==false)for(const [id,version]of [[1,1],[2,2]]){await s.addFace(id,'batch-'+version);s.selectSource(id,id,MATERIAL,SOURCE);}
  return {...f,B,s,calls,state,transport};
}
// Stack base (H4): preview first waits for other owners' cleanup, so the POST
// leaves after that await. Late-reply tests wait until the request is sent.
const sent=async h=>{for(let i=0;i<100&&!h.calls.some(([c])=>c==='/framing-template/batch-preview');++i)await new Promise(r=>setImmediate(r));assert.ok(h.calls.some(([c])=>c==='/framing-template/batch-preview'),'H2_BATCH_PREVIEW_SENT');};
const snapshot=h=>({world:h.state.world,history:h.w.history.undo.length,redo:h.w.history.redo.length,revision:h.w.getProjectState().revision,attachment:clone(h.w.readFeatureAttachment(F.KIND))});
test('H2_BH01 complete tuples admit only /1 and /2, never another id with version 1',async()=>{
  const h=await ready({select:false});assert.deepEqual(h.B.ALLOWED,['flat-ceiling/1','flat-ceiling/2']);
  for(const t of F.TEMPLATES)assert.equal(h.B.admitted(t),['flat-ceiling/1','flat-ceiling/2'].includes(key(t)),'H2_BATCH_EXACT_TUPLE '+key(t));
  assert.equal(h.B.admitted({...F.TEMPLATE,policyFingerprint:'0'.repeat(64)}),false,'H2_BATCH_POLICY_PIN');
  assert.equal(h.B.admitted({...F.TEMPLATE,id:'not-flat-ceiling'}),false,'H2_BATCH_ID_PIN');
});
test('H2_BH02 native capacity read retains non-16 limits and writes no history',async()=>{
  const h=await ready({select:false}),before=snapshot(h);await h.s.open();
  assert.equal(h.s.readResult.maxFaces,13,'H2_BATCH_NATIVE_MAX_FACES');assert.equal(h.s.readResult.resources.guides.limit,29,'H2_BATCH_NATIVE_GUIDE_LIMIT');
  assert.deepEqual(snapshot(h),before,'H2_BATCH_READ_ZERO_WRITE');assert.equal(h.state.leases,0);
});
test('H2_BH03 faces, recipes, frame, material and X are all explicit',async()=>{
  const h=await ready({select:false});await assert.rejects(()=>h.s.addFace(99,'batch-1'),/FT_BATCH_FACE_REQUIRED/);await assert.rejects(()=>h.s.addFace(1,'missing'),/FT_BATCH_TEMPLATE/);
  await h.s.addFace(1,'batch-1');await assert.rejects(()=>h.s.addFace(1,'batch-2'),/FT_BATCH_DUPLICATE/);
  assert.throws(()=>h.s.payload(),/FT_SOURCE_REQUIRED/);assert.throws(()=>h.s.selectSource(1,2,MATERIAL,SOURCE),/FT_SOURCE_REQUIRED/);
  assert.throws(()=>h.s.selectSource(1,1,MATERIAL,{panel:SOURCE.panel}),/FT_ENGINEERING_SOURCE_REQUIRED/);
  assert.equal(h.state.leases,0);assert.equal(h.state.commits,0);
});
test('H2_BH04 two complete rows share one seal and preserve per-face input',async()=>{
  const h=await ready(),request=h.s.payload();assert.equal(request.faces.length,2);assert.deepEqual(request.faces.map(f=>key(f.template)),['flat-ceiling/1','flat-ceiling/2']);
  assert.deepEqual(request.faces.map(f=>[f.boundaryId,f.on,f.sources,f.material,f.layout]),[[1,1,SOURCE,MATERIAL,{corner:'min-min',lengthAlong:'v'}],[2,2,SOURCE,MATERIAL,{corner:'min-min',lengthAlong:'v'}]]);
  assert.equal(request.expectedRevision,'7');assert.equal(request.contextKey,'c'.repeat(64));assert.equal(request.definitionFingerprint,'d'.repeat(64));
  assert.ok(request.faces.every(f=>!('expectedRevision'in f)&&!('schema'in f)),'H2_BATCH_SHARED_ENVELOPE_ONLY');
  h.s.rows[1].session.readResult.definitionFingerprint='a'.repeat(64);assert.throws(()=>h.s.payload(),/FT_BATCH_STALE/);
});
test('H2_BH05 whole-candidate preview then exact cancel leaves World/history/attachment unchanged',async()=>{
  const h=await ready(),before=snapshot(h);await h.s.preview();assert.equal(h.state.leases,1);assert.deepEqual(snapshot(h),before);await h.s.cancel();
  assert.deepEqual(snapshot(h),before,'H2_BATCH_CANCEL_ZERO_WRITE');assert.deepEqual(h.calls.filter(([c])=>c.startsWith('framing-template-batch-cancel ')),[['framing-template-batch-cancel 41 '+OWNER]]);assert.equal(h.state.commits,0);
});
test('H2_BH06 confirmation publishes once and creates one existing native history frame',async()=>{
  const h=await ready(),before=snapshot(h);await h.s.preview();await h.s.confirm();
  assert.equal(h.state.commits,1,'H2_BATCH_ONE_PUBLISH');assert.equal(h.w.history.undo.length,before.history+1,'H2_BATCH_ONE_NATIVE_HISTORY');assert.equal(h.w.history.undo.at(-1).kind,'core');assert.deepEqual(h.w.readFeatureAttachment(F.KIND),before.attachment);
  assert.equal(h.calls.filter(([c])=>c.startsWith('framing-template-batch-confirm ')).length,1);await assert.rejects(()=>h.s.confirm(),/FT_BATCH_NOT_CONFIRMABLE/);
});
test('H2_BH07 incomplete row or wrong aggregate cancels the native candidate before exposing confirm',async()=>{
  for(const damage of [p=>p.faces[1].boundaryId=1,p=>p.faces[1].preview.supportComplete=false,p=>p.faces[0].preview.token=42,p=>p.faces[1].cumulativeMembers=1,p=>p.countsComplete=false,p=>p.faces[0]=null,p=>p.faces[0].preview.members=[null]]){
    const h=await ready({preview:body=>{const r=candidate(body);damage(r.preview);return r;}}),before=snapshot(h);
    await assert.rejects(()=>h.s.preview(),/FT_BATCH_PREVIEW_CONTRACT/,'H2_BATCH_HOST_ROW_CONTRACT');assert.deepEqual(snapshot(h),before);assert.equal(h.state.commits,0);assert.equal(h.calls.filter(([c])=>c==='framing-template-batch-cancel 41 '+OWNER).length,1,'H2_BATCH_BAD_CANDIDATE_CANCELLED');
  }
});
test('H2_BH08 late candidate is cancelled against its original session',async()=>{
  let release;const reply=new Promise(resolve=>release=resolve),h=await ready({preview:()=>reply}),before=snapshot(h),pending=h.s.preview();await sent(h);
  const request=h.calls.find(([c])=>c==='/framing-template/batch-preview')[1];h.s.retired=true;release(candidate(request));
  await assert.rejects(()=>pending,/FT_BATCH_STALE/);assert.deepEqual(snapshot(h),before);assert.equal(h.calls.filter(([c])=>c==='framing-template-batch-cancel 41 '+OWNER).length,1);
});
test('H2_BH09 native capacity refusal names exact face/resource/required/limit and preserves host state',async()=>{
  const rejected={ok:false,code:'CAPACITY',error:'guides 17 > 16',preview:{schema:'framing-template-batch-preview/1',valid:false,token:null,countsComplete:true,failedFace:1,existingMembers:0,addedMembers:66,totalMembers:66,capacity:512,faces:[{index:0,boundaryId:1,code:'PLANNED',memberCount:33,cumulativeMembers:33},{index:1,boundaryId:2,code:'CAPACITY',resource:'guides',required:17,limit:16,memberCount:33,cumulativeMembers:66}]}};
  const h=await ready({preview:()=>clone(rejected)}),before=snapshot(h);await assert.rejects(()=>h.s.preview(),/CAPACITY/);assert.deepEqual(h.s.refusal,rejected.preview,'H2_BATCH_NATIVE_REFUSAL_RETAINED');assert.deepEqual(snapshot(h),before);assert.equal(h.state.commits,0);await assert.rejects(()=>h.s.confirm(),/FT_BATCH_NOT_CONFIRMABLE/);
});
test('H2_BH10 lost preview reconciles exactly its receipt and cancels without replay',async()=>{
  const command='framing-template-batch-preview request-one',h=await ready({preview:()=>{throw Object.assign(Error('lost'),{transport:true,command});}}),before=snapshot(h),body=h.s.payload();
  await assert.rejects(()=>h.s.preview(),/lost/);assert.equal(h.s.phase,'unknown');await assert.rejects(()=>h.s.preview(),/FT_BATCH_PENDING/);assert.equal(await h.s.settlePreviewReceipt(command+'-other',candidate(body)),false);
  assert.equal(await h.s.settlePreviewReceipt(command,candidate(body)),true);assert.equal(h.calls.filter(([c])=>c==='/framing-template/batch-preview').length,1,'H2_BATCH_PREVIEW_NO_RESEND');assert.equal(h.calls.filter(([c])=>c==='framing-template-batch-cancel 41 '+OWNER).length,1);assert.deepEqual(snapshot(h),before);
});
test('H2_BH11 lost confirmation retains lease until exact receipt and never resends',async()=>{
  const h=await ready({command:command=>command.startsWith('framing-template-batch-confirm ')?{ok:false,transport:true}:undefined});await h.s.preview();const result=await h.s.confirm();assert.equal(result.transport,true);assert.equal(h.s.phase,'unknown');await assert.rejects(()=>h.s.confirm(),/FT_BATCH_NOT_CONFIRMABLE/);
  const command='framing-template-batch-confirm 41 '+OWNER;assert.equal(h.s.settleRecovered(command+'-foreign',{ok:true}),false);assert.equal(h.s.settleRecovered(command,{ok:true,history_changed:true}),true);assert.equal(h.calls.filter(([c])=>c===command).length,1,'H2_BATCH_CONFIRM_NO_RESEND');assert.equal(h.s.phase,'committed');
});
test('H2_BH12 refused cancellation retains owned token and excludes terminal double publication',async()=>{
  let refuse=true;const h=await ready({command:command=>refuse&&command.startsWith('framing-template-batch-cancel ')?{ok:false,code:'TOKEN',error:'foreign token'}:undefined}),before=snapshot(h);await h.s.preview();await assert.rejects(()=>h.s.cancel(),/TOKEN/);assert.equal(h.s.phase,'confirmable');assert.equal(h.s.candidate.token,41);assert.equal(h.s.ownerKey,OWNER);assert.deepEqual(snapshot(h),before);refuse=false;await h.s.cancel();assert.equal(h.s.pending,false);assert.equal(h.state.commits,0);
});
// Slow replies and automatic cleanup use the same real host as the first cases.
test('H2_BH13 cancellation stays single-flight even when the UI sends a second event',async()=>{
  let release,cancelCalls=0;const reply=new Promise(resolve=>release=resolve);
  const h=await ready({command:command=>{
    if(!command.startsWith('framing-template-batch-cancel '))return;
    cancelCalls++;return cancelCalls===1?reply:{ok:false,code:'TOKEN',error:'already cancelling'};
  }}),before=snapshot(h);await h.s.preview();const pending=h.s.cancel();
  try{
    await assert.rejects(()=>h.s.cancel(),{code:'FT_BATCH_PENDING'},'H2_BATCH_CANCEL_SINGLE_FLIGHT');
    assert.equal(cancelCalls,1,'H2_BATCH_CANCEL_NO_SECOND_REQUEST');
  }finally{release({ok:true,history_changed:false});await pending;}
  assert.equal(h.s.phase,'ready');assert.equal(h.s.pending,false);assert.equal(h.s.candidate,null);assert.equal(h.s.lease,null);
  assert.deepEqual(snapshot(h),before,'H2_BATCH_REENTRANT_CANCEL_ZERO_WRITE');
});

test('H2_BH14 rejected candidate cleanup keeps unknown until its exact cancellation receipt',async()=>{
  const h=await ready({preview:body=>{const r=candidate(body);r.preview.countsComplete=false;return r;},command:command=>command.startsWith('framing-template-batch-cancel ')?{ok:false,transport:true}:undefined}),before=snapshot(h);
  await assert.rejects(()=>h.s.preview(),/FT_BATCH_PREVIEW_CONTRACT/);
  const command='framing-template-batch-cancel 41 '+OWNER;
  assert.equal(h.s.phase,'unknown','H2_BATCH_INVALID_CLEANUP_UNKNOWN_RETAINED');assert.equal(h.s.pendingCommand,command);assert.ok(h.s.lease);
  assert.equal(h.s.settleRecovered(command+'-foreign',{ok:true}),false);assert.equal(h.s.settleRecovered(command,{ok:true,history_changed:false}),true,'H2_BATCH_INVALID_CLEANUP_EXACT_RECEIPT');
  assert.equal(h.s.pending,false);assert.equal(h.calls.filter(([c])=>c===command).length,1);assert.equal(h.calls.filter(([c])=>c==='/framing-template/batch-preview').length,1);assert.deepEqual(snapshot(h),before);
});

test('H2_BH15 late candidate cleanup keeps unknown until its exact cancellation receipt',async()=>{
  let release;const reply=new Promise(resolve=>release=resolve),h=await ready({preview:()=>reply,command:command=>command.startsWith('framing-template-batch-cancel ')?{ok:false,transport:true}:undefined}),before=snapshot(h),body=h.s.payload(),pending=h.s.preview();await sent(h);h.s.retired=true;release(candidate(body));
  await assert.rejects(()=>pending,/FT_BATCH_STALE/);const command='framing-template-batch-cancel 41 '+OWNER;
  assert.equal(h.s.phase,'unknown','H2_BATCH_LATE_CLEANUP_UNKNOWN_RETAINED');assert.ok(h.s.lease);assert.equal(h.s.pendingCommand,command);
  assert.equal(h.s.settleRecovered(command,{ok:true,history_changed:false}),true);assert.equal(h.s.pending,false);assert.equal(h.calls.filter(([c])=>c===command).length,1);assert.deepEqual(snapshot(h),before);
});

test('H2_BH16 cancellation refusal never promotes an incomplete preview to confirmable',async()=>{
  let refuse=true;const h=await ready({preview:body=>{const r=candidate(body);r.preview.countsComplete=false;return r;},command:command=>refuse&&command.startsWith('framing-template-batch-cancel ')?{ok:false,code:'TOKEN',error:'cannot cancel'}:undefined}),before=snapshot(h);
  await assert.rejects(()=>h.s.preview(),/TOKEN/);assert.notEqual(h.s.phase,'confirmable','H2_BATCH_UNTRUSTED_CANDIDATE_STAYS_NONCONFIRMABLE');
  await assert.rejects(()=>h.s.confirm(),{code:'FT_BATCH_NOT_CONFIRMABLE'});assert.equal(h.s.candidate.token,41);assert.equal(h.s.ownerKey,OWNER);assert.ok(h.s.lease);assert.equal(h.calls.filter(([c])=>c.startsWith('framing-template-batch-confirm ')).length,0);
  refuse=false;await h.s.cancel();assert.equal(h.s.pending,false);assert.deepEqual(snapshot(h),before);
});

function workspaceAction(v){
  // Unit-only seam: expose the actual closure action without replacing its
  // body. The real Chromium route and visible controls are tested by P2058.
  const vm=require('node:vm'),file=process.env.GEOMETRY_TEST_BATCH_WORKSPACE||path.join(__dirname,'../geometry-web/framing-template-batch-workspace.js');
  assert.ok(fs.existsSync(file),'H2_BATCH_WORKSPACE_AVAILABLE');
  const source=fs.readFileSync(file,'utf8'),anchor='return {open,close,render,invalidate,';
  assert.equal(source.split(anchor).length-1,1,'H2_BATCH_WORKSPACE_UNIT_SEAM_UNIQUE');
  const env={window:{addEventListener(){}},document:{querySelector:()=>null},ReferenceWorkspace:{present(){}}};
  vm.runInNewContext(source.replace(anchor,'return {__setTestActive:v=>active=v,__testAction:act,open,close,render,invalidate,'),env,{filename:file});
  const w=env.window.FramingBatchWorkspace;w.__setTestActive(v);return Object.assign(action=>w.__testAction(v,action),{settle:(command,result)=>w.settleRecovered(command,result)});
}

test('H2_BH17 workspace keeps explicit sources until cancellation is known successful',async()=>{
  let unknown=true;const h=await ready({command:c=>c.startsWith('framing-template-batch-cancel ')&&unknown?{ok:false,transport:true}:undefined}),before=snapshot(h);await h.s.preview();
  const fields={on:'1',panel:'["h2-batch-board",1]',threshold:'90:1',materials:true};
  const v={bid:1,session:h.s,sources:new Map([[1,clone(fields)],[2,{...fields,on:'2'}]])},act=workspaceAction(v),sources=clone([...v.sources]),selected=clone(h.s.rows.map(r=>r.session.selectedSource));
  await act('cancel');assert.equal(h.s.phase,'unknown');
  assert.deepEqual([...v.sources],sources,'H2_BATCH_UNKNOWN_CANCEL_KEEPS_UI_SOURCES');
  assert.deepEqual(h.s.rows.map(r=>r.session.selectedSource),selected,'H2_BATCH_UNKNOWN_CANCEL_KEEPS_SELECTED_SOURCE');
  const command='framing-template-batch-cancel 41 '+OWNER;assert.equal(await act.settle(command,{ok:false,code:'TOKEN',error:'original cancel refused'}),true);
  assert.equal(h.s.phase,'confirmable');assert.deepEqual([...v.sources],sources);assert.deepEqual(snapshot(h),before);
  unknown=false;await act('cancel');assert.equal(h.s.phase,'ready');
  assert.deepEqual(JSON.parse(JSON.stringify([...v.sources.values()])),[{on:'',panel:'',threshold:'',materials:false},{on:'',panel:'',threshold:'',materials:false}]);
  assert.ok(h.s.rows.every(r=>r.session.selectedSource===null));assert.deepEqual(snapshot(h),before);
});

test('H2_BH18 a recovered preview token stays cancel-only after the cancellation receipt refuses',async()=>{
  const previewCommand='framing-template-batch-preview lost-preview';let unknown=true;
  const h=await ready({preview:()=>{throw Object.assign(Error('lost preview'),{transport:true,command:previewCommand});},command:c=>c.startsWith('framing-template-batch-cancel ')&&unknown?{ok:false,transport:true}:undefined}),before=snapshot(h),body=h.s.payload();
  await assert.rejects(()=>h.s.preview(),/lost preview/);
  assert.equal(await h.s.settlePreviewReceipt(previewCommand,candidate(body)),true);assert.equal(h.s.phase,'unknown');
  const cancelCommand='framing-template-batch-cancel 41 '+OWNER;
  assert.equal(h.s.settleRecovered(cancelCommand,{ok:false,code:'TOKEN',error:'original cancel refused'}),true);
  assert.equal(h.s.phase,'cancel-required','H2_BATCH_RECEIPT_NEVER_PROMOTES_UNACCEPTED_CANDIDATE');
  await assert.rejects(()=>h.s.confirm(),{code:'FT_BATCH_NOT_CONFIRMABLE'});
  assert.equal(h.calls.filter(([c])=>c.startsWith('framing-template-batch-confirm ')).length,0);
  unknown=false;await h.s.cancel();assert.equal(h.s.pending,false);assert.deepEqual(snapshot(h),before);
});

test('H2_BH19 workspace clears sources when the original cancellation receipt proves success',async()=>{
  const h=await ready({command:c=>c.startsWith('framing-template-batch-cancel ')?{ok:false,transport:true}:undefined}),before=snapshot(h);await h.s.preview();
  const fields={on:'1',panel:'["h2-batch-board",1]',threshold:'90:1',materials:true};
  const v={bid:1,session:h.s,sources:new Map([[1,clone(fields)],[2,{...fields,on:'2'}]])},act=workspaceAction(v);
  await act('cancel');assert.equal(h.s.phase,'unknown');
  const command='framing-template-batch-cancel 41 '+OWNER;
  assert.equal(await act.settle(command+'-foreign',{ok:true,history_changed:false}),false);
  assert.equal(await act.settle(command,{ok:true,history_changed:false}),true);
  assert.equal(h.s.phase,'ready');assert.equal(h.s.pending,false);
  assert.deepEqual(JSON.parse(JSON.stringify([...v.sources.values()])),[{on:'',panel:'',threshold:'',materials:false},{on:'',panel:'',threshold:'',materials:false}],'H2_BATCH_PROVEN_CANCEL_CLEARS_UI_SOURCES');
  assert.ok(h.s.rows.every(r=>r.session.selectedSource===null),'H2_BATCH_PROVEN_CANCEL_CLEARS_SELECTED_SOURCE');
  assert.equal(h.calls.filter(([c])=>c===command).length,1);assert.deepEqual(snapshot(h),before);
});

// Extend existing H2_BH07 damage table (do not replace or relax its assertions):
// p=>p.faces[0]=null
// This must still yield FT_BATCH_PREVIEW_CONTRACT and exactly one owned cancel.


// P488-2 (ported from #567 without the H2-05 generator): a confirmed batch is one
// native history entry; undoing it must restore every feature attachment in its
// original snapshot slot, including an R13 record that precedes the recipes.
test('H2_BH20 undo after a batch confirm keeps every attachment in its original slot',()=>{
  const P=require('../geometry-web/project-store.js'),{make,R}=require('./fixtures/r13_rc_n1.cjs');
  let data=make('rc-column',{x:1200,y:600,width:450,depth:450,bottom:0,top:3000,height:3000});
  data=R.edit(data,{type:'edit',id:'rd-1',fields:{width:{raw:data.records[0].fields.width.raw,unit:data.records[0].fields.width.unit,basis:{kind:'distance',note:'P488-2 原始量測備註'}}}});
  data=R.edit(data,{type:'confirm',id:'rd-1',field:'width'});
  const recipes=F.upsert(null,F.create('p488-batch','既有明示配方',clone(F.DEFAULTS),{corner:'min-min',lengthAlong:'u'},F.TEMPLATES.find(t=>key(t)==='flat-ceiling/2')));
  const records=[P.Features.record(R.KIND,data),P.Features.record(F.KIND,recipes)];
  P.Features.validate({schema:P.Features.SCHEMA,records},true);
  for(const command of ['framing-template-batch-confirm 17 '+OWNER,'framing-template-confirm 17 '+OWNER]){
    const history=new P.ContextHistory(()=>({id:'p488-batch-context',sources:new Map(),groups:new Map(),models:[],featureAttachments:structuredClone(records)}));
    const before=structuredClone(history.frame.context.featureAttachments);
    history.observe(command,{ok:true,history_changed:true,transaction_id:17});
    assert.equal(history.undo.length,1,'P488_2_ONE_COMPLETED_HISTORY_ENTRY '+command);
    assert.deepEqual(history.frame.context.featureAttachments,before,'P488_2_CONFIRM_FULL_ATTACHMENTS '+command);
    history.observe('line undo',{ok:true});
    const after=history.frame.context.featureAttachments;
    assert.deepEqual(after.map(r=>r.kind),before.map(r=>r.kind),'P488_2_KIND_AT_SLOT '+command);
    assert.deepEqual(after,before,'P488_2_UNDO_FULL_ATTACHMENTS_IN_ORIGINAL_ORDER '+command);
  }
});
