/* H2/W8: one host lease for explicitly selected existing recipes and live faces. */
(function(root,factory){const api=typeof module==='object'&&module.exports?factory(require('./framing-recipes.js'),require('./framing-template-session.js')):factory(root.GeometryFramingRecipes,root.GeometryFramingSession);if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometryFramingBatchSession=api;})(typeof globalThis!=='undefined'?globalThis:this,(F,S)=>{
  'use strict';
  const clone=v=>JSON.parse(JSON.stringify(v));
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
  const integer=v=>Number.isSafeInteger(v)&&v>=0;
  const fail=(code,message)=>Object.assign(new Error(code+'：'+message),{code});
  const ALLOWED=Object.freeze(['flat-ceiling/1','flat-ceiling/2']);
  const RESOURCES=Object.freeze(['timbers','guides','placements','grids','finishSurfaces','panelFills','derivedPlacements','namedValues']);
  const admitted=t=>ALLOWED.includes(S.templateKey(t))&&F.availability({template:t}).canGenerate;
  class BatchSession{
    constructor({host,transport}){this.host=host;this.transport=transport;this.phase='idle';this.reason='逐面明選已保存的矩形配方、框架、板材與承接門檻。';this.rows=[];this.readResult=null;this.candidate=null;this.refusal=null;this.lease=null;this.ownerKey=null;this.pendingCommand=null;this.cancelReturnPhase=null;this.retired=false;this.owner=this.stamp();}
    stamp(){const p=this.host.getProjectState(),e=this.host.getEvidenceState();return {contextToken:p.contextToken,revision:p.revision,session:e.session};}
    current(){return !this.retired&&same(this.owner,this.stamp());}
    assertCurrent(){if(!this.current())throw fail('FT_BATCH_STALE','專案、來源或工作階段已變更；請重新讀取全部明選面。');}
    get pending(){return !!this.lease||['reading','previewing','confirmable','confirming','cancelling','unknown'].includes(this.phase);}
    assertIdle(){if(this.pending)throw fail('FT_BATCH_PENDING','先確認或取消整批候選；未知結果只核對原回執。');}
    get recipes(){const value=this.host.readFeatureAttachment(F.KIND)||F.empty();F.validate(value);return clone(value.recipes.filter(r=>admitted(r.template)));}
    async open(){
      this.assertIdle();this.host.assertEditable();this.owner=this.stamp();this.rows=[];this.refusal=null;this.readResult=null;this.phase='reading';
      try{
        const r=await this.transport.command('framing-template-batch-read');this.assertCurrent();
        if(r?.ok!==true||r.schema!=='framing-template-batch-read/1'||!hash(r.contextKey)||!hash(r.definitionFingerprint)||typeof r.revision!=='string'||!/^(0|[1-9]\d{0,19})$/.test(r.revision)||!integer(r.maxFaces)||r.maxFaces<1||!Array.isArray(r.boundaries)||new Set(r.boundaries).size!==r.boundaries.length||!r.boundaries.every(integer)||!same(r.templates,ALLOWED)||!r.resources||!RESOURCES.every(name=>integer(r.resources[name]?.used)&&integer(r.resources[name]?.limit)&&r.resources[name].limit>0))throw fail(r?.code||'FT_BATCH_READ_CONTRACT',r?.error||'原生整批來源或容量資訊不完整。');
        this.readResult=clone(r);this.phase='ready';this.reason='逐面明選來源；整批容量由原生於預覽時裁定。';return clone(r);
      }catch(e){this.phase=e.code==='FT_BATCH_STALE'?'stale':'rejected';this.reason=e.message;throw e;}
    }
    async addFace(boundaryId,recipeId){
      this.assertIdle();this.assertCurrent();
      if(!this.readResult?.boundaries.includes(boundaryId))throw fail('FT_BATCH_FACE_REQUIRED','請明選目前存在的封閉面。');
      if(this.rows.some(row=>row.boundaryId===boundaryId))throw fail('FT_BATCH_DUPLICATE','同批不可重複邊界，另選框架也不會視為另一面。');
      const recipe=this.recipes.find(r=>r.id===recipeId);if(!recipe||!admitted(recipe.template))throw fail('FT_BATCH_TEMPLATE','整批只接受明選的 flat-ceiling/1 或 flat-ceiling/2 已保存配方。');
      this.phase='reading';const row=new S.Session({host:this.host,transport:this.transport,boundaryId,template:recipe.template});
      try{
        await row.open();this.assertCurrent();
        if(!['revision','contextKey','definitionFingerprint'].every(key=>row.readResult[key]===this.readResult[key]))throw fail('FT_BATCH_STALE','各面來源不屬於同一 World 封印，請重新讀取整批。');
        row.select(recipeId);this.rows.push({boundaryId,session:row});this.phase='ready';this.reason='已加入面 '+boundaryId+'；仍須逐面明選框架、板材及 X。';return row;
      }catch(e){this.phase=e.code==='FT_BATCH_STALE'?'stale':'rejected';this.reason=e.message;throw e;}
    }
    removeFace(boundaryId){this.assertIdle();this.assertCurrent();this.rows=this.rows.filter(r=>r.boundaryId!==boundaryId);this.refusal=null;}
    selectSource(boundaryId,on,material,sources){this.assertIdle();this.assertCurrent();const row=this.rows.find(r=>r.boundaryId===boundaryId);if(!row)throw fail('FT_BATCH_FACE_REQUIRED','請先加入這片面。');return row.session.selectSource(on,material,sources);}
    payload(){
      this.assertCurrent();if(!this.readResult||!this.rows.length)throw fail('FT_BATCH_FACE_REQUIRED','至少明選一片面及完整來源。');
      const faces=this.rows.map(row=>{const p=row.session.payload();if(!admitted(p.template)||p.existing!==undefined)throw fail('FT_BATCH_TEMPLATE','此整批只建立新矩形骨架；沿用既有鋪排請使用單面入口。');if(!['revision','contextKey','definitionFingerprint'].every(k=>(k==='revision'?p.expectedRevision:p[k])===this.readResult[k]))throw fail('FT_BATCH_STALE','各面來源封印不同，禁止混批。');const {schema,expectedRevision,contextKey,definitionFingerprint,...face}=p;return face;});
      return {schema:'framing-template-batch-generate/1',expectedRevision:this.readResult.revision,contextKey:this.readResult.contextKey,definitionFingerprint:this.readResult.definitionFingerprint,faces};
    }
    validCandidate(r){
      try{
      const p=r?.preview;if(r?.ok!==true||!hash(r.ownerKey)||p?.schema!=='framing-template-batch-preview/1'||p.valid!==true||!integer(p.token)||p.token<1||p.token>4294967295||p.revision!==this.readResult?.revision||p.failedFace!==null||p.countsComplete!==true||!Array.isArray(p.faces)||p.faces.length!==this.rows.length||p.capacity!==this.readResult.resources.timbers.limit||!integer(p.existingMembers)||!integer(p.addedMembers)||!integer(p.totalMembers)||p.totalMembers!==p.existingMembers+p.addedMembers||p.totalMembers>p.capacity)return false;
      let cumulative=p.existingMembers;
      return p.faces.every((f,i)=>{const row=this.rows[i];cumulative+=f.memberCount;return f.index===i&&f.boundaryId===row.boundaryId&&f.on===row.session.selectedSource?.on&&f.code==='OK'&&f.error===''&&integer(f.memberCount)&&f.memberCount===f.preview?.members?.length&&f.cumulativeMembers===cumulative&&f.preview.token===p.token&&row.session.validCandidate({ok:true,ownerKey:r.ownerKey,preview:f.preview});})&&cumulative===p.totalMembers;
      }catch{return false;} // A malformed owned reply must still reach exact-token cleanup.
    }
    release(){if(this.lease)this.host.finishTimberPreview(this.lease);this.lease=null;this.candidate=null;this.ownerKey=null;this.pendingCommand=null;this.cancelReturnPhase=null;}
    async discardCandidate(nextPhase){this.phase='cancel-required';await this.cancel();if(this.phase!=='unknown')this.phase=nextPhase;}
    async preview(){
      this.assertIdle();const payload=this.payload();
      await this.host.prepareExternalPreview({kind:'framing-template-batch'}); // H4: wait for other owners' cleanup before acquiring
      this.assertIdle();if(JSON.stringify(payload)!==JSON.stringify(this.payload()))throw fail('FT_BATCH_STALE','等候期間整批輸入已變更，未送出原預覽。');
      this.lease=this.host.beginTimberPreview('framing-template-batch');this.refusal=null;this.phase='previewing';this.reason='原生正在驗證整批；尚未寫入任何一面。';
      try{
        const r=await this.transport.post('/framing-template/batch-preview',payload);
        if(!r?.ok){this.refusal=r?.preview?clone(r.preview):null;this.release();this.phase='rejected';throw fail(r?.code||'FT_BATCH_REJECTED',r?.error||'完整整批候選不成立。');}
        if(!this.validCandidate(r)){
          if(integer(r.preview?.token)&&r.preview.token>0&&hash(r.ownerKey)){this.candidate={token:r.preview.token};this.ownerKey=r.ownerKey;await this.discardCandidate('rejected');}else{this.release();this.phase='rejected';}
          throw fail('FT_BATCH_PREVIEW_CONTRACT','候選每面或整批摘要不完整，沒有可確認的骨架。');
        }
        this.candidate=clone(r.preview);this.ownerKey=r.ownerKey;this.phase='confirmable';
        if(!this.current()){await this.discardCandidate('stale');throw fail('FT_BATCH_STALE','晚到的整批候選已取消，請重新明選。');}
        this.host.bindTimberPreview(this.lease,this.candidate.token);this.reason='整批已通過原生完整驗證；確認才一次寫入全部面。';return clone(r.preview);
      }catch(e){if(e.transport){this.phase='unknown';this.pendingCommand=e.command||null;}else if(this.phase==='previewing'){this.release();this.phase='rejected';}this.reason=e.message;throw e;}
    }
    async cancel(){
      if(['reading','previewing','confirming','cancelling','unknown'].includes(this.phase))throw fail('FT_BATCH_PENDING','結果未確認，不能重送或取消未知候選。');
      if(!this.candidate){this.release();this.phase='ready';this.refusal=null;this.reason='已取消本次整批，World 與歷史保持原樣。';return {ok:true,history_changed:false};}
      if(this.owner.session!==this.stamp().session)throw fail('FT_BATCH_STALE','服務工作階段已變更，不把舊令牌送到新工作。');
      const command=`framing-template-batch-cancel ${this.candidate.token} ${this.ownerKey}`;this.cancelReturnPhase=this.phase;this.phase='cancelling';this.pendingCommand=command;const r=await this.transport.command(command);
      if(r.transport){this.phase='unknown';this.reason='取消結果未明，重新連線只查原回執。';return r;}
      if(!r.ok){this.phase=this.cancelReturnPhase||'cancel-required';this.cancelReturnPhase=null;this.pendingCommand=null;throw fail(r.code||'FT_BATCH_CANCEL_REJECTED',r.error||'取消遭拒，保留候選待核對。');}
      this.release();this.phase='ready';this.reason='整批已取消，World、歷史及配方保持原樣。';return r;
    }
    async confirm(){
      if(this.phase!=='confirmable'||!this.candidate)throw fail('FT_BATCH_NOT_CONFIRMABLE','沒有可確認的完整整批候選。');
      this.assertCurrent();this.host.assertTimberPreview(this.lease,this.candidate.token);const command=`framing-template-batch-confirm ${this.candidate.token} ${this.ownerKey}`;this.pendingCommand=command;this.phase='confirming';const r=await this.transport.command(command);
      if(r.transport){this.phase='unknown';this.reason='確認結果未明，只核對原回執，禁止重送。';return r;}
      this.finishConfirmation(r);return r;
    }
    finishConfirmation(r){this.release();this.phase=r.ok?'committed':'rejected';this.reason=r.ok?'所有面已一次確認為正式骨架；一筆復原即可全部還原。':r.error||'整批確認遭拒，沒有部分提交。';if(r.ok){this.owner=this.stamp();this.readResult=null;this.rows=[];}}
    settleRecovered(command,r){if(this.phase!=='unknown'||command!==this.pendingCommand)return false;if(command.startsWith('framing-template-batch-confirm ')){this.finishConfirmation(r);return true;}if(command.startsWith('framing-template-batch-cancel ')){if(r.ok){this.release();this.phase='ready';this.reason='已核對原取消回執。';}else{this.phase=this.cancelReturnPhase||'cancel-required';this.cancelReturnPhase=null;this.pendingCommand=null;this.reason=r.error||'原取消失敗，候選仍保留。';}return true;}return false;}
    async settlePreviewReceipt(command,r){if(this.phase!=='unknown'||command!==this.pendingCommand||!command.startsWith('framing-template-batch-preview '))return false;if(r?.ok&&integer(r.preview?.token)&&r.preview.token>0&&hash(r.ownerKey)){this.candidate={token:r.preview.token};this.ownerKey=r.ownerKey;await this.discardCandidate('stale');if(this.phase!=='unknown'){this.reason='已核對並取消未知整批預覽；請重新明選。';}}else{this.release();this.phase='rejected';this.reason=r?.error||'原整批預覽未成功。';}return true;}
    invalidate(reason){if(['confirming','cancelling','unknown'].includes(this.phase)){this.reason=reason;return;}this.phase='stale';this.reason=reason;}
    retire(){this.retired=true;if(!this.pending)this.release();}
  }
  return Object.freeze({BatchSession,ALLOWED,RESOURCES,admitted});
});
