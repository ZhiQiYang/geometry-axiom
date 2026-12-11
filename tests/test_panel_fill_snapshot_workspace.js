'use strict';
// Production retirement registry with a controlled Session: no DOM/browser claim.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
function fixture({reject=false,unknown=false}={}){
 const calls=[],events={},sessions=[];let w;
 class Session{
  constructor(args){this.boundaryId=args.boundaryId;this.fillId=args.fillId;this.owner={session:'original'};this.cleanupToken='7';this.pending=true;this.phase=unknown?'unknown':'confirmable';this.confirmable=!unknown;this.reason='';this.pendingCommand=unknown?'engineering-confirm 7':null;sessions.push(this);}
  get busy(){return this.phase==='unknown';}
  retire(){this.retired=true;this.confirmable=false;}
  async cancel(){assert.equal(this.retired,true);assert.equal(this.confirmable,false);assert.equal(w.isRecoveryCancel('engineering-cancel '+this.cleanupToken),true);calls.push('engineering-cancel '+this.cleanupToken);if(reject)throw Error('exact cancel rejected');this.cleanupToken=null;this.pending=false;this.phase='cancelled';}
  async settleRecovered(command,result,origin){if(this.phase!=='unknown'||command!==this.pendingCommand||origin!==this.owner.session)return false;this.pending=false;this.cleanupToken=null;this.phase=result.ok?'committed':'rejected';return true;}
 }
 const env={window:{PanelFillSnapshotSession:{Session},addEventListener:(name,fn)=>{events[name]=fn;}},document:{querySelector:()=>null},connection:{phase:'error',session:'original'},ReferenceWorkspace:{present(){}},panelFillSnapshotPost(){},panelFillSnapshotCommand(){},connectionFailed(){env.connection.phase='error';}};
 const filename=process.env.GEOMETRY_TEST_PF4B_WORKSPACE||require('node:path').resolve(__dirname,'../geometry-web/panel-fill-snapshot-workspace.js');
 assert.ok(fs.existsSync(filename),'PF4B_APP_WORKSPACE_RECOVERY_ENTRY');vm.runInNewContext(fs.readFileSync(filename,'utf8'),env);w=env.window.PanelFillSnapshotWorkspace;
 w.open({boundaryId:1,ids:{gridSystem:71},contract:{revision:'12'},snapshot:{},sources:{}},1,null);
 return {w,env,calls,sessions,setReject:value=>{reject=value;}};
}
test('PF4B_APP_WORKSPACE_LOADING_RETIRED_EXACT_CLEANUP',async()=>{const h=fixture();await h.w.retireContext();assert.equal(h.w.isOpen,false);assert.equal(h.w.pending,true);assert.deepEqual(h.calls,[]);h.env.connection.phase='loading';await h.w.recoverRetired();assert.deepEqual(h.calls,['engineering-cancel 7']);assert.equal(h.w.pending,false);assert.equal(h.w.isRecoveryCancel('engineering-cancel 7'),false);assert.equal(h.sessions[0].confirmable,false);});
test('PF4B_APP_WORKSPACE_ERROR_RETAINS_CLEANUP_ENTRY',async()=>{const h=fixture();await h.w.retireContext();await h.w.recoverRetired();assert.deepEqual(h.calls,[]);assert.equal(h.w.pending,true);assert.equal(h.w.isRecoveryCancel('engineering-cancel 7'),true);assert.equal(h.w.activeFor(1),false);assert.equal(h.sessions[0].confirmable,false);});
test('PF4B_APP_WORKSPACE_CANCEL_REJECTION_DOES_NOT_DROP_OWNER',async()=>{const h=fixture({reject:true});await h.w.retireContext();h.env.connection.phase='loading';await assert.rejects(h.w.recoverRetired(),/rejected/);assert.equal(h.w.pending,true);assert.equal(h.w.isRecoveryCancel('engineering-cancel 7'),true);assert.equal(h.sessions[0].confirmable,false);h.setReject(false);await h.w.recoverRetired();assert.deepEqual(h.calls,['engineering-cancel 7','engineering-cancel 7']);assert.equal(h.w.pending,false);});
test('PF4B_APP_WORKSPACE_UNKNOWN_RETIRED_ONLY_ORIGINAL_RECEIPT',async()=>{const h=fixture({unknown:true});await h.w.retireContext();h.env.connection.phase='loading';await h.w.recoverRetired();assert.deepEqual(h.calls,[]);assert.equal(h.w.pending,true);assert.equal(await h.w.settleRecovered('engineering-confirm 7',{ok:true},'other'),false);assert.equal(h.w.pending,true);assert.equal(await h.w.settleRecovered('engineering-confirm 7',{ok:true},'original'),true);assert.equal(h.w.pending,false);assert.equal(h.w.isOpen,false);assert.equal(h.sessions[0].confirmable,false);});
