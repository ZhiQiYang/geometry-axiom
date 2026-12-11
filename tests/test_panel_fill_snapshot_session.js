'use strict';
// Contract tests use authored native-shaped responses, not a geometry evaluator.
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs');
const filename=process.env.GEOMETRY_TEST_PF4B_SESSION||require.resolve('../geometry-web/panel-fill-adapter.js').replace('panel-fill-adapter.js','panel-fill-snapshot-session.js');
const M=fs.existsSync(filename)?require(filename):{},clone=v=>JSON.parse(JSON.stringify(v));
const capability={schema:'panel-fill-snapshot-native/1',supported:true,complete:false};
const snapshot={finishSurfaces:[{id:1,boundaryId:1}],panelFills:[{definition:{id:1,finishSurfaceId:1}}],derivedPlacements:[],fillGrids:[]};
const sources={panel_fill_snapshot:capability,panelFill:clone(snapshot),specs:[],materials:[],methods:[],applications:[],sources:[],parameters:[]};
const input={name:'獨立測試格',mainAlong:'v'};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
function grid(){return {kind:'grid-system',id:71,name:input.name,mode:'infinite',mainAlong:'v',uDefinition:{source:'repeat-panel',panel:83,gap:3,anchor:-19,anchorExplicit:true},vDefinition:{source:'repeat-panel',panel:127,gap:3,anchor:23,anchorExplicit:true,stagger:-17},nextRuleKey:1,rules:[],applications:[],bindings:[],cx:0,cy:0,hasPos:false};}
function preview(){const before={...clone(sources),geometry:{grids:[],gridSystems:[],datums:[],guides:[],timbers:[]}},after=clone(before);after.geometry.gridSystems.push(grid());return {ok:true,preview:{token:7,valid:true,revision:12,before,after,violations:[]}};}
function setup(options={}){
 assert.equal(typeof M.Session,'function','PF4B_APP_SESSION_ENTRY');
 let session='session-a',projectRevision=1,nativeRevision='12',lease=null;
 const context={},history={frame:{ids:new Map([[1,'face-a']])},undo:[],redo:[]},calls=[],postOwners=[];
 const host={history,context:()=>context,getProjectState:()=>({contextToken:'ctx-a',revision:projectRevision,id:'project-a'}),getEvidenceState:()=>({session,nativeDefinitionRevision:nativeRevision}),
  async prepareExternalPreview(request){assert.equal(request.kind,'pf4b');assert.equal(lease,null,'PF4B_APP_PREFLIGHT_BEFORE_LEASE');if(options.preflight)await options.preflight(request);},
  beginTimberPreview(kind){assert.equal(lease,null);lease={kind,token:null,cleanupToken:null};calls.push(['begin',kind]);return lease;},
  retainTimberPreviewCleanup(owner,token){assert.equal(owner,lease);owner.cleanupToken=String(token);},
  bindTimberPreview(owner,token){assert.equal(owner,lease);owner.token=String(token);owner.cleanupToken=String(token);},
  clearTimberPreviewToken(owner){assert.equal(owner,lease);owner.token=null;},
  assertTimberPreview(owner,token=null){assert.equal(owner,lease);if(token!==null)assert.equal(owner.token,String(token));},
  finishTimberPreview(owner){if(lease===owner)lease=null;}};
 const transport={async post(route,body,origin,owner){postOwners.push(owner);calls.push([route,clone(body),origin]);return options.post?options.post(route,body,origin,owner):preview();},async command(command,origin){calls.push([command,origin]);return options.command?options.command(command,origin):command.startsWith('engineering-confirm ')?{ok:true,history_changed:true,revision:13}:{ok:true,cancelled:true,revision:12};}};
 const s=new M.Session({host,transport,boundaryId:1,fillId:1,gridId:71,revision:'12',snapshot,sources:options.sources||sources,onChange(){}});
 return {s,host,calls,postOwners,lease:()=>lease,changeSource(){projectRevision++;nativeRevision='13';},setSession:v=>{session=v;}};
}
async function selected(options){const h=setup(options);await h.s.preview(input);return h;}
test('PF4B_APP_EXACT_INPUT_NATIVE_VALUES',async()=>{const h=await selected();assert.equal(h.postOwners[0],h.lease(),'PF4B_APP_POST_EXACT_OWNER_ARGUMENT');assert.equal(h.lease().kind,'pf4b');assert.equal(h.s.confirmable,true);assert.deepEqual(h.calls[1],[ '/panel-fill/snapshot/preview',{schema:'panel-fill-snapshot-preview/1',expectedRevision:'12',input:{fillId:1,gridId:71,...input}},'session-a']);assert.deepEqual(h.s.candidate.after.geometry.gridSystems[0],grid());await h.s.cancel();assert.equal(h.lease(),null);assert.equal(h.calls.filter(c=>c[0]==='engineering-cancel 7').length,1);});
test('PF4B_APP_CAPABILITY_FAIL_CLOSED',()=>{for(const value of [null,{...capability,supported:false},{...capability,complete:true},{...capability,schema:'other'}])assert.throws(()=>setup({sources:{...clone(sources),panel_fill_snapshot:value}}),/能力|支援|完整/);});
test('PF4B_APP_EXPLICIT_INPUT_NO_EARLY_WRITE',async()=>{const h=setup();for(const value of [{name:'',mainAlong:'v'},{name:'x',mainAlong:'auto'},{name:'x\n',mainAlong:'u'},{name:'界'.repeat(33),mainAlong:'none'}])await assert.rejects(h.s.preview(value),/名稱|方向|輸入/);assert.equal(h.calls.length,0);});
test('PF4B_APP_NATIVE_VALUES_ARE_DISPLAY_VALUES',async()=>{const h=await selected({post:()=>{const r=preview();r.preview.after.geometry.gridSystems[0].uDefinition.anchor=-123;return r;}});assert.equal(h.s.candidate.after.geometry.gridSystems[0].uDefinition.anchor,-123);assert.equal(h.s.confirmable,true);await h.s.cancel();});
test('PF4B_APP_COMPLETE_INDEPENDENT_NATIVE_SHAPE',async()=>{for(const mode of ['unsafe','string','fraction','live-card','live-parameter','missing-axis','bind','changed-source','changed-other-geometry','duplicate-grid','old-id','wrong-name','wrong-role']){const h=setup({post:()=>{const r=preview(),p=r.preview,g=p.after.geometry.gridSystems[0];if(mode==='unsafe')g.uDefinition.panel=9007199254740992;if(mode==='string')g.uDefinition.panel='83';if(mode==='fraction')g.vDefinition.anchor=1.5;if(mode==='live-card')g.cardReference={parameterId:1};if(mode==='live-parameter')g.uDefinition.parameterRefs={gap:{parameterId:1,fieldId:1}};if(mode==='missing-axis')delete g.vDefinition;if(mode==='bind')g.bindings=[0];if(mode==='changed-source')p.before.panelFill.panelFills[0].definition.id=2;if(mode==='changed-other-geometry')p.after.geometry.timbers=[{id:1}];if(mode==='duplicate-grid')p.after.geometry.gridSystems.push(clone(g));if(mode==='old-id')p.before.geometry.gridSystems.push(clone(g));if(mode==='wrong-name')g.name='其他';if(mode==='wrong-role')g.mainAlong='u';return r;}});await assert.rejects(h.s.preview(input),/候選|原生|快照|來源|完整|精確/);assert.equal(h.s.confirmable,false,mode);assert.equal(h.s.cleanupToken,'7',mode);assert.equal(h.lease().token,null,mode);await h.s.cancel();assert.equal(h.calls.filter(c=>c[0]==='engineering-cancel 7').length,1,mode);}});
test('PF4B_APP_INVALID_POSITIVE_TOKEN_KEEPS_CANCEL',async()=>{const h=await selected({post:()=>{const r=preview();r.preview.valid=false;r.preview.after=clone(r.preview.before);r.preview.violations=[{code:'ENGINEERING_INVALID',message:'R44 effective centers changed'}];return r;}});assert.equal(h.s.confirmable,false);assert.equal(h.s.cleanupToken,'7');assert.equal(h.s.pending,true);await assert.rejects(h.s.confirm(),/確認|候選/);await h.s.cancel();assert.equal(h.lease(),null);});
test('PF4B_APP_CONFIRM_ONCE',async()=>{let resolve;const h=await selected({command:()=>new Promise(r=>{resolve=r;})}),pending=h.s.confirm();await assert.rejects(h.s.confirm(),/確認|候選/);assert.equal(h.calls.filter(c=>c[0]==='engineering-confirm 7').length,1);resolve({ok:true,history_changed:true,revision:13});await pending;assert.equal(h.s.phase,'committed');assert.equal(h.lease(),null);});
test('PF4B_APP_UNKNOWN_ORIGIN_RECEIPT_ONCE',async()=>{const h=await selected({command:()=>({ok:false,transport:true,sent:true,error:'lost'})});await h.s.confirm();assert.equal(h.s.phase,'unknown');h.s.retire();await assert.rejects(h.s.cancel(),/回執|待查|確認/);assert.equal(await h.s.settleRecovered('engineering-confirm 7',{ok:true},'other-session'),false);assert.equal(await h.s.settleRecovered('engineering-confirm 8',{ok:true},'session-a'),false);assert.equal(await h.s.settleRecovered('engineering-confirm 7',{ok:true,history_changed:true},'session-a'),true);assert.equal(await h.s.settleRecovered('engineering-confirm 7',{ok:true},'session-a'),false);assert.equal(h.s.phase,'committed');assert.equal(h.calls.filter(c=>c[0]==='engineering-confirm 7').length,1);});
test('PF4B_APP_UNSENT_CONFIRM_RETAINS_EXACT_CANCEL',async()=>{const h=await selected({command:cmd=>cmd.startsWith('engineering-confirm ')?{ok:false,transport:true,sent:false,error:'offline'}:{ok:true,cancelled:true}});await h.s.confirm();assert.equal(h.s.phase,'confirm-not-sent');assert.equal(h.s.pendingCommand,null);assert.equal(h.s.confirmable,true);await h.s.cancel();assert.equal(h.s.phase,'cancelled');});
test('PF4B_APP_NONCONSUMING_REJECTION_RETAINS_CLEANUP',async()=>{for(const code of ['TOKEN','VERSION','REQUEST','CAPACITY']){const h=await selected({command:cmd=>cmd.startsWith('engineering-confirm ')?{ok:false,code,error:'rejected'}:{ok:true,cancelled:true}});await h.s.confirm();assert.equal(h.s.phase,'cleanup-required',code);assert.equal(h.s.confirmable,false);assert.equal(h.s.cleanupToken,'7');assert.equal(h.lease().token,null);await h.s.cancel();assert.equal(h.lease(),null);}});
test('PF4B_APP_ENGINEERING_CONSUMED_CODES_RELEASE',async()=>{for(const code of ['STALE','INVALID']){const h=await selected({command:()=>({ok:false,code,error:'consumed'})});await h.s.confirm();assert.equal(h.s.phase,'rejected',code);assert.equal(h.s.cleanupToken,null);assert.equal(h.lease(),null);}});
test('PF4B_APP_UNSENT_CANCEL_IS_NOT_UNKNOWN',async()=>{let delivered=false;const h=await selected({command:()=>delivered?{ok:true,cancelled:true}:{ok:false,transport:true,sent:false,error:'offline'}});await assert.rejects(h.s.cancel(),/送出|取消/);assert.equal(h.s.phase,'cleanup-required');assert.equal(h.s.pendingCommand,null);assert.equal(h.s.cleanupToken,'7');delivered=true;await h.s.cancel();assert.equal(h.lease(),null);});
test('PF4B_APP_RETIRE_LATE_PREVIEW_EXACT_CLEANUP',async()=>{let resolve;const h=setup({post:()=>new Promise(r=>{resolve=r;})});const pending=h.s.preview(input);await tick();h.s.retire();resolve(preview());await pending;assert.equal(h.s.confirmable,false);assert.equal(h.lease(),null);assert.equal(h.calls.filter(c=>c[0]==='engineering-cancel 7').length,1);});
test('PF4B_APP_UNKNOWN_PREVIEW_RECEIPT_CLEANS_WITHOUT_REVIVING',async()=>{const h=setup({post:()=>{throw Object.assign(Error('lost'),{transport:true,sent:true,command:'pf4b-preview request-a'});}});await assert.rejects(h.s.preview(input),/lost/);assert.equal(h.s.phase,'unknown');assert.equal(await h.s.settleRecovered('pf4b-preview request-a',preview(),'other-session'),false);assert.equal(await h.s.settleRecovered('pf4b-preview request-a',preview(),'session-a'),true);assert.equal(h.s.phase,'cancelled');assert.equal(h.s.candidate,null);assert.equal(h.calls.filter(c=>c[0]==='engineering-cancel 7').length,1);});
test('PF4B_APP_OLD_EPOCH_UNSUBMITTED_RELEASES_WITHOUT_SENDING_TOKEN',async()=>{const h=await selected();h.setSession('session-b');h.s.retire();await h.s.cancel();assert.equal(h.lease(),null);assert.equal(h.calls.some(c=>String(c[0]).startsWith('engineering-cancel ')),false);});
test('PF4B_APP_SOURCE_STALE_REVOKES_CONFIRM_BUT_CAN_CANCEL',async()=>{const h=await selected();h.changeSource();h.s.invalidate('來源已變更');assert.equal(h.s.confirmable,false);assert.equal(h.s.cleanupToken,'7');await assert.rejects(h.s.confirm(),/候選|確認|來源/);await h.s.cancel();assert.equal(h.lease(),null);});
test('PF4B_APP_PREFLIGHT_WAITS_WITHOUT_LEASE_OR_POST',async()=>{
 const gate=deferred();let checked=0;const h=setup({preflight:async()=>{checked++;await gate.promise;}}),pending=h.s.preview(input);
 await tick();assert.equal(checked,1,'PF4B_APP_PREFLIGHT_WAITS_WITHOUT_LEASE_OR_POST');assert.equal(h.lease(),null);assert.equal(h.calls.length,0);assert.equal(h.s.busy,true);
 await assert.rejects(h.s.preview(input),/候選|回執/);gate.resolve();await pending;assert.equal(h.s.confirmable,true);await h.s.cancel();
});
test('PF4B_APP_PREFLIGHT_RECHECKS_SOURCE_SESSION_AND_INPUT',async()=>{
 for(const change of ['source','session','input']){const gate=deferred(),draft=clone(input),h=setup({preflight:()=>gate.promise}),pending=h.s.preview(draft);
 await tick();if(change==='source')h.changeSource();if(change==='session')h.setSession('other');if(change==='input')draft.name='等待中改名';gate.resolve();
 await assert.rejects(pending,/變更|來源|輸入/,'PF4B_APP_PREFLIGHT_RECHECKS_SOURCE_SESSION_AND_INPUT '+change);assert.equal(h.lease(),null);assert.equal(h.calls.length,0);}
});
test('PF4B_APP_PREFLIGHT_CANCEL_AND_RETIRE_ZERO_POST',async()=>{
 for(const action of ['cancel','retire']){const gate=deferred(),h=setup({preflight:()=>gate.promise}),pending=h.s.preview(input);await tick();
 const cancel=action==='cancel'?h.s.cancel():null;if(action==='retire')h.s.retire();gate.resolve();await pending;await cancel;
 assert.equal(h.lease(),null);assert.equal(h.calls.length,0,'PF4B_APP_PREFLIGHT_CANCEL_AND_RETIRE_ZERO_POST');assert.equal(h.s.phase,'cancelled');}
});
test('PF4B_APP_NATIVE_PENDING_RELEASES_ONLY_NEW_LEASE',async()=>{
 const h=setup({post:()=>({ok:false,code:'PENDING',pendingOwner:'framing-template',error:'請取消原骨架候選'})});
 await assert.rejects(h.s.preview(input),error=>error.code==='PENDING');assert.equal(h.lease(),null,'PF4B_APP_NATIVE_PENDING_RELEASES_ONLY_NEW_LEASE');assert.equal(h.s.cleanupToken,null);assert.equal(h.calls.filter(c=>String(c[0]).includes('cancel')).length,0);assert.equal(h.s.pending,false);
});
test('PF4B_APP_MALFORMED_PREVIEW_RETAINS_LEASE',async()=>{
 const h=setup({post:()=>({ok:true,preview:{valid:true,revision:'12',violations:[]}})});
 await assert.rejects(h.s.preview(input),/候選|識別|完整|回執/);assert.equal(h.s.phase,'unknown','PF4B_APP_MALFORMED_PREVIEW_RETAINS_LEASE');assert.ok(h.lease());assert.equal(h.s.pending,true);assert.equal(h.s.cleanupToken,null);assert.equal(h.s.confirmable,false);await assert.rejects(h.s.cancel(),/回執|待查/);
});
test('PF4B_APP_RECOVER_MALFORMED_RETAINS_ORIGINAL_COMMAND',async()=>{
 const h=setup({post:()=>{throw Object.assign(Error('lost'),{transport:true,sent:true,command:'pf4b-preview original'});}});await assert.rejects(h.s.preview(input),/lost/);const lease=h.lease();
 await assert.rejects(h.s.settleRecovered('pf4b-preview original',{ok:true,preview:{valid:true}},'session-a'),/候選|識別|完整|回執/);
 assert.equal(h.s.pendingCommand,'pf4b-preview original','PF4B_APP_RECOVER_MALFORMED_RETAINS_ORIGINAL_COMMAND');assert.equal(h.s.phase,'unknown');assert.equal(h.lease(),lease);assert.equal(h.s.cleanupToken,null);
 assert.equal(await h.s.settleRecovered('pf4b-preview original',preview(),'session-a'),true);assert.equal(h.s.phase,'cancelled');assert.equal(h.lease(),null);assert.equal(h.calls.filter(c=>c[0]==='engineering-cancel 7').length,1);
});
