/* GEO-198: references are optional presentation/provenance, not a geometry model. */
"use strict";
const ReferenceWorkspace = (() => {
  const P = GeometryProject, uuid = () => crypto.randomUUID();
  const escape = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;" }[c]));
  const fresh = () => ({ id: uuid(), name: "未命名專案", sources: new Map(), groups: new Map(), models: [], modelsDirty: false,
    reconstructionReviews: new Map(), faceProjections: new Map(), faceProjectionsDirty: false, engineeringDrafts: [], assemblyDrafts: [], featureAttachments: [], scenarioCatalog:null, pending: new Set(), dirty: false,
    provenance:{kind:"server",label:"服務目前保留的場景（來源未確認）",openedAt:null,lastSavedAt:null,lastDownloadAt:null} });
  const history = new P.ContextHistory(fresh);
  const revisions = new WeakMap(), selections = new WeakMap(), contextTokens = new WeakMap();
  const modelOperationIdentities = new WeakMap();
  let pdfLib, modal = null, busy = false, busyLabel = "", busyShort = "處理中", sequence = 0, pendingLoad = null;
  let modelRead = null;
  let importRenderingContext = null;
  let assemblyConfirmation = null, preparingSceneLoad = false, sceneTransaction = null;
  let timberPreview = null;
  let roomTransaction = null;
  const featureConfirmations=new Map();
  const evidenceConfirmations=new Map();
  let presentedModelContext = null, presentedModels = null;
  let presentedProjectionContext = null, presentedProjections = null;
  let presentedDraftContext = null, presentedDrafts = null;
  let recovery = {state:"pending",message:"尚未檢查本分頁的恢復資料。"};
  let recoveryKey = null, recoveryDB = null, recoveryTimer = null, recoveryWriting = false, recoveryAgain = false, recoveryReady = false;
  let recoveryFinishReceipt = null;
  let releaseRecoveryLock = null, recoveryAttempted = false;
  let contextConflict = false, externalEpoch = 0;
  let editorLease = "unchecked", editorLeaseSession = null;
  let exclusivePreviewRecoverySession = null, exclusivePreviewRecovery = null;
  let nativeRevision = null, nativeSession = null, nativePending = 0;
  let nativeDefinitionRevision = null;
  const scenarioContext = () => window.GeometryNativeContext?.scenario || null;
  let scenarioBootstrap = "blocked", scenarioInitializationAttempted = false, scenarioInitializationPermit = null;
  let scenarioFreeze = null, lastScenarioRelease = null;
  const E = P.Features.Evidence, preparedReferences = new WeakMap(), preparedFeatures = new WeakMap(), caseCommitKey = Object.freeze({});
  function observeNativeRevision(result) {
    const session = connection.session || "";
    if (session !== nativeSession) {nativeSession = session; nativeRevision = null; nativeDefinitionRevision = null;}
    const value = result?.revision;
    const text = Number.isSafeInteger(value) && value >= 0 ? String(value) :
      typeof value === 'string' && /^(0|[1-9]\d{0,19})$/.test(value) && BigInt(value) <= 18446744073709551615n ? value : null;
    if (text !== null && (nativeDefinitionRevision === null || BigInt(text) > BigInt(nativeDefinitionRevision)))
      nativeDefinitionRevision = text;
    // Preserve the existing numeric consumer contract. PF6 uses the exact text
    // field; older numeric consumers fail closed outside their safe range.
    if (nativeDefinitionRevision !== null)
      nativeRevision = BigInt(nativeDefinitionRevision) <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(nativeDefinitionRevision) : null;
  }
  function beginNativeOperation(command) {
    if (command !== "preview-recover-exclusive" && !/^(boundary-pair|framing-template|pf6|space-finish-copy)-confirm /.test(command))
      if (!/^(line |drag |reset$|default$|undo$|redo$|loadfile |engineering-confirm |assembly-confirm |section-profile-confirm |panel-fill-confirm |definition-import-confirm |timber-edit-confirm )/.test(command)) return null;
    nativePending++;
    let ended = false;
    return () => {if (!ended) {ended = true; nativePending--;}};
  }
  async function recoverExclusivePreview() {
    const session=typeof connection==="undefined"?"":connection.session||"";
    if(editorLease!=="owned"||editorLeaseSession!==session||!session)
      return {ok:true,recovered:false,skipped:true};
    if(exclusivePreviewRecoverySession===session)
      return {ok:true,recovered:false,skipped:true};
    if(exclusivePreviewRecovery?.session===session)return exclusivePreviewRecovery.promise;
    const promise=(async()=>{
      const result=await api("preview-recover-exclusive");
      if(editorLease!=="owned"||editorLeaseSession!==session||connection.session!==session)
        throw new Error("編輯權限或服務工作階段已變更，未接受候選回收結果。");
      if(!result?.ok)throw new Error(result?.error||"無法回收先前分頁遺留的候選。");
      exclusivePreviewRecoverySession=session;return result;
    })();
    exclusivePreviewRecovery={session,promise};
    try{return await promise;}
    finally{if(exclusivePreviewRecovery?.promise===promise)exclusivePreviewRecovery=null;}
  }
  function getEvidenceState() {
    const p = getProjectState(), operation = getModelOperationState();
    return {projectScope:p.id,contextToken:p.contextToken,revision:p.revision,
      nativeRevision:nativeSession === (connection.session || "") ? nativeRevision : null,
      nativeDefinitionRevision:nativeSession === (connection.session || "") ? nativeDefinitionRevision : null,
      session:connection.session || "",undo:operation.undo,redo:operation.redo,
      blocked:operation.blocked || nativePending > 0 || connection.phase !== "ready"};
  }
  const recoveryPeer=uuid();
  const recoveryChannel=typeof BroadcastChannel!=="undefined"?new BroadcastChannel("geometry-canvas-project-recovery-v1"):null;
  if(recoveryChannel)recoveryChannel.onmessage=event=>{
    if(event.data?.peer===recoveryPeer || typeof connection==="undefined" || event.data?.session!==connection.session)return;
    recoveryReady=false;externalEpoch++;
    revisions.set(context(),revision(context())+1);
    if(editorLease==="readonly" || editorLease==="unavailable"){
      recoveryMessage("readonly","編輯分頁已更新服務中的工作內容。本分頁仍僅供查看；請關閉原編輯分頁，再按「重新連接此工作」。接管時會重新核對來源，不沿用目前畫面的附件關聯。");return;
    }
    contextConflict=true;
    recoveryMessage("external","另一個分頁已修改服務中的場景，本分頁已暫停編輯、保存及恢復資料更新。請開啟正確專案或建立新專案，避免混用不同專案的附件。");
  };
  function notifySceneChange(){recoveryChannel?.postMessage({peer:recoveryPeer,session:typeof connection!=="undefined"?connection.session:null});}
  function assertConfirmationIdle(){
    if(assemblyConfirmation)throw new Error((assemblyConfirmation.evidenceCommand?'證據採用':assemblyConfirmation.timberCommand?'角材':assemblyConfirmation.featureCommand?'網格變更':'組構')+"確認結果尚未取得，請先等候結果或重新連線，再編輯或切換專案。");
  }
  function assertAssemblyIdle(){assertConfirmationIdle();if(timberPreview)throw new Error("角材候選尚未結束，請先確認或取消。");if(roomTransaction)throw new Error("房間操作尚未確認，請先確認、取消或恢復結果。");}
  function assertEditorLease(){
    if(editorLease==="readonly" || editorLease==="unavailable")throw new Error("另一個分頁正在編輯這份工作，或瀏覽器無法確認編輯權限。本分頁僅供查看；請關閉原編輯分頁，再從專案資訊重新連接。");
    if(editorLeaseSession && connection.session!==editorLeaseSession)throw new Error("服務工作階段已變更，請重新連接後再編輯。");
    if(scenarioContext() && scenarioBootstrap!=="ready" && !scenarioInitializationPermit)
      throw new Error("這份試改尚未取得可核對的完整資料，原生內容已保留；不能重新匯入舊方案覆蓋它。");
  }
  function assertWritableLease(){assertAssemblyIdle();assertEditorLease();}
  function assertEditable(transactionOwner=null){assertWritableLease();if((sceneTransaction&&sceneTransaction!==transactionOwner)||preparingSceneLoad||pendingLoad)throw new Error("場景載入結果尚未確認，請先等候結果或重新連線，再編輯或復原。");if(contextConflict)throw new Error("另一個分頁已變更目前場景。請先開啟正確的 .gcanvas 專案或建立新專案，再編輯或保存。");}
  // A derived view retains its source boundary id for provenance. It must not
  // grant reference metadata writes through that id; save/history stay global.
  function assertReferenceEditable() {
    assertEditable();
    if (oc.edit?.readonly) throw new Error("這一版還沒開放在派生承載面上編輯參考資料；此頁僅供查看。");
  }
  function beginSceneTransaction(){assertWritableLease();if(sceneTransaction||preparingSceneLoad||pendingLoad)throw new Error("請先確認上一筆場景載入結果再開啟。");return sceneTransaction={};}
  function finishSceneTransaction(owner){if(sceneTransaction===owner){sceneTransaction=null;schedulePresentation();}}
  const context = () => history.frame.context;
  // The native commit and its local history observation must finish before
  // another project or mutation can become the current history frame.
  function beginAssemblyConfirmation(){
    assertEditable();
    if(busy || oc.busy || preparingSceneLoad || pendingLoad || history.group)throw new Error("請先完成目前操作，再確認組構變更。");
    assemblyConfirmation={context:context(),frame:history.frame};schedulePresentation();return assemblyConfirmation;
  }
  function assemblyConfirmationCurrent(stamp){return context()===stamp.context && history.frame===stamp.frame;}
  const externalPreviewKinds=new Set(['timber-edit','boundary-pair','framing-template','pf6','pf4b','space-finish-copy']);
  function assertExternalPreviewKind(kind){
    if(!externalPreviewKinds.has(kind))throw new Error('預覽來源無法核對，未取得編輯權限。');
  }
  async function prepareExternalPreview({kind,owner=null}={}){
    assertExternalPreviewKind(kind);
    const check=()=>{
      if(owner){
        if(owner.kind!==kind)throw new Error('候選來源與編輯權限不符，請重新預覽。');
        assertTimberPreview(owner);
      }else assertEditable();
      if(contextConflict||connection.phase!=='ready'||!connection.session||
         busy||oc.busy||history.group||nativePending)
        throw new Error('請先完成目前操作並確認服務連線，再重新預覽。');
    };
    check();
    const source={context:context(),frame:history.frame,project:getProjectState(),
      session:connection.session,nativeSession,nativeRevision,externalEpoch};
    // R14 owns both the queued candidate and its native cancellation. Waiting
    // here must not acquire a preview lease or cancel this caller's owner.
    const retired=await window.InfiniteGridWorkspace?.retireForExternalPreview?.();
    if(retired?.ok===false)throw new Error(retired.error||'網格候選尚未清理完成，未開始其它預覽。');
    const current=getProjectState();
    if(context()!==source.context||history.frame!==source.frame||current.id!==source.project.id||
       current.contextToken!==source.project.contextToken||current.revision!==source.project.revision||
       connection.session!==source.session||nativeSession!==source.nativeSession||
       nativeRevision!==source.nativeRevision||externalEpoch!==source.externalEpoch)
      throw Object.assign(new Error('等候預覽清理期間，專案或服務內容已變更，請重新預覽。'),{code:'PREVIEW_STALE'});
    check();
  }
  function beginTimberPreview(kind='timber-edit'){
    assertExternalPreviewKind(kind);
    assertEditable();
    if(busy||oc.busy||history.group)throw new Error('請先完成目前操作，再預覽角材變更。');
    timberPreview={kind,context:context(),frame:history.frame,session:connection.session,revision:revision(context()),token:null,
      nativeDefinitionRevision:getEvidenceState().nativeDefinitionRevision,presentationRevision:null};
    return timberPreview;
  }
  function assertTimberPreview(owner,token=null){
    assertConfirmationIdle();assertEditorLease();
    if(!owner||timberPreview!==owner||!assemblyConfirmationCurrent(owner)||owner.session!==connection.session||
       owner.revision!==revision(context())||roomTransaction||sceneTransaction||preparingSceneLoad||pendingLoad||busy||oc.busy||history.group||
       ['pf6','pf4b'].includes(owner.kind)&&owner.nativeDefinitionRevision!==null&&owner.nativeDefinitionRevision!==getEvidenceState().nativeDefinitionRevision||
       token!==null&&(timberTokenKey(token)===null||owner.token!==timberTokenKey(token)))throw new Error('角材候選或工作世代已失效，請重新預覽。');
  }
  function timberTokenKey(token){return featureTokenKey(token);}
  function bindTimberPreview(owner,token){
    assertTimberPreview(owner);const key=timberTokenKey(token);if(key===null)throw new Error('角材候選識別不完整。');owner.token=key;
    if(owner.kind==='pf4b')owner.cleanupToken=key;
    if(['pf6','pf4b'].includes(owner.kind)&&owner.nativeDefinitionRevision===null)owner.nativeDefinitionRevision=getEvidenceState().nativeDefinitionRevision;
  }
  function retainTimberPreviewCleanup(owner,token){
    const key=featureTokenKey(token);
    if(!owner||timberPreview!==owner||owner.kind!=='pf4b'||key===null)throw new Error('快照清理候選識別不完整。');
    owner.cleanupToken=key;
  }
  function ownsTimberPreviewToken(token,kind='timber-edit',cleanup=false){
    const key=featureTokenKey(token);
    return key!==null&&timberPreview?.kind===kind&&(cleanup?timberPreview.cleanupToken:timberPreview.token)===key;
  }
  function clearTimberPreviewToken(owner){
    // A retired view cannot clear a transferred confirmation or another owner.
    if(!owner||timberPreview!==owner)return false;
    owner.token=null;return true;
  }
  function assertTimberPreviewKind(kind){
    assertExternalPreviewKind(kind);
    if(timberPreview?.kind!==kind)throw new Error('候選來源與編輯權限不符，請重新預覽。');
    assertTimberPreview(timberPreview);
  }
  function assertTimberPreviewToken(token,kind=null){
    if(kind!==null)assertTimberPreviewKind(kind);
    assertTimberPreview(timberPreview,token);
  }
  function beginTimberConfirmation(token,command='timber-edit-confirm '+featureTokenKey(token)){
    const kind=command.startsWith('engineering-confirm ')?'pf4b':command.split('-confirm ')[0];
    assertTimberPreviewToken(token,kind);
    assemblyConfirmation={...timberPreview,timberCommand:command};
    if(kind==='pf6')assemblyConfirmation.pf6Preview=timberPreview;
    if(kind==='pf4b')assemblyConfirmation.pf4bPreview=timberPreview;
    // R03 keeps the same preview lease until its exact terminal result or cancellation.
    // A rejected HTTP/preflight confirmation has not consumed the native candidate.
    if(!command.startsWith('framing-template-confirm '))timberPreview=null; // Z3_R03_LEASE_UNTIL_TERMINAL
    schedulePresentation();return assemblyConfirmation;
  }
  function finishTimberPreview(owner){if(owner&&timberPreview===owner){timberPreview=null;schedulePresentation();}}
  // D41a/I52a: bind one valid native candidate to its lease together with the
  // exact explanation it will add. The attachment is admitted (capacity and
  // format) now; only the matching confirm receipt publishes this proposal, in
  // the same history step as the native commit.
  function prepareSpaceFinishCopy(owner,preview){
    const S=P.Features.SpaceFinishProvenance;
    if(!S.DECLARED)throw new Error('此服務尚未宣告 saved-space-finish-copy/1；未開放一次取值。');
    if(owner?.kind!=='space-finish-copy')throw new Error('候選來源與編輯權限不符，請重新預覽。');
    assertTimberPreview(owner);
    if(preview?.valid!==true||preview.capability!==S.CAPABILITY)throw new Error('原生候選沒有宣告一次取值能力或未通過驗證。');
    const record=S.fromNative(preview.provenance,getProjectState().id),before=readFeatureAttachment(S.KIND);
    const proposal=structuredClone(featureProposal(S.KIND,S.append(before,record)));
    bindTimberPreview(owner,preview.token);
    owner.spaceFinish={native:structuredClone(preview.provenance),record,before,proposal};
    return structuredClone(record);
  }
  function isTimberPresentationCommand(command){return timberPreview?.kind==='pf6'&&/^line canvas-pos\s/.test(command);}
  function assertTimberPresentation(command){
    if(!isTimberPresentationCommand(command))throw new Error('只有目前候選的純畫布位置可在預覽中調整。');
    assertTimberPreviewKind('pf6');
  }
  function refreshTimberPreviewPresentation(owner){
    if(!owner||owner.kind!=='pf6'||timberPreview!==owner||!assemblyConfirmationCurrent(owner)||owner.session!==connection.session||
       owner.nativeDefinitionRevision===null||owner.nativeDefinitionRevision!==getEvidenceState().nativeDefinitionRevision||
       owner.presentationRevision!==revision(context()))return false;
    owner.revision=owner.presentationRevision;owner.presentationRevision=null;return true;
  }
  function featureTokenKey(token){
    // Native preview emits a uint32 number; the confirm command carries its
    // decimal text. Both representations must name the same prepared lease.
    if(typeof token==='string'&&!/^[1-9]\d{0,9}$/.test(token))return null;
    if(typeof token!=='number'&&typeof token!=='string')return null;
    const value=Number(token);
    return Number.isInteger(value)&&value>0&&value<=4294967295?String(value):null;
  }
  function prepareFeatureConfirmation(token,kind,value,expectedContextToken){
    P.Features.assertKind(kind);P.Features.validateGridDraft(value,true);assertEditable();
    const key=featureTokenKey(token);
    if(key===null||getProjectState().contextToken!==expectedContextToken||
       busy||history.group||pendingLoad||preparingSceneLoad||!sameModelData(kind===P.Features.GRID_KIND?readGridDraft(value.draftId):readFeatureAttachment(kind),value) ||
       kind===P.Features.GRID_KIND && (readGridDrafts().orphans.includes(value.draftId) || value.inputRefs.some(r=>r.lost)))
      throw new Error("草稿或專案已變更，請重新預覽確認。");
    preflightGridConfirmation(kind,value);
    featureConfirmations.clear();
    featureConfirmations.set(key,{context:context(),frame:history.frame,kind,value:JSON.parse(JSON.stringify(value)),
      revision:revision(context()),session:connection.session,nativeRevision});
  }
  function beginFeatureConfirmation(token){
    const key=featureTokenKey(token),prepared=featureConfirmations.get(key);if(!prepared)return null;
    featureConfirmations.delete(key);assertEditable();
    if(busy||history.group||pendingLoad||preparingSceneLoad||!assemblyConfirmationCurrent(prepared)||
       prepared.revision!==revision(context())||prepared.session!==connection.session||prepared.nativeRevision!==nativeRevision||
       !sameModelData(prepared.kind===P.Features.GRID_KIND?readGridDraft(prepared.value.draftId):readFeatureAttachment(prepared.kind),prepared.value))throw new Error("草稿確認已過期，未套用。");
    preflightGridConfirmation(prepared.kind,prepared.value);
    assemblyConfirmation={...prepared,featureCommand:"line confirm "+key};schedulePresentation();return assemblyConfirmation;
  }
  function preflightGridConfirmation(kind,value){
    if(kind!==P.Features.GRID_KIND)return;
    const c=readGridDrafts(),drafts=c.drafts.filter(d=>d.draftId!==value.draftId),orphans=c.orphans.filter(id=>id!==value.draftId);
    featureProposal(kind,P.Features.gridDraftValue(drafts,orphans,true,readFeatureAttachment(kind)?.schema===P.Features.GRID_DRAFTS_SCHEMA),true);
  }
  function cancelFeatureConfirmation(token){featureConfirmations.delete(featureTokenKey(token));}
  function prepareEvidenceConfirmation(token,intent,expectedStamp){
    assertEditable();const key=featureTokenKey(token),initial=getEvidenceState();
    if(key===null||initial.blocked||!sameModelData(initial,expectedStamp)||busy||oc.busy||history.group||
       !intent||!/^[a-f0-9]{64}$/.test(intent.sourceFingerprint))throw new Error("採用或專案已變更，請重新預覽。");
    const frozen=structuredClone(intent),before=readFeatureAttachment(E.KIND);
    E.validate(before);const index=before.links.findIndex(link=>link.evidenceId===frozen.before?.evidenceId);
    if(index<0||!sameModelData(before.links[index],frozen.before))throw new Error("證據已變更，請重新選擇採用值。");
    const after=structuredClone(before);after.links[index]=E.previewAdoption(before.links[index],frozen.candidate);
    const proposal=structuredClone(featureProposal(E.KIND,after));
    evidenceConfirmations.clear();evidenceConfirmations.set(key,{context:context(),frame:history.frame,
      revision:revision(context()),session:connection.session,nativeRevision,key,before,after,proposal,intent:frozen,index});
  }
  function beginEvidenceConfirmation(token){
    const key=featureTokenKey(token),prepared=evidenceConfirmations.get(key);if(!prepared)return null;
    evidenceConfirmations.delete(key);assertEditable();
    if(busy||oc.busy||history.group||!assemblyConfirmationCurrent(prepared)||prepared.revision!==revision(context())||
       prepared.session!==connection.session||prepared.nativeRevision!==nativeRevision||!sameModelData(readFeatureAttachment(E.KIND),prepared.before))
      throw new Error("採用候選已過期，未送出確認。");
    // Revalidate full attachment/root capacity immediately before the native
    // lease. Success is published only in observe of this exact receipt.
    featureProposal(E.KIND,prepared.after);
    assemblyConfirmation={...prepared,evidenceCommand:"engineering-confirm "+key};schedulePresentation();return assemblyConfirmation;
  }
  function cancelEvidenceConfirmation(token){evidenceConfirmations.delete(featureTokenKey(token));}
  function finishAssemblyConfirmation(stamp,result){
    if(assemblyConfirmation!==stamp)return;
    // 未提交不代表原生預覽已釋放。把原租約交還 Session，但不交還確認權。
    if(stamp?.pf6Preview&&result?.ok===false){timberPreview=stamp.pf6Preview;timberPreview.token=null;}
    if(stamp?.pf4bPreview&&result?.ok===false){timberPreview=stamp.pf4bPreview;timberPreview.token=null;}
    assemblyConfirmation=null;schedulePresentation();scheduleRecovery();
  }
  const safe = fn => async (...args) => { try { return await fn(...args); } catch (e) { toast(e.message || "參考資料操作失敗"); } };
  function group(bid, create = false) {
    if(create)assertReferenceEditable();
    if (!history.frame.ids.has(bid) && create) history.frame.ids.set(bid, uuid());
    const key = history.frame.ids.get(bid);
    if (!key) return null;
    if (!context().groups.has(key) && create) context().groups.set(key, { activePageId: "", pages: [] });
    return context().groups.get(key) || null;
  }
  function active(bid) { const shared = window.RoomCollectionWorkspace?.sourcePage(bid); if (shared) return shared; const g = group(bid); return g?.pages.find(p => p.id === g.activePageId) || null; }
  function sharedRoom(bid) {
    return (context().featureAttachments || []).find(record => record.kind === P.Features.ROOM_KIND)?.value.rooms
      .find(room => room.boundaryRef.id === bid && room.reviewState !== "needs-reassociation") || null;
  }
  function assertLegacyTarget(bid) {
    if (sharedRoom(bid)) throw new Error("共享房間使用共同來源；請從房間列表編輯或解除列表關聯。");
  }
  function assertRoomDraftIdle() {
    if (window.RoomCollectionWorkspace?.hasWork) throw new Error("請先完成、取消或恢復目前房間草稿，再切換專案或來源。");
  }
  let presentationFrame = 0;
  function revision(c) { return revisions.get(c) || 0; }
  function getProjectState() {
    const c = context(), frame = history.frame;
    // Undo may return to the same context object. A former asynchronous owner
    // must not regain write permission merely because that project is visible.
    if (!contextTokens.has(frame)) contextTokens.set(frame, uuid());
    return {id:c.id,contextToken:contextTokens.get(frame),revision:revision(c),dirty:!!c.dirty,saved:!!c.saved};
  }
  function getModelOperationState() {
    const identity=value=>{if(!value)return null;if(!modelOperationIdentities.has(value))modelOperationIdentities.set(value,uuid());return modelOperationIdentities.get(value);};
    let blocked=busy||!!oc.busy||!!sceneTransaction||preparingSceneLoad||!!pendingLoad||!!history.group;
    try{assertModelReady();}catch(_){blocked=true;}
    const project=getProjectState(),session=typeof connection==='undefined'?'':connection.session||'';
    // Only opaque scalar identities cross the model owner boundary. A caller
    // cannot mutate a context, frame or history entry through this snapshot.
    return Object.freeze({context:identity(context()),frame:identity(history.frame),revision:project.revision,
      contextToken:project.contextToken+':'+session,undo:identity(history.undo.at(-1)),redo:identity(history.redo.at(-1)),
      group:identity(history.group),blocked:!!blocked});
  }
  function dirty(reason = "") { const c = context(); revisions.set(c, revision(c) + 1); c.dirty = true; c.dirtyReason = reason; c.downloaded = false; schedulePresentation(); scheduleRecovery(); }
  function statusText(c = context()) {
    return busy ? busyLabel || "處理中…" : editorLease==="readonly" || editorLease==="unavailable" ? "另一分頁編輯中 · 唯讀" : contextConflict ? "場景已由其他分頁變更 · 暫停編輯" : fe.draft?.pts?.length ? "外環草稿尚未套用" : fe.ulCalib?.pts?.length ? "校準尚未套用" : c.downloaded ? "已產生下載 · 請確認檔案" : c.dirty ? c.dirtyReason || "有未保存的變更" : c.provenance?.kind === "example" && !c.saved ? "範例已載入 · 尚未另存" : c.saved ? "已保存" : "尚未保存";
  }
  function getProjectInfo() {
    const c=context(),p=c.provenance || fresh().provenance;
    return {id:c.id,name:c.name,sourceKind:p.kind,sourceLabel:p.label,openedAt:p.openedAt || null,
      lastSavedAt:p.lastSavedAt || null,lastDownloadAt:p.lastDownloadAt || null,statusText:statusText(c),
      undoLabel:history.actionLabel("undo") || (history.undo.length ? "上一步模型修改" : null),
      historyNote:history.undo.length ? "可復原本頁已記錄的操作；開啟專案、新專案及清空內容也各算一步。" : "本頁尚無可確認的復原記錄；服務較早的幾何歷史不保證能恢復附件與工程草稿。",
      recovery:{...recovery},editingBlocked:!!assemblyConfirmation || contextConflict || editorLease==="readonly" || editorLease==="unavailable" || !!scenarioContext()&&scenarioBootstrap!=="ready"};
  }
  function markSceneSource(label,kind="scene") {
    assertWritableLease();
    contextConflict=false;
    context().provenance={kind,label,openedAt:new Date().toISOString(),lastSavedAt:null,lastDownloadAt:null};
    recoveryReady=!!recoveryDB && !!recoveryKey;
    present();scheduleRecovery();
  }
  function recoveryMessage(state,message) { recovery={state,message};schedulePresentation(); }
  function recoveryStore(mode,operation) {
    return new Promise((resolve,reject)=>{
      const transaction=recoveryDB.transaction("projects",mode),request=operation(transaction.objectStore("projects"));
      transaction.oncomplete=()=>resolve(request?.result);transaction.onerror=()=>reject(transaction.error || new Error("本機恢復資料寫入失敗。"));
      transaction.onabort=()=>reject(transaction.error || new Error("本機恢復資料交易已中止。"));
    });
  }
  const sceneFingerprint = text => P.sha(new TextEncoder().encode(text.replace(/\r\n/g,"\n")));
  function scheduleRecovery() {
    if(!recoveryReady)return;
    if(recoveryWriting){recoveryAgain=true;return;}
    if(recoveryTimer)clearTimeout(recoveryTimer);
    recoveryTimer=setTimeout(()=>{recoveryTimer=null;persistSession();},600);
  }
  async function persistSession() {
    if(!recoveryReady)return;
    // A live B never qualifies a debounce record for Resume. Qualification is
    // only the explicit frozen pause below; the whole editing epoch is disarmed.
    if(scenarioContext())return;
    if(recoveryWriting){recoveryAgain=true;return;}
    if(busy || oc.busy || history.group || pendingLoad || preparingSceneLoad || assemblyConfirmation || sceneTransaction){scheduleRecovery();return;}
    if(fe.draft?.pts?.length || fe.ulCalib?.pts?.length || (window.PanelFillWorkspace?.pending || window.PanelFillBuilderWorkspace?.pending || window.PanelFillSnapshotWorkspace?.pending || window.FramingWorkspace?.pending) || window.WorkspaceShell?.saveState().blocked){
      recoveryMessage("draft","本次外環、校準或工作區草稿尚未套用；恢復資料只保留上次完成的工作內容。");return;
    }
    recoveryWriting=true;
    try {
      const session=typeof connection!=="undefined"?connection.session:null;
      if(!session)throw new Error("尚未確認服務工作階段，未建立恢復資料。");
      const {bytes,stamp,scene}=await exportSnapshot(),c=stamp.context;
      const record={version:1,session,sceneHash:await sceneFingerprint(scene),bytes,updatedAt:new Date().toISOString(),
        project:{dirty:!!c.dirty,dirtyReason:c.dirtyReason || "",saved:!!c.saved,downloaded:!!c.downloaded,provenance:{...c.provenance}}};
      if(recoveryFinishReceipt?.session===session&&recoveryFinishReceipt.key===recoveryKey)record.finishReceipt=recoveryFinishReceipt.hash;
      assertSnapshot(stamp);
      if(!recoveryReady || connection.session!==session)throw new Error("服務或其他分頁已變更，未更新恢復資料。");
      await recoveryStore("readwrite",store=>store.put(record,recoveryKey));
      if(contextConflict)return;
      if(!unchanged(stamp)){recoveryAgain=true;return;}
      recoveryMessage("ready","已在本機保留本分頁的專案恢復資料；這不等於已保存成檔案。未套用的工具草稿與復原歷史不會保留。");
    } catch(error) {
      if(!contextConflict)recoveryMessage("unavailable","本機恢復資料未更新："+(error.message || "儲存空間不可用")+"請保存專案檔案。");
    } finally {recoveryWriting=false;if(recoveryAgain){recoveryAgain=false;scheduleRecovery();}}
  }
  async function restoreSession() {
    if(recoveryAttempted)return {...recovery};
    recoveryAttempted=true;
    if(typeof navigator==="undefined" || !navigator.locks){
      editorLease="unavailable";
      recoveryMessage("readonly","此瀏覽器無法確認單一分頁的編輯權限，目前僅供查看。請使用支援工作鎖定的瀏覽器重新開啟。");present();return {...recovery};
    }
    let initial={context:context(),frame:history.frame,revision:revision(context())},epoch=externalEpoch;
    const assertInitial=()=>{if(externalEpoch!==epoch || !unchanged(initial))throw new Error("檢查恢復資料期間目前專案已變更，未套用舊資料。");};
    const reading={context:initial.context,frame:initial.frame,message:"正在檢查本分頁的恢復資料…"};
    modelRead=reading;
    busy=true;busyLabel=reading.message;present();
    let preparedContext=null;
    try {
      const serviceSession=typeof connection!=="undefined"?connection.session:null;
      if(!serviceSession)throw new Error("尚未確認服務工作階段，請重新連接。");
      if(editorLease!=="owned"){
        const takingOver=editorLease==="readonly" || editorLease==="unavailable";
        const writable=await new Promise((resolve,reject)=>{
          navigator.locks.request("geometry-canvas-service-editor-"+serviceSession,{ifAvailable:true},async lock=>{
            if(!lock){resolve(false);return;}
            resolve(true);await new Promise(()=>{});
          }).catch(reject);
        });
        if(!writable){editorLease="readonly";recoveryMessage("readonly","另一個分頁正在編輯這個服務的工作內容。本分頁僅供查看，未讀取或寫入專案恢復資料。請關閉原編輯分頁，再按「重新連接此工作」。");return {...recovery};}
        editorLease="owned";editorLeaseSession=serviceSession;
        if(takingOver){
          // A reader's displayed world may have changed many times. Establish
          // an unknown predecessor before checking this tab's recovery package.
          history.undo=[];history.redo=[];history.group=null;history.blockCoreRedo=false;
          history.frame={context:fresh(),ids:new Map()};contextConflict=false;
          reading.context=context();reading.frame=history.frame;sync();
          initial={context:context(),frame:history.frame,revision:revision(context())};epoch=externalEpoch;
        }
      }
      if(typeof indexedDB==="undefined"){recoveryMessage("unavailable","此瀏覽器無法保留本分頁的完整專案。重新整理前請保存 .gcanvas 檔案。");return {...recovery};}
      const storageKey="geometry-canvas-recovery-tab-v1",scenario=scenarioContext();
      if(scenario){
        if(scenario!==serviceSession)throw new Error("試改來源與原生工作階段不符，未開啟恢復資料。");
        recoveryKey="geometry-scenario-recovery-"+serviceSession;
      }else{
        if(!window.sessionStorage)throw new Error("本分頁儲存空間不可用。");
        recoveryKey=window.sessionStorage.getItem(storageKey);
        if(!recoveryKey){recoveryKey=uuid();window.sessionStorage.setItem(storageKey,recoveryKey);}
      }
      const locked=await new Promise((resolve,reject)=>{
        navigator.locks.request("geometry-canvas-recovery-"+recoveryKey,{ifAvailable:true},async lock=>{
          if(!lock){resolve(false);return;}
          resolve(true);await new Promise(release=>{releaseRecoveryLock=release;});
        }).catch(reject);
      });
      if(!locked){recoveryKey=null;recoveryMessage("unavailable","另一個分頁正在使用這份恢復資料。本分頁未讀取或覆蓋它；請另存專案檔案。");return {...recovery};}
      recoveryDB=await new Promise((resolve,reject)=>{
        const request=indexedDB.open("geometry-canvas-recovery",1);
        request.onupgradeneeded=()=>request.result.createObjectStore("projects");
        request.onsuccess=()=>resolve(request.result);request.onerror=()=>reject(request.error);request.onblocked=()=>reject(new Error("本機恢復資料庫被其他視窗占用。"));
      });
      if(scenario){
        // A surviving native B is not enough to prove its latest browser-only
        // metadata. Bootstrap never restores or overwrites an old B checkpoint.
        // Only the exact fresh initializing ticket can authorize first import.
        recoveryReady=false;
        recoveryMessage("scenario-blocked","試改原生內容與既有恢復資料已保留。中斷的試改尚不能證明完整恢復，請回原方案核對或明確捨棄。");
        return {...recovery};
      }
      let record=await recoveryStore("readonly",store=>store.get(recoveryKey)),finishPin=null;assertInitial();
      // A Finish can commit in storage before its local UI acknowledgement.
      // Its immutable receipt takes precedence over an older debounce record,
      // but only in the original parent recovery namespace and native session.
      const ticket=await readStoredScenarioTicket(serviceSession);assertInitial();
      if(ticket?.phase==="retiring"&&ticket.retirement.reason==="finish"&&ticket.retirement.checkpoint.parentKey===recoveryKey){
        const pin=ticket.retirement.checkpoint;
        const saved=await recoveryStore("readonly",store=>store.get(pin.key));assertInitial();
        if(!saved||saved.session!==serviceSession||saved.sceneHash!==pin.sceneHash||await P.sha(saved.bytes)!==pin.packageHash)
          throw new Error("試改完成收據不完整，未覆寫原方案或試改資料。");
        // A successful restore/commit establishes a descendant epoch. Later
        // acknowledged A edits must win over its older immutable Finish copy.
        // An unknown-outcome writer still holding pre-Finish A has no marker.
        if(record?.finishReceipt!==pin.packageHash){record=saved;finishPin=pin;}
      }
      if(!record){recoveryReady=true;recoveryMessage("empty","本分頁尚無恢復資料。服務上的既有幾何來源未知，不能據此推定已保存專案。");return {...recovery};}
      const session=typeof connection!=="undefined"?connection.session:null;
      if(record.version!==1 || !session || record.session!==session){
        recoveryMessage("mismatch","先前專案與目前服務工作階段或場景不一致，未恢復附件、草稿及專案身份，也未覆寫目前場景。請開啟正確的 .gcanvas 檔案。");return {...recovery};
      }
      const stage=label=>{reading.message=label;busyLabel=label;present();};
      stage("正在檢查專案完整性…");
      const loaded=await P.unpack(record.bytes,fflate);assertInitial();
      const archiveHash=await sceneFingerprint(loaded.scene);assertInitial();
      if(archiveHash!==record.sceneHash)throw new Error("本機恢復資料的場景指紋不一致。");
      if(finishPin&&(loaded.manifest.projectId!==finishPin.projectId||!loaded.manifest.scenarioCatalog?.scenarios.some(s=>s.scenarioId===ticket.scenarioId)))
        throw new Error("試改完成收據與原方案身份不符，資料已保留。");
      const probe=await sceneFingerprint(P.stripIdentityLedger(loaded.scene));assertInitial();
      const probed=await api("dump-deidentified");assertInitial();
      const probedHash=probed.ok?await sceneFingerprint(probed.text):null;assertInitial();
      if(!probed.ok || probedHash!==probe){
        recoveryMessage("mismatch","先前專案與目前服務工作階段或場景不一致，未恢復附件、草稿及專案身份，也未覆寫目前場景。請開啟正確的 .gcanvas 檔案。");return {...recovery};
      }
      // Reject a different live scene before native scenario checks or PDF work.
      // Both probes remain tied to this single, integrity-checked archive.
      const {c,ids}=await prepareProjectContext(loaded,"本機恢復專案",stage,assertInitial,true);
      preparedContext=c;
      const verify=await api("dump-deidentified");assertInitial();
      const verifiedHash=verify.ok?await sceneFingerprint(verify.text):null;assertInitial();
      if(!verify.ok || connection.session!==session || verifiedHash!==probe)throw new Error("恢復期間服務場景已變更，未恢復專案。");
      const full=await api("dump");assertInitial();
      const p=record.project;
      if(!p || typeof p.provenance?.kind!=="string" || typeof p.provenance?.label!=="string")throw new Error("本機專案來源記錄不完整。");
      const fullHash=full.ok?await sceneFingerprint(full.text):null;assertInitial();
      const disposition=P.restoreAfterProbe(p, full.ok===true, fullHash, record.sceneHash);
      Object.assign(c,{dirty:disposition.dirty,dirtyReason:disposition.dirtyReason,saved:disposition.saved,downloaded:disposition.downloaded,provenance:{...p.provenance}});
      history.frame={context:c,ids:new Map(ids)};history.undo=[];history.redo=[];history.group=null;history.blockCoreRedo=false;
      if(record.finishReceipt&&/^[a-f0-9]{64}$/.test(record.finishReceipt))recoveryFinishReceipt={session,key:recoveryKey,hash:record.finishReceipt};
      detachedPDFContexts.delete(c);
      recoveryReady=true;sync();
      const restoredNote=disposition.dirtyReason==="身分帳不完整，須先復原上一步才能保存"
        ?"已核對去身分場景，恢復附件與草稿。身分帳不完整，須先復原上一步才能保存。"
        :(disposition.saved===false&&p.saved)
        ?"已核對去身分場景，恢復附件與草稿。完整場景與恢復紀錄不同，尚未保存。"
        :"已核對同一服務及場景，恢復本分頁的專案、來源附件、空間模型與工程草稿。未套用的工具草稿及較早復原歷史無法恢復；檔案保存狀態維持原紀錄。";
      recoveryMessage("restored",restoredNote);
      return {...recovery};
    } catch(error) {
      if(editorLease!=="owned")editorLease="unavailable";
      if(!contextConflict)recoveryMessage("unavailable","未恢復本機專案："+(error.message || "儲存空間不可用")+"目前場景未被覆寫，請開啟 .gcanvas 檔案。");return {...recovery};
    } finally {await releaseDetachedPDFContext(preparedContext);if(modelRead===reading)modelRead=null;busy=false;busyLabel="";present();if(recoveryReady)scheduleRecovery();}
  }
  async function retryRecovery() {
    if(busy)throw new Error("請先等目前操作完成。");
    if(editorLease!=="readonly" && editorLease!=="unavailable")return {...recovery};
    recoveryAttempted=false;return restoreSession();
  }
  function assertContext(c) { if (context() !== c) throw new Error("專案已切換，請在目前專案重新保存或重新選擇來源。"); }
  function cancelSelection(c, g) {
    const jobs = selections.get(c); jobs?.get(g)?.resolve(null); jobs?.delete(g); g.selection = uuid();
  }
  async function referencesReady(c) {
    // Wait for the latest page choice, not a superseded PDF render. Rendering may
    // finish later, but only a live selection is allowed to change saved values.
    for (;;) {
      assertContext(c);
      const jobs = selections.get(c);
      if (jobs) for (const [g, job] of jobs) {
        if (group(job.bid) !== g || g.selection !== job.request) cancelSelection(c, g);
      }
      const pending = [...c.pending, ...[...(jobs?.values() || [])].map(job => job.promise)];
      if (!pending.length) return;
      const results = await Promise.all(pending); assertContext(c);
      const failed = results.find(value => value?.selectionError); if (failed) throw failed.selectionError;
    }
  }
  function schedulePresentation() {
    if (!presentationFrame) presentationFrame = requestAnimationFrame(() => { presentationFrame = 0; present(); });
  }
  function present() {
    const c = context();
    const state = statusText(c);
    // The connection notice remains visible while narrow-screen drawers and
    // editing controls are inert. Reuse it instead of adding another overlay.
    if(typeof connection!=="undefined" && connection.phase==="loading") {
      const read=getModelReadState(),title=document.getElementById("connectionTitle"),message=document.getElementById("connectionMessage");
      if(title)title.textContent=read.phase==="loading"?"正在載入 3D 模型…":"正在讀取場景";
      if(message)message.textContent=read.phase==="loading"?read.message:"連線完成後即可編輯。";
    }
    const short = busy ? busyShort : contextConflict || editorLease==="readonly" || editorLease==="unavailable" ? "唯讀" : fe.draft?.pts?.length || fe.ulCalib?.pts?.length ? "有草稿" : c.downloaded ? "已下載" : c.dirty || !c.saved ? "未保存" : "已保存";
    document.querySelectorAll("[data-project-name]").forEach(el => { const name = c.name + ".gcanvas"; if (el.textContent !== name) { el.textContent = name; el.title = name; } });
    document.querySelectorAll("[data-project-status]").forEach(el => { if (el.textContent !== state) el.textContent = state; el.dataset.statusShort = short; el.title = state; el.setAttribute("aria-label", state); });
    document.querySelectorAll('[data-project-action="save"]').forEach(el => { el.disabled = busy || getProjectInfo().editingBlocked || !!(window.PanelFillWorkspace?.pending || window.PanelFillBuilderWorkspace?.pending || window.PanelFillSnapshotWorkspace?.pending || window.FramingWorkspace?.pending) || !!window.WorkspaceShell?.saveState().blocked; });
    const p = oc.edit && active(oc.edit.bid), source = p && c.sources.get(p.sourceId);
    const summary = document.getElementById("faceReferenceSummary");
    if (summary) {
      const html = p ? `<button type="button" class="reference-source" data-project-action="reference"><strong>${escape(source?.meta.name || "參考圖片")}</strong><span>第 ${p.page} 頁 · ${sharedRoom(oc.edit.bid) ? "共享房間來源" : (group(oc.edit.bid)?.pages.length || 0) + " 張參考頁"}</span><small>${p.calibration ? "已校準" : "未校準"}${p.reviewRequired ? " · 幾何待核對" : ""}</small></button>` : `<p class="reference-empty">尚未加入來源。也可以直接使用上方工具繪製。</p>`;
      if (summary.innerHTML !== html) summary.innerHTML = html;
    }
    document.getElementById("objectWorkspace")?.classList.toggle("reference-editor", !!p && fe.fiTab === "underlay");
    const pane = document.getElementById("faceInspectorContent");
    if (pane) pane.dataset.activeTab = fe.fiTab;
    const activeTab = ["guide", "timber", "grid"].includes(fe.fiTab) ? "components" : fe.fiTab;
    document.querySelectorAll("#faceInspectorTabs [data-fi-tab]").forEach(el => el.setAttribute("aria-pressed", String(el.dataset.fiTab === activeTab)));
    document.querySelectorAll("[data-reference-step]").forEach(el => {
      const step = el.dataset.referenceStep;
      const selected = !p && step === "page" || p && !p.calibration && step === "calibrate" ||
        p && p.calibration && reconstructionState(oc.edit?.bid) !== "confirmed" && step === "draw";
      el.classList.toggle("current", selected);
      if (selected) el.setAttribute("aria-current", "step"); else el.removeAttribute("aria-current");
    });
    window.dispatchEvent(new CustomEvent("project-info-changed"));
  }
  function sync() {
    if (presentedModelContext && presentedModelContext !== context()) {
      for (const g of selections.get(presentedModelContext)?.keys() || []) cancelSelection(presentedModelContext, g);
      sequence++;
      if (modal && modal.context !== context()) closeSource(true);
    }
    const next = {};
    for (const bid of history.frame.ids.keys()) { const p = active(bid); if (p?.src) next[bid] = p; }
    oc.underlays = next;
    const label = document.getElementById("projectName");
    if (label) label.textContent = context().groups.size || context().models.length || context().faceProjections.size || context().engineeringDrafts?.length ? context().name : "";
    schedulePresentation();
    if (presentedModelContext !== context() || presentedModels !== context().models) {
      presentedModelContext = context(); presentedModels = context().models;
      window.dispatchEvent(new CustomEvent("space-models-changed"));
    }
    if (presentedProjectionContext !== context() || presentedProjections !== context().faceProjections) {
      presentedProjectionContext = context(); presentedProjections = context().faceProjections;
      window.dispatchEvent(new CustomEvent("face-projections-changed"));
    }
    if (presentedDraftContext !== context() || presentedDrafts !== context().engineeringDrafts) {
      presentedDraftContext = context(); presentedDrafts = context().engineeringDrafts;
      window.dispatchEvent(new CustomEvent("engineering-drafts-changed"));
    }
  }
  function observe(cmd, result) {
    observeNativeRevision(result);
    if (pendingLoad) return; // A lost load response must be resolved before reusing any face ids.
    if (cmd.startsWith("line ")) {
      cmd = "line " + cmd.slice(5).split("#", 1)[0].trim();
      if (cmd === "line ") return;
    }
    const adoption=assemblyConfirmation?.evidenceCommand===cmd?assemblyConfirmation:null;
    if(adoption&&result.ok&&assemblyConfirmationCurrent(adoption)&&
       (String(result.transaction_id)!==adoption.key||result.definition_sha256!==adoption.intent.sourceFingerprint)){
      contextConflict=true;throw new Error("原生確認收據與採用候選不符；未寫入採用紀錄，請保留場景並重新核對。");
    }
    const spaceFinish=assemblyConfirmation?.kind==='space-finish-copy'&&assemblyConfirmation.timberCommand===cmd?assemblyConfirmation:null;
    if(spaceFinish&&result.ok&&assemblyConfirmationCurrent(spaceFinish)&&
       (String(result.transaction_id)!==spaceFinish.token||!P.Features.SpaceFinishProvenance.sameNative(result.provenance,spaceFinish.spaceFinish?.native))){
      contextConflict=true;throw new Error("原生確認收據與一次取值候選不符；未寫入取值說明，請保留場景並重新核對。");
    }
    const hadModels = context().models.length || context().modelsDirty;
    const hadProjections = context().faceProjections.size || context().faceProjectionsDirty;
    const previousProjections = context().faceProjections;
    history.observe(cmd, result, connection.session);
    if (roomTransaction && result.ok && cmd === "line history-begin") roomTransaction.group = history.group;
    if (roomTransaction && result.ok && cmd === "line history-end") roomTransaction.entry = history.undo.at(-1);
    window.RoomCollectionWorkspace?.observeNativeResult?.(cmd, result);
    const feature=assemblyConfirmation;
    if(spaceFinish&&result.ok&&result.history_changed!==false&&assemblyConfirmationCurrent(spaceFinish)){
      const S=P.Features.SpaceFinishProvenance;
      if(!sameModelData(readFeatureAttachment(S.KIND),spaceFinish.spaceFinish.before)){
        contextConflict=true;throw new Error("取值說明在確認回執抵達前已變更；未覆寫，請保留場景並重新核對。");
      }
      // Same history step: ContextHistory pushed the pre-confirm frame above.
      context().featureAttachments=structuredClone(spaceFinish.spaceFinish.proposal);dirty();
    }
    if(result.ok&&adoption&&assemblyConfirmationCurrent(adoption)){
      if(!sameModelData(readFeatureAttachment(E.KIND),adoption.before)){
        contextConflict=true;throw new Error("採用收據抵達前附件已變更；未覆寫證據。");
      }
      const sealed=E.sealAdoption(adoption.before.links[adoption.index],{...adoption.intent.candidate,confirmed:true});
      if(!sameModelData(sealed,adoption.after.links[adoption.index])){
        contextConflict=true;throw new Error("採用收據無法核對，未覆寫證據。");
      }
      if(result.history_changed===false)history.push(history.snapshot(),"local","採用證據值");
      // The lease owns this evidence record. A late readonly objects response
      // may already have marked another owner's grid sources lost/orphaned.
      // Keep those current records; the adopted record was validated before
      // the native request, including the reserved automatic marking capacity.
      const current=context().featureAttachments.filter(record=>record.kind!==E.KIND);
      const adopted=adoption.proposal.find(record=>record.kind===E.KIND);
      context().featureAttachments=structuredClone([...current,adopted]);
      dirty();window.dispatchEvent(new CustomEvent("evidence-links-changed"));
    }
    if(result.ok&&feature?.featureCommand===cmd&&assemblyConfirmationCurrent(feature)&&sameModelData(feature.kind===P.Features.GRID_KIND?readGridDraft(feature.value.draftId):readFeatureAttachment(feature.kind),feature.value)){
      if(feature.kind===P.Features.GRID_KIND){const c=readGridDrafts();replaceGridDrafts(c.drafts.filter(d=>d.draftId!==feature.value.draftId),c.orphans.filter(id=>id!==feature.value.draftId));}
      else context().featureAttachments=context().featureAttachments.filter(record=>record.kind!==feature.kind);
    }
    if(result.ok && !result.preview)scanGridDrafts(result.deletedObjects || [],cmd==="objects"?result:null,result.history_changed===false);
    if (hadModels && result.ok && /^line\s+(reset|default)\s*$/.test(cmd)) context().modelsDirty = true;
    if (hadProjections && result.ok && /^line\s+(reset|default)\s*$/.test(cmd)) context().faceProjectionsDirty = true;
    const edited = result.ok && !result.preview && cmd.match(/^line\s+(?:boundary|surface)\s+(\d+)\s/);
    if (edited && active(+edited[1])?.calibration) active(+edited[1]).reviewRequired = true;
    if (result.ok && !result.preview && /^(line |drag |reset$|default$|loadfile )/.test(cmd) && !/^line (history-|preview|cancel-preview)/.test(cmd))
      dirty(importRenderingContext === context() && /^line canvas-pos\s/.test(cmd) ? "畫布已自動排版 · 尚未保存" : "");
    // R11 timber-edit, R17 boundary-pair and R02 panel-fill no-op confirmations suppress
    // their scene notification; existing import and other native observers
    // retain their refresh contract.
    if(result.ok && !result.preview && /^(line |drag |reset$|default$|loadfile |engineering-confirm |assembly-confirm |section-profile-confirm |panel-fill-confirm |definition-import-confirm |timber-edit-confirm )/.test(cmd) && !/^line (history-|preview|cancel-preview)/.test(cmd) && (!/^timber-edit-confirm /.test(cmd) || result.history_changed !== false) && !(cmd.startsWith("panel-fill-confirm ") && result.history_changed === false))notifySceneChange();
    if(result.ok && !result.preview && /^(boundary-pair|framing-template|pf6|space-finish-copy)-confirm /.test(cmd) && result.history_changed !== false)notifySceneChange();
    if (result.ok && /^(engineering-confirm|assembly-confirm|section-profile-confirm|panel-fill-confirm|definition-import-confirm|timber-edit-confirm) /.test(cmd) && result.history_changed !== false) dirty();
    if (result.ok && /^(boundary-pair|framing-template|pf6|space-finish-copy)-confirm /.test(cmd) && result.history_changed !== false) dirty();
    if (previousProjections !== context().faceProjections && context().faceProjectionsDirty) dirty();
    if(result.ok&&!result.preview&&isTimberPresentationCommand(cmd)&&timberPreview.nativeDefinitionRevision!==null&&
       timberPreview.nativeDefinitionRevision===getEvidenceState().nativeDefinitionRevision)
      timberPreview.presentationRevision=revision(context());
    sync();
  }
  function getSpaceModels() { return JSON.parse(JSON.stringify(context().models)); }
  function getModelReadState() {
    // Presentation only: the committed model array stays the sole authority.
    // A late read/finally cannot describe or clear a different context/frame.
    const c=context();
    if(modelRead && modelRead.context===c && modelRead.frame===history.frame)
      return {phase:"loading",message:modelRead.message};
    // A failed checkpoint write must keep its project warning without making
    // already confirmed models look unreadable again.
    if(c.provenance?.kind==="server" && !recoveryReady) {
      if(recovery.state==="pending")return {phase:"loading",message:"正在讀取本分頁的 3D 模型…"};
      if(["unavailable","mismatch","readonly","external","scenario-blocked"].includes(recovery.state))
        return {phase:"unavailable",message:recovery.message};
    }
    return {phase:"ready",message:""};
  }
  function getAssemblyDrafts() { return structuredClone(context().assemblyDrafts || []); }
  function readFeatureAttachment(kind, expectedContextToken) {
    P.Features.assertKind(kind);
    if (expectedContextToken !== undefined && expectedContextToken !== getProjectState().contextToken)
      throw new Error("專案已切換，未讀取其他專案的功能附件。");
    const record = (context().featureAttachments || []).find(record => record.kind === kind);
    return record ? JSON.parse(JSON.stringify(record.value)) : null;
  }
  const gridDraftWrite = Symbol("per-draft-write"), reconstructionWrite = Symbol("reconstruction-edit");
  const preparedReconstructionModels = new WeakMap();
  function reconstructionEdit(action, expectedContextToken) {
    assertEditable();
    if (expectedContextToken !== getProjectState().contextToken) throw new Error("補資料編輯上下文已過期，未寫入。");
    if (getModelOperationState().blocked || nativePending) throw new Error("請先完成目前操作，再編輯補資料。");
    const R = P.Features.Reconstruction, previous = readFeatureAttachment(R.KIND);
    const next = R.edit(previous || R.empty(),action);
    return setFeatureAttachment(R.KIND,next,expectedContextToken,{reconstructionWrite});
  }
  function readGridDrafts(expectedContextToken) {
    return P.Features.gridDrafts(readFeatureAttachment(P.Features.GRID_KIND,expectedContextToken));
  }
  function readGridDraft(draftId) {return readGridDrafts().drafts.find(d=>d.draftId===draftId) || null;}
  function replaceGridDrafts(drafts,orphans) {
    const value=P.Features.gridDraftValue(drafts,orphans,true,readFeatureAttachment(P.Features.GRID_KIND)?.schema===P.Features.GRID_DRAFTS_SCHEMA);
    context().featureAttachments=featureProposal(P.Features.GRID_KIND,value,true);
  }
  function scanGridDrafts(deleted,objects=null,localDeletion=false) {
    const c=readGridDrafts();if(!c.drafts.length)return;
    const absent=ref=>deleted.some(d=>P.Features.referenceKey(d)===P.Features.referenceKey(ref) || ref.kind==='parameter-field' && d.kind==='parameter' && d.id===ref.parameterId) || objects &&
      (ref.kind==='parameter-field'?!objects.parameters?.some(p=>p.id===ref.parameterId && p.card.fields.some(f=>f.id===ref.fieldId)):
        !({"grid-system":objects.gridSystems,"grid-binding":objects.gridBindings,"boundary":objects.faces}[ref.kind] || []).some(row=>row.id===ref.id));
    let changed=false;
    for(const d of c.drafts){
      if(d.baseRef && absent(d.baseRef) && !c.orphans.includes(d.draftId)){c.orphans.push(d.draftId);changed=true;}
      for(const ref of d.inputRefs)if(!ref.lost && absent(ref)){ref.lost=true;changed=true;}
    }
    if(changed){if(localDeletion)history.push(history.snapshot(),"local","記錄本交易的來源缺失");replaceGridDrafts(c.drafts,c.orphans);dirty();}
  }
  function setGridDraft(draftId,value,expectedContextToken) {
    const collection=readGridDrafts(expectedContextToken),old=collection.drafts.find(d=>d.draftId===draftId);
    if(value!==null) {
      // Validate before comparing caller data; unchanged legacy flushes persist.
      P.Features.validateGridDraft(value,true,true);
      if(old&&sameModelData(old,value))return readGridDraft(draftId);
      P.Features.validateGridDraft(value,true);
      if(value.draftId!==draftId)throw new Error("網格草稿身分不符。");
      if(old && (old.kind!==value.kind || old.intent!==value.intent || !sameModelData(old.baseRef,value.baseRef)))
        throw new Error("不得靜默更換草稿基底。");
      for(const ref of old?.inputRefs || [])if(ref.lost && value.inputRefs.some(next=>P.Features.referenceKey(next)===P.Features.referenceKey(ref) && !next.lost))
        throw new Error("不得抹除曾缺失來源旗標。");
      const replacements=new Set();
      for(const ref of old?.inputRefs || [])if(ref.lost&&!value.inputRefs.some(next=>P.Features.referenceKey(next)===P.Features.referenceKey(ref))){
        const fields=ref.kind==='parameter-field'?P.Features.sourceFields.filter(field=>field.endsWith('Source')&&!['igUSource','igVSource'].includes(field)&&old.rawForm[field]===`${ref.parameterId}:${ref.fieldId}`):[];
        const card=ref.kind==='parameter-field'&&old.kind==='source'&&old.rawForm.igCard===String(ref.parameterId)&&
          ['igCardU','igCardV'].some(field=>old.rawForm[field]===String(ref.fieldId));
        if(fields.length&&!fields.every(field=>value.inputRefs.some(next=>next.kind==='parameter-field'&&!next.lost&&next.parameterId!==ref.parameterId&&value.rawForm[field]===`${next.parameterId}:${next.fieldId}`)))
          throw new Error("曾缺失來源只准逐欄改指另一個物件，不得純移除。");
        if(card&&!(value.kind==='source'&&value.rawForm.igCard&&value.rawForm.igCard!==old.rawForm.igCard&&
          value.rawForm.igCardU&&value.rawForm.igCardV&&value.rawForm.igCardU!==value.rawForm.igCardV&&
          ['igCardU','igCardV'].every(field=>value.inputRefs.some(next=>next.kind==='parameter-field'&&!next.lost&&
            String(next.parameterId)===value.rawForm.igCard&&String(next.fieldId)===value.rawForm[field]))))
          throw new Error("曾缺失整卡來源只准以另一張卡的完整雙欄映射替換，不得純移除。");
        if(fields.length||card)continue;
        const next=value.inputRefs.find(next=>!next.lost&&next.kind===ref.kind&&!replacements.has(P.Features.referenceKey(next))&&
          !old.inputRefs.some(existing=>P.Features.referenceKey(existing)===P.Features.referenceKey(next))&&
          (ref.kind!=='parameter-field'||next.parameterId!==ref.parameterId));
        if(!next)throw new Error("曾缺失來源只准改指另一個物件，不得純移除。");
        replacements.add(P.Features.referenceKey(next));
      }
      for(const ref of old?.inputRefs || [])if(ref.lost && ref.kind==='parameter-field' && value.inputRefs.some(next=>next.kind==='parameter-field' && next.parameterId===ref.parameterId && !next.lost &&
        !old.inputRefs.some(existing=>P.Features.referenceKey(existing)===P.Features.referenceKey(next) && !existing.lost)))
        throw new Error("曾缺失的參數卡不得以另一欄位重新取得。");
    }
    const drafts=collection.drafts.filter(d=>d.draftId!==draftId);if(value!==null)drafts.push(value);
    const orphans=collection.orphans.filter(id=>value!==null || id!==draftId);
    const storedGrid=value===null; // Removal retains only unchanged, already stored drafts.
    const valueNext=P.Features.gridDraftValue(drafts,orphans,storedGrid,readFeatureAttachment(P.Features.GRID_KIND)?.schema===P.Features.GRID_DRAFTS_SCHEMA);
    const projected=P.Features.gridLifecycleValue(valueNext);
    const projectedRecords=(context().featureAttachments||[]).filter(record=>record.kind!==P.Features.GRID_KIND);
    if(projected)projectedRecords.push(P.Features.record(P.Features.GRID_KIND,projected,storedGrid));
    if(storedGrid)P.assertManifestCapacity(manifestData({...context(),featureAttachments:projectedRecords}),"",true);
    else assertMetadataCapacity({featureAttachments:projectedRecords});
    setFeatureAttachment(P.Features.GRID_KIND,valueNext,expectedContextToken,{gridWrite:gridDraftWrite,storedGrid});
    return readGridDraft(draftId);
  }
  async function repinGridDraft(draftId,expectedBaseFingerprint,expectedContextToken) {
    assertEditable();const c=context(),frame=history.frame,rev=revision(c),draft=readGridDraft(draftId);
    if(!draft || readGridDrafts().orphans.includes(draftId) || !draft.baseRef)throw new Error("孤兒或新建草稿不能重新取得基底。");
    const check=()=>{assertEditable();if(context()!==c || history.frame!==frame || revision(c)!==rev ||
      getProjectState().contextToken!==expectedContextToken || !sameModelData(readGridDraft(draftId),draft))throw new Error("草稿重新取得已過期。");};
    check();const objects=await api("objects");check();if(!objects.ok)throw new Error("無法核對草稿基底。");
    const pin=async ref=>{
      let value;
      if(ref.kind==="grid-system"){const row=objects.gridSystems?.find(r=>r.id===ref.id);if(row)value=P.Features.gridSourceKey(row,draft.schema===P.Features.GRID_SCHEMA);}
      else if(ref.kind==="grid-binding"){const row=objects.gridBindings?.find(r=>r.id===ref.id);if(row)value=JSON.stringify([row.id,row.system,row.boundary,row.vertexKey,row.cell,row.anchor]);}
      else if(ref.kind==="parameter-field"){const row=objects.parameters?.find(r=>r.id===ref.parameterId),field=row?.card.fields.find(f=>f.id===ref.fieldId);if(field)value=[row.card.id,field];}
      else if(ref.kind==="boundary"){const row=await api("boundary "+ref.id);check();if(row.ok && row.loops?.length)return {...ref,fingerprint:row.geometryFingerprint,
        vertexKeysFingerprint:await P.sha(new TextEncoder().encode(JSON.stringify(row.loops.map((loop,li)=>(loop.vertices || loop.verts.map((uv,index)=>({index,key:null}))).map(v=>[li,v.index,v.key])))))};}
      if(value===undefined)throw new Error("來源已刪除，不能重新取得同一編號。");
      return {...ref,fingerprint:await P.sha(new TextEncoder().encode(JSON.stringify(value)))};
    };
    const next=structuredClone(draft);next.baseRef=await pin(draft.baseRef);check();
    if(next.baseRef.fingerprint!==expectedBaseFingerprint)throw new Error("基底已變更，請重新檢視兩方覆蓋預覽。");
    for(let i=0;i<next.inputRefs.length;i++)if(!next.inputRefs[i].lost){next.inputRefs[i]=await pin(next.inputRefs[i]);check();}
    const collection=readGridDrafts();setFeatureAttachment(P.Features.GRID_KIND,P.Features.gridDraftValue(collection.drafts.map(d=>d.draftId===draftId?next:d),collection.orphans,false,readFeatureAttachment(P.Features.GRID_KIND)?.schema===P.Features.GRID_DRAFTS_SCHEMA),expectedContextToken,{gridWrite:gridDraftWrite});
    return readGridDraft(draftId);
  }
  function featureProposal(kind,value,storedGrid = false) {
    const record = value === null ? null : P.Features.record(kind,value,storedGrid);
    const next = (context().featureAttachments || []).filter(record => record.kind !== kind);
    if (record) next.push(record);
    P.Features.sourceRooms({schema:P.Features.SCHEMA,records:next},context().sources);
    P.Features.evidenceLinks({schema:P.Features.SCHEMA,records:next},context().sources,context().id);
    if(storedGrid)P.assertManifestCapacity(manifestData({...context(),featureAttachments:next}),"",true);
    else assertMetadataCapacity({featureAttachments:next});
    return next;
  }
  async function validateRuleCaseClosure(envelope, assertCurrent=()=>{}) {
    for(const record of envelope?.records||[])if(record.kind===P.Features.CASE_KIND){
      P.Features.Cases.validate(record.value);await P.Features.Cases.verifyHashes(record.value);assertCurrent();
      const response=await fetch('/rule-cases/prepare',{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion},
        body:JSON.stringify(record.value),signal:AbortSignal.timeout(30000)});assertCurrent();checkApiSession(response);
      const result=await response.json();assertCurrent();
      if(!response.ok||result.ok!==true||result.trust!=='historical-unverified'||!sameModelData(result.data,record.value))throw new Error(result.error||'規則案例尚未通過完整來源與結果驗證。');
    }
  }
  async function prepareFeatureAttachment(kind,value,expectedContextToken,assertCurrent=()=>{}) {
    assertEditable();assertCurrent();
    const before=getModelOperationState(),original=getEvidenceState();
    if(original.blocked||expectedContextToken!==original.contextToken)throw new Error('功能附件操作已過期。');
    // One detached input owns admission, validation and the eventual commit.
    // Validate caller data before cloning; never retain its aliases across await.
    const admitted=value===null?null:structuredClone(P.Features.record(kind,value).value);
    const proposal=featureProposal(kind,admitted);
    const guard=()=>{assertCurrent();assertEditable();const next=getEvidenceState();
      if(getModelOperationState().frame!==before.frame||next.blocked||!sameModelData(original,next))throw new Error('功能附件驗證結果晚到，未寫入。');};
    await validateRuleCaseClosure({schema:P.Features.SCHEMA,records:proposal},guard);guard();
    const handle=Object.freeze({});preparedFeatures.set(handle,{kind,value:admitted,expectedContextToken,guard});return handle;
  }
  function commitPreparedFeatureAttachment(handle,assertCurrent=()=>{}) {
    const prepared=preparedFeatures.get(handle);if(!prepared)throw new Error('功能附件候選已取消或提交。');
    prepared.guard();assertCurrent();const previous=readFeatureAttachment(prepared.kind);
    // Recheck full root/leaf capacity synchronously immediately before history.
    featureProposal(prepared.kind,prepared.value);prepared.guard();assertCurrent();
    preparedFeatures.delete(handle);if(sameModelData(previous,prepared.value))return false;
    setFeatureAttachment(prepared.kind,prepared.value,prepared.expectedContextToken,{caseAdmission:caseCommitKey});return true;
  }
  function setFeatureAttachment(kind, value, expectedContextToken, options = {}) {
    P.Features.assertKind(kind);
    if(kind===P.Features.Reconstruction.KIND && options.reconstructionWrite!==reconstructionWrite)throw new Error("補資料必須透過原始值編輯與明確確認流程寫入。");
    if(kind===P.Features.CASE_KIND && options.caseAdmission!==caseCommitKey)throw new Error("規則案例必須先完成隔離資料驗證，再原子保留。");
    if(kind===P.Features.SpaceFinishProvenance.KIND)throw new Error("取值說明只隨一次取值的確認回執寫入，不能另行編輯。");
    const groupedRoom = (kind === P.Features.ROOM_KIND || kind === P.Features.ROOM_CANDIDATE_KIND) && options.recordHistory === false;
    if (groupedRoom) {
      assertRoomTransaction(options.roomLease);
      if (!roomTransaction.group || history.group !== roomTransaction.group || !history.group.dirty)
        throw new Error("房間來源必須與已確認的原生變更同一交易，未寫入。");
    } else {assertEditable(); if (options.recordHistory === false) throw new Error("此功能附件不能略過復原紀錄。");}
    if (typeof expectedContextToken !== "string" || expectedContextToken !== getProjectState().contextToken)
      throw new Error("專案已切換或缺少編輯上下文，未寫入功能附件。");
    if (busy || oc.busy || (!groupedRoom && history.group) || preparingSceneLoad || pendingLoad || nativePending)
      throw new Error("請先完成目前操作，再變更功能附件。");
    if(kind===P.Features.GRID_KIND && options.gridWrite!==gridDraftWrite){
      const current=readGridDrafts();
      if(current.drafts.length>1 || current.orphans.length || current.drafts.some(d=>d.inputRefs.some(r=>r.lost)) ||
          current.drafts.length===1 && value!==null && value.draftId!==current.drafts[0].draftId || value?.schema===P.Features.GRID_DRAFTS_SCHEMA)
        throw new Error("舊網格草稿介面不能取代集合或失效草稿。");
    }
    const proposal = featureProposal(kind,value,kind===P.Features.GRID_KIND&&options.gridWrite===gridDraftWrite&&options.storedGrid===true), previous = readFeatureAttachment(kind);
    if(kind===P.Features.Cutting.KIND)P.Features.Cutting.transition(previous,value);
    if (sameModelData(previous, value)) return previous;
    const next = structuredClone(proposal);
    if (!groupedRoom) history.push(history.snapshot(), "local", kind === P.Features.Reconstruction.KIND ? "編輯房間高度補資料" : kind === P.Features.Framing.KIND ? (value === null ? "刪除模板配方" : "保存模板配方") : kind === P.Features.Cutting.KIND ? "裁切設定" : kind === P.Features.CASE_KIND ? "保留規則案例" : kind === E.KIND ? "編輯參數證據" : kind === P.Features.ROOM_KIND ? "編輯房間來源" : kind === P.Features.ROOM_CANDIDATE_KIND ? (value === null ? "捨棄房間候選草稿" : "編輯房間候選草稿") : value === null ? "捨棄網格編輯草稿" : "編輯網格草稿");
    context().featureAttachments = next; dirty(); sync();
    if (kind === E.KIND) window.dispatchEvent(new CustomEvent("evidence-links-changed"));
    return readFeatureAttachment(kind);
  }
  function assertRoomTransaction(lease) {
    if (!roomTransaction || lease !== roomTransaction.lease || context() !== roomTransaction.context ||
        history.frame !== roomTransaction.frame || connection.session !== roomTransaction.session ||
        getProjectState().contextToken !== lease.contextToken) throw new Error("房間交易已過期，未變更目前專案。");
    assertConfirmationIdle(); assertEditorLease();
    if (contextConflict || busy || pendingLoad || preparingSceneLoad) throw new Error("專案狀態已變更，房間交易尚未完成。");
  }
  function beginRoomTransaction(contextToken) {
    assertModelReady();
    if (roomTransaction || busy || oc.busy || preparingSceneLoad || contextToken !== getProjectState().contextToken)
      throw new Error("房間預覽尚未就緒，未開始交易。");
    const lease = Object.freeze({contextToken});
    roomTransaction = {lease, context:context(), frame:history.frame, session:connection.session, group:null, entry:null};
    return lease;
  }
  function endRoomTransaction(lease) {
    assertRoomTransaction(lease);
    if (history.group) throw new Error("房間原生交易尚未完成，請先恢復結果。");
    roomTransaction = null; sync();
  }
  async function adoptRoomSource({plane, collectionId, boundaryId, page, roomId, name, associationPin, contextToken}) {
    assertModelReady();
    const c = context(), frame = history.frame, key = frame.ids.get(boundaryId), g = group(boundaryId), source = c.sources.get(plane.sourceId);
    if (busy || oc.busy || preparingSceneLoad || contextToken !== getProjectState().contextToken || !key || active(boundaryId) !== page || !source)
      throw new Error("來源選取已過期，未轉入共享房間。");
    const reviewKey = key + ":" + page.id, readReview = () => c.reconstructionReviews.has(reviewKey) ? c.reconstructionReviews.get(reviewKey) : null,
      originalReview = readReview();
    const stamp = getModelOperationState(), original = readFeatureAttachment(P.Features.ROOM_KIND),
      incarnation = frame.ids.get(boundaryId);
    if (!sameModelData(GeometrySourcePlane.fromPage(page, source.meta.type, plane.id), plane)) throw new Error("共享來源基準與明選原頁不一致。");
    const next = GeometrySourcePlane.upgradeDisplay(original || GeometrySourcePlane.empty());
    next.planes.push(structuredClone(plane)); next.collections.push({id:collectionId,planeId:plane.id,roomIds:[roomId]});
    next.rooms.push({id:roomId,name,boundaryRef:{kind:"boundary",id:boundaryId,associationPin},acceptedBasisRevision:plane.basisRevision,reviewState:"confirmed",
      display:{crop:structuredClone(page.crop),opacity:page.opacity,locked:page.locked}});
    if (page.records.length || originalReview !== null) {
      (next.legacyHistory ||= []).push({planeId:plane.id,boundaryId,pageId:page.id,records:page.records,reconstructionReview:originalReview});
    }
    // Validate the original JSON before taking detached snapshots; serialization
    // must not erase unsupported values or unknown historical record fields.
    const record = structuredClone(P.Features.record(P.Features.ROOM_KIND, next));
    const originalPage = P.reference(page), reviewSnapshot = structuredClone(originalReview);
    const records = c.featureAttachments.filter(record => record.kind !== P.Features.ROOM_KIND).concat(record);
    P.Features.sourceRooms({schema:P.Features.SCHEMA,records},c.sources);
    const native = await apiRequest("boundary " + boundaryId);
    if (!native.ok || await GeometryRoomCollection.boundaryPin(native) !== associationPin) throw new Error("原生邊界已變更，未轉入共享房間。");
    assertModelReady();
    if (record.value.legacyHistory) {
      // Revalidate caller-owned historical JSON after the native await: JSON
      // equality alone would treat a late NaN as an unchanged saved null.
      const current = structuredClone(record.value), entry = current.legacyHistory.at(-1);
      if (entry.planeId === plane.id && entry.pageId === page.id) {
        entry.records = page.records; entry.reconstructionReview = readReview();
        P.Features.record(P.Features.ROOM_KIND, current);
      }
    }
    if (context() !== c || history.frame !== frame || frame.ids.get(boundaryId) !== incarnation || active(boundaryId) !== page ||
        !sameModelData(getModelOperationState(), stamp) || !sameModelData(P.reference(page), originalPage) ||
        !sameModelData(readReview(), reviewSnapshot) ||
        !sameModelData(readFeatureAttachment(P.Features.ROOM_KIND), original)) throw new Error("來源轉入結果晚到，未改動目前專案。");
    const pages = g.pages.filter(candidate => candidate !== page), groups = new Map(c.groups);
    if (pages.length) groups.set(key, {...g,pages,activePageId:pages[0].id}); else groups.delete(key);
    const reviews = new Map(c.reconstructionReviews); reviews.delete(reviewKey);
    assertMetadataCapacity({groups,reconstructionReviews:reviews,featureAttachments:records});
    history.push(history.snapshot(), "local", "轉入共享房間來源");
    c.groups = groups; c.reconstructionReviews = reviews; c.featureAttachments = records; dirty(); sync();
  }
  const roomIntegration = Object.freeze({
    readSource:(id,token) => {if (token !== getProjectState().contextToken) throw new Error("來源讀取上下文已過期。"); return context().sources.get(id) || null;},
    readIncarnation:(id,token) => {if (token !== getProjectState().contextToken) throw new Error("房間身份上下文已過期。"); return history.frame.ids.get(id) || null;},
    beginTransaction:beginRoomTransaction, assertTransaction:assertRoomTransaction, endTransaction:endRoomTransaction,
    preflightAttachment:(value,lease) => {assertRoomTransaction(lease);featureProposal(P.Features.ROOM_KIND,value);},
    groupOpen:lease => {assertRoomTransaction(lease); return !!roomTransaction.group && history.group === roomTransaction.group;},
    labelTransaction:(lease,label) => {assertRoomTransaction(lease); if (history.group || !roomTransaction.entry || history.undo.at(-1) !== roomTransaction.entry || typeof label !== "string" || label.length > 500) throw new Error("房間歷史步驟已變更。"); roomTransaction.entry.action = label;},
    adoptLegacySource:adoptRoomSource
  });
  function setAssemblyDraft(record, token, recordHistory = true) {
    assertDraftContext(token); P.validateAssemblyDraft(record);
    const next=getAssemblyDrafts(), index=next.findIndex(item=>item.id===record.id);
    if(index<0 && next.length>=256)throw new Error("單一專案最多 256 份組構草稿。");
    if(index>=0 && sameModelData(next[index],record))return next[index];
    const saved=structuredClone(record);if(index<0)next.push(saved);else next[index]=saved;
    assertMetadataCapacity({assemblyDrafts:next});
    if(recordHistory)history.push(history.snapshot(),"local","編輯組構草稿");
    context().assemblyDrafts=next;dirty();sync();return structuredClone(saved);
  }
  function removeAssemblyDraft(id, token, recordHistory = true) {
    assertDraftContext(token);const next=getAssemblyDrafts(),removed=next.find(item=>item.id===id);
    if(!removed)return null;
    if(recordHistory)history.push(history.snapshot(),"local","刪除組構草稿");
    context().assemblyDrafts=next.filter(item=>item.id!==id);dirty();sync();return removed;
  }
  function getEngineeringDrafts() { return JSON.parse(JSON.stringify(context().engineeringDrafts || [])); }
  function assertDraftContext(expectedContextToken) {
    assertEditable();
    if (pendingLoad) throw new Error("請先確認專案載入結果再修改工程草稿。");
    if (expectedContextToken !== undefined && expectedContextToken !== getProjectState().contextToken)
      throw new Error("專案已切換，未將先前的工程草稿寫入目前專案。");
  }
  function setEngineeringDraft(record, expectedContextToken) {
    assertDraftContext(expectedContextToken); P.validateEngineeringDraft(record);
    const next=getEngineeringDrafts(),index=next.findIndex(item=>item.id===record.id);
    if(index<0 && next.length>=P.MAX_ENGINEERING_DRAFTS)throw new Error("單一專案最多可保存 256 份工程規格草稿。");
    if(index>=0 && sameModelData(next[index],record))return next[index];
    const saved=JSON.parse(JSON.stringify(record));if(index<0)next.push(saved);else next[index]=saved;
    assertMetadataCapacity({engineeringDrafts:next});
    context().engineeringDrafts=next;dirty();sync();return JSON.parse(JSON.stringify(saved));
  }
  function removeEngineeringDraft(id, expectedContextToken) {
    assertDraftContext(expectedContextToken);
    const next=getEngineeringDrafts(),removed=next.find(item=>item.id===id);if(!removed)return null;
    context().engineeringDrafts=next.filter(item=>item.id!==id);dirty();sync();return removed;
  }
  function getFaceProjections(bid) {
    return JSON.parse(JSON.stringify(context().faceProjections.get(history.frame.ids.get(bid)) || []));
  }
  function getFaceProjection(bid, placementId) {
    return getFaceProjections(bid).find(record => record.placement_id === placementId)?.projection || null;
  }
  function setFaceProjection(bid, placementId, projection) {
    assertReferenceEditable();
    assertModelReady();
    if (oc.busy) throw new Error("請先完成目前的操作再變更平面投影定義。");
    const key = history.frame.ids.get(bid);
    if (!key || !Number.isSafeInteger(placementId) || placementId < 0 || placementId > 4294967295) throw new Error("找不到要設定平面投影的面或放置。");
    if (projection !== null) {
      P.validateFaceProjection(projection);
      const surface = oc.surfs?.find(s => s.id === placementId && s.boundary === bid);
      if (!surface || surface.u?.[2] !== 0 || surface.v?.[2] !== 0) throw new Error("平面投影必須指定這個面的水平放置。");
    }
    const current = getFaceProjection(bid, placementId);
    if (sameModelData(current, projection)) return current;
    const next = new Map(context().faceProjections), records = getFaceProjections(bid).filter(record => record.placement_id !== placementId);
    if (projection !== null) records.push({placement_id:placementId,projection});
    records.sort((a,b) => a.placement_id-b.placement_id);
    if (records.length) next.set(key, records); else next.delete(key);
    assertMetadataCapacity({faceProjections:next});
    history.changeFaceProjections(next); context().faceProjectionsDirty = true; dirty(); sync();
    return getFaceProjection(bid, placementId);
  }
  function assertModelReady() {
    assertEditable();
    if (pendingLoad || history.group) throw new Error("請先完成目前的操作再變更空間模型。");
    if (typeof connection !== "undefined" && connection.phase !== "ready") throw new Error("場景連線尚未確認，請先重新連線。");
  }
  function modelReviewOptions(options) {
    if (!options || typeof options !== "object" || Array.isArray(options) ||
        Object.keys(options).some(key=>key!=="releaseReconstructionReview") ||
        Object.hasOwn(options,"releaseReconstructionReview") && typeof options.releaseReconstructionReview!=="boolean")
      throw new Error("模型核對解除選擇不合法。");
    return options.releaseReconstructionReview===true;
  }
  function modelFeatureProposal(models, releaseModelIds = []) {
    const R = P.Features.Reconstruction, previous = readFeatureAttachment(R.KIND);
    if (!previous) return context().featureAttachments || [];
    const value = R.reconcileModels(previous,context().models,models,{releaseModelIds});
    return (context().featureAttachments || []).map(record=>record.kind===R.KIND?P.Features.record(R.KIND,value):record);
  }
  function commitModelSet(models, featureAttachments) {
    assertModelReady();
    if (busy || oc.busy || nativePending) throw new Error("請先完成目前操作，再變更空間模型。");
    assertMetadataCapacity({models,featureAttachments});
    history.changeModels(models,featureAttachments);context().modelsDirty=true;dirty();sync();
  }
  function addSpaceModel(record, options = {}) {
    assertModelReady();modelReviewOptions(options);P.validateSpaceModel(record);
    if (context().models.length >= P.MAX_MODELS) throw new Error("單一專案最多可保存 64 個空間模型。");
    if (context().models.some(m=>m.id===record.id)) throw new Error("空間模型 ID 重複。");
    const next=[...context().models,record];commitModelSet(next,modelFeatureProposal(next));
    return getSpaceModels().at(-1);
  }
  function updateSpaceModel(id, record, options = {}) {
    assertModelReady();const release=modelReviewOptions(options);P.validateSpaceModel(record);
    const index=context().models.findIndex(m=>m.id===id);
    if (index<0 || record.id!==id) throw new Error("找不到要更新的空間模型。");
    const next=context().models.map((m,n)=>n===index?record:m);
    commitModelSet(next,modelFeatureProposal(next,release?[id]:[]));return getSpaceModels()[index];
  }
  function removeSpaceModel(id) {
    assertModelReady();
    const removed=getSpaceModels().find(m=>m.id===id);
    if (!removed) throw new Error("找不到要移除的空間模型。");
    const next=context().models.filter(m=>m.id!==id);commitModelSet(next,modelFeatureProposal(next));return removed;
  }
  function reconstructionScopeMode(plan, options) {
    const reject=()=>{throw new Error("R13_SCOPE_SELECTION: 請明選本次已定子集或明選範圍已核對；選擇須與當前資料逐項相符。");};
    if (!options || typeof options!=="object" || Array.isArray(options) ||
        Object.getOwnPropertyNames(options).length!==1 || Object.getOwnPropertySymbols(options).length) reject();
    const selected=Object.getOwnPropertyDescriptor(options,"scopeMode");
    if (!selected?.enumerable || !Object.hasOwn(selected,"value") ||
        !["defined-subset","selected-scope-reviewed"].includes(selected.value) || selected.value!==plan.completeness) reject();
    return selected.value;
  }
  async function prepareReconstructionModel(record, recordId, expectedOperationState, options) {
    assertModelReady();
    const state=getModelOperationState(),evidence=getEvidenceState();
    if (state.blocked || evidence.blocked || !sameModelData(state,expectedOperationState)) throw new Error("補資料模型候選的操作上下文已過期。");
    P.validateSpaceModel(record);
    if (context().models.length>=P.MAX_MODELS || context().models.some(m=>m.id===record.id)) throw new Error("空間模型已達容量或 ID 重複。");
    const R=P.Features.Reconstruction,original=readFeatureAttachment(R.KIND),beforeModels=getSpaceModels();
    if (!original) throw new Error("找不到明選的房間高度補資料。");
    R.validate(original);
    const scopeMode=reconstructionScopeMode(R.plan(original,recordId),options);
    const beforeFeatures=structuredClone(context().featureAttachments || []);
    const model=structuredClone(record),value=structuredClone(original),models=[...beforeModels,model];
    const guard=()=>{
      assertModelReady();
      if (!sameModelData(getModelOperationState(),state) || !sameModelData(getEvidenceState(),evidence) ||
          !sameModelData(getSpaceModels(),beforeModels) || !sameModelData(readFeatureAttachment(R.KIND),original) ||
          !sameModelData(context().featureAttachments || [],beforeFeatures))
        throw new Error("補資料模型候選已過期，未寫入模型或核對紀錄。");
    };
    await P.validateSpaceModelHashes(model);guard();
    await verifyStoredModel(model);guard();
    value.reviews.push(await R.makeReview(value,recordId,model));guard();
    const checked=await R.verifyReviews(value,models);guard();
    const featureAttachments=structuredClone(featureProposal(R.KIND,checked));
    assertMetadataCapacity({models,featureAttachments});guard();
    const handle=Object.freeze({});preparedReconstructionModels.set(handle,{guard,models,beforeFeatures,featureAttachments,id:model.id,recordId,scopeMode});return handle;
  }
  function commitReconstructionModel(handle) {
    const prepared=preparedReconstructionModels.get(handle);
    if (!prepared) throw new Error("補資料模型候選不存在、已取消或已提交。");
    preparedReconstructionModels.delete(handle);
    prepared.guard();
    const R=P.Features.Reconstruction,current=readFeatureAttachment(R.KIND);
    reconstructionScopeMode(R.plan(current,prepared.recordId),{scopeMode:prepared.scopeMode});
    const review=prepared.featureAttachments.find(record=>record.kind===R.KIND)?.value.reviews.find(item=>item.modelId===prepared.id);
    if (!sameModelData(context().featureAttachments || [],prepared.beforeFeatures) || !review ||
        review.completeness!==prepared.scopeMode || review.scope.length!==1 || review.scope[0].recordId!==prepared.recordId)
      throw new Error("R13_SCOPE_SELECTION: 模型核對候選與明選範圍或附件前像不符，未提交。");
    P.Features.validate({schema:P.Features.SCHEMA,records:prepared.featureAttachments},true);
    assertMetadataCapacity({models:prepared.models,featureAttachments:prepared.featureAttachments});prepared.guard();
    commitModelSet(prepared.models,prepared.featureAttachments);
    return getSpaceModels().find(model=>model.id===prepared.id);
  }
  function tryLocalHistory(cmd) {
    if (pendingLoad) return null;
    if(/^line\s+(undo|redo)\b/.test(cmd))assertEditable();
    const previousContext=context(),previousContextToken=getProjectState().contextToken;
    const result = history.tryLocal(cmd);
    if (result?.ok) {
      // A live editor may follow a local draft undo in the same project. This
      // explicit notification never renews a former editor after a project switch.
      if(context()===previousContext)window.dispatchEvent(new CustomEvent("project-local-history",{
        detail:{previousContextToken,contextToken:getProjectState().contextToken}}));
      context().modelsDirty = true; context().faceProjectionsDirty = true; dirty(); sync();
    }
    return result;
  }
  async function library() {
    if (!pdfLib) pdfLib = import("/vendor/pdfjs-dist/build/pdf.mjs").then(lib => {
      lib.GlobalWorkerOptions.workerSrc = "/vendor/pdfjs-dist/build/pdf.worker.mjs"; return lib;
    });
    return pdfLib;
  }
  async function sourceFromFile(file) {
    if (file.size > P.MAX_SOURCE || file.size < 1) throw new Error("來源檔案須介於 1 byte 與 128 MB。");
    const bytes = new Uint8Array(await file.arrayBuffer());
    let type = file.type;
    if (new TextDecoder().decode(bytes.subarray(0,5)) === "%PDF-") type = "application/pdf";
    if (!P.TYPES.has(type)) throw new Error("請選擇 PDF、PNG、JPEG、WebP 或 GIF。");
    const hash = await P.sha(bytes);
    return { meta: { id: hash, hash, name: file.name || "參考圖片", type, size: bytes.length, path: "sources/" + hash }, bytes };
  }
  const pdfLoads = new WeakMap(), pdfTaskCleanup = new WeakMap(), detachedPDFContexts = new WeakSet();
  function destroyPDFTask(task) {
    if (!task) return Promise.resolve();
    if (!pdfTaskCleanup.has(task)) pdfTaskCleanup.set(task,Promise.resolve().then(()=>task.destroy()).catch(()=>{}));
    return pdfTaskCleanup.get(task);
  }
  async function documentFor(s, assertCurrent = () => {}) {
    if (s.meta.type !== "application/pdf") return null;
    if (s.cleanup) {await s.cleanup; assertCurrent();}
    assertCurrent();
    if (s.doc) return s.doc;
    const reader = {assertCurrent};
    let load = pdfLoads.get(s);
    if (!load) {
      load = {readers:new Set([reader]),task:null,cancelled:false};pdfLoads.set(s,load);
      const assertOwned = () => {
        if (!load.cancelled) for (const reader of load.readers) {
          try {reader.assertCurrent();return;} catch (_) {}
        }
        throw new Error("PDF 讀取已取消。");
      };
      load.promise = (async()=>{
        try {
          const lib = await library();assertOwned();
          const task = load.task = lib.getDocument({ data:s.bytes.slice(),isEvalSupported:false,
            cMapUrl:"/vendor/pdfjs-dist/cmaps/",cMapPacked:true,
            standardFontDataUrl:"/vendor/pdfjs-dist/standard_fonts/",wasmUrl:"/vendor/pdfjs-dist/wasm/" });
          s.loadingTask=task;s.documentTask=task;
          task.onPassword=()=>{destroyPDFTask(task);};
          const doc=await task.promise;assertOwned();s.doc=doc;return doc;
        } catch (error) {
          if(pdfLoads.get(s)===load)pdfLoads.delete(s);
          if(s.documentTask===load.task)s.documentTask=null;
          if(s.doc?.loadingTask===load.task)s.doc=null;
          await destroyPDFTask(load.task);
          throw new Error("無法讀取 PDF；請確認檔案完整且未加密。");
        } finally {if(s.loadingTask===load.task)s.loadingTask=null;}
      })();
    } else load.readers.add(reader);
    try {
      const doc=await load.promise;assertCurrent();return doc;
    } catch (error) {assertCurrent();throw error;}
    finally {load.readers.delete(reader);}
  }
  async function releasePDFSource(source) {
    const load=pdfLoads.get(source);if(load){load.cancelled=true;pdfLoads.delete(source);}
    const task=load?.task || source.loadingTask || source.documentTask || source.doc?.loadingTask;
    source.doc=null;source.loadingTask=null;source.documentTask=null;
    await destroyPDFTask(task);
  }
  async function releaseDetachedPDFContext(c) {
    if (!c || !detachedPDFContexts.has(c) || pendingLoad?.context===c) return;
    detachedPDFContexts.delete(c);
    await Promise.all([...c.sources.values()].map(releasePDFSource));
  }
  // Runtime-only immutable source features: never added to history or saved
  // project metadata. A late extraction only fills its source/page cache.
  const tracingCache = new WeakMap();
  function tracingFeatures(bid) {
    const p=active(bid),s=p&&context().sources.get(p.sourceId);
    if(!s || s.meta.type!=="application/pdf")return {status:"manual"};
    let pages=tracingCache.get(s);if(!pages){pages=new Map();tracingCache.set(s,pages);}
    if(!pages.has(p.page)) {
      const job={status:"loading"};pages.set(p.page,job);
      (async()=>{
        try {
          const lib=await library(),doc=await documentFor(s),page=await doc.getPage(p.page);
          const list=await page.getOperatorList();
          job.features=RoomOutline.pdfSnapFeatures(list,lib.OPS,page.getViewport({scale:1}));
          job.status=job.features.segments.length?"ready":"manual";
        } catch(_) {job.status="unavailable";}
      })();
    }
    return pages.get(p.page);
  }
  function imageFor(s) {
    if (!s.image) s.image = new Promise((resolve, reject) => {
      const url = URL.createObjectURL(new Blob([s.bytes], { type: s.meta.type })), img = new Image();
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); s.image = null; reject(new Error("無法讀取圖片。")); };
      img.src = url;
    });
    return s.image;
  }
  async function renderPage(s, page, scale = 4, assertCurrent = () => {}) {
    const canvas = document.createElement("canvas");
    let width, height;
    if (s.meta.type === "application/pdf") {
      const doc = await documentFor(s, assertCurrent); assertCurrent();
      if (page < 1 || page > doc.numPages) throw new Error("PDF 頁码不存在。");
      const p = await doc.getPage(page), base = p.getViewport({ scale: 1 });
      assertCurrent();
      width = base.width; height = base.height;
      const k = Math.min(scale, 5000 / Math.max(width, height), Math.sqrt(16000000 / (width * height)));
      const viewport = p.getViewport({ scale: k });
      canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height);
      await p.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;
      assertCurrent();
    } else {
      const img = await imageFor(s); width = img.naturalWidth; height = img.naturalHeight;
      const k = Math.min(1, 5000 / Math.max(width, height));
      canvas.width = Math.ceil(width * k); canvas.height = Math.ceil(height * k);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    }
    return { canvas, width, height, src: canvas.toDataURL("image/png") };
  }
  async function preparePage(p, s) {
    const r = await renderPage(s, p.page);
    if (Math.abs(p.imgW - r.width) > 0.01 || Math.abs(p.imgH - r.height) > 0.01) throw new Error("圖頁尺寸與來源不一致。");
    p.src = r.src; return p;
  }
  // Locate a recorded reference independently of the current face/page. An
  // unlinked source remains usable through the same original PDF reader.
  function evidenceReference(d) {
    for (const [bid, key] of history.frame.ids) {
      const g = context().groups.get(key), page = g?.pages.find(p => p.id === d.referencePageId);
      if (page) return {bid, group:g, page, source:context().sources.get(page.sourceId)};
    }
    const rooms = P.Features.sourceRooms({schema:P.Features.SCHEMA,records:context().featureAttachments});
    for (const room of rooms?.rooms || []) {
      const page = active(room.boundaryRef.id);
      if (page?.id === d.referencePageId) return {bid:room.boundaryRef.id,page,source:context().sources.get(page.sourceId)};
    }
    const source = context().sources.get(d.sourceHash);
    return {bid:null, source, page:source ? {id:d.referencePageId,sourceId:d.sourceHash,page:d.page,imgW:d.pageWidth,imgH:d.pageHeight,rot:d.rotationBasis,crop:[...d.cropBasis]} : null};
  }
  function readEvidenceDocument(d) {
    const r = evidenceReference(d);
    return r.page && r.source && r.source.bytes instanceof Uint8Array && r.source.bytes.length === r.source.meta.size
      ? E.documentFromReference(r.page, r.source) : null;
  }
  function getEvidenceNavigationStamp() {
    return {focus:oc.focus ? {...oc.focus} : null,edit:oc.edit ? {...oc.edit} : null,
      selected:oc.sel ? {...oc.sel} : null,panX:fe.panX ?? null,panY:fe.panY ?? null,zoom:fe.zoom ?? null,
      objectPanX:oc.panX ?? null,objectPanY:oc.panY ?? null,objectZoom:oc.zoom ?? null,
      modal:modal ? {sequence,page:modal.page,source:modal.source.meta.id} : null};
  }
  function getReferenceNavigationStamp(d) {
    const r = evidenceReference(d), s = r.source;
    if (!s || !r.page) throw new Error("證據原 PDF 缺失。");
    return {...getEvidenceState(),...getEvidenceNavigationStamp(),sourceId:s.meta.id,sourceHash:s.meta.hash,sourceType:s.meta.type,sourceSize:s.meta.size,
      document:E.documentFromReference(r.page,s),basis:r.bid === null ? null : P.reviewBasis(r.page),
      activeReference:r.group?.activePageId ?? null,selection:r.group?.selection ?? null};
  }
  async function prepareReferencePage(document, region, {assertCurrent}) {
    assertCurrent();
    const expected = JSON.stringify(getReferenceNavigationStamp(document)), r = evidenceReference(document);
    const source = {meta:structuredClone(r.source.meta),bytes:r.source.bytes.slice()};
    const hash = await P.sha(source.bytes); assertCurrent();
    if (hash !== document.sourceHash || source.meta.hash !== hash || source.meta.id !== hash || source.meta.type !== "application/pdf") throw new Error("證據原 PDF 已換版。");
    let pageRender, pageCount;
    try {
      pageRender = await renderPage(source, document.page, 4, assertCurrent); assertCurrent();
      pageCount = source.doc.numPages;
    } finally {
      await releasePDFSource(source);
    }
    assertCurrent();
    if (pageRender.width !== document.pageWidth || pageRender.height !== document.pageHeight) throw new Error("證據頁碼或尺寸不符。");
    const prepared = Object.freeze({document:structuredClone(document),sourceMeta:structuredClone(source.meta),verifiedBytes:source.bytes.slice(),pageCount,pageRender:Object.freeze({...pageRender})});
    preparedReferences.set(prepared, {expected,source,region:[...region],document:JSON.stringify(document)});
    return prepared;
  }
  function commitPreparedReferencePage(prepared, descriptor, region) {
    const lease = preparedReferences.get(prepared);
    if (!lease || lease.document !== JSON.stringify(descriptor) || JSON.stringify(region) !== JSON.stringify(lease.region) ||
        lease.expected !== JSON.stringify(getReferenceNavigationStamp(descriptor)) ||
        prepared.sourceMeta.id !== descriptor.sourceHash || prepared.sourceMeta.hash !== descriptor.sourceHash ||
        prepared.pageRender.width !== descriptor.pageWidth || prepared.pageRender.height !== descriptor.pageHeight ||
        !(prepared.verifiedBytes instanceof Uint8Array) || prepared.verifiedBytes.length !== lease.source.bytes.length ||
        prepared.verifiedBytes.some((b,i) => b !== lease.source.bytes[i])) throw new Error("定位候選或上下文已過期，未變更畫面。");
    assertEditable(); assertRoomDraftIdle();
    if (getEvidenceState().blocked || fe.draft?.pts?.length || fe.ulCalib || window.ParameterUI?.pending) throw new Error("請先完成或取消目前草稿，再定位證據。");
    const r = evidenceReference(descriptor), p = r.page;
    if (!(r.source.bytes instanceof Uint8Array) || r.source.bytes.length !== lease.source.bytes.length ||
        r.source.bytes.some((b,i)=>b!==lease.source.bytes[i])) throw new Error("證據原 PDF bytes 已變更，未定位。");
    const [rx,ry,rw,rh]=region,crop=p.crop;
    const visible=rx>=crop[0]&&ry>=crop[1]&&rx+rw<=crop[0]+crop[2]&&ry+rh<=crop[1]+crop[3];
    if (!oc.edit?.readonly && r.bid !== null && oc.edit?.bid === r.bid && oc.focus?.t === "face" && visible) {
      if (r.group) {
        const groups = new Map(context().groups);groups.set(history.frame.ids.get(r.bid),{...r.group,activePageId:p.id});
        assertMetadataCapacity({groups});
      }
      preparedReferences.delete(prepared);
      p.src = prepared.pageRender.src;
      if (r.group) {cancelSelection(context(),r.group);r.group.activePageId=p.id;dirty();}
      fe.ulCalib=null;fe.ulDrag=null;sync();
      window.EvidenceLinksApp?.showRegion(descriptor,region);
      const [x,y,w,h]=region,pts=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(v=>feUlImgToMm(p,...v));
      feFit([Math.min(...pts.map(v=>v[0])),Math.min(...pts.map(v=>v[1])),Math.max(...pts.map(v=>v[0])),Math.max(...pts.map(v=>v[1]))]);
      drawFaceEditor();renderFaceInspector();
    } else {
      // Existing PDF preview, now in read-only evidence mode. No native face,
      // source linkage or saved calibration is invented for unlinked evidence.
      preparedReferences.delete(prepared);
      modal={context:context(),source:lease.source,bid:null,page:descriptor.page,width:descriptor.pageWidth,height:descriptor.pageHeight,
        crop:[...region],zoom:"page",ready:true,evidence:true,render:prepared.pageRender};sequence++;
      const host=document.getElementById("refPagePreview");
      host.innerHTML='<img alt="證據原 PDF 頁"><div id="refCropOverlay"></div>';
      host.querySelector("img").src=prepared.pageRender.src;
      document.getElementById("refThumbnails").replaceChildren();
      document.getElementById("refPageNumber").value=descriptor.page;
      document.getElementById("refSourceName").textContent=lease.source.meta.name;
      document.getElementById("refZoom").value="page";
      document.getElementById("refPageCount").textContent="／"+prepared.pageCount;
      document.getElementById("refPreviewMessage").textContent="證據原頁範圍 · 唯讀核對";
      document.getElementById("refApply").disabled=true;
      document.getElementById("refApply").hidden=true;
      document.getElementById("refTarget").disabled=true;
      for (const id of ["refPageNumber","refPrev","refNext","refResetCrop"]) document.getElementById(id).disabled=true;
      document.getElementById("referenceDialog").showModal();layoutPreview();drawCrop();
    }
    return {ok:true};
  }
  function addPage(bid, p) {
    assertReferenceEditable(); assertLegacyTarget(bid); assertRoomDraftIdle();
    assertPageCapacity(bid,p,{append:true});
    const g = group(bid, true); cancelSelection(context(), g); g.pages.push(p); g.activePageId = p.id;
    dirty(); sync(); return p;
  }
  function adoptLegacy(bid, ul) {
    assertReferenceEditable(); assertLegacyTarget(bid); assertRoomDraftIdle();
    const c = context(), frame = history.frame,
      page = {...ul,id:uuid(),sourceId:"pending",page:1,crop:[0,0,ul.imgW,ul.imgH],calibration:null,reviewRequired:false,records:[]};
    // Budget the future hash/asset entry before the synchronous legacy display
    // changes. This placeholder is never published or used as source evidence.
    let budgetId = "0".repeat(64);for (let index = 1;c.sources.has(budgetId);index++) budgetId = index.toString(16).padStart(64,"0");
    const proposedSources = new Map(c.sources);proposedSources.set(budgetId,{meta:{id:budgetId,hash:budgetId,name:"參考圖片",type:"application/pdf",size:P.MAX_SOURCE,path:"sources/"+budgetId}});
    assertPageCapacity(bid,{...page,sourceId:budgetId},{replace:true,sources:proposedSources});
    const p = Object.assign(ul,page);
    const g = group(bid, true); cancelSelection(c, g); g.pages = [p]; g.activePageId = p.id; dirty();
    const pending = (async () => {
      const blob = await fetch(p.src).then(r => r.blob());
      const s = await sourceFromFile(new File([blob], "參考圖片", { type: blob.type }));
      assertReferenceEditable();assertContext(c);
      if (history.frame !== frame || group(bid) !== g || active(bid) !== p) throw new Error("底圖來源結果晚到，未改動目前圖頁。");
      const sources = new Map(c.sources);sources.set(s.meta.id,s);
      assertPageCapacity(bid,{...p,sourceId:s.meta.id},{sources});
      c.sources.set(s.meta.id, s); p.sourceId = s.meta.id;
    })();
    c.pending.add(pending); pending.then(() => c.pending.delete(pending), () => {});
  }
  function calibrated(bid, points, distMm, inputValue = distMm, inputUnit = "mm") {
    assertReferenceEditable();
    const p = active(bid); if (!p) return;
    if (sharedRoom(bid)) return RoomCollectionWorkspace.changeBasis(bid, {mmPerPx:p.mmPerPx},
      {points:points.map(v => [...v]),distanceMm:distMm,inputValue,inputUnit});
    const calibration = {points:points.map(v=>[...v]),distanceMm:distMm,inputValue,inputUnit};
    assertPageCapacity(bid,{...p,calibration,reviewRequired:true});
    p.calibration = calibration;
    p.reviewRequired = true; dirty();
  }
  function changed(bid, recheck = false) {
    assertReferenceEditable(); const p = active(bid);
    if (sharedRoom(bid)) return RoomCollectionWorkspace.changeView(bid, {crop:p.crop,opacity:p.opacity,locked:p.locked,x:p.x,y:p.y,rot:p.rot,mmPerPx:p.mmPerPx});
    if (p) assertPageCapacity(bid,{...p,reviewRequired:recheck ? true : p.reviewRequired});
    if (p && recheck) p.reviewRequired = true; dirty();
  }
  function remove(bid) {
    assertReferenceEditable(); assertLegacyTarget(bid); assertRoomDraftIdle();
    const g = group(bid); if (!g) return;
    cancelSelection(context(), g);
    g.pages = g.pages.filter(p => p.id !== g.activePageId); g.activePageId = g.pages[0]?.id || "";
    dirty(); sync();
    const next = active(bid), c = context();
    if (next && !next.src) preparePage(next, c.sources.get(next.sourceId)).then(() => {
      if (context() === c && active(bid) === next) { sync(); if (oc.edit?.bid === bid) redraw(); }
    }).catch(e => toast(e.message));
  }
  function redraw() { sync(); if (oc.edit) { drawFaceEditor(); renderFaceInspector(); } }
  function fitReference() {
    const p = oc.edit && active(oc.edit.bid); if (!p) return;
    const [x,y,w,h] = p.crop;
    const pts = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]].map(v => feUlImgToMm(p,...v));
    feFit([Math.min(...pts.map(v=>v[0])), Math.min(...pts.map(v=>v[1])), Math.max(...pts.map(v=>v[0])), Math.max(...pts.map(v=>v[1]))]);
    drawFaceEditor();
  }
  async function validateEvidenceClosure(c, attachments, assertCurrent) {
    const evidence = attachments && P.Features.evidenceLinks(attachments,c.sources,c.id);
    if (!evidence) return;
    const detached = new Set();
    try { await E.validateSourceClosure(evidence, {
      readSource:hash=>c.sources.get(hash),
      hashBytes:async bytes=>{const hash=await P.sha(bytes);assertCurrent();return hash;},
      readPage:async (source,number)=>{
        detached.add(source);
        const pdf=await documentFor(source,assertCurrent);assertCurrent();
        if(number>pdf.numPages)throw new Error("證據 PDF 頁碼不存在。");
        const page=await pdf.getPage(number);assertCurrent();
        const size=page.getViewport({scale:1});return {width:size.width,height:size.height};
      }
    });assertCurrent();
    } finally {await Promise.all([...detached].map(releasePDFSource));}
    assertCurrent();
  }
  async function selectPage(bid, pageId) {
    assertReferenceEditable(); assertLegacyTarget(bid); assertRoomDraftIdle();
    const g = group(bid), p = g?.pages.find(p => p.id === pageId); if (!p) return;
    const c = context(), proposedGroups = new Map(c.groups);
    proposedGroups.set(history.frame.ids.get(bid),{...g,activePageId:p.id});
    assertMetadataCapacity({groups:proposedGroups});
    cancelSelection(c, g); const request = g.selection;
    if (!selections.has(c)) selections.set(c, new Map());
    let resolve; const promise = new Promise(done => { resolve = done; });
    const job = { bid, request, promise, resolve }; selections.get(c).set(g, job);
    revisions.set(c, revision(c) + 1);
    let error = null;
    try {
      if (!p.src) await preparePage(p, c.sources.get(p.sourceId));
      if (context() !== c || group(bid) !== g || g.selection !== request) return;
      assertReferenceEditable(); assertLegacyTarget(bid); assertRoomDraftIdle();
      const groups = new Map(c.groups);groups.set(history.frame.ids.get(bid),{...g,activePageId:p.id});
      assertMetadataCapacity({groups});
      g.activePageId = p.id; fe.ulCalib = null; fe.ulDrag = null; dirty(); redraw(); fitReference();
    } catch (e) { error = e; throw e; }
    finally {
      if (selections.get(c).get(g) === job) selections.get(c).delete(g);
      resolve(error ? {selectionError:error} : null);
    }
  }
  function paneHTML(bid) {
    if (sharedRoom(bid)) return window.RoomCollectionWorkspace?.paneHTML(bid) || "";
    const g = group(bid), p = active(bid);
    let html = `<details id="refSourceDetails" class="ref-section"${p ? "" : " open"}><summary>參考頁與來源</summary><div class="ref-actions"><button id="refImport" class="btn" type="button">匯入 PDF／圖片</button>`;
    if (p) html += `<button id="refMorePages" class="btn" type="button">從此來源選其他頁</button>`;
    html += `</div>`;
    if (!p) return html + `<p class="fi-note">參考資料會隨 .gcanvas 專案保存。純 .scene 只保存幾何。</p></details>`;
    html += `<label class="ib-row">參考頁<select id="refActivePage">${g.pages.map(v => `<option value="${v.id}"${v.id===p.id?" selected":""}>${escape(context().sources.get(v.sourceId)?.meta.name || "圖片")} · 第 ${v.page} 頁</option>`).join("")}</select></label>`;
    html += `</details><details class="ref-records ref-section" id="refRecordDetails"><summary>來源紀錄與待補資訊（${p.records.length}）</summary>`;
    for (const r of p.records) html += `<article class="ref-record"><strong>${escape(r.label || "未命名紀錄")}</strong><span>${r.value===null?"待補":escape(r.value)+" "+r.unit}</span><p>${escape(r.location)}${r.datum?" · 基準："+escape(r.datum):""}</p><small>第 ${p.page} 頁</small><button type="button" class="text-button" data-ref-remove-record="${r.id}" aria-label="移除 ${escape(r.label)} 紀錄">移除</button></article>`;
    html += `<label class="ib-row">項目<input id="refRecordLabel" maxlength="300" placeholder="例如：天花完成高度"></label><label class="ib-row">位置說明<input id="refRecordLocation" maxlength="1000" placeholder="例如：A202 主區域"></label><div class="place-form"><label>數值（留空表示待補）<input id="refRecordValue" type="number" step="any"></label><label>單位<select id="refRecordUnit"><option>mm</option><option>cm</option></select></label></div><label class="ib-row">基準<input id="refRecordDatum" maxlength="300" placeholder="例如：完成地坪 FFL"></label><button id="refRecordAdd" type="button" class="btn">新增來源紀錄</button><p class="fi-note">紀錄不會自動建立構件。天花完成高度與 RC 樑底高度請分開記錄。</p></details>`;
    return html.replace('</p></details>', '</p><div data-evidence-host></div></details>');
  }
  function reviewKey(bid, page=active(bid)) { return history.frame.ids.get(bid)+":"+page?.id; }
  function reconstructionState(bid) {
    const room = sharedRoom(bid); if (room) return room.reviewState === "confirmed" ? "confirmed" : "recheck";
    const p=active(bid);if (!p) return "unreviewed";
    if (window.RoomOutlineWorkspace?.pending?.(bid)) return "candidate";
    const r=context().reconstructionReviews.get(reviewKey(bid,p));
    if (!r) return "unreviewed";
    return r.basis===P.reviewBasis(p) && r.geometry===P.outlineFingerprint(oc.bmap[bid]) ? "confirmed" : "recheck";
  }
  function markReconstructionReviewed(bid, {method="manual", warnings=[], local=true, expectedBasis=null}={}) {
    assertReferenceEditable(); assertLegacyTarget(bid); const p=active(bid);
    if (!p?.calibration || !oc.bmap[bid]?.[0]?.verts?.length) throw new Error("請先校準來源並完成合法輪廓，再核對。");
    if (expectedBasis && expectedBasis!==P.reviewBasis(p)) throw new Error("來源對位已變更，請重新核對；正式面尺寸保持原值。");
    const receipt = {basis:P.reviewBasis(p),geometry:P.outlineFingerprint(oc.bmap[bid]),method,warnings:[...warnings],confirmedAt:new Date().toISOString()},
      reviews = new Map(context().reconstructionReviews);reviews.set(reviewKey(bid,p),receipt);
    assertPageCapacity(bid,{...p,reviewRequired:false},{reconstructionReviews:reviews});
    if (local) {if (history.group) throw new Error("請先完成目前交易。");history.push(history.snapshot(),"local","核對來源輪廓");}
    context().reconstructionReviews = reviews;
    p.reviewRequired=false;dirty();schedulePresentation();
  }
  function reconstructionStatusHTML(bid) {
    const p = active(bid); if (!p) return "";
    const state=reconstructionState(bid),label={unreviewed:"尚未依此來源核對輪廓（原有矩形不代表重建完成）",candidate:"輪廓候選 · 尚未確認",confirmed:"已依此來源核對輪廓",recheck:"來源或輪廓已變更 · 需要重新核對"}[state];
    return `<div class="reference-review" data-reconstruction-state="${state}" role="status"><p>${label}</p>${p.calibration && state!=="confirmed" && state!=="candidate" ? '<button id="refConfirmChecked" type="button" class="btn">已逐邊核對室內淨輪廓與尺寸</button>' : ""}</div>`;
  }
  function statusHTML(bid, includeOutline=true) {
    const p=active(bid);if(!p)return "";
    return `<p id="refCalibrationStatus" class="ref-status${p.calibration ? "" : " neutral"}">${p.calibration ? `已校準 · ${p.calibration.inputValue} ${p.calibration.inputUnit}` : "未校準 · 請使用圖上已知尺寸"}</p>`+(includeOutline?reconstructionStatusHTML(bid):"");
  }
  function bindPane(pane, bid) {
    pane.querySelector("#refImport")?.addEventListener("click", safe(() => chooseFile(bid)));
    pane.querySelector("#refMorePages")?.addEventListener("click", safe(() => openSource(context().sources.get(active(bid).sourceId), bid)));
    pane.querySelector("#refActivePage")?.addEventListener("change", safe(e => selectPage(bid,e.target.value)));
    pane.querySelector("#refConfirmChecked")?.addEventListener("click", safe(() => { markReconstructionReviewed(bid); redraw(); }));
    pane.querySelector("#refFit")?.addEventListener("click", fitReference);
    pane.querySelector("#refRecordAdd")?.addEventListener("click", safe(() => {
      assertReferenceEditable();
      const raw = pane.querySelector("#refRecordValue").value, value = raw.trim()==="" ? null : Number(raw);
      const label = pane.querySelector("#refRecordLabel").value.trim();
      if (!label || (value !== null && (!Number.isFinite(value) || Math.abs(value)>1e8))) { toast("請填項目名稱及有效數值；未知值可留空。"); return; }
      const p = active(bid), records = [...p.records,{ id: uuid(), label, value, unit: pane.querySelector("#refRecordUnit").value,
        location: pane.querySelector("#refRecordLocation").value, datum: pane.querySelector("#refRecordDatum").value }];
      assertPageCapacity(bid,{...p,records});p.records = records;
      dirty(); redraw(); document.getElementById("refRecordDetails").open = true;
    }));
    for (const b of pane.querySelectorAll("[data-ref-remove-record]")) b.addEventListener("click", safe(() => {
      assertReferenceEditable();
      const p = active(bid); p.records = p.records.filter(r => r.id !== b.dataset.refRemoveRecord); dirty(); redraw(); document.getElementById("refRecordDetails").open = true;
    }));
  }
  function chooseFile(bid = null) {
    assertReferenceEditable(); assertRoomDraftIdle(); if (bid !== null && sharedRoom(bid)) bid = null;
    const input = document.getElementById("referenceFile"); input.dataset.bid = bid ?? ""; input.value = ""; input.click();
  }
  async function openSource(source, bid = null) {
    assertReferenceEditable(); assertRoomDraftIdle(); if (bid !== null && sharedRoom(bid)) bid = null;
    if (busy || oc.busy) throw new Error("操作進行中，請稍候。");
    if (modal) closeSource();
    const dialog = document.getElementById("referenceDialog"), token = ++sequence;
    modal = { source, bid, context:context(), targets:new Map([...history.frame.ids].filter(([id]) => !sharedRoom(id))), page: 1, crop: null, width: 1, height: 1, token, zoom: "page", ready: false, drag: null };
    document.getElementById("refZoom").value = "page";
    document.getElementById("refSourceName").textContent = source.meta.name;
    document.getElementById("refPreviewMessage").textContent = "正在讀取來源…";
    document.getElementById("refApply").disabled = true;
    document.getElementById("refPageNumber").disabled = true;
    document.getElementById("refPrev").disabled = true;
    document.getElementById("refNext").disabled = true;
    document.getElementById("refPagePreview").replaceChildren();
    document.getElementById("refThumbnails").replaceChildren();
    const target = document.getElementById("refTarget");
    target.innerHTML = `<option value="new">建立描繪用面（預設矩形）</option>` + oc.faces.filter(f=>f.kind==="boundary" && modal.targets.has(f.id)).map(f=>`<option value="${f.id}">套用至面 ${f.id}</option>`).join("");
    target.value = bid != null && modal.targets.has(bid) ? String(bid) : "new";
    if (!dialog.open) dialog.showModal();
    const m=modal,assertCurrent=()=>{if(modal!==m || m.token!==token)throw new Error("PDF 讀取已取消。");assertContext(m.context);};
    try {
      const doc = await documentFor(source,assertCurrent);assertCurrent();
      modal.count = doc?.numPages || 1;
      document.getElementById("refPageNumber").disabled = false;
      document.getElementById("refPageNumber").max = modal.count;
      document.getElementById("refPageCount").textContent = `/ ${modal.count} 頁`;
      await previewPage(1);
    } catch (e) {
      if (modal?.token === token) document.getElementById("refPreviewMessage").textContent = e.message;
    }
  }
  async function previewPage(number) {
    if (busy || !modal || modal.evidence || !Number.isInteger(modal.count) || !Number.isInteger(number) || number < 1 || number > modal.count) return;
    if (modal.page === number && modal.ready) return;
    const m = modal, request = ++sequence; m.token = request; m.ready = false; m.page = number; m.crop = null;
    document.getElementById("refApply").disabled = true;
    document.getElementById("refPreviewMessage").textContent = "正在讀取第 " + number + " 頁…";
    document.getElementById("refPageNumber").value = number;
    document.getElementById("refPrev").disabled = number === 1;
    document.getElementById("refNext").disabled = number === m.count;
    try {
      assertContext(m.context);
      const r = await renderPage(m.source, number);
      if (modal !== m || m.token !== request) return;
      assertContext(m.context);
      Object.assign(m, { width: r.width, height: r.height, render: r, ready: true, crop: [0,0,r.width,r.height] });
      const host = document.getElementById("refPagePreview");
      host.innerHTML = `<img alt="第 ${number} 頁預覽"><div id="refCropOverlay"></div>`;
      host.querySelector("img").src = r.src; layoutPreview();
      document.getElementById("refPreviewMessage").textContent = "拖曳框選取景範圍；未框選時使用整頁。確認後再校準尺寸。";
      document.getElementById("refApply").disabled = getProjectInfo().editingBlocked; drawCrop();
      // Only five nearby thumbnails are rendered, never the entire document.
      const strip = document.getElementById("refThumbnails"); strip.replaceChildren();
      for (let p = Math.max(1,number-2); p <= Math.min(m.count,number+2); p++) {
        const b = document.createElement("button"); b.type="button"; b.className="ref-thumbnail"; b.setAttribute("aria-label",`第 ${p} 頁`);
        b.setAttribute("aria-current", String(p===number)); b.textContent=String(p); b.onclick=safe(()=>previewPage(p)); strip.append(b);
        const t = p === number ? r : await renderPage(m.source,p,0.15);
        if (modal !== m || m.token !== request) return;
        assertContext(m.context);
        const img = document.createElement("img"); img.alt=""; img.src=t.src; b.prepend(img);
      }
    } catch(e) { if (modal === m && m.token === request) document.getElementById("refPreviewMessage").textContent=e.message; }
  }
  function layoutPreview() {
    if (!modal?.ready) return;
    const host = document.getElementById("refPagePreview"), scroll = host.parentElement;
    const width = Math.max(1, scroll.clientWidth - 24), height = Math.max(1, scroll.clientHeight - 24);
    host.style.width = (modal.zoom === "page" ? Math.min(width, height * modal.width / modal.height) : width * modal.zoom) + "px";
  }
  function drawCrop() {
    if (!modal?.crop) return; const [x,y,w,h]=modal.crop, box=document.getElementById("refCropOverlay"); if (!box) return;
    Object.assign(box.style, { left:100*x/modal.width+"%",top:100*y/modal.height+"%",width:100*w/modal.width+"%",height:100*h/modal.height+"%" });
  }
  function cropPoint(e) {
    const b=document.getElementById("refPagePreview").getBoundingClientRect();
    return [Math.max(0,Math.min(modal.width,(e.clientX-b.left)/b.width*modal.width)),Math.max(0,Math.min(modal.height,(e.clientY-b.top)/b.height*modal.height))];
  }
  async function applySource() {
    assertReferenceEditable(); assertRoomDraftIdle();
    if (!modal?.ready || modal.evidence || busy) return;
    // Keep exactly the page and crop confirmed before asynchronous face creation.
    const m={...modal,crop:[...modal.crop]}, dialog=document.getElementById("referenceDialog");
    assertContext(m.context);
    busy=true; dialog.inert=true; document.getElementById("refApply").disabled=true;
    try {
      const id = uuid(), sources = new Map(m.context.sources);sources.set(m.source.meta.id,m.source);
      const pageFor = bb => ({id,sourceId:m.source.meta.id,page:m.page,imgW:m.width,imgH:m.height,crop:[...m.crop],
        mmPerPx:(bb[2]-bb[0])/m.crop[2],x:bb[0]-m.crop[0]*(bb[2]-bb[0])/m.crop[2],y:bb[1]-m.crop[1]*(bb[2]-bb[0])/m.crop[2],
        rot:0,opacity:0.5,locked:false,calibration:null,reviewRequired:false,records:[],src:m.render.src});
      let bid=document.getElementById("refTarget").value;
      if (bid==="new") { bid=await objNewPolyFace({beforeCreate:allocated => {
        assertContext(m.context);assertReferenceEditable();assertRoomDraftIdle();
        assertPageCapacity(allocated,pageFor([0,0,4000,3000]),{append:true,sources});
      }}); if (!bid) throw new Error("建立描繪用面失敗。"); }
      else {
        bid=Number(bid);
        assertLegacyTarget(bid);
        if (!m.targets.has(bid) || history.frame.ids.get(bid)!==m.targets.get(bid)) throw new Error("目標面已變更，請重新選擇來源。");
        if (oc.focus?.t !== "face" || oc.focus.id !== bid) await enterFocus("face",bid);
        if (history.frame.ids.get(bid)!==m.targets.get(bid)) throw new Error("目標面已變更，請重新選擇來源。");
      }
      assertContext(m.context);
      assertReferenceEditable();
      if (!oc.edit || oc.edit.bid!==bid) throw new Error("目標面已不存在，請重新選擇。");
      assertLegacyTarget(bid); assertRoomDraftIdle();
      const page = pageFor(loopsBBox(oc.bmap[bid]));
      assertPageCapacity(bid,page,{append:true,sources});
      context().sources.set(m.source.meta.id,m.source);
      addPage(bid,page);
      closeSource(true); feSetTool("select"); fiShowTab("underlay"); redraw(); fitReference();
      if (innerWidth <= 680) openPanel("right",document.getElementById("workspaceToggleRight"));
      setStatus("已加入參考頁；請用圖上已知尺寸完成兩點校準。");
    } finally { busy=false; dialog.inert=false; present(); if (modal) document.getElementById("refApply").disabled=!modal.ready || getProjectInfo().editingBlocked; }
  }
  function closeSource(force = false) {
    if (busy && force !== true) return;
    if (modal?.evidence) {
      document.getElementById("refApply").hidden=false;document.getElementById("refTarget").disabled=false;
      for (const id of ["refPageNumber","refPrev","refNext","refResetCrop"]) document.getElementById(id).disabled=false;
    }
    const source=modal?.source;modal=null;sequence++;document.getElementById("referenceDialog").close();
    if(source && context().sources.get(source.meta.id)!==source) {
      // PDF.js 6 exposes destruction on the loading task, not PDFDocumentProxy.
      source.cleanup=releasePDFSource(source);
    }
  }
  function manifestData(c = context(), ids = history.frame.ids) {
    const faces=[], faceProjections=[], reconstructionReviews=[]; const used=new Set();
    for (const [bid,key] of ids) {
      for (const record of c.faceProjections.get(key) || []) faceProjections.push({bid,...record});
      const g=c.groups.get(key); if (!g?.pages.length) continue;
      faces.push({ bid,activePageId:g.activePageId,pages:g.pages.map(p=>{used.add(p.sourceId);return Object.fromEntries(["id","sourceId","page","imgW","imgH","crop","mmPerPx","x","y","rot","opacity","locked","calibration","reviewRequired","records"].map(key=>[key,p[key]]));}) });
      for (const p of g.pages) {const r=c.reconstructionReviews.get(key+":"+p.id);if (r) reconstructionReviews.push({bid,pageId:p.id,...r});}
    }
    const envelope = {schema:P.Features.SCHEMA,records:c.featureAttachments || []};
    P.Features.sourceRooms(envelope,c.sources);P.Features.evidenceLinks(envelope,c.sources,c.id);
    for (const hash of P.Features.sourceIds(envelope)) used.add(hash);
    for (const record of c.scenarioCatalog?.scenarios || []) for (const hash of record.snapshot.assetHashes) used.add(hash);
    const data = { ...(reconstructionReviews.length?{reconstructionReviews}:{}),projectId:c.id,name:c.name,sources:[...used].map(k=>c.sources.get(k).meta),faces,
      ...(c.scenarioCatalog?{scenarioCatalog:c.scenarioCatalog}:{}),
      ...(c.models.length?{models:c.models}:{}),...(faceProjections.length?{faceProjections}:{}),
      ...(c.assemblyDrafts?.length?{assemblyDrafts:{schema:P.ASSEMBLY_DRAFT_SCHEMA,records:c.assemblyDrafts}}:{}),
      ...(c.featureAttachments?.length?{featureAttachments:{schema:P.Features.SCHEMA,records:c.featureAttachments}}:{}),
      ...(c.engineeringDrafts?.length?{engineeringDrafts:{schema:P.DRAFT_SCHEMA,records:c.engineeringDrafts}}:{}) };
    const format = P.projectFormat(data);
    return { ...data,format,...(P.formatPolicy(format).modelCollections?{models:c.models,faceProjections}:{}) };
  }
  function assertMetadataCapacity(overrides = {}, ids = history.frame.ids) {
    const c = {...context(),...overrides};
    if (!c.scenarioCatalog && !c.featureAttachments?.length) return;
    P.assertManifestCapacity(manifestData(c,ids));
  }
  function assertPageCapacity(bid,page,{append = false,replace = false,...overrides} = {}) {
    const c = context(), ids = new Map(history.frame.ids), key = ids.get(bid) || "capacity-proposal";
    ids.set(bid,key);
    const old = c.groups.get(key), groups = new Map(c.groups), pages = replace ? [page] : append ? [...(old?.pages || []),page] : (old?.pages || []).map(p=>p.id === page.id ? page : p);
    groups.set(key,{...old,pages,activePageId:append || replace ? page.id : old?.activePageId});
    assertMetadataCapacity({...overrides,groups},ids);
  }
  async function manifest(c = context(), scene = null) {
    await referencesReady(c); assertContext(c);
    const data = manifestData(c);P.assertManifestCapacity(data,scene,true);
    return JSON.parse(JSON.stringify(data));
  }
  function assertSaveReady(transactionOwner=null) {
    if(window.BoundaryPairWorkspace?.hasWork)throw new Error('互頂輸入或候選尚未保存；請先確認或取消，再保存專案。');
    if(nativePending>0)throw new Error("原生操作結果尚未取得，請等候完成後再保存或凍結試改。");
    if(window.RoomCollectionWorkspace?.hasWork)throw new Error("房間草稿尚未確認。請確認、取消或恢復結果，再保存專案。");
    if(window.RoomOutlineWorkspace?.hasWork)throw new Error("房間輪廓候選尚未確認。請確認或取消候選，再保存專案。");
    if(window.ParameterUI?.pending)throw new Error("參數草稿尚未套用。請先確認或捨棄草稿，再保存專案。");
    if(window.PanelFillWorkspace?.pending)throw new Error("完成面與鋪排草稿尚未確認。請先確認或取消，再保存專案。");
    if(window.PanelFillBuilderWorkspace?.pending)throw new Error("角材建議尚未結束。請先確認或取消，再保存專案。");
    if(window.PanelFillSnapshotWorkspace?.pending)throw new Error("獨立網格快照尚未結束。請先確認或取消，再保存專案。");
    if(window.FramingWorkspace?.pending)throw new Error("平釘天花骨架草稿尚未確認。請先保存配方、確認或取消生成，再保存專案。");
    if(window.SectionProfileWorkspace?.hasWork)throw new Error("斷面修改尚未套用。請先確認或取消，再保存專案。");
    assertEditable(transactionOwner);
    if (oc.busy || fe.ulDrag || history.group || pendingLoad) throw new Error("請先完成目前的操作再保存。");
    if (fe.draft?.pts?.length) throw new Error("外環草稿尚未套用。請先完成外環或放棄草稿，再保存專案。");
    if (fe.ulCalib?.pts?.length) throw new Error("校準尚未套用。請先套用比例尺或取消取點，再保存專案。");
  }
  function unchanged(stamp) {
    return context() === stamp.context && history.frame === stamp.frame && revision(stamp.context) === stamp.revision && !pendingLoad;
  }
  function assertSnapshot(stamp,transactionOwner=null) {
    if (!unchanged(stamp)) throw new Error("專案在保存準備期間已變更，請重新保存。");
    assertSaveReady(transactionOwner);
  }
  async function exportSnapshot(c = context(),includeCatalog = true,assertCurrent=()=>{},afterFlush=()=>{},transactionOwner=null,proposal=null) {
    assertCurrent();
    if(!transactionOwner){window.AssemblyWorkspace?.flush();window.InfiniteGridWorkspace?.flush();window.ReconstructionWorkspace?.flush();}
    afterFlush();assertCurrent();
    assertSaveReady(transactionOwner); await referencesReady(c); assertCurrent();assertContext(c); assertSaveReady(transactionOwner);
    const stamp = { context:c, frame:history.frame, revision:revision(c) };
    const r=await api("dump"); if (!r.ok) throw new Error(r.error||"無法讀取場景。");
    assertCurrent();assertSnapshot(stamp,transactionOwner);
    const snapshot=proposal||c,m=includeCatalog?proposal?manifestData(snapshot):await manifest(c,r.text):manifestData({...snapshot,scenarioCatalog:null});
    P.assertManifestCapacity(m,r.text,true);assertCurrent();assertSnapshot(stamp,transactionOwner);
    await validateRuleCaseClosure(m.featureAttachments,()=>{assertCurrent();assertSnapshot(stamp,transactionOwner);});assertCurrent();assertSnapshot(stamp,transactionOwner);
    await validateEvidenceClosure(snapshot, m.featureAttachments, () => {assertCurrent();assertSnapshot(stamp,transactionOwner);}); assertCurrent();assertSnapshot(stamp,transactionOwner);
    const data=new Map([...snapshot.sources].map(([k,s])=>[k,s.bytes]));
    const bytes=await P.pack(r.text,m,data,fflate); assertCurrent();assertSnapshot(stamp,transactionOwner);
    return {bytes,stamp,scene:r.text,nativeRevision:r.revision??null};
  }
  function flushRoomCandidates() {
    try { window.RoomCollectionWorkspace?.flushCandidates?.(); return null; }
    catch (error) {
      const warning="房間候選草稿未能寫入；檔案仍保留先前的草稿或沒有草稿。";
      setStatus(warning);return warning;
    }
  }
  async function exportBytes() { flushRoomCandidates(); return (await exportSnapshot()).bytes; }
  async function readScenarioProject(assertCurrent=()=>{},afterFlush=()=>{}) {
    const {bytes,stamp}=await exportSnapshot(context(),false,assertCurrent,afterFlush);assertCurrent();
    const project=await P.unpack(bytes,fflate);assertCurrent();assertSnapshot(stamp);
    return {project,assertCurrent:()=>assertSnapshot(stamp)};
  }
  function readScenarioCatalog() {
    return {catalog:structuredClone(context().scenarioCatalog),sources:new Map([...context().sources].map(([h,s])=>[h,{meta:structuredClone(s.meta),bytes:s.bytes.slice()}]))};
  }
  function commitScenarioCatalog(catalog,sources,assertCurrent=()=>{},transactionOwner=null) {
    assertSaveReady(transactionOwner);assertCurrent();P.ScenarioCatalog.validate(catalog);
    const next=structuredClone(catalog),data=new Map(context().sources);
    for(const [hash,source] of sources)data.set(hash,{meta:structuredClone(source.meta),bytes:source.bytes.slice()});
    const c={...context(),scenarioCatalog:next,sources:data};P.assertManifestCapacity(manifestData(c));
    if(JSON.stringify(context().scenarioCatalog)===JSON.stringify(next))return false;
    assertCurrent();history.push(history.snapshot(),'local','保存候選方案');
    context().scenarioCatalog=next;context().sources=data;dirty();sync();return true;
  }
  const scenarioTicketSchema="scenario-editor-ticket/1";
  const scenarioTicketKey=session=>"geometry-scenario-editor-ticket-"+session;
  const nativeSessionId=value=>typeof value==="string"&&/^[a-f0-9]{32}$/.test(value);
  function storedScenarioTicket(value,count){
    if(count===0)return null;
    if(count!==1||value==null)throw new Error("試改恢復記錄已損壞，保留原資料且不配置新工作階段。");
    return validateScenarioTicket(value);
  }
  async function readStoredScenarioTicket(session){
    let count;const value=await recoveryStore("readonly",store=>{count=store.count(scenarioTicketKey(session));return store.get(scenarioTicketKey(session));});
    return storedScenarioTicket(value,count.result);
  }
  function validateScenarioTicket(value) {
    if(value==null)return null;
    const keys="context,eligible,label,parentCheckpoint,phase,request,retirement,rootSession,scenarioId,schema";
    if(typeof value!=="object"||Array.isArray(value)||Object.keys(value).sort().join(",")!==keys||
       value.schema!==scenarioTicketSchema||!nativeSessionId(value.rootSession)||value.eligible!==false||
       !["creating","initializing","active","retiring"].includes(value.phase)||
       typeof value.scenarioId!=="string"||!value.scenarioId||value.scenarioId.length>4096||
       typeof value.label!=="string"||!value.label||value.label.length>4096||
       !(value.context===null||nativeSessionId(value.context)))throw new Error("試改恢復記錄不完整，原資料已保留。");
    const pin=value.parentCheckpoint;
    if(!pin||Object.keys(pin).sort().join(",")!=="key,packageHash,projectId,sceneHash"||
       typeof pin.key!=="string"||!pin.key||typeof pin.projectId!=="string"||!pin.projectId||
       !/^[a-f0-9]{64}$/.test(pin.sceneHash)||!/^[a-f0-9]{64}$/.test(pin.packageHash))
      throw new Error("試改缺少原方案完整保存位置，未配置工作階段。");
    const r=value.request;
    if(!r||Object.keys(r).sort().join(",")!=="action,requestId,sequence,session"||r.action!=="create"||
       typeof r.requestId!=="string"||!/^[a-f0-9-]{36}$/.test(r.requestId)||!Number.isSafeInteger(r.sequence)||r.sequence<1||
       r.session!==value.rootSession)throw new Error("試改請求身分不完整，未建立或退休任何工作階段。");
    if(value.phase==="creating"&&value.context!==null||["initializing","active"].includes(value.phase)&&!value.context)
      throw new Error("試改階段與原生身分不符，原資料已保留。");
    if(value.phase==="retiring"){
      const retirement=value.retirement;
      if(!retirement||!["cancel","finish"].includes(retirement.reason))throw new Error("試改沒有明確的結束記錄。");
      if(retirement.reason==="cancel"){
        if(Object.keys(retirement).join(",")!=="reason")throw new Error("試改捨棄記錄不完整。");
      }else{
        const p=retirement.checkpoint;
        if(Object.keys(retirement).sort().join(",")!=="checkpoint,reason"||!p||
           Object.keys(p).sort().join(",")!=="key,packageHash,parentKey,projectId,sceneHash"||
           p.key!=="geometry-scenario-finish-receipt-"+value.rootSession||p.parentKey!==pin.key||p.projectId!==pin.projectId||!value.context||
           !/^[a-f0-9]{64}$/.test(p.sceneHash)||!/^[a-f0-9]{64}$/.test(p.packageHash))
          throw new Error("已完成試改缺少可恢復的原方案完整包，未退休B。");
      }
    }else if(value.retirement!==null)throw new Error("試改結束記錄與階段不符。");
    return structuredClone(value);
  }
  function assertScenarioJournalReady() {
    if(scenarioContext())throw new Error("試改記錄只能由原方案管理。");
    assertEditorLease();
    if(editorLease!=="owned"||editorLeaseSession!==connection.session||!nativeSessionId(connection.session)||!recoveryDB||!recoveryKey)
      throw new Error("原方案的編輯權限或本機恢復儲存尚未就緒；未配置試改工作階段。");
  }
  async function readScenarioEditorTicket() {
    assertScenarioJournalReady();const session=connection.session;
    const ticket=await readStoredScenarioTicket(session);
    assertScenarioJournalReady();if(connection.session!==session)throw new Error("服務已變更，試改記錄未轉移。");
    return ticket;
  }
  function scenarioTicketTransaction(expected,next,checkpoint=null,transactionOwner=null) {
    assertScenarioJournalReady();
    const before=validateScenarioTicket(expected),after=validateScenarioTicket(next),session=connection.session;
    if(sceneTransaction&&sceneTransaction!==transactionOwner)throw new Error("原方案資料保全尚未完成，請稍候再結束試改。");
    if((before&&before.rootSession!==session)||(after&&after.rootSession!==session))throw new Error("試改屬於另一服務，未改綁原請求。");
    const key=scenarioTicketKey(session);
    return new Promise((resolve,reject)=>{
      // Acknowledgement is transaction completion, with the strongest standard
      // durability hint. Storage refusal must fail before native allocation.
      const tx=recoveryDB.transaction("projects","readwrite",{durability:"strict"}),store=tx.objectStore("projects");let failure=null;
      const abort=error=>{failure=error;try{tx.abort();}catch(_){reject(error);}};
      tx.onabort=()=>reject(failure||tx.error||new Error("試改恢復記錄交易已中止。"));
      tx.onerror=()=>{failure ||= tx.error||new Error("試改恢復記錄寫入失敗。");};
      tx.oncomplete=()=>{try{assertScenarioJournalReady();if(connection.session!==session)throw new Error("服務已變更，保留原試改記錄。");resolve(after&&structuredClone(after));}catch(error){reject(error);}};
      if(tx.durability!=="strict"){abort(new Error("此瀏覽器未確認嚴格儲存提交，未配置或退休試改工作階段。"));return;}
      const count=store.count(key),request=store.get(key);
      request.onsuccess=()=>{try{
        assertScenarioJournalReady();if(connection.session!==session)throw new Error("服務已變更。");
        const current=storedScenarioTicket(request.result,count.result);
        if(JSON.stringify(current)!==JSON.stringify(before))throw new Error("試改記錄已變更；未覆寫較新的取消或完成決定。");
        if(checkpoint){store.put(checkpoint.record,checkpoint.key);if(checkpoint.receiptKey)store.put(checkpoint.record,checkpoint.receiptKey);}
        if(after)store.put(after,key);else store.delete(key);
      }catch(error){abort(error);}};
      request.onerror=()=>abort(request.error||new Error("無法核對試改恢復記錄。"));
    });
  }
  async function createScenarioEditorTicket({request,scenarioId,label},assertCurrent=()=>{}) {
    assertScenarioJournalReady();assertCurrent();window.ReconstructionWorkspace?.flush();assertCurrent.afterFlush?.();assertSaveReady();
    if(!recoveryReady)throw new Error("原方案完整恢復資料尚未核對，未建立試改。");
    const owner=beginSceneTransaction(),session=connection.session,key=recoveryKey;busy=true;busyLabel="正在保全原方案，再開啟試改…";present();
    try{
      const snapshot=await exportSnapshot(context(),true,assertCurrent,()=>{},owner),c=snapshot.stamp.context;
      const sceneHash=await sceneFingerprint(snapshot.scene),packageHash=await P.sha(snapshot.bytes);assertCurrent();assertSnapshot(snapshot.stamp,owner);
      const record={version:1,session,sceneHash,bytes:snapshot.bytes,updatedAt:new Date().toISOString(),
        project:{dirty:!!c.dirty,dirtyReason:c.dirtyReason||"",saved:!!c.saved,downloaded:!!c.downloaded,provenance:{...c.provenance}}};
      const ticket=validateScenarioTicket({schema:scenarioTicketSchema,rootSession:request?.session,request:structuredClone(request),
        scenarioId,label,parentCheckpoint:{key,sceneHash,packageHash,projectId:c.id},phase:"creating",context:null,eligible:false,retirement:null});
      return await scenarioTicketTransaction(null,ticket,{key,record},owner);
    }finally{finishSceneTransaction(owner);busy=false;busyLabel="";present();scheduleRecovery();}
  }
  async function updateScenarioEditorTicket(expected,patch) {
    const ticket=validateScenarioTicket(expected);
    if(!patch||Object.keys(patch).some(key=>!["phase","context"].includes(key))||
       !(ticket?.phase==="creating"&&patch.phase==="initializing"||ticket?.phase==="initializing"&&patch.phase==="active"))
      throw new Error("試改階段不可倒退或重開。");
    if(ticket.context&&patch.context!==undefined&&patch.context!==ticket.context)throw new Error("不能把試改改綁另一原生工作階段。");
    return scenarioTicketTransaction(ticket,{...ticket,...patch});
  }
  async function markScenarioEditorRetiring(expected,{reason}={}) {
    if(reason!=="cancel")throw new Error("完成試改須先持久保存原方案完整包。");
    const ticket=validateScenarioTicket(expected);
    if(!ticket)throw new Error("沒有可核對的試改記錄。");
    return scenarioTicketTransaction(ticket,{...ticket,phase:"retiring",retirement:{reason:"cancel"}});
  }
  async function verifyScenarioEditorRetirement(expected) {
    const ticket=validateScenarioTicket(expected),current=await readScenarioEditorTicket();
    if(!ticket||ticket.phase!=="retiring"||JSON.stringify(ticket)!==JSON.stringify(current))throw new Error("試改尚未取得相符的結束記錄。");
    if(ticket.retirement.reason==="cancel")return true;
    const pin=ticket.retirement.checkpoint;
    if(pin.parentKey!==recoveryKey||context().id!==pin.projectId)throw new Error("請先核對原分頁的完整專案，B及恢復資料仍保留。");
    const record=await recoveryStore("readonly",store=>store.get(pin.key));
    if(!record||record.session!==ticket.rootSession||record.sceneHash!==pin.sceneHash||await P.sha(record.bytes)!==pin.packageHash)
      throw new Error("原方案完整保存收據不符，未退休B。");
    const project=await P.unpack(record.bytes,fflate),dump=await api("dump");
    if(project.manifest.projectId!==pin.projectId||JSON.stringify(project.manifest.scenarioCatalog)!==JSON.stringify(context().scenarioCatalog)||
       !dump.ok||await sceneFingerprint(dump.text)!==pin.sceneHash||connection.session!==ticket.rootSession)
      throw new Error("原方案或服務已變更，B及完整保存收據仍保留。");
    return true;
  }
  async function clearScenarioEditorTicket(expected) {
    const ticket=validateScenarioTicket(expected);
    if(!ticket||ticket.phase!=="retiring")throw new Error("不能清除尚未結束的試改身份。");
    return scenarioTicketTransaction(ticket,null);
  }
  async function initializeScenarioProject(bytes,name,ticketValue) {
    const ticket=validateScenarioTicket(ticketValue),native=scenarioContext();
    if(!native||native!==connection.session||editorLease!=="owned"||!recoveryDB||scenarioInitializationAttempted||
       ticket?.phase!=="initializing"||ticket.context!==native)throw new Error("試改初始化身份不符；未重新匯入舊方案。");
    const stored=await readStoredScenarioTicket(ticket.rootSession);
    if(JSON.stringify(stored)!==JSON.stringify(ticket))throw new Error("試改已取消或身份已更新；未匯入。");
    scenarioInitializationAttempted=true;scenarioInitializationPermit={};
    try{
      await importBytes(bytes,name);
      const current=await readStoredScenarioTicket(ticket.rootSession);
      if(connection.session!==native||JSON.stringify(current)!==JSON.stringify(ticket))throw new Error("試改初始化終態不再屬於原請求，保留資料等待核對。");
      scenarioBootstrap="ready";recoveryReady=true;scheduleRecovery();return {ok:true,context:native};
    }finally{scenarioInitializationPermit=null;if(scenarioBootstrap!=="ready")recoveryReady=false;}
  }
  const scenarioResumeKey=native=>"geometry-scenario-resume-"+native;
  const scenarioResumePackageKey=native=>"geometry-scenario-resume-package-"+native;
  async function readScenarioResume(native,ticket){
    let count;const value=await recoveryStore("readonly",store=>{count=store.count(scenarioResumeKey(native));return store.get(scenarioResumeKey(native));});
    if(count.result===0)return null;
    if(count.result!==1||value==null)throw new Error("試改續接記錄已損壞，原資料已保留。");
    return validateScenarioResume(value,ticket);
  }
  function validateScenarioResume(value,ticket){
    if(!value||Object.keys(value).sort().join(",")!=="context,eligible,epoch,metadataHash,packageHash,projectId,requestId,rootSession,sceneHash,schema,sequence"||
       value.schema!=="scenario-resume/1"||typeof value.eligible!=="boolean"||typeof value.epoch!=="string"||!/^[a-f0-9-]{36}$/.test(value.epoch)||
       value.rootSession!==ticket.rootSession||value.requestId!==ticket.request.requestId||value.sequence!==ticket.request.sequence||value.context!==ticket.context||
       typeof value.projectId!=="string"||!value.projectId||!/^[a-f0-9]{64}$/.test(value.metadataHash)||!/^[a-f0-9]{64}$/.test(value.packageHash)||!/^[a-f0-9]{64}$/.test(value.sceneHash))
      throw new Error("試改續接點不完整或不屬於這次試改；原資料已保留。");
    return structuredClone(value);
  }
  function scenarioResumeTransaction(ticket,expected,next,record=null,assertCurrent=()=>{}){
    const native=scenarioContext(),session=connection.session;
    if(!native||native!==session||ticket.phase!=="active"||ticket.context!==native||editorLease!=="owned"||!recoveryDB)
      throw new Error("試改續接儲存的編輯身份不符。");
    const key=scenarioResumeKey(native);
    return new Promise((resolve,reject)=>{
      const tx=recoveryDB.transaction("projects","readwrite",{durability:"strict"}),store=tx.objectStore("projects");let failure=null;
      const abort=error=>{failure=error;try{tx.abort();}catch(_){reject(error);}};
      tx.onabort=()=>reject(failure||tx.error||new Error("試改續接儲存交易已中止。"));
      tx.onerror=()=>{failure ||= tx.error;};
      tx.oncomplete=()=>{try{assertCurrent();if(connection.session!==session)throw new Error("試改工作階段已變更。");resolve(next);}catch(error){reject(error);}};
      if(tx.durability!=="strict"){abort(new Error("瀏覽器未確認嚴格儲存提交；試改仍保留但不能續接。"));return;}
      const saved=store.get(scenarioTicketKey(ticket.rootSession));
      saved.onsuccess=()=>{try{
        assertCurrent();if(connection.session!==session||JSON.stringify(validateScenarioTicket(saved.result))!==JSON.stringify(ticket))throw new Error("試改已取消或完成，未覆寫新決定。");
        const count=store.count(key),journal=store.get(key);journal.onsuccess=()=>{try{
          assertCurrent();if(count.result!==(expected===null?0:1)||JSON.stringify(journal.result??null)!==JSON.stringify(expected))throw new Error("試改續接點已變更，未重用舊資格。");
          if(record)store.put(record,scenarioResumePackageKey(native));store.put(next,key);
        }catch(error){abort(error);}};
        journal.onerror=()=>abort(journal.error);
      }catch(error){abort(error);}};
      saved.onerror=()=>abort(saved.error);
    });
  }
  async function pauseScenarioProject(ticketValue){
    const ticket=validateScenarioTicket(ticketValue),native=scenarioContext();
    if(ticket?.phase!=="active"||ticket.context!==native||scenarioBootstrap!=="ready")throw new Error("只有目前完整試改可以暫存並離開。");
    // Do not release this freeze on an unknown storage acknowledgement. An
    // eligible checkpoint and an editable page must never coexist.
    await freezeScenarioProject();const frozen=scenarioFreeze;
    const check=()=>{if(scenarioFreeze!==frozen||connection.session!==native)throw new Error("試改保全身份已變更。");assertSnapshot(frozen.stamp,frozen.owner);};
    const previous=await readScenarioResume(native,ticket);check();
    if(previous&&validateScenarioResume(previous,ticket).eligible)throw new Error("已有未確認的暫存點；保持凍結，請重新核對。");
    const c=frozen.stamp.context,packageHash=await P.sha(frozen.bytes);check();await assertScenarioFrozen(frozen.token);check();
    const record={version:1,session:native,sceneHash:frozen.sceneHash,bytes:frozen.bytes,
      project:{dirty:!!c.dirty,dirtyReason:c.dirtyReason||"",saved:!!c.saved,downloaded:!!c.downloaded,provenance:{...c.provenance}}};
    const next={schema:"scenario-resume/1",rootSession:ticket.rootSession,requestId:ticket.request.requestId,sequence:ticket.request.sequence,
      context:native,epoch:uuid(),eligible:true,packageHash,metadataHash:await P.sha(new TextEncoder().encode(JSON.stringify(record.project))),sceneHash:frozen.sceneHash,projectId:c.id};check();
    await scenarioResumeTransaction(ticket,previous??null,next,record,check);await assertScenarioFrozen(frozen.token);check();
    scenarioBootstrap="paused";recoveryReady=false;return {ok:true,epoch:next.epoch};
  }
  async function resumeScenarioProject(ticketValue){
    const ticket=validateScenarioTicket(ticketValue),native=scenarioContext();
    if(ticket?.phase!=="active"||ticket.context!==native||native!==connection.session||scenarioBootstrap!=="blocked"||editorLease!=="owned"||!recoveryDB)
      throw new Error("試改續接身份不符，未匯入或重建舊方案。");
    const initial={context:context(),frame:history.frame,revision:revision(context())};let prepared=null;
    const check=()=>{if(connection.session!==native||scenarioBootstrap!=="blocked"||!unchanged(initial))throw new Error("試改續接期間身份已變更。");};
    busy=true;busyLabel="正在核對完整試改暫存點…";present();
    try{
      const journal=validateScenarioResume(await readScenarioResume(native,ticket),ticket);check();
      if(!journal.eligible)throw new Error("這次試改未在離開前完成明確暫存，不能以舊附件續接。");
      const record=await recoveryStore("readonly",store=>store.get(scenarioResumePackageKey(native)));check();
      if(!record||record.version!==1||record.session!==native||record.sceneHash!==journal.sceneHash||await P.sha(record.bytes)!==journal.packageHash)
        throw new Error("試改完整包或指紋不符，未附回舊資料。");
      const p=record.project;
      if(!p||Object.keys(p).sort().join(',')!=="dirty,dirtyReason,downloaded,provenance,saved"||
         !['dirty','saved','downloaded'].every(k=>typeof p[k]==='boolean')||typeof p.dirtyReason!=='string'||
         !p.provenance||Array.isArray(p.provenance)||typeof p.provenance.kind!=='string'||typeof p.provenance.label!=='string'||
         await P.sha(new TextEncoder().encode(JSON.stringify(p)))!==journal.metadataHash)
        throw new Error("試改保存旗標或來源記錄指紋不符；未恢復舊資料。");check();
      const dump=await api("dump");check();if(!dump.ok||await sceneFingerprint(dump.text)!==journal.sceneHash)throw new Error("試改原生內容與暫存點不符。");
      const loaded=await readProjectContext(record.bytes,"試改續接點",label=>{busyLabel=label;present();},check,true);prepared=loaded.c;check();
      if(loaded.loaded.manifest.projectId!==journal.projectId||await sceneFingerprint(loaded.loaded.scene)!==journal.sceneHash)throw new Error("試改完整包的專案身份不符。");
      const disarmed={...journal,eligible:false};
      await scenarioResumeTransaction(ticket,journal,disarmed,null,check);check();
      const verify=await api("dump");check();
      if(!verify.ok||await sceneFingerprint(verify.text)!==journal.sceneHash)throw new Error("撤銷續接資格期間原生内容已變更；未附回資料。");
      // Recheck the terminal decision after every asynchronous preparation.
      const current=await readStoredScenarioTicket(ticket.rootSession);check();
      if(JSON.stringify(current)!==JSON.stringify(ticket))throw new Error("試改已取消或完成，未重新開啟。");
      Object.assign(prepared,{dirty:!!p.dirty,dirtyReason:String(p.dirtyReason||""),saved:!!p.saved,downloaded:!!p.downloaded,provenance:{...p.provenance}});
      history.frame={context:prepared,ids:new Map(loaded.ids)};history.undo=[];history.redo=[];history.group=null;history.blockCoreRedo=false;
      detachedPDFContexts.delete(prepared);scenarioBootstrap="ready";recoveryReady=true;sync();
      recoveryMessage("restored","已核對並續接明確暫存的完整試改；活躍編輯中斷及未套用工具草稿不會自動恢復。");return {ok:true,context:native};
    }finally{await releaseDetachedPDFContext(prepared);busy=false;busyLabel="";present();}
  }
  async function freezeScenarioProject() {
    if(!scenarioContext()||scenarioFreeze)throw new Error("試改尚未就緒或已在保全中。");
    flushRoomCandidates();
    window.AssemblyWorkspace?.flush();window.InfiniteGridWorkspace?.flush();window.ReconstructionWorkspace?.flush();assertSaveReady();
    const owner=beginSceneTransaction(),session=connection.session,token=uuid();busy=true;busyLabel="正在凍結完整試改資料…";present();
    try{
      const snapshot=await exportSnapshot(context(),true,()=>{if(connection.session!==session||sceneTransaction!==owner)throw new Error("試改工作階段已變更。");},()=>{},owner);
      scenarioFreeze={owner,session,token,...snapshot,sceneHash:await sceneFingerprint(snapshot.scene)};
      return {bytes:snapshot.bytes,freezeToken:token};
    }catch(error){finishSceneTransaction(owner);busy=false;busyLabel="";present();throw error;}
  }
  async function assertScenarioFrozen(token) {
    const frozen=scenarioFreeze;
    if(!frozen||frozen.token!==token||frozen.owner!==sceneTransaction||frozen.session!==connection.session||!unchanged(frozen.stamp))throw new Error("試改保全已過期。");
    const dump=await api("dump");
    if(scenarioFreeze!==frozen||!dump.ok||!unchanged(frozen.stamp)||frozen.session!==connection.session||
       await sceneFingerprint(dump.text)!==frozen.sceneHash||frozen.nativeRevision!==null&&dump.revision!==frozen.nativeRevision)
      throw new Error("試改在保全期間已變更，未完成或退休它。");
    return {ok:true};
  }
  function releaseScenarioProject(token) {
    if(!scenarioFreeze){if(token===lastScenarioRelease)return {ok:true,state:"released"};throw new Error("試改保全身份不符。");}
    if(scenarioFreeze.token!==token)throw new Error("不能解除另一筆試改保全。");
    finishSceneTransaction(scenarioFreeze.owner);scenarioFreeze=null;lastScenarioRelease=token;busy=false;busyLabel="";present();scheduleRecovery();return {ok:true,state:"released"};
  }
  async function finishScenarioEditor(catalog,sources,expected,assertCurrent=()=>{}) {
    assertScenarioJournalReady();assertCurrent();
    flushRoomCandidates();
    window.AssemblyWorkspace?.flush();window.InfiniteGridWorkspace?.flush();window.ReconstructionWorkspace?.flush();assertCurrent.afterFlush?.();assertCurrent();assertSaveReady();
    const ticket=validateScenarioTicket(expected);
    if(ticket?.phase!=="active")throw new Error("試改尚未完整開啟，不能完成。");
    P.ScenarioCatalog.validate(catalog);
    if(!catalog.scenarios.some(s=>s.scenarioId===ticket.scenarioId)||context().id!==ticket.parentCheckpoint.projectId||recoveryKey!==ticket.parentCheckpoint.key)
      throw new Error("試改與原方案保存身份不符，未變更或退休任何資料。");
    const next=structuredClone(catalog),data=new Map(context().sources);
    for(const [hash,source] of sources)data.set(hash,{meta:structuredClone(source.meta),bytes:source.bytes.slice()});
    const proposal={...context(),scenarioCatalog:next,sources:data};P.assertManifestCapacity(manifestData(proposal));
    const owner=beginSceneTransaction(),session=connection.session,key=recoveryKey;busy=true;busyLabel="正在持久保存原方案與試改…";present();
    try{
      const snapshot=await exportSnapshot(context(),true,assertCurrent,()=>{},owner,proposal),c=snapshot.stamp.context;
      const sceneHash=await sceneFingerprint(snapshot.scene),packageHash=await P.sha(snapshot.bytes);assertCurrent();assertSnapshot(snapshot.stamp,owner);
      const record={version:1,session,sceneHash,bytes:snapshot.bytes,updatedAt:new Date().toISOString(),
        project:{dirty:true,dirtyReason:"保存候選方案",saved:!!c.saved,downloaded:false,provenance:{...c.provenance}}};
      record.finishReceipt=packageHash;
      // One bounded immutable Finish backup per root service session. Ordinary
      // recovery never writes here. Replace it only with a later atomic Finish;
      // retain the last backup after retirement instead of deleting user data.
      const receiptKey="geometry-scenario-finish-receipt-"+session;
      const retiring={...ticket,phase:"retiring",retirement:{reason:"finish",checkpoint:{key:receiptKey,parentKey:key,sceneHash,packageHash,projectId:c.id}}};
      const persisted=await scenarioTicketTransaction(ticket,retiring,{key,record,receiptKey},owner);
      // No async gap between the durable commit and the owned in-memory commit.
      assertCurrent();assertSnapshot(snapshot.stamp,owner);
      commitScenarioCatalog(next,data,assertCurrent,owner);
      recoveryFinishReceipt={session,key,hash:packageHash};
      return {ticket:persisted,checkpoint:structuredClone(persisted.retirement.checkpoint)};
    }finally{finishSceneTransaction(owner);busy=false;busyLabel="";present();scheduleRecovery();}
  }
  async function adoptScenario(project,assertCurrent=()=>{}) {
    assertSaveReady();assertCurrent();
    const owner=beginSceneTransaction();busy=true;busyLabel='正在整體採用候選方案…';present();
    let preparedContext=null;
    try {
    const root=readScenarioCatalog(),bytes=await P.pack(project.scene,project.manifest,project.sources,fflate);
    assertCurrent();const {loaded,c,ids}=await readProjectContext(bytes,'候選方案',()=>{},assertCurrent,true);
    preparedContext=c;
    c.scenarioCatalog=root.catalog;
    for(const [hash,source] of root.sources)if(!c.sources.has(hash))c.sources.set(hash,source);
    c.dirty=true;c.saved=false;c.provenance={...context().provenance};
    P.assertManifestCapacity(manifestData(c,new Map(ids)),loaded.scene);assertCurrent();
    const r=await uploadScene(loaded.scene,{context:c,ids,manifest:loaded.manifest,action:'整體採用候選方案'},assertCurrent,owner);
    if(!r.ok)throw new Error(r.error||'方案未採用。');
    resetSceneFocus();sync();await refreshActive();return true;
    }finally{await releaseDetachedPDFContext(preparedContext);if(pendingLoad?.transaction!==owner)finishSceneTransaction(owner);busy=false;busyLabel='';present();scheduleRecovery();}
  }
  function download(bytes,name) {
    const url=URL.createObjectURL(new Blob([bytes],{type:"application/zip"})),a=document.createElement("a");
    a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  // #400: last project-save outcome. A rejection must stay visible to later
  // asynchronous status writers (room confirmation finishing after the click),
  // so they can tell the user the project was not saved instead of covering it.
  let saveOutcome={seq:0,ok:null,message:""};
  function noteSaveOutcome(ok,message){saveOutcome={seq:saveOutcome.seq+1,ok,message:String(message||"")};}
  async function save() {
    let written;
    try { written=await saveProjectFile(); }
    catch (error) { noteSaveOutcome(false,error?.message||"保存失敗"); throw error; }
    if (written) noteSaveOutcome(true,"");
    return written;
  }
  async function saveProjectFile() {
    if (busy || oc.busy) throw new Error("操作進行中，請稍候。");
    const roomCandidateWarning=flushRoomCandidates();
    const reportSave=message=>setStatus(roomCandidateWarning?message+" "+roomCandidateWarning:message);
    window.AssemblyWorkspace?.flush();
    window.InfiniteGridWorkspace?.flush();
    window.ReconstructionWorkspace?.flush();
    const shellState=window.WorkspaceShell?.saveState();
    if(shellState?.blocked)throw new Error(shellState.reason || "請先套用或放棄目前視窗的草稿。");
    assertSaveReady();
    // Request the handle while user activation is still available.
    const c=context(), suggested=c.name.replace(/[\\/:*?"<>|]/g,"_")+".gcanvas";
    const handlePromise=window.showSaveFilePicker ? window.showSaveFilePicker({suggestedName:suggested,types:[{description:"構形 Canvas 專案",accept:{"application/zip":[".gcanvas"]}}]}) : null;
    busy=true; busyLabel="正在保存專案…"; busyShort="保存中"; present();
    window.InfiniteGridWorkspace?.setProjectBusy(true);
    try {
      let handle;
      try { handle=handlePromise && await handlePromise; } catch(e) { if(e.name==="AbortError")return;throw e; }
      assertContext(c);
      const {bytes,stamp}=await exportSnapshot(c);
      if(handle){const writable=await handle.createWritable();try{await writable.write(bytes);await writable.close();}catch(e){await writable.abort().catch(()=>{});throw e;}
        c.provenance.lastSavedAt=new Date().toISOString();
        if (unchanged(stamp)) {
          // A valid file was saved, but failed candidate synchronization leaves input unsaved.
          c.dirty=!!roomCandidateWarning;c.modelsDirty=false;c.faceProjectionsDirty=false;c.saved=true;c.downloaded=false;reportSave("✓ 專案已保存，包含場景、工程來源與草稿、參考資料及空間模型");
        } else {
          c.dirty=true;c.downloaded=false;
          reportSave(context()===c?"檔案已寫入；保存期間的新變更尚未保存，請再次保存。":"先前專案的檔案已寫入；目前專案的保存狀態未變更。");
        }}
      else {assertSnapshot(stamp);download(bytes,suggested);c.downloaded=true;if(roomCandidateWarning)c.dirty=true;c.provenance.lastDownloadAt=new Date().toISOString();reportSave("已產生專案下載；請確認下載完成後再關閉。");}
      return true;
    } finally {busy=false;busyLabel="";busyShort="處理中";window.InfiniteGridWorkspace?.setProjectBusy(false);present();scheduleRecovery();}
  }
  function sameModelData(a, b) {
    const ordered = value => Array.isArray(value) ? value.map(ordered) : value && typeof value === "object"
      ? Object.fromEntries(Object.keys(value).sort().map(key => [key, ordered(value[key])])) : value;
    return JSON.stringify(ordered(a)) === JSON.stringify(ordered(b));
  }
  async function verifyStoredModel(model) {
    model=P.spaceModelGeometryRecord(model);
    // Optional materials are independent: /3 may contain both kinds. A schema
    // label must never suppress verification of an explicitly saved package.
    const materialKeys = ["timbers", "profile_runs"].filter(key => Object.hasOwn(model.input, key));
    const packageKeys = ["space", "volume", "clearance", "walls", ...materialKeys];
    for (const key of packageKeys) {
      const pkg = model.result[key]; if (pkg === null) continue;
      const response = await fetch("/model/verify", {method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify(pkg),signal:AbortSignal.timeout(30000)});
      if (!response.ok) throw new Error("空間模型驗證服務失敗（HTTP "+response.status+"），未變更目前專案。");
      const verified = await response.json();
      try { P.validateModelPackage(verified, {profileRuns:key === "profile_runs"}); }
      catch (_) { throw new Error("空間模型「"+model.name+"」驗證失敗："+(verified.error || verified.message || verified.code || verified.diagnostics?.[0]?.message || "模型內容或版本不一致")+"。未變更目前專案。"); }
      if (["definitions", "request", "derived"].some(field => !sameModelData(verified[field], pkg[field])))
        throw new Error("空間模型「"+model.name+"」的驗證回覆與保存套件不一致，未變更目前專案。");
    }
    for (const key of materialKeys) {
      if (await P.sha(new TextEncoder().encode(model.result[key].definitions.base_scene)) !== model.result.source_sha256)
        throw new Error("空間模型「"+model.name+"」的"+(key === "timbers" ? "角材" : "拉伸件")+"來源摘要不一致，未變更目前專案。");
    }
    // A valid mesh alone cannot establish that the displayed height/settings describe
    // that mesh. Replay the saved declarations, never the current canvas world.
    const response = await fetch("/model/space-replay", {method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({input:model.input,result:model.result}),signal:AbortSignal.timeout(30000)});
    if (!response.ok) throw new Error("空間設定核對服務失敗，未變更目前專案。");
    const rebuilt = await response.json(), original = model.result;
    if (rebuilt.ok !== true || rebuilt.schema !== original.schema || rebuilt.source_sha256 !== original.source_sha256)
      throw new Error("空間模型「"+model.name+"」的來源設定無法重建，未變更目前專案。");
    if (Object.hasOwn(rebuilt, "source_snapshot") !== Object.hasOwn(original, "source_snapshot") ||
        !sameModelData(rebuilt.source_snapshot, original.source_snapshot))
      throw new Error("空間模型「"+model.name+"」的來源快照收據與保存輸入不一致，未變更目前專案。");
    for (const key of packageKeys) {
      if ((rebuilt[key] === null) !== (original[key] === null) || (original[key] !== null &&
          ["definitions", "request", "derived"].some(field => !sameModelData(rebuilt[key]?.[field], original[key][field]))))
        throw new Error("空間模型「"+model.name+"」的設定與模型不一致，未變更目前專案。");
    }
    const {wall_diagnostics: oldDiagnostics, ...oldSummary} = original.summary;
    const {wall_diagnostics: newDiagnostics, ...newSummary} = rebuilt.summary || {};
    if (!sameModelData(oldSummary, newSummary)) throw new Error("空間模型「"+model.name+"」的摘要與定義不一致，未變更目前專案。");
  }
  async function openProject(readBytes,name="匯入專案",onOpened=null,options={}) {
    assertWritableLease(); assertRoomDraftIdle();
    if(window.PanelFillWorkspace?.pending)throw new Error("請先確認或取消完成面與鋪排草稿，再開啟專案。");
    if(window.PanelFillBuilderWorkspace?.pending)throw new Error("請先確認或取消角材建議，再開啟專案。");
    if(window.PanelFillSnapshotWorkspace?.pending)throw new Error("請先確認或取消獨立網格快照，再開啟專案。");
    if(window.FramingWorkspace?.pending)throw new Error("請先確認或取消平釘天花骨架草稿，再開啟專案。");
    if (busy || oc.busy || history.group || pendingLoad) throw new Error("請先完成目前的操作再開啟專案。");
    const stamp={context:context(),frame:history.frame,revision:revision(context())};
    const assertCurrent=()=>{
      if (!unchanged(stamp)) throw new Error("開啟專案期間目前工程已有變更，未替換目前專案；請再次開啟。");
    };
    const indicator=document.getElementById("busyIndicator"), previousHTML=indicator?.innerHTML;
    const reading={context:stamp.context,frame:stamp.frame,message:"正在讀取專案…"};
    modelRead=reading;
    const stage=(label,short="讀取中")=>{
      reading.message=label;busyLabel=label;busyShort=short;
      if(indicator){indicator.innerHTML='<span class="busy-spinner"></span><span>'+escape(label)+'</span>';indicator.hidden=false;}
      present();setStatus(label);
    };
    busy=true;stage("正在讀取專案…");
    try {
      const bytes=await readBytes();assertCurrent();
      const loaded=await importProjectData(bytes,name,stage,assertCurrent,options);
      recoveryReady=!!recoveryDB && !!recoveryKey;
      if(onOpened){
        stage("正在開啟工程規格…");await onOpened(loaded);
        setStatus(context().dirtyReason ? "✓ 已開啟專案；畫布已自動排版，請保存以保留排列。" : "✓ 已開啟專案「"+context().name+"」與工程規格");
      }
      return loaded;
    } catch(error) {
      setStatus("未能完成開啟專案："+(error.message || "請重試。"));throw error;
    } finally {
      if(modelRead===reading)modelRead=null;
      busy=false;busyLabel="";busyShort="處理中";
      if(indicator){indicator.hidden=true;indicator.innerHTML=previousHTML;}
      present();scheduleRecovery();
    }
  }
  function importBytes(bytes,name="匯入專案") { return openProject(()=>bytes,name); }
  async function readProjectContext(bytes,name,stage,assertCurrent,verifyOnly=false) {
    stage("正在檢查專案完整性…","驗證中");
    const loaded=await P.unpack(bytes,fflate); assertCurrent();
    return prepareProjectContext(loaded,name,stage,assertCurrent,verifyOnly);
  }
  async function prepareProjectContext(loaded,name,stage,assertCurrent,verifyOnly=false) {
    // Detached, private copies are the exact values subsequently committed.
    loaded.manifest=structuredClone(loaded.manifest);
    loaded.sources=new Map([...loaded.sources].map(([hash,data])=>[hash,data.slice()]));
    const m=loaded.manifest,c=fresh();c.id=m.projectId;c.name=m.name||name;c.saved=true;
    detachedPDFContexts.add(c);
    try {
    assertCurrent();
    // Rebuild every embedded package before uploading anything. Stored definitions
    // are self-contained and do not depend on the current live source scene.
    for (const [index,model] of m.models.entries()) {
      stage("正在驗證空間模型（"+(index+1)+"／"+m.models.length+"）…","驗證中");
      await verifyStoredModel(model);assertCurrent();
    }
    await P.validateReconstructionModelReviews(m);assertCurrent();
    c.models=JSON.parse(JSON.stringify(m.models));
    c.assemblyDrafts=JSON.parse(JSON.stringify(m.assemblyDrafts?.records||[]));
    c.featureAttachments=JSON.parse(JSON.stringify(m.featureAttachments?.records||[]));
    c.engineeringDrafts=JSON.parse(JSON.stringify(m.engineeringDrafts?.records||[]));
    for(const meta of m.sources)c.sources.set(meta.id,{meta:structuredClone(meta),bytes:loaded.sources.get(meta.id).slice()});
    if(m.scenarioCatalog){
      stage('正在隔離驗證候選方案…','驗證中');
      await ScenarioIntegration.read(m.scenarioCatalog,c.sources,assertCurrent);assertCurrent();
      for(const record of m.scenarioCatalog.scenarios){
        const project={manifest:record.snapshot.projectManifest,scene:record.snapshot.worldScene,
          sources:new Map(record.snapshot.assetHashes.map(h=>[h,loaded.sources.get(h)]))};
        const leafBytes=await P.pack(project.scene,project.manifest,project.sources,fflate);assertCurrent();
        const child=await readProjectContext(leafBytes,record.label,stage,assertCurrent,false);
        try {assertCurrent();} finally {await releaseDetachedPDFContext(child.c);}
      }
      c.scenarioCatalog=structuredClone(m.scenarioCatalog);
    }
    await validateRuleCaseClosure(m.featureAttachments,assertCurrent);assertCurrent();
    await validateEvidenceClosure(c,m.featureAttachments,assertCurrent); assertCurrent();
    async function verifySourcePage(sourceId, number, width, height) {
      const source = c.sources.get(sourceId);
      if (source.meta.type === "application/pdf") {
        const doc = await documentFor(source,assertCurrent); assertCurrent();
        if (number > doc.numPages) throw new Error("來源關聯的 PDF 頁碼不存在。");
        const page = await doc.getPage(number); assertCurrent();
        const size = page.getViewport({scale:1});
        if (Math.abs(size.width-width)>0.01 || Math.abs(size.height-height)>0.01) throw new Error("來源頁面尺寸不一致。");
      } else {
        const image = await imageFor(source);
        if (image.naturalWidth !== width || image.naturalHeight !== height) throw new Error("來源圖片尺寸不一致。");
      }
      assertCurrent();
    }
    for (const plane of P.Features.sourceRooms(m.featureAttachments || {schema:P.Features.SCHEMA,records:[]})?.planes || [])
      await verifySourcePage(plane.sourceId, plane.page, ...plane.pageSize);
    const ids=[],keys=new Map();
    const keyFor = bid => { if(!keys.has(bid)){const key=uuid();keys.set(bid,key);ids.push([bid,key]);}return keys.get(bid); };
    for(const record of m.faceProjections){
      const key=keyFor(record.bid),records=c.faceProjections.get(key)||[];
      records.push({placement_id:record.placement_id,projection:JSON.parse(JSON.stringify(record.projection))});c.faceProjections.set(key,records);
    }
    for (const record of m.reconstructionReviews || []) {
      const {bid,pageId,...value}=record;c.reconstructionReviews.set(keyFor(bid)+":"+pageId,value);
    }
    for(const f of m.faces){
      stage("正在還原參考資料…");
      const key=keyFor(f.bid);
      // Never trust runtime fields (for example a remote image src) from a project file.
      const pages=f.pages.map(p=>P.reference(p));
      for(const p of pages){
        await verifySourcePage(p.sourceId,p.page,p.imgW,p.imgH);
      }
      const g={activePageId:f.activePageId,pages};
      await preparePage(g.pages.find(p=>p.id===g.activePageId),c.sources.get(g.pages.find(p=>p.id===g.activePageId).sourceId));c.groups.set(key,g);
      assertCurrent();
    }
    assertCurrent();
    if(verifyOnly || m.models.some(model=>model.schema==="geometry-saved-space-model/1")){
      await ScenarioIntegration.verifyProject(loaded,assertCurrent);assertCurrent();
    }
    return {loaded,c,ids};
    } catch (error) {await releaseDetachedPDFContext(c);throw error;}
  }
  async function importProjectData(bytes,name,stage,assertCurrent,options={}) {
    const {loaded,c,ids}=await readProjectContext(bytes,name,stage,assertCurrent);
    try {
    c.saved=options.source!=="example";
    c.provenance={kind:options.source==="example"?"example":"file",label:options.source==="example"?"內建範例「"+c.name+"」":"專案檔案「"+name+"」",openedAt:new Date().toISOString(),lastSavedAt:null,lastDownloadAt:null};
    assertCurrent();stage("正在載入專案場景…","載入中");
    const r=await uploadScene(loaded.scene,{context:c,ids,manifest:loaded.manifest,action:"開啟專案「"+c.name+"」"},assertCurrent);
    if(!r.ok)throw new Error(r.error||"場景載入失敗。");
    curScene={path:r.path||"",name:c.name+".gcanvas"};
    resetSceneFocus();sync();document.getElementById("sceneMenuLabel").textContent=sceneMenuDisplay(curScene.name);
    stage("正在整理畫布…","載入中");
    importRenderingContext=c;
    try {await refreshActive();} finally {importRenderingContext=null;}
    setStatus(c.dirtyReason ? "✓ 已開啟專案；畫布已自動排版，請保存以保留排列。" : "✓ 已開啟專案，場景、工程來源與草稿、參考資料及空間模型已還原");return loaded;
    } finally {await releaseDetachedPDFContext(c);}
  }
  async function replaceWithEmpty(keepIdentity) {
    assertWritableLease(); assertRoomDraftIdle();
    if(busy || oc.busy || history.group || pendingLoad)throw new Error("請先完成目前的操作。");
    const explanation=keepIdentity ? "清空目前專案的幾何、參考資料、空間模型與工程草稿，保留專案名稱及識別。" : "建立一份空白新專案，切換為新的專案識別及「未命名專案」。";
    const warning=context().dirty ? "目前尚未保存的變更不會自動寫入檔案。" : "";
    if(!window.confirm(explanation+warning+"本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？"))return false;
    const previous=context(),c=fresh(),stamp={context:previous,frame:history.frame,revision:revision(previous)};
    if(keepIdentity){c.id=previous.id;c.name=previous.name;c.provenance={...previous.provenance};c.dirty=true;c.saved=previous.saved;}
    else c.provenance={kind:"new",label:"本頁建立的新專案",openedAt:new Date().toISOString(),lastSavedAt:null,lastDownloadAt:null};
    busy=true;busyLabel=keepIdentity?"正在清空專案內容…":"正在建立新專案…";present();
    try {
      const r=await uploadScene("reset\n",{context:c,ids:[],action:keepIdentity?"清空專案「"+c.name+"」內容":"建立新專案"},()=>{if(!unchanged(stamp))throw new Error("目前專案已變更，請重新操作。");});
      if(!r.ok)throw new Error(r.error || "未能完成專案切換。");
      curScene={path:r.path || "",name:c.name+".gcanvas"};resetSceneFocus();sync();
      document.getElementById("sceneMenuLabel").textContent=sceneMenuDisplay(curScene.name);
      await refreshActive();recoveryReady=!!recoveryDB && !!recoveryKey;setStatus(keepIdentity?"✓ 已清空專案內容，保留專案名稱；可復原。":"✓ 已建立空白新專案；可復原回上一份專案。");return true;
    } finally {busy=false;busyLabel="";present();scheduleRecovery();}
  }
  async function cancelProjectScene(token) {
    const response=await fetch("/upload/cancel",{method:"POST",body:JSON.stringify(token),signal:AbortSignal.timeout(30000)});
    if(!response.ok || (await response.json()).ok!==true)throw new Error("無法確認專案候選已取消；目前場景未被替換。");
  }
  async function prepareProjectScene(text,manifest,assertCurrent) {
    let token=null;const preparedNativeRevision=nativeRevision;
    try {
      const response=await fetch("/upload/prepare",{method:"POST",body:text,signal:AbortSignal.timeout(30000)});
      if(!response.ok)throw new Error("目前服務無法驗證專案，未變更目前專案。");
      const candidate=await response.json();
      if(candidate.ok!==true)throw new Error(candidate.error||"場景驗證失敗。");
      if(!Number.isInteger(candidate.token)||candidate.token<1||candidate.token>4294967295)throw new Error("服務未回傳有效的專案候選識別。");
      token=candidate.token;
      assertWritableLease();assertCurrent();
      P.validateProjectObjectRefs(manifest,candidate.final_objects);
      const requiredCapabilities=[...new Set([...(manifest.requiredCapabilities||[]),...P.sceneCapabilities(text)])];
      const hostRecordProfile=requiredCapabilities.includes('panel-fill/1')&&Array.isArray(candidate.native_capabilities)&&candidate.native_capabilities.includes('panel-fill-native/1')?
        await apiRequest('panel-fill-read'):null;
      assertWritableLease();assertCurrent();
      if(hostRecordProfile&&(!Number.isSafeInteger(hostRecordProfile.revision)||hostRecordProfile.revision<0||
         preparedNativeRevision!==null&&hostRecordProfile.revision!==preparedNativeRevision||
         nativeRevision!==null&&nativeRevision>hostRecordProfile.revision))
        throw new Error('原生來源在讀取衍生承載面能力期間已變更，請重新開啟專案。');
      P.assertProjectCapabilities({...manifest,requiredCapabilities},P.readerCapabilitiesWithBoundaryPair(candidate.boundary_pair_native)(candidate.capabilities,candidate.native_capabilities,manifest,candidate.final_scene,hostRecordProfile,{cutting:true},candidate.panel_fill_reader));
      P.validateProjectCapabilities(candidate.required_capabilities);
      const policy=P.formatPolicy(manifest.format);
      if (policy.engineeringCandidate) {
        if(policy.canonicalScene&&typeof candidate.final_scene!=="string")
          throw new Error("服務未提供原生候選場景，未變更目前專案。");
        const finalScene=policy.canonicalScene?candidate.final_scene:text;
        if (manifest.featureAttachments && P.Features.evidenceLinks(manifest.featureAttachments)) {
          const response = await fetch("/sources/snapshot",{method:"POST",headers:{"Content-Type":"text/plain;charset=utf-8"},body:finalScene,signal:AbortSignal.timeout(30000)}); assertCurrent();
          if (!response.ok) throw new Error("無法驗證候選參數證據，未變更目前專案。");
          const graph = await response.json(); assertCurrent();
          P.validateEvidenceTargets(manifest,graph);
        }
        if(!sameModelData([...candidate.required_capabilities].sort(),P.sceneCapabilities(finalScene)))
          throw new Error("工程場景能力與保存來源不一致，未變更目前專案。");
        if(manifest.requiredCapabilities?.includes(P.PANEL_FILL_CAPABILITY))P.assertPanelFillDefinitions(text,finalScene);
        if(requiredCapabilities.includes(P.BOUNDARY_PAIR_CAPABILITY))P.assertBoundaryPairDefinitions(text,finalScene);
      }
      return token;
    } catch(error) {
      if(token!==null)try{await cancelProjectScene(token);}catch(_){}
      throw error;
    }
  }
  function assertLoadContext(load,result=null) {
    assertWritableLease();
    if(sceneTransaction!==load.transaction || context()!==load.guard.context || history.frame!==load.guard.frame || revision(context())!==load.guard.revision || contextConflict!==load.guard.conflict || connection.session!==load.guard.session || result&&Number.isSafeInteger(result.revision)&&nativeRevision>result.revision)
      throw new Error("載入結果晚到，目前工程已有變更；未替換目前專案資料，請重新開啟。");
  }
  async function uploadScene(text,replacement=null,assertCurrent=()=>{},transaction=null) {
    assertWritableLease(); assertRoomDraftIdle();
    if(pendingLoad || preparingSceneLoad)throw new Error("請先確認上一筆場景載入結果再開啟。");
    assertCurrent();
    const owner=transaction||beginSceneTransaction();if(sceneTransaction!==owner)throw new Error('場景載入交易已過期。');
    preparingSceneLoad=true;
    let nextLoad;
    try {
      const before = await api("dump");
      assertWritableLease();assertCurrent();
      if (!before.ok) throw new Error(before.error || "無法讀取載入前的場景。");
      nextLoad = { text, before: before.text, beforeRevision:before.revision, manifest:replacement?.manifest, context: replacement?.context || fresh(), ids: replacement?.ids, action:replacement?.action || null, isolateHistory:contextConflict,
        transaction:owner,guard:{context:context(),frame:history.frame,revision:revision(context()),conflict:contextConflict,session:connection.session} };
    } catch(error) {preparingSceneLoad=false;finishSceneTransaction(owner);throw error;}
    let result,token=null;
    try {
      const assertPreparedCurrent=()=>{assertLoadContext(nextLoad);assertCurrent();};
      if(replacement?.manifest)token=await prepareProjectScene(text,replacement.manifest,assertPreparedCurrent);
      assertPreparedCurrent();nextLoad.token=token;pendingLoad=nextLoad;
    } catch(error) {
      if(token!==null)try{await cancelProjectScene(token);}catch(_){}
      finishSceneTransaction(owner);
      throw error;
    } finally {preparingSceneLoad=false;}
    try {
      const r=await fetch(token===null?"/upload":"/upload/confirm",{method:"POST",body:token===null?text:JSON.stringify(token),signal:AbortSignal.timeout(30000)});
      if(!r.ok)throw new Error("場景載入失敗（HTTP "+r.status+"）。");
      result=await r.json();
      if(!result || typeof result.ok!=="boolean")throw new Error("服務未回傳有效的載入結果。");
    } catch(e) {
      connectionFailed("無法確認載入結果，已暫停編輯。請確認服務後重試。");
      throw e;
    }
    try{assertLoadContext(nextLoad,result);}catch(error){pendingLoad=null;finishSceneTransaction(owner);contextConflict=true;sync();throw error;}
    observeNativeRevision(result);
    if(result.ok){adoptLoadedContext();notifySceneChange();}
    pendingLoad=null;finishSceneTransaction(owner);sync();
    return result;
  }
  function adoptLoadedContext() {
    if(pendingLoad.isolateHistory){
      // The native predecessor belongs to the other tab. Do not attach this
      // tab's old references or drafts when undo returns to that predecessor.
      history.undo=[];history.redo=[];history.group=null;history.blockCoreRedo=false;
      history.frame={context:fresh(),ids:new Map()};
    }
    history.replace(pendingLoad.context,pendingLoad.ids,pendingLoad.action);contextConflict=false;
    detachedPDFContexts.delete(pendingLoad.context);
  }
  async function recoverLoad() {
    if (!pendingLoad) return true;
    const load=pendingLoad;assertLoadContext(load);
    let terminal=null;
    if(load.token!=null){
      // Cancellation and confirmation share the server/native lock. A terminal
      // cancellation invalidates even a confirm request that has not arrived yet.
      const response=await fetch("/upload/cancel",{method:"POST",body:JSON.stringify(load.token),signal:AbortSignal.timeout(30000)});
      if(!response.ok)throw new Error("仍無法確認專案載入終態，已保留目前專案並暫停編輯。");
      terminal=await response.json();assertLoadContext(load);
      if(!["cancelled","committed","rejected"].includes(terminal.state))throw new Error("服務未能確認專案載入終態，請保持目前專案並重新連接服務。");
    }
    const dump = await api("dump"); if (!dump.ok) return false;
    assertLoadContext(load);
    const normalized = s => s.replace(/\r\n/g,"\n").trim();
    const old = normalized(dump.text) === normalized(pendingLoad.before);
    const next = normalized(dump.text) === normalized(pendingLoad.text);
    let restoredNew = false, restoredPath = "";
    if(terminal){
      if(terminal.state==="committed" && terminal.ok===true){
        if(!Number.isSafeInteger(terminal.revision) || dump.revision!==terminal.revision || !terminal.scene_sha256 || await P.sha(new TextEncoder().encode(dump.text))!==terminal.scene_sha256){
          contextConflict=true;throw new Error("載入後的場景已有其他變更，未替換目前專案資料；請重新開啟。");
        }
        assertLoadContext(load);adoptLoadedContext();restoredNew=true;restoredPath=terminal.path||"";
      } else if(!old || Number.isSafeInteger(load.beforeRevision)&&dump.revision!==load.beforeRevision){contextConflict=true;throw new Error("取消載入後場景已變更，請重新開啟目前專案。");}
    }
    else if (next && !old) { adoptLoadedContext(); restoredNew=true; }
    else if (!(old && !next)) {
      // The user pressed retry; repeat the pending load if identical worlds make its outcome ambiguous.
      const token=load.manifest?await prepareProjectScene(load.text,load.manifest,()=>assertLoadContext(load)):null;
      assertLoadContext(load);
      const response = await fetch(token===null?"/upload":"/upload/confirm",{method:"POST",body:token===null?load.text:JSON.stringify(token),signal:AbortSignal.timeout(30000)});
      if (!response.ok) throw new Error("仍無法確認場景載入結果。");
      const r = await response.json(); if (r.ok !== true) throw new Error(r.error || "重試載入失敗。");
      assertLoadContext(load);
      // Earlier core history remains usable, but unprovable reference associations must not be guessed.
      history.undo=[];history.redo=[];history.group=null;history.blockCoreRedo=false;history.frame={context:fresh(),ids:new Map()};
      adoptLoadedContext();
      restoredNew=true;restoredPath=r.path||"";
      toast("已重新載入；連線中斷期間的來源歷史無法確認，較早步驟的底圖需從專案重開。");
    }
    if (restoredNew) {
      curScene={path:restoredPath,name:pendingLoad.context.groups.size||pendingLoad.context.models.length||pendingLoad.context.faceProjections.size?pendingLoad.context.name+".gcanvas":"已恢復場景"};
      document.getElementById("sceneMenuLabel").textContent=sceneMenuDisplay(curScene.name);
      markSceneItem();
    }
    pendingLoad=null;finishSceneTransaction(load.transaction);await releaseDetachedPDFContext(load.context);sync();return true;
  }
  function mayLeave() {
    if (window.PanelFillWorkspace?.pending) {toast("請先確認或取消完成面與鋪排草稿，再切換專案。"); return false;}
    if (window.PanelFillBuilderWorkspace?.pending) {toast("請先確認或取消角材建議，再切換專案。"); return false;}
    if (window.PanelFillSnapshotWorkspace?.pending) {toast("請先確認或取消獨立網格快照，再切換專案。"); return false;}
    if (window.FramingWorkspace?.pending) {toast("請先確認或取消平釘天花骨架草稿，再切換專案。"); return false;}
    if (window.RoomCollectionWorkspace?.hasWork) {toast("請先完成、取消或恢復目前房間草稿，再切換專案。"); return false;}
    if (window.RoomCollectionWorkspace?.hasUnacceptedCandidates && !window.confirm("未接受的房間候選只留在本分頁，離開後無法恢復。要離開嗎？")) return false;
    if (window.SectionProfileWorkspace?.hasWork) {toast("請先確認或取消斷面修改，再切換專案。"); return false;}
    if(window.DraftGate && !window.DraftGate.ask())return false;
    if (Object.values(fe.feats || {}).some(items => items.length) &&
      !window.confirm("目前有只能在本次工作階段修改數字的形狀特徵。切換場景後仍保留輪廓，但特徵參數會消失。要繼續嗎？")) return false;
    return !context().dirty || window.confirm("目前專案有尚未保存的變更。要離開目前專案嗎？");
  }
  function init() {
    for (const type of ["pointerdown", "pointerup", "click", "dblclick", "keydown", "input", "change", "wheel"]) document.addEventListener(type,e=>{
      if(busy){e.preventDefault();e.stopImmediatePropagation();}
    },{capture:true,passive:false});
    document.getElementById("btnImportReference").onclick=safe(()=>chooseFile(oc.edit?.bid ?? null));
    document.getElementById("btnSaveProject").onclick=safe(save);
    document.addEventListener("click", safe(e => {
      const button = e.target.closest("[data-project-action]");
      if (!button) return;
      const action = button.dataset.projectAction;
      button.closest("details")?.removeAttribute("open");
      if (action === "save") safe(save)();
      else if (action === "import") chooseFile(oc.edit?.bid ?? null);
      else if (action === "open") document.getElementById("btnOpenProject").click();
      else if (action === "name") document.getElementById("btnProjectName").click();
      else if (action === "export") document.getElementById("btnExport").click();
      else if (action === "reference") { fiShowTab("underlay"); if (innerWidth <= 680) openPanel("right",document.getElementById("workspaceToggleRight")); }
    }));
    document.getElementById("btnOpenProject").onclick=safe(()=>{assertWritableLease();if(mayLeave()){const i=document.getElementById("projectFile");i.value="";i.click();}});
    document.getElementById("projectFile").onchange=safe(async e=>{const f=e.target.files[0];if(!f)return;if(f.size>P.MAX_PACKAGE)throw new Error("專案檔案超過 256 MB。");try{await openProject(async()=>new Uint8Array(await f.arrayBuffer()),f.name);}finally{e.target.value="";}});
    document.getElementById("referenceFile").onchange=safe(async e=>{
      assertReferenceEditable();
      const input=e.target, f=input.files[0], c=context(), bid=input.dataset.bid===""?null:Number(input.dataset.bid);
      if(!f)return;
      const key=history.frame.ids.get(bid), request=++sequence; input.value="";
      const source=await sourceFromFile(f);
      if(request!==sequence)return;
      assertReferenceEditable();
      assertContext(c);
      if(bid!==null && history.frame.ids.get(bid)!==key)throw new Error("目標面已變更，請重新選擇來源。");
      await openSource(source,bid);
    });
    document.getElementById("refClose").onclick=closeSource;
    document.getElementById("referenceDialog").addEventListener("cancel",e=>{e.preventDefault();closeSource();});
    document.getElementById("refApply").onclick=safe(applySource);
    document.getElementById("refPageNumber").onchange=safe(e=>previewPage(Number(e.target.value)));
    document.getElementById("refPrev").onclick=safe(()=>previewPage(modal.page-1));
    document.getElementById("refNext").onclick=safe(()=>previewPage(modal.page+1));
    document.getElementById("refResetCrop").onclick=()=>{if(modal?.ready&&!modal.evidence){modal.crop=[0,0,modal.width,modal.height];drawCrop();}};
    document.getElementById("refZoom").onchange=e=>{if(modal){modal.zoom=e.target.value === "page" ? "page" : Number(e.target.value);layoutPreview();}};
    new ResizeObserver(layoutPreview).observe(document.querySelector(".ref-preview-scroll"));
    const preview=document.getElementById("refPagePreview");
    preview.onpointerdown=e=>{if(!modal?.ready||modal.evidence||e.button!==0)return;e.preventDefault();modal.drag=cropPoint(e);preview.setPointerCapture(e.pointerId);};
    preview.onpointermove=e=>{if(!modal?.drag)return;const p=cropPoint(e),s=modal.drag;modal.crop=[Math.min(p[0],s[0]),Math.min(p[1],s[1]),Math.max(1,Math.abs(p[0]-s[0])),Math.max(1,Math.abs(p[1]-s[1]))];drawCrop();};
    preview.onpointerup=()=>{if(modal&&!modal.evidence){modal.drag=null;if(!modal.ready||!modal.crop)return;if(modal.crop[2]<2||modal.crop[3]<2)modal.crop=[0,0,modal.width,modal.height];drawCrop();}};
    preview.onpointercancel=preview.onpointerup;
    document.getElementById("btnProjectName").onclick=safe(()=>{assertEditable();const n=prompt("專案名稱",context().name);if(n?.trim()){assertEditable();const name=n.trim().slice(0,200);assertMetadataCapacity({name});context().name=name;dirty();sync();}});
    window.addEventListener("beforeunload",e=>{if(context().dirty || Object.values(fe.feats || {}).some(items => items.length)){e.preventDefault();e.returnValue="";}});
    present();
  }
  return { getEvidenceState,getEvidenceNavigationStamp,beginNativeOperation,observeNativeRevision,readEvidenceDocument,getReferenceNavigationStamp,prepareReferencePage,commitPreparedReferencePage,validateEvidenceClosure,
    init,observe,adoptLegacy,calibrated,changed,remove,paneHTML,statusHTML,present,bindPane,active,group,context,history,
    reconstructionState,reconstructionStatusHTML,markReconstructionReviewed,documentFor,library,tracingFeatures,sourceFromFile,openSource,renderPage,preparePage,addPage,selectPage,chooseFile,fitReference,
    addSpaceModel,updateSpaceModel,removeSpaceModel,getSpaceModels,getModelReadState,tryLocalHistory,
    reconstructionEdit,prepareReconstructionModel,commitReconstructionModel,
    getFaceProjection,getFaceProjections,setFaceProjection,
    readFeatureAttachment,setFeatureAttachment,prepareFeatureAttachment,commitPreparedFeatureAttachment,validateRuleCaseClosure,getRoomIntegration:()=>roomIntegration,
    getAssemblyDrafts,setAssemblyDraft,removeAssemblyDraft,getEngineeringDrafts,setEngineeringDraft,removeEngineeringDraft,getProjectState,getModelOperationState,getProjectInfo,restoreSession,retryRecovery,recoverExclusivePreview,persistSession,assertEditable,assertWritableLease,
    assertAssemblyIdle,beginAssemblyConfirmation,assemblyConfirmationCurrent,finishAssemblyConfirmation,
    prepareExternalPreview,beginTimberPreview,assertTimberPreview,assertTimberPreviewKind,bindTimberPreview,prepareSpaceFinishCopy,clearTimberPreviewToken,assertTimberPreviewToken,beginTimberConfirmation,finishTimberPreview,
    retainTimberPreviewCleanup,ownsTimberPreviewToken,
    isTimberPresentationCommand,assertTimberPresentation,refreshTimberPreviewPresentation,
    readGridDrafts,setGridDraft,repinGridDraft,
    prepareFeatureConfirmation,beginFeatureConfirmation,cancelFeatureConfirmation,hasFeatureConfirmation:token=>featureConfirmations.has(featureTokenKey(token)),
    prepareEvidenceConfirmation,beginEvidenceConfirmation,cancelEvidenceConfirmation,hasEvidenceConfirmation:token=>evidenceConfirmations.has(featureTokenKey(token)),
    featureConfirmationPending:()=>!!assemblyConfirmation?.featureCommand,
    newProject:()=>replaceWithEmpty(false),clearContents:()=>replaceWithEmpty(true),
    noteSceneSource:({name,kind="scene-file"})=>markSceneSource(name,kind),
    manifest,readScenarioProject,readScenarioCatalog,commitScenarioCatalog,adoptScenario,exportBytes,importBytes,openProject,uploadScene,recoverLoad,mayLeave,sync,save,escape,
    readScenarioEditorTicket,createScenarioEditorTicket,updateScenarioEditorTicket,markScenarioEditorRetiring,verifyScenarioEditorRetirement,clearScenarioEditorTicket,
    initializeScenarioProject,pauseScenarioProject,resumeScenarioProject,freezeScenarioProject,assertScenarioFrozen,releaseScenarioProject,finishScenarioEditor,
    get recoveryIdle() { return recoveryTimer === null && !recoveryWriting && !recoveryAgain; },
    historyActionLabel:op=>history.actionLabel(op),get busy(){return busy;},get saveOutcome(){return {...saveOutcome};} };
})();
