const {test}=require('node:test'),assert=require('node:assert/strict');
const core=require('../geometry-web/timber-schedule.js'),S=require('../geometry-web/timber-supports.js')(core);
const hash='a'.repeat(64),clone=x=>JSON.parse(JSON.stringify(x));
const timber=(id,surface=0)=>({id,role:'primary',geometry:{surface,length:2960,A:27,B:33,dir:'+v',side:'+n',
  origin:[514,20,2500],axes:[[0,1,0],[-1,0,0],[0,0,1]]},definition:{anchor:'at-line guide 0',selector:''}});
const endpoint=(id,face,at,normal)=>({status:'exact',at,crossRange:[487,514],relation:{kind:'timber-face',
  source:{kind:'timber',id},localFace:face,normalWorld:normal,owner:null,surface:0,
  stop:{axis:'v',at,range:[0,4000],fixity:'fixed'}}});
function refs(){return {ok:true,sourceFingerprint:hash,timbers:[timber(7),timber(8),timber(0),timber(91)],engineeringSources:[],
  timberSupports:{schema:'native-timber-supports/1',sourceFingerprint:hash,entries:[7,8].map(id=>({id,surface:0,owner:null,
    start:endpoint(0,'B1',20,[0,1,0]),finish:endpoint(91,'B0',2980,[0,-1,0])}))}};}

test('decorates each native placement once and preserves typed zero support and surface identities',()=>{
  const r=refs(),before=JSON.stringify(r),s=S.derive(r,0,[7,8]);
  assert.deepEqual(s.ids,[7,8]);assert.equal(s.rows[0].supports.start.relation.source.id,0);
  assert.equal(s.supportSourceFingerprint,hash);
  assert.equal(s.rows[0].selector,'依 R6 自動推導');
  assert.match(S.sourceText(s.rows[0]),/角材 0／B1/);
  assert.equal(JSON.stringify(r),before);
  s.rows[0].supports.start.relation.source.id=99;assert.equal(r.timberSupports.entries[0].start.relation.source.id,0);
  assert.deepEqual(S.derive(r,0,[8]).ids,[8]);
});

test('missing bridge capability, missing entry and unknown relation stay unknown',()=>{
  const r=refs();delete r.timberSupports;
  assert.equal(S.derive(r,0).rows[0].supports.start.status,'unknown');
  const partial=refs();partial.timberSupports.entries.shift();
  assert.equal(S.derive(partial,0).rows[0].supports.finish.status,'unknown');
  partial.timberSupports.entries[0].finish={status:'unknown',relation:{source:{id:99}}};
  assert.deepEqual(S.derive(partial,0).rows[1].supports.finish,{status:'unknown',relation:null});
  assert.match(S.sourceText(S.derive(partial,0).rows[1]),/末端：未知/);
});

test('rejects stale source fingerprint, unknown schema and malformed exact provenance instead of guessing',()=>{
  for(const mutate of [
    r=>r.timberSupports.sourceFingerprint='b'.repeat(64),
    r=>r.timberSupports.schema='native-timber-supports/2',
    r=>r.timberSupports.sourceFingerprint=null,
    r=>r.timberSupports.entries[0].start.relation.source.id=null,
    r=>r.timberSupports.entries[0].start.relation.localFace='min_v',
    r=>r.timberSupports.entries[0].start.relation.normalWorld=[0,0,0],
    r=>r.timberSupports.entries[0].start.relation.stop.range=[0,500],
    r=>r.timberSupports.entries[0].start.relation.source.id=7,
    r=>r.timberSupports.entries[0].start.relation.surface=9,
    r=>r.timberSupports.entries[0].surface=9,
  ]){const r=refs();mutate(r);assert.throws(()=>S.derive(r,0),/核對|一致/);}
});

test('duplicate projection identities reject rather than causing double counting or silent replacement',()=>{
  const r=refs();r.timberSupports.entries.push(clone(r.timberSupports.entries[0]));
  assert.throws(()=>S.derive(r,0),/重複/);
});

test('boundary and embedded placement edges keep different typed sources; hole zero is exact',()=>{
  const r=refs(),e=r.timberSupports.entries[0];
  e.start.relation={kind:'hole-edge',source:{kind:'boundary',id:1},edgeIndex:2,holeIndex:0,localFace:null,normalWorld:null,owner:null,
    surface:0,stop:{axis:'v',at:20,range:[0,4000],fixity:'fixed'}};
  e.finish.relation={kind:'outline-edge',source:{kind:'placement',id:0},edgeIndex:1,holeIndex:null,localFace:null,normalWorld:null,owner:null,
    surface:0,stop:{axis:'v',at:2980,range:[0,4000],fixity:'fixed'}};
  const row=S.derive(r,0).rows[0];assert.match(S.sourceText(row),/邊界 1／h0e2/);assert.match(S.sourceText(row),/承載面 0／e1/);
  e.start.relation.source.id=0;assert.throws(()=>S.derive(r,0),/核對/);
  // R41 preserves the ordered native source/segment/total triples, including overlaps.
  const edgeKey=[['e2',1,3],['h0e3',0,1],['c17:u-',0,1],['b6:v+',2,4]];
  const derived=refs(),relation=derived.timberSupports.entries[0].start.relation={
    kind:'derived-edge',source:{kind:'placement',id:0},edgeKey,localFace:null,normalWorld:null,owner:null,
    surface:0,stop:{axis:'v',at:20,range:[0,4000],fixity:'fixed'}};
  assert.doesNotThrow(()=>S.derive(derived,0),'U1_R41_NATIVE_DERIVED_EDGE_KEY_ACCEPTED');
  const schedule=S.derive(derived,0),generated=schedule.rows[0];
  assert.deepEqual(generated.supports.start.relation,relation);
  assert.match(S.sourceText(generated),/承載面 0／衍生邊/);
  assert.ok(S.sourceText(generated).includes(JSON.stringify(edgeKey)),'U1_R41_DISPLAY_WHOLE_ORDERED_KEY');
  const [headers,...lines]=parseCSV(S.csv(schedule));
  const matching=lines.filter(line=>line[headers.indexOf('timber_id')]===String(generated.id));
  assert.equal(matching.length,1,'U1_R41_ONE_EXPORTED_NATIVE_ID');
  assert.deepEqual(JSON.parse(matching[0][headers.indexOf('start_support_provenance')]).relation.edgeKey,edgeKey);
  for(const invalid of [null,[],[['e2',0]],[['e2',0,0]],[['e2',1,1]],[['e2',-1,2]],
    [['ellipsis',0,1]],[['e02',0,1]],[['c1:z+',0,1]],[['h0e1',0.5,2]],[['e2',0,1],['e2',0,1]]]){
    const bad=clone(derived);bad.timberSupports.entries[0].start.relation.edgeKey=invalid;
    assert.throws(()=>S.derive(bad,0),/核對/,'U1_R41_INVALID_DERIVED_EDGE_KEY '+JSON.stringify(invalid));
  }
  const repeated=clone(derived);
  repeated.timberSupports.entries[0].start.relation.edgeKey=[['e2',0,2],['e2',1,2]];
  assert.throws(()=>S.derive(repeated,0),/核對/,'U1_R41_ONE_SEGMENT_PER_SOURCE_ON_AN_EDGE');
  for(const change of [r=>r.source.kind='boundary',r=>r.source.id=7,r=>r.owner={},r=>r.localFace='B0',r=>r.normalWorld=[0,1,0]]){
    const bad=clone(derived);change(bad.timberSupports.entries[0].start.relation);
    assert.throws(()=>S.derive(bad,0),/核對/,'U1_R41_DERIVED_EDGE_TYPED_SOURCE');
  }
});

function owned(){
  const r=refs(),p={instanceId:4,memberId:12,bindingId:9,ruleId:7,ruleVersion:2,
    ruleFingerprint:'b'.repeat(64),bindingFingerprint:'c'.repeat(64),instanceFingerprint:'d'.repeat(64)};
  r.assembly={instances:[{fingerprint:p.instanceFingerprint,value:{source:{id:4,bindingId:9,rule:{id:7,version:2,fingerprint:p.ruleFingerprint}}},members:[{memberId:12,timberId:7}]}],
    rules:[{value:{id:7,version:2,members:[{id:12,slotId:5}]},fingerprint:p.ruleFingerprint}],
    bindings:[{value:{id:9,slots:[{slotId:5,A:{kind:'literal',value:27},B:{kind:'literal',value:33}}]},complete:true,
      fingerprint:p.bindingFingerprint,effective:[{slotId:5,A:{value:27,path:'直接值 27'},B:{value:33,path:'直接值 33'}}]}]};
  r.timberSupports.entries[0].owner=p;
  return r;
}
test('checks exact owned member and fixed source versions against the schedule dependency',()=>{
  const r=owned(),row=S.derive(r,0).rows[0];assert.equal(row.supportOwner.memberId,12);
  assert.equal(row.supportOwner.instanceFingerprint,'d'.repeat(64));
  for(const field of ['instanceId','memberId','bindingId','ruleId','ruleVersion','ruleFingerprint','instanceFingerprint','bindingFingerprint']){
    const broken=clone(r);broken.timberSupports.entries[0].owner[field]=typeof row.supportOwner[field]==='number'?99:'e'.repeat(64);
    assert.throws(()=>S.derive(broken,0),/來源無法核對/);
  }
  const broken=refs();broken.timberSupports.entries[0].owner=clone(row.supportOwner);
  assert.throws(()=>S.derive(broken,0),/來源無法核對/);
});

// Independent CSV parser: quoted line breaks must remain in a single cell.
function parseCSV(text){
  const rows=[];let row=[],cell='',quoted=false;
  for(let i=1;i<text.length;i++){
    const c=text[i];
    if(c==='"'){
      if(quoted&&text[i+1]==='"'){cell+='"';i++;}else quoted=!quoted;
    }else if(!quoted&&c===','){row.push(cell);cell='';}
    else if(!quoted&&c==='\r'&&text[i+1]==='\n'){row.push(cell);rows.push(row);row=[];cell='';i++;}
    else cell+=c;
  }
  assert.equal(quoted,false);assert.equal(cell,'');return rows;
}
test('CSV retains all original schedule cells, safe multiline labels and exact per-row provenance',()=>{
  const r=refs();r.timbers[0].definition.anchor='\t=HYPERLINK("danger")\nsecond line';
  const snapshot=S.derive(r,0,[7,8]),base=parseCSV(core.csv(snapshot)),csv=parseCSV(S.csv(snapshot));
  assert.equal(csv.length,3);assert.equal(csv[0].length,base[0].length+3);
  for(let i=0;i<base.length;i++)assert.deepEqual(csv[i].slice(0,base[i].length),base[i]);
  assert.equal(csv[1].at(-3),hash);
  assert.deepEqual(JSON.parse(csv[1].at(-2)),snapshot.rows[0].supports.start);
  assert.deepEqual(JSON.parse(csv[2].at(-1)),snapshot.rows[1].supports.finish);
  assert.match(csv[1][10],/^'\t=HYPERLINK/);
});

test('sorting and CSV export are read-only and preserve selections and unknown provenance',()=>{
  const r=refs();r.timbers[0].geometry.length=3000;
  const snapshot=S.derive(r,0,[7,8]),before=JSON.stringify(snapshot);
  assert.deepEqual(S.sorted(snapshot.rows,'length').map(r=>r.id),[8,7]);
  assert.equal(parseCSV(S.csv(snapshot,'length'))[1][1],'8');assert.equal(JSON.stringify(snapshot),before);
  delete r.timberSupports;const csv=parseCSV(S.csv(S.derive(r,0)));
  assert.deepEqual(JSON.parse(csv[1].at(-2)),{status:'unknown',relation:null});
  assert.equal(parseCSV(S.csv(S.derive(refs(),0,[]))).length,1);
});

test('surface scope includes real support placements while selection scope preserves exact quantities',()=>{
  const r=refs(),s=S.derive(r,0);
  assert.deepEqual(s.ids,[7,8,0,91]);assert.equal(s.rows.length,4);
  assert.deepEqual(s.rows[2].supports.start,{status:'unknown',relation:null});
  assert.equal(S.derive(r,0,[7,8]).rows.length,2);
});

test('exact timber supports must exist as placed native timbers on the same surface',()=>{
  for(const mutate of [
    r=>r.timberSupports.entries[0].start.relation.source.id=4294967295,
    r=>delete r.timbers.find(t=>t.id===0).geometry,
    r=>r.timbers.find(t=>t.id===0).geometry.surface=1,
    r=>r.timberSupports.entries[0].id=999,
  ]){const r=refs();mutate(r);assert.throws(()=>S.derive(r,0,[7,8]),/核對|放置|計量/);}
});

test('support owner provenance is checked against the actual owned supporting member in native assembly',()=>{
  const r=owned(),relation=r.timberSupports.entries[1].start.relation;
  relation.source.id=7;relation.owner=clone(r.timberSupports.entries[0].owner);
  assert.equal(S.derive(r,0,[8]).rows[0].supports.start.relation.owner.memberId,12);
  for(const field of ['instanceId','memberId','bindingId','ruleId','ruleVersion','ruleFingerprint','instanceFingerprint','bindingFingerprint']){
    const broken=clone(r),owner=broken.timberSupports.entries[1].start.relation.owner;
    owner[field]=typeof owner[field]==='number'?99:'e'.repeat(64);
    assert.throws(()=>S.derive(broken,0,[8]),/來源無法核對/);
  }
  const absent=clone(r);absent.timberSupports.entries[1].start.relation.owner=null;
  assert.throws(()=>S.derive(absent,0,[8]),/來源無法核對/);
});
