'use strict';
// Host protocol only. Native geometry is checked by test_x1_existing_fill.py.
const {test}=require('node:test'),assert=require('node:assert/strict');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const F=require('../geometry-web/framing-recipes.js');
const {Session}=require('../geometry-web/framing-template-session.js');
const existing={fillId:9,hostId:12,gridId:14};
const sources={panel:{id:'x1-board',version:1},threshold:{parameterId:90,fieldId:1}};
function read(){return {ok:true,schema:'framing-template-read-result/1',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[3740,0],[3740,2000],[0,2000]],holes:0,placements:[{id:1,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}],existing:[{...existing,on:1,sources:structuredClone(sources)}]},generator:{...F.TEMPLATE,scope:'rectangle-common-policy',defaults:{...F.DEFAULTS}},sources:{panels:[{id:'x1-board',version:1,name:'X1',kind:'panel',width:915,length:1830,thickness:'6'}],parameters:[{id:90,name:'X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}]}};}
function candidate(){return {ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',token:41,valid:true,revision:'7',members:[{kind:'boundary',role:'boundary',rect:[0,0,27,2000],length:2000,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],sources:structuredClone(sources),existing:{...existing},supportComplete:true,support:[]}};}
async function ready(reply=candidate()){
 const f=await fixture(),calls=[];f.env.connection.session='x1-session';
 const transport={post:async(url,body)=>{calls.push([url,structuredClone(body)]);return url.endsWith('/read')?read():reply;},command:async command=>{calls.push([command]);return {ok:true,history_changed:false};}};
 const s=new Session({host:f.w,transport,boundaryId:1});await s.open();s.save(F.create('x1','既有鋪排接框架'));return {...f,s,calls};
}
test('X1_HOST_EXPLICIT_CHAIN payload uses exact selected triple without saving it into recipe',async()=>{
 const {s,w,calls}=await ready();s.selectSource(1,{boundary:'rc',timber:'literal'},sources,existing);
 assert.deepEqual(s.payload().existing,existing,'X1_HOST_PASSES_CHAIN');const saved=structuredClone(w.readFeatureAttachment(F.KIND));
 await s.preview();assert.deepEqual(calls.find(([url])=>url.endsWith('/preview'))[1].existing,existing);await s.cancel();
 assert.deepEqual(w.readFeatureAttachment(F.KIND),saved,'X1_CHAIN_NOT_RECIPE');assert.equal(JSON.stringify(saved).includes('hostId'),false);
 await s.open();s.select('x1');assert.equal(s.selectedSource,null,'X1_REOPEN_NO_AUTO_BIND');assert.throws(()=>s.payload(),/FT_SOURCE_REQUIRED/);
});
test('X1_HOST_FORGED_CHAIN rejects ids or source references absent from the explicit read',async()=>{
 const {s,calls}=await ready();
 for(const changed of [{...existing,fillId:15},{...existing,hostId:1},{...existing,gridId:99},{...existing,extra:1}])
  assert.throws(()=>s.selectSource(1,{boundary:'rc',timber:'literal'},sources,changed),/FT_EXISTING_SOURCE_REQUIRED/,'X1_HOST_NO_RETARGET');
 assert.equal(calls.filter(([url])=>url.endsWith('/preview')).length,0);
});
test('X1_HOST_ECHO_CHAIN a missing or substituted native chain is cancelled and never confirmable',async()=>{
 for(const change of [p=>delete p.existing,p=>p.existing.hostId=99]){
  const reply=candidate();change(reply.preview);const {s,calls}=await ready(reply);
  s.selectSource(1,{boundary:'rc',timber:'literal'},sources,existing);
  await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/,'X1_NATIVE_CHAIN_ACK_REQUIRED');
  assert.ok(calls.some(([cmd])=>cmd==='framing-template-cancel 41 '+'e'.repeat(64)));
  await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
 }
});
test('X1_HOST_CREATE_PATH stays explicit and rejects a surprise reuse response',async()=>{
 const {s}=await ready();s.selectSource(1,{boundary:'rc',timber:'literal'},sources);
 assert.equal(Object.hasOwn(s.payload(),'existing'),false,'X1_OLD_PAYLOAD_UNCHANGED');
 await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/,'X1_NO_UNREQUESTED_REUSE');
});
test('X1_HOST_REUSE_ONLY_FOR_RECTANGLE_PROFILES the beam template never takes or validates an existing chain',async()=>{
 // Merge with W7 (#511): reuse is part of the complete template dispatch, /1 and /2 only.
 // H2-01 (#566) dispatches on the complete immutable identity (id, version, policyFingerprint)
 // (R<FT1>); identities come from the product's shipped table, never a copy in this test.
 const S=require('../geometry-web/framing-template-session.js'),v=version=>F.resolveTemplate({id:'flat-ceiling',version});
 assert.deepEqual([1,2,7].map(n=>S.profile(v(n)).reuse),[true,true,false],'X1_BEAM_PROFILE_HAS_NO_REUSE');
 const {s}=await ready();s.template={...v(7)};
 s.readResult={...read(),generator:{...v(7),scope:'single-through-beam',defaults:{...F.DEFAULTS}},sources:{...read().sources,beams:[]}};
 assert.equal(s.validateRead({...s.readResult,schema:'framing-template-read-result/7'}),false,'X1_BEAM_READ_WITH_EXISTING_REJECTED');
 const createRead={...structuredClone(s.readResult),schema:'framing-template-read-result/7'};delete createRead.source.existing;
 assert.equal(s.validateRead(createRead),true,'X1_BEAM_READ_WITHOUT_EXISTING_VALID');
 assert.throws(()=>s.selectSource(1,{boundary:'rc',timber:'literal'},{...sources,obstacles:[]},existing),/FT_EXISTING_SOURCE_REQUIRED/,'X1_BEAM_SELECT_REFUSES_EXISTING');
 assert.equal(s.selectedSource,null);
 // Negative control: an incomplete identity or a forged fingerprint is refused by name, before any reuse decision.
 const forged='f'.repeat(64);
 for(const n of [1,2,7]){
  assert.notEqual(v(n).policyFingerprint,forged);
  for(const bad of [{id:'flat-ceiling',version:n},{...v(n),policyFingerprint:forged}]){
   assert.throws(()=>S.profile(bad),/FT_TEMPLATE_DISPATCH/,'X1_INCOMPLETE_OR_FORGED_IDENTITY_REFUSED');
   s.template=bad;
   assert.throws(()=>s.validateRead({...s.readResult,schema:'framing-template-read-result/'+n}),/FT_TEMPLATE_DISPATCH/,'X1_FORGED_READ_REFUSED');
   assert.throws(()=>s.selectSource(1,{boundary:'rc',timber:'literal'},sources,existing),/FT_TEMPLATE_DISPATCH/,'X1_FORGED_SELECT_REFUSED');
   assert.equal(s.selectedSource,null);
  }
 }
});
