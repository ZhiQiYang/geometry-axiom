'use strict';

// H7：獨立完整木料網格裁判的 T。範例由明列長方體與切分組成；
// 不呼叫產品 triangulator/verifier，不把「恰 8 點」當完整性的條件。
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const file=path.join(__dirname,'stage2_mesh_contract.cjs'),present=fs.existsSync(file);
const M=present?require(file):null,opt={skip:!present&&'缺 P，先由具名存在斷言拒絕。'};
const run=(name,body)=>test(name,opt,body),copy=value=>structuredClone(value);
const features=[['START','END'],['B0','B1'],['A0','A1']];
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
function reference(id=0) { return {id,geometry:{surface:7,origin:[0,0,0],axes:[[1,0,0],[0,1,0],[0,0,1]],length:120,A:20,B:30}}; }
function nativePoint(g,p) { return g.origin.map((v,d)=>v+p[0]*g.axes[0][d]+p[1]*g.axes[1][d]+p[2]*g.axes[2][d]); }
function shellIndices(object) { object.boundary_shells=[{id:0,role:'outer',triangles:object.triangles.map((_,i)=>i)}]; }
function mesh(ref,split=false) {
  const g=ref.geometry,ext=[g.length,g.A,g.B],cuts=ext.map(n=>split?[0,Math.floor(n/2),n]:[0,n]);
  const points=[],triangles=[],sources=[],index=new Map();
  const vertex=p=>{const key=p.join(',');if(!index.has(key)){index.set(key,points.length);points.push(p);}return index.get(key);};
  for(let axis=0;axis<3;axis++)for(let side=0;side<2;side++) {
    const [u,v]=[0,1,2].filter(k=>k!==axis);
    for(let i=0;i<cuts[u].length-1;i++)for(let j=0;j<cuts[v].length-1;j++) {
      let local=[[cuts[u][i],cuts[v][j]],[cuts[u][i+1],cuts[v][j]],[cuts[u][i+1],cuts[v][j+1]],[cuts[u][i],cuts[v][j+1]]]
        .map(p=>{const q=[0,0,0];q[axis]=side?ext[axis]:0;q[u]=p[0];q[v]=p[1];return q;});
      const n=cross(local[1].map((x,d)=>x-local[0][d]),local[2].map((x,d)=>x-local[0][d]));
      if((n[axis]>0)!==Boolean(side))local=[local[0],local[3],local[2],local[1]];
      const ids=local.map(p=>vertex(nativePoint(g,p)));
      for(const tri of [[ids[0],ids[1],ids[2]],[ids[0],ids[2],ids[3]]]) {
        triangles.push(tri);sources.push([{origin:{kind:'timber',id:ref.id},feature:features[axis][side],placement_id:g.surface,boundary_id:1,
          loop_index:-1,edge_index:-1,operation_path:[],role:'boundary',normal_sign:1}]);
      }
    }
  }
  const object={root:{kind:'timber',id:ref.id},member_path:[],role:'geometry',status:'COMPLETE',representation:'mesh',closure:'closed',component:0,
    vertices_mm:points,triangles,face_sources:sources,volume_mm3:String(BigInt(g.length)*BigInt(g.A)*BigInt(g.B))};
  shellIndices(object);return object;
}
function reject(edit,marker,{split=true}={}) {
  const refs=[reference()],objects=[mesh(refs[0],split)];edit(objects,refs);
  const r=M.verifyTimberMeshes(objects,refs);assert.equal(r.ok,false,marker);
  if(marker)assert.ok(r.errors.some(e=>e.includes(marker)),JSON.stringify(r.errors));
}
function removeTriangles(object,predicate) {
  const keep=object.triangles.map((_,i)=>i).filter(i=>!predicate(i));
  object.triangles=keep.map(i=>object.triangles[i]);object.face_sources=keep.map(i=>object.face_sources[i]);shellIndices(object);
}
function overlapGap(object) {
  // START 面右下 10×15 矩形平移 5：總面積、體積和不變，卻重疊並留缺口。
  const indexes=object.triangles.map((_,i)=>i).filter(i=>object.face_sources[i][0].feature==='START'&&
    object.triangles[i].every(j=>object.vertices_mm[j][1]>=10&&object.vertices_mm[j][2]<=15));
  assert.equal(indexes.length,2);
  const ids=new Map();
  for(const i of indexes)object.triangles[i]=object.triangles[i].map(old=>{
    if(!ids.has(old)){const p=[...object.vertices_mm[old]];p[1]-=5;ids.set(old,object.vertices_mm.length);object.vertices_mm.push(p);}return ids.get(old);
  });
}

test('H7_MESH_CONTRACT_PRESENT',()=>assert.ok(present,'H7_MESH_CONTRACT_PRESENT：尚未加入完整網格裁判。'));
run('H7_MESH_EIGHT_CORNER_BOX_IS_COMPLETE',()=>{
  const r=reference(),checked=M.verifyTimberMeshes([mesh(r)],[r]);assert.equal(checked.ok,true,JSON.stringify(checked.errors));
  assert.equal(checked.corners.length,8);assert.equal(checked.meshes[0].volumeMm3,'72000');
});
run('H7_MESH_NATIVE_LEGAL_SUBDIVISION_MORE_THAN_EIGHT',()=>{
  const r=reference(),object=mesh(r,true);assert.ok(object.vertices_mm.length>8);assert.ok(object.triangles.length>12);
  const checked=M.verifyTimberMeshes([object],[r]);assert.equal(checked.ok,true,JSON.stringify(checked.errors));assert.equal(checked.corners.length,8);
});
run('H7_MESH_SIGNED_NATIVE_AXES_AND_TRANSLATED_ORIGIN',()=>{
  const r=reference();r.geometry.origin=[200,40,100];r.geometry.axes=[[-1,0,0],[0,0,1],[0,1,0]];
  const checked=M.verifyTimberMeshes([mesh(r,true)],[r]);assert.equal(checked.ok,true,JSON.stringify(checked.errors));
});
run('H7_MESH_VOLUME_IS_EXACT_BEYOND_BINARY64',()=>{
  const r=reference();Object.assign(r.geometry,{length:100000000,A:100000000,B:100000000});
  const checked=M.verifyTimberMeshes([mesh(r)],[r]);assert.equal(checked.ok,true,JSON.stringify(checked.errors));assert.equal(checked.meshes[0].volumeMm3,'1000000000000000000000000');
});
run('H7_MESH_READ_ONLY_INPUTS',()=>{
  const r=reference(),objects=[mesh(r,true)],before=JSON.stringify([objects,r]);M.verifyTimberMeshes(objects,[r]);assert.equal(JSON.stringify([objects,r]),before);
});
run('H7_MESH_ID_ZERO_IS_REAL_MEMBER',()=>{const r=reference(0);assert.equal(M.verifyTimberMeshes([mesh(r)],[r]).ok,true);});
run('H7_MESH_EMPTY_INPUT_IS_NOT_COMPLETE',()=>assert.equal(M.verifyTimberMeshes([],[]).ok,false));
for(const [name,marker,edit] of [
  ['DUPLICATE_OBJECT','MEMBER_SET',o=>o.push(copy(o[0]))],['MISSING_OBJECT','MEMBER_SET',o=>o.pop()],
  ['FOREIGN_ROOT_KIND','MEMBER_SET',o=>o[0].root.kind='placement'],
  ['INVALID_NATIVE_AXES','NATIVE',(o,r)=>r[0].geometry.axes[0]=[2,0,0]],
  ['WRONG_HOST_SOURCE','SOURCE_HOST',o=>o[0].face_sources[0][0].placement_id=8],
  ['WRONG_SOURCE_ID','SOURCE_ID',o=>o[0].face_sources[0][0].origin.id=9],
  ['WRONG_NATIVE_FACE_IDENTITY','SOURCE_FACE',o=>o[0].face_sources[0][0].feature='END'],
  ['MISSING_FACE_SOURCE','SOURCE_SHAPE',o=>o[0].face_sources.pop()],
  ['TRANSLATED_GEOMETRY','NATIVE_BOUNDS',o=>o[0].vertices_mm.forEach(p=>p[0]++)],
  ['MISSING_WHOLE_FACE','FACE_COVERAGE',o=>removeTriangles(o[0],i=>o[0].face_sources[i][0].feature==='START')],
  ['MISSING_ONE_TRIANGLE','CLOSED_EDGES',o=>removeTriangles(o[0],i=>i===0)],
  ['DUPLICATE_TRIANGLE','TRIANGLE_DUPLICATE',o=>{o[0].triangles.push(copy(o[0].triangles[0]));o[0].face_sources.push(copy(o[0].face_sources[0]));shellIndices(o[0]);}],
  ['BALANCED_OVERLAP_AND_GAP','FACE_OVERLAP',o=>overlapGap(o[0])],
  ['INWARD_TRIANGLE','OUTWARD',o=>o[0].triangles[0].reverse()],
  ['NONPLANAR_SURFACE','BOUNDARY_PLANE',o=>{const i=o[0].vertices_mm.findIndex(p=>p[0]===0&&p[1]===10&&p[2]===15);assert.ok(i>=0);o[0].vertices_mm[i][0]=1;}],
  ['REPORTED_VOLUME','VOLUME',o=>o[0].volume_mm3='72001'],['FLOAT_VOLUME','VOLUME',o=>o[0].volume_mm3=72000],
  ['WRONG_STATUS','STATUS',o=>o[0].status='EMPTY'],['WRONG_CLOSURE','STATUS',o=>o[0].closure='open'],
  ['SHELL_TRIANGLE_COVERAGE','SHELL',o=>o[0].boundary_shells[0].triangles.pop()],
  ['DUPLICATE_VERTEX','VERTEX_UNIQUE',o=>o[0].vertices_mm.push(copy(o[0].vertices_mm[0]))],
  ['NAN_VERTEX','VERTEX',o=>o[0].vertices_mm[0][0]=NaN],
]) run('H7_MESH_'+name+'_REJECTED',()=>reject(edit,'H7_MESH_'+marker));
run('H7_MESH_SAME_GLOBAL_BOUNDS_CANNOT_SWAP_MEMBER_GEOMETRY',()=>{
  const a=reference(0),b=reference(1);b.geometry.origin=[300,0,0];b.geometry.surface=8;
  const objects=[mesh(a,true),mesh(b,true)];[objects[0].root.id,objects[1].root.id]=[1,0];
  for(const object of objects)for(const row of object.face_sources)for(const source of row){source.origin.id=object.root.id;source.placement_id=object.root.id===0?7:8;}
  const r=M.verifyTimberMeshes(objects,[a,b]);assert.equal(r.ok,false);assert.ok(r.errors.some(e=>e.includes('H7_MESH_NATIVE_BOUNDS')));
});
run('H7_MESH_MISSING_NATIVE_CORNER_REJECTED',()=>reject(o=>o[0].vertices_mm.pop(),'H7_MESH_TRIANGLE_INDEX',{split:false}));
run('H7_MESH_CLOSED_FLAG_CANNOT_REPLACE_TOPOLOGY',()=>reject(o=>{o[0].triangles.pop();o[0].face_sources.pop();shellIndices(o[0]);},'H7_MESH_CLOSED_EDGES'));
