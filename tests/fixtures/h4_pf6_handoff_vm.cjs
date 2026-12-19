'use strict';
// Production ReferenceWorkspace, PF6 Session/Workspace/App POST and pinned R14
// provider execute here. DOM/HTTP are explicit Node test ports. Default replies
// are controlled data; native suites must supply their real bridge transport.
// This fixture never constitutes Chromium evidence.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {createRequire}=require('node:module'),{createHash,webcrypto}=require('node:crypto');
const ROOT=process.env.H4_PF6_ROOT||path.resolve(__dirname,'../..');
const clone=value=>JSON.parse(JSON.stringify(value));
const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no;});return {promise,resolve,reject};};
const turn=()=>new Promise(resolve=>setImmediate(resolve));
const reflect=promise=>promise.then(value=>({value}),error=>({error}));
function moduleFile(variable,relative){return process.env[variable]||path.join(ROOT,relative);}
function data(){
  // Reuse unchanged upstream small transport fixtures without registering its
  // baseline tests or deriving expected geometry from production code.
  const filename=path.join(ROOT,'tests/test_panel_fill_builder_session.js'),source=fs.readFileSync(filename,'utf8');
  const end=source.indexOf('function setup(options={}){');assert.ok(end>0,'H4_PF6_UPSTREAM_DATA_BOUNDARY');
  const env={require:createRequire(filename),__dirname:path.dirname(filename),console};
  vm.runInNewContext(source.slice(0,end)+'\nglobalThis.data={input,key,state,suggestion,preview};',env,{filename});
  return {input:()=>clone(env.data.input),key:env.data.key,state:()=>clone(env.data.state()),
    suggestion:()=>clone(env.data.suggestion()),preview:()=>clone(env.data.preview())};
}
async function base(options={}){
  const filename=moduleFile('GEOMETRY_H4_PF6_SESSION','geometry-web/panel-fill-builder-session.js');
  const M=fs.existsSync(filename)?require(filename):{};assert.equal(typeof M.Session,'function','H4_PF6_SESSION_ENTRY_EXISTS');
  const {fixture}=require(path.join(ROOT,'tests/fixtures/reference_workspace_vm.cjs'));
  const p=await fixture({session:'h4-pf6-service',...options.fixtureOptions});p.w.observeNativeRevision({revision:options.revision??12});
  return {...p,M,data:data(),posts:[],commands:[],transportCalls:[]};
}
async function sessionFixture(options={}){
  const p=await base(options);
  const transport={post:async(route,body,origin,owner)=>{
    p.posts.push({route,body:clone(body),origin,owner});
    return options.post?options.post(route,body,origin,owner):route.endsWith('/suggest')?p.data.suggestion():p.data.preview();
  },command:async(command,origin)=>{p.commands.push({command,origin});return options.command?options.command(command,origin):{ok:true,cancelled:true};}};
  p.s=new p.M.Session({host:p.w,transport,boundaryId:options.boundaryId??1,fillId:options.fillId??1,revision:String(options.revision??12),snapshot:options.snapshot??p.data.state(),sources:options.sources??{},onChange(){}});
  return p;
}
async function workspaceFixture(options={}){
  const p=await base(options),env=p.env;let captured;
  class CapturedSession extends p.M.Session{constructor(options){super(options);captured=this;}}
  env.window.PanelFillBuilderSession={...p.M,Session:CapturedSession};
  env.window.PanelFillWorkspace={resumeBuilder:async()=>{},projectionDetails:()=>''};
  Object.assign(env,{ReferenceWorkspace:p.w,crypto:webcrypto,AbortSignal,
    pendingApiResults:new Map(),pendingApiSessions:new Map(),acknowledgedApiResults:new Set(),
    checkApiSession(){},pageRuntimeVersion:'h4-pf6-node',renderObjects:async()=>true,feAfterChange:async()=>{},
    connectionFailed:message=>{env.connection.phase='error';env.connection.error=message;},
    readApiReceipt:async()=>{throw Error('H4_PF6_TEST_RECEIPT_UNAVAILABLE');},
    apiRequest:async command=>{p.commands.push({command});return options.command?options.command(command):{ok:true,cancelled:true};},
    fetch:async(route,request)=>{const body=JSON.parse(request.body);p.posts.push({route,body,headers:request.headers});
      const reply=options.post?await options.post(route,body,request):route.endsWith('/suggest')?p.data.suggestion():p.data.preview();
      return {ok:true,status:200,headers:{get:key=>key==='X-Geometry-Session'?request.headers['X-Geometry-Session']:null},json:async()=>reply};}});
  env.document.querySelector=()=>null;
  const appFile=moduleFile('GEOMETRY_H4_PF6_APP','geometry-web/app.js'),app=fs.readFileSync(appFile,'utf8');
  const start=app.indexOf('async function panelFillBuilderPost('),end=app.indexOf('async function recoverApiResults(',start);
  assert.ok(start>=0&&end>start,'H4_PF6_POST_ENTRY_EXISTS');
  vm.runInNewContext(app.slice(start,end),env,{filename:appFile+' (production PF6 POST)'});
  p.directPost=env.panelFillBuilderPost;
  env.panelFillBuilderPost=(route,body,origin,owner)=>{p.transportCalls.push({route,origin,owner});return p.directPost(route,body,origin,owner);};
  const file=moduleFile('GEOMETRY_H4_PF6_WORKSPACE','geometry-web/panel-fill-builder-workspace.js');
  assert.ok(fs.existsSync(file),'H4_PF6_WORKSPACE_ENTRY_EXISTS');vm.runInNewContext(fs.readFileSync(file,'utf8'),env,{filename:file});
  p.workspace=env.window.PanelFillBuilderWorkspace;
  assert.equal(p.workspace.open({boundaryId:options.boundaryId??1,contract:{revision:String(options.revision??12)},snapshot:options.snapshot??p.data.state(),sources:options.sources??{}},options.fillId??1,null),true,'H4_PF6_ACTUAL_WORKSPACE_OPEN');
  p.s=captured;return p;
}
function r14Provider(p,{owns=false,gate=null,cancel=null,command='grid-system fixture'}={}){
  const filename=path.join(ROOT,'tests/fixtures/h4_r14_provider_76d5f43f.js'),source=fs.readFileSync(filename,'utf8');
  assert.equal(createHash('sha256').update(source).digest('hex'),'a420f4744ead8124cb653a60b1d4529e1ceb8640042e48724d28d633be7ec2cb','H4_PF6_PINNED_R14_PROVIDER');
  const job={session:p.env.connection.session,command,s:{context:p.w.context(),contextToken:p.w.getProjectState().contextToken,input:{anchor:1},candidateGeneration:1}};
  const calls=[],env={Promise,Set,JSON,Math,clearTimeout,connection:p.env.connection,ReferenceWorkspace:p.w,
    rawForm:s=>s.input,ruleDraftValue:()=>({}),drawGrid(){},current:s=>s.context===p.w.context(),
    apiRequest:async(command,room,permit)=>{assert.equal(command,'line cancel-preview');assert.equal(room,null);assert.equal(permit,job,'H4_PF6_R14_EXACT_PROVIDER_JOB');calls.push(command);if(cancel){if(gate)await gate.promise;return cancel(command);}return gate?gate.promise:{ok:true};}};
  vm.runInNewContext('let state=null;\n'+source+'\nglobalThis.provider={seed:job=>{candidateOwner=job;state=job.s;},retireForExternalPreview,queue:queueCandidate,hasOwner:()=>candidateOwner!==null};',env,{filename});
  if(owns)env.provider.seed(job);
  const provider=env.provider;let retireCalls=0;
  p.env.window.InfiniteGridWorkspace={retireForExternalPreview(){retireCalls++;return provider.retireForExternalPreview();}};
  return {calls,provider,get retireCalls(){return retireCalls;},block(){const waiting=deferred();provider.queue(()=>waiting.promise);return waiting;}};
}
async function suggested(p){await p.s.suggest(p.data.input());await p.s.select([p.data.key]);p.posts.length=0;p.commands.length=0;p.transportCalls.length=0;return p;}
module.exports={ROOT,clone,deferred,turn,reflect,sessionFixture,workspaceFixture,r14Provider,suggested};
