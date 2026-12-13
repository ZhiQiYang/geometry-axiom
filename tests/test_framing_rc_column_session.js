'use strict';
// X5 H contract: shipping N1 adapter + real project owner; controlled transport
// proves the lease only. Native G equivalence and Chromium are separate suites.
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {webcrypto,createHash}=require('node:crypto');
const {fixture}=require('./fixtures/reference_workspace_vm.cjs');
const {R,make,names,basis}=require('./fixtures/r13_rc_n1.cjs');
const F=require('../geometry-web/framing-recipes.js'),A=require('../geometry-web/reconstruction-rc-adapter.js');
const P=require('../geometry-web/project-store.js'),zip=require('../geometry-web/vendor/fflate/umd/index.js');
const TEMPLATE={id:'flat-ceiling-rc-column',version:1,policyFingerprint:'0d996e5ee5f0ff98faa8d57120bc6a434e122d03948408c08b2d075c642cfe53'};
const clone=structuredClone,bindings={panel:{id:'column-board',version:1},threshold:{parameterId:90,fieldId:1}};
function descriptor(){assert.deepEqual(F.RC_COLUMN_TEMPLATE,TEMPLATE,'X5_RC_EXPLICIT_TEMPLATE_AVAILABLE');assert.equal(F.availability({template:TEMPLATE}).canGenerate,true,'H2_C1_REGISTERED_PROFILE_IS_ENABLED');return TEMPLATE;}
const n1=()=>make('rc-column',{x:1200,y:600,width:450,depth:450,bottom:0,top:3000,height:3000});
test('P488_2_MINIMAL_FULL_ATTACHMENT_ORDER',()=>{
 const {reproduce,assertRestored}=require('./fixtures/r03_rc_column_attachment_order.cjs');
 const report=reproduce();console.log('P488_2_MINIMAL '+JSON.stringify(report));assertRestored(report);
});
const sourceRead=()=>({ok:true,schema:'framing-template-read-result/2',revision:'7',contextKey:'c'.repeat(64),definitionFingerprint:'d'.repeat(64),
 source:{boundaryId:1,outer:[[0,0],[3740,0],[3740,3301],[0,3301]],holes:0,placements:[{id:2,frame:{origin:[0,0,2500],u:'+x',v:'+y'}}]},
 generator:{...TEMPLATE,scope:'rectangle-explicit-rc-column',defaults:{...F.DEFAULTS}},
 sources:{panels:[{id:'column-board',version:1,name:'柱測試板',kind:'panel',width:915,length:1830,thickness:'6'}],parameters:[{id:90,name:'承接',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]}],columns:[{id:12,rect:[1200,600,1650,1050],bottom_z:0,top_z:3000}]}});
function previewResult(body){return {ok:true,ownerKey:'e'.repeat(64),preview:{schema:'framing-template-preview/1',template:clone(TEMPLATE),definitionFingerprint:'f'.repeat(64),token:41,valid:true,revision:'7',members:[{handle:1,kind:'boundary',role:'boundary',rect:[0,0,27,3301],length:3301,A:27,B:33}],seams:{u:[],v:[]},marks:[],definitionChain:['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'],sources:clone(body.sources),supportComplete:true,support:[]}};}
async function ready(options={}){
 descriptor();const f=await fixture(),calls=[],state={commits:0,previews:0,reads:0};f.env.connection.session='x5-rc-session';
 const records=clone(options.records||n1());f.w.context().featureAttachments.push(f.env.GeometryProject.Features.record(R.KIND,records));
 const transport={post:async(url,body)=>{calls.push([url,clone(body)]);if(url.endsWith('/read')){state.reads++;return options.read||sourceRead();}state.previews++;return options.preview?options.preview(body):previewResult(body);},command:async command=>{
  calls.push([command]);if(command.startsWith('framing-template-confirm ')){state.commits++;return options.confirm||{ok:true,history_changed:true,transaction_id:41};}return {ok:true,history_changed:false};}};
 const {Session}=require('../geometry-web/framing-template-session.js'),s=new Session({host:f.w,transport,boundaryId:1,template:TEMPLATE});await s.open();
 s.save(F.create('column-recipe','柱第一片',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},TEMPLATE));s.selectSource(2,{boundary:'rc',timber:'literal'},bindings);
 return {...f,s,calls,state,transport,records};
}
test('X5_RC_H01 complete template identity keeps both version 1 generators distinct',()=>{
 descriptor();assert.deepEqual(F.create('old','舊版').template,F.TEMPLATE);
 assert.deepEqual(F.create('new','柱',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},TEMPLATE).template,TEMPLATE);
 const bad=F.create('bad','錯誤',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},TEMPLATE);bad.template.policyFingerprint='0'.repeat(64);assert.throws(()=>F.validateRecipe(bad),/FT_RECIPE_POLICY/);
 const unknown=clone(bad);unknown.template.id='future-column';F.validateRecipe(unknown);assert.equal(F.availability(unknown).canGenerate,false);
});
test('X5_RC_H02 N1 converts directly with explicit live panel, height, threshold and typed target',async()=>{
 const {s,calls,records}=await ready();await s.selectRcSource('rd-1','c12');await s.preview();
 const readCall=calls.find(([url])=>url==='/framing-template/read')[1],body=calls.find(([url])=>url==='/framing-template/preview')[1];
 assert.deepEqual(readCall,{schema:'framing-template-read/2',boundaryId:1,template:TEMPLATE});assert.deepEqual(body.template,TEMPLATE);
 const context={outer:sourceRead().source.outer,layout:{A:'x',a_start:'min',b_start:'min'},params:{P:915,L:1830,gap:2,w:27,h:33,t:6,M:367,X:8,min_piece:27},ceiling_z:2500};
 assert.ok(Array.isArray(body.sources.rc)&&body.sources.rc.length===1,'X5_RC_ONE_N1_PER_TYPED_COLUMN');const rc=body.sources.rc[0];
 assert.deepEqual(rc.adapter,A.toGInput(records.records,context),'X5_RC_N1_DIRECT_ADAPTER');assert.equal(rc.target,'c12');
 assert.equal(rc.recordFingerprint,createHash('sha256').update(R.canonical(records.records[0])).digest('hex'));
 assert.equal(rc.adapter.provenance[0].worldIdentity,'unproven');assert.equal(s.phase,'confirmable');await s.cancel();
});
test('X5_RC_H02b each typed column gets its own explicit N1 record; no pairing by name or position',async()=>{
 let two=R.edit(n1(),{type:'create',kind:'rc-column',name:'第二根'});const id=two.records[1].id,values={x:2300,y:2000,width:300,depth:300,bottom:0,top:3000,height:3000};
 two=R.edit(two,{type:'edit',id,fields:Object.fromEntries(names['rc-column'].map(key=>[key,{raw:String(values[key]),unit:'mm',basis:{kind:basis('rc-column',key),note:''}}])),spaceId:null});
 for(const field of names['rc-column'])two=R.edit(two,{type:'confirm',id,field});const read=sourceRead();read.sources.columns.push({id:13,rect:[2300,2000,2600,2300],bottom_z:0,top_z:3000});
 const {s,calls,state}=await ready({records:two,read});
 await assert.rejects(()=>s.selectRcSources([{recordId:'rd-1',target:'c12'},{recordId:'rd-1',target:'c13'}]),/FT_RC_SOURCE_REQUIRED/,'X5_RC_ONE_RECORD_ONE_COLUMN');
 await assert.rejects(()=>s.selectRcSources([{recordId:'rd-1',target:'c12'},{recordId:id,target:'c12'}]),/FT_RC_SOURCE_REQUIRED/,'X5_RC_NO_DUPLICATE_TARGET');
 const rc=await s.selectRcSources([{recordId:'rd-1',target:'c12'},{recordId:id,target:'c13'}]);assert.deepEqual(rc.map(r=>r.target),['c12','c13']);
 await s.preview();const body=calls.find(([url])=>url==='/framing-template/preview')[1];assert.deepEqual(body.sources.rc.map(r=>r.target),['c12','c13'],'X5_RC_TWO_SOURCES_ON_WIRE');
 assert.equal(state.previews,1);await s.cancel();
 const zero=await ready();await zero.s.selectRcSources([]);await zero.s.preview();assert.deepEqual(zero.calls.find(([url])=>url==='/framing-template/preview')[1].sources.rc,[],'X5_RC_ZERO_COLUMNS_EXPLICIT');await zero.s.cancel();
});
test('X5_RC_H11 W-C4/W-C6 detail and itemized diagnostic reach the session unchanged; detail-free failures unchanged',async()=>{
 const diagnostic={fillId:3,hostId:2,gridId:1,items:[{detail:'RC_COLUMN',column:'c12'}]};
 const {s,state}=await ready({preview:()=>({ok:false,code:'MAIN_COLUMN_CONFLICT',detail:'RC_COLUMN',diagnostic,error:'W-C4: 主支（u=916，k=0）穿過柱 c12；請改起鋪角或板長方向後重新預覽。'})});
 await s.selectRcSource('rd-1','c12');const error=await s.preview().then(()=>null,e=>e);
 assert.equal(error.code,'MAIN_COLUMN_CONFLICT');assert.equal(error.detail,'RC_COLUMN','X5_RC_DETAIL_ON_ERROR');assert.match(error.message,/c12.*起鋪角/,'X5_RC_MESSAGE_NAMES_COLUMN_AND_RESELECT');
 assert.deepEqual(s.failure,{code:'MAIN_COLUMN_CONFLICT',detail:'RC_COLUMN',diagnostic},'X5_RC_DIAGNOSTIC_UNCHANGED');assert.equal(state.commits,0);
 const plain=await ready({preview:()=>({ok:false,code:'NATIVE_INVALID',error:'R43: …'})});await plain.s.selectRcSource('rd-1','c12');
 const other=await plain.s.preview().then(()=>null,e=>e);assert.equal(other.code,'NATIVE_INVALID');assert.equal(Object.hasOwn(other,'detail'),false);assert.equal(plain.s.failure,null,'X5_RC_NO_DETAIL_UNCHANGED');
});
test('X5_RC_H12 a refusal detail never outlives the refused preview (N2)',async()=>{
 const diagnostic={fillId:3,hostId:2,gridId:1,items:[{detail:'RC_COLUMN',column:'c12'}]};
 for(const reason of ['來源已變更，舊候選不得確認。','專案或面已切換，舊候選不可確認。']){
  const {s,state}=await ready({preview:()=>({ok:false,code:'MAIN_COLUMN_CONFLICT',detail:'RC_COLUMN',diagnostic,error:'W-C4: 主支穿過柱 c12'})});
  await s.selectRcSource('rd-1','c12');await s.preview().catch(()=>{});
  assert.equal(s.phase,'rejected');assert.deepEqual(s.failure,{code:'MAIN_COLUMN_CONFLICT',detail:'RC_COLUMN',diagnostic},'X5_RC_DETAIL_WHILE_REFUSED');
  if(reason.startsWith('專案'))s.retire();else s.invalidate(reason); // geometry-definition-changed / face switch
  assert.equal(s.reason,reason);assert.equal(s.failure,null,'X5_RC_N2_NO_STALE_DETAIL_AFTER_INVALIDATE');assert.equal(state.commits,0);
 }
});
test('X5_RC_H13 the executed search range is one row of the candidate table, not a standing note (N3)',()=>{
 const source=fs.readFileSync(path.join(__dirname,'../geometry-web/framing-template-workspace.js'),'utf8'),anchor='  return {open,close,render,';
 assert.equal(source.split(anchor).length,2,'X5_RC_RENDERER_EXPORT_SITE');
 const S=require('../geometry-web/framing-template-session.js'),sandbox={window:{GeometryFramingRecipes:F,GeometryFramingSession:S,addEventListener(){}},
  ReferenceWorkspace:{escape:value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')}};
 vm.runInNewContext(source.replace(anchor,'  window.renderCandidateForTest=results;\n'+anchor),sandbox);
 const members=[{kind:'boundary',role:'boundary',rect:[0,0,27,3301],length:3301,A:27,B:33}],outer={source:{outer:[[0,0],[3740,0],[3740,3301],[0,3301]]}};
 const html=sandbox.window.renderCandidateForTest({session:{template:TEMPLATE,readResult:outer,candidate:{members,search:{kind:'none',layouts:[{corner:'max-min',lengthAlong:'u'}]}}}});
 const rows=[...html.matchAll(/<tr data-ft-search="none"><td colspan="4">([^<]*)<\/td><\/tr>/g)];
 assert.equal(rows.length,1,'X5_RC_N3_ONE_SEARCH_ROW');assert.match(rows[0][1],/已執行搜索範圍：不搜索.*起鋪角 max-min、板長沿 u/,'X5_RC_N3_SEARCH_ROW_TEXT');
 assert.match(html,/<\/tbody><tfoot><tr data-ft-search/,'X5_RC_N3_ROW_IN_CANDIDATE_TABLE');
 const plain=sandbox.window.renderCandidateForTest({session:{template:TEMPLATE,readResult:outer,candidate:{members}}});
 assert.doesNotMatch(plain,/data-ft-search/,'X5_RC_N3_NO_ROW_WITHOUT_NATIVE_FIELD');
});
test('X5_RC_H03 missing selections, unconfirmed data and invalid frames cannot produce a native request',async()=>{
 const {s,state}=await ready();await assert.rejects(()=>s.preview(),/FT_RC_SOURCE_REQUIRED/);assert.equal(state.previews,0);
 await assert.rejects(()=>s.selectRcSource('rd-1','c999'),/FT_RC_SOURCE_REQUIRED/);await assert.rejects(()=>s.selectRcSource('rd-1','b12'),/FT_RC_SOURCE_REQUIRED/);
 const invalid=n1();invalid.records[0].fields.x.confirmation=null;const other=await ready({records:invalid});await assert.rejects(()=>other.s.selectRcSource('rd-1','c12'),/R13_RC_CONFIRMATION/);assert.equal(other.state.previews,0);
 for(const mutation of [r=>r.source.placements[0].frame.origin[0]=1,r=>r.source.placements[0].frame.u='-x',r=>r.sources.parameters[0].fields[0].value={num:'17',den:'2',unit:'mm'}]){
  const read=sourceRead();mutation(read);const q=await ready({read});await assert.rejects(()=>q.s.selectRcSource('rd-1','c12'),/FT_RC_/);assert.equal(q.state.previews,0);
 }
});
test('X5_RC_H04 record changes before confirmation stale the same candidate without a write',async()=>{
 const {s,w,state,calls}=await ready();await s.selectRcSource('rd-1','c12');await s.preview();
 const item=w.context().featureAttachments.find(r=>r.kind===R.KIND);item.value=R.edit(item.value,{type:'edit',id:'rd-1',name:'本次來源已換'});
 await assert.rejects(()=>s.confirm(),/FT_STALE/);assert.equal(s.phase,'stale');assert.equal(state.commits,0);await s.cancel();
 assert.equal(calls.filter(([cmd])=>cmd.startsWith('framing-template-confirm ')).length,0);
});
test('X5_RC_H05 changed complete source echo is cancelled, including record fingerprint',async()=>{
 for(const change of [p=>p.sources.rc[0].recordFingerprint='0'.repeat(64),p=>p.sources.rc[0].target='c13',p=>p.template={...F.TEMPLATE},p=>p.sources.rc[0].adapter.provenance[0].worldIdentity='proven',p=>p.sources.rc.push(clone(p.sources.rc[0]))]){
  const {s,state,calls}=await ready({preview:body=>{const r=previewResult(body);change(r.preview);return r;}});await s.selectRcSource('rd-1','c12');await assert.rejects(()=>s.preview(),/FT_PREVIEW_CONTRACT/);
  assert.equal(state.commits,0);assert.ok(calls.some(([cmd])=>cmd==='framing-template-cancel 41 '+'e'.repeat(64)));assert.equal(s.phase,'rejected');
 }
});
test('X5_RC_H06 late N1 change cancels exact native token and never silently rebuilds',async()=>{
 let release;const delayed=new Promise(resolve=>release=resolve),r=await ready({preview:()=>delayed});await r.s.selectRcSource('rd-1','c12');const pending=r.s.preview();
 while(!r.calls.some(([url])=>url==='/framing-template/preview'))await new Promise(setImmediate); // stack H4: preview waits before acquiring
 const body=r.calls.find(([url])=>url==='/framing-template/preview')[1],record=r.w.context().featureAttachments.find(v=>v.kind===R.KIND);record.value=R.edit(record.value,{type:'edit',id:'rd-1',name:'晚到前已改'});release(previewResult(body));
 await assert.rejects(()=>pending,/FT_STALE/);assert.equal(r.state.previews,1);assert.equal(r.state.commits,0);assert.equal(r.s.phase,'stale');assert.ok(r.calls.some(([cmd])=>cmd==='framing-template-cancel 41 '+'e'.repeat(64)));
});
test('X5_RC_H07 pending candidates reject source re-selection and cancellation preserves N1',async()=>{
 const {s,w,state}=await ready();await s.selectRcSource('rd-1','c12');const before=clone(w.context().featureAttachments);await s.preview();
 await assert.rejects(()=>s.selectRcSource('rd-1','c12'),/FT_PENDING/);assert.throws(()=>s.selectSource(2,{boundary:'rc',timber:'literal'},bindings),/FT_PENDING/);
 await s.cancel();assert.equal(state.commits,0);assert.deepEqual(w.context().featureAttachments,before);
});
test('X5_RC_H08 mismatched success receipt remains unknown and cannot be resent',async()=>{
 const {s,state}=await ready({confirm:{ok:true,history_changed:true,transaction_id:99}});await s.selectRcSource('rd-1','c12');await s.preview();await assert.rejects(()=>s.confirm(),/FT_RC_RECEIPT/);
 assert.equal(s.phase,'unknown');assert.equal(s.pending,true);await assert.rejects(()=>s.confirm(),/FT_NOT_CONFIRMABLE/);assert.equal(state.commits,1);
 assert.equal(s.settleRecovered('framing-template-confirm 41 '+'e'.repeat(64),{ok:true,history_changed:true,transaction_id:41}),true);assert.equal(s.phase,'committed');assert.equal(state.commits,1);
});
test('X5_RC_H09 cold restore retains recipe and N1 without runtime RC binding or a new search',async()=>{
 const {s,w,state,transport}=await ready();await s.selectRcSource('rd-1','c12');await s.preview();await s.cancel();
 const original=clone(w.context().featureAttachments),scene='reset\n',packed=await P.pack(scene,{projectId:'x5-cold',name:'柱骨架意圖與人工補資料',sources:[],faces:[],featureAttachments:{schema:P.Features.SCHEMA,records:original}},new Map(),zip),opened=await P.unpack(packed,zip);
 assert.equal(opened.manifest.format,'geometry-canvas/21','X5_STACK_PROJECT_FORMAT_UNCHANGED');assert.deepEqual(opened.manifest.featureAttachments.records,original);assert.equal(opened.scene,scene);
 const f=await fixture();f.w.context().featureAttachments=clone(opened.manifest.featureAttachments.records);
 const {Session}=require('../geometry-web/framing-template-session.js'),cold=new Session({host:f.w,transport,boundaryId:1,template:TEMPLATE}),before=clone(state);cold.restore();
 assert.deepEqual(state,before);assert.equal(cold.selectedSource,null);assert.deepEqual(cold.recipes[0].template,TEMPLATE);assert.deepEqual(Object.keys(cold.recipes[0]).sort(),['defaults','id','name','preference','sourceHints','sourceSlots','template']);
 assert.equal(f.w.readFeatureAttachment(R.KIND).records[0].id,'rd-1');assert.equal(Object.hasOwn(f.w.readFeatureAttachment(R.KIND).records[0],'receipt'),false);
});
test('X5_RC_H10 browser module loads the same adapter without CommonJS globals',()=>{
 const root=path.join(__dirname,'..'),sandbox={TextEncoder,TextDecoder,crypto:webcrypto};sandbox.globalThis=sandbox;vm.createContext(sandbox);
 for(const file of ['geometry-core/reconstruction-values.js','geometry-web/reconstruction-data.js','geometry-templates/woodworking/reconstruction-rc.js','geometry-web/reconstruction-rc-adapter.js'])assert.doesNotThrow(()=>vm.runInContext(fs.readFileSync(path.join(root,file),'utf8'),sandbox,{filename:file}),'X5_RC_BROWSER_COMMONJS_FREE: '+file);
 assert.equal(typeof sandbox.GeometryReconstructionRcAdapter?.toGInput,'function','X5_RC_BROWSER_SAME_ADAPTER_AVAILABLE');
 const context={outer:sourceRead().source.outer,layout:{A:'x',a_start:'min',b_start:'min'},params:{P:915,L:1830,gap:2,w:27,h:33,t:6,M:367,X:8,min_piece:27},ceiling_z:2500};
 sandbox.caseJSON=JSON.stringify({records:n1().records,context});const result=vm.runInContext('(()=>{const c=JSON.parse(caseJSON);return JSON.stringify(GeometryReconstructionRcAdapter.toGInput(c.records,c.context));})()',sandbox);
 assert.deepEqual(JSON.parse(result),A.toGInput(n1().records,context));
});

// Y2: retain complete mixed-owner history equality; no sorting or field filtering.
{
const R=P.Features.Reconstruction,F=P.Features.Framing,C=P.Features.Cutting;
const clone=value=>JSON.parse(JSON.stringify(value));
const data=n1();
const recipe=F.validateRecipe({id:'y2-existing',name:'既有配方',template:{...F.POLICY_A_TEMPLATE},defaults:{...F.DEFAULTS},preference:{corner:'min-min',lengthAlong:'u'},sourceSlots:[...F.SLOTS],sourceHints:[]});
const rr=P.Features.record(R.KIND,data),fr=P.Features.record(F.KIND,F.upsert(null,recipe));
const cutting={kerf:3,allowance:0,minRemnant:300,stockTypes:[{key:1,name:'木材',section:[27,33],material:null,length:3636,endTrim:5}],remnants:[],nextStockKey:2,nextRemnantKey:1};
const cr=P.Features.record(C.KIND,cutting);
const envelope=records=>({schema:P.Features.SCHEMA,records});
function history(records){P.Features.validate(envelope(records),true);return new P.ContextHistory(()=>({id:'y2',sources:new Map(),groups:new Map(),models:[],featureAttachments:clone(records)}));}
function permutations(rows){if(!rows.length)return [[]];return rows.flatMap((row,index)=>permutations(rows.filter((_,at)=>at!==index)).map(tail=>[row,...tail]));}
function exact(h,before,label){
  const actual=clone(h.frame.context.featureAttachments);
  assert.deepEqual(actual,before,label);
}
test('Y2_HIST_CORE_UNDO_REDO_PRESERVES_ALL_ATTACHMENT_SLOTS',()=>{
  for(const records of permutations([cr,rr,fr])){
    const h=history(records),before=clone(h.frame.context.featureAttachments),order=records.map(r=>r.kind).join(',');
    h.observe('framing-template-confirm 1 y2-owner',{ok:true,history_changed:true});
    exact(h,before,'Y2_COMMIT_FULL_ARRAY '+order);assert.equal(h.undo.length,1);
    h.observe('line undo',{ok:true});exact(h,before,'Y2_UNDO_FULL_ARRAY '+order);
    h.observe('line redo',{ok:true});exact(h,before,'Y2_REDO_FULL_ARRAY '+order);
  }
});
test('Y2_HIST_LOCAL_UNDO_REDO_PRESERVES_UNRELATED_FULL_ATTACHMENTS',()=>{
  for(const records of permutations([cr,rr,fr])){
    const h=history(records),before=clone(h.frame.context.featureAttachments),order=records.map(r=>r.kind).join(',');
    h.changeModels([{id:'unrelated-model'}]);assert.deepEqual(h.tryLocal('line undo'),{ok:true,local:true});exact(h,before,'Y2_LOCAL_UNDO_FULL_ARRAY '+order);
    assert.deepEqual(h.tryLocal('line redo'),{ok:true,local:true});exact(h,before,'Y2_LOCAL_REDO_FULL_ARRAY '+order);
  }
});
test('Y2_HIST_ABORT_FAILURE_RESTORE_EXACT_ARRAY_AND_KEEP_FRAME_LEASE',()=>{
  for(const records of permutations([cr,rr,fr]))for(const operation of ['abort','failure']){
    const h=history(records),before=clone(h.frame.context.featureAttachments),frame=h.frame;
    h.observe('line history-begin',{ok:true});
    if(operation==='abort'){h.observe('line spec width 20',{ok:true});h.observe('line history-abort',{ok:true});}
    else h.observe('line spec width 20',{ok:false});
    assert.equal(h.frame,frame);assert.equal(h.group,null);assert.equal(h.undo.length,0);
    exact(h,before,'Y2_'+operation.toUpperCase()+'_FULL_ARRAY '+records.map(r=>r.kind));
  }
});
test('Y2_HIST_ABSENT_OWNERS_REMAIN_ABSENT_WITH_NO_CONSUMED_WATER',()=>{
  for(const records of [[],[fr]]){
    const h=history(records);h.observe('line spec width 20',{ok:true});h.observe('line undo',{ok:true});exact(h,records,'Y2_ABSENT_OWNERS_UNDO');
    h.observe('line redo',{ok:true});exact(h,records,'Y2_ABSENT_OWNERS_REDO');
  }
});
test('Y2_HIST_RECONSTRUCTION_UNDO_REDO_BRANCH_KEEP_HIGHWATER_AND_ALL_FIELDS',()=>{
  const h=history([cr,fr]),initial=h.snapshot();h.push(initial,'local','編輯房間高度補資料');h.frame.context.featureAttachments.push(clone(rr));
  const committed=clone(h.frame.context.featureAttachments);h.step('undo');
  let value=h.frame.context.featureAttachments.find(r=>r.kind===R.KIND).value;
  assert.deepEqual(value.records,[]);assert.equal(value.nextId,data.nextId);assert.equal(value.nextRevision,data.nextRevision);
  assert.deepEqual(h.frame.context.featureAttachments.filter(r=>r.kind!==R.KIND),[cr,fr]);
  h.step('redo');exact(h,committed,'Y2_RECONSTRUCTION_REDO_ALL_FIELDS_EXACT');
  h.step('undo');value=h.frame.context.featureAttachments.find(r=>r.kind===R.KIND).value;
  const branched=R.edit(value,{type:'create',kind:'rc-column',name:'分支'});
  assert.equal(branched.records[0].id,'rd-'+data.nextId);assert.ok(branched.records[0].revision>=data.nextRevision);assert.ok(branched.nextRevision>data.nextRevision);
  const other={id:'other',sources:new Map(),groups:new Map(),featureAttachments:[]};h.restore({context:other,ids:new Map(),featureAttachments:[]});assert.deepEqual(other.featureAttachments,[]);
  h.restore(initial);value=h.frame.context.featureAttachments.find(r=>r.kind===R.KIND).value;assert.equal(value.nextId,data.nextId);assert.equal(value.nextRevision,data.nextRevision);
});
test('Y2_HIST_CUTTING_OWNED_EDIT_AND_UNRELATED_HISTORY_KEEP_EXISTING_RULES',()=>{
  const h=history([cr,rr,fr]);h.push(h.snapshot(),'local','裁切設定');const changed=C.addRemnant(cutting,{stockType:1,length:1000,headTrim:0,tailTrim:5});
  h.frame.context.featureAttachments[0]=P.Features.record(C.KIND,changed);const afterEdit=clone(h.frame.context.featureAttachments);
  h.changeModels([{id:'unrelated-model'}]);h.step('undo');exact(h,afterEdit,'Y2_CUTTING_UNRELATED_UNDO_EXACT');
  h.step('undo');let value=h.frame.context.featureAttachments.find(r=>r.kind===C.KIND).value;
  assert.deepEqual(value,{...cutting,nextRemnantKey:2});assert.deepEqual(h.frame.context.featureAttachments.filter(r=>r.kind!==C.KIND),[rr,fr]);
  h.step('redo');exact(h,afterEdit,'Y2_CUTTING_OWNED_REDO_EXACT');
  h.step('undo');value=h.frame.context.featureAttachments.find(r=>r.kind===C.KIND).value;assert.equal(C.addRemnant(value,{stockType:1,length:100,headTrim:0,tailTrim:0}).remnants[0].key,2);
});
test('Y2_HIST_CUTTING_ABSENT_OWNER_WATER_AND_CONTEXT_ISOLATION',()=>{
  const h=history([rr,fr]);h.push(h.snapshot(),'local','裁切設定');const changed=C.addRemnant(cutting,{stockType:1,length:1000,headTrim:0,tailTrim:5});
  h.frame.context.featureAttachments.push(P.Features.record(C.KIND,changed));h.step('undo');const value=h.frame.context.featureAttachments.find(r=>r.kind===C.KIND).value;
  assert.deepEqual(value.stockTypes,[]);assert.deepEqual(value.remnants,[]);assert.equal(value.nextStockKey,2);assert.equal(value.nextRemnantKey,2);
  const other={id:'other',sources:new Map(),groups:new Map(),featureAttachments:[]};h.restore({context:other,ids:new Map(),featureAttachments:[]});assert.deepEqual(other.featureAttachments,[]);
});
}
