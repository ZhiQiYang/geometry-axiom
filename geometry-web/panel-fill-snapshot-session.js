/* PF-4B owns one shared native candidate; geometry is only read from its reply. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.PanelFillSnapshotSession=api;})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  'use strict';
  const clone=v=>JSON.parse(JSON.stringify(v));
  const canonical=v=>JSON.stringify(v&&typeof v==='object'?Array.isArray(v)?v.map(x=>JSON.parse(canonical(x))):Object.fromEntries(Object.keys(v).sort().map(k=>[k,JSON.parse(canonical(v[k]))])):v);
  const same=(a,b)=>canonical(a)===canonical(b),uint=v=>Number.isInteger(v)&&v>=0&&v<=4294967295;
  const uint64=v=>typeof v==='string'&&/^(0|[1-9]\d{0,19})$/.test(v)&&BigInt(v)<=18446744073709551615n;
  const revision=v=>uint64(v)?v:Number.isSafeInteger(v)&&v>=0?String(v):null;
  const token=v=>uint(v)&&v>0?String(v):typeof v==='string'&&/^[1-9]\d{0,9}$/.test(v)&&uint(Number(v))?v:null;
  const fail=(code,message)=>Object.assign(new Error(code+'：'+message),{code});
  const check=(condition,message)=>{if(!condition)throw fail('PF4B_VIEW',message);};
  const keys=(value,names)=>value&&typeof value==='object'&&!Array.isArray(value)&&same(Object.keys(value).sort(),names.slice().sort());
  const withoutGeometry=value=>{const result=clone(value);delete result.geometry;return result;};
  function validateInput(input){check(keys(input,['name','mainAlong'])&&typeof input.name==='string'&&input.name.length>0&&new TextEncoder().encode(input.name).length<=96&&!/[\x00-\x1f\x7f]/.test(input.name)&&['none','u','v'].includes(input.mainAlong),'請填 1–96 UTF-8 位元組的名稱，並明選主支方向或不指定。');}
  function validateGrid(g,input,id){
    check(keys(g,['kind','id','name','mode','mainAlong','uDefinition','vDefinition','nextRuleKey','rules','applications','bindings','cx','cy','hasPos'])&&g.kind==='grid-system'&&g.id===id&&g.name===input.name&&g.mode==='infinite'&&g.mainAlong===(input.mainAlong==='none'?null:input.mainAlong),'快照候選缺少完整、獨立的普通網格身分。');
    for(const axis of ['u','v']){
      const d=g[axis+'Definition'];check(d&&keys(d,['source','panel','gap','anchor','anchorExplicit',...(Object.hasOwn(d,'stagger')?['stagger']:[])])&&d.source==='repeat-panel'&&d.anchorExplicit===true&&Number.isSafeInteger(d.panel)&&d.panel>0&&Number.isSafeInteger(d.gap)&&d.gap>=0&&Number.isSafeInteger(d.anchor)&&(!Object.hasOwn(d,'stagger')||Number.isSafeInteger(d.stagger)),'快照兩軸須是原生精確整數的直接值，不得帶活來源或省略起點。'); // PF4B_APP_NATIVE_AXIS_EXACT
    }
    check(g.nextRuleKey===1&&same(g.rules,[])&&same(g.applications,[])&&same(g.bindings,[])&&g.cx===0&&g.cy===0&&g.hasPos===false,'快照候選不得暗建套用、綁定、細分或展示位置。');
    return g;
  }
  class Session {
    constructor({host,transport,boundaryId,fillId,gridId,revision:sourceRevision,snapshot,sources,onChange}){
      this.host=host;this.transport=transport;this.boundaryId=boundaryId;this.fillId=fillId;this.gridId=gridId;this.revision=sourceRevision;this.snapshot=clone(snapshot);this.sources=clone(sources||{});this.onChange=onChange;
      check(uint(boundaryId)&&uint(fillId)&&fillId>0&&uint(gridId)&&uint64(sourceRevision)&&snapshot?.panelFills?.some(r=>r.definition?.id===fillId&&snapshot.finishSurfaces?.some(f=>f.id===r.definition.finishSurfaceId&&f.boundaryId===boundaryId)),'只能從本面已確認的正式鋪排取得快照。');
      const c=this.sources.panel_fill_snapshot;check(keys(c,['schema','supported','complete'])&&c.schema==='panel-fill-snapshot-native/1'&&c.supported===true&&c.complete===false,'服務未提供明示的原生快照能力；不能把局部支援當成完整鋪排能力。');
      this.owner=this.stamp();this.phase='editing';this.reason='請命名並明選主支方向，再取得原生快照預覽。';this.input=null;this.candidate=null;this.committedGrid=null;this.receipt=null;this.lease=null;this.cleanupToken=null;this.pendingCommand=null;this.retired=false;this.cancelRequested=false;this.operation=null;
    }
    stamp(){const p=this.host.getProjectState(),e=this.host.getEvidenceState(),h=this.host.history;return {contextToken:p.contextToken,projectRevision:p.revision,projectId:p.id,session:e.session,nativeRevision:revision(e.nativeDefinitionRevision??e.nativeRevision),context:this.host.context?.(),frame:h?.frame,incarnation:h?.frame?.ids?.get(this.boundaryId)};}
    current(){if(this.retired)return false;const next=this.stamp();return Object.keys(this.owner).every(key=>next[key]===this.owner[key]);}
    assertCurrent(){if(!this.current())throw fail('PF4B_STALE','專案、面或來源已變更；舊快照不可確認。');}
    get busy(){return ['previewing','confirming','cancelling','unknown'].includes(this.phase);}
    get pending(){return !!this.lease||this.cleanupToken!==null||this.busy;}
    get confirmable(){if(!['confirmable','confirm-not-sent'].includes(this.phase)||!this.candidate?.valid||!this.current())return false;try{this.validateCandidate(this.candidate);return true;}catch(_){return false;}}
    emit(){this.onChange?.();}
    revoke(){if(this.lease)this.host.clearTimberPreviewToken(this.lease);this.candidate=null;}
    release(){this.host.finishTimberPreview(this.lease);this.lease=null;this.cleanupToken=null;this.pendingCommand=null;this.candidate=null;}
    keepCleanup(p){this.cleanupToken=token(p?.token);if(this.cleanupToken!==null)this.host.retainTimberPreviewCleanup(this.lease,this.cleanupToken);}
    validateCandidate(p){
      check(p&&token(p.token)!==null&&typeof p.valid==='boolean'&&revision(p.revision)===this.revision&&Array.isArray(p.violations)&&p.before&&p.after,'原生快照候選的令牌、版本或前後資料不完整。');
      check(same(withoutGeometry(p.before),this.sources)&&same(withoutGeometry(p.after),this.sources),'原生快照候選不符本次正式來源，或暗改其他來源。'); // PF4B_APP_SOURCE_SNAPSHOT_EXACT
      const before=p.before.geometry,after=p.after.geometry,names=['grids','gridSystems','datums','guides','timbers'];
      check(before&&after&&names.every(name=>Array.isArray(before[name])&&Array.isArray(after[name])),'原生候選缺少完整幾何影響。');
      check(names.filter(n=>n!=='gridSystems').every(n=>same(before[n],after[n])),'快照候選暗改其他原生幾何。');
      const old=before.gridSystems,now=after.gridSystems;
      check(new Set(old.map(g=>g.id)).size===old.length&&new Set(now.map(g=>g.id)).size===now.length&&!old.some(g=>g.id===this.gridId)&&now.length===old.length+1&&old.every(g=>same(g,now.find(r=>r.id===g.id))),'快照候選必須只新增一份普通網格，不得覆寫舊格。');
      return validateGrid(now.find(g=>g.id===this.gridId),this.input,this.gridId);
    }
    async preview(input){
      if(this.pending)throw fail('PF4B_PENDING','請先取消原候選或核對原回執，再重新預覽。');
      this.assertCurrent();validateInput(input);const requestedInput=clone(input);this.input=clone(input);this.candidate=null;this.receipt=null;this.committedGrid=null;this.cancelRequested=false;this.phase='previewing';this.reason='正在取得原生獨立網格快照；尚未寫入。';this.emit();
      const run=(async()=>{try{
        await this.host.prepareExternalPreview({kind:'pf4b'}); // H4_PF4B_PREFLIGHT_BEFORE_LEASE
        if(this.cancelRequested||this.retired){this.phase='cancelled';this.reason='等候期間已取消快照，沒有送出預覽。';this.emit();return null;}
        this.assertCurrent(); // H4_PF4B_RECHECK_AFTER_PREFLIGHT
        check(same(input,requestedInput)&&same(this.input,requestedInput),'等候期間快照輸入已變更，請重新預覽。');
        this.lease=this.host.beginTimberPreview('pf4b');
        const reply=await this.transport.post('/panel-fill/snapshot/preview',{schema:'panel-fill-snapshot-preview/1',expectedRevision:this.revision,input:{fillId:this.fillId,gridId:this.gridId,...requestedInput}},this.owner.session,this.lease); // H4_PF4B_TRANSPORT_EXACT_OWNER
        if(!reply?.ok)throw fail(reply?.code||'PF4B_PREVIEW',reply?.error||'原生快照預覽遭拒。');
        const p=reply.preview;this.keepCleanup(p);
        if(this.cleanupToken===null)throw Object.assign(fail('PF4B_INCOMPLETE','原生快照回覆缺少候選識別，保留清理權等待原回執。'),{transport:true,sent:true,command:reply.command}); // H4_PF4B_MISSING_TOKEN_RETAINS_LEASE
        if(this.cancelRequested||!this.current()){await this.cancelToken();this.release();this.phase='cancelled';this.reason='晚到快照已精確清理，沒有新增網格。';this.emit();return null;}
        check(p&&token(p.token)!==null&&revision(p.revision)===this.revision&&typeof p.valid==='boolean'&&Array.isArray(p.violations),'原生候選識別或診斷不完整。');
        if(!p.valid){this.candidate=clone(p);this.phase='rejected';this.reason='原生候選不成立；請查看診斷並取消，正式專案未變更。';}
        else{this.validateCandidate(p);this.candidate=clone(p);this.host.bindTimberPreview(this.lease,p.token);this.phase='confirmable';this.reason='請核對原生兩軸直接值；確認才建立一份獨立普通網格。';}
        this.emit();return p;
      }catch(error){
        if(error.transport&&error.sent!==false){this.phase='unknown';this.pendingCommand=error.command;this.reason='快照預覽結果待查；只核對原回執，不重送。';}
        else{this.revoke();if(this.cleanupToken!==null){this.phase='cleanup-required';this.reason=error.message+' 請取消原候選。';}else{this.release();this.phase='rejected';this.reason=error.message;}}
        this.emit();throw error;
      }finally{this.operation=null;}})();this.operation=run;return run;
    }
    async cancelToken(){
      if(this.cleanupToken===null)return {ok:true,cancelled:false};
      if(this.owner.session!==this.stamp().session){this.release();return {ok:true,cancelled:false,retiredEpoch:true};} // PF4B_APP_OLD_EPOCH_NO_TOKEN_REPLAY
      const command='engineering-cancel '+this.cleanupToken;this.pendingCommand=command;this.phase='cancelling';this.revoke();this.emit();
      let r;try{r=await this.transport.command(command,this.owner.session);}catch(error){r={ok:false,transport:true,sent:error.sent!==false,error:error.message};}
      if(r?.transport&&r.sent===false){this.phase='cleanup-required';this.pendingCommand=null;this.reason='取消尚未送出，沒有待查回執；連線恢復後請取消原候選。';this.emit();throw Object.assign(fail('PF4B_NOT_SENT',this.reason),{transport:true,sent:false});}
      if(r?.transport){this.phase='unknown';this.reason='取消結果待查；只核對原回執。';this.emit();throw Object.assign(fail('PF4B_UNKNOWN',this.reason),{transport:true,sent:true,command});}
      if(!r?.ok){this.phase='cleanup-required';this.pendingCommand=null;this.reason=r?.error||'原候選仍須精確取消。';this.emit();throw fail(r?.code||'PF4B_CANCEL',this.reason);}
      this.cleanupToken=null;this.pendingCommand=null;return r;
    }
    async cancel(){
      if(['confirming','unknown','cancelling'].includes(this.phase))throw fail('PF4B_PENDING','確認或取消結果待查；請先核對原回執。');
      this.cancelRequested=true;this.revoke();if(this.operation)await this.operation;
      if(this.phase==='unknown')throw fail('PF4B_PENDING','原回執仍待查。');
      await this.cancelToken();this.release();this.phase='cancelled';this.reason='快照已取消；正式專案與歷史保持不變。';this.emit();return {ok:true,history_changed:false};
    }
    async confirm(){
      if(!this.confirmable)throw fail('PF4B_NOT_CONFIRMABLE','沒有本次可確認的完整快照候選。');this.assertCurrent();
      const command='engineering-confirm '+this.cleanupToken;this.host.assertTimberPreview(this.lease,this.candidate.token);this.pendingCommand=command;this.phase='confirming';this.reason='正在核對本次確認回執。';this.emit();
      let r;try{r=await this.transport.command(command,this.owner.session);}catch(error){r={ok:false,transport:true,sent:error.sent!==false,error:error.message};}
      if(r?.transport&&r.sent===false){this.phase='confirm-not-sent';this.pendingCommand=null;this.reason='確認尚未送出；連線恢復並核對來源後可確認或取消。';this.emit();return r;}
      if(r?.transport){this.phase='unknown';this.reason='確認結果待查；禁止重送，也不宣稱已取消。';this.emit();return r;}
      this.finishConfirmation(r);return r;
    }
    finishConfirmation(result){
      this.receipt=clone(result);this.committedGrid=result?.ok&&this.candidate?clone(this.candidate.after.geometry.gridSystems.find(g=>g.id===this.gridId)):null;
      // batch_confirm destroys the engineering candidate only on STALE/INVALID.
      // TOKEN, version/preflight, and transport receipt rejection retain cleanup.
      if(!result?.ok&&this.cleanupToken!==null&&!['STALE','INVALID'].includes(result.code)){this.revoke();this.pendingCommand=null;this.phase='cleanup-required';this.reason=(result?.error||'確認遭拒。')+' 請取消原候選，不會重送確認。';}
      else{this.release();this.phase=result?.ok?'committed':'rejected';this.reason=result?.ok?'已確認為獨立普通網格；一次復原／重做處理同一筆變更。':result?.error||'原生候選已終止，未建立網格。';}
      this.emit();
    }
    async settleRecovered(command,result,originSession){
      if(this.phase!=='unknown'||command!==this.pendingCommand||originSession!==this.owner.session)return false; // PF4B_APP_EXACT_ORIGIN_RECEIPT
      if(command.startsWith('engineering-confirm ')){this.finishConfirmation(result);return true;}
      if(command.startsWith('engineering-cancel ')){if(result?.ok){this.release();this.phase='cancelled';this.reason='原取消回執已核對，沒有重新送出。';}else{this.phase='cleanup-required';this.pendingCommand=null;this.reason=result?.error||'仍須取消原候選。';}this.emit();return true;}
      if(command.startsWith('pf4b-preview ')){
        check(!result?.ok||token(result.preview?.token)!==null,'原快照回執的候選識別仍不完整，保留原回執與清理權。'); // H4_PF4B_RECOVERY_TOKEN_REQUIRED
        this.pendingCommand=null;if(result?.ok)this.keepCleanup(result.preview);
        if(this.cleanupToken!==null)await this.cancelToken();this.release();this.phase='cancelled';this.reason='原預覽回執已核對並清理；請重新預覽，不復活舊候選。';this.emit();return true;
      }
      return false;
    }
    invalidate(reason='來源已變更，舊快照不可確認。'){
      this.reason=reason;const confirming=this.phase==='confirming'||this.phase==='unknown'&&this.pendingCommand?.startsWith('engineering-confirm ');
      if(!confirming){if(this.lease)this.host.clearTimberPreviewToken(this.lease);this.candidate=null;}
      if(!this.busy&&this.phase!=='cleanup-required')this.phase='stale';this.emit();
    }
    retire(){this.retired=true;this.invalidate('原面或專案已退出；只保留原回執與精確取消入口。');}
  }
  return Object.freeze({Session,validateGrid,validateInput,token,uint64});
});
