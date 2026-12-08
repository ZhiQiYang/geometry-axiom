'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const F=require('./fixtures/r05_cutting_plan2_cases.cjs');
const {clone,capability,member,tuple,document,readerSeam,plannerRead,arithmeticProjection,pieces,golden,legacy,P}=F;
const declaration=()=>capability('geometry-web/timber-takeoff.js',['validate','canonical','prepare','transition','preserveHighwater']);
const reader=()=>capability('geometry-web/timber-takeoff-native.js',['createSession']);
const planner=()=>capability('geometry-app/cutting-plan2.js',['evaluate','verify','csv']);
const feature=value=>P.Features.record('timber-takeoff-sets',value);
const envelope=value=>({schema:P.Features.SCHEMA,records:[feature(value)]});
const project=value=>({format:P.FORMAT,projectId:'r05-test-project',name:'R05 S1 測試',sources:[],faces:[],
 ...(value?{featureAttachments:envelope(value)}:{})});
const zip=require('../geometry-web/vendor/fflate/umd/index.js');
const codes=result=>result.diagnostics.map(d=>d.code);

test('R05 D<T1> declaration admits exact typed members and no cached geometry or verdict',()=>{
 const D=declaration(),value=document();assert.equal(D.validate(value),value);
 for(const edit of [v=>v.schema='timber-takeoff-sets/2',v=>v.items[0].itemKey=0,
  v=>v.items[0].members[0].timber.id='0',v=>v.items[0].members[0].timber.mark='same-name',
  v=>v.items[0].members[0].scenario='other',v=>v.items[0].members[0].L=4000,
  v=>v.items[0].members[0].status='continuous',v=>v.status='COMPLETE',v=>v.plan={groups:[]},
  v=>v.items[0].representative=['live',null,'timber',4,'placement',0],
  v=>v.items[0].members.push(clone(v.items[0].members[0])),v=>v.excluded.push(clone(v.items[0].members[0]))]){
  const wrong=clone(value);edit(wrong);assert.throws(()=>D.validate(wrong));
 }
 let observed=false;const getter=clone(value);Object.defineProperty(getter,'scenario',{enumerable:true,get(){observed=true;return 'main';}});
 assert.throws(()=>D.validate(getter));assert.equal(observed,false,'reject getters before executing untrusted data');
});

test('R05 D49/I<T1> canonical declarations never merge equal source, size, name or content',()=>{
 const D=declaration(),live=member(0),model=member(0,'model'),other=member(4);
 const value=document([[live],[model],[other]],[9,7,3]),before=JSON.stringify(value);
 const saved=JSON.parse(D.canonical(value));
 assert.equal(saved.items.length,3);assert.deepEqual(saved.items.map(item=>item.itemKey),[3,7,9]);
 assert.equal(JSON.stringify(value),before,'canonicalization never rewrites the user declaration');
 assert.equal(D.canonical({...value,items:[...value.items].reverse()}),D.canonical(value));
});

test('R05 D<T1> removal and undo retain positive uint32 itemKey high-water, including exhaustion',()=>{
 const D=declaration(),first=document(),removed=D.transition(first,null);
 assert.deepEqual(removed.items,[]);assert.equal(removed.nextItemKey,2);
 assert.throws(()=>D.transition(removed,first),e=>e.code==='TAKEOFF_KEY_REUSE');
 const proposal=document();proposal.items[0].itemKey=null;
 assert.equal(D.prepare(removed,proposal).items[0].itemKey,2);
 const restored=D.preserveHighwater(first,{...first,nextItemKey:8});
 assert.deepEqual(restored.items,first.items);assert.equal(restored.nextItemKey,8);
 assert.throws(()=>D.transition(restored,first),e=>e.code==='TAKEOFF_KEY_HIGHWATER');
 const maximum={...D.empty(first.projectScope,first.scenario),nextItemKey:4294967295};
 const last=D.prepare(maximum,proposal);assert.equal(last.items[0].itemKey,4294967295);assert.equal(last.nextItemKey,0);
 assert.throws(()=>D.prepare(last,proposal),e=>e.code==='TAKEOFF_KEY_EXHAUSTED');
 assert.equal(D.preserveHighwater(first,last).nextItemKey,0,'exhaustion survives undo');
});

test('R05 D<T1>/I<T1> capacity is bounded without trimming items, models or representations',()=>{
 const D=declaration(),full=document(Array.from({length:64},(_,i)=>[member(i)]));
 assert.equal(D.validate(full).items.length,64);
 const overflow=document(Array.from({length:65},(_,i)=>[member(i)]));assert.throws(()=>D.validate(overflow));
 const models=document([Array.from({length:8},(_,i)=>member(0,'model','m'+i))]);
 assert.equal(D.validate(models).items[0].members.length,8);
 models.items[0].members.push(member(0,'model','m8'));assert.throws(()=>D.validate(models),e=>e.code==='TAKEOFF_CAPACITY');
 const representations=document([Array.from({length:64},(_,i)=>member(i))],[1],Array.from({length:64},(_,i)=>member(i+64)));
 assert.equal(D.validate(representations).excluded.length,64);representations.excluded.push(member(128));
 assert.throws(()=>D.validate(representations),e=>e.code==='TAKEOFF_CAPACITY');
});

test('R05 reader seam D49/I<T1> explicit same-source live/model is one item; identical dimensions elsewhere remain two',async()=>{
 const N=reader(),f=await readerSeam(),live=f.member(0),model=f.member(0,'model'),other=f.member(4);
 const value=document([[live,model],[other]],[7,3]),before=JSON.stringify(value);
 const session=N.createSession(f.options),answer=await session.inspect(value);
 assert.equal(answer.status,'COMPLETE',JSON.stringify(answer.diagnostics));assert.equal(session.valid(answer),true);
 assert.equal(answer.itemCount,2);assert.deepEqual(answer.items.map(item=>item.itemKey),[3,7]);
 assert.deepEqual(answer.items.map(item=>item.L),[4000,4000]);assert.equal(answer.items.find(item=>item.itemKey===7).aliases.length,2);
 assert.equal(answer.accounting.rawRepresentedLengthMm,12000);assert.equal(answer.accounting.physicalItemLengthMm,8000);
 assert.equal(answer.accounting.removedAliasLengthMm,4000);assert.equal(JSON.stringify(value),before);
 assert.ok(f.calls.replay>0&&f.calls.snapshot>=2,'every model is replayed and both saved scenes read');
});

test('R05 reader seam I<T1> same K3 source under distinct itemKeys is INCOMPLETE and never silently merged',async()=>{
 const N=reader(),f=await readerSeam(),value=document([[f.member(0)],[f.member(0,'model')]]);
 const answer=await N.createSession(f.options).inspect(value);
 assert.equal(answer.status,'INCOMPLETE');assert.ok(codes(answer).includes('DUPLICATE_SOURCE_NEEDS_REVIEW'));
 assert.deepEqual(answer.items,[]);assert.equal(answer.itemCount,null);assert.equal(answer.rawRows.length,2);
 assert.equal(value.items.length,2,'the declaration remains explicit for review');
});

test('R05 reader seam I<T1> equal geometry cannot license grouping distinct typed source identities',async()=>{
 const N=reader(),f=await readerSeam(),value=document([[f.member(0),f.member(4)]]);
 const answer=await N.createSession(f.options).inspect(value);
 assert.notEqual(answer.status,'COMPLETE');assert.deepEqual(answer.items,[]);
 assert.ok(codes(answer).includes('TAKEOFF_GROUP_SOURCE_MISMATCH'));
});

test('R05 reader seam I<T1> K3 unknown, replaced and conflict retain both typed verdicts and refuse the whole set',async()=>{
 const N=reader();
 for(const state of ['unknown','replaced','conflict']){
  const f=await readerSeam(),value=document([[f.member(0)],[f.member(4)]]);
  const node=f.current.nodes.find(n=>n.key==='timber:0');
  if(state==='unknown')delete node.incarnation;
  else if(state==='replaced')node.incarnation='f'.repeat(32)+':77';
  else f.current.nodes.find(n=>n.key==='boundary:1').incarnation=node.incarnation;
  const answer=await N.createSession(f.options).inspect(value);
  assert.equal(answer.status,'INCOMPLETE',state);assert.ok(codes(answer).includes('TAKEOFF_SOURCE_NOT_CONTINUOUS'),state);
  assert.deepEqual(answer.items,[],state+' cannot keep the other valid item');assert.equal(answer.itemCount,null);
  const diagnostic=answer.diagnostics.find(d=>d.code==='TAKEOFF_SOURCE_NOT_CONTINUOUS'&&d.member[3]===0);
  assert.deepEqual(diagnostic.detail.roots.map(root=>[root.kind,root.id,root.status]),[['timber',0,state],['placement',0,'continuous']]);
 }
});

test('R05 reader seam I<T1> a valid representative cannot conceal a failed model alias',async()=>{
 const N=reader(),f=await readerSeam(),value=document([[f.member(0),f.member(0,'model')]]);
 const answer=await N.createSession({...f.options,replayModel:async()=>true}).inspect(value);
 assert.equal(answer.status,'INCOMPLETE');assert.ok(codes(answer).includes('TAKEOFF_MODEL_REPLAY_MISMATCH'));
 assert.deepEqual(answer.items,[]);assert.equal(answer.itemCount,null);
});

test('R05 reader scope I59(b) continuous roots on a different actual placement are INVALID SCOPE_STALE',async()=>{
 const N=reader(),f=await readerSeam(),misplaced=f.member(0),other=f.member(4);
 misplaced.placement=clone(other.placement);
 misplaced.definitionPin.placement=other.definitionPin.placement;
 misplaced.effectivePin.placement=other.effectivePin.placement;
 const Identity=require('../geometry-web/identity-ledger.js'),Inspector=require('../geometry-web/source-inspector.js');
 const roots=['timber','placement'].map(kind=>({role:kind,kind,id:misplaced[kind].id,incarnation:misplaced[kind].mark}));
 assert.deepEqual(Identity.judgeRoots({roots},Inspector.index(f.current)).map(root=>root.status),['continuous','continuous'],
  'both roots exist continuously; the refusal is about the declared scope');
 const answer=await N.createSession(f.options).inspect(document([[misplaced],[other]]));
 assert.equal(answer.status,'INVALID');assert.ok(codes(answer).includes('SCOPE_STALE'));
 assert.deepEqual(answer.items,[]);assert.equal(answer.itemCount,null,'a different valid item cannot produce a partial plan');
});

test('R05 reader seam I<T1> exact support-source definition changes cannot hide behind equal row dimensions',async()=>{
 const N=reader(),f=await readerSeam({support:true}),value=document([[f.member(0,'model')]]);
 assert.equal((await N.createSession(f.options).inspect(value)).status,'COMPLETE','synthetic support seam baseline');
 f.current.nodes.find(n=>n.key==='timber:8').definitionFingerprint='9'.repeat(64);
 const answer=await N.createSession(f.options).inspect(value);
 assert.equal(answer.status,'INCOMPLETE');assert.ok(codes(answer).includes('TAKEOFF_SOURCE_CONTENT_CHANGED'));
 assert.deepEqual(answer.items,[],'unchanged end face and dimensions cannot prove unchanged support source');
});

test('R05 reader seam I62 EMPTY needs no native read; stale and cancelled receipts cannot authorize planning',async()=>{
 const N=reader(),f=await readerSeam(),session=N.createSession(f.options);
 const empty=await session.inspect(document([]));assert.equal(empty.status,'EMPTY');assert.equal(empty.itemCount,0);
 assert.deepEqual(f.calls,{source:0,references:0,snapshot:0,replay:0});
 const value=document([[f.member(0)]]),complete=await session.inspect(value);assert.equal(session.valid(complete),true);
 const copied=clone(complete);assert.equal(session.valid(copied),false,'caller-provided COMPLETE does not create a native receipt');
 f.step();assert.equal(session.valid(complete),false);
 const again=await session.inspect(value);assert.equal(session.valid(again),true);session.cancel();assert.equal(session.valid(again),false);
});

test('R05 I62 all 53 inherited cutting-plan/1 JSON outputs and CSV bytes remain exact',async()=>{
 const C=require('../geometry-web/cutting-plan.js'),Settings=require('../geometry-web/cutting-settings.js');
 const inputs=legacy.cases();assert.equal(inputs.length,53);
 for(const input of inputs){
  const expected=golden.cases.find(row=>row.id===input.id);let actual;
  try{if(input.action==='transition')actual={value:JSON.stringify(Settings.transition(input.previous,input.value))};
   else{const plan=await C.evaluate(input.references,input.settings,input.request);actual={plan:JSON.stringify(plan),csv:plan.status==='COMPLETE'?C.csv(plan):null};}}
  catch(error){actual={error:{code:error.code??null,message:error.message}};}
  const wanted=expected.error?{error:expected.error}:expected.value?{value:expected.value}:{plan:expected.plan,csv:expected.csv};
  assert.deepEqual(actual,wanted,input.id);
  if(typeof actual.csv==='string')assert.ok(Buffer.from(actual.csv).equals(Buffer.from(expected.csv)),input.id+' CSV UTF-8 bytes');
 }
});

test('R05 planner seam D49/R48 no-alias common-domain /2 cutting body matches /1 byte for byte',async()=>{
 const C=planner();let checked=0;
 for(const expected of golden.cases.filter(c=>c.nativeRows&&JSON.parse(c.plan).status==='COMPLETE')){
  const old=JSON.parse(expected.plan),input=legacy.cases().find(c=>c.id===expected.id);
  if(expected.nativeRows.some(row=>row.assembly))continue;
  const sorted=[...expected.nativeRows].sort((a,b)=>a.id-b.id),keys=new Map(sorted.map((row,index)=>[row.id,index+1]));
  const read=plannerRead(expected.nativeRows,expected.nativeRows.map(row=>keys.get(row.id)));
  const plan=await C.evaluate(read,input.settings);assert.equal(plan.status,'COMPLETE',expected.id);
  assert.equal(JSON.stringify(arithmeticProjection(plan.groups)),JSON.stringify(arithmeticProjection(old.groups)),expected.id+' shared body bytes');
  assert.deepEqual(pieces(plan).map(piece=>piece.itemKey),pieces(old).map(piece=>keys.get(piece.timberId)),expected.id+' demand order');
  assert.equal(C.verify(plan),true);checked++;
 }
 assert.ok(checked>=14,'every ordinary successful legacy-row case is exercised');
});

test('R05 planner seam R48 equal lengths order by itemKey, independent of typed timber id',async()=>{
 const C=planner(),rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,2));
 rows[0].id=3;rows[1].id=1;
 const read=plannerRead(rows,[2,9]),plan=await C.evaluate(read,legacy.settings(6000,0));
 assert.equal(plan.status,'COMPLETE');assert.deepEqual(pieces(plan).map(p=>p.itemKey),[2,9]);
 assert.deepEqual(pieces(plan).map(p=>p.representative[3]),[3,1]);
 assert.ok(pieces(plan).every(p=>!Object.hasOwn(p,'timberId')),'/2 never substitutes itemKey into a timberId field');
});

test('R05 planner seam D<T1>/R50 schema and provenance retain aliases without adding cutting demands',async()=>{
 const C=planner(),rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,1)),read=plannerRead(rows,[41]);
 const alias=clone(read.items[0].aliases[0]);alias.kind='model';alias.recordId='model-copy';alias.recordSha256='f'.repeat(64);
 read.items[0].aliases.push(alias);
 const before=JSON.stringify(read),plan=await C.evaluate(read,legacy.settings());
 assert.equal(plan.schema,'cutting-plan/2');assert.equal(plan.units,'mm');assert.equal(plan.status,'COMPLETE');
 assert.equal(plan.takeoffFingerprint,read.attachmentFingerprint);assert.equal(plan.sourceReadsFingerprint,read.sourceReadsFingerprint);
 assert.match(plan.settingsFingerprint,/^[a-f0-9]{64}$/);assert.equal(pieces(plan).length,1);
 assert.deepEqual(pieces(plan)[0].aliases,read.items[0].aliases);assert.deepEqual(pieces(plan)[0].representative,read.items[0].representative);
 assert.equal(JSON.stringify(read),before,'planning does not rewrite proven reads');
 const csv=C.csv(plan);assert.ok(csv.startsWith('\uFEFF'));assert.ok(csv.endsWith('\r\n'));
 assert.ok(csv.includes('cutting-plan/2')&&csv.includes('itemKey')&&csv.includes('model-copy'),'CSV carries /2 schema, key and representation trace');
});

test('R05 planner seam I62 rejects partial plans with required severity; EMPTY stays empty',async()=>{
 const C=planner(),rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,1));
 for(const status of ['INCOMPLETE','UNSUPPORTED','INVALID']){
  const read=plannerRead(rows);read.status=status;read.diagnostics=[{severity:status,code:'DUPLICATE_SOURCE_NEEDS_REVIEW',member:read.items[0].representative}];
  const plan=await C.evaluate(read,legacy.settings());assert.equal(plan.status,status);assert.deepEqual(plan.groups,[]);
  assert.throws(()=>C.csv(plan),'failed reads never export a partial CSV');
 }
 const empty=await C.evaluate(plannerRead([]),legacy.settings());assert.equal(empty.status,'EMPTY');assert.deepEqual(empty.groups,[]);
});

test('R05 planner seam R49/R50 verifier rejects duplicated keys and corrupted conservation before CSV',async()=>{
 const C=planner(),rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,2));
 const plan=await C.evaluate(plannerRead(rows,[11,22]),legacy.settings(6000,0));assert.equal(plan.status,'COMPLETE');
 for(const mutate of [p=>pieces(p)[1].itemKey=11,p=>pieces(p)[0].end++,p=>p.groups[0].kerfLoss++,p=>pieces(p)[0].itemKey=0]){
  const wrong=clone(plan);mutate(wrong);assert.throws(()=>C.verify(wrong));assert.throws(()=>C.csv(wrong));
 }
});

test('R05 planner trace D49/I<T1> every item shares one world and same-source aliases share both content pins',async()=>{
 const C=planner(),rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,2));
 const read=plannerRead(rows,[11,22]),alias=clone(read.items[0].aliases[0]);
 Object.assign(alias,{kind:'model',recordId:'model-alias',recordSha256:'f'.repeat(64)});
 read.items[0].aliases.push(alias);
 const plan=await C.evaluate(read,legacy.settings(6000,0));assert.equal(plan.status,'COMPLETE');assert.equal(C.verify(plan),true);
 const changes=[
  ['projectScope',p=>pieces(p)[1].aliases[0].projectScope='other-project'],
  ['scenario',p=>pieces(p)[1].aliases[0].scenario='other-scenario'],
  ...['definitionPin','effectivePin'].flatMap(pin=>['timber','placement'].map(kind=>[
   pin+'.'+kind,p=>pieces(p)[0].aliases[1][pin][kind]='8'.repeat(64)])),
 ];
 for(const [name,mutate]of changes){
  const wrong=clone(plan);mutate(wrong);
  assert.throws(()=>C.verify(wrong),name+' inconsistent world/content must refuse verification');
  assert.throws(()=>C.csv(wrong),name+' inconsistent world/content must refuse export');
 }
});

test('R05 W itemKey is distinct from native row id and aliases never duplicate shared K demand',()=>{
 const W=capability('geometry-templates/woodworking/cutting.js',['evaluateItems','verifyItems']);
 const rows=clone(golden.cases.find(c=>c.id==='ffd-success').nativeRows.slice(0,2));rows[0].itemKey=8;rows[1].itemKey=2;
 const before=JSON.stringify(rows),result={schema:'cutting-plan/2',status:'EMPTY',diagnostics:[],groups:[]};
 W.evaluateItems(rows,legacy.settings(6000,0),result);
 assert.equal(result.status,'COMPLETE');assert.deepEqual(pieces(result).map(p=>p.itemKey),[2,8]);
 assert.equal(W.verifyItems(result,[8,2]),true);assert.throws(()=>W.verifyItems(result,[8,2,3]));
 assert.equal(JSON.stringify(rows),before,'W must not overwrite native identities');
});

test('R05 D<T1>/I62 native archive persists declarations while changed source is deferred to recheck',async()=>{
 const D=declaration(),value=document([[member(0),member(0,'model')]]),bytes=await P.pack('',project(value),new Map(),zip);
 const loaded=await P.unpack(bytes,zip);assert.equal(loaded.manifest.format,'geometry-canvas/21');
 assert.deepEqual(loaded.manifest.featureAttachments,envelope(value));assert.ok(loaded.manifest.requiredCapabilities.includes(D.CAPABILITY));
 assert.equal(loaded.scene,'','saved source mismatch does not discard legal declarations');
 assert.throws(()=>P.assertProjectCapabilities(loaded.manifest,[]),'unknown capability is not silently dropped');
 P.assertProjectCapabilities(loaded.manifest,loaded.manifest.requiredCapabilities);
 const round=await P.unpack(await P.pack(loaded.scene,loaded.manifest,loaded.sources,zip),zip);
 assert.deepEqual(round.manifest.featureAttachments,loaded.manifest.featureAttachments);
});

test('R05 I62 old /1 project opens without adding takeoff declarations or changing scene/settings bytes',async()=>{
 declaration();const settings=legacy.settings(),manifest=project();
 manifest.featureAttachments={schema:P.Features.SCHEMA,records:[P.Features.record('cutting-settings',settings)]};
 const scene='',bytes=await P.pack(scene,manifest,new Map(),zip),old=await P.unpack(bytes,zip);
 assert.ok(old.manifest.requiredCapabilities.includes('cutting-plan/1'));
 assert.equal(old.manifest.requiredCapabilities.includes('timber-takeoff-sets/1'),false);
 assert.equal(old.manifest.requiredCapabilities.includes('cutting-plan/2'),false);
 assert.equal(old.manifest.featureAttachments.records.some(record=>record.kind==='timber-takeoff-sets'),false);
 const round=await P.unpack(await P.pack(old.scene,old.manifest,old.sources,zip),zip);
 assert.equal(round.scene,scene);assert.equal(JSON.stringify(round.manifest.featureAttachments),JSON.stringify(old.manifest.featureAttachments));
 assert.equal(round.manifest.format,old.manifest.format);
});

test('R05 I62 unknown schema, downgraded archive and saved runtime state reject atomically',async()=>{
 declaration();const bytes=await P.pack('',project(document()),new Map(),zip);
 for(const mutate of [m=>m.format='geometry-canvas/20',m=>m.requiredCapabilities=[],
  m=>m.featureAttachments.records[0].schema='timber-takeoff-sets/2',m=>m.projectId='other-project',
  m=>m.featureAttachments.records[0].value.items[0].members[0].L=4000,
  m=>m.featureAttachments.records[0].value.status='COMPLETE']){
  const entries=zip.unzipSync(bytes),m=JSON.parse(new TextDecoder().decode(entries['manifest.json']));mutate(m);
  entries['manifest.json']=new TextEncoder().encode(JSON.stringify(m));
  await assert.rejects(()=>P.unpack(zip.zipSync(entries),zip));
 }
});

test('R05 D<T1> ContextHistory undo restores declarations without rewinding issued itemKey',()=>{
 declaration();const initial=document([[member(0)],[member(0,'model')]]);
 const history=new P.ContextHistory(()=>({id:'r05-test-project',sources:new Map(),groups:new Map(),models:[],featureAttachments:[feature(initial)]}));
 const merged=document([[member(0),member(0,'model')]],[3]);history.push(history.snapshot(),'local','計量集合');
 history.frame.context.featureAttachments=[feature(merged)];assert.equal(history.step('undo'),true);
 const restored=history.frame.context.featureAttachments.find(record=>record.kind==='timber-takeoff-sets').value;
 assert.deepEqual(restored.items,initial.items);assert.equal(restored.nextItemKey,4);
 assert.equal(history.step('redo'),true);assert.deepEqual(history.frame.context.featureAttachments.find(record=>record.kind==='timber-takeoff-sets').value,merged);
});
