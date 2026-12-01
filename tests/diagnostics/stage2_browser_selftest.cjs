'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const target = path.join(__dirname, 'stage2_browser.cjs');
const present = fs.existsSync(target);
test('H7_BROWSER_DRIVER_PRESENT', () => assert.ok(present, 'H7_BROWSER_DRIVER_PRESENT：尚未交付真 UI 走查器'));
const B = present ? require(target) : null;
const opt = {skip: !present && '走查器未交付，前一條具名紅'};
const spec = () => ({rooms: ['bedroom1','bedroom2','bedroom3','living','dining'].map(key => ({key}))});
test('H7_BROWSER_ALL_FIVE_ROOMS_KEEP_INDEPENDENT_STEPS', opt, () => {
  const steps = B.makeSteps(spec());
  assert.equal(new Set(steps.map(s => s.id)).size, steps.length);
  const names = steps.flatMap(s => s.assertions);
  assert.equal(new Set(names).size, names.length);
  for (const r of spec().rooms) for (const part of ['ROOM','PLACE','FILL','FACE','SPACE','SCHEDULE']) {
    assert.ok(steps.some(s => s.id === (part + '_' + r.key).toUpperCase()), part + ' 必須逐房記錄');
  }
  for (const id of ['BATCH','UNDO_REDO','GENERAL','PURCHASE','SAVE','COLD_OPEN']) assert.ok(steps.some(s => s.id === id));
  assert.ok(steps.find(s => s.id === 'BATCH').owners.includes('H2'));
  assert.ok(steps.find(s => s.id === 'BATCH').owners.includes('H1'));
  assert.ok(steps.find(s => s.id === 'SPACE_LIVING').owners.includes('H3'));
  assert.ok(steps.find(s => s.id === 'COLD_OPEN').owners.includes('H6'));
});
test('H7_BROWSER_DUPLICATE_OR_MISSING_ROOM_CANNOT_REDUCE_COVERAGE', opt, () => {
  const a = spec(); a.rooms[4].key = 'living';
  assert.throws(() => B.makeSteps(a), /H7_CASE_ROOMS/);
  const b = spec(); b.rooms.pop();
  assert.throws(() => B.makeSteps(b), /H7_CASE_ROOMS/);
});
test('H7_BROWSER_NATIVE_CHAIN_ID_ZERO_AND_UNIQUE_TOPOLOGY', opt, () => {
  const state = {
    finishSurfaces: [{id:0,boundaryId:7,definition:{id:0,boundaryId:7}}],
    panelFills: [{definition:{id:2,finishSurfaceId:0}}],
    derivedPlacements: [{definition:{id:3,fillId:2}}],
    fillGrids: [{definition:{id:4,hostId:3}}]
  };
  assert.deepEqual(B.readChain(state,7), {finishId:0,fillId:2,hostId:3,gridId:4});
  assert.equal(B.readChain(state,8), null);
  const duplicate = structuredClone(state); duplicate.panelFills.push({definition:{id:5,finishSurfaceId:0}});
  assert.equal(B.readChain(duplicate,7), null, '不得自行挑一份鋪排繼續');
  const wrong = structuredClone(state); wrong.fillGrids[0].definition.hostId = 19;
  assert.equal(B.readChain(wrong,7), null, '主格不屬於同一宿主');
  const absent = structuredClone(state); delete absent.derivedPlacements;
  assert.equal(B.readChain(absent,7), null, '缺讀取不可當空集合');
});
test('H7_BROWSER_EXISTING_DEFINITIONS_CANNOT_BE_REPLACED_BY_EQUAL_COUNTS', opt, () => {
  const before = {finishSurfaces:[{id:1,definition:{id:1,name:'一'}}],panelFills:[{definition:{id:2,gap:2}}],derivedPlacements:[],fillGrids:[]};
  const after = structuredClone(before); after.panelFills.push({definition:{id:3,gap:2}});
  assert.equal(B.keepsDefinitions(before,after), true);
  const changed = structuredClone(after); changed.panelFills[0].definition.gap = 3;
  assert.equal(B.keepsDefinitions(before,changed), false);
  const replaced = structuredClone(before); replaced.panelFills[0].definition.id = 9;
  assert.equal(B.keepsDefinitions(before,replaced), false);
  const repeated = structuredClone(before); repeated.panelFills.push(repeated.panelFills[0]);
  assert.equal(B.keepsDefinitions(before,repeated), false);
});
test('H7_BROWSER_NEGATIVE_CONTROL_CHANGES_UI_INPUT_ONLY', opt, () => {
  const c = {calibration:{distanceMm:4000},page:{mmPerUnit:20}};
  assert.equal(B.calibrationDistance(c,null), 4000);
  assert.equal(B.calibrationDistance(c,'calibration'), 4001);
  assert.equal(c.calibration.distanceMm,4000);
  assert.equal(c.page.mmPerUnit,20);
  assert.throws(() => B.calibrationDistance(c,'skip-room'), /H7_NEGATIVE_CONTROL/);
});
test('H7_BROWSER_PDF_WORLD_EXPECTATION_DOES_NOT_USE_PRODUCT_TRANSFORM', opt, () => {
  const c = {page:{mmPerUnit:20}};
  const r = {polygonPlan:[[30,30],[217,30],[217,195.05],[30,195.05]]};
  assert.deepEqual(B.worldOutline(c,r,{x:0,y:0,rot:0}),[[600,600],[4340,600],[4340,3901],[600,3901]]);
  assert.throws(() => B.worldOutline(c,r,{x:0,y:0,rot:90}), /H7_SOURCE_FRAME/);
});
test('H7_BROWSER_3D_EVERY_NATIVE_CORNER_NOT_ONLY_BOUNDS', opt, () => {
  assert.equal(typeof B.matches3D,'function','H7_BROWSER_3D_EVERY_NATIVE_CORNER_NOT_ONLY_BOUNDS');
  const references=[{id:0,geometry:{origin:[0,0,0],axes:[[1,0,0],[0,1,0],[0,0,1]],length:100,A:27,B:33}},
    {id:1,geometry:{origin:[200,0,0],axes:[[-1,0,0],[0,1,0],[0,0,-1]],length:50,A:27,B:33}}];
  const points0=[[0,0,0],[100,0,0],[0,27,0],[100,27,0],[0,0,33],[100,0,33],[0,27,33],[100,27,33]];
  const points1=[[200,0,0],[150,0,0],[200,27,0],[150,27,0],[200,0,-33],[150,0,-33],[200,27,-33],[150,27,-33]];
  const objects=[{root:{kind:'timber',id:0},vertices_mm:points0},{root:{kind:'timber',id:1},vertices_mm:points1}];
  assert.equal(B.matches3D(objects,references).ok,true);
  const swapped=structuredClone(objects);[swapped[0].vertices_mm,swapped[1].vertices_mm]=[swapped[1].vertices_mm,swapped[0].vertices_mm];
  assert.equal(B.matches3D(swapped,references).ok,false,'總包圍盒未變，逐身分角點錯仍須紅');
  const lost=structuredClone(objects);lost[0].vertices_mm.pop();assert.equal(B.matches3D(lost,references).ok,false);
  const duplicate=structuredClone(objects);duplicate.push(duplicate[0]);assert.equal(B.matches3D(duplicate,references).ok,false);
});
