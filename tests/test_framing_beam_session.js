'use strict';
// Host-protocol tests only. Native geometry and real UI are verified separately.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const F=require('../geometry-web/framing-recipes.js');
const {Session}=require('../geometry-web/framing-template-session.js');
const TEMPLATE={id:'flat-ceiling',version:7,policyFingerprint:'927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15'};
const clone=v=>structuredClone(v);
const SOURCES={panel:{id:'beam-board',version:1},threshold:{parameterId:90,fieldId:1},obstacles:['b20']};
function sourceRead(){return {ok:true,schema:'framing-template-read-result/7',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[3740,0],[3740,3301],[0,3301]],holes:0,placements:[{id:1,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...TEMPLATE,scope:'single-through-beam',defaults:{...F.DEFAULTS}},sources:{panels:[{id:'beam-board',version:1,name:'明選面材',kind:'panel',width:915,length:1830,thickness:'6'}],parameters:[{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension'}]}],beams:[{id:20,ref:'b20',axis:'x',world:{min:[0,1600,2400],max:[3740,1700,2700]}}]}};}
function candidate(){return {ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',template:clone(TEMPLATE),definitionFingerprint:'f'.repeat(64),token:41,valid:true,revision:'7',beam:{ref:'b20',world:{min:[0,1600,2400],max:[3740,1700,2700]},projectedRect:[0,1600,3740,1700],normalInterval:[-100,200],panelIntersects:true,timberIntersects:true,mode:'split',components:[[0,0,3740,1600],[0,1700,3740,3301]]},members:[{handle:'new:0',kind:'boundary',role:'boundary',rect:[0,0,3740,27],length:3740,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],sources:clone(SOURCES),supportComplete:true,support:[]}};}
async function ready(options={}){
  const state={revision:0,attachment:null,lease:null,token:null,commands:[],calls:[]};
  const host={getProjectState:()=>({contextToken:'project',revision:state.revision}),getEvidenceState:()=>({session:'browser-session'}),assertEditable(){},readFeatureAttachment:()=>state.attachment,setFeatureAttachment:(key,value)=>{state.attachment=clone(value);state.revision++;},beginTimberPreview:()=>{assert.equal(state.lease,null);return state.lease={owner:'host'};},bindTimberPreview:(lease,token)=>{assert.equal(lease,state.lease);state.token=token;},assertTimberPreview:(lease,token)=>{assert.equal(lease,state.lease);assert.equal(token,state.token);},finishTimberPreview:lease=>{assert.equal(lease,state.lease);state.lease=null;state.token=null;}};
  const transport={post:async(path,body)=>{state.calls.push([path,clone(body)]);return path.endsWith('/read')?clone(options.read||sourceRead()):clone(options.candidate||candidate());},command:async command=>{state.commands.push(command);return {ok:true,history_changed:command.startsWith('framing-template-confirm ')};}};
  const s=new Session({host,transport,boundaryId:1,template:TEMPLATE});
  await s.open();
  s.save(F.create('beam-recipe','明選樑與水平面',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},7));
  return {s,state,host};
}
test('W7_H01 explicit immutable v7 is available and old recipe bytes stay unchanged',()=>{
  assert.equal(F.availability({template:TEMPLATE}).canGenerate,true,'W7_TEMPLATE_V7_AVAILABLE');
  const old=[F.create('old1','第一片'),F.create('old2','第二片',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},2)],before=JSON.stringify(old);
  const r=F.create('new','樑片',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},7);
  assert.deepEqual(r.template,TEMPLATE);F.validate({schema:F.SCHEMA,recipes:[...old,r]});assert.equal(JSON.stringify(old),before);
  r.template.policyFingerprint='0'.repeat(64);assert.throws(()=>F.validateRecipe(r),/FT_RECIPE_POLICY/);
});
test('W7_H02 sources require an explicit beam choice, including explicit no-beam',async()=>{
  const {s}=await ready();
  for(const obstacles of [undefined,['c20'],['b999'],['b20','b20'],'b20']){
    const sources=clone(SOURCES);if(obstacles===undefined)delete sources.obstacles;else sources.obstacles=obstacles;
    assert.throws(()=>s.selectSource(1,{boundary:'rc',timber:'literal'},sources),/FT_BEAM_SOURCE_REQUIRED/,'W7_EXPLICIT_BEAM_SOURCE');
  }
  s.selectSource(1,{boundary:'rc',timber:'literal'},{...clone(SOURCES),obstacles:[]});assert.deepEqual(s.payload().sources.obstacles,[]);
});
test('W7_H03 exact typed source reaches native with its fixed version and no inferred depth',async()=>{
  const {s,state}=await ready();s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);assert.deepEqual(s.payload().sources,SOURCES,'W7_SOURCE_IDENTITY_TO_NATIVE');await s.preview();
  assert.deepEqual(state.calls[0][1],{schema:'framing-template-read/7',boundaryId:1,template:TEMPLATE});
  const request=state.calls.find(([path])=>path.endsWith('/preview'))[1];assert.deepEqual(request.sources,SOURCES,'W7_SOURCE_IDENTITY_TO_NATIVE');assert.deepEqual(request.parameters,F.DEFAULTS);assert.equal(Object.hasOwn(request.parameters,'beamDepth'),false);
  assert.equal(state.token,41);await s.cancel();assert.deepEqual(state.commands,['framing-template-cancel 41 '+'e'.repeat(64)]);assert.equal(state.lease,null);
});
test('W7_H04 native beam metadata is validated before selection',async()=>{
  for(const damage of [r=>delete r.sources.beams,r=>r.sources.beams.push(clone(r.sources.beams[0])),r=>r.sources.beams[0].ref='b99',r=>r.sources.beams[0].axis='diagonal',r=>r.sources.beams[0].world.min[2]=0.5,r=>r.sources.beams[0].world.max[2]=r.sources.beams[0].world.min[2]]){
    const read=sourceRead();damage(read);await assert.rejects(()=>ready({read}),/FT_READ_CONTRACT/,'W7_NATIVE_BEAM_METADATA_REQUIRED');
  }
});
test('W7_H05 a candidate with changed obstacle identity is cancelled before confirmation',async()=>{
  const bad=candidate();bad.preview.sources.obstacles=[];const {s,state}=await ready({candidate:bad});s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);
  await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/);assert.deepEqual(state.commands,['framing-template-cancel 41 '+'e'.repeat(64)]);assert.equal(state.lease,null);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
});
test('W7_H06 clear restore never requests generation or carries beam selection',async()=>{
  const {s,state}=await ready();s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);const before=JSON.stringify(state.attachment),calls=state.calls.length;
  s.restore();assert.equal(state.calls.length,calls);assert.equal(s.selectedSource,null);assert.equal(JSON.stringify(state.attachment),before);assert.equal(s.recipes[0].template.version,7);
});
test('W7_H07 native refusal releases the normal lease and preserves the saved recipe',async()=>{
  const {s,state}=await ready({candidate:{ok:false,code:'BEAM_LAYER_MISMATCH',error:'板層連續但木層相交；需另明選完成面高度。'}});s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);
  const before=JSON.stringify(state.attachment);await assert.rejects(()=>s.preview(),/BEAM_LAYER_MISMATCH/);assert.equal(state.lease,null);assert.equal(JSON.stringify(state.attachment),before);assert.deepEqual(state.commands,[]);
});
test('W7_H08 source revision changes prevent a previously valid candidate from confirming',async()=>{
  const {s,state}=await ready();s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);await s.preview();state.revision++;
  await assert.rejects(()=>s.confirm(),/FT_STALE/);assert.deepEqual(state.commands,[]);await s.cancel();assert.equal(state.lease,null);
});
test('W7_H09 contradictory native layer metadata is cancelled before confirmation',async()=>{
  for(const damage of [p=>p.beam.timberIntersects=false,p=>{p.beam.mode='clear';p.beam.components=[p.beam.components[0]];}]){
    const bad=candidate();damage(bad.preview);const {s,state}=await ready({candidate:bad});s.selectSource(1,{boundary:'rc',timber:'literal'},SOURCES);
    await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/,'W7_CONSISTENT_NATIVE_BEAM_LAYERS');
    assert.deepEqual(state.commands,['framing-template-cancel 41 '+'e'.repeat(64)]);assert.equal(state.lease,null);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
  }
});
