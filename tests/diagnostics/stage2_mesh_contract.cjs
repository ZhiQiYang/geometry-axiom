'use strict';

// H7：讀取裁判；不匯入產品建模器，不重算角材料長，不改模型。
// D7 給原生長／A／B 軸與起角；R29 允許同域切格細分。
// 完整性由六個平面的覆蓋、無重疊、拓樸與精確有向體積交叉核對。
const uint=n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295;
const vector=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isSafeInteger);
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0n);
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const abs=n=>n<0n?-n:n,compare=(a,b)=>a<b?-1:a>b?1:0;
const min=values=>values.reduce((a,b)=>a<b?a:b),max=values=>values.reduce((a,b)=>a>b?a:b);
const features=[['START','END'],['B0','B1'],['A0','A1']];
const key=p=>p.join(',');

function nativeBox(reference) {
  const g=reference?.geometry;
  if(!uint(reference?.id)||!g||!uint(g.surface)||!vector(g.origin)||
    ![g.length,g.A,g.B].every(n=>Number.isSafeInteger(n)&&n>0&&n<=100000000)||
    !Array.isArray(g.axes)||g.axes.length!==3||!g.axes.every(a=>vector(a)&&a.reduce((s,v)=>s+Math.abs(v),0)===1))return null;
  const axes=g.axes.map(a=>a.map(BigInt));
  if(axes.some((a,i)=>axes.some((b,j)=>i!==j&&dot(a,b)!==0n))||dot(cross(axes[0],axes[1]),axes[2])!==1n)return null;
  const origin=g.origin.map(BigInt),extent=[g.length,g.A,g.B].map(BigInt),corners=[];
  for(const i of [0n,1n])for(const j of [0n,1n])for(const k of [0n,1n]) {
    const p=origin.map((v,d)=>v+i*extent[0]*axes[0][d]+j*extent[1]*axes[1][d]+k*extent[2]*axes[2][d]);
    if(p.some(v=>abs(v)>BigInt(Number.MAX_SAFE_INTEGER)))return null;
    corners.push(p.map(Number));
  }
  return {id:reference.id,surface:g.surface,origin,axes,extent,corners,volume:extent[0]*extent[1]*extent[2]};
}

// 凸三角形分離軸：投影只接觸（等號）沒有正面積重疊。全部採 BigInt。
function overlaps(a,b) {
  for(const triangle of [a,b])for(let i=0;i<3;i++) {
    const p=triangle[i],q=triangle[(i+1)%3],axis=[p[1]-q[1],q[0]-p[0]];
    const projection=t=>t.map(v=>v[0]*axis[0]+v[1]*axis[1]),pa=projection(a),pb=projection(b);
    if(max(pa)<=min(pb)||max(pb)<=min(pa))return false;
  }
  return true;
}

function hasOverlap(triangles) {
  const ordered=triangles.map(points=>({points,lo:min(points.map(p=>p[0])),hi:max(points.map(p=>p[0])),bottom:min(points.map(p=>p[1])),top:max(points.map(p=>p[1]))}))
    .sort((a,b)=>compare(a.lo,b.lo)||compare(a.bottom,b.bottom));
  let active=[];
  for(const item of ordered) {
    active=active.filter(other=>other.hi>item.lo);
    for(const other of active)if(other.top>item.bottom&&item.top>other.bottom&&overlaps(item.points,other.points))return true;
    active.push(item);
  }
  return false;
}

function checkTopology(triangles,vertexCount,report) {
  const edges=new Map(),links=Array.from({length:vertexCount},()=>new Map()),adjacent=triangles.map(()=>new Set());
  const link=(v,a,b)=>{if(!links[v].has(a))links[v].set(a,[]);links[v].get(a).push(b);};
  for(const [index,tri] of triangles.entries())for(let i=0;i<3;i++) {
    const a=tri[i],b=tri[(i+1)%3],c=tri[(i+2)%3],name=a<b?a+','+b:b+','+a;
    if(!edges.has(name))edges.set(name,[]);edges.get(name).push({index,a,b});
    link(a,b,c);link(a,c,b);
  }
  let closed=true;
  for(const uses of edges.values()) {
    if(uses.length!==2||uses[0].a!==uses[1].b||uses[0].b!==uses[1].a){closed=false;continue;}
    adjacent[uses[0].index].add(uses[1].index);adjacent[uses[1].index].add(uses[0].index);
  }
  if(!closed)report('H7_MESH_CLOSED_EDGES');
  for(const neighbors of links) {
    if(!neighbors.size){report('H7_MESH_UNUSED_VERTEX');continue;}
    const seen=new Set(),todo=[neighbors.keys().next().value];
    while(todo.length){const v=todo.pop();if(seen.has(v))continue;seen.add(v);todo.push(...neighbors.get(v)||[]);}
    if([...neighbors.values()].some(list=>list.length!==2)||seen.size!==neighbors.size)report('H7_MESH_VERTEX_LINK');
  }
  const reached=new Set(),todo=triangles.length?[0]:[];
  while(todo.length){const i=todo.pop();if(reached.has(i))continue;reached.add(i);todo.push(...adjacent[i]);}
  if(reached.size!==triangles.length||!triangles.length)report('H7_MESH_CONNECTED');
  if(vertexCount-edges.size+triangles.length!==2)report('H7_MESH_EULER');
}

function checkMesh(object,box,report) {
  if(object.status!=='COMPLETE'||object.representation!=='mesh'||object.closure!=='closed'||object.role!=='geometry'||
    object.component!==0||!Array.isArray(object.member_path)||object.member_path.length)report('H7_MESH_STATUS');
  const points=object.vertices_mm,triangles=object.triangles,sources=object.face_sources;
  if(!Array.isArray(points)||!points.every(vector)){report('H7_MESH_VERTEX');return null;}
  if(points.length<8)report('H7_MESH_VERTEX');
  const pointKeys=new Set(points.map(key));
  if(pointKeys.size!==points.length)report('H7_MESH_VERTEX_UNIQUE');
  if(box.corners.some(p=>!pointKeys.has(key(p))))report('H7_MESH_NATIVE_CORNERS');
  const local=points.map(p=>{const delta=sub(p.map(BigInt),box.origin);return box.axes.map(axis=>dot(delta,axis));});
  if(local.some(p=>p.some((v,i)=>v<0n||v>box.extent[i])))report('H7_MESH_NATIVE_BOUNDS');
  if(local.some(p=>!p.some((v,i)=>v===0n||v===box.extent[i])))report('H7_MESH_BOUNDARY_PLANE');
  if(!Array.isArray(triangles)||!triangles.length||triangles.some(t=>!Array.isArray(t)||t.length!==3||t.some(i=>!Number.isSafeInteger(i)||i<0||i>=points.length)||new Set(t).size!==3)) {
    report('H7_MESH_TRIANGLE_INDEX');return null;
  }
  if(!Array.isArray(sources)||sources.length!==triangles.length||sources.some(row=>!Array.isArray(row)||!row.length))report('H7_MESH_SOURCE_SHAPE');
  const seen=new Set(),area=Array(6).fill(0n),faces=Array.from({length:6},()=>[]);let sixVolume=0n;
  for(const [i,tri] of triangles.entries()) {
    const triangleKey=[...tri].sort((a,b)=>a-b).join(',');
    if(seen.has(triangleKey))report('H7_MESH_TRIANGLE_DUPLICATE');seen.add(triangleKey);
    const [a,b,c]=tri.map(index=>local[index]),n=cross(sub(b,a),sub(c,a));
    sixVolume+=dot(a,cross(b,c));
    const axes=n.map((value,axis)=>value===0n?-1:axis).filter(axis=>axis>=0);
    if(axes.length!==1){report('H7_MESH_BOUNDARY_PLANE');continue;}
    const axis=axes[0],coordinate=a[axis],side=coordinate===0n?0:coordinate===box.extent[axis]?1:-1;
    if(side===-1||b[axis]!==coordinate||c[axis]!==coordinate){report('H7_MESH_BOUNDARY_PLANE');continue;}
    if((n[axis]>0n)!==Boolean(side))report('H7_MESH_OUTWARD');
    area[axis*2+side]+=abs(n[axis]);
    faces[axis*2+side].push([a,b,c].map(p=>p.filter((_,d)=>d!==axis)));
    const row=sources?.[i];
    if(Array.isArray(row))for(const source of row) {
      if(source?.origin?.kind!=='timber'||source.origin.id!==box.id)report('H7_MESH_SOURCE_ID');
      if(source?.placement_id!==box.surface)report('H7_MESH_SOURCE_HOST');
      if(source?.feature!==features[axis][side]||source.normal_sign!==1||source.role!=='boundary'||
        !Array.isArray(source.operation_path)||source.operation_path.length)report('H7_MESH_SOURCE_FACE');
    }
  }
  for(let axis=0;axis<3;axis++)for(let side=0;side<2;side++) {
    const extent=box.extent.filter((_,d)=>d!==axis),face=axis*2+side;
    if(area[face]!==2n*extent[0]*extent[1])report('H7_MESH_FACE_COVERAGE',features[axis][side]);
    if(hasOverlap(faces[face]))report('H7_MESH_FACE_OVERLAP',features[axis][side]);
  }
  checkTopology(triangles,points.length,report);
  const shell=object.boundary_shells;
  if(!Array.isArray(shell)||shell.length!==1||shell[0]?.id!==0||shell[0].role!=='outer'||!Array.isArray(shell[0].triangles)||
    shell[0].triangles.length!==triangles.length||new Set(shell[0].triangles).size!==triangles.length||
    shell[0].triangles.some(i=>!Number.isSafeInteger(i)||i<0||i>=triangles.length))report('H7_MESH_SHELL');
  if(typeof object.volume_mm3!=='string'||!/^(0|[1-9][0-9]*)$/.test(object.volume_mm3)||BigInt(object.volume_mm3)!==box.volume||sixVolume!==6n*box.volume)report('H7_MESH_VOLUME');
  return {id:box.id,surface:box.surface,vertices:points.length,triangles:triangles.length,volumeMm3:box.volume.toString()};
}

function verifyTimberMeshes(objects,references) {
  const errors=[],errorSet=new Set(),corners=[],meshes=[];
  const report=(code,detail='')=>{const message=code+(detail?':'+detail:'');if(!errorSet.has(message)){errorSet.add(message);errors.push(message);}};
  if(!Array.isArray(objects)||!Array.isArray(references)||!references.length||objects.length!==references.length) {
    report('H7_MESH_MEMBER_SET');return {ok:false,errors,corners,meshes};
  }
  const boxes=new Map(),found=new Map();
  for(const ref of references) {
    const box=nativeBox(ref);
    if(!box){report('H7_MESH_NATIVE');continue;}
    if(boxes.has(box.id))report('H7_MESH_MEMBER_SET');boxes.set(box.id,box);corners.push(...box.corners);
  }
  for(const object of objects) {
    const root=object?.root;
    if(root?.kind!=='timber'||!uint(root.id)||found.has(root.id)||!boxes.has(root.id)){report('H7_MESH_MEMBER_SET');continue;}
    found.set(root.id,object);
  }
  for(const [id,box] of boxes) {
    const object=found.get(id);if(!object){report('H7_MESH_MEMBER_SET');continue;}
    const row=checkMesh(object,box,(code,detail='')=>report(code,id+(detail?':'+detail:'')));
    if(row)meshes.push(row);
  }
  return {ok:errors.length===0,errors,corners,meshes};
}

module.exports={verifyTimberMeshes};
