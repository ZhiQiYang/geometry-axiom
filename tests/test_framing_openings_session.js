'use strict';
// Shipping Session + real project attachment/history/ZIP owner. Transport rows
// are controlled protocol fixtures, not geometric/oracle or Chrome evidence.
const {test}=require('node:test'),assert=require('node:assert/strict');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
const F=P.Features.Framing,{Session}=require('../geometry-web/framing-template-session.js');
const {createHash}=require('node:crypto');
const POLICY='48b9a2a1800955ccaa9c2b1421c5d94698021770d27292f0e7fcf34609185225';
const DESCRIPTOR='flat-ceiling/4;rectangle-zero-or-one-ordinary-rectangular-opening;explicit-hole-kind-and-classification-source;light-strict-single-panel-no-framing;large-primary-spanning-headers3-trimmers4-residual5;loaded-equipment-unsupported-capability;fixed-jig-v2-no-hole-member-identity;no-columns-beams-seam-retreat-r-butt;d3-hole-and-derived-edge-provenance;exact-x-and-full-native-validation;ordinary-world-definitions;no-search-on-load';
const TEMPLATE={id:'flat-ceiling',version:4,policyFingerprint:POLICY};
const SOURCE={panel:{id:'q-board',version:1},threshold:{parameterId:90,fieldId:1}};
const OPENING={key:'h0',kind:'light_recessed',classificationSource:'燈具安裝說明：由面板承接，開孔150×120 mm'};
const SCENE='boundary 1 outline 0,0 3740,0 3740,3301 0,3301 hole 200,500 350,500 350,620 200,620\nplacement 2 on boundary 1 origin 0 0 2500 u +x v +y\n';
const clone=v=>structuredClone(v);
function recipe(){const r=F.create('q-opening','明選孔洞骨架');r.template=clone(TEMPLATE);return r;}
function read(){return {ok:true,schema:'framing-template-read-result/4',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),source:{boundaryId:1,outer:[[0,0],[3740,0],[3740,3301],[0,3301]],holes:1,openings:[{key:'h0',rect:[200,500,350,620]}],placements:[{id:2,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},generator:{...TEMPLATE,scope:'rectangle-ordinary-openings-no-obstacles',defaults:{...F.DEFAULTS}},sources:{panels:[{id:'q-board',version:1,kind:'panel',width:915,length:1830,thickness:'6'}],parameters:[{id:90,fields:[{id:1,name:'X',type:'dimension'}]}]}};}
function preview(openings=[OPENING]){return {ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',template:clone(TEMPLATE),definitionFingerprint:'f'.repeat(64),token:41,valid:true,revision:'7',members:[{handle:'new:0',kind:'boundary',role:'boundary',rect:[0,0,3740,27],length:3740,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],sources:clone(SOURCE),openings:clone(openings),supportComplete:true,support:[]}};}
async function setup(options={}){
 const f=await fixture(),calls=[],state={world:SCENE,commits:0};f.env.connection.session='q-session';
 const transport={post:async(url,body)=>{calls.push([url,clone(body)]);return url.endsWith('/read')?(options.read||read()):(options.preview||preview(body.openings));},command:async command=>{
  calls.push([command]);const result={ok:true,history_changed:command.startsWith('framing-template-confirm ')};
  if(result.history_changed){state.commits++;state.world+='spec q_confirmed 1\n';const stamp=f.w.beginTimberConfirmation(command.split(' ')[1],command);f.w.observe(command,result);f.w.finishAssemblyConfirmation(stamp);}return result;
 }};
 const s=new Session({host:f.w,transport,boundaryId:1,template:TEMPLATE});
 await assert.doesNotReject(()=>s.open(), 'R03Q_H_READ accepts the explicitly requested openings version');
 s.save(recipe());return {...f,s,calls,state,transport};
}
const select=(s,openings=[OPENING])=>s.selectSource(2,{boundary:'rc',timber:'literal'},SOURCE,openings);
test('R03Q_H01 immutable openings policy is explicitly available and descriptor-pinned',()=>{
 assert.equal(createHash('sha256').update(DESCRIPTOR).digest('hex'),POLICY);
 assert.deepEqual(F.TEMPLATES.find(t=>t.version===4),TEMPLATE,'R03Q_H_POLICY version4 must be a known immutable template');
 assert.equal(F.availability({template:TEMPLATE}).canGenerate,true,'R03Q_H_POLICY complete openings identity must be enabled');
 assert.deepEqual(F.create('four','普通孔',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},{id:'flat-ceiling',version:4}).template,TEMPLATE);
 const bad=recipe();bad.template.policyFingerprint='0'.repeat(64);assert.throws(()=>F.validateRecipe(bad),/FT_RECIPE_POLICY/,'R03Q_H_PIN known openings version rejects a wrong policy');
});
test('R03Q_H02 v1/v2 serialization, readonly unknown versions and strict recipe fields remain unchanged',()=>{
 for(const [version,policy] of [[1,'21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'],[2,'3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58']]){
  const r=F.create('r'+version,'舊配方',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},version),bytes=JSON.stringify(r);assert.equal(r.template.policyFingerprint,policy);F.validateRecipe(r);assert.equal(JSON.stringify(r),bytes);assert.deepEqual(Object.keys(r).sort(),['defaults','id','name','preference','sourceHints','sourceSlots','template']);
 }
 const unknown=recipe();unknown.template.version=999;unknown.template.policyFingerprint='f'.repeat(64);const bytes=JSON.stringify(unknown);F.validateRecipe(unknown);assert.equal(F.availability(unknown).canGenerate,false);assert.equal(JSON.stringify(unknown),bytes);
 for(const key of ['openings','outputs','token','valid','searchTrace']){const bad=recipe();bad[key]=[];assert.throws(()=>F.validateRecipe(bad),/FT_RECIPE_FIELDS/);}
});
test('R03Q_H03 source holes and classifications are exact, explicit and runtime-only',async()=>{
 const {s,calls,w}=await setup(),saved=clone(w.readFeatureAttachment(F.KIND));
 assert.deepEqual(calls[0],['/framing-template/read',{schema:'framing-template-read/4',boundaryId:1,template:TEMPLATE}]);
 for(const openings of [undefined,[],[{...OPENING,key:'h1'}],[OPENING,OPENING],[{...OPENING,kind:'lamp'}],[{...OPENING,classificationSource:''}],[{...OPENING,classificationSource:'   '}],[{...OPENING,rect:[200,500,350,620]}],[{...OPENING,classificationSource:'x'.repeat(513)}],[{...OPENING,classificationSource:'孔'.repeat(171)}]])
  assert.throws(()=>s.selectSource(2,{boundary:'rc',timber:'literal'},SOURCE,openings),/FT_OPENING_REQUIRED|FT_OPENING_FIELDS/,'R03Q_H_EXPLICIT no guessed class, stale key or coordinate copy');
 const byteEdge={...OPENING,classificationSource:'孔'.repeat(170)+'ab'};select(s,[byteEdge]);const bytePayload=s.payload();assert.deepEqual(bytePayload.openings,[byteEdge],'R03Q_H_PAYLOAD exact explicit openings must reach the native request');assert.equal(new TextEncoder().encode(bytePayload.openings[0].classificationSource).length,512);select(s);const payload=s.payload();assert.deepEqual(payload.openings,[OPENING],'R03Q_H_PAYLOAD exact explicit openings must reach the native request');assert.equal(payload.definitionFingerprint,'d'.repeat(64));assert.equal(payload.expectedRevision,'7');assert.deepEqual(w.readFeatureAttachment(F.KIND),saved);assert.equal(calls.filter(([url])=>url.endsWith('/preview')).length,0);
});
test('R03Q_H04 malformed source lists and mismatched candidate openings are rejected',async()=>{
 for(const corrupt of [r=>delete r.source.openings,r=>r.source.openings[0].rect=[200,500,200,620],r=>r.source.holes=0,r=>r.source.openings.push(clone(r.source.openings[0])),r=>r.source.openings[0].key='unbound']){
  const result=read();corrupt(result);const f=await fixture();f.env.connection.session='q-read';const s=new Session({host:f.w,transport:{post:async()=>result},boundaryId:1,template:TEMPLATE});await assert.rejects(()=>s.open(),/FT_READ_CONTRACT/,'R03Q_H_READ_KEYS no malformed hole source can enter generation');
 }
 for(const corrupt of [p=>delete p.openings,p=>p.openings[0].kind='large_opening',p=>p.openings[0].key='h1',p=>p.openings[0].classificationSource='different source']){
  const result=preview();corrupt(result.preview);const {s,calls,state}=await setup({preview:result});select(s);await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/,'R03Q_H_PREVIEW_BINDINGS response must retain selected opening inputs');assert.equal(state.commits,0);assert.ok(calls.some(([cmd])=>cmd==='framing-template-cancel 41 '+'e'.repeat(64)));await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
 }
});
test('R03Q_H05 preview/cancel are zero-write; confirm is one history; loaded refusal cannot acquire a token',async()=>{
 const {s,w,state}=await setup();select(s);const before={world:state.world,history:w.history.undo.length,recipe:clone(w.readFeatureAttachment(F.KIND)),revision:w.getProjectState().revision};
 await assert.doesNotReject(()=>s.preview(),'R03Q_H_PREVIEW_READY valid explicit openings must produce a confirmable candidate');await s.cancel();assert.deepEqual({world:state.world,history:w.history.undo.length,recipe:w.readFeatureAttachment(F.KIND),revision:w.getProjectState().revision},before,'R03Q_H_CANCEL_ZERO');
 select(s);await assert.doesNotReject(()=>s.preview(),'R03Q_H_PREVIEW_READY valid explicit openings must produce a confirmable candidate');await s.confirm();assert.equal(state.commits,1);assert.equal(w.history.undo.length,before.history+1);assert.deepEqual(w.readFeatureAttachment(F.KIND),before.recipe);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);
 const loaded=await setup({preview:{ok:false,code:'UNSUPPORTED_CAPABILITY',error:'現有能力不能驗證獨立吊筋；沒有可確認候選'}});select(loaded.s,[{...OPENING,kind:'loaded_equipment'}]);const pin={world:loaded.state.world,history:loaded.w.history.undo.length};await assert.rejects(()=>loaded.s.preview(),/UNSUPPORTED_CAPABILITY/);assert.equal(loaded.s.candidate,null);assert.deepEqual({world:loaded.state.world,history:loaded.w.history.undo.length},pin);await assert.rejects(()=>loaded.s.confirm(),/FT_NOT_CONFIRMABLE/);
});
test('R03Q_H06 no-hole requests remain explicit empty lists and stale selections cannot be confirmed',async()=>{
 const empty=read();empty.source.holes=0;empty.source.openings=[];const {s,w,state}=await setup({read:empty,preview:preview([])});select(s,[]);assert.deepEqual(s.payload().openings,[]);await s.preview();w.observe('line boundary 1 outline 0,0 3741,0 3741,3301 0,3301',{ok:true,history_changed:true});await assert.rejects(()=>s.confirm(),/FT_STALE/);assert.equal(state.commits,0);await s.cancel();
 const many=read();many.source.holes=2;many.source.openings.push({key:'h1',rect:[400,500,550,620]});const f=await fixture();const more=new Session({host:f.w,transport:{post:async()=>many},boundaryId:1,template:TEMPLATE});await assert.rejects(()=>more.open(),/FT_READ_CONTRACT/);
});
test('R03Q_H07 actual ZIP retains D3 holes and v1/v2/v4 recipes; restore neither searches nor upgrades',async()=>{
 assert.equal(F.availability(recipe()).canGenerate,true,'R03Q_H_KNOWN_VERSION required before roundtrip');
 const collection={schema:F.SCHEMA,recipes:[F.create('one','第一片'),F.create('two','第二片',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},2),recipe()]};
 const records=[P.Features.record(F.KIND,collection)],manifest={format:P.FORMAT,projectId:'q-cold',name:'Q',sceneHash:'0'.repeat(64),sources:[],faces:[],featureAttachments:{schema:P.Features.SCHEMA,records}};
 const packed=await P.pack(SCENE,manifest,new Map(),zip),opened=await P.unpack(packed,zip);assert.equal(opened.scene,SCENE);assert.deepEqual(opened.manifest.featureAttachments.records,records);
 const f=await fixture();f.w.context().featureAttachments=clone(opened.manifest.featureAttachments.records);let calls=0;const s=new Session({host:f.w,transport:{post:async()=>{calls++;throw Error('unexpected search');}},boundaryId:1,template:TEMPLATE});s.restore();assert.equal(calls,0,'R03Q_H_COLD_ZERO_SEARCH');assert.deepEqual(s.recipes,collection.recipes,'R03Q_H_RESTORE_EXACT persisted recipe versions and intent must remain unchanged');assert.equal(s.selectedSource,null);assert.equal(s.candidate,null);
 const entries=zip.unzipSync(packed),m=JSON.parse(Buffer.from(entries['manifest.json']).toString());m.featureAttachments.records[0].value.recipes[2].template.policyFingerprint='0'.repeat(64);entries['manifest.json']=Buffer.from(JSON.stringify(m));await assert.rejects(()=>P.unpack(zip.zipSync(entries),zip),/FT_RECIPE_POLICY/);
});
