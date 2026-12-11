'use strict';
// 真原生幾何送入 shipping viewer，記錄真正 canvas draw 呼叫；不是 Chromium 收據。
const assert = require('node:assert/strict');
const test = require('node:test');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const Viewer = require('../geometry-web/model-viewer.js');
const root = path.resolve(__dirname, '..');
const existing = JSON.parse(fs.readFileSync(path.join(__dirname, 'suites.d/node__model_viewer.json'), 'utf8'));
const timeout = existing.execution.timeout * 1000;
let native;
function nativeInput() {
  if (native) return native;
  const output = spawnSync(process.env.PYTHON || 'python3', ['-B', 'tests/diagnostics/h3_skeleton_viewer_input.py'],
    {cwd: root, encoding:'utf8', maxBuffer:16*1024*1024, timeout});
  if (output.error) throw output.error;
  assert.equal(output.status, 0, 'H3_VIEWER_TRUE_NATIVE_INPUT: ' + output.stderr);
  native = JSON.parse(output.stdout);
  return native;
}
function recordingCanvas(width, height) {
  const attributes = new Map(), listeners = new Map(), faces = [], noop = () => {};
  let points = [], closed = false;
  const ctx = {
    measureText:text=>({width:text.length*7}),setTransform:noop,save:noop,restore:noop,
    clearRect(){faces.length=0;},fillRect:noop,fillText:noop,stroke:noop,arc:noop,
    beginPath(){points=[];closed=false;},moveTo(x,y){points.push([x,y]);},
    lineTo(x,y){points.push([x,y]);},closePath(){closed=true;},
    fill(){if(closed && points.length===3)faces.push({points:points.map(p=>p.slice()),color:this.fillStyle});}
  };
  const canvas = {style:{},width:0,height:0,getContext:()=>ctx,
    getBoundingClientRect:()=>({left:0,top:0,width,height}),
    getAttribute:key=>attributes.has(key)?attributes.get(key):null,
    setAttribute:(key,value)=>attributes.set(key,value),removeAttribute:key=>attributes.delete(key),
    addEventListener:(key,fn)=>listeners.set(key,fn),removeEventListener:key=>listeners.delete(key),
    focus:noop,setPointerCapture:noop,releasePointerCapture:noop,hasPointerCapture:()=>false};
  return {canvas,faces,listeners};
}
const timberObjects = result => Viewer.spacePreviewObjects(result, {space:false,walls:false,timbers:true});
const extent = points => ({min:[0,1,2].map(i=>Math.min(...points.map(p=>p[i]))),
                          max:[0,1,2].map(i=>Math.max(...points.map(p=>p[i])))});
function screenExtent(faces) {
  const points=faces.flatMap(face=>face.points);
  return {x:Math.max(...points.map(p=>p[0]))-Math.min(...points.map(p=>p[0])),
          y:Math.max(...points.map(p=>p[1]))-Math.min(...points.map(p=>p[1]))};
}
const memberTriangles=(model,id)=>model.timbers.derived.objects.find(o=>o.root.id===id).triangles.length;
function selectedDraw(view, recording, ref, direction, triangles) {
  view.setView(direction);
  view.setSelectableRoots([ref]);
  assert.equal(view.selectRoot(ref),true,'H3_VIEWER_NATIVE_ROOT_SELECTABLE');
  const faces=recording.faces.filter(face=>face.color==='#efad38');
  // R29 shared cut grid: the selected root draws exactly its own native triangles.
  assert.equal(faces.length,triangles,'H3_VIEWER_SELECTED_NATIVE_TRIANGLES');
  return faces;
}

test('H3 viewer keeps exact native vertices, identity and section before drawing', {timeout}, () => {
  const {small} = nativeInput(), before=JSON.stringify(small.model);
  const objects=timberObjects(small.model), prepared=Viewer.prepareObjects(objects);
  assert.equal(prepared.objects.length,3,'H3_VIEWER_THREE_NATIVE_MEMBERS');
  for(const source of small.model.timbers.derived.objects) {
    const row=prepared.objects.find(o=>o.root.id===source.root.id);
    assert.deepEqual(row.vertices,source.vertices_mm,'H3_VIEWER_WORLD_VERTICES_UNCHANGED');
    assert.deepEqual(row.triangles.map(t=>t.indices),source.triangles,'H3_VIEWER_NATIVE_TOPOLOGY_UNCHANGED');
    const g=small.references.timbers.find(t=>t.id===source.root.id).geometry;
    assert.deepEqual(extent(row.vertices),g.worldBounds,'H3_VIEWER_NATIVE_WORLD_BOUNDS_EXACT');
    const dimensions=extent(row.vertices).max.map((v,i)=>v-extent(row.vertices).min[i]).sort((a,b)=>a-b);
    assert.deepEqual(dimensions,[g.length,g.A,g.B].sort((a,b)=>a-b),'H3_VIEWER_NATIVE_SECTION_LENGTH_EXACT');
  }
  assert.equal(JSON.stringify(small.model),before,'H3_VIEWER_NATIVE_PACKAGE_READ_ONLY');
});

test('H3 canvas follows a changed native reply at 1400 and 390 px', {timeout}, () => {
  const {small}=nativeInput(), original=small.model, before=JSON.stringify(small.model);
  const changed=JSON.parse(JSON.stringify(original));
  const source=changed.timbers.derived.objects.find(o=>o.root.id===1), box=extent(source.vertices_mm);
  // 此處故意改「已回傳的世界 mesh」；shipping viewer 不得重算或回用舊 scene。
  source.vertices_mm=source.vertices_mm.map(p=>[p[0]===box.max[0]?p[0]+73:p[0],p[1],p[2]===box.min[2]?p[2]-11:p[2]]);
  for(const [width,height] of [[1400,720],[390,360]]) {
    const recording=recordingCanvas(width,height), view=Viewer.create(recording.canvas);
    try {
      view.setObjects(timberObjects(original));
      const oldFaces=selectedDraw(view,recording,{kind:'timber',id:1},'front',memberTriangles(original,1));
      const oldExtent=screenExtent(oldFaces), oldBounds=extent(original.timbers.derived.objects.find(o=>o.root.id===1).vertices_mm);
      assert.ok(Math.abs(oldExtent.x/oldExtent.y - (oldBounds.max[0]-oldBounds.min[0])/(oldBounds.max[2]-oldBounds.min[2]))<1e-9,
        'H3_VIEWER_NATIVE_FRONT_SECTION_RATIO');
      view.setObjects(timberObjects(changed));
      const newFaces=selectedDraw(view,recording,{kind:'timber',id:1},'front',memberTriangles(changed,1));
      assert.notDeepEqual(newFaces,oldFaces,'H3_VIEWER_DRAW_FOLLOWS_CHANGED_NATIVE_REPLY');
      const actual=screenExtent(newFaces), expected=extent(source.vertices_mm);
      assert.ok(Math.abs(actual.x/actual.y - (expected.max[0]-expected.min[0])/(expected.max[2]-expected.min[2]))<1e-9,
        'H3_VIEWER_CHANGED_NATIVE_LENGTH_AND_SECTION');
      const top=screenExtent(selectedDraw(view,recording,{kind:'timber',id:1},'top',memberTriangles(changed,1)));
      assert.ok(Math.abs(top.x/top.y - (expected.max[0]-expected.min[0])/(expected.max[1]-expected.min[1]))<1e-9,
        'H3_VIEWER_CHANGED_NATIVE_PLAN_FOOTPRINT');
      assert.equal(JSON.stringify(small.model),before,'H3_VIEWER_NO_MODEL_REWRITE');
    } finally {view.destroy();}
  }
});

test('H3 true native 500-member scene draws every triangle and clears on workspace replacement', {timeout}, t => {
  const {large}=nativeInput(), before=JSON.stringify(large.model);
  assert.equal(large.references.timbers.length,500,'H3_VIEWER_500_TRUE_NATIVE_TIMBERS');
  const objects=timberObjects(large.model);
  assert.equal(objects.length,500,'H3_VIEWER_500_NATIVE_MESHES');
  const total=large.model.timbers.derived.objects.reduce((sum,object)=>sum+object.triangles.length,0);
  assert.ok(total>6000,'H3_VIEWER_500_R29_SHARED_GRID_CUTS_BOUNDARY_MEMBERS');
  const start=performance.now();
  for(const [width,height] of [[1400,720],[390,360]]) {
    const recording=recordingCanvas(width,height), view=Viewer.create(recording.canvas);
    try {
      view.setObjects(objects);
      assert.equal(view.getState().objectCount,500,'H3_VIEWER_500_OBJECTS');
      assert.equal(view.getState().triangleCount,total,'H3_VIEWER_500_TRIANGLES');
      assert.equal(recording.faces.length,total,'H3_VIEWER_500_ACTUALLY_DRAWN');
      const ref=objects[499].root;
      view.setSelectableRoots([ref]);
      assert.equal(view.selectRoot(ref),true,'H3_VIEWER_500_LAST_MEMBER_SELECTABLE');
      view.setObjects([]);
      assert.equal(view.getState().objectCount,0,'H3_VIEWER_EMPTY_REPLACEMENT_CLEARS');
      assert.equal(view.getState().bounds,null,'H3_VIEWER_EMPTY_REPLACEMENT_NO_OLD_BOUNDS');
      assert.equal(view.getState().selection,null,'H3_VIEWER_EMPTY_REPLACEMENT_NO_STALE_PICK');
      assert.equal(recording.faces.length,0,'H3_VIEWER_EMPTY_REPLACEMENT_NO_STALE_DRAW');
    } finally {view.destroy();}
  }
  const elapsed=performance.now()-start;
  assert.ok(elapsed<timeout,'H3_VIEWER_EXISTING_TIMEOUT_UNCHANGED');
  assert.equal(JSON.stringify(large.model),before,'H3_VIEWER_500_READ_ONLY');
  t.diagnostic('500 支兩寬 draw／選取／清除耗時 '+elapsed.toFixed(3)+' ms；沿用既有 model_viewer '+timeout+' ms 時限；非正式成本。');
});
