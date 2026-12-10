'use strict';
// Live native bridge plus the production Session/ReferenceWorkspace. The VM
// fixture replaces DOM/PDF presentation only; it is not Chromium evidence.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const vm=require('node:vm');
const {spawn,execFileSync}=require('node:child_process');
const {createHash,randomBytes}=require('node:crypto');
const ROOT=process.env.Z3_TEST_ROOT||path.resolve(__dirname,'..');
const EXE=process.env.GEOMETRY_TEST_BRIDGE;
const {fixture}=require(path.join(ROOT,'tests/fixtures/reference_workspace_vm.cjs'));
const P=require(path.join(ROOT,'geometry-web/project-store.js'));
const S=require(process.env.GEOMETRY_TEST_FRAMING_SESSION||path.join(ROOT,'geometry-web/framing-template-session.js')), {Session}=S;
const F=P.Features.Framing;
const sha=b=>createHash('sha256').update(b).digest('hex');
function sealedReceipt(command){
  // Execute the existing test loader of the actual serve.py functions. The
  // bridge callback is an assertion trap: this early lookup must seal the id
  // and the late confirm must not dispatch to the already-live native process.
  const code=`import hashlib,importlib.util,json,pathlib,sys,threading,uuid
from types import SimpleNamespace
root=pathlib.Path(sys.argv[1])
spec=importlib.util.spec_from_file_location('z3_receipt_source',root/'tests/test_recorded_api_receipts.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
api=module.load_receipt_functions()
native=SimpleNamespace(session=uuid.uuid4().hex,api_receipts={},api_sealed=set(),receipt_lock=threading.Lock())
called=[]
def no_dispatch(command):
 called.append(command)
 raise AssertionError('Z3_SEALED_RECEIPT_MUST_NOT_DISPATCH')
api.update(current_native_context=lambda:native,ask_bridge=no_dispatch)
request_id=str(uuid.uuid4())
lookup=api['recorded_api']({'session':native.session,'receipt':request_id})
late=api['recorded_api']({'session':native.session,'requestId':request_id,'cmd':sys.argv[2]})
assert not called
print(json.dumps({'lookupRaw':lookup.decode(),'lateRaw':late.decode(),'bridgeCalls':called,'sourceSha256':hashlib.sha256((root/'geometry-web/serve.py').read_bytes()).hexdigest()},ensure_ascii=False))
`;
  return JSON.parse(execFileSync(process.env.PYTHON||(process.platform==='win32'?'python':'python3'),['-B','-c',code,ROOT,command],{encoding:'utf8',timeout:10000,maxBuffer:1048576}));
}

class Bridge {
  constructor(){
    assert.ok(EXE&&fs.existsSync(EXE),'Z3_NATIVE_BINARY_REQUIRED');
    this.dir=fs.mkdtempSync(path.join(os.tmpdir(),'z3-native-case-'));
    this.proc=spawn(EXE,[],{cwd:ROOT,stdio:['pipe','pipe','pipe']});
    this.rows=[];this.queue=[];this.buffer='';this.stderr='';this.closed=false;
    this.proc.stderr.setEncoding('utf8');this.proc.stderr.on('data',s=>this.stderr+=s);
    this.proc.stdout.setEncoding('utf8');this.proc.stdout.on('data',s=>{
      this.buffer+=s;for(;;){const n=this.buffer.indexOf('\n');if(n<0)break;const line=this.buffer.slice(0,n+1);this.buffer=this.buffer.slice(n+1);const item=this.queue.shift();
        if(!item)throw Error('Z3_UNSOLICITED_NATIVE_REPLY');clearTimeout(item.timer);
        this.rows.push({command:item.command,raw:line});try{item.resolve(JSON.parse(line));}catch(e){item.reject(e);}
      }
    });
    this.proc.on('error',e=>{for(const item of this.queue.splice(0)){clearTimeout(item.timer);item.reject(e);}});
    this.proc.on('close',(code,signal)=>{this.closed=true;this.exitCode=code;this.exitSignal=signal;for(const item of this.queue.splice(0)){clearTimeout(item.timer);item.reject(Error(`Z3_NATIVE_EXIT code=${code} signal=${signal} ${this.stderr}`));}});
  }
  ask(command){
    assert.equal(this.queue.length,0,'Z3_SERIAL_NATIVE_REQUESTS');
    return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.proc.kill('SIGKILL');reject(Error('Z3_NATIVE_TIMEOUT '+command));},30000);this.queue.push({command,resolve,reject,timer});this.proc.stdin.write(command+'\n');});
  }
  async ok(command){const r=await this.ask(command);assert.equal(r.ok,true,'Z3_NATIVE_ENTRY '+command+' '+JSON.stringify(r));return r;}
  async packet(command,value){const filename=path.join(this.dir,'request.json');fs.writeFileSync(filename,JSON.stringify(value));return this.ask(command+' '+filename);}
  async observation(){const r={};for(const c of ['dump','identity-read','newid','engineering-read']){await this.ok(c);r[c]=this.rows.at(-1).raw;}return r;}
  async history(){
    const original=(await this.ok('dump')).text,redo=[],undo=[];
    for(let i=0;i<34;i++){const r=await this.ask('line redo');if(!r.ok)break;redo.push((await this.ok('dump')).text);assert.ok(i<32,'Z3_REDO_BOUND');}
    for(let i=0;i<34;i++){const r=await this.ask('line undo');if(!r.ok)break;undo.push((await this.ok('dump')).text);assert.ok(i<32,'Z3_UNDO_BOUND');}
    for(let i=0;i<undo.length-redo.length;i++)await this.ok('line redo');
    assert.equal((await this.ok('dump')).text,original,'Z3_HISTORY_CURSOR_RESTORED');
    return {redo,undo};
  }
  async stop(label,extra={}){
    if(!this.closed){await new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.proc.kill('SIGKILL');reject(Error('Z3_NATIVE_CLEANUP_TIMEOUT'));},3000);this.proc.once('close',()=>{clearTimeout(timer);resolve();});this.proc.stdin.end();});}
    const dir=process.env.GEOMETRY_Z3_RECEIPTS;if(dir){fs.mkdirSync(dir,{recursive:true});fs.writeFileSync(path.join(dir,label+'.json'),JSON.stringify({schema:'z3-live-bridge/1',binary:EXE,binarySha256:sha(fs.readFileSync(EXE)),rows:this.rows,stderr:this.stderr,...extra},null,2));}
    fs.rmSync(this.dir,{recursive:true,force:true});
    assert.equal(this.exitCode,0,'Z3_NATIVE_NORMAL_EXIT '+this.exitSignal);
  }
}
function hostBytes(w){
  // Snapshot all serializable attachment/history values, retaining Map/Set
  // entries and binary source bytes. Shared PDF runtime functions are excluded
  // by the product snapshot contract and checked through source identities.
  const replacer=(_k,v)=>v instanceof Map?{map:[...v]}:v instanceof Set?{set:[...v]}:v instanceof Uint8Array?{bytes:[...v]}:typeof v==='function'?'[runtime function]':v;
  return JSON.stringify({project:w.getProjectState(),frame:w.history.snapshot(),undo:w.history.undo,redo:w.history.redo,group:w.history.group,blockCoreRedo:w.history.blockCoreRedo},replacer);
}
async function seed(b){
  await b.ok('reset');await b.ok('identity-epoch '+randomBytes(16).toString('hex'));
  await b.ok('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000');
  const revision=(await b.ok('engineering-read')).revision;
  const r=await b.packet('engineering-preview',{schema:'engineering-transaction/1',expectedRevision:revision,operations:[
    {op:'publish-material',value:{id:'z3-board',version:1,kind:'panel',name:'Z3試驗板材',width:915,length:1830,thickness:'6'}},
    {op:'put-parameter',value:{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
  ]});assert.ok(r.ok&&r.preview.valid,'Z3_SEED_VALID');await b.ok('engineering-confirm '+r.preview.token);
  await b.ok('line identity-ledger activate');await b.ok('line canvas-pos boundary 1 10 20');await b.ok('line undo');
}
async function ready(b,mode,hostOptions={}){
  await seed(b);const f=await fixture(hostOptions);f.env.connection.session='z3-native-service';
  const trace={mode,confirmSent:0,cancelSent:0,preflightRejected:false};let recoveryStamp=null;
  const transport={post:(url,body)=>b.packet(url.endsWith('/read')?'framing-template-read':'framing-template-preview',body),command:async command=>{
    if(command.startsWith('framing-template-cancel ')){
      trace.cancelSent++;const result=await b.ask(command);
      if(mode==='lost-cancel-reply'){trace.recovered={command,result};return {ok:false,transport:true,sent:true,error:'Injected lost cancellation response'};}
      return result;
    }
    assert.ok(command.startsWith('framing-template-confirm '));
    if(mode==='preflight'){
      f.env.oc.busy=true;let error;try{f.w.beginTimberConfirmation(command.split(' ')[1],command);}catch(e){error=e;}finally{f.env.oc.busy=false;}
      assert.ok(error,'Z3_REAL_HOST_PREFLIGHT_REJECTED');trace.preflightRejected=true;return {ok:false,error:error.message};
    }
    if(mode==='native-stale'){
      await b.ok('line boundary 2 outline 0,0 10,0 10,10 0,10');
      trace.beforeRejectedConfirm=await b.observation();
    }
    const stamp=f.w.beginTimberConfirmation(command.split(' ')[1],command);
    if(mode==='receipt-sealed'){
      trace.receipt=sealedReceipt(command);const result=JSON.parse(trace.receipt.lateRaw);f.w.observe(command,result);f.w.finishAssemblyConfirmation(stamp);return result;
    }
    trace.confirmSent++;const result=await b.ask(command);
    if(mode==='lost-reply'){trace.recovered={command,result};recoveryStamp=stamp;return {ok:false,transport:true,sent:true,error:'Injected lost response after actual native commit'};}
    f.w.observe(command,result);f.w.finishAssemblyConfirmation(stamp);
    return result;
  }};
  const s=new Session({host:f.w,transport,boundaryId:1});await s.open();s.save(F.create('z3-recipe','Z3候選取消'));
  s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
  const recover=()=>{assert.ok(recoveryStamp,'Z3_EXACT_RECEIPT_PENDING');f.w.observe(trace.recovered.command,trace.recovered.result);f.w.finishAssemblyConfirmation(recoveryStamp);recoveryStamp=null;};
  return {...f,s,trace,transport,recover};
}

test('H4 true bridge page replacement recovers orphan while a live editor blocks readonly recovery',{timeout:180000},async()=>{
  const b=new Bridge(),extra={};let held=false,epoch=0;
  const navigator={locks:{request(name,options,callback){
    assert.equal(options.ifAvailable,true);const mine=epoch;
    if(held)return Promise.resolve(callback(null));
    held=true;return Promise.resolve(callback({name})).finally(()=>{if(mine===epoch)held=false;});
  }}};
  try{
    const f=await ready(b,'h4-reload',{navigator,api:command=>b.ask(command)});
    await f.w.restoreSession();await f.w.recoverExclusivePreview();
    const before=await b.observation();await f.s.preview();
    const token=f.s.candidate.token,owner=f.s.ownerKey;
    const blocked=await b.packet('engineering-preview',{schema:'engineering-transaction/1',expectedRevision:(await b.ok('engineering-read')).revision,
      operations:[{op:'put-parameter',value:{id:91,name:'peer',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]});
    assert.equal(blocked.code,'PENDING','H4_NATIVE_ORPHAN_BLOCKS_PREVIEW');
    const readonly=await fixture({navigator,session:'z3-native-service',api:command=>b.ask(command)});
    await readonly.w.restoreSession();const at=b.rows.length;
    assert.equal((await readonly.w.recoverExclusivePreview()).skipped,true);
    assert.equal(b.rows.length,at,'H4_READONLY_ZERO_NATIVE_RECOVERY');extra.readonlyNativeRequests=b.rows.length-at;
    // Model document destruction: release its Web Lock without sending cancel
    // or transferring the old Session token to the replacement document.
    held=false;++epoch;
    const next=await fixture({navigator,session:'z3-native-service',api:command=>b.ask(command)});
    await next.w.restoreSession();const result=await next.w.recoverExclusivePreview();
    assert.equal(result.recovered,true,'H4_REPLACEMENT_PAGE_RECOVERED');
    assert.equal(result.pendingOwner,'framing-template');assert.equal(result.history_changed,false);
    const stale=await b.ask('framing-template-cancel '+token+' '+owner);
    assert.notEqual(stale.cancelled,true,'H4_OLD_DOCUMENT_TOKEN_RETIRED');
    assert.deepEqual(await b.observation(),before,'H4_RELOAD_NATIVE_WORLD_ID_ZERO_WRITE');extra.recovery=result;
    const payload=f.s.payload(),fresh=await b.packet('framing-template-preview',payload);
    assert.equal(fresh.ok,true,'H4_NEXT_NATIVE_PREVIEW_REACHABLE');
    assert.equal((await b.ask('framing-template-cancel '+fresh.preview.token+' '+fresh.ownerKey)).cancelled,true);
    assert.deepEqual(await b.observation(),before,'H4_NEXT_CANCEL_ZERO_WRITE');
  }finally{await b.stop('H4-real-bridge-reload',extra);}
});

for(const mode of ['preflight','receipt-sealed'])test('Z3 native-backed '+mode+' rejection retains exact cleanup owner', {timeout:180000},async()=>{
  const b=new Bridge(),extra={};let s;try{
    const f=await ready(b,mode);s=f.s;const historyBefore=await b.history();
    // history traversal is a deliberate source revision change, so read again.
    await s.open();s.select('z3-recipe');s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    const before=await b.observation(),hostBefore=hostBytes(f.w);await s.preview();const token=s.candidate.token,owner=s.ownerKey;
    assert.deepEqual(await b.observation(),before,'Z3_REAL_PREVIEW_ZERO_WRITE');
    const result=await s.confirm();assert.equal(result.ok,false,'Z3_EXPECTED_REJECTION');
    assert.equal(f.trace.confirmSent,0,'Z3_PREFLIGHT_NEVER_SENT');
    if(mode==='receipt-sealed'){assert.equal(result.error,'操作未送達，場景未變更；請重新操作。','Z3_REAL_RECEIPT_SEAL_RESPONSE');assert.deepEqual(f.trace.receipt.bridgeCalls,[]);}
    const kept=!!s.candidate&&s.candidate.token===token&&s.ownerKey===owner&&!!s.lease;
    let hostBlocked=false;try{f.w.assertEditable();}catch(_){hostBlocked=true;}
    const retry=await b.packet('framing-template-preview',s.payload());assert.equal(retry.code,'PENDING','Z3_NATIVE_CANDIDATE_STILL_LIVE');
    assert.deepEqual(await b.observation(),before,'Z3_REJECT_ZERO_WRITE');assert.equal(hostBytes(f.w),hostBefore,'Z3_HOST_REJECT_ZERO_WRITE');
    // Exercise the public Session cancel, then independently rescue only if
    // baseline lost its handle, so every red run also proves native cleanup.
    await s.cancel();const cancelledViaSession=f.trace.cancelSent>0;
    if(!cancelledViaSession)await b.ok('framing-template-cancel '+token+' '+owner);
    assert.deepEqual(await b.observation(),before,'Z3_CANCEL_ZERO_WRITE');assert.deepEqual(await b.history(),historyBefore,'Z3_UNDO_REDO_CONTENT_EXACT');
    f.w.assertEditable();
    Object.assign(extra,{trace:f.trace,kept,hostBlocked,cancelledViaSession,before,hostBeforeSha256:sha(hostBefore),historyBefore,terminal:s.phase});
    console.log('Z3_LIVE_RESULT '+JSON.stringify({mode,kept,hostBlocked,cancelledViaSession,nativeCandidateWasLive:true,zeroWrite:true,historyExact:true,trace:f.trace}));
    assert.ok(kept&&hostBlocked&&cancelledViaSession,mode==='preflight'?'Z3_PREFLIGHT_RETAINS_CANCEL_OWNER':'Z3_SEALED_RECEIPT_RETAINS_CANCEL_OWNER');
  }finally{await b.stop(mode,extra);}
});

test('Z3 actual native stale rejection consumes candidate and releases lease',{timeout:180000},async()=>{
  const b=new Bridge(),extra={};try{
    const f=await ready(b,'native-stale'),s=f.s;await s.preview();const token=s.candidate.token,owner=s.ownerKey,hostBefore=hostBytes(f.w);
    const result=await s.confirm();assert.equal(result.ok,false);assert.equal(result.code,'STALE','Z3_ACTUAL_NATIVE_STALE');
    assert.deepEqual(await b.observation(),f.trace.beforeRejectedConfirm,'Z3_STALE_REJECT_ZERO_WRITE');
    assert.equal(hostBytes(f.w),hostBefore,'Z3_STALE_HOST_ZERO_WRITE');
    const prior=await b.ask('framing-template-cancel '+token+' '+owner);assert.equal(prior.ok,false);assert.equal(prior.code,'TOKEN','Z3_NATIVE_STALE_ALREADY_CONSUMED');
    assert.equal(s.pending,false,'Z3_CONSUMED_REJECTION_RELEASES_LEASE');f.w.assertEditable();
    await s.open();s.select('z3-recipe');s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    await s.preview();await s.cancel();f.w.assertEditable();Object.assign(extra,{trace:f.trace,token,result,prior});
    console.log('Z3_LIVE_RESULT '+JSON.stringify({mode:'native-stale',nativeCandidateConsumed:true,hostReleased:true,newPreviewAndCancel:true}));
  }finally{await b.stop('native-stale',extra);}
});

test('Z3 native committed lost reply settles once with one complete history frame',{timeout:180000},async()=>{
  const b=new Bridge(),extra={};try{
    const f=await ready(b,'lost-reply'),s=f.s;const before=(await b.ok('dump')).text,hostFrames=f.w.history.undo.length;
    await s.preview();const token=s.candidate.token;const unknown=await s.confirm();assert.equal(unknown.transport,true);assert.equal(s.phase,'unknown');
    const after=(await b.ok('dump')).text;assert.notEqual(after,before,'Z3_REAL_NATIVE_COMMIT');
    assert.equal(f.w.history.undo.length,hostFrames,'Z3_UNRECOVERED_HOST_HISTORY_UNCHANGED');assert.throws(()=>f.w.assertEditable(),undefined,'Z3_UNKNOWN_CONFIRM_BLOCKS_HOST');
    await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/,'Z3_UNKNOWN_CONFIRM_NO_RESEND');
    assert.equal(s.settleRecovered('framing-template-confirm 999 '+'f'.repeat(64),f.trace.recovered.result),false,'Z3_WRONG_RECEIPT_IGNORED');
    f.recover();assert.equal(s.settleRecovered(f.trace.recovered.command,f.trace.recovered.result),true);assert.equal(s.phase,'committed');
    assert.equal(s.settleRecovered(f.trace.recovered.command,f.trace.recovered.result),false,'Z3_RECEIPT_CONSUMED_ONCE');
    assert.equal(f.trace.confirmSent,1,'Z3_EXACTLY_ONE_NATIVE_CONFIRM');assert.equal(f.w.history.undo.length,hostFrames+1,'Z3_EXACTLY_ONE_HOST_HISTORY');
    await b.ok('line undo');assert.equal((await b.ok('dump')).text,before,'Z3_COMPLETE_NATIVE_UNDO');await b.ok('line redo');assert.equal((await b.ok('dump')).text,after,'Z3_COMPLETE_NATIVE_REDO');
    Object.assign(extra,{trace:f.trace,token,before,after,hostFrames});console.log('Z3_LIVE_RESULT '+JSON.stringify({mode:'lost-reply',confirmSent:1,hostHistoryDelta:1,nativeUndoRedoExact:true}));
  }finally{await b.stop('lost-reply',extra);}
});

test('Z3 actual workspace retirement cancels its real native candidate',{timeout:180000},async()=>{
  const b=new Bridge(),extra={};try{
    await seed(b);const historyBefore=await b.history(),f=await fixture();f.env.connection.session='z3-retirement-service';let captured;
    class CapturedSession extends Session{constructor(options){super(options);captured=this;}}
    const commands=[];
    Object.assign(f.env,{ReferenceWorkspace:f.w,acknowledgedApiResults:new Set(),pendingApiResults:new Map(),
      apiRequest:async command=>{commands.push(command);return b.ask(command);},
      connectionFailed:message=>{throw Error('Z3_RETIRE_UNEXPECTED_TRANSPORT_FAILURE '+message);},
      readApiReceipt:async()=>{throw Error('Z3_RETIRE_HAS_NO_UNKNOWN_RECEIPT');},
      fetch:async(url,request)=>{assert.ok(['/framing-template/read','/framing-template/preview'].includes(url));const result=await b.packet(url.endsWith('/read')?'framing-template-read':'framing-template-preview',JSON.parse(request.body));return {ok:true,headers:{get:key=>key==='X-Geometry-Session'?f.env.connection.session:null},json:async()=>result};}
    });
    f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={...S,Session:CapturedSession};
    // Rendering is deliberately absent; the shipped workspace ownership and
    // retirement code still executes. This is not a DOM/Chromium assertion.
    f.env.document.querySelector=()=>null;
    const filename=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
    vm.runInNewContext(fs.readFileSync(filename,'utf8'),f.env,{filename});const workspace=f.env.window.FramingWorkspace;
    assert.equal(await workspace.open(1,null,'framing'),true,'Z3_REAL_WORKSPACE_OPEN');const s=captured;
    s.save(F.create('z3-retired','Z3退役候選'));s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    const before=await b.observation(),hostBefore=hostBytes(f.w),payload=s.payload();await s.preview();const token=s.candidate.token,owner=s.ownerKey;
    assert.deepEqual(await b.observation(),before,'Z3_RETIRE_PREVIEW_ZERO_WRITE');await workspace.retireContext();
    const observed={workspacePending:workspace.pending,workspaceOpen:workspace.isOpen,sessionPending:s.pending,commands:[...commands]};
    let hostIdle=true;try{f.w.assertEditable();}catch(_){hostIdle=false;}observed.hostIdle=hostIdle;
    const next=await b.packet('framing-template-preview',payload);observed.nextNativePreview=next.ok?'accepted':next.code;
    if(next.ok)await b.ok('framing-template-cancel '+next.preview.token+' '+next.ownerKey);
    else{assert.equal(next.code,'PENDING','Z3_RETIRE_BASELINE_NATIVE_PENDING');await b.ok('framing-template-cancel '+token+' '+owner);}
    assert.deepEqual(await b.observation(),before,'Z3_RETIRE_CANCEL_ZERO_WRITE');assert.equal(hostBytes(f.w),hostBefore,'Z3_RETIRE_HOST_ZERO_WRITE');assert.deepEqual(await b.history(),historyBefore,'Z3_RETIRE_HISTORY_EXACT');
    Object.assign(extra,{observed,token,owner,before,historyBefore});console.log('Z3_LIVE_RESULT '+JSON.stringify({mode:'retirement',...observed,zeroWrite:true,historyExact:true}));
    assert.ok(!observed.workspacePending&&!observed.workspaceOpen&&!observed.sessionPending&&observed.hostIdle&&observed.nextNativePreview==='accepted'&&commands.length===1&&commands[0]===`framing-template-cancel ${token} ${owner}`,'Z3_RETIRE_REACHABLE_EXACT_CANCELLATION');
  }finally{await b.stop('retirement',extra);}
});

test('Z3 a TOKEN for a different owner does not consume the real candidate',{timeout:180000},async()=>{
  const b=new Bridge();try{
    const f=await ready(b,'wrong-owner'),s=f.s,historyBefore=await b.history();
    await s.open();s.select('z3-recipe');s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    const before=await b.observation(),hostBefore=hostBytes(f.w);
    await s.preview();const token=s.candidate.token,owner=s.ownerKey,wrongOwner='0'.repeat(64);
    assert.notEqual(s.ownerKey,wrongOwner,'Z3_DIFFERENT_OWNER_CONTROL');
    const rejection=await b.ask(`framing-template-confirm ${s.candidate.token} ${wrongOwner}`);
    assert.equal(rejection.ok,false);assert.equal(rejection.code,'TOKEN','Z3_NATIVE_TOKEN_REFUSAL');
    assert.equal((await b.packet('framing-template-preview',s.payload())).code,'PENDING','Z3_NATIVE_CANDIDATE_STILL_LIVE');
    assert.throws(()=>f.w.assertEditable(),/候選|確認/,'Z3_WRONG_OWNER_HOST_STILL_BLOCKED');
    const kept=!!s.candidate&&s.candidate.token===token&&s.ownerKey===owner&&!!s.lease;
    let hostBlocked=false;try{f.w.assertEditable();}catch(_){hostBlocked=true;}
    assert.equal((await s.cancel()).cancelled,true,'Z3_EXACT_OWNER_CANCELS_AFTER_FOREIGN_TOKEN');
    const cancelledViaSession=f.trace.cancelSent===1;
    assert.ok(kept&&hostBlocked&&cancelledViaSession,'Z3_NATIVE_REJECT_RETAINS_CANCEL_OWNER');
    f.w.assertEditable();assert.deepEqual(await b.observation(),before,'Z3_WRONG_OWNER_ZERO_WRITE');
    assert.equal(hostBytes(f.w),hostBefore,'Z3_WRONG_OWNER_HOST_ZERO_WRITE');
    assert.deepEqual(await b.history(),historyBefore,'Z3_UNDO_REDO_CONTENT_EXACT');
  }finally{await b.stop('wrong-owner');}
});

async function missingExactOwnerWithEngineering(b,s){
  const {revision}=await b.ok('engineering-read'),before=await b.observation();
  const payload={schema:'engineering-transaction/1',expectedRevision:revision,operations:[
    {op:'put-parameter',value:{id:91,name:'另一工程預覽',fields:[{id:1,name:'X',type:'dimension',input:'9'}]}}
  ]};
  // Y3 must still reject the original overwrite path. Create absence through
  // a real, exact out-of-band cancellation in this same native process/epoch.
  const peer=await b.packet('engineering-preview',payload);
  assert.deepEqual([peer.ok,peer.code,peer.pendingOwner],[false,'PENDING','framing-template'],'Y3_PR498_PEER_CANNOT_REPLACE_OWNER');
  const removed=await b.ok(`framing-template-cancel ${s.candidate.token} ${s.ownerKey}`);
  assert.equal(removed.cancelled,true,'Y3_PR498_EXACT_OUT_OF_BAND_CANCEL');
  // A later ordinary candidate is now legal. Old R03 cleanup must leave it
  // available for its own exact cancellation; TOKEN proves only R03 absence.
  const r=await b.packet('engineering-preview',payload);
  assert.ok(r.ok&&r.preview.valid,'Z3_CROSS_FEATURE_ENGINEERING_PREVIEW_VALID');
  assert.deepEqual(await b.observation(),before,'Y3_PR498_ABSENCE_SETUP_ZERO_WRITE');
  return r.preview.token;
}

for(const mode of ['cancel','confirm','cancel-receipt'])test(`L498-1 ${mode}: absent exact owner releases R03 without permitting confirmation`,{timeout:180000},async()=>{
  const b=new Bridge();try{
    const f=await ready(b,mode==='cancel-receipt'?'lost-cancel-reply':'exact-owner'),s=f.s,historyBefore=await b.history();
    await s.open();s.select('z3-recipe');s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    const before=await b.observation(),hostBefore=hostBytes(f.w);
    await s.preview();const token=s.candidate.token,owner=s.ownerKey,engine=await missingExactOwnerWithEngineering(b,s);
    assert.notEqual(engine,token,'Z3_CROSS_FEATURE_DISTINCT_TOKENS');
    const testedStart=b.rows.length;
    if(mode==='confirm'){
      const r=await s.confirm();assert.equal(r.ok,false);assert.equal(r.code,'TOKEN','Z3_OVERWRITTEN_CONFIRM_NATIVE_TOKEN');
    }else{
      try{await s.cancel();}catch(error){assert.equal(error.code,'TOKEN');}
      if(mode==='cancel-receipt'){
        assert.equal(s.phase,'unknown','Z3_CANCEL_RECEIPT_WAIT');
        assert.equal(s.settleRecovered(f.trace.recovered.command,f.trace.recovered.result),true,'Z3_CANCEL_RECEIPT_EXACT_MATCH');
      }
    }
    // The candidate absence is a real native setup, not a fake TOKEN reply.
    // In confirm mode raw cancel independently checks exact R03 absence.
    const command=`framing-template-cancel ${token} ${owner}`;
    if(mode==='confirm')await b.ask(command);
    const oldCancel=b.rows.slice(testedStart).find(row=>row.command===command);
    assert.ok(oldCancel,'Z3_EXACT_CANCEL_WENT_TO_BRIDGE');
    const raw=JSON.parse(oldCancel.raw);
    assert.equal(raw.ok,false);assert.equal(raw.code,'TOKEN','Y3_PR498_EXACT_NATIVE_CANDIDATE_ABSENT');
    console.log('Y3_PR498_EXACT_NATIVE_CANDIDATE_ABSENT old_cancel '+oldCancel.raw.trim());
    assert.equal((await b.ok('engineering-cancel '+engine)).cancelled,true,'Z3_OLD_CANCEL_PRESERVES_ENGINEERING_CANDIDATE');
    assert.deepEqual(await b.observation(),before,'Z3_OVERWRITTEN_NATIVE_ZERO_WRITE');
    assert.equal(hostBytes(f.w),hostBefore,'Z3_OVERWRITTEN_HOST_ZERO_WRITE');
    assert.deepEqual(await b.history(),historyBefore,'Z3_OVERWRITTEN_HISTORY_EXACT');
    await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/,'Z3_OVERWRITTEN_NO_RECONFIRM');
    const hostEditable=(()=>{try{f.w.assertEditable();return true;}catch(_){return false;}})();
    console.log('Z3_L498_1 '+JSON.stringify({mode,pending:s.pending,hostEditable,phase:s.phase,zeroWrite:true,historyExact:true}));
    // Preserve the reviewed #498 oracle: a missing exact candidate may not
    // lock the host or revive an old confirmation capability.
    assert.ok(!s.pending&&hostEditable,'Z3_CROSS_FEATURE_NOT_WORSE_THAN_MAIN');
    assert.equal(s.candidate,null);assert.equal(s.ownerKey,null);assert.equal(s.pendingCommand,null);
    if(mode==='confirm')assert.equal(f.trace.confirmSent,1,'Z3_OVERWRITTEN_CONFIRM_NOT_RESENT');
    f.w.assertEditable();
    await s.open();s.select('z3-recipe');s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
    await s.preview();assert.notEqual(s.candidate.token,token,'Z3_OVERWRITTEN_CAN_PREVIEW_AGAIN');
    const cleanup=await s.cancel();
    if(mode==='cancel-receipt'){
      assert.equal(s.phase,'unknown','Y3_PR498_NEW_CANCEL_AWAITS_RECEIPT');
      assert.equal(f.trace.recovered.result.cancelled,true,'Y3_PR498_NEW_PREVIEW_EXACT_CANCEL');
      assert.equal(s.settleRecovered(f.trace.recovered.command,f.trace.recovered.result),true,'Y3_PR498_NEW_CANCEL_RECEIPT_MATCH');
    }else assert.equal(cleanup.cancelled,true,'Y3_PR498_NEW_PREVIEW_EXACT_CANCEL');
    f.w.assertEditable();
  }finally{await b.stop('overwritten-'+mode);}
});

async function recoveryWorkspace(b,mode){
  const f=await fixture(),notices=[],failures=[],cancels=[],receipts=new Map();let captured,restores=0,denyPreviewReceipt=false;
  class CapturedSession extends Session{constructor(options){super(options);captured=this;}}
  const session='z3-native-recovery';
  const reply=(result,stale=false)=>({ok:!stale,status:stale?409:200,headers:{get:key=>key==='X-Geometry-Session'?session:key==='X-Geometry-Stale'&&stale?'1':null},json:async()=>result});
  Object.assign(f.env,{ReferenceWorkspace:f.w,performance,view3:true,$:f.element,updateStatusSummary(){},refreshSurfaces(){},drawObjects(){},
    renderObjects:async()=>{await b.ok('objects');return true;},toast:message=>notices.push(message),
    fetch:async(url,request)=>{
      const body=JSON.parse(request.body);
      if(url==='/api'){
        if(body.receipt){
          if(denyPreviewReceipt){denyPreviewReceipt=false;throw TypeError('Injected receipt unavailable until recovery');}
          assert.ok(receipts.has(body.receipt),'Z3_RECOVERY_EXACT_RECEIPT_ON_WIRE');return reply({ok:true,result:receipts.get(body.receipt)});
        }
        cancels.push(body.cmd);assert.match(body.cmd,/^framing-template-cancel /);
        // Only the HTTP pre-dispatch test seam is injected: a stale-version
        // response (serve.py's X-Geometry-Stale). It never goes to the bridge.
        if(mode.startsWith('predispatch'))return reply({ok:false,error:'Injected stale-version refusal before native dispatch'},true);
        return reply(await b.ask(body.cmd));
      }
      assert.ok(['/framing-template/read','/framing-template/preview'].includes(url));
      const result=await b.packet(url.endsWith('/read')?'framing-template-read':'framing-template-preview',body);
      if(mode==='predispatch-preview-receipt'&&url.endsWith('/preview')){
        denyPreviewReceipt=true;receipts.set(request.headers['X-Geometry-Request-Id'],result);throw TypeError('Injected lost real native preview reply');
      }
      return reply(result);
    }
  });
  f.env.document.body={classList:{toggle(){}}};f.env.document.querySelector=()=>null;f.env.oc.on=true;
  f.env.window.fbRecord=(event,detail)=>{if(event==='connection')failures.push(detail.error);};
  f.w.restoreSession=async()=>{await b.ok('dump-deidentified');restores++;}; // DOM/storage boundary of recoverConnection
  const appPath=path.join(ROOT,'geometry-web/app.js'),app=fs.readFileSync(appPath,'utf8');
  const connectionCode=app.slice(app.indexOf('const connection = {'),app.indexOf('/* 只開放右鍵選單'));
  const requestCode=app.slice(app.indexOf('async function apiRequest('),app.indexOf('async function api(cmd) {'));
  const context=vm.createContext(f.env);
  vm.runInContext(connectionCode+'\n'+requestCode+`
    connection.phase='ready';connection.session=${JSON.stringify(session)};
    globalThis.appRecovery={connection,recoverConnection};`,context,{filename:appPath});
  const workspacePath=process.env.GEOMETRY_TEST_FRAMING_WORKSPACE||path.join(ROOT,'geometry-web/framing-template-workspace.js');
  f.env.window.GeometryFramingRecipes=F;f.env.window.GeometryFramingSession={...S,Session:CapturedSession};
  vm.runInContext(fs.readFileSync(workspacePath,'utf8'),context,{filename:workspacePath});
  const workspace=f.env.window.FramingWorkspace;
  assert.equal(await workspace.open(1,null,'framing'),true,'Z3_RECOVERY_WORKSPACE_OPEN');
  const s=captured;s.save(F.create('z3-retire-refused','Z3退役拒絕'));
  s.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'z3-board',version:1},threshold:{parameterId:90,fieldId:1}});
  return {...f,...f.env.appRecovery,s,workspace,notices,failures,cancels,receipts,get restores(){return restores;}};
}

for(const mode of ['native-retire','native-recover','predispatch-retire','predispatch-recover','predispatch-preview-receipt'])test(`L498-2 ${mode}: retired refusal is not connection failure or replay`,{timeout:180000},async()=>{
  const b=new Bridge();try{
    await seed(b);const historyBefore=await b.history();
    const f=await recoveryWorkspace(b,mode),s=f.s,hostBefore=hostBytes(f.w),before=await b.observation(),payload=s.payload();
    const nativeRefusal=mode.startsWith('native');let token,owner;
    if(mode==='predispatch-preview-receipt'){
      await assert.rejects(s.preview(),/Injected lost real native preview reply/);
      assert.equal(s.phase,'unknown','Z3_RETIRED_REAL_PREVIEW_AWAITS_RECEIPT');
      const [result]=f.receipts.values();assert.ok(result.ok&&result.preview.valid);({token}=result.preview);owner=result.ownerKey;
    }else{await s.preview();token=s.candidate.token;owner=s.ownerKey;}
    const command=`framing-template-cancel ${token} ${owner}`;
    const engine=nativeRefusal?await missingExactOwnerWithEngineering(b,s):null;
    const testedStart=b.rows.length;
    if(mode.endsWith('-recover'))f.connection.phase='error'; // Cleanup must wait for recoverConnection's real loading gate.
    await f.workspace.retireContext();const afterRetire=f.connection.phase;
    await f.recoverConnection();const afterFirstRecovery=f.connection.phase;
    await f.recoverConnection();const afterSecondRecovery=f.connection.phase;
    const nativeCancels=b.rows.slice(testedStart).filter(row=>row.command===command);
    if(nativeRefusal){
      assert.ok(nativeCancels.length>0,'Z3_RETIRE_EXACT_CANCEL_REACHED_NATIVE');
      for(const row of nativeCancels)assert.equal(JSON.parse(row.raw).code,'TOKEN','Z3_RETIRE_NATIVE_REPLY_TOKEN');
      console.log('Z3_RETIRE_NATIVE_CANCEL '+nativeCancels[0].raw.trim());
      assert.equal((await b.ok('engineering-cancel '+engine)).cancelled,true,'Z3_RETIRE_DOES_NOT_CANCEL_ENGINEERING');
    }else{
      assert.equal(nativeCancels.length,0,'Z3_PREDISPATCH_REFUSAL_DID_NOT_REACH_BRIDGE');
      assert.equal((await b.packet('framing-template-preview',payload)).code,'PENDING','Z3_RETIRE_REFUSED_NATIVE_CANDIDATE_STILL_LIVE');
      await b.ok(command); // Clean the still-live candidate outside the App under test.
    }
    assert.deepEqual(await b.observation(),before,'Z3_RETIRE_REFUSAL_NATIVE_ZERO_WRITE');
    assert.equal(hostBytes(f.w),hostBefore,'Z3_RETIRE_REFUSAL_HOST_ZERO_WRITE');
    assert.deepEqual(await b.history(),historyBefore,'Z3_RETIRE_REFUSAL_HISTORY_EXACT');
    console.log('Z3_L498_2 '+JSON.stringify({mode,afterRetire,afterFirstRecovery,afterSecondRecovery,restores:f.restores,cancels:f.cancels.length,pending:s.pending,noticeCount:f.notices.length,failures:f.failures,zeroWrite:true}));
    assert.deepEqual([afterRetire,afterFirstRecovery,afterSecondRecovery],[mode.endsWith('-retire')?'ready':'error','ready','ready'],'Z3_RETIRED_REFUSAL_CONNECTION_STAYS_READY');
    assert.equal(f.restores,2,'Z3_RETIRED_REFUSAL_REACHES_RESTORE');
    assert.deepEqual(f.cancels,[command],'Z3_RETIRED_REFUSAL_CANCEL_NOT_REPLAYED');
    assert.equal(f.workspace.isOpen,false);
    if(nativeRefusal){assert.equal(f.workspace.pending,false,'Z3_RETIRED_TOKEN_REMOVES_CLEANUP');f.w.assertEditable();}
    else{
      assert.ok(f.workspace.pending&&s.pending&&s.phase==='cleanup-required','Z3_RETIRED_REFUSAL_REMAINS_VISIBLE_PENDING');
      assert.equal(f.notices.length,1,'Z3_RETIRED_REFUSAL_NOTIFIED_ONCE');
      assert.throws(()=>f.w.assertEditable(),/候選|確認/,'Z3_RETIRED_REFUSAL_RETAINS_LEASE');
    }
    await assert.rejects(s.confirm(),/FT_NOT_CONFIRMABLE/,'Z3_RETIRED_REFUSAL_NO_RECONFIRM');
  }finally{await b.stop('retired-refusal-'+mode);}
});
