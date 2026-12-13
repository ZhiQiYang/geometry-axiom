'use strict';
// P488-2 minimal H reproduction. Native replies are controlled here; N15 and
// P2056 separately use real bridge replies and the unchanged full comparison.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {isDeepStrictEqual:same}=require('node:util');
const P=require('../../geometry-web/project-store.js');
const {make,R}=require('./r13_rc_n1.cjs');
function reproduce(){
  const F=P.Features.Framing;
  let data=make('rc-column',{x:1200,y:600,width:450,depth:450,bottom:0,top:3000,height:3000});
  data=R.edit(data,{type:'edit',id:'rd-1',fields:{width:{raw:data.records[0].fields.width.raw,unit:data.records[0].fields.width.unit,basis:{kind:'distance',note:'P488-2 原始量測備註'}}}});
  data=R.edit(data,{type:'confirm',id:'rd-1',field:'width'});
  const recipes=F.upsert(null,F.create('p488-minimal','既有明示配方',{...F.DEFAULTS},{corner:'min-min',lengthAlong:'u'},2));
  const records=[P.Features.record(R.KIND,data),P.Features.record(F.KIND,recipes)];
  P.Features.validate({schema:P.Features.SCHEMA,records},true);
  const history=new P.ContextHistory(()=>({id:'p488-minimal-context',sources:new Map(),groups:new Map(),models:[],featureAttachments:structuredClone(records)}));
  const events=[];
  const snap=label=>{const value={label,monotonicNs:process.hrtime.bigint().toString(),undoLength:history.undo.length,redoLength:history.redo.length,groupOpen:history.group!==null,attachments:structuredClone(history.frame.context.featureAttachments)};events.push(value);return value;};
  const beforeConfirm=snap('確認前');
  history.observe('framing-template-confirm 17 p488-minimal-owner',{ok:true,history_changed:true,transaction_id:17});
  const afterConfirm=snap('確認後');
  const beforeUndo=snap('復原前');
  history.observe('line undo',{ok:true});
  const afterUndo=snap('復原後');
  return {schema:'p488-2-minimal-attachment-order/1',scope:'production H ContextHistory with controlled native replies',
    confirmationAndBeforeUndoAreIdentical:same(afterConfirm.attachments,beforeUndo.attachments),
    fullArrayRestored:same(afterUndo.attachments,beforeUndo.attachments),
    everyRecordRestored:beforeUndo.attachments.map((record,index)=>({index,kind:record.kind,sameKindAtIndex:afterUndo.attachments[index]?.kind===record.kind,fullRecordEqual:same(afterUndo.attachments[index],record)})),
    phases:{beforeConfirm,afterConfirm,beforeUndo,afterUndo},events};
}
function assertRestored(report){
  assert.equal(report.phases.afterConfirm.undoLength,1,'P488_2_ONE_COMPLETED_HISTORY_ENTRY');
  assert.equal(report.phases.afterConfirm.groupOpen,false,'P488_2_CONFIRMATION_GROUP_FINISHED');
  assert.deepEqual(report.phases.afterConfirm.attachments,report.phases.beforeConfirm.attachments,'P488_2_CONFIRM_FULL_ATTACHMENTS');
  assert.deepEqual(report.phases.beforeUndo.attachments,report.phases.afterConfirm.attachments,'P488_2_BEFORE_UNDO_IS_AFTER_CONFIRM');
  assert.deepEqual(report.phases.afterUndo.attachments,report.phases.beforeUndo.attachments,'P488_2_UNDO_FULL_ATTACHMENTS_IN_ORIGINAL_ORDER');
  for(const row of report.everyRecordRestored){assert.equal(row.sameKindAtIndex,true,'P488_2_KIND_AT_SLOT '+row.index);assert.equal(row.fullRecordEqual,true,'P488_2_FULL_RECORD_AT_SLOT '+row.index);}
}
module.exports={reproduce,assertRestored};
if(require.main===module){const report=reproduce();fs.writeFileSync(1,JSON.stringify(report,null,2)+'\n');assertRestored(report);}
