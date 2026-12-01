'use strict';
const fs=require('node:fs'), path=require('node:path'), Module=require('node:module'), crypto=require('node:crypto');
const root=process.cwd();
const steps=process.env.P73_CASE;
if(!['original','fixed','withdrawn','restored'].includes(steps))throw Error('P73_CASE');
const file=path.join(root,'geometry-web/grid_workspace_draft_test.js');
const original=fs.readFileSync(file,'utf8');
const sha=s=>crypto.createHash('sha256').update(s).digest('hex');
function single(s,old,after){
 if(s.split(old).length!==2)throw Error('P73_DIAG_PIN '+old);
 return s.replace(old,()=>after);
}
const originalWait="$('igVertex').options.length===5";
const fixedWait=originalWait+" && [...$('igVertex').options].some(o=>o.textContent.endsWith('(0, 600)'))";
const before="  await expectNativeDialog(()=>choose('#igBoundary','802'),{message:switchMessage,accept:true});await wait(";
const snapshot=String.raw`(function(selector){
 const options=[...$('igVertex').options].map(o=>[o.value,o.textContent]);
 const raw=ReferenceWorkspace.readGridDrafts().drafts.find(d=>d.draftId===$('infiniteGridWorkspace').dataset.draftId).rawForm;
 const grows=['Left','Right','Top','Bottom'].map(x=>$('igGrow'+x).value);
 return {selected:$('igBoundary').value,grows,oldVertexExists:!!document.querySelector(selector),oldVertexValue:document.querySelector(selector)?.value,
 saveEnabled:!document.querySelector('#projectBar [data-project-action="save"]').disabled,rawBoundary:raw.igBoundary,options,requests:window.__p73schedule.requests};
})`;
const install = "await eval_("+JSON.stringify("(()=>{\n const old=window.apiRequest;\n const s=window.__p73schedule={old,requests:[],release:null};\n window.apiRequest=async function(q,...args){\n  const r=await old(q,...args);\n  if(q!=='boundary 802')return r;\n  const row={query:q,fingerprint:r.geometryFingerprint,ok:r.ok,released:false};s.requests.push(row);\n  if(s.requests.length===1)await new Promise(resolve=>{s.release=resolve});\n  row.released=true;return r;\n };return true;\n})()")+");";
const observation=(tag)=>"console.log('P73_DIAG_"+tag+"',JSON.stringify({...await eval_("+JSON.stringify(snapshot)+"+'('+JSON.stringify(vertexSelector)+')'),worldUnchanged:(await dump())===baseline}));";
const prefix="await wait('typeof window.__p73schedule.release === \"function\"');"+observation('PENDING')+"globalThis.__p73Observe={n:0};";
const finish="  await discardDraft({message:discardMessage,accept:true});";
let body=single(original,before,"  "+install+"\n"+before.slice(0,-"await wait(".length)+prefix+"await wait(");
body=single(body,finish,"  "+observation('RESULT')+"\n"+finish);
const cleanTarget=(steps==='fixed'||steps==='restored')?single(original,originalWait,fixedWait):original;
if(steps==='fixed'||steps==='restored')body=single(body,originalWait,fixedWait);
console.log('P73_DIAG_SOURCE',JSON.stringify({stage:steps,baseline:sha(original),candidate:sha(cleanTarget),instrumented:sha(body)}));
const ev=require(path.join(root,'geometry-web/cdp_evaluation.js'));
const make=ev.createRetainedEvaluator;
ev.createRetainedEvaluator=(...a)=>{
 const plain=make(...a);
 return async(...params)=>{
  const value=await plain(...params), watch=globalThis.__p73Observe;
  if(watch){
   console.log('P73_DIAG_SAMPLE',JSON.stringify({n:++watch.n,expression:params[0],value}));
   if(watch.n===2){
    delete globalThis.__p73Observe;
    await plain('window.__p73schedule.release();true');
    console.log('P73_DIAG_RELEASE_AFTER_TWO_ORIGINAL_EVALUATIONS');
   }
  }
  return value;
 };
};
const plugin=new Module(file,module);
plugin.filename=file;plugin.paths=Module._nodeModulePaths(path.dirname(file));
plugin._compile(body,file);
require.cache[file]=plugin;

