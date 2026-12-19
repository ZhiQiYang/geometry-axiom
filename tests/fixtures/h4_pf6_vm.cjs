'use strict';
// Actual host and shipping App POST/receipt functions. Reply fixtures are used
// only by the handoff contract suite; the native suite supplies its live bridge.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {fixture}=require('./reference_workspace_vm.cjs');
const ROOT=path.resolve(__dirname,'../..');
const clone=v=>JSON.parse(JSON.stringify(v));
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function sessionModule(){
  const name=process.env.GEOMETRY_TEST_PF6_SESSION||path.join(ROOT,'geometry-web/panel-fill-builder-session.js');
  assert.ok(fs.existsSync(name),'H4_PF6_SESSION_ENTRY_REQUIRED');return require(name);
}
function shipping(env){
  const source=fs.readFileSync(process.env.GEOMETRY_TEST_APP||path.join(ROOT,'geometry-web/app.js'),'utf8');
  const names=['checkApiSession','readApiReceipt','panelFillBuilderPost','recoverApiResults','apiRequest'];
  const parts=names.map(name=>{const match=source.match(new RegExp('^(?:async )?function '+name+'\\([\\s\\S]*?\\n}', 'm'));assert.ok(match,'H4_PF6_SHIPPING_FUNCTION_REQUIRED '+name);return match[0];});
  Object.assign(env,{performance,pendingApiResults:new Map(),pendingApiSessions:new Map(),acknowledgedApiResults:new Set(),pendingAssemblyConfirmations:new Map(),apiRecoveryNeedsAbort:false,
    connectionFailed(message){env.connection.phase='error';env.connection.error=message;env.window.PanelFillBuilderWorkspace?.invalidate(message);}});
  vm.runInNewContext(parts.join('\n')+'\nglobalThis.shipping={panelFillBuilderPost,recoverApiResults,apiRequest};',env);
  return env.shipping;
}
async function host(){const f=await fixture({session:'h4-pf6-service'});f.env.ReferenceWorkspace=f.w;f.w.observeNativeRevision({revision:'12'});return f;}
function connect(f,s){
  f.env.window.PanelFillBuilderWorkspace={invalidate:reason=>s.invalidate(reason),
    settleRecovered:(cmd,result,origin)=>/^pf6-(suggest|select) /.test(cmd)?s.settlePreviewReceipt(cmd,result,origin):s.settleRecovered(cmd,result,origin),
    isRecoveryCancel:cmd=>s.cleanupToken!==null&&cmd==='pf6-cancel '+s.cleanupToken&&s.owner.session===f.env.connection.session};
}
module.exports={ROOT,assert,fs,path,vm,clone,deferred,tick,sessionModule,shipping,host,connect};
