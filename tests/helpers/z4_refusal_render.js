'use strict';
/* Receives genuine bridge replies from test_refusal_diagnostics.py. This runs
 * the shipped renderers in the repository's finite DOM, not a browser, HTTP
 * server, native substitute, or standalone formatter test. */
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {createDOM}=require('../_model_update_dom.js');
const root=process.env.GEOMETRY_Z4_UI_ROOT||path.resolve(__dirname,'../..');

function environment(){
  const {document,Element}=createDOM(),match=Element.prototype.matches;
  Element.prototype.matches=function(selector){return selector.split(',').some(part=>match.call(this,part.trim()));};
  document.addEventListener=()=>{};
  document.querySelector=selector=>document.body.querySelector(selector);
  const button=document.createElement('button');button.id='btnDatums';document.body.append(button);
  const env={document,console,structuredClone,setTimeout,clearTimeout,Map,Set,BigInt,
    GeometryProject:require(path.join(root,'geometry-web/project-store.js'))};
  env.window=env;vm.createContext(env);
  const load=file=>vm.runInContext(fs.readFileSync(path.join(root,'geometry-web',file),'utf8'),env,
    {filename:file,timeout:2000});
  // Base main must reach the named MESSAGE assertions through its original
  // renderer. A missing proposed P module must never become an import error.
  if(fs.existsSync(path.join(root,'geometry-web/refusal-messages.js')))load('refusal-messages.js');
  load('reference-ui.js');load('grid-rule-lines.js');
  return {env,document};
}

function primaryText(node){
  if(node.tagName==='DETAILS'||node.hidden)return '';
  return node._text+node.children.map(primaryText).join('\n');
}

async function previewResult(input,{env,document}){
  const before=JSON.stringify(input.reply),calls=[];
  const adapter={cancel:async token=>{calls.push({action:'cancel',token});return {ok:true};},
    confirm:async token=>{calls.push({action:'confirm',token});return {ok:true};}};
  const pending=env.confirmReferenceImpact(input.reply.preview,adapter);
  const dialog=document.body.descendants().find(node=>node.tagName==='DIALOG'&&node.open);
  assert(dialog,'the actual reference impact renderer must open its dialog');
  const apply=document.getElementById('impact-confirm'),cancel=document.getElementById('impact-cancel');
  const shown={primary:dialog.descendants().filter(node=>(node.className||'').split(/\s+/).includes('impact-violation'))
      .map(primaryText).join('\n'),allText:dialog.textContent,
    confirmDisabled:apply.disabled,cancelText:cancel.textContent,cancelFocused:document.activeElement===cancel};
  // A detached disabled handler must still reject confirmation.
  await apply.onclick();assert.deepEqual(calls,[],'invalid candidate must not invoke any confirmation');
  await cancel.onclick();shown.cancelResult=await pending;
  shown.calls=calls.slice();shown.dialogRemoved=!document.body.descendants().includes(dialog);
  shown.replyUnchanged=JSON.stringify(input.reply)===before;
  if(input.recovery){
    const validPending=env.confirmReferenceImpact(input.recovery.preview,adapter);
    const validDialog=document.body.descendants().find(node=>node.tagName==='DIALOG'&&node.open);
    assert(validDialog,'a corrected native preview must reopen the actual dialog');
    const validApply=document.getElementById('impact-confirm');
    shown.recoveryEnabled=!validApply.disabled;
    assert(shown.recoveryEnabled,'valid corrected candidate must be confirmable after returning to edit');
    await validApply.onclick();shown.recoveryResult=await validPending;
    shown.recoveryCalls=calls.slice(shown.calls.length);
    shown.recoveryDialogRemoved=!document.body.descendants().includes(validDialog);
  }
  return shown;
}

function queryResult(input,{env}){
  const before=JSON.stringify(input.reply);let message;
  try{env.GridRuleLines.rows(input.reply,input.target);}catch(error){message=error.message;}
  assert.equal(typeof message,'string','the actual rows consumer must reject the real failed native query');
  const result={primary:message,allText:message,replyUnchanged:JSON.stringify(input.reply)===before};
  if(input.recovery){
    const rows=env.GridRuleLines.rows(input.recovery,input.recoveryTarget);
    result.recoveryRows=rows.length;
    result.recoveryReadOnly=input.recovery.ok===true;
  }
  return result;
}

(async()=>{
  const input=JSON.parse(fs.readFileSync(0,'utf8')),fixture=environment();
  const result=input.reply.preview?await previewResult(input,fixture):queryResult(input,fixture);
  process.stdout.write(JSON.stringify(result)+'\n');
})().catch(error=>{process.stderr.write(error.stack+'\n');process.exitCode=1;});
