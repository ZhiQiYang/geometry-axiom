/* R03 host transaction owner. Native owns generation, checking and World writes. */
(function(root,factory){const api=factory(typeof module==='object'&&module.exports?require('./framing-recipes.js'):root.GeometryFramingRecipes);if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometryFramingSession=api;})(typeof globalThis!=='undefined'?globalThis:this,F=>{
  'use strict';
  const clone=v=>JSON.parse(JSON.stringify(v));
  const canonical=v=>Array.isArray(v)?'['+v.map(canonical).join(',')+']':v&&typeof v==='object'?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}':JSON.stringify(v);
  const same=(a,b)=>canonical(a)===canonical(b);
  const DEFINITION_CHAIN=['finish-surface','panel-fill','derived-placement','from-fill','guide','timber','place'];
  const hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
  const previewCleanupComplete=r=>r?.ok===true&&Number.isInteger(r.preview?.token)&&r.preview.token>0&&r.preview.token<=4294967295&&hash(r.ownerKey);
  const existingIds=v=>v&&typeof v==='object'&&!Array.isArray(v)&&same(Object.keys(v).sort(),['fillId','gridId','hostId'])&&Object.values(v).every(id=>Number.isInteger(id)&&id>=0&&id<=4294967295);
  const validBeamSources=beams=>Array.isArray(beams)&&new Set(beams.map(b=>b?.id)).size===beams.length&&beams.every(b=>b&&Number.isInteger(b.id)&&b.id>=0&&b.id<=4294967295&&b.ref==='b'+b.id&&['x','y'].includes(b.axis)&&Array.isArray(b.world?.min)&&Array.isArray(b.world?.max)&&b.world.min.length===3&&b.world.max.length===3&&b.world.min.every(Number.isSafeInteger)&&b.world.max.every(Number.isSafeInteger)&&b.world.min.every((n,i)=>n<b.world.max[i]));
  /* L511-2 W7_EXPLICIT_TEMPLATE_DISPATCH: each shipped (id, version) pair is listed with
   * its read shape, scope and candidate contract. There is no default branch: a pair not
   * listed here is refused by name before any request, never routed to another version.
   * X1 reuse of a confirmed R02 chain is defined for /1 and /2 only (obstacle-free rectangle). */
  const PROFILES=Object.freeze({
    'flat-ceiling/1':Object.freeze({reuse:true,scope:'rectangle-common-policy',readTemplate:false,versionedPreview:false,beam:false,ready:'矩形第一片：先保存配方，再明選本次框架與材料語意。'}),
    'flat-ceiling/2':Object.freeze({reuse:true,scope:'rectangle-fixed-jig-no-retreat',readTemplate:true,versionedPreview:true,beam:false,ready:'政策 A 固定治具：先保存配方，再明選本次框架與材料語意；需退縫或貼邊移主支的排法仍拒絕。'}),
    'flat-ceiling/7':Object.freeze({reuse:false,scope:'single-through-beam',readTemplate:true,versionedPreview:true,beam:true,ready:'單一直樑：明選完成面框架與正式 RC 樑；保留原高度與起鋪，預覽逐層檢查。'}),
  });
  const templateKey=t=>t&&typeof t==='object'&&typeof t.id==='string'&&Number.isSafeInteger(t.version)?t.id+'/'+t.version:null;
  const profile=t=>{const key=templateKey(t);if(key===null||!Object.hasOwn(PROFILES,key))throw fail('FT_TEMPLATE_DISPATCH','此模板 id／版本組合不在本版的明列對照表內；不送讀取、不改走其他版本或生成器。');return PROFILES[key];};
  const validRect=r=>Array.isArray(r)&&r.length===4&&r.every(Number.isSafeInteger)&&r[0]<r[2]&&r[1]<r[3];
  const validBeamCandidate=(p,s)=>{
    if(!profile(s.template).beam)return true;
    const refs=s.selectedSource?.sources?.obstacles;
    if(refs?.length===0)return p?.beam===null;
    const beam=p?.beam,source=s.readResult?.sources?.beams?.find(b=>b.ref===refs?.[0]);
    return !!beam&&!!source&&beam.ref===source.ref&&same(beam.world,source.world)&&validRect(beam.projectedRect)&&Array.isArray(beam.normalInterval)&&beam.normalInterval.length===2&&beam.normalInterval.every(Number.isSafeInteger)&&beam.normalInterval[0]<beam.normalInterval[1]&&typeof beam.panelIntersects==='boolean'&&typeof beam.timberIntersects==='boolean'&&beam.panelIntersects===beam.timberIntersects&&(beam.mode==='split')===beam.timberIntersects&&['clear','split'].includes(beam.mode)&&Array.isArray(beam.components)&&beam.components.length===(beam.mode==='split'?2:1)&&beam.components.every(validRect);
  };
  const fail=(code,message)=>Object.assign(new Error(code+'：'+message),{code});
  // With the exact token and owner from this service's preview, native TOKEN
  // means that pair no longer names a live R03 candidate, not that it can retry.
  const missingCandidate=result=>result.ok===false&&!result.stale&&!result.transport&&result.code==='TOKEN';
  class Session {
    previewGeneration=0;
    constructor({host,transport,boundaryId,template=F.TEMPLATE}){this.host=host;this.transport=transport;this.boundaryId=boundaryId;this.template=clone(template);this.phase='idle';this.reason='先保存配方，再明選本次來源並預覽。';this.collection=F.empty();this.currentRecipe=null;this.selectedSource=null;this.readResult=null;this.candidate=null;this.ownerKey=null;this.lease=null;this.pendingCommand=null;this.cancelRejection=null;this.retired=false;this.owner=this.stamp();}
    get recipes(){return clone(this.collection.recipes);}
    get pending(){return !!this.lease||['reading','previewing','confirmable','confirming','cancelling','unknown'].includes(this.phase);}
    stamp(){const p=this.host.getProjectState(),e=this.host.getEvidenceState();return {contextToken:p.contextToken,revision:p.revision,session:e.session};}
    current(){return !this.retired&&same(this.owner,this.stamp());}
    assertCurrent(){if(!this.current())throw fail('FT_STALE','面、專案、工作階段或來源已變更，請重新選取；舊候選不能確認。');}
    assertIdle(){if(this.pending)throw fail('FT_PENDING','請先確認或取消候選；結果未明時只能核對原回執。');}
    restore(){
      this.assertIdle();const value=this.host.readFeatureAttachment(F.KIND)||F.empty();F.validate(value);
      this.collection=clone(value); // FT_H11_COLD_OPEN_NO_SEARCH: restoration has no native request.
      this.currentRecipe=null;this.selectedSource=null;this.readResult=null;this.owner=this.stamp();this.phase='idle';return this.recipes;
    }
    select(id){this.assertIdle();this.assertCurrent();const r=this.collection.recipes.find(r=>r.id===id);if(!r)throw fail('FT_RECIPE_MISSING','請選現有配方。');this.currentRecipe=clone(r);this.selectedSource=null;return clone(r);}
    save(recipe){
      this.assertIdle();this.assertCurrent();this.host.assertEditable();const next=F.upsert(this.collection,recipe);
      this.host.setFeatureAttachment(F.KIND,next,this.owner.contextToken);
      this.collection=clone(next);this.currentRecipe=clone(recipe);this.owner=this.stamp();this.selectedSource=null;this.phase='ready';this.reason='配方已保存為一筆專案紀錄，尚未新增骨架。';return clone(recipe);
    }
    remove(id){this.assertIdle();this.assertCurrent();this.host.assertEditable();const next=F.remove(this.collection,id);this.host.setFeatureAttachment(F.KIND,next,this.owner.contextToken);this.collection=clone(next);this.currentRecipe=null;this.selectedSource=null;this.owner=this.stamp();this.reason='配方已刪除；既有正式物件保持不變。';}
    validateRead(r){
      const version=this.template.version,{scope,beam,reuse}=profile(this.template);
      if(beam&&!validBeamSources(r?.sources?.beams))return false;
      if(r?.source?.existing!==undefined&&(!reuse||!Array.isArray(r.source.existing)||!r.source.existing.every(p=>p&&existingIds({fillId:p.fillId,hostId:p.hostId,gridId:p.gridId})&&same(Object.keys(p).sort(),['fillId','gridId','hostId','on','sources'])&&r.source.placements?.some(frame=>frame.id===p.on)&&p.sources?.panel&&p.sources?.threshold)))return false;
      return r?.ok===true&&r.schema==='framing-template-read-result/'+version&&typeof r.revision==='string'&&/^(0|[1-9]\d{0,19})$/.test(r.revision)&&hash(r.contextKey)&&hash(r.definitionFingerprint)&&r.source?.boundaryId===this.boundaryId&&Array.isArray(r.source.outer)&&r.source.outer.length===4&&r.source.outer.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isSafeInteger))&&r.source.holes===0&&Array.isArray(r.source.placements)&&r.source.placements.every(p=>Number.isSafeInteger(p.id)&&p.id>=0&&p.frame&&Array.isArray(p.frame.origin)&&p.frame.origin.length===3&&p.frame.origin.every(Number.isSafeInteger)&&['+x','-x','+y','-y','+z','-z'].includes(p.frame.u)&&['+x','-x','+y','-y','+z','-z'].includes(p.frame.v))&&same({id:r.generator?.id,version:r.generator?.version,policyFingerprint:r.generator?.policyFingerprint},this.template)&&r.generator.scope===scope&&same(r.generator.defaults,F.DEFAULTS)&&Array.isArray(r.sources?.panels)&&Array.isArray(r.sources?.parameters);
    }
    async open(template=this.template){
      this.assertIdle();if(!F.availability({template}).canGenerate)throw fail('FT_GENERATOR_UNAVAILABLE','請明選目前可用的不可變模板版本。');const chosen=profile(template);this.template=clone(template);this.restore();this.host.assertEditable();this.phase='reading';this.reason='正在讀取本次封閉面與可明選框架。';
      const schema='framing-template-read/'+this.template.version,request=chosen.readTemplate?{schema,boundaryId:this.boundaryId,template:clone(this.template)}:{schema,boundaryId:this.boundaryId};
      try{const r=await this.transport.post('/framing-template/read',request);this.assertCurrent();if(!this.validateRead(r))throw fail(r?.code||'FT_READ_CONTRACT',r?.error||'來源或不可變模板契約不完整；未提供生成動作。');this.readResult=clone(r);this.phase='ready';this.reason=chosen.ready;return clone(r);}
      catch(error){this.phase=error.code==='FT_STALE'?'stale':'rejected';this.reason=error.message;throw error;}
    }
    selectSource(on,material,sources,existing){
      this.assertIdle();this.assertCurrent();this.selectedSource=null;if(!this.readResult?.source.placements.some(p=>p.id===on))throw fail('FT_SOURCE_REQUIRED','請明選這個面目前的放置框架；保存的提示不會自動綁定。');
      if(!same(material,{boundary:'rc',timber:'literal'}))throw fail('FT_MATERIAL_REQUIRED','請明示 RC 邊界與本配方整數角材尺寸。');
      const panel=this.readResult.sources.panels.map(p=>p.value||p).find(p=>p.id===sources?.panel?.id&&p.version===sources?.panel?.version&&p.kind==='panel');
      const card=this.readResult.sources.parameters.find(p=>p.id===sources?.threshold?.parameterId),field=card?.fields?.find(f=>f.id===sources?.threshold?.fieldId&&f.type==='dimension');
      if(!panel||!field)throw fail('FT_ENGINEERING_SOURCE_REQUIRED','請明選固定板材版本與承接門檻 X 的 dimension 欄位；不會代入隱藏常數。');
      const chosen={panel:{id:panel.id,version:panel.version},threshold:{parameterId:card.id,fieldId:field.id}};
      if(existing!==undefined&&(!profile(this.template).reuse||!existingIds(existing)||!(this.readResult.source.existing||[]).some(choice=>same(choice,{...existing,on,sources}))))throw fail('FT_EXISTING_SOURCE_REQUIRED','請明選目前鋪排、宿主、來源主格及其固定材料／門檻，不會猜測替換。');
      if(profile(this.template).beam){
        const refs=sources?.obstacles;
        if(!Array.isArray(refs)||refs.length>1||refs.some(ref=>!this.readResult.sources.beams.some(b=>b.ref===ref)))throw fail('FT_BEAM_SOURCE_REQUIRED','請明選一根現有正式 RC 樑，或明選本次無障礙；不從位置推測，也不補樑深。');
        chosen.obstacles=clone(refs); // W7_EXPLICIT_BEAM_SOURCE
      }
      this.selectedSource={on,material:clone(material),sources:chosen,...(existing===undefined?{}:{existing:clone(existing)})};return clone(this.selectedSource);
    }
    payload(){
      this.assertCurrent();F.assertGeneratable(this.currentRecipe);if(!same(this.currentRecipe,this.collection.recipes.find(r=>r.id===this.currentRecipe.id)))throw fail('FT_RECIPE_UNSAVED','請先保存這份配方，再生成。');
      if(!same(this.currentRecipe.template,this.template))throw fail('FT_VERSION_SOURCE','配方與本次讀取的模板版本不同，請明選該版本並重新讀取來源；不會自動換版。');
      if(!this.readResult||!this.selectedSource)throw fail('FT_SOURCE_REQUIRED','每次生成都要明選目前來源、放置框架與材料語意。');
      const panel=this.readResult.sources.panels.map(p=>p.value||p).find(p=>p.id===this.selectedSource.sources.panel.id&&p.version===this.selectedSource.sources.panel.version);
      if(panel.width!==this.currentRecipe.defaults.panelWidth||panel.length!==this.currentRecipe.defaults.panelLength)throw fail('FT_PANEL_MISMATCH','配方板寬／板長與明選固定板材不同；請明設並保存符合來源的配方，不會自動換尺寸。');
      return {schema:'framing-template-generate/1',expectedRevision:this.readResult.revision,contextKey:this.readResult.contextKey,boundaryId:this.boundaryId,on:this.selectedSource.on,definitionFingerprint:this.readResult.definitionFingerprint,template:clone(this.currentRecipe.template),parameters:clone(this.currentRecipe.defaults),layout:clone(this.currentRecipe.preference),material:clone(this.selectedSource.material),sources:clone(this.selectedSource.sources),...(this.selectedSource.existing===undefined?{}:{existing:clone(this.selectedSource.existing)})};
    }
    validCandidate(r){if(!validBeamCandidate(r?.preview,this))return false;const p=r?.preview;return r?.ok===true&&hash(r.ownerKey)&&p?.schema==='framing-template-preview/1'&&(!profile(this.template).versionedPreview||same(p.template,this.currentRecipe?.template)&&hash(p.definitionFingerprint))&&Number.isInteger(p.token)&&p.token>0&&p.token<=4294967295&&p.valid===true&&p.revision===this.readResult?.revision&&Array.isArray(p.members)&&p.members.length>0&&p.members.every(m=>m&&typeof m.kind==='string'&&typeof m.role==='string'&&Array.isArray(m.rect)&&m.rect.length===4&&m.rect.every(Number.isSafeInteger)&&m.rect[0]<m.rect[2]&&m.rect[1]<m.rect[3]&&Number.isSafeInteger(m.length)&&m.length>0&&Number.isSafeInteger(m.A)&&m.A>0&&Number.isSafeInteger(m.B)&&m.B>0)&&Array.isArray(p.seams?.u)&&Array.isArray(p.seams?.v)&&Array.isArray(p.marks)&&same(p.definitionChain,DEFINITION_CHAIN)&&same(p.sources,this.selectedSource?.sources)&&same(p.existing,this.selectedSource?.existing)&&p.supportComplete===true&&Array.isArray(p.support)&&p.support.every(s=>['u','v'].includes(s.axis)&&typeof s.k==='string'&&/^-?(0|[1-9]\d*)$/.test(s.k)&&Array.isArray(s.range)&&s.range.length===2&&s.range.every(Number.isSafeInteger)&&s.range[0]<s.range[1]&&Number.isSafeInteger(s.left)&&s.left>=0&&Number.isSafeInteger(s.right)&&s.right>=0&&s.supported===true);}
    release(){this.host.finishTimberPreview(this.lease);this.lease=null;this.candidate=null;this.ownerKey=null;this.pendingCommand=null;this.cancelRejection=null;}
    async preview(isCurrent=()=>true){
      this.assertIdle();const payload=this.payload(),generation=++this.previewGeneration;
      const intent=clone({recipe:this.currentRecipe,source:this.selectedSource});
      const assertIntent=()=>{
        this.assertCurrent();
        if(!isCurrent()||generation!==this.previewGeneration||!same(intent,{recipe:this.currentRecipe,source:this.selectedSource})||!same(payload,this.payload()))
          throw fail('FT_STALE','等候期間輸入或取消狀態已變更，未送出原預覽。');
      };
      await this.host.prepareExternalPreview({kind:'framing-template'}); // H4_R03_WAIT_BEFORE_ACQUIRE
      this.assertIdle();assertIntent();
      this.lease=this.host.beginTimberPreview('framing-template');this.phase='previewing';this.reason='正在生成並核對整組候選；尚未寫入。';
      try{
        const r=await this.transport.post('/framing-template/preview',payload,this.owner.session,this.lease,assertIntent);
        if(r?.ok===false){this.release();this.phase='rejected';throw fail(r?.code||'FT_PREVIEW_REJECTED',r?.error||'完整候選未通過，場景保持原狀。');}
        if(!previewCleanupComplete(r)){
          this.phase='unknown'; // H4_R03_MALFORMED_PREVIEW_RETAINS_OWNER
          throw fail('FT_PREVIEW_CLEANUP_UNKNOWN','預覽回應缺少有效的候選 token 或 owner；結果仍未明，請核對原回執。');
        }
        if(!this.validCandidate(r)){
          this.candidate={token:r.preview.token};this.ownerKey=r.ownerKey;this.phase='confirmable';await this.cancel();
          if(this.phase!=='unknown')this.phase='rejected'; // H4_R03_UNKNOWN_CLEANUP_PRESERVED
          throw fail('FT_PREVIEW_CONTRACT','候選資料不完整，沒有可確認的骨架。');
        }
        this.candidate=clone(r.preview);this.ownerKey=r.ownerKey;this.phase='confirmable';
        if(!this.current()){
          await this.cancel();
          if(this.phase==='unknown')throw fail('FT_STALE',this.reason); // H4_R03_LATE_UNKNOWN_CLEANUP_PRESERVED
          this.phase='stale';throw fail('FT_STALE','晚到的候選已取消；來源變更後須重新選取。');
        }
        this.host.bindTimberPreview(this.lease,this.candidate.token);this.phase='confirmable';this.reason='整組候選已通過原生驗證；確認才寫入一筆歷史。';return clone(r.preview);
      }catch(error){if(error.transport){this.phase='unknown';this.pendingCommand=error.command||null;}else if(this.phase==='previewing'){this.release();this.phase=error.code==='FT_STALE'?'stale':'rejected';}this.reason=error.message;throw error;}
    }
    finishMissingCandidate(){
      this.release();this.phase='rejected';this.reason='本次候選已不存在，不能再確認；請重新預覽。';
    }
    async cancel(){
      if(['confirming','previewing','unknown'].includes(this.phase))throw fail('FT_PENDING','結果尚未確認；請先核對原回執，不能重送或取消未知候選。');
      ++this.previewGeneration;
      if(!this.candidate){this.release();this.phase='ready';this.reason='已取消本次輸入，沒有新增物件或歷史。';return {ok:true,history_changed:false};}
      const session=this.stamp().session;
      if(this.owner.session&&session&&this.owner.session!==session){
        this.release();this.phase='stale';this.reason='服務工作階段已替換；舊候選已退役，沒有把舊 token 傳給新服務。';
        return {ok:true,history_changed:false,expired:true}; // Z3_R03_EPOCH_RETIRE_NO_SEND
      }
      if(this.owner.session!==session)throw fail('FT_STALE','尚未核對服務工作階段，不會傳送舊 token。');
      const command=`framing-template-cancel ${this.candidate.token} ${this.ownerKey}`;
      this.phase='cancelling';this.pendingCommand=command;this.cancelRejection=null;
      const result=await this.transport.command(command); // FT_H10_CANCEL_NO_WRITE: cancel never confirms.
      if(result.transport&&result.sent===false){this.phase='cleanup-required';this.pendingCommand=null;this.reason='取消尚未送出，沒有待查回執；連線恢復後請取消原候選。';throw fail('FT_CANCEL_NOT_SENT',this.reason);} // Z3_R03_UNSENT_CANCEL
      if(result.transport){this.phase='unknown';this.reason='取消結果未明；重新連線只查原回執，不重送。';return result;}
      const rejection=this.finishCancellation(result);if(rejection)throw rejection;return result;
    }
    finishCancellation(result,recovered=false){
      if(missingCandidate(result)){this.finishMissingCandidate();return;}
      if(result.ok){this.release();this.phase='ready';this.reason=recovered?'已核對原取消回執，沒有新增骨架。':'本次生成已取消，配方與場景保持取消前原狀。';return;}
      this.phase='cleanup-required';this.pendingCommand=null;
      this.reason=result.error||(recovered?'原取消未成功，候選仍待處理。':'取消遭拒，候選仍待核對。');
      const rejection=fail(result.code||'FT_CANCEL_REJECTED',this.reason);
      if(!result.transport)this.cancelRejection=rejection;
      return rejection;
    }
    async confirm(){
      if(this.phase!=='confirmable'||!this.candidate)throw fail('FT_NOT_CONFIRMABLE','沒有可確認的本次候選。');
      this.assertCurrent();this.host.assertTimberPreview(this.lease,this.candidate.token);
      const command=`framing-template-confirm ${this.candidate.token} ${this.ownerKey}`;this.pendingCommand=command;this.phase='confirming';
      const result=await this.transport.command(command);
      if(result.transport&&result.sent===false){this.phase='cleanup-required';this.pendingCommand=null;this.reason='確認尚未送出；請取消原候選後重新預覽，沒有待查回執。';return result;} // Z3_R03_UNSENT_CONFIRM
      if(result.transport){this.phase='unknown';this.reason='確認結果未明；重新連線只查原回執，禁止重送。';return result;}
      this.finishConfirmation(result);return result;
    }
    finishConfirmation(result){
      if(missingCandidate(result)){this.finishMissingCandidate();return;}
      // Host preflight and X-Geometry-Stale do not prove native consumption.
      const consumed=result.ok||!result.stale&&!result.transport&&['STALE','NATIVE_INVALID'].includes(result.code);
      if(!consumed){this.phase='cleanup-required';this.pendingCommand=null;this.reason=(result.error||'確認遭拒。')+' 請取消原候選後重新預覽；不會重送確認。';return;} // Z3_R03_REJECT_RETAINS_OWNER
      this.release();this.phase=result.ok?'committed':'rejected';this.reason=result.ok?'骨架已整筆確認為一般正式物件；配方不擁有物件，冷開不重新搜尋。':result.error||'確認遭拒，沒有提交本次骨架。';
      if(result.ok){this.owner=this.stamp();this.selectedSource=null;this.readResult=null;}
    }
    settleRecovered(command,result){
      if(this.phase!=='unknown'||command!==this.pendingCommand||this.owner.session!==this.stamp().session)return false; // Z3_R03_RECEIPT_SESSION
      if(command.startsWith('framing-template-confirm ')){this.finishConfirmation(result);return true;}
      if(command.startsWith('framing-template-cancel ')){this.finishCancellation(result,true);return true;}
      return false;
    }
    async settlePreviewReceipt(command,result){
      if(this.phase!=='unknown'||this.pendingCommand!==command||!command.startsWith('framing-template-preview ')||this.owner.session!==this.stamp().session)return false;
      if(result?.ok!==false&&!previewCleanupComplete(result)){
        this.reason='預覽回執缺少有效的候選 token 或 owner；保留原回執與候選所有權，請重新核對。';
        throw fail('FT_PREVIEW_CLEANUP_UNKNOWN',this.reason); // H4_R03_MALFORMED_RECEIPT_RETAINS_OWNER
      }
      if(result?.ok){
        this.candidate={token:result.preview.token};this.ownerKey=result.ownerKey;this.phase='confirmable';await this.cancel();
        if(this.phase!=='unknown'){this.phase='stale';this.reason='已核對並取消先前未知的預覽；請重新選取來源。';}
      }else{this.release();this.phase='rejected';this.reason=result?.error||'已核對原預覽未成功，未寫入場景。';}
      return true;
    }
    invalidate(reason='來源已變更，舊候選不得確認。'){++this.previewGeneration;this.reason=reason;if(['confirming','cancelling','unknown','previewing'].includes(this.phase))return;this.phase=this.candidate?'stale':'rejected';if(!this.candidate)this.readResult=null;this.selectedSource=null;}
    retire(){this.retired=true;this.invalidate('專案或面已切換，舊候選不可確認。');}
  }
  return Object.freeze({Session,DEFINITION_CHAIN:Object.freeze(DEFINITION_CHAIN),PROFILES,templateKey,profile,previewCleanupComplete});
});
