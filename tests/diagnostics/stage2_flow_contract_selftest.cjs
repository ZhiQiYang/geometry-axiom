'use strict';

// H7 裁判的獨立 T：數值由 D47／D50／I60 明算，缺 P 時紅在具名斷言。
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const file = path.join(__dirname, 'stage2_flow_contract.cjs');
const present = fs.existsSync(file);
const api = present ? require(file) : null;
const run = (name, body) => test(name, {skip: !present && '尚未加入 P；先由具名存在斷言拒絕。'}, body);
const copy = value => structuredClone(value);
const W = 'a'.repeat(64), S = 'b'.repeat(64);
const header = ['row_kind','plan_status','plan_label','world_fingerprint','settings_fingerprint','stock_type_key','stock_type_name','section_mm','material_id','material_version','material_fingerprint','stock_label','stock_length_mm','head_trim_mm','tail_trim_mm','kerf_mm','seq','timber_id','surface_id','finished_length_mm','allowance_mm','cut_length_mm','start_mm','end_mm','tail_kind','tail_consumed_mm','cuts','leftover_mm','leftover_usable_mm','leftover_class'];
const cell = value => '"' + String(value ?? '').replace(/"/g, '""') + '"';
const csvOf = records => '\ufeff' + [header, ...records.map(r => header.map(key => r[key] ?? ''))].map(r => r.map(cell).join(',')).join('\r\n') + '\r\n';
function fixture() {
  const common = {plan_status:'COMPLETE',plan_label:'本次找到的方案',world_fingerprint:W,settings_fingerprint:S,stock_type_key:'1',stock_type_name:'明列試料',section_mm:'27x33',material_id:'',material_version:'',material_fingerprint:'',stock_label:'S1-N1',stock_length_mm:'400',head_trim_mm:'10',tail_trim_mm:'10',kerf_mm:'3'};
  // I60：400 = 起修 10 + 完成件 300 + 中刀 3 + 尾刀 3 + 剩料 84；刀數 3。
  // R48：長件先排；原生 id=0 是合法實例，不能用 truthiness 丟掉。
  const records = [
    {...common,row_kind:'piece',seq:'1',timber_id:'2',surface_id:'21',finished_length_mm:'200',allowance_mm:'0',cut_length_mm:'200',start_mm:'10',end_mm:'210'},
    {...common,row_kind:'piece',seq:'2',timber_id:'0',surface_id:'20',finished_length_mm:'100',allowance_mm:'0',cut_length_mm:'100',start_mm:'213',end_mm:'313'},
    {...common,row_kind:'end',tail_kind:'separate',tail_consumed_mm:'3',cuts:'3',leftover_mm:'84',leftover_usable_mm:'74',leftover_class:'reusable'},
  ];
  const rows = [{id:0,surface:20,A:27,B:33,L:100,origin:[0,0,2500],finish:[100,0,2500]},
    {id:2,surface:21,A:27,B:33,L:200,origin:[5,10,2500],finish:[5,210,2500]}];
  return {records, rows, fingerprint:{worldFingerprint:W,settingsFingerprint:S,minRemnant:50}};
}
function references() {
  return {ok:true,sourceFingerprint:W,timbers:[
    {id:2,geometry:{surface:21,A:27,B:33,length:200,origin:[5,10,2500],axes:[[0,1,0],[-1,0,0],[0,0,1]]}},
    {id:0,geometry:{surface:20,A:27,B:33,length:100,origin:[0,0,2500],axes:[[1,0,0],[0,1,0],[0,0,1]]}},
  ]};
}
function lineage() { return {projectId:'house-project',sourceIds:[W],rooms:[{key:'bedroom1',id:'room-uuid-1',bid:4,pin:'c'.repeat(64)}]}; }
function rejectPurchase(edit, code) {
  const f=fixture();edit(f);const result=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);
  assert.equal(result.ok,false,code);assert.ok(result.errors.some(e=>e.includes(code)),JSON.stringify(result.errors));
}

test('H7_FLOW_CONTRACT_PRESENT',()=>assert.equal(present,true,'H7_FLOW_CONTRACT_PRESENT：裁判 P 尚未加入。'));
run('H7_NATIVE_ZERO_ID_AND_NATIVE_ENDPOINTS',()=>assert.deepEqual(api.nativeRows(references()),fixture().rows));
run('H7_NATIVE_DUPLICATE_ID_REJECTED',()=>{const r=references();r.timbers.push(copy(r.timbers[0]));assert.throws(()=>api.nativeRows(r),/H7_NATIVE_DUPLICATE_ID/);});
run('H7_NATIVE_NAN_REJECTED',()=>{const r=references();r.timbers[0].geometry.length=NaN;assert.throws(()=>api.nativeRows(r),/H7_NATIVE_GEOMETRY/);});
run('H7_NATIVE_BAD_READ_REJECTED',()=>{const r=references();r.ok=false;assert.throws(()=>api.nativeRows(r),/H7_NATIVE_REFERENCES/);});
run('H7_NATIVE_AXIS_REJECTED',()=>{const r=references();r.timbers[0].geometry.axes[0]=[0,2,0];assert.throws(()=>api.nativeRows(r),/H7_NATIVE_GEOMETRY/);});
run('H7_MEMBERS_ORDER_IRRELEVANT',()=>{const rows=fixture().rows;assert.deepEqual(api.sameMembers(rows,[...rows].reverse()),{ok:true,errors:[]});});
for (const [name, edit] of [
  ['LOST',rows=>rows.splice(0,1)],['DUPLICATE',rows=>rows[1]=copy(rows[0])],
  ['WRONG_HOST',rows=>rows[0].surface=21],['ORDERED_AXES_SWAP',rows=>{[rows[0].A,rows[0].B]=[rows[0].B,rows[0].A];}],
]) run('H7_MEMBERS_'+name+'_REJECTED',()=>{const rows=fixture().rows,next=copy(rows);edit(next);assert.equal(api.sameMembers(rows,next).ok,false);});
run('H7_LINEAGE_ALLOWS_ONLY_NEW_ROOMS',()=>{const before=lineage(),after=copy(before);after.rooms.push({key:'living',id:'room-uuid-2',bid:9,pin:'d'.repeat(64)});assert.deepEqual(api.continues(before,after),{ok:true,errors:[]});});
for (const [name,edit] of [
  ['FOREIGN_SOURCE',a=>a.sourceIds=['e'.repeat(64)]],['FOREIGN_PROJECT',a=>a.projectId='another-project'],['CHANGED_PIN',a=>a.rooms[0].pin='f'.repeat(64)],
  ['DUPLICATE_UUID',a=>a.rooms.push({...a.rooms[0],key:'living',bid:9})],['DUPLICATE_BOUNDARY',a=>a.rooms.push({...a.rooms[0],key:'living',id:'new-uuid'})],
]) run('H7_LINEAGE_'+name+'_REJECTED',()=>{const before=lineage(),after=copy(before);edit(after);assert.equal(api.continues(before,after).ok,false);});
run('H7_CSV_RFC4180_AND_BOM',()=>assert.deepEqual(api.parseCSV('\ufeff"a,b","line1\r\nline2","a""b"\r\n"","end","0"\r\n'),[['a,b','line1\r\nline2','a"b'],['','end','0']]));
run('H7_CSV_BAD_QUOTE_REJECTED',()=>assert.throws(()=>api.parseCSV('a,"b"x\r\n'),/H7_CSV_QUOTE/));
run('H7_CSV_TRUNCATED_QUOTE_REJECTED',()=>assert.throws(()=>api.parseCSV('a,"unfinished'),/H7_CSV_TRUNCATED/));
run('H7_CSV_BARE_QUOTE_REJECTED',()=>assert.throws(()=>api.parseCSV('a,un"quoted\r\n'),/H7_CSV_QUOTE/));
run('H7_PURCHASE_VALID_EXACT_CONSERVATION',()=>{
  const f=fixture(),r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);
  assert.equal(r.ok,true,JSON.stringify(r.errors));assert.equal(r.newStockCount,1);assert.equal(r.pieces.length,2);assert.equal(r.stocks.length,1);
  assert.deepEqual(r.totals,{stockLength:400,finishedLength:300,allowance:0,cutLength:300,headTrim:10,interiorKerf:3,tailConsumed:3,leftover:84,leftoverUsable:74,cuts:3});
});
run('H7_PURCHASE_SECTION_ROTATION_IS_SAME_STOCK',()=>{const f=fixture();f.records.forEach(r=>r.section_mm='33x27');assert.equal(api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint).ok,true);});
for (const [name,code,edit] of [
  ['LOST_NATIVE_ID','MISSING_ID',f=>f.records.splice(1,1)],
  ['DUPLICATE_NATIVE_ID','DUPLICATE_ID',f=>f.records[1].timber_id='2'],
  ['FOREIGN_WORLD','WORLD_FINGERPRINT',f=>f.records.forEach(r=>r.world_fingerprint='c'.repeat(64))],
  ['FOREIGN_SETTINGS','SETTINGS_FINGERPRINT',f=>f.records[1].settings_fingerprint='c'.repeat(64)],
  ['LEFTOVER_MINUS_ONE','LEFTOVER',f=>f.records[2].leftover_mm='83'],
  ['OVERLAP','POSITION',f=>{f.records[1].start_mm='209';f.records[1].end_mm='309';}],
  ['WRONG_HOST','NATIVE_ROW',f=>f.records[1].surface_id='21'],
  ['WRONG_SECTION','NATIVE_ROW',f=>f.records.forEach(r=>r.section_mm='28x33')],
  ['WRONG_FINISHED_LENGTH','NATIVE_ROW',f=>f.records[1].finished_length_mm='101'],
  ['ALLOWANCE_IS_NOT_FREE_LENGTH','CUT_LENGTH',f=>f.records[1].allowance_mm='1'],
  ['CUT_COUNT_INCLUDES_HEAD_TRIM','TAIL',f=>f.records[2].cuts='2'],
  ['INCOMPLETE','COMPLETE',f=>f.records.forEach(r=>r.plan_status='INCOMPLETE')],
  ['END_ROW_REQUIRED','END_ROW',f=>f.records.pop()],
  ['LEFTOVER_CLASS_USES_EXPLICIT_THRESHOLD','LEFTOVER_CLASS',f=>f.fingerprint.minRemnant=100],
]) run('H7_PURCHASE_'+name+'_REJECTED',()=>rejectPurchase(edit,'H7_PURCHASE_'+code));
run('H7_PURCHASE_COLUMN_TRUNCATION_REJECTED',()=>{const f=fixture();const csv=csvOf(f.records).replace(/,"reusable"\r\n$/,'\r\n');const result=api.verifyPurchase(csv,f.rows,f.fingerprint);assert.equal(result.ok,false);assert.ok(result.errors.some(e=>e.includes('H7_PURCHASE_COLUMNS')));});
run('H7_PURCHASE_PER_STOCK_NO_CROSS_CANCELLATION',()=>{
  const f=fixture(),second=f.records.map(r=>({...r,stock_label:'S1-N2'}));second[0].timber_id='3';second[1].timber_id='4';
  f.rows.push({...copy(f.rows[1]),id:3},{...copy(f.rows[0]),id:4});f.records[2].leftover_mm='83';second[2].leftover_mm='85';f.records.push(...second);
  const result=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(result.ok,false);assert.equal(result.errors.filter(e=>e.includes('H7_PURCHASE_LEFTOVER:')).length,2);
});
run('H7_PURCHASE_TRIM_AT_END_HAS_NO_LEFTOVER',()=>{
  const f=fixture();f.records=f.records.slice(1);f.records[0]={...f.records[0],seq:'1',start_mm:'10',end_mm:'110'};
  f.records.forEach(r=>r.stock_length_mm='120');Object.assign(f.records[1],{tail_kind:'trim',tail_consumed_mm:'10',cuts:'2',leftover_mm:'',leftover_usable_mm:'',leftover_class:''});
  f.rows=f.rows.slice(0,1);const r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(r.ok,true,JSON.stringify(r.errors));assert.equal(r.totals.leftover,0);
});
run('H7_PURCHASE_WHOLE_STOCK_NO_CUT',()=>{
  const f=fixture();f.records=f.records.slice(1);f.records[0]={...f.records[0],seq:'1',start_mm:'0',end_mm:'100'};
  f.records.forEach(r=>Object.assign(r,{stock_length_mm:'100',head_trim_mm:'0',tail_trim_mm:'0'}));Object.assign(f.records[1],{tail_kind:'none',tail_consumed_mm:'0',cuts:'0',leftover_mm:'',leftover_usable_mm:'',leftover_class:''});
  f.rows=f.rows.slice(0,1);const r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(r.ok,true,JSON.stringify(r.errors));assert.equal(r.totals.cuts,0);
});
run('H7_PURCHASE_DECLARE_REMNANT_IS_NOT_NEW_STOCK',()=>{const f=fixture();f.records.forEach(r=>r.stock_label='R7');const r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(r.ok,true);assert.equal(r.newStockCount,0);});
run('H7_PURCHASE_MISSING_THRESHOLD_REMAINS_VISIBLE',()=>{const f=fixture();delete f.fingerprint.minRemnant;const r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(r.ok,true);assert.equal(r.coverage.leftoverClassification,false);});
run('H7_PURCHASE_ESCAPED_NAMES_AND_MATERIAL_ID',()=>{
  const f=fixture();f.records.forEach(r=>Object.assign(r,{stock_type_name:"'"+'='.repeat(96),material_id:"'-wood",material_version:'1',material_fingerprint:'c'.repeat(64)}));
  const r=api.verifyPurchase(csvOf(f.records),f.rows,f.fingerprint);assert.equal(r.ok,true,JSON.stringify(r.errors));
});
