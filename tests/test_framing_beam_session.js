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
  host.prepareExternalPreview=async({kind,owner=null})=>{assert.equal(kind,'framing-template');assert.equal(owner,null);assert.equal(state.lease,null);};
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
test('W7_H10 dispatch is an explicit (id, version) table: unknown pairs are refused by name with zero requests and zero writes',async()=>{
  // L511-2：合流時配方登錄（#477／#478）可能先認得新模板，但 session 的讀取分派若只看版本數字，
  // flat-ceiling/3 會被送成 read/2、flat-ceiling-rbutt/1 會撞號成 read/1。這裡模擬「登錄已認得」，
  // 斷言 session 自己的 (id, version) 對照表仍具名拒絕，且不送任何原生請求、不寫專案。
  const recipesPath=require.resolve('../geometry-web/framing-recipes.js'),sessionPath=require.resolve('../geometry-web/framing-template-session.js');
  const unshipped=[{id:'flat-ceiling',version:3,policyFingerprint:'3'.repeat(64)},{id:'flat-ceiling-rbutt',version:1,policyFingerprint:'b'.repeat(64)}];
  const listed=t=>unshipped.some(u=>u.id===t?.id&&u.version===t?.version&&u.policyFingerprint===t?.policyFingerprint);
  const merged={...F,TEMPLATES:Object.freeze([...F.TEMPLATES,...unshipped]),availability:r=>listed(r?.template)?{canGenerate:true,reason:''}:F.availability(r)};
  const real=require.cache[recipesPath].exports;let Merged;
  try{require.cache[recipesPath].exports=merged;delete require.cache[sessionPath];Merged=require(sessionPath).Session;}
  finally{require.cache[recipesPath].exports=real;delete require.cache[sessionPath];}
  const outcomes=[];
  for(const template of unshipped){
    const state={writes:0,calls:[],commands:[],lease:null};
    const host={getProjectState:()=>({contextToken:'project',revision:0}),getEvidenceState:()=>({session:'browser-session'}),assertEditable(){},readFeatureAttachment:()=>null,setFeatureAttachment:()=>{state.writes++;},beginTimberPreview:()=>state.lease={owner:'host'},bindTimberPreview(){},assertTimberPreview(){},finishTimberPreview:()=>{state.lease=null;}};
    const transport={post:async(path,body)=>{state.calls.push([path,clone(body)]);return clone(sourceRead());},command:async command=>{state.commands.push(command);return {ok:true};}};
    const s=new Merged({host,transport,boundaryId:1,template:TEMPLATE});
    let error=null;try{await s.open(template);}catch(e){error=e;}
    outcomes.push({template,state,s,error});
  }
  const sent=outcomes.map(o=>o.template.id+'/'+o.template.version+'→'+(o.state.calls.map(c=>c[1].schema).join(',')||'none')+'→'+(o.error?.code||'accepted')).join('; ');
  for(const {template,state,s,error} of outcomes){
    const label=template.id+'/'+template.version+' ('+sent+')';
    assert.equal(error?.code,'FT_TEMPLATE_DISPATCH','W7_EXPLICIT_TEMPLATE_DISPATCH '+label+' '+JSON.stringify(state.calls.map(c=>c[1].schema)));
    assert.deepEqual(state.calls,[],'W7_EXPLICIT_TEMPLATE_DISPATCH_NO_REQUEST '+label);
    assert.equal(state.writes,0,'W7_EXPLICIT_TEMPLATE_DISPATCH_ZERO_WRITE '+label);
    assert.deepEqual(state.commands,[],'W7_EXPLICIT_TEMPLATE_DISPATCH_ZERO_WRITE '+label);
    assert.equal(state.lease,null);assert.deepEqual(s.template,TEMPLATE,'W7_EXPLICIT_TEMPLATE_DISPATCH_KEEPS_SESSION '+label);
  }
  // 已出貨的三組合仍由同一張表組出原 read 形狀。
  for(const [template,request] of [[F.TEMPLATE,{schema:'framing-template-read/1',boundaryId:1}],[F.POLICY_A_TEMPLATE,{schema:'framing-template-read/2',boundaryId:1,template:clone(F.POLICY_A_TEMPLATE)}],[TEMPLATE,{schema:'framing-template-read/7',boundaryId:1,template:clone(TEMPLATE)}]]){
    const calls=[],host={getProjectState:()=>({contextToken:'project',revision:0}),getEvidenceState:()=>({session:'browser-session'}),assertEditable(){},readFeatureAttachment:()=>null,setFeatureAttachment(){}};
    const s=new Merged({host,transport:{post:async(path,body)=>{calls.push(clone(body));return {ok:false,code:'STOP',error:'stop'};}},boundaryId:1,template});
    await assert.rejects(()=>s.open(),/STOP/);assert.deepEqual(calls,[request],'W7_SHIPPED_READ_SHAPES '+template.version);
  }
});
test('W7_H11 a bare legacy version keeps naming its shipped template when another id reuses the number',()=>{
  // 預審 7252042851 必修 1：#478 的 flat-ceiling-rbutt/1 加入後，裸數字 1 不得因「版本號不再唯一」而拒絕既有 flat-ceiling/1。
  assert.equal(typeof F.resolveTemplate,'function','W7_LEGACY_VERSION_TABLE: recipes must expose the explicit resolver');
  // H2 已正式登錄 R-butt/1；假資料使用測試專用身分，維持「另一 id 重用 1」與未列入表時拒絕的原斷言。
  const rbutt=Object.freeze({id:'test-unregistered-rbutt',version:1,policyFingerprint:'a'.repeat(64)}),table=[...F.TEMPLATES,rbutt];
  for(const [bare,shipped] of [[1,F.TEMPLATE],[2,F.POLICY_A_TEMPLATE],[7,F.TEMPLATE_V7]]){
    assert.equal(F.resolveTemplate(bare,table),shipped,'W7_LEGACY_VERSION_TABLE '+bare);
    assert.equal(F.resolveTemplate(bare),shipped,'W7_LEGACY_VERSION_TABLE default '+bare);
  }
  assert.equal(F.resolveTemplate({id:'test-unregistered-rbutt',version:1},table),rbutt,'W7_EXPLICIT_PAIR_SELECTS_NEW_TEMPLATE');
  assert.equal(F.resolveTemplate({id:'flat-ceiling',version:1},table),F.TEMPLATE,'W7_EXPLICIT_PAIR_SELECTS_SHIPPED_TEMPLATE');
  for(const unknown of [3,0,'1',null,{id:'flat-ceiling',version:999},{id:'test-unregistered-rbutt',version:1}])
    assert.equal(F.resolveTemplate(unknown,unknown===3?table:undefined),null,'W7_UNLISTED_TEMPLATE_IS_NOT_GUESSED '+JSON.stringify(unknown));
  const bytes=v=>JSON.stringify(v);
  assert.equal(bytes(F.create('r','n')),bytes(F.create('r','n',undefined,undefined,1)),'W7_LEGACY_CREATE_BYTES');
  assert.equal(bytes(F.create('r','n').template),bytes(F.TEMPLATE),'W7_LEGACY_CREATE_BYTES');
  assert.throws(()=>F.create('r','n',undefined,undefined,3),/FT_GENERATOR_UNAVAILABLE/,'W7_UNLISTED_TEMPLATE_IS_NOT_GUESSED');
});
