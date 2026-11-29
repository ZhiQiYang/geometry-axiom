'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path');
const ROOT=process.env.GEOMETRY_R03_BEAM_LOW_ROOT||path.resolve(__dirname,'..');
const F=require(path.join(ROOT,'geometry-web/framing-recipes.js'));
const S=require(path.join(ROOT,'geometry-web/framing-template-session.js'));
const HASH='a'.repeat(64),FP='b'.repeat(64);

function host(){
  let attachment=null;const calls={writes:0,leases:0,binds:0,finishes:0};
  return {calls,
    getProjectState:()=>({contextToken:'ctx',revision:'5'}),
    getEvidenceState:()=>({session:'session-1'}),
    readFeatureAttachment:()=>attachment,
    setFeatureAttachment:(_kind,value)=>{attachment=JSON.parse(JSON.stringify(value));calls.writes++;},
    assertEditable:()=>{},
    beginTimberPreview:()=>{calls.leases++;return {id:calls.leases};},
    finishTimberPreview:()=>{calls.finishes++;},
    bindTimberPreview:()=>{calls.binds++;},
    assertTimberPreview:()=>{},
  };
}
function readResult(){return {
  ok:true,schema:'framing-template-read-result/1',revision:'5',contextKey:HASH,definitionFingerprint:FP,
  source:{boundaryId:7,outer:[[0,0],[3000,0],[3000,400],[0,400]],holes:0,placements:[{id:9,frame:{origin:[0,0,2400],u:'+x',v:'+y'}}]},
  generator:{id:'flat-ceiling-beam-low',version:1,policyFingerprint:'4f1114c5dddc8c585fdab64e8c43e31fd6a7003ad897f3a5845dd9351f54339e',scope:'single-explicit-beam-soffit',defaults:{...F.DEFAULTS}},
  sources:{panels:[{id:'panel',version:1,kind:'panel',name:'6 mm',width:915,length:1830,thickness:6}],parameters:[{id:1,name:'X',fields:[{id:1,type:'dimension'}]}],beams:[{id:3,ref:'b3',axis:'x',world:{min:[0,0,2439],max:[3000,400,2700]}}]},
};}
function previewResult(q0=39,relation='soffit-contact'){
  return {ok:true,ownerKey:'c'.repeat(64),preview:{schema:'framing-template-preview/1',token:11,valid:true,revision:'5',
    members:[{handle:'new:0',kind:'boundary',role:'boundary',rect:[0,0,27,400],length:400,A:27,B:33}],
    seams:{u:[],v:[]},marks:[],sources:{panel:{id:'panel',version:1},threshold:{parameterId:1,fieldId:1},obstacles:['b3']},
    definitionChain:[...S.DEFINITION_CHAIN],supportComplete:true,support:[],
    template:{...F.TEMPLATE_BEAM_LOW},definitionFingerprint:'d'.repeat(64),
    beam:{ref:'b3',world:{min:[0,0,2439],max:[3000,400,2700]},projectedRect:[0,0,3000,400],normalInterval:[q0,300],panelIntersects:false,timberIntersects:false,mode:'low',relation,components:[[0,0,3000,400]]}
  }};
}
function transport(preview=previewResult()){
  const calls=[];return {calls,
    post:async(path,body)=>{calls.push({path,body});return path.endsWith('/read')?readResult():preview;},
    command:async command=>{calls.push({command});return {ok:true,cancelled:true,history_changed:false,revision:'5'};}
  };
}
async function prepared(preview=previewResult()){
  assert.ok(F.TEMPLATE_BEAM_LOW,'R03_BEAM_LOW_EXPLICIT_TEMPLATE_AVAILABLE');
  assert.equal(F.resolveTemplate(1),F.TEMPLATE,'R03_BEAM_LOW_BARE_ONE_STAYS_OLD_TEMPLATE');
  assert.equal(F.resolveTemplate({id:'flat-ceiling-beam-low',version:1}),F.TEMPLATE_BEAM_LOW,'R03_BEAM_LOW_PAIR_DISPATCH');
  const h=host(),t=transport(preview),s=new S.Session({host:h,transport:t,boundaryId:7,template:F.TEMPLATE_BEAM_LOW});
  await s.open();
  assert.deepEqual(t.calls[0].body.template,F.TEMPLATE_BEAM_LOW,'R03_BEAM_LOW_READ_SENDS_ID_AND_VERSION');
  const recipe=F.create('low-one','樑下低面',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},F.TEMPLATE_BEAM_LOW);
  s.save(recipe);
  return {h,t,s,recipe};
}

test('R03_BEAM_LOW_EXPLICIT_PAIR_AND_REQUIRED_BEAM',async()=>{
  const {s}=await prepared();
  assert.throws(()=>s.selectSource(9,{boundary:'rc',timber:'literal'},{panel:{id:'panel',version:1},threshold:{parameterId:1,fieldId:1},obstacles:[]}),
    error=>error.code==='FT_BEAM_SOURCE_REQUIRED','R03_BEAM_LOW_EMPTY_BEAM_REJECTED');
  s.selectSource(9,{boundary:'rc',timber:'literal'},{panel:{id:'panel',version:1},threshold:{parameterId:1,fieldId:1},obstacles:['b3']});
  assert.equal(s.payload().template.id,'flat-ceiling-beam-low');
});

test('R03_BEAM_LOW_SESSION_PREVIEW_CANCEL_ZERO_WRITE',async()=>{
  const {h,t,s}=await prepared();
  s.selectSource(9,{boundary:'rc',timber:'literal'},{panel:{id:'panel',version:1},threshold:{parameterId:1,fieldId:1},obstacles:['b3']});
  const writes=h.calls.writes,candidate=await s.preview();
  assert.equal(candidate.beam.mode,'low','R03_BEAM_LOW_CANDIDATE_MODE');
  assert.equal(candidate.beam.relation,'soffit-contact','R03_BEAM_LOW_CANDIDATE_RELATION');
  assert.equal(s.phase,'confirmable');
  await s.cancel();
  assert.equal(h.calls.writes,writes,'R03_BEAM_LOW_CANCEL_ZERO_PROJECT_WRITE');
  assert.equal(t.calls.filter(row=>row.command?.startsWith('framing-template-cancel ')).length,1,'R03_BEAM_LOW_CANCEL_EXACTLY_ONCE');
});

test('R03_BEAM_LOW_SESSION_REJECTS_ONE_MM_GAP_AND_WRONG_RELATION',async()=>{
  for(const [preview,marker] of [[previewResult(40),'R03_BEAM_LOW_ONE_MM_GAP'],[previewResult(39,'guessed'),'R03_BEAM_LOW_RELATION_PIN']]){
    const {h,t,s}=await prepared(preview);s.selectSource(9,{boundary:'rc',timber:'literal'},{panel:{id:'panel',version:1},threshold:{parameterId:1,fieldId:1},obstacles:['b3']});
    const writes=h.calls.writes;
    await assert.rejects(()=>s.preview(),error=>error.code==='FT_PREVIEW_CONTRACT',marker);
    assert.equal(h.calls.writes,writes,marker+'_ZERO_WRITE');
    assert.equal(t.calls.filter(row=>row.command?.startsWith('framing-template-cancel ')).length,1,marker+'_CANCELS_NATIVE');
  }
});
