'use strict';
// Shipping PF4B Session, app POST/receipt functions and ReferenceWorkspace,
// connected through the shipping Python adapter to a live native bridge.
// Only DOM/fetch framing is controlled. This is not Chromium evidence.
const {test}=require('node:test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {spawn}=require('node:child_process');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const ROOT=path.resolve(__dirname,'..');
const sourceFile=process.env.GEOMETRY_TEST_PF4B_SESSION||path.join(ROOT,'geometry-web/panel-fill-snapshot-session.js');
const Session=fs.existsSync(sourceFile)?require(sourceFile).Session:null;
const input={name:'H4 原生獨立快照',mainAlong:'v'};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};

class Native {
 constructor(label){
  assert.ok(process.env.GEOMETRY_TEST_BRIDGE,'H4_PF4B_NATIVE_BINARY_REQUIRED');
  this.child=spawn(process.env.PYTHON||'python3',['-B','tests/diagnostics/pf4b_live_fixture.py'],{cwd:ROOT,env:{...process.env,GEOMETRY_PF4B_CASE:label},stdio:['pipe','pipe','pipe']});
  this.buffer='';this.stderr='';this.pending=[];this.ready=this.next();this.closed=false;
  this.child.stdout.setEncoding('utf8');this.child.stdout.on('data',data=>{this.buffer+=data;for(;;){const index=this.buffer.indexOf('\n');if(index<0)break;const raw=this.buffer.slice(0,index);this.buffer=this.buffer.slice(index+1);const pending=this.pending.shift();assert.ok(pending,'H4_PF4B_SERIAL_PROTOCOL');clearTimeout(pending.timer);try{pending.resolve(JSON.parse(raw));}catch(error){pending.reject(error);}}});
  this.child.stderr.setEncoding('utf8');this.child.stderr.on('data',data=>this.stderr+=data);
  this.child.on('close',(code,signal)=>{this.closed=true;this.code=code;this.signal=signal;for(const pending of this.pending.splice(0)){clearTimeout(pending.timer);pending.reject(Error('H4_PF4B_NATIVE_EXIT '+code+' '+signal+' '+this.stderr));}});
 }
 next(){return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.child.kill('SIGKILL');reject(Error('H4_PF4B_NATIVE_RPC_TIMEOUT'));},30000);this.pending.push({resolve,reject,timer});});}
 async ask(action,extra={}){const answer=this.next();this.child.stdin.write(JSON.stringify({action,...extra})+'\n');return (await answer).result;}
 async command(command){return this.ask('command',{command});}
 async close(){if(!this.closed){const done=new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.child.kill('SIGKILL');reject(Error('H4_PF4B_FIXTURE_SHUTDOWN_TIMEOUT'));},3000);this.child.once('close',()=>{clearTimeout(timer);resolve();});});this.child.stdin.end();await done;}assert.equal(this.code,0,'H4_PF4B_NATIVE_NORMAL_EXIT '+this.stderr);}
}
function hostBytes(w){return JSON.stringify({project:w.getProjectState(),frame:w.history.snapshot(),undo:w.history.undo,redo:w.history.redo,group:w.history.group},(_key,value)=>value instanceof Map?{map:[...value]}:value instanceof Set?{set:[...value]}:value instanceof Uint8Array?{bytes:[...value]}:typeof value==='function'?'[runtime]':value);}
async function setup(label){
 assert.equal(typeof Session,'function','H4_PF4B_SESSION_ENTRY');
 const native=new Native(label);await native.ready;
 const f=await fixture({session:'h4-pf4b-service',api:command=>native.command(command)}),w=f.w;
 const engineering=await native.command('engineering-read');assert.equal(engineering.ok,true);w.observeNativeRevision(engineering);
 const trace={posts:0,commands:[],receipts:new Map(),withhold:false,incomplete:false},env={...f.env,ReferenceWorkspace:w,performance,crypto,AbortSignal,
  pendingApiResults:new Map(),pendingApiSessions:new Map(),pendingApiSnapshotRequests:new Set(),acknowledgedApiResults:new Set(),pendingAssemblyConfirmations:new Map(),apiRecoveryNeedsAbort:false,
  connectionFailed(){env.connection.phase='error';}};
 const source=fs.readFileSync(process.env.GEOMETRY_TEST_APP||path.join(ROOT,'geometry-web/app.js'),'utf8');
 const names=['function checkApiSession','async function readApiReceipt','function panelFillSnapshotReceiptComplete','async function panelFillSnapshotPost','async function panelFillSnapshotCommand','async function apiRequest','async function recoverApiResults'];
 const parts=names.map(name=>source.match(new RegExp('^'+name+'\\([\\s\\S]*?\\n}','m'))?.[0]);assert.ok(parts.every(Boolean),'H4_PF4B_SHIPPING_APP_ENTRY');
 const response=value=>({ok:true,headers:{get:name=>name==='X-Geometry-Session'?'h4-pf4b-service':null},json:async()=>value});
 env.fetch=async(url,request)=>{const body=JSON.parse(request.body);if(url==='/panel-fill/snapshot/preview'){
   trace.posts++;const result=await native.ask('snapshot',{body});trace.receipts.set(request.headers['X-Geometry-Request-Id'],result);
   if(trace.withhold)throw Error('controlled lost response after native execution');return response(result);
  }assert.equal(url,'/api');if(body.cmd){trace.commands.push(body.cmd);const result=await native.command(body.cmd);if(body.requestId)trace.receipts.set(body.requestId,result);return response(result);}assert.ok(body.receipt,'H4_PF4B_RECOVERY_ONLY_RECEIPT');if(trace.withhold)throw Error('controlled receipt unavailable');
  const result=trace.incomplete?{ok:true,preview:{valid:true}}:trace.receipts.get(body.receipt);assert.ok(result,'H4_PF4B_ORIGINAL_RECEIPT_REQUIRED');return response({ok:true,result});};
 vm.runInNewContext(parts.join('\n')+'\nglobalThis.post=panelFillSnapshotPost;globalThis.snapshotCommand=panelFillSnapshotCommand;globalThis.api=apiRequest;globalThis.recover=recoverApiResults;',env);
 const transport={post:(...args)=>env.post(...args),command:(...args)=>env.snapshotCommand(...args)};
 const s=new Session({host:w,transport,boundaryId:8,fillId:1,gridId:71,revision:String(engineering.revision),snapshot:engineering.state.panelFill,sources:engineering.state});
 env.window.PanelFillSnapshotWorkspace={settleRecovered:(...args)=>s.settleRecovered(...args),recoverRetired:async()=>{}};
 return {native,f,w,env,trace,s,api:env.api,connection:env.connection};
}

for(const family of ['r03','pf6','r11'])test('H4_PF4B_LIVE_PENDING_RELEASES_NEW_LEASE_'+family.toUpperCase(),async()=>{
 const h=await setup('h4-pf4b-peer-'+family);try{
  const history=await h.native.ask('history');const engineering=await h.native.command('engineering-read');h.w.observeNativeRevision(engineering);
  h.s.owner=h.s.stamp();h.s.revision=String(engineering.revision);
  const request=await h.native.ask('prepare',{family}),before=await h.native.ask('formal'),local=hostBytes(h.w),owned=await h.native.ask('invoke',{request});assert.ok(owned.ok&&owned.preview.valid,'H4_PF4B_PEER_POSITIVE_CONTROL');
  await assert.rejects(h.s.preview(input),error=>error.code==='PENDING','H4_PF4B_LIVE_PENDING_RELEASES_NEW_LEASE_'+family.toUpperCase());
  assert.equal(h.s.lease,null);assert.equal(h.s.cleanupToken,null);assert.equal(h.trace.posts,1);assert.deepEqual(h.trace.commands,[]);h.w.assertEditable();assert.equal(hostBytes(h.w),local);
  const released=await h.native.ask('release',{family,result:owned});assert.equal(released.cancelled,true,'H4_PF4B_ORIGINAL_PEER_CANCEL_REACHABLE');assert.deepEqual(await h.native.ask('formal'),before);assert.deepEqual(await h.native.ask('history'),history);
 }finally{await h.native.close();}
});

test('H4_PF4B_LIVE_UNKNOWN_AND_MALFORMED_KEEP_EXACT_OWNER',async()=>{
 const h=await setup('h4-pf4b-unknown');try{
  const before=await h.native.ask('formal'),local=hostBytes(h.w);h.trace.withhold=true;await assert.rejects(h.s.preview(input),error=>error.sent===true);const lease=h.s.lease,command=h.s.pendingCommand;
  assert.equal(h.s.phase,'unknown');assert.ok(lease);assert.throws(()=>h.w.beginTimberPreview('pf6'));assert.equal(h.trace.posts,1);h.trace.withhold=false;h.trace.incomplete=true;h.env.connection.phase='ready';
  await assert.rejects(h.env.recover(),/候選|回執|識別|完整/);assert.equal(h.s.lease,lease);assert.equal(h.s.pendingCommand,command);assert.equal(h.env.pendingApiResults.size,1);assert.equal(h.env.pendingApiSnapshotRequests.size,1);assert.equal(h.trace.posts,1);
  h.trace.incomplete=false;await h.env.recover();assert.equal(h.s.phase,'cancelled');assert.equal(h.s.lease,null);assert.equal(h.trace.commands.length,1);assert.match(h.trace.commands[0],/^engineering-cancel [1-9][0-9]*$/);assert.equal(h.trace.posts,1);h.w.assertEditable();assert.deepEqual(await h.native.ask('formal'),before);assert.equal(hostBytes(h.w),local);
 }finally{await h.native.close();}
});

test('H4_PF4B_LIVE_R14_WAIT_CANCEL_HAS_NO_POST_OR_LEASE',async()=>{
 const h=await setup('h4-pf4b-wait-cancel');try{
  const gate=deferred(),before=await h.native.ask('formal'),local=hostBytes(h.w);h.f.env.window.InfiniteGridWorkspace={retireForExternalPreview:()=>gate.promise};
  const pending=h.s.preview(input);await tick();assert.equal(h.s.lease,null);h.w.assertEditable();assert.equal(h.trace.posts,0);const cancelled=h.s.cancel();gate.resolve({ok:true});await pending;await cancelled;
  assert.equal(h.s.phase,'cancelled');assert.equal(h.trace.posts,0);assert.deepEqual(h.trace.commands,[]);assert.deepEqual(await h.native.ask('formal'),before);assert.equal(hostBytes(h.w),local);
 }finally{await h.native.close();}
});

test('H4_PF4B_LIVE_SAME_KIND_REPLACEMENT_CANNOT_SEND_OLD_OWNER',async()=>{
 const h=await setup('h4-pf4b-exact-owner');try{
  const before=await h.native.ask('formal'),old=h.w.beginTimberPreview('pf4b'),prepare=h.w.prepareExternalPreview;let replacement;
  h.w.prepareExternalPreview=async options=>{await prepare(options);h.w.finishTimberPreview(old);replacement=h.w.beginTimberPreview('pf4b');};
  await assert.rejects(h.env.post('/panel-fill/snapshot/preview',{schema:'panel-fill-snapshot-preview/1',expectedRevision:h.s.revision,input:{fillId:1,gridId:71,...input}},'h4-pf4b-service',old),error=>error.sent===false,'H4_PF4B_LIVE_SAME_KIND_REPLACEMENT_CANNOT_SEND_OLD_OWNER');
  assert.equal(h.trace.posts,0);h.w.assertTimberPreview(replacement);h.w.finishTimberPreview(old);h.w.assertTimberPreview(replacement);h.w.finishTimberPreview(replacement);assert.deepEqual(await h.native.ask('formal'),before);
 }finally{await h.native.close();}
});

test('H4_PF4B_LIVE_RELOAD_RECOVERS_ORPHAN_WITH_ZERO_WRITE',async()=>{
 const h=await setup('h4-pf4b-reload');try{
  const before=await h.native.ask('formal');await h.s.preview(input);assert.equal(h.s.confirmable,true);const recovered=await h.native.command('preview-recover-exclusive');assert.equal(recovered.ok,true);assert.equal(recovered.recovered,true,'H4_PF4B_LIVE_RELOAD_RECOVERS_ORPHAN_WITH_ZERO_WRITE');assert.equal(recovered.pendingOwner,'panel-fill-snapshot');assert.equal(recovered.history_changed,false);assert.deepEqual(await h.native.ask('formal'),before);
  const second=await h.native.ask('snapshot',{body:{schema:'panel-fill-snapshot-preview/1',expectedRevision:h.s.revision,input:{fillId:1,gridId:72,...input}}});assert.ok(second.ok&&second.preview.valid,'H4_PF4B_RELOAD_RELEASES_NATIVE_SLOT '+JSON.stringify(second));assert.notEqual(second.preview.token,Number(h.s.cleanupToken));assert.equal((await h.native.command('engineering-cancel '+second.preview.token)).cancelled,true);assert.deepEqual(await h.native.ask('formal'),before);
 }finally{await h.native.close();}
});
