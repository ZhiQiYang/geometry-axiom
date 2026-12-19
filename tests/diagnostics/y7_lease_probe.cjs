/* Bounded Y7 research probe. Real production Session + ReferenceWorkspace +
 * EngineeringAdapter and real native bridge replies; DOM/picker/PDF are the
 * existing VM fixture. This is not HTTP, browser, L4 or an exhaustive search.
 */
'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const crypto=require('node:crypto'),readline=require('node:readline'),{spawn}=require('node:child_process');
const {isDeepStrictEqual}=require('node:util');
const {fixture}=require('../fixtures/reference_workspace_vm.cjs');
const {Session}=require('../../geometry-web/framing-template-session.js');
const P=require('../../geometry-web/project-store.js'),F=P.Features.Framing;
const ROOT=path.resolve(__dirname,'../..'),BASE='8d1134c2219964f151e51df096c4914fe7e7c79b';
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const write=(file,value)=>fs.writeFileSync(file,JSON.stringify(value,null,2)+'\n');
const args=process.argv.slice(2),arg=name=>{const at=args.indexOf(name);return at<0?null:args[at+1];};
const binary=arg('--bridge'),output=arg('--out');
if(!binary||!output)throw Error('Usage: node y7_lease_probe.cjs --bridge PATH --out DIR [--observer] [--assert-no-orphan] [--group all|controls|cross] [--seed UINT32]');
const observer=args.includes('--observer'),strict=args.includes('--assert-no-orphan');
const group=arg('--group')||'all',seed=Number(arg('--seed')??0x49507);
if(!['all','controls','cross'].includes(group)||!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw Error('Invalid group or uint32 seed');
// The small seeded domain varies real edit/material inputs; the rectangle is
// a fixed legal R03 policy fixture, not a claim to arbitrary layout coverage.
let randomState=seed>>>0;
const next=()=>randomState=(Math.imul(1664525,randomState)+1013904223)>>>0;
const choices={preludeDimension:12+next()%17,peerWidth:100+next()%101,peerLength:100+next()%101};
fs.mkdirSync(output,{recursive:true});
const liveBridges=new Set();
const deadline=setTimeout(()=>{
  write(path.join(output,'harness-error.json'),{code:'Y7_HARNESS_TIMEOUT',deadline_ms:25000});
  for(const bridge of liveBridges){write(path.join(bridge.dir,'transcript.json'),bridge.records);bridge.child.kill('SIGKILL');}
  console.error('Y7_HARNESS_TIMEOUT: bounded probe exceeded 25000 ms');process.exit(2);
},25000);
deadline.unref();

class Bridge {
  constructor(dir){this.dir=dir;this.records=[];this.waiting=[];this.stderr='';this.child=spawn(binary,[],{stdio:['pipe','pipe','pipe']});liveBridges.add(this);
    this.child.stderr.on('data',b=>this.stderr+=b.toString('utf8'));
    readline.createInterface({input:this.child.stdout}).on('line',line=>{const next=this.waiting.shift();if(!next)throw Error('Unsolicited bridge reply');try{next.resolve({raw:line,reply:JSON.parse(line)});}catch(e){next.reject(e);}});
    this.child.on('exit',(code,signal)=>{this.exit={code,signal};for(const w of this.waiting.splice(0))w.reject(Error('Bridge exited '+JSON.stringify(this.exit)));});
  }
  async cmd(command,request=null){const response=new Promise((resolve,reject)=>this.waiting.push({resolve,reject}));this.child.stdin.write(command+'\n');const {raw,reply}=await response;this.records.push({command,request,raw,reply});return reply;}
  async ok(command){const r=await this.cmd(command);if(!r.ok)throw Error('Fixture rejected: '+command+' '+JSON.stringify(r));return r;}
  async packet(command,value){const file=path.join(this.dir,String(this.records.length).padStart(3,'0')+'-'+command+'.json');write(file,value);return this.cmd(command+' '+file,value);}
  async close(){this.child.stdin.end();if(!this.exit)await new Promise(resolve=>this.child.once('exit',resolve));fs.writeFileSync(path.join(this.dir,'bridge.stderr'),this.stderr);write(path.join(this.dir,'transcript.json'),this.records);liveBridges.delete(this);}
}

async function setup(name,{invalid=false,prelude=false}={}){
  const dir=path.join(output,name);fs.mkdirSync(dir,{recursive:true});const bridge=new Bridge(dir),f=await fixture();
  f.env.connection.session='y7-native-'+name;
  const w=f.w,scope={bridge,dir,f,w};
  // Mirrors the existing app adapter's calls to production host guards and
  // observers. The complete app.js dispatcher/HTTP receipt layer is not run.
  async function command(cmd,{bypassHost=false}={}){
    let confirmation=null;
    if(!bypassHost&&/^(line |drag |reset$|default$|undo$|redo$|loadfile |engineering-confirm |panel-fill-confirm |framing-template-confirm )/.test(cmd)){
      if(cmd.startsWith('framing-template-confirm '))w.assertTimberPreviewToken(cmd.split(' ')[1]);
      else{w.assertAssemblyIdle();w.assertEditable();}
    }
    if(!bypassHost&&cmd.startsWith('framing-template-confirm '))confirmation=w.beginTimberConfirmation(cmd.split(' ')[1],cmd);
    else if(!bypassHost&&/^(engineering-confirm|panel-fill-confirm) /.test(cmd))confirmation=w.beginAssemblyConfirmation();
    try{const r=await bridge.cmd(cmd);w.observe(cmd,r);return r;}finally{if(confirmation)w.finishAssemblyConfirmation(confirmation);}
  }
  scope.command=command;
  await command('reset');
  await command('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 '+(invalid?3700:3740)+',0 '+(invalid?3700:3740)+',2000 0,2000');
  let revision=(await bridge.ok('engineering-read')).revision;
  const seeded=await bridge.packet('engineering-preview',{schema:'engineering-transaction/1',expectedRevision:revision,operations:[
    {op:'publish-material',value:{id:'r03-board',version:1,kind:'panel',name:'Y7 board',width:915,length:1830,thickness:'6'}},
    {op:'put-parameter',value:{id:90,name:'Y7 threshold',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
  ]});
  if(!seeded.ok||!seeded.preview.valid)throw Error('Y7 fixture source preview '+JSON.stringify(seeded));
  const seededCommit=await command('engineering-confirm '+seeded.preview.token);if(!seededCommit.ok)throw Error(JSON.stringify(seededCommit));
  if(prelude){
    const edit=await command('line spec y7aux '+choices.preludeDimension);if(!edit.ok)throw Error(JSON.stringify(edit));
    const undo=await command('line undo'),redo=await command('line redo');if(!undo.ok||!redo.ok)throw Error('Prelude undo/redo failed: '+JSON.stringify({undo,redo}));
  }
  const transport={post:async(url,body)=>{
    const cmd={'/framing-template/read':'framing-template-read','/framing-template/preview':'framing-template-preview'}[url];
    if(!cmd)throw Error('Unexpected R03 route '+url);return bridge.packet(cmd,body);
  },command};
  const session=new Session({host:w,transport,boundaryId:1});scope.session=session;
  await session.open();session.save(F.create('y7-ceiling','Y7 fixture'));
  session.selectSource(1,{boundary:'rc',timber:'literal'},{panel:{id:'r03-board',version:1},threshold:{parameterId:90,fieldId:1}});
  f.env.apiRequest=command;
  f.env.EngineeringWorkspace={configure(){}}; // Only UI registration; preview is real production code.
  f.env.fetch=async(url,request)=>{
    if(url!=='/engineering/preview')throw Error('Unexpected engineering route '+url);
    const reply=await bridge.packet('engineering-preview',JSON.parse(request.body));
    return {ok:true,status:200,json:async()=>reply}; // Native body is returned byte-for-byte in the transcript.
  };
  vm.runInNewContext(fs.readFileSync(path.join(ROOT,'geometry-web/engineering-adapter.js'),'utf8'),f.env);
  scope.engineering=f.env.window.EngineeringAdapter;
  scope.before={dump:(await bridge.ok('dump')).text,history:w.history.undo.length,project:w.getProjectState(),attachments:structuredClone(w.context().featureAttachments)};
  if(observer){scope.nativeBefore=await bridge.ok('y7-history');await bridge.ok('y7-capture');}
  return scope;
}

function leaseState(scope){const {w,session:s}=scope;let editable=true,reason=null;try{w.assertEditable();}catch(e){editable=false;reason=e.message;}
  return {phase:s.phase,pending:s.pending,sessionHasLease:!!s.lease,sessionHasCandidate:!!s.candidate,
    candidateToken:s.candidate?.token??null,editable,reason,localHistoryCount:w.history.undo.length,project:w.getProjectState()};}
async function snapshot(scope){const value={lease:leaseState(scope),attachments:structuredClone(scope.w.context().featureAttachments),dump:(await scope.bridge.ok('dump')).text};
  if(observer){value.native=await scope.bridge.ok('y7-history');value.rawComparison=await scope.bridge.ok('y7-compare');}return value;}
// Y522-2: every cancel/reject/cross path must leave the JS project and feature attachments exactly as before.
function jsUnchanged(s,after){return {projectUnchanged:isDeepStrictEqual(after.lease.project,s.before.project),attachmentsUnchanged:isDeepStrictEqual(after.attachments,s.before.attachments)};}
async function errorOf(fn){try{return {value:await fn(),error:null};}catch(e){return {value:null,error:{name:e.name,code:e.code??null,message:e.message}};}}

async function scenario(name,options,run){const scope=await setup(name,options);try{const result=await run(scope);write(path.join(scope.dir,'result.json'),result);return {name,...result};}finally{await scope.bridge.close();}}

async function main(){const results=[];
  async function add(name,options,run){const cross=name==='r03-then-production-engineering-preview';
    if(group==='all'||group==='cross'&&cross||group==='controls'&&!cross)results.push(await scenario(name,options,run));}
  for(const [name,options]of [['plain-cancel',{}],['edit-undo-redo-then-cancel',{prelude:true}]])await add(name,options,async s=>{
    await s.session.preview();const held=leaseState(s);const cancelled=await s.session.cancel(),after=await snapshot(s);
    return {held,cancelled,after,cancelReachable:cancelled.ok&&cancelled.cancelled===true&&!after.lease.pending&&after.lease.editable,
      serializedWorldUnchanged:after.dump===s.before.dump,localHistoryUnchanged:s.w.history.undo.length===s.before.history,...jsUnchanged(s,after)};});
  await add('preview-rejected', {invalid:true},async s=>{
    const rejected=await errorOf(()=>s.session.preview()),after=await snapshot(s);
    return {rejected,after,cancelReachable:!after.lease.pending&&after.lease.editable,
      serializedWorldUnchanged:after.dump===s.before.dump,localHistoryUnchanged:s.w.history.undo.length===s.before.history,...jsUnchanged(s,after)};});
  for(const [name,cmd]of [['edit-blocked-while-lease','line spec y7blocked 12'],['undo-blocked-while-lease','line undo']])await add(name,{},async s=>{
    await s.session.preview();const beforeRequests=s.bridge.records.length,rejected=await errorOf(()=>s.command(cmd));
    const reachedNative=s.bridge.records.length!==beforeRequests,cancelled=await s.session.cancel(),after=await snapshot(s);
    return {rejected,reachedNative,cancelled,after,cancelReachable:cancelled.ok&&cancelled.cancelled===true&&!after.lease.pending&&after.lease.editable,
      serializedWorldUnchanged:after.dump===s.before.dump,localHistoryUnchanged:s.w.history.undo.length===s.before.history,...jsUnchanged(s,after)};});
  await add('confirm-one-history',{},async s=>{
    await s.session.preview();const reply=await s.session.confirm(),after=await snapshot(s);
    const nativeDelta=observer?after.native.undo_count-s.nativeBefore.undo_count:null;
    return {reply,after,cancelReachable:!after.lease.pending&&after.lease.editable,
      localHistoryDelta:s.w.history.undo.length-s.before.history,nativeHistoryDelta:nativeDelta};});
  await add('r03-then-production-engineering-preview',{},async s=>{
    await s.session.preview();const held=leaseState(s),revision=(await s.bridge.ok('engineering-read')).revision;
    const laterAttempt=await errorOf(()=>s.engineering.preview({expectedRevision:revision,operations:[{op:'publish-material',value:{id:'later-board',version:1,kind:'panel',name:'Y7 later',width:choices.peerWidth,length:choices.peerLength,thickness:'9'}}]}));
    const later=laterAttempt.value;
    const firstCancel=await errorOf(()=>s.session.cancel()),afterFirst=await snapshot(s);
    const laterCancel=later?.token==null?null:await s.engineering.cancel({token:later.token});
    const retryCancel=await errorOf(()=>s.session.cancel()),afterRetry=await snapshot(s);
    const exactCancelSucceeded=[firstCancel,retryCancel].some(r=>r.value?.ok===true&&r.value.cancelled===true);
    return {held,laterToken:later?.token??null,laterValid:later?.valid??false,laterError:laterAttempt.error,firstCancel,afterFirst,laterCancel,retryCancel,afterRetry,
      exactCancelSucceeded,cancelReachable:exactCancelSucceeded&&!afterRetry.lease.pending&&afterRetry.lease.editable,
      serializedWorldUnchanged:afterRetry.dump===s.before.dump,localHistoryUnchanged:s.w.history.undo.length===s.before.history,...jsUnchanged(s,afterRetry)};});
  const failures=results.filter(r=>!r.cancelReachable).map(r=>r.name);
  const sourceFiles=['geometry-web/framing-template-session.js','geometry-web/reference-workspace.js','geometry-web/engineering-adapter.js','geometry-web/project-store.js','tests/fixtures/reference_workspace_vm.cjs'];
  const receipt={schema:'y7-real-js-native-lease-probe/1',source_revision:BASE,binary:path.resolve(binary),binary_sha256:hash(fs.readFileSync(binary)),observer,seed,group,
    generator:'LCG32: state = 1664525*state + 1013904223 mod 2^32; three input choices in order',input_choices:choices,
    probe_sha256:hash(fs.readFileSync(__filename)),
    sources:sourceFiles.map(file=>({path:file,sha256:hash(fs.readFileSync(path.join(ROOT,file)))})),
    scope:'Real production Session, ReferenceWorkspace and EngineeringAdapter in Node VM; real native bridge replies; existing fake DOM/PDF/picker fixture. No HTTP receipt transport, complete app.js dispatcher, browser or L4 claim.',
    results,assertion:'Y7_R03_LEASE_HAS_REACHABLE_CANCEL',failures};
  write(path.join(output,'summary.json'),receipt);
  for(const r of results)console.log(JSON.stringify({scenario:r.name,cancelReachable:r.cancelReachable,serializedWorldUnchanged:r.serializedWorldUnchanged,
    localHistoryUnchanged:r.localHistoryUnchanged,localHistoryDelta:r.localHistoryDelta,nativeHistoryDelta:r.nativeHistoryDelta,
    nativeWorldEqual:r.after?.rawComparison?.world_equal??r.afterRetry?.rawComparison?.world_equal,
    nativeHistoryEqual:r.after?.rawComparison?.history_equal??r.afterRetry?.rawComparison?.history_equal}));
  console.log('Y7_R03_LEASE_HAS_REACHABLE_CANCEL '+(failures.length?'FAIL '+failures.join(','):'PASS'));
  if(strict&&failures.length)process.exitCode=1;
}
main().catch(async error=>{console.error(error.stack||String(error));write(path.join(output,'harness-error.json'),{error:error.stack||String(error)});await Promise.allSettled([...liveBridges].map(b=>b.close()));process.exitCode=2;});
