'use strict';
// H3 adapter contract: execute shipped functions with finite transport/DOM ports.
// The native fixture/producer and Chromium layers have their own independent tests.
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const ROOT=path.resolve(__dirname,'..');
const S=require('../geometry-web/source-inspector.js');
const Schedule=require('../geometry-web/timber-supports.js')(require('../geometry-web/timber-schedule.js'));
const clone=value=>JSON.parse(JSON.stringify(value)),hash='a'.repeat(64);
function shipped(file,name){
  const source=fs.readFileSync(path.join(ROOT,'geometry-web',file),'utf8');
  const match=new RegExp('^  (?:async )?function '+name+'\\(','m').exec(source);
  assert.ok(match,'H3_ADAPTER_FUNCTION_EXISTS:'+name);
  const rest=source.slice(match.index),next=/\n  (?:async )?function \w+\(/.exec(rest);
  assert.ok(next,'H3_ADAPTER_FUNCTION_END:'+name);return rest.slice(0,next.index);
}
function timber(id,surface,sources,bounds={min:[100,200,300],max:[1100,227,333]}){
  return {id,role:'primary',geometry:{surface,sourceBoundaryId:8,sourcePlacementIds:sources,
    length:1000,A:27,B:33,origin:[100,200,300],axes:[[1,0,0],[0,1,0],[0,0,1]],dir:'+u',side:'+n',worldBounds:clone(bounds)}};
}
const references=()=>({ok:true,sourceFingerprint:hash,timbers:[timber(1,1,[1]),timber(2,10,[1,3]),timber(3,20,[9])]});
function workspace(){
  const env={SourceInspector:S,Number,Error};vm.createContext(env);
  vm.runInContext(shipped('space-workspace.js','sourceTimbers'),env);return env;
}
const node=(kind,id,extra={})=>({key:kind+':'+id,kind,id:String(id),definitionFingerprint:hash,valueFingerprint:hash,...extra});
const edge=(from,to,field)=>({from,to,relation:'position',field,active:true});
function graphData(withSupports=true){
  const endpoint=at=>({status:'exact',at,crossRange:[200,227],relation:{kind:'derived-edge',source:{kind:'placement',id:10},
    edgeKey:[[at===100?'e3':'e1',0,1]],surface:10,localFace:null,normalWorld:null,owner:null,
    stop:{axis:'u',at,range:[0,3000],fixity:'fixed'}}});
  const data={ok:true,schema:'source-inspector/1',revision:5,sourceFingerprint:hash,complete:true,live:false,
    nodes:[node('boundary',8),node('placement',1),node('placement',3),node('placement',10),node('panel-fill',4),node('finish-surface',5),
      node('timber',1,{placed:true,surface:1,lengthAxis:'u',nativeOwner:null}),
      node('timber',2,{placed:true,surface:10,lengthAxis:'u',nativeOwner:null})],
    edges:[edge('placement:1','boundary:8','boundary'),edge('placement:3','boundary:8','boundary'),
      edge('placement:10','panel-fill:4','fill'),edge('panel-fill:4','finish-surface:5','finish'),edge('finish-surface:5','boundary:8','boundary'),
      edge('timber:1','placement:1','surface'),edge('timber:2','placement:10','surface')]};
  if(withSupports)data.timberSupports={schema:'native-timber-supports/1',sourceFingerprint:hash,
    entries:[{id:2,surface:10,owner:null,start:endpoint(100),finish:endpoint(1100)}]};
  return data;
}
function updateHarness(refs=references()){
  const values=new Map(),$=id=>{if(!values.has(id))values.set(id,{value:'',hidden:false,disabled:false,checked:false,textContent:'',innerHTML:''});return values.get(id);};
  $('muPlacement').value='1';
  const surface={id:1,boundary:8,origin:[0,0,0]},graph=S.index(graphData(false));
  const current={invalid:false,busy:false,sequence:0,surfaces:[surface],graph,profileRevision:5,sourcePin:{revision:5,fingerprint:hash},
    before:{source:{},input:{}},profileRuns:[],profileUnavailable:0};
  const calls=[],errors=[],env={$ ,session:current,SourceInspector:S,uint:n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295,
    clone,same:(a,b)=>JSON.stringify(a)===JSON.stringify(b),sourcePin:()=>({revision:5,fingerprint:hash}),
    clearReview(){},actions(){},message(){},profileSource:()=>({revision:5}),projectionFor:()=>null,validProjection:()=>false,
    obstacleChoices:()=>[],renderChoices(){calls.push('render');},invalidate:(owner,error)=>{owner.invalid=true;errors.push(error);},
    read:async command=>{calls.push(command);if(command==='boundary 8')return {loops:[{verts:[[0,0],[4000,0],[4000,3000],[0,3000]]}]};
      if(command==='references')return clone(refs);if(command==='source-inspect')return graphData(false);if(command==='dump-deidentified')return {text:'saved scene'};
      if(command==='section-profile-read')return {};throw Error(command);}};
  vm.createContext(env);vm.runInContext(shipped('model-update-app.js','choosePlacement'),env);
  return {env,current,calls,errors,$};
}
test('H3_SPACE_CANDIDATES_USE_NATIVE_SOURCE_SCOPE_AND_TRUE_HOST',()=>{
  const refs=references(),before=JSON.stringify(refs),env=workspace();
  const result=clone(env.sourceTimbers(refs,1));
  assert.deepEqual(result.map(t=>t.id),[1,2],'H3_SOURCE_SCOPE_INCLUDES_DERIVED');
  assert.deepEqual(result.map(t=>t.placement_id),[1,10],'H3_CANDIDATES_KEEP_NATIVE_HOST');
  assert.deepEqual(clone(env.sourceTimbers(refs,3)).map(t=>t.id),[2],'H3_SECOND_NATIVE_SOURCE_NOT_FIRST_PLACEMENT');
  assert.deepEqual(clone(env.sourceTimbers(refs,99)),[],'H3_UNRELATED_SOURCE_ISOLATED');
  assert.equal(JSON.stringify(refs),before,'H3_CANDIDATE_READ_ZERO_WRITE');
});
test('H3_SPACE_WORLD_BOUNDS_ARE_NATIVE_VALUES_NOT_FRONTEND_FRAME_MATH',()=>{
  const refs=references();refs.timbers=[timber(1,1,[1],{min:[-30,-40,-75],max:[800,900,-42]})];
  const result=clone(workspace().sourceTimbers(refs,1));
  assert.deepEqual([result[0].z_min,result[0].z_max],[-75,-42],'H3_NATIVE_WORLD_BOUNDS_FOLLOW_REPLY');
  assert.deepEqual([result[0].length,result[0].A,result[0].B],[1000,27,33],'H3_NATIVE_DIMENSIONS_NOT_BOUNDS');
});
test('H3_SPACE_MALFORMED_NATIVE_SCOPE_AND_BOUNDS_REFUSE_WITHOUT_PARTIAL_LIST',()=>{
  for(const [name,mutate] of [
    ['missing',g=>delete g.worldBounds],['reversed',g=>g.worldBounds.min[2]=400],['fraction',g=>g.worldBounds.max[0]=1.5],
    ['duplicateSource',g=>g.sourcePlacementIds=[1,1]],['sourceType',g=>g.sourcePlacementIds=['1']],['missingSource',g=>delete g.sourcePlacementIds]
  ]){const refs=references();mutate(refs.timbers[0].geometry);const before=JSON.stringify(refs);
    assert.throws(()=>workspace().sourceTimbers(refs,1),/原生|幾何|來源/,'H3_MALFORMED_NATIVE_REFUSES:'+name);
    assert.equal(JSON.stringify(refs),before,'H3_MALFORMED_NO_WRITE:'+name);}
});
test('H3_UPDATE_SELECTION_ADMITS_DERIVED_BUT_PRESERVES_SNAPSHOT_AND_OWNER_CHECK',async()=>{
  const h=updateHarness(),saved=JSON.stringify(h.current.before);await h.env.choosePlacement();
  assert.equal(h.current.invalid,false,'H3_UPDATE_CANDIDATE_ACCEPTED');
  assert.deepEqual(clone(h.current.timbers).map(t=>t.id),[1,2],'H3_UPDATE_DERIVED_CANDIDATE');
  assert.equal(JSON.stringify(h.current.before),saved,'H3_UPDATE_OLD_MODEL_NOT_LIVE_MUTATED');
  const wrong=updateHarness();wrong.current.graph.nodes.get('timber:2').surface=1;await wrong.env.choosePlacement();
  assert.equal(wrong.current.invalid,true,'H3_UPDATE_ACTUAL_HOST_STILL_CHECKED');
  const owned=updateHarness();owned.current.graph.nodes.get('timber:2').nativeOwner={instanceId:9};await owned.env.choosePlacement();
  assert.equal(owned.current.invalid,true,'H3_UPDATE_OWNER_REJECTION_PRESERVED');
});
test('H3_UPDATE_CANDIDATE_LABELS_REAL_HOST_AND_REQUIRES_EXPLICIT_CHECKBOX',()=>{
  const h=updateHarness();h.current.surface=h.current.surfaces[0];h.current.loops=[{verts:[[0,0],[10,0],[10,10]]}];
  h.current.timbers=references().timbers.slice(0,2);h.current.obstacles=[];h.current.projection=null;
  Object.assign(h.env,{embeddedTimberWarning:'不可納入',esc:String,json:JSON.stringify,counts(){},renderOutline(){},applyIdentityChoice(){}});
  vm.runInContext(shipped('model-update-app.js','renderChoices'),h.env);h.env.renderChoices(h.current);
  assert.match(h.$('muTimbers').innerHTML,/放置 #10/,'H3_LABEL_TRUE_DERIVED_HOST');
  assert.doesNotMatch(h.$('muTimbers').innerHTML,/\schecked(?:[\s=>])/,'H3_NEW_DERIVED_NOT_PRESELECTED');
});
test('H3_SOURCE_INSPECTOR_ACCEPTS_TYPED_DERIVED_EDGE_AND_RESOLVES_FORMAL_CHAIN',()=>{
  const data=graphData(),before=JSON.stringify(data);let g;
  assert.doesNotThrow(()=>{g=S.index(data);},'H3_DERIVED_EDGE_SUPPORTED');
  assert.deepEqual(S.resolveLocation(g,{kind:'timber',id:2}),{placementId:10,boundaryId:8},'H3_DERIVED_SOURCE_CHAIN_LOCATION');
  assert.deepEqual(g.supportEntries.get('timber:2').start,data.timberSupports.entries[0].start,'H3_NATIVE_EDGE_IDENTITY_PRESERVED');
  assert.equal(JSON.stringify(data),before,'H3_SOURCE_GRAPH_READ_ZERO_WRITE');
});
test('H3_SOURCE_INSPECTOR_REJECTS_INVALID_DERIVED_EDGE_OR_BROKEN_CHAIN',()=>{
  for(const [name,mutate] of [
    ['nullKey',d=>d.timberSupports.entries[0].start.relation.edgeKey=null],
    ['duplicateKey',d=>d.timberSupports.entries[0].start.relation.edgeKey=[['e3',0,1],['e3',0,1]]],
    ['badSegment',d=>d.timberSupports.entries[0].start.relation.edgeKey=[['e3',1,1]]],
    ['wrongHost',d=>d.timberSupports.entries[0].start.relation.source.id=1],
    ['missingFill',d=>d.edges=d.edges.filter(e=>e.field!=='fill')],
    ['wrongFinishType',d=>d.nodes.find(n=>n.kind==='finish-surface').kind='boundary'],
    ['ambiguousChain',d=>d.edges.push(clone(d.edges.find(e=>e.field==='fill')))]
  ]){const data=graphData();mutate(data);assert.throws(()=>S.index(data),/來源|衍生|支撐/,'H3_DERIVED_SUPPORT_REFUSE:'+name);}
});
test('H3_SOURCE_FRESHNESS_INCLUDES_FULL_DERIVED_EDGE_KEY',()=>{
  const old=graphData(),now=clone(old);now.timberSupports.entries[0].start.relation.edgeKey=[['e3',0,2]];
  let before,current;assert.doesNotThrow(()=>{before=S.index(old);current=S.index(now);},'H3_FRESHNESS_DERIVED_GRAPH_ACCEPTED');
  assert.equal(S.freshness(before,current,['timber:2']).contentStatus,'changed','H3_EDGE_SEGMENT_COUNT_CHANGES_SOURCE');
});
test('H3_SNAPSHOT_SCHEDULE_ADMITS_SELECTED_DERIVED_SCOPE_WITHOUT_REBINDING_HOST',()=>{
  const data=graphData(),refs=references();refs.timbers=[refs.timbers[1]];refs.timberSupports=clone(data.timberSupports);
  data.timberReferences=refs;let baseline;
  assert.doesNotThrow(()=>{baseline=S.index(data);},'H3_SCHEDULE_NATIVE_GRAPH_ACCEPTED');
  // This test exercises the adapter's strict scope/support predicate, not package
  // validation. Native producer/ZIP acceptance is an independent integration gate.
  const record={id:'saved',name:'已保存',source:{kind:'scene'},input:{mode:'plan',base_scene:'snapshot',placement_id:1,timbers:[{kind:'timber',id:2}]},result:{source_sha256:hash}};
  const result={baseline,packageBaseline:baseline,packageSourceSha:hash,graph:baseline,context:{id:'one'}};
  const before=JSON.stringify(record),project={validateSpaceModel(){}};let schedule;
  assert.doesNotThrow(()=>{schedule=S.deriveModelSchedule(record,result,Schedule,project);},'H3_SNAPSHOT_DERIVED_SOURCE_ALLOWED');
  assert.deepEqual(schedule.rows.map(r=>[r.id,r.surface,r.L,r.A,r.B]),[[2,10,1000,27,33]],'H3_SNAPSHOT_NATIVE_HOST_AND_DIMENSIONS');
  assert.equal(JSON.stringify(record),before,'H3_SNAPSHOT_READ_ZERO_WRITE');
  const unrelated=clone(record);unrelated.input.placement_id=99;
  assert.throws(()=>S.deriveModelSchedule(unrelated,result,Schedule,project),/來源|承載面/,'H3_SNAPSHOT_UNRELATED_SOURCE_REFUSED');
});
