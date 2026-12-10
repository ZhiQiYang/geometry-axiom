'use strict';
// Real bridge receipts drive the shipping H ContextHistory. Attachments are
// host data; this fixture does not pretend the C World contains them.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {isDeepStrictEqual:same}=require('node:util'),{createHash}=require('node:crypto');
const P=require('../../geometry-web/project-store.js'),{make,R}=require('./r13_rc_n1.cjs');
const F=P.Features.Framing,clone=structuredClone;
const input=JSON.parse(fs.readFileSync(0,'utf8'));
assert.equal(input.schema,'x5-native-host-history/1','X5_NATIVE_HOST_RECEIPT_SCHEMA');
const native=input.native,preview=input.preview;
for(const key of ['before','committed','beforeUndo','undone','redone']){
  assert.equal(native[key].command,'dump','X5_NATIVE_HOST_REAL_DUMP_COMMAND');
  assert.equal(native[key].reply.ok,true,'X5_NATIVE_HOST_REAL_DUMP_OK');
  assert.equal(typeof native[key].reply.text,'string','X5_NATIVE_HOST_REAL_DUMP_TEXT');
}
assert.equal(native.confirm.command,'framing-template-confirm '+preview.preview.token+' '+preview.ownerKey,'X5_NATIVE_HOST_OWNED_CONFIRM_COMMAND');
assert.equal(native.confirm.reply.ok,true,'X5_NATIVE_HOST_CONFIRM_OK');
assert.equal(native.confirm.reply.history_changed,true,'X5_NATIVE_HOST_CONFIRM_CHANGED');
assert.equal(native.confirm.reply.transaction_id,preview.preview.token,'X5_NATIVE_HOST_OWN_TRANSACTION');
assert.equal(native.undo.command,'line undo');assert.equal(native.undo.reply.ok,true);
assert.equal(native.redo.command,'line redo');assert.equal(native.redo.reply.ok,true);
const data=make('rc-column',input.values);
let recipes=F.upsert(null,F.create('x5-native-existing-v2','既有配方',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'u'},F.POLICY_A_TEMPLATE));
recipes=F.upsert(recipes,F.create('x5-native-column','單柱明示意圖',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},F.RC_COLUMN_TEMPLATE));
const records=[P.Features.record(R.KIND,data),P.Features.record(F.KIND,recipes)];
P.Features.validate({schema:P.Features.SCHEMA,records},true);
const history=new P.ContextHistory(()=>({id:'x5-native-host',sources:new Map(),groups:new Map(),models:[],featureAttachments:clone(records)}));
const snapshot=receipt=>({world:receipt.reply.text,features:clone(history.frame.context.featureAttachments)});
const before=snapshot(native.before),frame=history.frame;
history.observe(native.confirm.command,native.confirm.reply);
const committed=snapshot(native.committed);
assert.equal(history.undo.length,1,'X5_NATIVE_HOST_ONE_HISTORY_ENTRY');
assert.equal(history.redo.length,0);assert.equal(history.group,null);
assert.deepEqual(committed.features,before.features,'X5_NATIVE_HOST_CONFIRM_FULL_ATTACHMENTS_UNCHANGED');
assert.notEqual(committed.world,before.world,'X5_NATIVE_HOST_COMMIT_CHANGES_WORLD');
const beforeUndo=snapshot(native.beforeUndo);
assert.deepEqual(beforeUndo,committed,'X5_NATIVE_HOST_BEFORE_UNDO_EQUALS_COMMITTED');
history.observe(native.undo.command,native.undo.reply);
const undone=snapshot(native.undone);
assert.notEqual(history.frame,frame,'X5_NATIVE_HOST_UNDO_NEW_FRAME');
assert.equal(history.undo.length,0);assert.equal(history.redo.length,1);
history.observe(native.redo.command,native.redo.reply);
const redone=snapshot(native.redone);
assert.equal(history.undo.length,1);assert.equal(history.redo.length,0);
function diff(left,right,path='$'){
  if(same(left,right))return [];
  if(left===null||right===null||typeof left!=='object'||typeof right!=='object'||Array.isArray(left)!==Array.isArray(right))return [{path,before:left,after:right}];
  const changes=[];
  for(const key of new Set([...Object.keys(left),...Object.keys(right)])){
    const next=Array.isArray(left)?path+'['+key+']':path+'.'+key;
    if(!Object.hasOwn(left,key))changes.push({path:next,beforeAbsent:true,after:right[key]});
    else if(!Object.hasOwn(right,key))changes.push({path:next,before:left[key],afterAbsent:true});
    else changes.push(...diff(left[key],right[key],next));
  }
  return changes;
}
const checks={undoWorld:undone.world===before.world,undoFeatures:same(undone.features,committed.features),redoWorld:redone.world===committed.world,redoFeatures:same(redone.features,committed.features)};
const report={schema:'x5-native-host-history-result/1',scope:'real C bridge receipts driving production H ContextHistory',
  productStoreSha256:createHash('sha256').update(fs.readFileSync(require.resolve('../../geometry-web/project-store.js'))).digest('hex'),
  checks,orders:{before:before.features.map(r=>r.kind),committed:committed.features.map(r=>r.kind),undone:undone.features.map(r=>r.kind),redone:redone.features.map(r=>r.kind)},
  undoFieldDiff:diff(committed.features,undone.features),redoFieldDiff:diff(committed.features,redone.features),
  byKind:committed.features.map(record=>({kind:record.kind,undoDiff:diff([record],undone.features.filter(r=>r.kind===record.kind)),redoDiff:diff([record],redone.features.filter(r=>r.kind===record.kind))})),
  phaseLabels:{before:'確認前',committed:'確認後',beforeUndo:'復原前',undone:'復原後',redone:'重做後'},
  confirmationAndBeforeUndoAreIdentical:same(committed,beforeUndo),
  snapshots:{before,committed,beforeUndo,undone,redone}};
// Flush the complete snapshots before a deliberately withdrawn implementation
// throws below; a pipe write can otherwise be lost during Node's fatal exit.
fs.writeFileSync(1,JSON.stringify(report)+'\n');
// Preserve both original P2056 operands. The per-kind diagnostic above never
// substitutes for this complete array comparison or the exact native dump.
assert.ok(undone.world===before.world&&same(undone.features,committed.features),'X5_NATIVE_HOST_UNDO_WHOLE_COLUMN_GROUP');
assert.ok(redone.world===committed.world&&same(redone.features,committed.features),'X5_NATIVE_HOST_REDO_WHOLE_COLUMN_GROUP');
