'use strict';
// H2 R-butt host proof: controlled native protocol replies, real Session,
// project attachment/history and ZIP. Native geometry has its own 15 gates.
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js'),F=P.Features.Framing;
const {Session}=require('../geometry-web/framing-template-session.js');
const TEMPLATE={id:'flat-ceiling-rbutt',version:1,policyFingerprint:'2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7'};
const OLD={id:'flat-ceiling',version:1,policyFingerprint:'21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'};
const SCOPE='rectangle-rc-parallel-rbutt-no-retreat';
const OUTER=[[0,0],[3709,0],[3709,2000],[0,2000]];
const SCENE='boundary 1 outline 0,0 3709,0 3709,2000 0,2000\nplacement 2 on boundary 1 origin 0 0 2500 u +x v +y\n';
const SOURCES={panel:{id:'r03r-board',version:1},threshold:{parameterId:90,fieldId:1}},clone=structuredClone;
function available(){assert.equal(F.availability({template:TEMPLATE}).canGenerate,true,'R03R_HOST_REGISTERED');}
function recipe(){available();return F.create('rbutt-one','明選沿 RC 對接',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},TEMPLATE);}
function read(){return {ok:true,schema:'framing-template-read-result/2',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:clone(OUTER),holes:0,placements:[{id:2,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...TEMPLATE,scope:SCOPE,defaults:{...F.DEFAULTS}},sources:{panels:[{id:'r03r-board',version:1,name:'明選試驗板材',kind:'panel',width:915,length:1830,thickness:'6',fingerprint:'a'.repeat(64)}],parameters:[{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}]}};}
function candidate(){return {ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',template:clone(TEMPLATE),definitionFingerprint:'f'.repeat(64),token:51,valid:true,revision:'7',members:[{handle:'new:0',kind:'boundary',role:'boundary',rect:[0,0,3709,27],length:3709,A:27,B:33}],seams:{u:[3667],v:[1831]},marks:[394],definitionChain:['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],sources:clone(SOURCES),supportComplete:true,support:[],rbuttShifts:[{axis:'u',k:3,seamCenter:3667,shift:1,guideId:100}],panelLayout:{tileCount:10,fragmentCount:10,tiles:[]}}};}
async function ready(options={}){
  available();const f=await fixture(),calls=[],state={world:SCENE,commits:0,reads:0,previews:0};f.env.connection.session='r03r-session';
  const transport={post:async(url,body)=>{calls.push([url,clone(body)]);if(url.endsWith('/read')){state.reads++;return options.read?options.read():read();}state.previews++;return options.preview?options.preview():candidate();},command:async command=>{
    calls.push([command]);let result={ok:true,history_changed:false};if(command.startsWith('framing-template-confirm ')){state.commits++;state.world+='spec confirmed_rbutt 1\n';result={ok:true,history_changed:true};const stamp=f.w.beginTimberConfirmation(command.split(' ')[1],command);f.w.observe(command,result);f.w.finishAssemblyConfirmation(stamp);}return result;
  }};
  const s=new Session({host:f.w,transport,boundaryId:1,template:TEMPLATE});await s.open();s.save(recipe());s.selectSource(2,{boundary:'rc',timber:'literal'},SOURCES);return {...f,s,calls,state,transport};
}
test('R03R_HOST_REGISTERED keeps the complete tuple distinct from flat-ceiling/1',()=>{
  available();assert.deepEqual(recipe().template,TEMPLATE);assert.deepEqual(F.resolveTemplate(1),OLD);assert.equal(F.resolveTemplate({id:'flat-ceiling-rbutt',version:2}),null);
  assert.deepEqual(F.PROFILES['flat-ceiling-rbutt/1'],{enabled:true,readVersion:2,generator:'rbutt',reuse:false,scope:SCOPE,readTemplate:true,versionedPreview:true,beam:false,ready:F.PROFILES['flat-ceiling-rbutt/1'].ready});
  assert.throws(()=>F.validateRecipe({...recipe(),template:{...TEMPLATE,policyFingerprint:'0'.repeat(64)}}),/FT_RECIPE_POLICY/);
});
test('R03R_HOST_READ_2 uses the versioned read/2 schema for the R-butt/1 identity',async()=>{
  const {s,calls}=await ready();assert.deepEqual(calls[0],['/framing-template/read',{schema:'framing-template-read/2',boundaryId:1,template:TEMPLATE}],'R03R_HOST_READ_2');
  for(const alter of [r=>r.schema='framing-template-read-result/1',r=>r.generator={...r.generator,...OLD},r=>r.generator.scope='rectangle-common-policy',r=>r.contextKey='bad']){const r=read();alter(r);assert.equal(s.validateRead(r),false,'R03R_HOST_READ_EXACT_TUPLE');}
  const l=read();l.source.outer=[[0,0],[3709,0],[3709,1000],[2000,1000],[2000,2000],[0,2000]];assert.equal(s.validateRead(l),false,'R03R_HOST_RECTANGLE_ONLY');const hole=read();hole.source.holes=1;assert.equal(s.validateRead(hole),false,'R03R_HOST_NO_HOLES');
  for(const packet of [l,hole]){const f=await fixture(),calls=[],history=f.w.history.undo.slice(),source=new Session({host:f.w,transport:{post:async(url)=>{calls.push(url);return packet;}},boundaryId:1,template:TEMPLATE});await assert.rejects(()=>source.open(),/UNSUPPORTED_SCOPE/,'R03R_HOST_SCOPE_REASON');assert.deepEqual(calls,['/framing-template/read']);assert.deepEqual(f.w.history.undo,history);assert.equal(source.candidate,null);}
  const damaged=clone(l);damaged.schema='framing-template-read-result/1';const f=await fixture(),broken=new Session({host:f.w,transport:{post:async()=>damaged},boundaryId:1,template:TEMPLATE});await assert.rejects(()=>broken.open(),/FT_READ_CONTRACT/,'R03R_HOST_DAMAGED_READ_CONTRACT');
});
test('R03R_HOST_INTENT saves source-free intent and requires explicit choices after reload',async()=>{
  const {s,w,state}=await ready();const r=w.readFeatureAttachment(F.KIND).recipes[0];assert.deepEqual(Object.keys(r),['id','name','template','defaults','preference','sourceSlots','sourceHints']);assert.equal(state.world,SCENE);
  for(const key of ['rbuttShifts','members','panelLayout','searchTrace','token'])assert.throws(()=>F.validateRecipe({...r,[key]:[]}),/FT_RECIPE_FIELDS/);
  await s.open();s.select(r.id);await assert.rejects(()=>s.preview(),/FT_SOURCE_REQUIRED/);assert.equal(state.previews,0);assert.equal(state.commits,0);
});
test('R03R_HOST_PREVIEW pins the R-butt identity, seal and returned relocation records',async()=>{
  const {s,calls}=await ready();const p=await s.preview();assert.deepEqual(calls.find(([url])=>url==='/framing-template/preview')[1].template,TEMPLATE);assert.deepEqual(p.rbuttShifts,candidate().preview.rbuttShifts);await s.cancel();
  for(const alter of [p=>p.template=clone(OLD),p=>delete p.definitionFingerprint,p=>p.supportComplete=false,p=>delete p.rbuttShifts,p=>p.rbuttShifts[0].shift=0,p=>p.rbuttShifts[0].guideId=-1,p=>p.rbuttShifts[0].axis='z',p=>p.panelLayout=null]){const value=candidate();alter(value.preview);const {s,state,calls}=await ready({preview:()=>value});await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/,'R03R_HOST_PREVIEW_CONTRACT');assert.equal(state.commits,0);assert.ok(calls.some(([cmd])=>cmd==='framing-template-cancel 51 '+'e'.repeat(64)));}
});
test('R03R_HOST_CANCEL_ZERO preserves World, attachments and exact history entries',async()=>{
  const {s,w,state,calls}=await ready(),before={world:state.world,attachment:clone(w.context().featureAttachments),revision:w.getProjectState().revision,undo:w.history.undo.slice(),redo:w.history.redo.slice(),frame:w.history.frame};await s.preview();await s.cancel();
  assert.equal(state.world,before.world);assert.deepEqual(w.context().featureAttachments,before.attachment);assert.equal(w.getProjectState().revision,before.revision);assert.deepEqual(w.history.undo,before.undo);assert.deepEqual(w.history.redo,before.redo);assert.equal(w.history.frame,before.frame);assert.equal(state.commits,0);assert.ok(calls.some(([cmd])=>cmd==='framing-template-cancel 51 '+'e'.repeat(64)));
});
test('R03R_HOST_CONFIRM_ONE confirms the sealed candidate once without another search',async()=>{
  const {s,w,state,calls}=await ready(),before=w.history.undo.slice();await s.preview();const searches=state.previews;await s.confirm();assert.equal(state.previews,searches);assert.equal(state.commits,1);assert.equal(w.history.undo.length,before.length+1);assert.deepEqual(w.history.undo.slice(0,-1),before);assert.equal(w.history.undo.at(-1).kind,'core');assert.deepEqual(calls.filter(([cmd])=>cmd.startsWith('framing-template-confirm ')),[['framing-template-confirm 51 '+'e'.repeat(64)]]);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
});
test('R03R_HOST_REJECT_ZERO retains native scope, policy, capacity and stale refusal',async()=>{
  for(const code of ['UNSUPPORTED_SCOPE','POLICY_RULE_CONFLICT','CAPACITY','NATIVE_INVALID']){const {s,w,state}=await ready({preview:()=>({ok:false,code,error:'具名拒絕 '+code})}),before=w.history.undo.slice();await assert.rejects(()=>s.preview(),new RegExp(code));assert.equal(state.world,SCENE);assert.deepEqual(w.history.undo,before);assert.equal(state.commits,0);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);}
  const {s,w,state}=await ready();await s.preview();w.observe('line spec changed_source 1',{ok:true,history_changed:true});await assert.rejects(()=>s.confirm(),/FT_STALE/);assert.equal(state.commits,0);await s.cancel();
});
test('R03R_HOST_COLD_ZIP restores exact project intent and ordinary World without search',async()=>{
  const {s,w,state,transport}=await ready();await s.preview();await s.confirm();const saved=clone(w.context().featureAttachments),packed=await P.pack(state.world,{format:P.FORMAT,projectId:'r03r-cold',name:'R03R',sceneHash:'0'.repeat(64),sources:[],faces:[],featureAttachments:{schema:P.Features.SCHEMA,records:saved}},new Map(),zip),opened=await P.unpack(packed,zip),cold=await fixture();cold.w.context().featureAttachments=clone(opened.manifest.featureAttachments.records);
  const restored=new Session({host:cold.w,transport,boundaryId:1,template:TEMPLATE}),before={reads:state.reads,previews:state.previews,history:cold.w.history.undo.slice()};restored.restore();assert.equal(state.reads,before.reads);assert.equal(state.previews,before.previews);assert.equal(opened.scene,state.world);assert.deepEqual(opened.manifest.featureAttachments.records,saved);assert.deepEqual(restored.recipes[0].template,TEMPLATE);assert.deepEqual(cold.w.history.undo,before.history);assert.equal(restored.selectedSource,null);
});
test('R03R_HOST_UNKNOWN remains read-only and never changes to flat-ceiling/1',async()=>{
  const {s,w,state}=await ready(),saved=w.readFeatureAttachment(F.KIND);saved.recipes[0].template.version=999;saved.recipes[0].template.policyFingerprint='a'.repeat(64);w.setFeatureAttachment(F.KIND,saved,w.getProjectState().contextToken);s.restore();s.select('rbutt-one');const before=state.previews;await assert.rejects(()=>s.preview(),/FT_GENERATOR_UNAVAILABLE/);assert.equal(state.previews,before);assert.deepEqual(s.currentRecipe.template,saved.recipes[0].template);
});
test('R03R_HOST_UI_ENTRY uses the existing face workflow with its bounded scope and native shift table',()=>{
  const workspace=fs.readFileSync(path.join(__dirname,'../geometry-web/framing-template-workspace.js'),'utf8'),panel=fs.readFileSync(path.join(__dirname,'../geometry-web/panel-fill-workspace.js'),'utf8');for(const source of [workspace,panel]){assert.ok(source.includes('framing-rbutt'),'R03R_HOST_UI_ENTRY');assert.ok(source.includes('平釘天花骨架（沿 RC 對接）'),'R03R_HOST_UI_LABEL');}
  assert.equal((workspace.match(/data-ft-action="confirm"/g)||[]).length,1);assert.ok(workspace.includes('R03R_SCOPE_NOTICE'));assert.ok(workspace.includes('data-ft-rbutt-shift'));assert.ok(workspace.includes('相鄰主支'));assert.ok(workspace.includes('退縫'));
});
