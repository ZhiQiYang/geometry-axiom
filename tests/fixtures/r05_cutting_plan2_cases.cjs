'use strict';
/* R05 S1 unit-test seams. The old snapshot is a recorded native fixture, but
 * this helper adds K3 marks and injects reads/replay. It is deliberately NOT
 * evidence that a current native executable generated those facts. Real native
 * execution is covered by test_r05_cutting_native.py and its native actor. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const P=require('../../geometry-web/project-store.js'),I=require('../../geometry-web/identity-ledger.js');
const S=require('../../geometry-web/source-inspector.js');
const Schedule=require('../../geometry-web/timber-supports.js')(require('../../geometry-web/timber-schedule.js'));
const oldSnapshots=require('./model_snapshot_schedule.json');
const golden=require('./cutting_legacy_cd4bc880.json');
const legacy=require('../cutting_legacy_cases.js');
const clone=x=>JSON.parse(JSON.stringify(x));
const hash='b'.repeat(64),mark=n=>'a'.repeat(32)+':'+n;
const tuple=m=>[m.kind,m.kind==='model'?m.recordId:null,'timber',m.timber.id,'placement',m.placement.id];
function capability(relative,exports){
 const file=path.resolve(__dirname,'../..',relative);
 assert.ok(fs.existsSync(file),'R05 S1 capability must exist: '+relative);
 const api=require(file);
 for(const name of exports)assert.equal(typeof api[name],'function','R05 S1 capability '+relative+' exports '+name);
 return api;
}
function member(id,kind='live',recordId='model-1'){
 return {kind,projectScope:'r05-test-project',scenario:'main',
  timber:{kind:'timber',id,mark:mark(id+1)},placement:{kind:'placement',id:0,mark:mark(100)},
  definitionPin:{timber:hash,placement:hash},effectivePin:{timber:hash,placement:hash},
  ...(kind==='model'?{recordId,recordSha256:'c'.repeat(64)}:{})};
}
function document(groups=[[member(0)]],keys=groups.map((_,i)=>i+1),excluded=[]){
 return {schema:'timber-takeoff-sets/1',projectScope:'r05-test-project',scenario:'main',
  nextItemKey:keys.length?Math.max(...keys)+1:1,
  items:groups.map((members,i)=>({itemKey:keys[i],members:clone(members),representative:tuple(members[0])})),excluded:clone(excluded)};
}
function readerSeamInput(){
 const sample=clone(oldSnapshots.ordinary[0]);
 for(const graph of [sample.snapshot,sample.packageSnapshot]){
  graph.identityLedger={schema:'identity-ledger/1',active:true};
  graph.nodes.forEach((node,index)=>node.incarnation=mark(index+1));
 }
 return sample;
}
async function readerSeam({support=false}={}){
 const sample=readerSeamInput();
 if(support){
  for(const graph of [sample.snapshot,sample.packageSnapshot]){
   const source=clone(graph.nodes.find(node=>node.key==='timber:0'));
   Object.assign(source,{key:'timber:8',id:'8',incarnation:mark(80),definitionFingerprint:'8'.repeat(64)});
   graph.nodes.push(source);
   graph.edges.push({from:'timber:8',to:'placement:0',relation:'position',field:'surface',active:true});
   const reference=clone(graph.timberReferences.timbers.find(row=>row.id===0));reference.id=8;
   graph.timberReferences.timbers.push(reference);
   const finish=graph.timberSupports.entries.find(entry=>entry.id===0).finish;
   Object.assign(finish.relation,{kind:'timber-face',source:{kind:'timber',id:8},
    edgeIndex:null,holeIndex:null,localFace:'A0',normalWorld:[-1,0,0]});
   graph.timberReferences.timberSupports=clone(graph.timberSupports);
  }
 }
 const baseline=S.index(sample.snapshot);
 sample.record.sourceIdentity=I.buildSourceIdentity({...sample.record.input,boundary_id:sample.record.source.boundary_id},baseline.nodes);
 P.validateSpaceModel(sample.record);await P.validateSpaceModelHashes(sample.record);
 const recordSha256=await P.sha(new TextEncoder().encode(JSON.stringify(sample.record)));
 let current=clone(sample.snapshot);current.live=true;delete current.timberReferences;
 let references=clone(sample.snapshot.timberReferences),revision=0;
 let owner={id:'r05-test-project',models:[sample.record]};
 const calls={source:0,references:0,snapshot:0,replay:0};
 const options={context:()=>owner,stamp:()=>revision,scenario:()=>'main',
  read:async()=>{calls.source++;return clone(current);},
  readReferences:async()=>{calls.references++;return clone(references);},
  readSnapshot:async scene=>{calls.snapshot++;assert.ok([sample.record.input.base_scene,sample.record.result.timbers.definitions.base_scene].includes(scene),'reader requests an exact saved source');return clone(sample.snapshot);},
  replayModel:async record=>{calls.replay++;assert.deepEqual(record,sample.record);return clone(sample.record.result);},
  project:P,timberSchedule:Schedule};
 function savedMember(id,kind='live'){
  const timber=baseline.nodes.get('timber:'+id),placement=baseline.nodes.get('placement:'+timber.surface);
  return {kind,projectScope:owner.id,scenario:'main',timber:{kind:'timber',id,mark:timber.incarnation},
   placement:{kind:'placement',id:timber.surface,mark:placement.incarnation},
   definitionPin:{timber:timber.definitionFingerprint,placement:placement.definitionFingerprint},
   effectivePin:{timber:timber.valueFingerprint,placement:placement.valueFingerprint},
   ...(kind==='model'?{recordId:sample.record.id,recordSha256}:{})};
 }
 return {sample,current,references,options,calls,member:savedMember,
  step(){revision++;},replaceOwner(){owner={...owner};},
  setCurrent(value){current=value;},setReferences(value){references=value;}};
}
/* Planner seam: a native reader result at the H/W boundary. It proves only
 * planning policy/serialization and must never stand in for a native receipt. */
function plannerRead(rows,keys=rows.map((_,i)=>i+1)){
 const items=rows.map((row,i)=>{
  const m=member(row.id);m.placement.id=row.surface;
  return {itemKey:keys[i],A:row.A,B:row.B,L:row.L,material:null,nativeRow:clone(row),
   representative:tuple(m),aliases:[{...m,sourceFingerprint:row.sourceFingerprint||'a'.repeat(64)}]};
 });
 return {schema:'timber-takeoff-read/1',status:items.length?'COMPLETE':'EMPTY',diagnostics:[],rawRows:[],items,
  itemCount:items.length,attachmentFingerprint:'d'.repeat(64),sourceReadsFingerprint:'e'.repeat(64),
  sourceReads:{live:{sourceFingerprint:'a'.repeat(64),revision:1},models:[]}};
}
function arithmeticProjection(groups){
 return groups.map(group=>({stockTypeKey:group.stockTypeKey,stockType:group.stockType,kerf:group.kerf,
  newStockCount:group.newStockCount,stocks:group.stocks.map(stock=>({label:stock.label,length:stock.length,
   headTrim:stock.headTrim,tailTrim:stock.tailTrim,pieces:stock.pieces.map(piece=>({surface:piece.surface,
    L:piece.L,allowance:piece.allowance,C:piece.C,seq:piece.seq,start:piece.start,end:piece.end})),
   tail:stock.tail,cuts:stock.cuts,leftover:stock.leftover})),unusedRemnants:group.unusedRemnants,
  kerfLoss:group.kerfLoss,trimLoss:group.trimLoss}));
}
const pieces=plan=>plan.groups.flatMap(group=>group.stocks.flatMap(stock=>stock.pieces));
module.exports={clone,capability,member,tuple,document,readerSeam,plannerRead,arithmeticProjection,pieces,golden,legacy,P};
