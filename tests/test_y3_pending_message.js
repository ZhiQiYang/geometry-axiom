'use strict';
/* Supporting UI contract only: execute the shipped engineering adapter and
 * requestPreview catch/render path. These explicit native wire fixtures do not
 * replace test_y3_candidate_arbitration.py or a Chromium acceptance run. */
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const ROOT=process.env.Y3_TEST_ROOT||path.resolve(__dirname,'..');
const plain=value=>JSON.parse(JSON.stringify(value));
function environment(reply){
  const nodes=new Map(),calls=[],project={id:'same-project',contextToken:'same-frame',revision:17};
  const node=id=>{
    if(!nodes.has(id))nodes.set(id,{dataset:{},textContent:'',hidden:false,disabled:false,inert:false});
    return nodes.get(id);
  };
  const dialog={open:true,querySelector:selector=>node(selector)};
  const c={console,AbortSignal,Set,Map,Number,JSON,Error,Promise,
    GeometryApplication:require(path.join(ROOT,'geometry-app/application.js')),
    ReferenceWorkspace:{getProjectState:()=>project,context:()=>({name:'same-work'})},
    WorkspaceShell:{refresh(){}},
    document:{addEventListener(){},getElementById:id=>node('#'+id)},
    apiRequest:async command=>{calls.push({command});throw Error('Y3_UI_MUST_NOT_SEND_CANCEL_OR_CONFIRM');},
    checkApiSession:response=>assert.equal(response.session,'test-service'),
    fetch:async(url,options)=>{calls.push({url,body:JSON.parse(options.body)});return {ok:true,session:'test-service',json:async()=>plain(reply)};}
  };
  c.window=c;c.globalThis=c;c.addEventListener=()=>{};
  vm.createContext(c);
  const workspace=fs.readFileSync(path.join(ROOT,'geometry-web/engineering-workspace.js'),'utf8');
  const boundary='return {configure,open,close,refresh:()=>load(false),get isOpen()';
  assert.equal(workspace.split(boundary).length,2,'Y3_ONE_ACTUAL_WORKSPACE_EXPORT');
  // Expose existing closures; do not replace the product adapter, command
  // builder, error handler, state transition, or DOM text rendering function.
  const executable=workspace.replace(boundary,'return {__y3:{state,requestPreview,attachDialog:value=>{dialog=value;}},configure,open,close,refresh:()=>load(false),get isOpen()');
  vm.runInContext(executable,c,{filename:'engineering-workspace.production.js'});
  vm.runInContext(fs.readFileSync(path.join(ROOT,'geometry-web/engineering-adapter.js'),'utf8'),c,{filename:'engineering-adapter.production.js'});
  const seam=c.EngineeringWorkspace.__y3;
  seam.attachDialog(dialog);
  Object.assign(seam.state,{section:'materials',context:{id:project.id,token:project.contextToken},
    snapshot:{revision:17,materials:[{id:'user-board',version:1,kind:'panel',name:'原板材',width:100,length:200}],methods:[],applications:[],placements:[],grids:[],timbers:[]},
    material:{mode:'version',base:{id:'user-board',version:1},type:'panel',name:'未提交的板材草稿',width:'110',length:'220',thickness:'6',source:'保留來源',note:'保留備註'}});
  return {c,seam,calls,node,project};
}

for(const [owner,label] of [
  ['framing-template','平釘天花骨架'],
  ['panel-fill-builder','建議角材'],
  ['timber-edit','角材編輯'],
  ['boundary-pair','兩支互頂壁邊材']
])test('Y3_UI_PENDING_'+owner+' keeps the draft and renders the owner and next action',async()=>{
  const reply={ok:false,code:'PENDING',pendingOwner:owner,error:'目前「'+label+'」有未完成的預覽；請回原操作確認或取消後，再預覽這次變更。'};
  const h=environment(reply),beforeDraft=plain(h.seam.state.material),beforeSnapshot=plain(h.seam.state.snapshot),beforeProject=plain(h.project);
  await h.seam.requestPreview();
  assert.equal(h.node('#ewStatus').textContent,reply.error,'Y3_PENDING_TEXT_REACHES_STATUS');
  assert.equal(h.node('#ewStatus').dataset.kind,'error','Y3_PENDING_IS_VISIBLE_ERROR');
  assert.equal(h.seam.state.preview,null,'Y3_REJECTED_PREVIEW_NEVER_CONFIRMABLE');
  assert.equal(h.node('#ewConfirm').disabled,true);
  assert.equal(h.node('#ewConfirm').hidden,true);
  assert.equal(h.seam.state.busy,false,'Y3_REJECTION_LEAVES_INPUT_USABLE');
  assert.equal(h.node('#ewPreview').disabled,false);
  assert.deepEqual(plain(h.seam.state.material),beforeDraft,'Y3_PENDING_PRESERVES_UNSENT_DRAFT');
  assert.deepEqual(plain(h.seam.state.snapshot),beforeSnapshot,'Y3_PENDING_DOES_NOT_REWRITE_NATIVE_READ');
  assert.deepEqual(plain(h.project),beforeProject,'Y3_PENDING_DOES_NOT_WRITE_PROJECT');
  assert.equal(h.calls.length,1,'Y3_NO_AUTO_CANCEL_CONFIRM_OR_RETRY');
  assert.equal(h.calls[0].url,'/engineering/preview');
  assert.equal(h.calls[0].body.expectedRevision,17);
  assert.equal(h.calls[0].body.operations[0].value.name,beforeDraft.name,'Y3_REAL_FORM_COMMAND_REACHED_TRANSPORT');
});

test('Y3_UI_PENDING writes native text as textContent without treating it as markup',async()=>{
  const reply={ok:false,code:'PENDING',pendingOwner:'framing-template',error:'骨架 <img src=x onerror=bad()> 待確認；請確認或取消。'};
  const h=environment(reply);await h.seam.requestPreview();
  assert.equal(h.node('#ewStatus').textContent,reply.error,'Y3_NATIVE_ERROR_IS_PLAIN_TEXT');
  assert.equal(h.node('#ewStatus').innerHTML,undefined,'Y3_NO_ERROR_HTML_INJECTION');
  assert.equal(h.calls.length,1);
});
