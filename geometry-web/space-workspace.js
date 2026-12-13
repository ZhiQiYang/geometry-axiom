/* Explicit D21/D22 modeling workspace. A preview never changes the source world. */
"use strict";
window.SpaceModelWorkspace = (() => {
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const copy = v => JSON.parse(JSON.stringify(v));
  const DEFAULT_WALL_HEIGHT = 3000;
  const EXAMPLE_PROJECTION = {kind:"space-boundary-plan",view:"top",region:"interior",wallSide:"outside"};
  const state = { source: null, reconstruction: null, result: null, input: null, revision: 0, previewRevision: -1, sequence: 0, phase: "empty", createdId: null, examples: null, viewer: null, controller: null, readonly: false, editing: null, committingId: null, recordSignature: null, projectionPending: false, projectionSequence: 0, spaceFinishCopyDeclared: false };
  let draft = null, viewerLoad = null, viewerOpenSequence = 0;
  let savedContext=null, snapshotNavigation=null, libraryLease=null, finishFaceEntry=null;
  // D41a/R41a (decision package item 10, redone): the original per-face entry
  // creates one independent D3 + ordinary D4 + D41 from a server-rebuilt saved
  // model face. It renders only when both the native operation and this
  // reader declare saved-space-finish-copy/1 (I52a).
  // state.spaceFinishCopyDeclared is true only when native and this reader both declare it.
  const spaceFinishCopyAvailable=()=>state.spaceFinishCopyDeclared===true;
  async function probeSpaceFinishCopy(){
    const deadline=Date.now()+30000;
    while(connection.phase!=='ready'&&Date.now()<deadline)await new Promise(resolve=>setTimeout(resolve,200));
    const reply=connection.phase==='ready'?await apiRequest('space-finish-copy-read').catch(()=>null):null;
    const declared=reply?.ok===true&&reply.declared===true&&reply.capability==='saved-space-finish-copy/1'&&window.GeometrySpaceFinishProvenance?.DECLARED===true;
    if(declared!==state.spaceFinishCopyDeclared){state.spaceFinishCopyDeclared=declared;if(state.result)renderResult(state.result);}
  }
  function finishFaceRecord(){
    if(!dialog.open||$('smMain').hidden||state.editing||!state.createdId)return null;
    const records=ReferenceWorkspace.getSpaceModels().filter(record=>record.id===state.createdId);
    return records.length===1&&JSON.stringify(records[0])===state.recordSignature?records[0]:null;
  }
  function finishFaceOperationState(){
    const h=ReferenceWorkspace.history,p=ReferenceWorkspace.getProjectState(),e=ReferenceWorkspace.getEvidenceState();
    return {context:ReferenceWorkspace.context(),session:connection.session,phase:connection.phase,
      frame:h.frame,view:dialog.open?state.sequence:null,navigation:oc.navigationSequence,undo:h.undo.at(-1),redo:h.redo.at(-1),group:h.group,
      projectId:p.id,contextToken:p.contextToken,projectRevision:p.revision,nativeRevision:e.nativeRevision};
  }
  const frameText=f=>`原點 ${f.origin.map(esc).join('、')} mm；U ${esc(f.U)}、V ${esc(f.V)}、N ${esc(f.N)}`;
  function renderFinishFaceSource(value){
    const pane=$('smFinishFaceSource');pane.hidden=value.phase==='empty';
    const source=value.source,c=value.choices,p=value.preview,locked=value.uncertain||['loading','previewing','confirming','cancelling','opening'].includes(value.phase);
    const dis=locked?' disabled':'',option=(list,selected)=>`<option value="">請選擇</option>`+list.map(([v,label])=>`<option value="${esc(v)}"${v===selected?' selected':''}>${esc(label)}</option>`).join('');
    const loop=(points,fixity,index,label)=>points.map((point,edge)=>{const next=points[(edge+1)%points.length];
      return `<label class="sm-edge">${esc(label)} e${edge}<small>${esc(point.join(','))}→${esc(next.join(','))}</small><select data-sm-sfc-fixity="${index}:${edge}" aria-label="${esc(label)} e${edge} fixity"${dis}>${option(PanelFillSpaceFace.FIXITY,fixity[edge])}</select></label>`;}).join('');
    const form=source&&c?`<div class="sm-source-summary"><strong>${esc(source.modelName)}／${esc(source.label)}</strong><span>保存模型 ${esc(source.modelId)} 的此版（輸入 ${esc(source.inputSha256.slice(0,12))}…、結果 ${esc(source.resultSha256.slice(0,12))}…）· 模型面 #${esc(source.faceKey.placementId)} · 使用朝向 ${source.orientation===-1?'−1':'+1'} · 用途：實際邊界</span><span>來源框架：${frameText(source.frame)}</span><small>外環 ${source.region.outline.length} 點、孔 ${source.region.holes.length} 個；由保存定義重建核對。</small></div>
      <label class="sm-field">新面名稱<input data-sm-sfc="name" value="${esc(c.name)}" maxlength="63"${dis}></label>
      <label class="sm-field">邊界分類<select data-sm-sfc="kind"${dis}>${option(PanelFillSpaceFace.KINDS,c.kind)}</select></label>
      <div class="sm-field-pair"><label class="sm-field">結構側 s<select data-sm-sfc="side"${dis}>${option([['1','+1（沿 +N）'],['-1','−1（沿 −N）']],c.side)}</select></label>
      <label class="sm-field">退縮距離 d（mm）<input data-sm-sfc="retreat" inputmode="numeric" autocomplete="off" placeholder="必填，可填 0" value="${esc(c.retreat)}"${dis}></label></div>
      <p class="sm-field-label">各邊 fixity（逐邊明選）</p><div class="sm-edge-list sm-fixity-list">${loop(source.region.outline,c.fixity.outline,0,'外環')}${source.region.holes.map((hole,h)=>loop(hole,c.fixity.holes[h],h+1,'孔 '+(h+1))).join('')}</div>
      <fieldset>${value.obstacles.length?`<legend class="sm-field-label">明選目前場景的 RC 障礙（未勾即空集合）</legend>${value.obstacles.map(o=>`<label class="sm-check"><input type="checkbox" data-sm-sfc-obstacle="${esc(o.ref)}"${c.obstacles.includes(o.ref)?' checked':''}${dis}>${esc(o.name)} · ${esc(o.ref)}</label>`).join('')}`:'<legend class="sm-field-label">RC 障礙：目前場景沒有柱或樑（空集合）</legend>'}</fieldset>`:'';
    const missing=value.missing.length?`<div class="sm-missing">${value.missing.map(m=>`<p>${esc(m)}</p>`).join('')}</div>`:'';
    const created=p?.created,result=p?`<div class="sm-confirm" data-sm-sfc-preview><p><strong>本次退縮：</strong>${p.retreat.distance?`沿 ${esc(p.retreat.n)} 的反方向退縮 ${esc(p.retreat.distance)} mm`:'d＝0，新面與來源面共面'}（s＝${p.retreat.structureSide===-1?'−1':'+1'}）。</p><p>來源框架：${frameText(p.sourceFrame)}</p><p>新面框架：${frameText(p.targetFrame)}</p>
      <p>將新建：邊界 #${esc(created.boundary.id)}（${esc(created.boundary.kind)}）、普通承載面 #${esc(created.placement.id)}、完成面 #${esc(created.finishSurface.id)}「${esc(created.finishSurface.name)}」· 障礙 ${created.finishSurface.obstacles.length?created.finishSurface.obstacles.map(esc).join('、'):'無'}。</p>
      <p>取值說明：取自模型 ${esc(p.provenance.modelId)} 此版、面 #${esc(p.provenance.faceKey.placementId)}；確認後新增一筆可復原歷史，之後不隨模型變動。</p></div>`:'';
    const buttons=source?(value.phase==='created'?`<button type="button" class="sm-button sm-primary" data-sm-finish-open${dis}>開啟已建立的完成面</button>`:
      ['opening','opened','unverified'].includes(value.phase)?'':`<button type="button" class="sm-button" data-sm-finish-preview${dis}>預覽新面</button><button type="button" class="sm-button sm-primary" data-sm-finish-confirm${value.phase!=='confirmable'||locked?' disabled':''}>確認建立（一筆歷史）</button>`):'';
    const active=pane.contains(document.activeElement)?document.activeElement:null,key=active&&(active.dataset.smSfc||active.dataset.smSfcFixity||active.dataset.smSfcObstacle);
    const caret=active?.tagName==='INPUT'&&active.type!=='checkbox'?[active.selectionStart,active.selectionEnd]:null;
    pane.innerHTML=`<p role="status">${esc(value.reason)}</p>${form}${missing}${result}<div class="sm-footer-actions">${buttons}<button type="button" class="sm-button" data-sm-finish-cancel${locked?' disabled':''}>返回面清單</button></div>`;
    const again=key?[...pane.querySelectorAll('[data-sm-sfc],[data-sm-sfc-fixity],[data-sm-sfc-obstacle]')].find(e=>(e.dataset.smSfc||e.dataset.smSfcFixity||e.dataset.smSfcObstacle)===key):null;
    if(again&&!again.disabled){again.focus({preventScroll:true});if(caret)again.setSelectionRange(...caret);}
    for(const button of $('smGeneratedFaces').querySelectorAll('[data-sm-finish-face]'))button.disabled=locked||!state.createdId||!!state.editing;
  }
  async function spaceFinishPost(path,body,receipt){
    const session=connection.session,requestId=receipt?crypto.randomUUID():null;
    try{
      const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion,
        ...(requestId?{'X-Geometry-Request-Id':requestId,'X-Geometry-Session':session,'X-Geometry-Ack':JSON.stringify([])}:{})},body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});
      checkApiSession(response);
      if(!session||session!==connection.session||response.headers.get('X-Geometry-Session')!==session)throw new Error('服務識別已改變；請重新載入後再核對。');
      const result=await response.json();
      if(!response.ok||!result||typeof result.ok!=='boolean')throw new Error('無法確認服務回應；請重新連線。');
      if(requestId)acknowledgedApiResults.add(requestId);
      return result;
    }catch(error){
      if(!requestId)throw error;
      // I52a: a lost preview reply is read back by the same operation id only.
      pendingApiResults.set(requestId,'space-finish-copy-preview '+requestId);pendingApiSessions.set(requestId,session);
      try{
        if(session!==connection.session)throw error;
        const result=await readApiReceipt(requestId,session);
        pendingApiResults.delete(requestId);pendingApiSessions.delete(requestId);acknowledgedApiResults.add(requestId);return result;
      }catch(_){
        connectionFailed('一次取值預覽結果尚未取得；重新連線將查本次回執，不重送。');
        throw Object.assign(new Error('預覽結果尚未取得。'),{uncertain:true});
      }
    }
  }
  function finishFaceController(){
    if(finishFaceEntry)return finishFaceEntry;
    finishFaceEntry=PanelFillSpaceFace.create({getRecord:finishFaceRecord,getState:finishFaceOperationState,
      assertEditable(){ReferenceWorkspace.assertEditable();if(ReferenceWorkspace.getEvidenceState().blocked)throw new Error('請先完成目前操作，再由空間面取值。');},
      read:body=>spaceFinishPost('/space-finish-copy/read',body,false),
      obstacles:()=>[...(oc.columns||[]).map(c=>({ref:'c'+c.id,name:c.name||'柱 '+c.id})),...(oc.beams||[]).map(b=>({ref:'b'+b.id,name:b.name||'樑 '+b.id}))],
      beginLease:()=>ReferenceWorkspace.beginTimberPreview('space-finish-copy'),releaseLease:lease=>ReferenceWorkspace.finishTimberPreview(lease),
      preview:body=>spaceFinishPost('/space-finish-copy/preview',body,true),
      prepareConfirmation:(lease,preview)=>ReferenceWorkspace.prepareSpaceFinishCopy(lease,preview),
      confirm:token=>apiRequest('space-finish-copy-confirm '+token),cancel:token=>apiRequest('space-finish-copy-cancel '+token),
      openCreated:openCreatedFinishFace,onChange:renderFinishFaceSource});
    return finishFaceEntry;
  }
  // Navigation only: the created D41 already holds its own frame, so the
  // finish form reads it from World; no model frame reaches a draft (562-2).
  async function openCreatedFinishFace(created,world){
    const pin=finishFaceOperationState(),record=finishFaceRecord();if(!record)return false;
    // D41a (公理層.md:877): historical target ids locate nothing by themselves;
    // only the World the confirm receipt produced may be navigated by them.
    if(!world||['context','session','projectId','contextToken','nativeRevision','undo','redo'].some(key=>pin[key]!==world[key])||pin.group!==null)return false;
    const signature=JSON.stringify(record),modelCurrent=()=>{
      const records=ReferenceWorkspace.getSpaceModels().filter(value=>value.id===record.id);
      return records.length===1&&JSON.stringify(records[0])===signature;
    };
    const sourceCurrent=()=>{const now=finishFaceOperationState();return modelCurrent()&&
      now.context===pin.context&&now.session===pin.session&&now.phase==='ready'&&now.frame===pin.frame&&
      now.projectId===pin.projectId&&now.contextToken===pin.contextToken&&now.projectRevision===pin.projectRevision&&
      now.nativeRevision===pin.nativeRevision&&now.undo===pin.undo&&now.redo===pin.redo&&now.group===null&&state.sequence===pin.view;};
    const beforeNavigation=()=>sourceCurrent()&&oc.navigationSequence===pin.navigation;
    await renderObjects({persistPositions:false,current:beforeNavigation});if(!beforeNavigation())return false;
    close();if(!sourceCurrent()||oc.navigationSequence!==pin.navigation)return false;
    const id=created.boundaryId,pending=enterFocus('face',id),focus=oc.focus,navigation=oc.navigationSequence;
    const current=()=>sourceCurrent()&&navigation===pin.navigation+1&&oc.navigationSequence===navigation&&oc.focus===focus&&focus?.t==='face'&&focus.id===id;
    await pending;if(!current()||oc.edit?.bid!==id)return false;
    fiShowTab('prop');const opened=await PanelFillWorkspace.open(id,null,null,{isCurrent:current});
    if(!current()||!opened)return false;
    if(innerWidth<=680)openPanel('right',$('workspaceToggleRight'));return true;
  }
  async function settleSpaceFinishCopy(command,result){
    if(!finishFaceEntry)return false;
    return finishFaceEntry.settle(command,result);
  }
  function clearSnapshotNavigation(){snapshotNavigation=null;state.viewer?.setSelectableRoots([]);state.viewer?.selectRoot(null);}
  function snapshotRecord(){
    if(!dialog.open||$('smMain').hidden||!state.readonly||state.editing||savedContext!==ReferenceWorkspace.context())return null;
    const records=ReferenceWorkspace.getSpaceModels().filter(m=>m.id===state.createdId);
    return records.length===1&&JSON.stringify(records[0])===state.recordSignature?records[0]:null;
  }
  function authorizeSnapshotSchedule(record,schedule,{isCurrent=()=>false}={}){
    if(!schedule){clearSnapshotNavigation();return false;}
    const current=snapshotRecord();
    if(!current||JSON.stringify(current)!==JSON.stringify(record)||!isCurrent()||schedule.modelId!==current.id)return false;
    snapshotNavigation={ids:new Set(schedule.ids),isCurrent};
    state.viewer.setSelectableRoots(current.input.timbers);
    return true;
  }
  function selectSnapshotTimber(id,focus=true){
    if(!snapshotRecord()||!snapshotNavigation?.isCurrent()||id!==null&&!snapshotNavigation.ids.has(id)){clearSnapshotNavigation();return false;}
    if(id!==null&&focus){$('smShowTimbers').checked=true;$('smShowWalls').checked=false;drawResult();}
    if(!state.viewer.selectRoot(id===null?null:{kind:'timber',id},focus))return false;
    window.dispatchEvent(new CustomEvent('space-model-timber-selected',{detail:{modelId:state.createdId,id,signature:state.recordSignature}}));
    if(focus){setTab('preview');$('smCanvas').scrollIntoView({block:'nearest'});}return true;
  }
  const dialog = document.createElement("dialog");
  dialog.id = "smWorkspace"; dialog.className = "sm-workspace";
  dialog.setAttribute("aria-labelledby", "smTitle");
  dialog.innerHTML = `
    <header class="sm-header"><div class="sm-brand"><span class="sm-mark" aria-hidden="true">▱</span><div><h1 id="smTitle">空間建模 <span id="smVersion">正在確認建模服務</span></h1></div></div><button id="smClose" class="sm-button sm-close" type="button" aria-label="返回畫布">返回畫布</button></header>
    <nav class="sm-source-actions" aria-label="選擇建模來源"><button id="smTryTimberFrame" class="sm-button" type="button">試用角材骨架範例</button><button id="smTryRectangle" class="sm-button" type="button">試用矩形範例</button><button id="smTryLShape" class="sm-button" type="button">試用 L 形範例</button><button id="smUseCurrent" class="sm-button" type="button">使用目前面</button><button id="smLibrary" class="sm-button sm-library-button" type="button">已建立空間 <span id="smModelCount" aria-live="polite">載入中</span></button></nav>
    <ol class="sm-steps" aria-label="建立空間的三個步驟"><li data-sm-step="1"><span>1</span><div><strong>選擇來源</strong><small>從平面輪廓或既有面開始</small></div></li><li data-sm-step="2"><span>2</span><div><strong>補齊幾何資料</strong><small>明確指定高度、邊界與厚度</small></div></li><li data-sm-step="3"><span>3</span><div><strong>預覽並建立</strong><small>核對各面，保存到專案</small></div></li></ol>
    <div class="sm-mobile-tabs" role="tablist" aria-label="建模工作區"><button id="smTabPreview" role="tab" aria-selected="true" type="button">3D 預覽</button><button id="smTabSetup" role="tab" aria-selected="false" type="button">設定與建立</button></div>
    <div id="smMain" class="sm-layout" data-tab="preview">
      <section class="sm-stage" aria-label="三維模型預覽"><div class="sm-stage-head"><div><p class="sm-eyebrow">模型預覽</p><h2 id="smPreviewTitle">讓平面，成為空間。</h2></div><span id="smResultBadge" class="sm-badge">尚未選取來源</span></div>
        <div class="sm-canvas-wrap"><canvas id="smCanvas" aria-label="空間三維預覽；拖曳旋轉，滾輪縮放"></canvas><div id="smWelcome" class="sm-welcome"><div class="sm-wire-cube" aria-hidden="true">◇</div><h2>先用現成範例，走一次完整流程</h2><p>輪廓、牆高與牆厚已填好。<br>預覽完成後，確認各面並按「建立空間」。</p><button id="smWelcomeTry" class="sm-button sm-primary" type="button">開始試用 4 × 3 m 房間 →</button><small>範例獨立預覽，不會改動畫布裡的面。</small></div></div>
        <div class="sm-view-tools"><div class="sm-view-segment" role="group" aria-label="預覽角度" aria-describedby="smGestureHelp"><button data-sm-view="iso" class="active" aria-pressed="true" type="button">立體</button><button data-sm-view="top" aria-pressed="false" type="button" title="由上往下，沿 −Z 看">俯視</button><button data-sm-view="bottom" aria-pressed="false" type="button" title="由下往上，沿 +Z 看">仰視</button><button data-sm-view="front" aria-pressed="false" type="button">正視</button><button id="smFit" type="button">置中</button></div><span class="sm-gesture">拖曳旋轉 · 滾輪縮放 · Shift 拖曳平移</span></div>
        <p id="smViewDirection" class="sm-view-direction">立體檢視。</p><div class="sm-display-options"><label><input id="smShowSpace" type="checkbox" checked>空間邊界</label><label><input id="smShowWalls" type="checkbox" checked>材料牆</label><label><input id="smShowTimbers" type="checkbox" checked>角材與拉伸件</label><label><input id="smShowRoof" type="checkbox">顯示頂面</label><small>頂面僅在檢視中隱藏，幾何仍保留。</small></div>
        <div class="sm-metrics"><div><span>空間體積</span><strong id="smVolume">—</strong><small>尚未扣除障礙物</small></div><div><span>扣除後淨空</span><strong id="smClearance">—</strong><small>只扣除明確選取的柱樑</small></div><div><span>材料牆體積</span><strong id="smWallVolume">—</strong><small>依指定厚度與外側方向</small></div><div><span>角材體積合計</span><strong id="smTimberVolume">—</strong><small>各支材料量，非布林聯集</small></div></div><button id="smMobileNext" class="sm-button sm-primary sm-mobile-next" type="button">下一步：設定與建立 →</button>
      </section>
      <aside class="sm-setup" aria-label="空間建模設定"><div class="sm-setup-scroll">
        <details class="sm-guide" open><summary>第一次使用？照這 3 步就能完成</summary><ol><li>點上方「試用角材骨架範例」，直接載入 z=2500、角材厚 33 mm、牆高 3000 mm 的模型。</li><li>查看 3D 預覽；可用「角材與拉伸件」開關獨立檢視。修改牆高、角材納入或邊界後，按「更新預覽」。</li><li>勾選核對面清單，按「建立空間」，再「保存專案」。之後從「已建立空間」重開。</li></ol><p>要用自己的圖：在畫布開啟一個已放置的面，再點面工具列的「建立空間」。先「設定平面投影」，明定俯視／仰視、輪廓內為淨空、牆在外側。圖面 z 是位置；牆底須另外填寫，牆高預設 3000 mm，可事後修改。</p></details>
        <section class="sm-section"><div class="sm-section-heading"><span>01</span><h2>來源與建模方式</h2></div><div id="smSourceSummary" class="sm-source-summary">尚未選擇來源，先試範例或使用目前面。</div><p id="smReconstructionEntry" class="sm-help" hidden></p><label id="smReconstructionSubsetWrap" class="sm-check" hidden><input id="smReconstructionSubset" type="checkbox"><span>只建立已定資料；仍有待補／待核對欄位，結果僅在本次範圍內成立。</span></label><p id="smReconstructionSummary" class="sm-help" hidden></p><p id="smIdentityNote" class="sm-help" hidden></p><button id="smActivateIdentity" class="sm-button" type="button" hidden>啟用物件身分追蹤</button><section id="smProjectionCallout" class="sm-projection-callout" hidden><div id="smProjectionSummary"></div><button id="smSetProjection" class="sm-button" type="button">設定平面投影</button></section><label class="sm-field">建模方式<select id="smMode"><option value="plan">由平面輪廓建立空間</option><option value="faces">組合已有的放置面</option></select></label><label id="smSourceSelectWrap" class="sm-field" hidden>來源放置面<select id="smSourceSelect"></select></label><label class="sm-field">空間名稱<input id="smModelName" maxlength="100" placeholder="例如：客廳空間" autocomplete="off"></label></section>
        <section id="smHeightEditPanel" class="sm-section sm-height-editor" hidden><div class="sm-section-heading"><span>02</span><h2>修改已建立空間</h2></div><p id="smHeightEditSummary" class="sm-help"></p><label class="sm-field">新牆高 <span>mm</span><input id="smEditHeight" type="number" min="1" step="1" inputmode="numeric" aria-describedby="smHeightEditSummary"></label><label id="smReleaseReconstructionWrap" class="sm-check" hidden><input id="smReleaseReconstruction" type="checkbox"><span>這次更新解除原房間高度核對；補資料保留，可一步復原模型與核對。</span></label><button id="smCurrentSourceUpdate" class="sm-button" type="button">採用現行來源…</button><button id="smCancelHeightEdit" class="sm-button" type="button">取消修改，保留原模型</button></section><fieldset id="smSettings" disabled><div id="smPlanSettings">
          <section class="sm-section"><div class="sm-section-heading"><span>02</span><h2>高度與空間邊界</h2></div><div class="sm-field-pair"><label class="sm-field">牆底標高 <span>mm</span><input id="smBottom" type="number" step="1" inputmode="numeric" placeholder="請明確填寫" aria-describedby="smBottomHelp"></label><label class="sm-field">牆高 <span>mm</span><input id="smHeight" type="number" min="1" step="1" inputmode="numeric" value="3000" placeholder="預設 3000"></label></div><p id="smBottomHelp" class="sm-help">牆底標高是牆開始的位置；若從 z=0 起請填 0，不能以圖面 z 代替。</p><p class="sm-help">牆高預設 3000 mm，建立前可改，建立後可從「已建立空間 → 修改模型」調整。牆頂 = 牆底 + 牆高；圖面 z 不代替牆底。</p><div id="smPlanOutline" class="sm-plan-outline" aria-label="來源輪廓及邊編號"></div><p id="smOutlineViewHelp" class="sm-help"></p><div class="sm-field-label">哪些外環邊形成空間邊界？</div><p class="sm-help">逐邊勾選，未勾選處保持開放。FREE 邊初始不選，請依實際用途決定。</p><div id="smEdges" class="sm-edge-list"></div><div class="sm-field-pair"><label class="sm-field">底面用途<select id="smFloor"><option value="">尚未指定（請先確認用途）</option><option value="boundary">實際邊界</option><option value="calculation-cap">僅作體積計算封口</option><option value="none">不建立</option></select></label><label class="sm-field">頂面用途<select id="smCeiling"><option value="">尚未指定（請先確認用途）</option><option value="boundary">實際邊界</option><option value="calculation-cap">僅作體積計算封口</option><option value="none">不建立</option></select></label></div><details id="smTimberSettings" class="sm-timber-settings" open><summary>一併納入</summary><label class="sm-check"><input id="smIncludeTimbers" type="checkbox" disabled aria-describedby="smTimberHelp"><span>一併納入來源角材（<b id="smTimberCount">0</b> 支）</span></label><p class="sm-help">納入此面及其面材骨架的已放置角材；清單顯示各支的實際承載面。保留真實尺寸、位置與方向，修改牆高不會搬移或拉伸角材。</p><div id="smTimberCandidateDetails" hidden><ul id="smTimberCandidates" class="sm-timber-list"></ul></div><div id="smTimberEmpty" class="sm-help" hidden>此放置面沒有已放置角材。可先建立空間，或返回面內工作區，在「構件 → 角材」完成放置再重新使用目前面。</div><button id="smBackToTimbers" class="sm-button" type="button" hidden>返回面內放置角材</button><div id="smProfileCandidates" class="sm-profile-candidates" role="group" aria-label="逐條明選拉伸件" aria-describedby="smTimberHelp"></div><p id="smProfileUnavailable" class="sm-profile-count"></p></details><div id="smHolesWrap" hidden><label class="sm-field">平面孔洞的用途<select id="smHoles" aria-describedby="smHolesHelp"><option value="none">尚未指定（請先確認用途）</option><option value="through">形成上下貫通孔</option></select></label><p id="smHolesHelp" class="sm-help">孔洞不自動當成門窗或柱。選擇貫通孔會明確生成孔邊內壁。</p></div></section>
          <section class="sm-section"><div class="sm-section-heading"><span>03</span><h2>材料牆 <small>選用</small></h2></div><label class="sm-check"><input id="smWallsEnabled" type="checkbox" checked><span>同時建立有厚度的牆</span></label><label class="sm-field">牆厚 <span>mm</span><input id="smThickness" type="number" value="100" min="1" step="1" inputmode="numeric"></label><p id="smWallThicknessHelp" class="sm-help">朝空間外側加厚，採方角接合，保留輪廓內的淨尺寸。100 mm 是可修改的工作預設。</p></section>
        </div><section id="smFaceSettings" class="sm-section" hidden><div class="sm-section-heading"><span>02</span><h2>明確選取空間的各個面</h2></div><p class="sm-help">只使用下方勾選的已有放置面。方向是相對該面法向的正負；封閉空間的方向須朝外。</p><div id="smFaceUses"></div></section>
        <details class="sm-obstacles"><summary>納入淨空計算的柱樑 <span id="smObstacleCount">0</span></summary><p class="sm-help">只扣除明確選取且幾何完整的障礙物，不自動加入附近物件。</p><div id="smObstacles"></div></details></fieldset>
        <section id="smPreviewDetails" class="sm-section" hidden><div class="sm-section-heading"><span>04</span><h2>核對預覽結果</h2></div><p id="smPreviewDescription" class="sm-help"></p><ul id="smGeneratedFaces" class="sm-face-summary"></ul><div id="smTimberReview" class="sm-timber-review"></div><div id="smTimberReviewList" class="sm-timber-list" hidden></div><div id="smProfileReview" class="sm-timber-review" hidden></div><div id="smProfileReviewList" class="sm-timber-list" hidden></div><div id="smMissing" class="sm-missing" hidden></div><label class="sm-check sm-confirm"><input id="smConfirmFaces" type="checkbox"><span>我已核對以上各面、朝向與用途</span></label></section>
      </div><footer class="sm-setup-footer"><div id="smStatus" class="sm-status" role="status" aria-live="polite">選一個範例即可開始，無須先畫圖。</div><button id="smReviewJump" class="sm-review-jump" type="button" hidden>查看面清單並確認 ↓</button><div class="sm-footer-actions"><button id="smPreview" class="sm-button" type="button" disabled>更新預覽</button><button id="smCreate" class="sm-button sm-primary" type="button" disabled>建立空間</button></div><div id="smCreatedActions" hidden><button id="smEditHeightButton" class="sm-button sm-edit-height-button" type="button" hidden>修改模型</button><div class="sm-export"><select id="smExportKind" aria-label="要匯出的模型"><option value="space">空間邊界</option><option value="volume">空間實體</option><option value="clearance">扣除後淨空</option><option value="walls">材料牆</option><option value="timbers">角材結構</option></select><button id="smExport" class="sm-button" type="button">匯出 .model.json</button></div><p>保存後可由「檔案 → 開啟 .gcanvas 專案」還原全部模型。</p></div></footer></aside>
    </div>
    <section id="smLibraryPanel" class="sm-library-panel" hidden><header><div><p class="sm-eyebrow">專案空間</p><h2>3D 模型庫</h2><p>模型保存在目前專案中；保存 .gcanvas 後可再次開啟。</p></div><button id="smBackToBuild" class="sm-button" type="button">返回建模</button></header><div id="smLibraryList"></div></section>`;
  document.body.append(dialog);
  // Keep the established controls and validation, while putting the common path
  // ahead of optional source choices and per-face configuration.
  function organizeSetup() {
    const header=dialog.querySelector('.sm-header');header.prepend($('smClose'));
    const examples=document.createElement('details');examples.id='smOtherExamples';examples.className='sm-other-examples';
    examples.innerHTML='<summary>其他範例</summary>';
    examples.append($('smTryTimberFrame'),$('smTryRectangle'),$('smTryLShape'));
    dialog.querySelector('.sm-source-actions').prepend(examples);
    // The single three-step trail carries numbering; section titles carry content.
    for(const number of dialog.querySelectorAll('.sm-section-heading > span'))number.remove();
    const sourceSection=$('smSourceSummary').closest('.sm-section');
    sourceSection.querySelector('h2').textContent='來源與名稱';
    const sourceAdvanced=document.createElement('details');sourceAdvanced.id='smSourceAdvanced';sourceAdvanced.className='sm-advanced';
    sourceAdvanced.innerHTML='<summary>其他建模方式與來源放置</summary>';
    sourceAdvanced.append($('smMode').parentElement,$('smSourceSelectWrap'));sourceSection.append(sourceAdvanced);
    const inline=document.createElement('div');inline.id='smInlineProjection';
    inline.innerHTML='<label class="sm-field">原圖觀看方向<select id="smProjectionView"><option value="top">俯視（從 +Z 往下看）</option><option value="bottom">仰視（從 −Z 往上看）</option></select></label><p id="smProjectionHelp" class="sm-help"></p><button id="smConfirmProjection" class="sm-button sm-primary" type="button">確認用途與觀看方向</button>';
    $('smProjectionCallout').insertBefore(inline,$('smSetProjection'));
    const common=$('smPlanSettings').firstElementChild;common.id='smCommonSettings';common.querySelector('h2').textContent='高度、材料與納入內容';
    const bottomShortcut=document.createElement('button');bottomShortcut.id='smBottomZero';bottomShortcut.className='sm-button sm-bottom-shortcut';bottomShortcut.type='button';bottomShortcut.textContent='牆底設為 0 mm';
    common.insertBefore(bottomShortcut,$('smBottomHelp'));
    $('smBottomHelp').textContent='牆底需另外指定；圖面 z 是原面的位置。牆頂＝牆底＋牆高。';
    const heightHelp = $('smBottomHelp').nextElementSibling;
    heightHelp.id='smHeightHelp'; heightHelp.textContent='空間建模的牆高預設 3000 mm，建立後仍可修改。「六面盒」另以 2500 mm 作為整盒預設高度；兩個入口的工作預設各自獨立，請依同一工程的尺寸調整。牆頂＝牆底＋牆高。';
    $('smHeight').setAttribute('aria-describedby', 'smHeightHelp');
    const boundary=document.createElement('details');boundary.id='smBoundaryAdvanced';boundary.className='sm-advanced';boundary.innerHTML='<summary>調整輪廓邊、底面與頂面</summary>';
    const outline=$('smPlanOutline'),outlineHelp=$('smOutlineViewHelp'),edgeLabel=outlineHelp.nextElementSibling,edgeHelp=edgeLabel.nextElementSibling,floorPair=$('smFloor').closest('.sm-field-pair');
    boundary.append(outline,outlineHelp,edgeLabel,edgeHelp,$('smEdges'),floorPair);
    const material=$('smWallsEnabled').closest('.sm-section');material.classList.add('sm-material-common');material.querySelector('.sm-section-heading').remove();
    material.querySelector('.sm-help').textContent='材料牆向外增加，保留室內淨尺寸；牆厚可修改。';
    const timber=$('smTimberSettings'),holes=$('smHolesWrap');
    const timberHelp=timber.querySelector('.sm-help');timberHelp.id='smTimberHelp';
    timberHelp.textContent='角材包含此面及其面材骨架，清單保留各支的實際承載面。已定位拉伸件均需逐條明選；未定位的沒有世界位置，不能納入。納入內容保留原尺寸、方向及位置，修改牆高不搬移。';
    const boundarySummary=document.createElement('p');boundarySummary.id='smBoundarySummary';boundarySummary.className='sm-boundary-summary';
    const boundaryWarning=document.createElement('p');boundaryWarning.id='smBoundaryWarning';boundaryWarning.className='sm-missing';boundaryWarning.hidden=true;
    common.append(material,timber,boundarySummary,boundaryWarning,holes,boundary);
    const guide=dialog.querySelector('.sm-guide');guide.open=false;guide.querySelector('summary').textContent='操作說明與幾何定義';
    guide.querySelector('ol').innerHTML='<li>使用自己的面時，在這裡確認平面投影用途與俯視／仰視；或選現成範例。</li><li>指定牆底，牆高預設 3000 mm、材料牆厚 100 mm。可修改設定及納入清單，再按「更新預覽」。</li><li>核對預覽及各面用途，在建立按鈕旁勾選確認、按「建立空間」，最後使用頂列的「保存」保存專案。</li>';
    guide.querySelector('p').textContent='圖面 z 是原面位置，不代替牆底或牆高。輪廓內代表室內淨空，材料牆向外加厚；FREE 邊及孔洞需明確核對。需要逐邊、底頂用途或另一種建模方式時，可展開對應設定。';
    dialog.querySelector('.sm-setup-scroll').append(guide);
    const review=$('smPreviewDetails'),heading=review.querySelector('.sm-section-heading'),details=document.createElement('details');details.id='smReviewFaces';details.className='sm-advanced sm-review-faces';
    const summary=document.createElement('summary');summary.textContent='各面、朝向與用途清單';details.append(summary);heading.remove();
    const confirm=$('smConfirmFaces').closest('label');confirm.querySelector('span').textContent='我已核對各面、朝向與用途';
    const commit=document.createElement('section');commit.id='smCommitReview';commit.hidden=true;commit.setAttribute('aria-label','確認預覽並建立');
    commit.innerHTML='<p id="smCommitSummary" class="sm-commit-summary"></p>';
    commit.append($('smReviewJump'),confirm);$('smStatus').before(commit);
    for(const child of [...review.children])details.append(child);review.append(details);
    const saveNotice=document.createElement('p');saveNotice.id='smSaveNotice';saveNotice.className='sm-save-notice';saveNotice.textContent='已加入目前專案。還需要保存 .gcanvas 檔案，才能在下次開啟。';$('smCreatedActions').prepend(saveNotice);
    // 🔒 UI 減重 2026-09-29: definitions that do not depend on the current state
    // move into the collapsed 「操作說明與幾何定義」; ids, live text updates and
    // aria-describedby links stay valid (I8a-style state lines stay resident).
    const notes=document.createElement('div');notes.id='smGuideNotes';
    const reopenNote=[...$('smCreatedActions').children].find(e=>e.tagName==='P'&&e.id!=='smSaveNotice');
    const roofNote=dialog.querySelector('.sm-display-options small');
    notes.append($('smBottomHelp'),$('smHeightHelp'),$('smWallThicknessHelp'),timberHelp,$('smHolesHelp'),reopenNote,roofNote);
    // Resident text counts whatever its class. The gesture hint, the metric
    // definitions, the reason for the identity offer and the timber-review
    // caveats are definitions as well; the readings they describe stay put.
    const noteLine=(id,text)=>{const p=document.createElement('p');p.id=id;p.className='sm-help';p.textContent=text;return p;};
    const gesture=dialog.querySelector('.sm-gesture');gesture.remove();
    const metrics=[...dialog.querySelectorAll('.sm-metrics > div')].map(tile=>{const note=tile.querySelector('small');tile.title=note.textContent;note.remove();return tile.querySelector('span').textContent+'：'+tile.title;});
    notes.append($('smIdentityNote'),noteLine('smGestureHelp','3D 預覽：'+gesture.textContent+'。切換視角只改視角，不改幾何。'),noteLine('smMetricHelp','讀數定義——'+metrics.join('；')+'。空間體積、扣除後淨空與材料量分別呈現。'),
      noteLine('smTimberReviewHelp','納入的角材各自保留原位置及尺寸，不會變成空間殼或自動扣除淨空；已保存模型不會自動補入來源中其他角材。納入的拉伸件材料量不含角材與牆；參考包絡不計材料，原位置不隨牆高改變。未檢查碰撞、貼合或包含。'));
    $('smActivateIdentity').setAttribute('aria-describedby','smIdentityNote');$('smCanvas').setAttribute('aria-describedby','smGestureHelp');
    $('smTimberReview').setAttribute('aria-describedby','smTimberReviewHelp');$('smProfileReview').setAttribute('aria-describedby','smTimberReviewHelp');$('smPreviewDescription').setAttribute('aria-describedby','smMetricHelp');
    guide.querySelector('p').textContent+='由保存空間面建立獨立完成面時，新面框架 O_t＝O_s−d·n（n＝s·N），U／V／N 與外環、孔環不變；新面是獨立定義，不隨模型變動，也不改動模型。';
    guide.append(notes);
  }
  organizeSetup();
  function organizeHeightViewport() {
    // R123H_MODEL_DOCK: move the original nodes, including their IDs and state.
    // Navigation stays outside #smMain: setup hides the stage on mobile and
    // the library hides #smMain, but both must retain their existing exits.
    const dock=document.createElement('aside');dock.id='smHeightDock';
    dock.setAttribute('aria-label','模型檢視與來源');
    const navigation=document.createElement('div');navigation.className='sm-height-navigation';
    navigation.append(dialog.querySelector('.sm-source-actions'),dialog.querySelector('.sm-steps'));
    const view=document.createElement('div');view.id='smHeightView';
    for(const selector of ['.sm-stage-head','#smWelcome','.sm-view-tools','#smViewDirection','.sm-display-options','.sm-metrics','#smMobileNext'])view.append(dialog.querySelector(selector));
    dock.append(dialog.querySelector('.sm-mobile-tabs'),navigation,view);dialog.append(dock);
  }
  organizeHeightViewport();
  let capabilitiesPromise=null, supportsTimbers=null, supportsProfileRuns=null, supportsEngineering=false;
  function probeCapabilities() {
    if(capabilitiesPromise)return capabilitiesPromise;
    capabilitiesPromise=fetch("/model/capabilities",{cache:"no-store"}).then(async response=>{if(!response.ok)throw new Error("服務版本無法確認");return response.json();}).then(data=>{
      supportsEngineering=data.release==='engineering-spec-v1-20260928' && Array.isArray(data.capabilities) && data.capabilities.includes('engineering-spec/1');
      supportsTimbers=Array.isArray(data.space_preview_schemas)&&data.space_preview_schemas.includes("geometry-space-preview/2");
      supportsProfileRuns=Array.isArray(data.space_preview_schemas)&&data.space_preview_schemas.includes("geometry-space-preview/3");return supportsTimbers;
    }).catch(()=>{supportsTimbers=false;supportsProfileRuns=false;return false;}).then(supported=>{
      const label=supportsEngineering?'工程規格版 2026.09.28':supported?"角材結構建模版":"服務待更新：角材功能未啟用";
      $("smVersion").textContent=supported?'':label;$("smVersion").hidden=supported;
      for(const badge of document.querySelectorAll(".space-model-release")){badge.textContent=supported?'空間建模':label;badge.title=label;}
      if(!supported)dialog.querySelector(".sm-guide li").textContent="此服務尚未啟用角材結構。請用本次交付網址或啟動腳本開新版；現有服務仍可試用矩形或 L 形空間。";
      return supported;
    });
    return capabilitiesPromise;
  }
  async function requireTimberCapability() {if(!await probeCapabilities())throw new Error("目前服務尚未啟用角材結構建模。請使用本次交付的網址或啟動腳本開啟新版；若只要建立空間，可明確取消「一併納入此面角材」後再預覽。");}

  async function requireProfileRunCapability() {
    await probeCapabilities();
    if(!supportsProfileRuns)throw new Error("目前服務尚未啟用拉伸件併入空間。請使用新版服務再預覽；這次明選清單不會自動略過。");
  }

  function message(text, kind = "") { $("smStatus").textContent = text; $("smStatus").dataset.kind = kind; }
  function contextId() { return ReferenceWorkspace.context().id; }
  function sourceHistoryToken() {const h=ReferenceWorkspace.history;return h?{frame:h.frame,undo:h.undo.at(-1),redo:h.redo.at(-1),group:h.group}:null;}
  function sameSourceHistory(token) {const now=sourceHistoryToken();return token===null||!!now&&token.frame===now.frame&&token.undo===now.undo&&token.redo===now.redo&&token.group===now.group;}
  function faceKey(bid) {return ReferenceWorkspace.history?.frame.ids.get(bid);}
  function sourceSignature(source) {return JSON.stringify([source.boundary_id,source.placement_id,source.frame,source.loops,source.projection]);}
  function rememberDraft() {
    const source=state.source;
    if(!source||source.kind!=="scene"||state.reconstruction||state.readonly||state.editing||state.createdId)return;
    if(source.context_id!==contextId()||source.face_key!==faceKey(source.boundary_id)||!sameSourceHistory(source.history_token)){draft=null;return;}
    const controls=[...dialog.querySelectorAll('#smSettings input,#smSettings select,#smMode,#smModelName,#smProjectionView')];
    draft={context_id:source.context_id,face_key:source.face_key,history_token:source.history_token,signature:sourceSignature(source),base_scene:source.base_scene,
      controls:controls.map(el=>({selector:el.id?'#'+el.id:el.dataset.smProfileRun!=null?`[data-sm-profile-run="${el.dataset.smProfileRun}"]`:el.dataset.smEdge!=null?`[data-sm-edge="${el.dataset.smEdge}"]`:el.dataset.smObstacle?`[data-sm-obstacle="${el.dataset.smObstacle}"][value="${el.value}"]`:el.dataset.smFace!=null?`[data-sm-face="${el.dataset.smFace}"]`:el.dataset.smOrientation!=null?`[data-sm-orientation="${el.dataset.smOrientation}"]`:el.dataset.smPurpose!=null?`[data-sm-purpose="${el.dataset.smPurpose}"]`:null,value:el.value,checked:el.checked})).filter(item=>item.selector)};
  }
  function restoreDraft(source) {
    if(!draft)return false;
    const saved=draft;draft=null;
    if(source.kind!=="scene"||saved.context_id!==source.context_id||saved.face_key!==source.face_key||saved.base_scene!==source.base_scene||saved.signature!==sourceSignature(source)||!sameSourceHistory(saved.history_token))return false;
    for(const item of saved.controls){const el=dialog.querySelector(item.selector);if(!el)continue;if(el.type==='checkbox')el.checked=item.checked;else el.value=item.value;}
    $('smObstacleCount').textContent=String(dialog.querySelectorAll('[data-sm-obstacle]:checked').length);
    toggleMode(false);$('smConfirmFaces').checked=false;state.previewRevision=-1;updateActions();return true;
  }
  function cancelProjectionConfirmation() {state.projectionSequence++;if(state.projectionPending){state.projectionPending=false;updateActions();}}
  function onlyProjectionChanged(source) {
    const h=ReferenceWorkspace.history,token=source.history_token,entry=h?.undo.at(-1);
    if(!token||!h||h.frame!==token.frame||h.group||token.group||entry===token.undo||entry?.kind!=="local")return false;
    // Permit one metadata append from the captured source, never rebase over an
    // intervening edit or undo/redo even when its resulting scene text is equal.
    if(token.undo?h.undo.at(-2)!==token.undo:h.undo.length!==1)return false;
    const previous=entry.faceProjections?.get(entry.ids.get(source.boundary_id))?.find(item=>item.placement_id===source.placement_id)?.projection||null;
    return JSON.stringify(previous)===JSON.stringify(source.projection);
  }
  function assertSourceHistory() {if(!state.editing&&state.source?.kind==="scene"&&!sameSourceHistory(state.source.history_token))throw new Error("來源讀取後已有編輯、復原或重做。請重新「使用目前面」取得一致的來源與納入清單，再更新預覽。");}
  // Other face tools may need to reveal the underlying placement editor.
  // Closing owns presentation only; saved models and the core scene stay intact.
  function cancelSourceLoad() {
    if(!["loading","previewing","creating"].includes(state.phase))return;
    state.controller?.abort();state.sequence++;state.phase=state.source?"ready":"empty";state.previewRevision=-1;$("smConfirmFaces").checked=false;
    $("smResultBadge").textContent="建模操作已取消";updateActions();
  }
  function close() { libraryLease=null;viewerOpenSequence++;clearSnapshotNavigation();rememberDraft();cancelProjectionConfirmation();cancelSourceLoad();if(dialog.open)dialog.close();WorkspaceShell.detach(dialog); }
  function setTab(tab) { $("smMain").dataset.tab = tab; for (const [id, key] of [["smTabPreview", "preview"], ["smTabSetup", "setup"]]) $(id).setAttribute("aria-selected", String(tab === key)); }
  function viewChanged(viewState) {
    for(const button of dialog.querySelectorAll("[data-sm-view]")){const active=button.dataset.smView===viewState.view;button.classList.toggle("active",active);button.setAttribute("aria-pressed",String(active));}
    $("smViewDirection").textContent=({top:"俯視：沿 −Z 看，來源 U 軸朝右。",bottom:"仰視：沿 +Z 看，來源 U 軸朝右。",front:"正視：沿 +Y 看，+Z 朝上。"}[viewState.view]||"立體檢視。");
  }
  function loadViewer() {
    if (window.GeometryModelViewer?.create) return Promise.resolve();
    if (viewerLoad) return viewerLoad;
    // The ordinary scripts are ordered. A failed resource load must not turn a
    // later user action into an unhandled ReferenceError; retry that same asset.
    viewerLoad = new Promise((resolve, reject) => {
      const script = document.createElement("script"); script.src = "model-viewer.js";
      const finish = error => { clearTimeout(timer); script.onload = script.onerror = null; script.remove(); error ? reject(error) : resolve(); };
      const timer = setTimeout(() => finish(new Error("3D 檢視器載入逾時。請再按一次原操作重試。")), 15000);
      script.onload = () => finish(window.GeometryModelViewer?.create ? null : new Error("3D 檢視器未能啟動。請重新整理頁面後重試。"));
      script.onerror = () => finish(new Error("3D 檢視器載入失敗。請確認服務連線，再按一次原操作重試。"));
      document.head.append(script);
    }).finally(() => { viewerLoad = null; });
    return viewerLoad;
  }
  function libraryHistoryState() {
    const visible = dialog.open && !$('smLibraryPanel').hidden;
    const operation = ReferenceWorkspace.getModelOperationState?.(), evidence = ReferenceWorkspace.getEvidenceState?.();
    const project = ReferenceWorkspace.getProjectInfo?.();
    const remembered = !!draft && draft.context_id === contextId() && sameSourceHistory(draft.history_token) &&
      [...ReferenceWorkspace.history.frame.ids.values()].includes(draft.face_key);
    const pendingDraft = !!(remembered || window.RoomCollectionWorkspace?.hasWork || window.RoomOutlineWorkspace?.hasWork || window.ParameterUI?.pending ||
      fe.draft?.pts?.length || fe.ulCalib || fe.ulDrag || fe.work || fe.op);
    // A removed saved model is stale, not an unpublished model-building draft.
    const building = !!state.source && !state.readonly && !state.createdId && state.phase !== 'stale' &&
      (state.source.kind !== 'scene' || state.source.context_id === contextId() &&
        state.source.face_key === faceKey(state.source.boundary_id) && sameSourceHistory(state.source.history_token));
    const staleOwner = !libraryLease || libraryLease.context !== ReferenceWorkspace.context() || libraryLease.frame !== operation?.frame ||
      libraryLease.contextToken !== operation?.contextToken || libraryLease.session !== evidence?.session;
    const blocked = staleOwner || !operation || !evidence || operation.blocked || evidence.blocked || project?.editingBlocked || pendingDraft || building ||
      state.viewerLoading || state.projectionPending || !!state.editing || ['loading','previewing','creating'].includes(state.phase) ||
      [...document.querySelectorAll('dialog[open]')].some(other => other !== dialog);
    const owner = operation && evidence ? JSON.stringify([operation.contextToken, operation.frame, operation.revision, operation.undo, operation.redo,
      evidence.contextToken, evidence.session, evidence.nativeRevision]) : null;
    return {visible, blocked:!!blocked, owner, undo:!!ReferenceWorkspace.history?.undo.length, redo:!!ReferenceWorkspace.history?.redo.length,
      reason:'目前操作或草稿尚未完成，或專案僅供查看；請先完成原操作，再復原或重做。'};
  }
  function captureLibraryLease() {
    const operation = ReferenceWorkspace.getModelOperationState?.(), evidence = ReferenceWorkspace.getEvidenceState?.();
    return operation && evidence ? {context:ReferenceWorkspace.context(), frame:operation.frame, contextToken:operation.contextToken, session:evidence.session} : null;
  }
  async function runLibraryHistory(verb, owner) {
    const current = libraryHistoryState(), lease = libraryLease;
    if (!['undo','redo'].includes(verb) || !current.visible || current.blocked || !current[verb] || current.owner !== owner)
      throw new Error('目前專案或操作已改變，未執行復原或重做。');
    const history = ReferenceWorkspace.history, reverse = verb === 'undo' ? 'redo' : 'undo';
    const from = history[verb], to = history[reverse], beforeFrom = from.slice(), beforeTo = to.slice();
    const target = beforeFrom.at(-1), targetContext = target?.context, frame = history.frame, limit = history.limit;
    const kind = target?.kind || 'core', action = target?.action || null;
    if (!targetContext || frame.context !== lease.context || !Number.isInteger(limit) || limit < 1)
      throw new Error('目前歷史目標無法確認，未執行復原或重做。');
    await doUndoRedo(verb);
    // Follow only the one pinned history target, including a project-switch undo.
    // Closing/reopening, a different session or another step never renews this lease.
    if (libraryLease === lease && dialog.open && !$('smLibraryPanel').hidden) {
      const next = captureLibraryLease(), returned = to.at(-1);
      const same = (a, b) => a.length === b.length && a.every((entry, index) => entry === b[index]);
      const retained = beforeTo.slice(Math.max(0, beforeTo.length + 1 - limit));
      if (ReferenceWorkspace.history === history && history.limit === limit && !history.group &&
          history[verb] === from && history[reverse] === to && history.frame !== frame &&
          history.frame.context === targetContext && next?.context === targetContext && next.session === lease.session &&
          ReferenceWorkspace.getEvidenceState?.().blocked === false && same(from, beforeFrom.slice(0, -1)) &&
          to.length === Math.min(beforeTo.length + 1, limit) && same(to.slice(0, -1), retained) &&
          returned?.context === lease.context && returned.kind === kind && returned.action === action &&
          !beforeFrom.includes(returned) && !beforeTo.includes(returned)) libraryLease = next;
    }
  }
  function libraryActionAllowed(action = 'remove') {
    const current = libraryHistoryState();
    const running = WorkspaceShell.historyBusy(dialog) || ReferenceWorkspace.busy || oc.busy;
    // Viewing an existing saved model remains available in read-only projects.
    if (current.visible && !running && (action !== 'remove' || !current.blocked)) return true;
    toast(current.reason); return false;
  }
  function syncLibraryActions() {
    const current = libraryHistoryState(), running = WorkspaceShell.historyBusy(dialog) || ReferenceWorkspace.busy || oc.busy;
    for (const button of $('smLibraryList').querySelectorAll('button')) button.disabled = !!(running || button.hasAttribute('data-sm-remove-model') && current.blocked);
  }
  function syncIdentityOffer() {
    const note = $("smIdentityNote"), button = $("smActivateIdentity");
    if (!note || !button) return;
    const showOffer = state.ledgerKnown === true && state.ledgerActive !== true;
    note.hidden = !showOffer;
    button.hidden = !showOffer;
    if (showOffer) button.title = note.textContent = "啟用物件身分追蹤後，日後可證明來源延續";
  }
  async function refreshLedgerOffer() {
    try {
      const read = await api("identity-read");
      state.ledgerKnown = read?.ok === true;
      state.ledgerActive = read?.ok === true && read.active === true;
    } catch (_) {
      state.ledgerKnown = false;
      state.ledgerActive = false;
    }
    syncIdentityOffer();
  }
  /* Activating the ledger appends one core undo step but leaves the
     de-identified scene unchanged. Re-pin the scene source only when it was
     current immediately before and exactly that one step was added; any other
     edit, undo/redo or concurrent native change keeps the source stale. */
  function captureActivationPin() {
    const source = state.source, history = ReferenceWorkspace.history, native = ReferenceWorkspace.getEvidenceState?.();
    if (source?.kind !== "scene" || !source.history_token || !history || !native || native.blocked || !Number.isSafeInteger(native.nativeRevision)) return null;
    if (source.context_id !== contextId() || source.face_key !== faceKey(source.boundary_id) || !sameSourceHistory(source.history_token)) return null;
    return {source, token: sourceHistoryToken(), undoLength: history.undo.length, nativeRevision: native.nativeRevision};
  }
  async function repinAfterActivation(pin, line) {
    const {source, token} = pin, h = ReferenceWorkspace.history, recorded = !sameSourceHistory(source.history_token);
    if (line.before_revision !== pin.nativeRevision || line.revision !== pin.nativeRevision + 1) return false;
    // ContextHistory keeps at most `limit` steps and drops the oldest on push, so
    // one append at capacity leaves the length unchanged (PR #376 review M1).
    const limit = Number.isSafeInteger(h?.limit) && h.limit > 1 ? h.limit : Infinity;
    if (recorded && (line.history_changed !== true || !h || h.frame !== token.frame || h.group !== token.group || h.redo.length ||
      h.undo.length !== Math.min(pin.undoLength + 1, limit) || h.undo.at(-2) !== token.undo)) return false;
    const next = sourceHistoryToken();
    let dump, profiles;
    try { dump = await api("dump-deidentified"); profiles = await api("section-profile-read"); } catch (_) { return false; }
    if (state.source !== source || source.context_id !== contextId() || source.face_key !== faceKey(source.boundary_id) ||
      !sameSourceHistory(next) || !dump?.ok || dump.text !== source.base_scene ||
      !profiles?.ok || profiles.revision !== line.revision || dump.revision !== line.revision) return false;
    if (recorded) source.history_token = next;
    source.profileRevision = profiles.revision;
    return true;
  }
  async function activateIdentity() {
    if (state.phase === "creating" || state.phase === "previewing") {
      message("請等這次處理結束，再啟用物件身分追蹤。", "warning");
      return;
    }
    let read;
    try { read = await api("identity-read"); }
    catch (error) { message(error.message, "error"); return; }
    if (!read?.ok) { message(read?.error || "無法讀取身分帳。", "error"); return; }
    if (read.active) { state.ledgerKnown = true; state.ledgerActive = true; syncIdentityOffer(); return; }
    const hadPreview = state.result && state.previewRevision === state.revision;
    const pin = captureActivationPin();
    let line;
    try { line = await api("line identity-ledger activate"); }
    catch (error) { message(error.message, "error"); return; }
    if (!line?.ok) { message(line?.error || "未能啟用物件身分追蹤。", "error"); return; }
    state.ledgerKnown = true;
    state.ledgerActive = true;
    syncIdentityOffer();
    if (pin && !await repinAfterActivation(pin, line)) {
      state.previewRevision = -1;
      state.phase = "ready";
      message("已啟用物件身分追蹤。來源讀取後另有變更，請重新「使用目前面」再預覽。", "warning");
      updateActions();
      return;
    }
    if (hadPreview) {
      state.previewRevision = -1;
      state.phase = "ready";
      message("已啟用物件身分追蹤。這次預覽已過期，請重新預覽。", "warning");
      updateActions();
      return;
    }
    message("已啟用物件身分追蹤。重新預覽後建立的模型才會帶來源身分。", "success");
    updateActions();
  }
  function creationOwner() {
    const context=ReferenceWorkspace.context(), model=ReferenceWorkspace.getModelOperationState(), evidence=ReferenceWorkspace.getEvidenceState();
    if (!context || !model || !evidence || model.blocked || evidence.blocked) throw new Error("目前專案尚不能建立模型，請完成原操作後重新預覽。");
    return {context,model,evidence};
  }
  function assertReconstructionEntry(checkControls=false,input=null) {
    const entry=state.reconstruction;if(!entry)return null;
    const operation=ReferenceWorkspace.getModelOperationState(),value=ReferenceWorkspace.readFeatureAttachment(GeometryReconstructionData.KIND);
    if(ReferenceWorkspace.context()!==entry.context||operation.blocked||operation.frame!==entry.frame||operation.contextToken!==entry.contextToken)
      throw new Error('補資料的專案或歷史已變更，請返回重新明選高度紀錄。');
    const record=value?.records.find(record=>record.id===entry.recordId),plan=GeometryReconstructionData.plan(value,entry.recordId);
    if(!record||GeometryReconstructionData.canonical({revision:record.revision,fields:record.fields})!==entry.signature||GeometryReconstructionData.canonical(plan)!==GeometryReconstructionData.canonical(entry.plan))
      throw new Error('明選的高度原文、基準或確認已變更，請返回補資料重新核對。');
    if(checkControls&&($('smMode').value!=='plan'||String($('smBottom').value)!==String(plan.bottom)||String($('smHeight').value)!==String(plan.height)||
        $('smWallsEnabled').checked!==(plan.wallThickness!==null)||String($('smThickness').value)!==(plan.wallThickness===null?'':String(plan.wallThickness))))
      throw new Error('建模供值與已確認高度不相符，未採用；請返回補資料修正並重新確認。');
    if(checkControls&&plan.completeness==='defined-subset'&&!$('smReconstructionSubset').checked)
      throw new Error('請明選「只建立已定資料」，逐項核對未納入的欄位；不會把待補資料標為全部已核對。');
    if(checkControls&&['smFloor','smCeiling'].some(id=>!['boundary','calculation-cap','none'].includes($(id).value)))
      throw new Error('請明確指定底面與頂面用途；未指定不等於不建立。');
    if(input&&(input.mode!=='plan'||input.settings.bottom!==plan.bottom||input.settings.height!==plan.height||input.settings.wall_thickness!==plan.wallThickness))
      throw new Error('預覽不是這份已確認高度的供值，未建立模型。');
    return plan;
  }
  function syncReconstructionControls() {
    const adopted=!!state.reconstruction;
    for(const id of ['smBottom','smHeight','smWallsEnabled','smMode','smBottomZero'])$(id).disabled=adopted;
    $('smThickness').disabled=adopted||!$('smWallsEnabled').checked;
    $('smReconstructionEntry').hidden=!adopted;
    const plan=state.reconstruction?.plan,labels={top:'頂高',wallThickness:'牆厚'},reasons={'missing-value':'缺值','invalid-value':'非法值','needs-review':'需複核'};
    const omissions=(plan?.omitted||[]).map(item=>`${labels[item.field]}：${reasons[item.reason]}`).join('；');
    $('smReconstructionSubsetWrap').hidden=!adopted||plan?.completeness!=='defined-subset';
    $('smReconstructionSubset').disabled=!!state.readonly||['loading','creating','previewing'].includes(state.phase);
    $('smReconstructionEntry').textContent=adopted?`本次明選 1 筆房間資料。底高、高度與選用牆厚供值在此唯讀；頂高僅作人工核對。${omissions?'未納入：'+omissions+'。':'四欄已確認；只代表本次明選範圍。'}修改供值請返回補資料重新確認；輪廓邊與底頂用途另須明選。`:'';
    $('smHeightHelp').textContent=adopted?'這個入口只採用明選的確認值，不代填高度。沒有圖面或現場量測證據的人工輸入，不會被標為量測結果。':'空間建模的牆高預設 3000 mm，建立後仍可修改。「六面盒」另以 2500 mm 作為整盒預設高度；兩個入口的工作預設各自獨立，請依同一工程的尺寸調整。牆頂＝牆底＋牆高。';
    $('smWallThicknessHelp').textContent=adopted?'只有明選且有效確認的牆厚才建立材料牆；未填牆厚就保留缺值，不代填工作預設。':'朝空間外側加厚，採方角接合，保留輪廓內的淨尺寸。100 mm 是可修改的工作預設。';
  }
  async function openReconstruction(recordId,placementId) {
    if(placementId===null||placementId===undefined||!Number.isInteger(Number(placementId))||Number(placementId)<0||Number(placementId)>4294967295)
      throw new Error('請明選一個已放置的面；未定位底圖仍可保留高度資料。');
    const value=ReferenceWorkspace.readFeatureAttachment(GeometryReconstructionData.KIND),plan=GeometryReconstructionData.plan(value,recordId),record=value.records.find(record=>record.id===recordId),owner=creationOwner();
    const entry={recordId,plan:copy(plan),signature:GeometryReconstructionData.canonical({revision:record.revision,fields:record.fields}),context:owner.context,frame:owner.model.frame,contextToken:owner.model.contextToken};
    return openCurrentFace(Number(placementId),entry);
  }
  function assertCreationOwner(owner, revision=null) {
    const now=creationOwner();
    if (now.context!==owner.context || ['context','frame','revision','contextToken','undo','redo','group'].some(key=>now.model[key]!==owner.model[key]) ||
        ['contextToken','revision','session','undo','redo'].some(key=>now.evidence[key]!==owner.evidence[key]) ||
        revision!==null && now.evidence.nativeRevision!==revision) throw new Error("專案、來源或工作階段已變更，未建立模型；請重新預覽。");
  }
  function creationPin(dump, source) {
    if (dump?.ok!==true || dump.text!==source || !Number.isSafeInteger(dump.revision) || dump.revision<0 ||
        typeof dump.definition_sha256!=='string' || !/^[a-f0-9]{64}$/.test(dump.definition_sha256)) throw new Error("來源場景已修改或版本無法核對，請重新「使用目前面」並更新預覽。");
    return {scene:dump.text,revision:dump.revision,fingerprint:dump.definition_sha256};
  }
  async function attachSourceIdentity(record, owner, pin) {
    if (record.source?.kind !== "scene") return;
    if (!globalThis.IdentityLedger || !globalThis.SourceInspector) throw new Error("來源身分模組尚未載入，未建立模型。");
    const read=await api("identity-read");
    assertCreationOwner(owner,pin.revision);
    if (read?.ok!==true || typeof read.active!=='boolean') throw new Error("無法確認身分帳，未建立模型。");
    if (read.active) {
      const data=await api("source-inspect");
      assertCreationOwner(owner,pin.revision);
      if (data?.live!==true || data.complete!==true || data.revision!==pin.revision || data.sourceFingerprint!==pin.fingerprint ||
          data.identityLedger?.schema!=='identity-ledger/1' || data.identityLedger.active!==true) throw new Error("來源版本或身分帳已變更，請重新預覽。");
      const graph=SourceInspector.index(data), normalized=String(record.input.base_scene).replace(/\r\n/g,"\n");
      if (IdentityLedger.deidentifiedBase(normalized)!==normalized) throw new Error("來源基準仍含身分記號，未建立模型。");
      record.sourceIdentity=IdentityLedger.buildSourceIdentity({...record.input,boundary_id:record.source.boundary_id},graph.nodes);
    }
    // Even an inactive read must be bracketed: activation itself expires this
    // preview. Never turn a failed or stale read into a legacy model silently.
    const final=creationPin(await api("dump-deidentified"),pin.scene);
    assertCreationOwner(owner,pin.revision);
    if (final.revision!==pin.revision || final.fingerprint!==pin.fingerprint) throw new Error("讀取身分期間來源已改變，未建立模型；請重新預覽。");
    GeometryProject.validateSpaceModel(record);
  }
  function show(resume) {
    if (!dialog.open) dialog.showModal();
    void refreshLedgerOffer();
    WorkspaceShell.attach(dialog, {saveBlocked:()=>state.viewerLoading || state.projectionPending || ['loading','previewing','creating'].includes(state.phase),
      saveReason:()=> '正在處理空間變更，完成後即可保存。', onProjectState:updateActions,
      history:{state:libraryHistoryState, run:runLibraryHistory, onError:error=>toast(error.message || '無法復原或重做。')}});
    if (!window.GeometryModelViewer?.create) {
      const sequence = ++viewerOpenSequence, sourceContextId = contextId();
      state.viewerLoading = true; message("正在載入 3D 檢視器…"); $("smResultBadge").textContent = "檢視器載入中"; updateActions();
      loadViewer().then(() => {
        if (sequence !== viewerOpenSequence) return;
        state.viewerLoading = false;
        if (!dialog.open) return;
        if (sourceContextId !== contextId()) { message("載入期間專案已切換，請重新選擇建模來源。", "warning"); updateActions(); return; }
        return resume?.();
      }).catch(error => {
        if (sequence !== viewerOpenSequence) return;
        state.viewerLoading = false; $("smResultBadge").textContent = "檢視器尚未就緒"; message(error.message, "error"); updateActions();
      });
      return false;
    }
    state.viewerLoading = false;
    try { if (!state.viewer) state.viewer = window.GeometryModelViewer.create($("smCanvas"), { emptyText: "", background: "#edf2f5", onChange:viewChanged, onPick:ref=>selectSnapshotTimber(ref?.id??null,false) }); }
    catch (error) { message(`3D 檢視器無法啟動：${error.message}`, "error"); updateActions(); return false; }
    refresh();
    return true;
  }
  function validProjection(def) { return !!def && def.kind==="space-boundary-plan" && ["top","bottom"].includes(def.view) && def.region==="interior" && def.wallSide==="outside"; }
  function currentProjection(source=state.source) { return source?.kind==="scene" ? ReferenceWorkspace.getFaceProjection?.(source.boundary_id,source.placement_id)||null : source?.projection||null; }
  function needsProjection() { return !!state.source && $("smMode").value==="plan" && !state.editing && !state.readonly && !state.createdId; }
  function needsDrawingAlignment(source=state.source, view=source?.projection?.view) {
    if(source?.kind!=="scene"||!validProjection(source.projection)||!source.frame||!source.loops?.length)return false;
    return GeometryModelViewer.drawingAlignment(source.frame,source.loops,view).changed;
  }
  function renderProjection() {
    const source=state.source,plan=$("smMode").value==="plan",def=source?.projection;
    const editable=source?.kind==="scene"&&!state.readonly&&!state.createdId&&!state.editing;
    const horizontal=source?.frame?.u?.[2]===0&&source?.frame?.v?.[2]===0&&Math.abs(source.frame.u[0]*source.frame.v[1]-source.frame.u[1]*source.frame.v[0])===1;
    $("smProjectionCallout").hidden=!source||!plan;
    $("smSetProjection").hidden=!editable;
    const alignment=editable&&horizontal&&validProjection(def)&&needsDrawingAlignment(source);
    $("smInlineProjection").hidden=!editable||validProjection(def)&&!alignment||!horizontal;
    $("smProjectionView").disabled=state.projectionPending;
    $("smConfirmProjection").disabled=state.projectionPending||!editable||!horizontal||["loading","creating","previewing"].includes(state.phase);
    $("smConfirmProjection").textContent=state.projectionPending?"正在核對來源…":alignment&&$('smProjectionView').value===def.view?"依原圖對齊放置方向":"確認用途與觀看方向";
    $('smProjectionHelp').textContent=alignment?'目前放置與輪廓編輯圖的上下方向相反。若此輪廓按原圖描繪，請對齊放置方向；保留局部輪廓、外框位置與圖面高度。已放角材會先顯示影響預覽，這次對齊可復原。':'確認這片面為空間邊界的平面投影；輪廓內是室內淨空、材料牆向外加厚。圖面 z 不代替牆底或牆高。';
    $("smSetProjection").disabled=state.projectionPending;
    $("smProjectionCallout").setAttribute("aria-busy",String(state.projectionPending));
    $("smProjectionCallout").dataset.state=validProjection(def)?"defined":"missing";
    $("smSetProjection").textContent=validProjection(def)?"修改平面投影定義":horizontal?"更多投影設定／編輯圖面 z":"設定平面投影／編輯放置";
    $("smProjectionSummary").innerHTML=validProjection(def)?`<strong>空間邊界平面投影 · ${def.view==="top"?"俯視（沿 −Z）":"仰視（沿 +Z）"} · 輪廓內淨空 · 牆朝外側</strong>`:state.readonly||state.editing||state.createdId?'<strong>舊模型未保存投影定義</strong><p>沿用原模型的明確幾何；可修改牆高，不推測或補寫原圖用途及俯仰方向。</p>':horizontal?'<strong>先確認：這個面代表空間邊界的平面投影</strong>':'<strong>此面尚不能作為水平投影</strong><p>請先編輯為水平放置，或展開「其他建模方式」組合已有的放置面。</p>';
  }
  function renderBoundarySummary() {
    if(!state.source||$('smMode').value!=="plan"||state.readonly)return;
    const edges=[...dialog.querySelectorAll('[data-sm-edge]')],selected=edges.filter(el=>el.checked).length;
    const purpose=value=>({boundary:"實際邊界","calculation-cap":"計算封口",none:"不建立"}[value]||"待指定");
    $('smBoundarySummary').textContent=`邊界：周邊 ${selected}/${edges.length} 邊；底面${purpose($('smFloor').value)}，頂面${purpose($('smCeiling').value)}。${selected<edges.length||$('smFloor').value==='none'||$('smCeiling').value==='none'?'保留未選處的開口。':'預覽時再檢查是否封閉。'}`;
    const free=(state.source.loops?.[0]?.fixity||[]).filter(isFree).length,holes=(state.source.loops?.length||1)-1,warnings=[];
    if(free)warnings.push(`有 ${free} 條 FREE 邊，初始不納入；請展開下方逐邊核對用途。`);
    if(holes&&$('smHoles').value==='none')warnings.push(`有 ${holes} 個孔洞，請先指定下方孔洞用途，才可預覽。`);
    $('smBoundaryWarning').hidden=!warnings.length;$('smBoundaryWarning').textContent=warnings.join(' ');
  }
  function buildView() { libraryLease=null;$("smLibraryPanel").hidden = true; $("smMain").hidden = false; dialog.classList.remove("sm-in-library");WorkspaceShell.refresh(dialog);window.dispatchEvent(new Event('space-model-view-changed')); }
  function updateActions() {
    const busy = state.viewerLoading || !state.viewer || state.projectionPending || state.phase === "loading" || state.phase === "previewing" || state.phase === "creating";
    WorkspaceShell.refresh(dialog);
    syncLibraryActions();
    for(const selector of ['.sm-view-tools','#smViewDirection','.sm-display-options','.sm-metrics'])dialog.querySelector(selector).hidden=!state.result;
    const missingProjection=needsProjection()&&!validProjection(state.source.projection);
    const missingReconstructionChoice=!!state.reconstruction&&((state.reconstruction.plan.completeness==='defined-subset'&&!$('smReconstructionSubset').checked)||['smFloor','smCeiling'].some(id=>!['boundary','calculation-cap','none'].includes($(id).value)));
    $("smPreview").disabled = !state.source || busy || missingProjection || missingReconstructionChoice || (state.readonly && !state.editing);
    $("smCreate").disabled = busy || missingProjection || missingReconstructionChoice || !state.result || wallRequirementMissing(state.input,state.result) || state.previewRevision !== state.revision || !$("smConfirmFaces").checked || !!state.createdId || !!state.editing?.reconstructionReview&&!$('smReleaseReconstruction').checked;
    $("smPreview").textContent = state.phase === "previewing" ? "計算預覽中…" : "更新預覽";
    $("smCreate").textContent = state.phase === "creating" ? (state.editing ? "更新中…" : "建立中…") : state.createdId ? "已建立 ✓" : state.editing ? "更新空間" : "建立空間";
    $("smCreatedActions").hidden = !state.createdId;
    const project=ReferenceWorkspace.context();
    $('smSaveNotice').textContent=project.saved&&!project.dirty?'目前專案檔案已保存，包含這個空間。':project.downloaded?'專案下載已開始；請確認 .gcanvas 檔案已存到電腦。':'已加入目前專案。還需要保存 .gcanvas 檔案，才能在下次開啟。';
    $("smEditHeightButton").hidden = !state.createdId || state.input?.mode !== "plan";
    $("smHeightEditPanel").hidden = !state.editing;
    $("smSettings").hidden = state.readonly;
    $("smMode").parentElement.hidden = state.readonly;
    $("smSourceAdvanced").hidden=state.readonly;
    $("smModelName").readOnly = state.readonly || !!state.createdId;
    $("smReviewJump").hidden = !state.result || state.previewRevision !== state.revision || !!state.createdId || $("smConfirmFaces").checked;
    $("smReviewJump").textContent = `查看 ${state.result?.summary.face_count || ""} 個面並確認 ↓`;
    $("smCommitReview").hidden=!state.result||state.previewRevision!==state.revision||!!state.createdId;
    $("smConfirmFaces").disabled=busy;
    $("smMobileNext").textContent = state.createdId ? "保存、修改與匯出模型 →" : state.result && state.previewRevision === state.revision ? (state.editing ? "下一步：核對各面並更新 →" : "下一步：核對各面並建立 →") : "下一步：設定與建立 →";
    syncReconstructionControls();
    renderProjection();renderBoundarySummary();
    for (const el of dialog.querySelectorAll("[data-sm-step]")) el.classList.toggle("current", Number(el.dataset.smStep) === (!state.source ? 1 : state.result && state.previewRevision === state.revision ? 3 : 2));
  }
  function stale() {
    state.revision++; state.createdId = null; $("smConfirmFaces").checked = false;
    if (state.result) { $("smResultBadge").textContent = "設定已改，請更新預覽"; $("smResultBadge").dataset.state = "stale"; message(state.editing ? "牆高已變更，原模型尚未修改。請更新預覽並核對各面，再按「更新空間」。" : "設定已變更。3D 仍是上次預覽，請按「更新預覽」後再建立。", "warning"); }
    updateActions();
  }
  async function request(url, body) {
    const response = await fetch(url, { method: body ? "POST" : "GET", headers: body ? {"Content-Type":"application/json"} : {}, body: body ? JSON.stringify(body) : undefined, signal: state.controller?.signal });
    let data; try { data = await response.json(); } catch (_) { throw new Error("服務未傳回可讀取的模型資料，請確認目前開啟的是空間建模第一版。"); }
    if (!response.ok || data.ok === false || ["INCOMPLETE", "UNSUPPORTED", "INVALID"].includes(data.status)) {
      const diagnostics = Array.isArray(data.diagnostics) && data.diagnostics.length ? data.diagnostics : [data.error && typeof data.error === "object" ? data.error : data];
      throw new Error(diagnostics.map(d => ["BASE_COMPILER", "BASE_EXECUTABLE"].includes(d.code)
        ? "空間建模服務尚未就緒，請保存專案並重新啟動應用。"
        : [d.message || d.error || "無法建立預覽", d.code, d.clause].filter(Boolean).join(" · ")).join("\n"));
    }
    return data;
  }
  function startSource() {
    clearSnapshotNavigation();savedContext=null;
    rememberDraft();cancelProjectionConfirmation();
    state.controller?.abort(); state.controller = new AbortController(); state.sequence++; state.phase = "loading";
    state.result = null; state.input = null; state.source = null; state.reconstruction = null; state.createdId = null; state.readonly = false; state.editing = null; state.recordSignature = null; state.revision++; state.previewRevision = -1;
    $("smConfirmFaces").checked = false; $("smPreviewDetails").hidden = true; $("smWelcome").hidden = true; $("smSettings").disabled = true;
    for (const id of ["smVolume", "smClearance", "smWallVolume", "smTimberVolume"]) $(id).textContent = "—";
    state.viewer?.setObjects([]); $("smResultBadge").textContent = "讀取來源中"; $("smResultBadge").dataset.state = ""; buildView(); updateActions();
    return state.sequence;
  }
  const isFree = value => value === 0 || value === false || value === "FREE" || value === "X";
  const timberRole = role => ({boundary:"邊界材",primary:"主支",secondary:"副支",unspecified:"未指定角色"}[role]||role||"未指定角色");
  function sourceTimbers(references,placementId) {
    if(!references.ok||!Array.isArray(references.timbers))throw new Error(references.error||"無法讀取已放置角材，請重新讀取目前面。");
    return SourceInspector.timbersForPlacement(references,placementId,{worldBounds:true}).map(t=>{
      const g=t.geometry,dimensions=[g.length,g.A,g.B];
      if(!Number.isInteger(t.id)||t.id<0||t.id>4294967295||!dimensions.every(n=>Number.isSafeInteger(n)&&n>0)||!Array.isArray(g.origin)||g.origin.length!==3||!g.origin.every(Number.isSafeInteger)||!Array.isArray(g.axes)||g.axes.length!==3||!g.axes.every(a=>Array.isArray(a)&&a.length===3&&a.every(Number.isSafeInteger)))throw new Error(`角材 #${t.id} 的幾何資料不完整，請返回面內檢查放置。`);
      return {id:t.id,role:t.role,A:g.A,B:g.B,length:g.length,placement_id:g.surface,z_min:g.worldBounds.min[2],z_max:g.worldBounds.max[2]};
    });
  }
  function renderTimberCandidates(source) {
    const candidates=source.timbers||[];
    $("smTimberCount").textContent=String(candidates.length);$("smIncludeTimbers").disabled=!candidates.length;$("smIncludeTimbers").checked=!!candidates.length;
    $("smTimberEmpty").hidden=!!candidates.length;$("smBackToTimbers").hidden=!!candidates.length||source.kind!=="scene";$("smTimberCandidateDetails").hidden=!candidates.length;
    $("smTimberCandidates").innerHTML=candidates.map(t=>`<li data-sm-timber="${esc(t.id)}"><strong>角材 #${esc(t.id)} · ${esc(timberRole(t.role))}</strong><span>放置面 #${esc(t.placement_id)} · A×B ${esc(t.A)}×${esc(t.B)} mm · 長 ${esc(t.length)} mm</span><small>世界 z：${esc(t.z_min)}～${esc(t.z_max)} mm</small></li>`).join("");
  }
  function profileReadRevision(read) {
    if(!read?.ok||!Number.isSafeInteger(read.revision)||read.revision<0||!Array.isArray(read.state?.runs)||!Array.isArray(read.state?.profiles))throw new Error("無法讀取同版斷面拉伸件，請重新使用目前面。");
    return read.revision;
  }
  function sourceProfileRuns(read) {
    profileReadRevision(read);
    const profiles=new Map(read.state.profiles.map(p=>[p.value?.id,p.value?.name]));
    const seen=new Set(),candidates=[];let unavailable=0;
    for(const run of read.state.runs) {
      const value=run.value,id=value?.id;
      if(!Number.isInteger(id)||id<0||id>4294967295||seen.has(id)||!["world","local"].includes(run.coordinateSpace))throw new Error("拉伸件清單不完整，請重新使用目前面。");
      seen.add(id);
      if(run.coordinateSpace!=="world"){unavailable++;continue;}
      if(!profiles.has(value.profileId)||!Number.isSafeInteger(run.length)||run.length<=0||!Array.isArray(run.members)||!["advanced","simple"].includes(value.placement?.kind))throw new Error(`拉伸件 #${id} 的來源資料不完整，請返回斷面工作區檢查。`);
      const placement=value.placement;
      candidates.push({id,profileId:value.profileId,profileName:profiles.get(value.profileId)||"未命名斷面",length:run.length,memberCount:run.members.length,
        placement:placement.kind==="advanced"?"進階世界框架":placement.host?.kind==="space-wall-values"?`${placement.host.sourceDescription}（取值，不隨空間變動）`:`簡易承載面 #${placement.host?.placementId}`});
    }
    return {candidates:candidates.sort((a,b)=>a.id-b.id),unavailable};
  }
  function renderProfileCandidates(source) {
    const candidates=source.profileRuns||[];
    $("smProfileCandidates").innerHTML=candidates.map(run=>`<label class="sm-check sm-profile-choice"><input type="checkbox" data-sm-profile-run="${esc(run.id)}"><span><strong>拉伸件 #${esc(run.id)} · ${esc(run.profileName)}</strong><small>L ${esc(run.length)} mm · ${esc(run.memberCount)} 個構件 · ${esc(run.placement)}</small></span></label>`).join("");
    $("smProfileUnavailable").hidden=!candidates.length&&!(source.profileUnavailable>0);
    $("smProfileUnavailable").textContent=`已定位拉伸件 ${candidates.length} 條；未定位 ${source.profileUnavailable||0} 條。`;
  }
  async function checkProfileSource(source,sequence) {
    const reconstructionOwner=state.reconstruction?creationOwner():null;
    const assertRead=()=>{if(reconstructionOwner){assertCreationOwner(reconstructionOwner,source.profileRevision);assertReconstructionEntry(true);}};
    const before=await api("section-profile-read");
    if(sequence!==state.sequence)return false;
    assertRead();
    const dump=await api("dump-deidentified");
    if(sequence!==state.sequence)return false;
    assertRead();
    const after=await api("section-profile-read");
    if(sequence!==state.sequence)return false;
    assertRead();
    if(source.context_id!==contextId()||state.source!==source||!sameSourceHistory(source.history_token)||!dump.ok||dump.text!==source.base_scene||dump.revision!==source.profileRevision||profileReadRevision(before)!==source.profileRevision||profileReadRevision(after)!==source.profileRevision)throw new Error("來源面、角材或拉伸件已變更。請重新「使用目前面」取得同一版本，再更新預覽。");
    return true;
  }
  function renderOutline(loops) {
    const verts = loops?.[0]?.verts || []; if (!verts.length) { $("smPlanOutline").innerHTML = ""; return; }
    const source=state.source,def=source?.projection;
    if(!validProjection(def)||!source.frame) {$("smPlanOutline").innerHTML="";$("smOutlineViewHelp").textContent="設定平面投影後，這裡會依承載面框架顯示實際俯視或仰視輪廓。";return;}
    const project=p=>GeometryModelViewer.projectPlanPoint(p,source.frame,def.view,true),projected=verts.map(project);
    const xs = projected.map(p => p[0]), ys = projected.map(p => p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0 || 1, h = Math.max(...ys) - y0 || 1;
    const scale = Math.min(250 / w, 115 / h), map = p => {const q=project(p);return [32 + (q[0] - x0) * scale, 28 + (q[1] - y0) * scale];};
    const paths = loops.map(l => "M" + l.verts.map(map).map(p => p.join(",")).join("L") + "Z").join(" ");
    $("smPlanOutline").innerHTML = `<svg viewBox="0 0 320 175" role="img" aria-label="來源面輪廓，外環各邊對應下方編號"><path d="${paths}" fill-rule="evenodd"/>${verts.map((p,i) => { const a=map(p), b=map(verts[(i+1)%verts.length]);return `<g><circle cx="${(a[0]+b[0])/2}" cy="${(a[1]+b[1])/2}" r="10"/><text x="${(a[0]+b[0])/2}" y="${(a[1]+b[1])/2+3}">${i+1}</text></g>`; }).join("")}</svg>`;
    $("smOutlineViewHelp").textContent=`此圖沿原面 U 軸向右，以${def.view==="top"?"俯視（沿 −Z）":"仰視（沿 +Z）"}顯示實際放置。${GeometryModelViewer.drawingAlignment(source.frame,loops,def.view).changed?'上下方向與輪廓編輯圖相反；可在投影設定依原圖對齊放置。':'方向與輪廓編輯圖一致。'}邊編號對應同一條原始邊。`;
  }
  function renderSource(source, settings = {}) {
    state.source = source; state.phase = "ready";
    // Source selection is complete; retire the expanded picker before setup.
    $("smOtherExamples").open=false;
    const loops = source.loops || [], verts = loops[0]?.verts || [];
    $("smSourceSummary").innerHTML = `<strong>${esc(source.name)} · ${source.kind === "example" ? "獨立範例" : "目前專案"}</strong><span>放置面 #${esc(source.placement_id)} · 圖面 z = ${esc(source.source_z ?? "非水平面")} mm · ${source.timbers?.length||0} 支角材</span>`;
    $("smModelName").value = source.name.replace(/\s*#\s*(\d+)$/, " $1") + "空間";
    $("smProjectionView").value=source.projection?.view||"top";
    $("smSourceAdvanced").open=false;$("smBoundaryAdvanced").open=false;$("smReviewFaces").open=false;
    $("smBottom").value = settings.bottom ?? ""; $("smHeight").value = state.reconstruction ? settings.height ?? "" : settings.height ?? DEFAULT_WALL_HEIGHT;
    $("smThickness").value = state.reconstruction ? settings.wall_thickness ?? "" : settings.wall_thickness ?? 100; $("smWallsEnabled").checked = settings.wall_thickness !== null;
    $("smFloor").value = state.reconstruction ? settings.floor ?? "" : settings.floor || "boundary"; $("smCeiling").value = state.reconstruction ? settings.ceiling ?? "" : settings.ceiling || "boundary"; $("smHoles").value = settings.holes || "none";
    renderTimberCandidates(source);renderProfileCandidates(source);
    $("smEdges").innerHTML = verts.map((p,i) => { const q=verts[(i+1)%verts.length],free=isFree(loops[0].fixity?.[i]),selected=Array.isArray(settings.edges)?settings.edges.includes(i):!free; return `<label class="sm-edge"><input type="checkbox" data-sm-edge="${i}" ${selected?"checked":""}><span>邊 ${i+1}</span><small>${Math.abs(q[0]-p[0])+Math.abs(q[1]-p[1])} mm${free?" · FREE":""}</small></label>`; }).join("");
    renderOutline(loops); $("smHolesWrap").hidden = loops.length < 2; $("smSettings").disabled = false;
    $("smPreviewTitle").textContent = source.name; $("smResultBadge").textContent = "待預覽"; $("smResultBadge").dataset.state = "";
    $("smSourceSelectWrap").hidden = source.kind === "example";
    $("smSourceSelect").innerHTML = source.kind === "example" ? "" : oc.surfs.map(s=>`<option value="${s.id}" ${s.id===source.placement_id?"selected":""}>放置面 #${s.id} · 輪廓 #${s.boundary}</option>`).join("");
    const obstacles = source.kind === "example" ? [] : [...oc.columns.map(o=>({kind:"column",id:o.id,label:"柱"})),...oc.beams.map(o=>({kind:"beam",id:o.id,label:"樑"}))];
    $("smObstacles").innerHTML = obstacles.length ? obstacles.map(o=>`<label class="sm-check"><input type="checkbox" data-sm-obstacle="${o.kind}" value="${o.id}"><span>${o.label} #${o.id}</span></label>`).join("") : '<p class="sm-help">此來源沒有可選取的柱樑。</p>';
    $("smObstacleCount").textContent = "0";
    const surfaces = source.kind === "example" ? [{id:source.placement_id,boundary:source.boundary_id}] : oc.surfs;
    $("smFaceUses").innerHTML = surfaces.map(s=>`<div class="sm-face-use"><label class="sm-check"><input type="checkbox" data-sm-face="${s.id}"><span>放置面 #${s.id}<small>輪廓 #${s.boundary}</small></span></label><div class="sm-field-pair"><label class="sm-field">法向方向<select data-sm-orientation="${s.id}"><option value="1">+1：沿原面法向</option><option value="-1">−1：反原面法向</option></select></label><label class="sm-field">用途<select data-sm-purpose="${s.id}"><option value="boundary">實際邊界</option><option value="calculation-cap">僅作體積計算封口</option></select></label></div></div>`).join("");
    if(state.reconstruction)syncReconstructionControls();toggleMode(false); updateActions();
  }
  async function openExample(kind = "rectangle") {
    if (!show(() => openExample(kind))) return;
    const seq=startSource(),sourceContextId=contextId(); $("smMode").value="plan"; message("正在載入現成範例…");
    try {
      if(kind==="timber-frame")await requireTimberCapability();
      if(seq!==state.sequence)return;
      if (!state.examples) state.examples=(await request("/model/space-examples")).examples;
      if(seq!==state.sequence)return;
      if(sourceContextId!==contextId())throw new Error("讀取期間專案已切換，請在目前專案重新選取範例。");
      const example=state.examples.find(e=>e.id===(kind==="timber-frame"?"timber-frame":kind==="l-shape"||kind==="lshape"?"l-shape":"rectangle"));
      if(!example)throw new Error("找不到此範例，請重新整理後再試。");
      const s=example.source||{};
      renderSource({kind:"example",name:example.name,base_scene:example.base_scene,placement_id:example.placement_id,boundary_id:s.boundary_id??example.placement_id,source_z:example.source_z??s.source_z??s.origin?.[2],frame:{origin:copy(s.origin),u:copy(s.u),v:copy(s.v)},projection:copy(EXAMPLE_PROJECTION),timbers:copy(s.timbers||[]),loops:s.loops||example.loops||[],context_id:sourceContextId},{...example.settings,height:DEFAULT_WALL_HEIGHT});
      if(!state.source.loops.length) throw new Error("範例缺少來源輪廓，請確認服務版本。");
      setTab("preview"); await preview();
    } catch(e) { if(e.name!=="AbortError" && seq===state.sequence){state.phase="error";message(e.message,"error");updateActions();} }
  }
  async function openCurrentFace(placementId,reconstruction=null) {
    if (!show(() => openCurrentFace(placementId,reconstruction))) return;
    const seq=startSource(),sourceContextId=contextId(),historyToken=sourceHistoryToken();$("smMode").value="plan"; message("正在讀取目前場景與來源面…");
    state.reconstruction=reconstruction;$('smReconstructionSubset').checked=false;
    try {
      const reconstructionOwner=reconstruction?creationOwner():null;
      const assertOpening=()=>{if(reconstruction){assertCreationOwner(reconstructionOwner);assertReconstructionEntry();}};
      assertOpening();
      if(connection.phase!=="ready")throw new Error("請先等待場景連線完成，再使用目前面。");
      const bid=oc.edit?.bid??(oc.sel?.kind==="face"?oc.sel.id:null);
      const selectedSurface=placementId!=null?oc.surfs.find(s=>s.id===Number(placementId)):bid!=null?feSurf(bid):oc.surfs.length===1?oc.surfs[0]:null;
      if(!selectedSurface) throw new Error("請先返回畫布，開啟要使用的面並完成放置，再由屬性欄建立空間。");
      const profileBefore=await api("section-profile-read");
      if(seq!==state.sequence)return;
      assertOpening();
      const profileRevision=profileReadRevision(profileBefore),dump=await api("dump-deidentified");
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId())throw new Error("讀取期間專案已切換。請在目前專案重新選取來源面。");
      if(!dump.ok||typeof dump.text!=="string")throw new Error(dump.error||"無法讀取來源場景。");
      const placements=await api("surfaces");
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId())throw new Error("讀取期間專案已切換。請在目前專案重新選取來源面。");
      const surface=placements.ok&&placements.surfaces?.find(s=>s.id===selectedSurface.id&&s.boundary===selectedSurface.boundary);
      if(!surface)throw new Error("來源放置面已變更或不存在，請返回畫布重新選取。");
      const boundary=await api("boundary "+surface.boundary);
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId())throw new Error("讀取期間專案已切換。請在目前專案重新選取來源面。");
      if(!boundary.ok||!Array.isArray(boundary.loops))throw new Error(boundary.error||"無法讀取來源面的輪廓。");
      const references=await api("references");
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId())throw new Error("讀取角材期間專案已切換，請重新選取來源面。");
      const timbers=sourceTimbers(references,surface.id),checkedDump=await api("dump-deidentified");
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId())throw new Error("讀取角材期間專案已切換，請重新選取來源面。");
      const profileAfter=await api("section-profile-read");
      if(seq!==state.sequence)return;
      assertOpening();
      if(sourceContextId!==contextId()||!checkedDump.ok||checkedDump.text!==dump.text||!sameSourceHistory(historyToken)||dump.revision!==profileRevision||checkedDump.revision!==profileRevision||profileReadRevision(profileAfter)!==profileRevision)throw new Error("讀取期間來源面、角材或拉伸件已改變，請重新「使用目前面」，以免混用不同版本的資料。");
      const profileSelection=sourceProfileRuns(profileAfter);
      const adopted=reconstruction?assertReconstructionEntry():null;
      renderSource({kind:"scene",name:"面 #"+surface.boundary,base_scene:dump.text,placement_id:surface.id,boundary_id:surface.boundary,face_key:faceKey(surface.boundary),source_z:surface.origin?.[2],frame:{origin:copy(surface.origin),u:copy(surface.u),v:copy(surface.v)},projection:ReferenceWorkspace.getFaceProjection?.(surface.boundary,surface.id)||null,timbers,profileRuns:profileSelection.candidates,profileUnavailable:profileSelection.unavailable,profileRevision,history_token:historyToken,loops:boundary.loops,context_id:sourceContextId},adopted?{bottom:adopted.bottom,height:adopted.height,wall_thickness:adopted.wallThickness,floor:'',ceiling:'',holes:'none'}:{});
      const restored=reconstruction?false:restoreDraft(state.source);
      setTab("setup");dialog.querySelector('.sm-setup-scroll').scrollTop=0;
      message(reconstruction?'已帶入明選房間高度的確認值；請另行核對輪廓邊、底面與頂面用途，再預覽。確認建立時才同時保存模型與這一筆資料的核對。':restored?"已保留這個來源的未完成設定。請更新預覽並重新核對，再建立空間。":validProjection(state.source.projection)?"設定牆底後即可預覽。若從 z=0 起，可按「牆底設為 0 mm」；牆高與牆厚可修改。":"在這裡確認平面投影用途與觀看方向，再指定牆底，即可預覽空間。");
    } catch(e) { if(seq===state.sequence){state.phase="error";message(e.message,"error");$("smSourceSummary").textContent=e.message;updateActions();} }
  }
  function toggleMode(mark = true) { const faces=$("smMode").value==="faces"; $("smPlanSettings").hidden=faces; $("smFaceSettings").hidden=!faces; if(mark)stale(); }
  function assertPlanProjection() {
    if(state.editing||$("smMode").value!=="plan")return;
    if(!state.source||state.source.context_id!==contextId())throw new Error("專案已切換，請重新選取來源面。");
    if(!validProjection(state.source.projection))throw new Error("請先選擇俯視或仰視，再按「確認用途與觀看方向」，指定輪廓內淨空及外側材料牆。");
    if(state.source.frame?.u?.[2]!==0||state.source.frame?.v?.[2]!==0)throw new Error("此來源不是水平放置面，請先調整放置或改用「組合已有的放置面」。");
    if(JSON.stringify(currentProjection())!==JSON.stringify(state.source.projection))throw new Error("平面投影定義已改變，請重新設定或選取來源，再更新預覽。");
  }
  function projectionChanged() {
    if(!state.source||state.source.kind!=="scene"||state.readonly||state.editing||state.createdId)return;
    if(state.source.context_id!==contextId()){state.controller?.abort();state.sequence++;state.previewRevision=-1;state.phase="stale";message("專案已切換，請重新選取來源面。","warning");updateActions();return;}
    const projection=currentProjection();
    if(JSON.stringify(projection)===JSON.stringify(state.source.projection))return;
    const projectionOnly=onlyProjectionChanged(state.source);
    state.controller?.abort();state.controller=new AbortController();state.sequence++;state.phase="ready";state.source.projection=projection;
    // A committed definition replaces the inline draft. Ordinary rendering
    // must not overwrite a direction the user has selected but not confirmed.
    $('smProjectionView').value=projection?.view||'top';
    if(projectionOnly)state.source.history_token=sourceHistoryToken();
    stale();renderOutline(state.source.loops||[]);
    if(!projectionOnly){state.phase="stale";state.previewRevision=-1;message("投影定義已保存，但來源讀取後還有其他編輯、復原或重做。請重新「使用目前面」取得最新來源；修改投影不能恢復過期預覽。","warning");updateActions();return;}
    message(validProjection(projection)?"平面投影定義已更新，原有高度及牆厚設定已保留。請重新更新預覽並核對。":"平面投影定義已移除。請先設定用途及方向，才能由輪廓建立空間。","warning");
  }
  async function confirmProjection() {
    const source=state.source;
    if(!source||$('smConfirmProjection').disabled||!dialog.open)return;
    const serial=++state.projectionSequence,seq=state.sequence,view=$('smProjectionView').value,original=JSON.stringify(currentProjection(source));
    state.projectionPending=true;updateActions();message('正在核對來源面與放置，確認後保留目前高度及材料設定…');
    const active=()=>serial===state.projectionSequence&&seq===state.sequence&&state.source===source&&dialog.open&&$('smProjectionView').value===view;
    try {
      const dump=await api('dump-deidentified');if(!active())return;
      if(source.context_id!==contextId()||source.face_key!==faceKey(source.boundary_id)||!sameSourceHistory(source.history_token)||!dump.ok||dump.text!==source.base_scene)throw new Error('來源或專案已變更。請重新「使用目前面」，核對後再確認用途。');
      const placements=await api('surfaces');if(!active())return;
      const surface=placements.ok&&placements.surfaces?.find(s=>s.id===source.placement_id&&s.boundary===source.boundary_id);
      const checked=await api('dump-deidentified');if(!active())return;
      if(source.context_id!==contextId()||source.face_key!==faceKey(source.boundary_id)||!sameSourceHistory(source.history_token)||!checked.ok||checked.text!==source.base_scene||!surface||JSON.stringify({origin:surface.origin,u:surface.u,v:surface.v})!==JSON.stringify(source.frame)||JSON.stringify(currentProjection(source))!==original)throw new Error('核對期間來源面、放置或定義已變更。請重新「使用目前面」再設定。');
      if(surface.u?.[2]!==0||surface.v?.[2]!==0||Math.abs(surface.u[0]*surface.v[1]-surface.u[1]*surface.v[0])!==1||!['top','bottom'].includes(view))throw new Error('平面投影需要水平放置與明確觀看方向。');
      if(validProjection(source.projection)&&source.projection.view===view&&needsDrawingAlignment(source,view)) {
        const candidate=GeometryModelViewer.drawingAlignment(source.frame,source.loops,view).frame;
        const axis=a=>AXIS_WORD[a.join()];
        const line=`placement ${source.placement_id} on boundary ${source.boundary_id} origin ${candidate.origin.join(' ')} u ${axis(candidate.u)} v ${axis(candidate.v)}`;
        // The ordinary native path owns I8/I8a preview, cancellation and one undo.
        // Projection metadata stays unchanged; no mixed native/local transaction.
        if(!await mutate([line])) {if(active())message('方向對齊未套用；原放置保持不變。','warning');return;}
        if(!active()||source.context_id!==contextId()||source.face_key!==faceKey(source.boundary_id))return;
        await renderObjects();if(!active())return;
        const token=sourceHistoryToken(),profilesBefore=await api('section-profile-read'),updated=await api('surfaces'),references=await api('references'),nextDump=await api('dump-deidentified'),profilesAfter=await api('section-profile-read');
        if(!active())return;
        const placed=updated.ok&&updated.surfaces?.find(s=>s.id===source.placement_id&&s.boundary===source.boundary_id);
        if(!sameSourceHistory(token)||!nextDump.ok||!placed||JSON.stringify({origin:placed.origin,u:placed.u,v:placed.v})!==JSON.stringify(candidate)||nextDump.revision!==profileReadRevision(profilesBefore)||profileReadRevision(profilesBefore)!==profileReadRevision(profilesAfter))throw new Error('對齊後來源又有變更，請重新「使用目前面」核對。');
        source.base_scene=nextDump.text;source.frame=candidate;source.history_token=token;source.timbers=sourceTimbers(references,source.placement_id);
        const includeTimbers=$('smIncludeTimbers').checked;renderTimberCandidates(source);$('smIncludeTimbers').checked=includeTimbers;
        const profiles=sourceProfileRuns(profilesAfter);source.profileRuns=profiles.candidates;source.profileUnavailable=profiles.unavailable;source.profileRevision=profilesAfter.revision;renderProfileCandidates(source);
        state.result=null;state.input=null;state.phase='ready';state.previewRevision=-1;state.viewer?.setObjects([]);$('smResultBadge').textContent='方向已對齊，待預覽';
        $('smPreviewDetails').hidden=true;$('smGeneratedFaces').innerHTML='';
        for(const id of ['smVolume','smClearance','smWallVolume','smTimberVolume'])$(id).textContent='—';
        stale();renderOutline(source.loops);message('放置已依原圖方向對齊，尺寸、外框位置及圖面高度保留。牆底、牆高與材料設定也保留；請更新預覽。','success');
        return;
      }
      ReferenceWorkspace.setFaceProjection(source.boundary_id,source.placement_id,{kind:'space-boundary-plan',view,region:'interior',wallSide:'outside'});
      projectionChanged();
      message('已確認用途與觀看方向，現有設定已保留。指定牆底後按「更新預覽」；定義會隨專案保存。','success');
      const next=$('smBottom').value.trim()?$('smPreview'):$('smBottom');
      const field=document.activeElement;
      if(!(field && $('smSettings').contains(field) && field.matches('input,select,textarea'))){
        next.scrollIntoView({block:'center'});
        next.focus();
      }
    } catch(e) {if(active()){state.previewRevision=-1;message(e.message,'error');}}
    finally {if(serial===state.projectionSequence){state.projectionPending=false;updateActions();}}
  }
  async function editProjection() {
    const source=state.source;if(!source||source.kind!=="scene"||state.readonly||state.editing||state.createdId)return;
    if(!window.FaceProjection?.open){message("平面投影設定尚未載入，請確認已開啟最新版本。","error");return;}
    try {await FaceProjection.open(source.boundary_id,source.placement_id,{onApplied:applied=>{
      if(state.source!==source||source.context_id!==contextId())return;
      projectionChanged();setTab("setup");
      if(applied.placement_id!==source.placement_id){message("已保存其他放置面的投影定義。請在來源放置面選單選取該面，再建立空間。","warning");return;}
      if(!sameSourceHistory(source.history_token))return;
      if(validProjection(source.projection)){const next=$("smBottom").value.trim()?$("smPreview"):$("smBottom");next.scrollIntoView({block:"center"});next.focus();message("平面投影已設定。請填寫牆底標高（若從 z=0 起請填 0），再按「更新預覽」。");}
    }});}catch(e){message(e.message,"error");}
  }
  function readInteger(id, label, positive = false) { const raw=$(id).value.trim(),number=Number(raw); if(!raw||!Number.isSafeInteger(number)||(positive&&number<=0)){setTab("setup");$(id).scrollIntoView({block:"center"});$(id).focus();throw new Error(id==="smBottom"?"位置：建立空間／牆底標高。\n原因：尚未填入可用的整數 mm；圖面 z 只表示來源位置。\n修改：在「牆底標高」明填整數 mm，從 z=0 起請填 0，再按「更新預覽」。\n診斷：請明確填寫牆底標高；若從 z=0 起請填 0。圖面 z 是位置，不能代替牆底。":`位置：空間設定／${label}。\n原因：目前輸入不符合${positive?"大於 0 的整數 mm":"整數 mm"}要求。\n修改：在「${label}」填入${positive?"大於 0 的":"可用的"}整數 mm，再按「更新預覽」。\n診斷：請填寫${label}${positive?"（大於 0 的整數 mm）":"（整數 mm）"}。`);} return number; }
  function makeInput() {
    if(!state.source)throw new Error("請先選擇來源。");
    if(state.editing) { assertEditableRecord(); const input=copy(state.editing.record.input); input.settings.height=readInteger("smEditHeight","新牆高",true); return input; }
    assertSourceHistory();
    assertPlanProjection();
    if(state.reconstruction)assertReconstructionEntry(true);
    const input={base_scene:state.source.base_scene,mode:$("smMode").value,obstacles:[...dialog.querySelectorAll("[data-sm-obstacle]:checked")].map(e=>({kind:e.dataset.smObstacle,id:Number(e.value)}))};
    const selectedRuns=[...dialog.querySelectorAll("[data-sm-profile-run]:checked")].map(el=>Number(el.dataset.smProfileRun));
    if(selectedRuns.length) {
      if(input.mode!=="plan")throw new Error("拉伸件只支援由平面輪廓建立空間；請明確取消納入，或切回平面方式。");
      if(selectedRuns.some(id=>!state.source.profileRuns?.some(run=>run.id===id)))throw new Error("拉伸件選擇已失效，請重新使用目前面。");
      input.profile_runs=selectedRuns.sort((a,b)=>a-b).map(id=>({kind:"profile-run",id}));
    }
    if(input.mode==="faces") { input.uses=[...dialog.querySelectorAll("[data-sm-face]:checked")].map(e=>({placement_id:Number(e.dataset.smFace),orientation:Number(dialog.querySelector(`[data-sm-orientation="${e.dataset.smFace}"]`).value),purpose:dialog.querySelector(`[data-sm-purpose="${e.dataset.smFace}"]`).value})); if(!input.uses.length)throw new Error("請至少選取一個已放置的面，並核對方向及用途。"); }
    else {input.placement_id=state.source.placement_id; input.settings={bottom:readInteger("smBottom","牆底標高"),height:readInteger("smHeight","牆高",true),edges:[...dialog.querySelectorAll("[data-sm-edge]:checked")].map(e=>Number(e.dataset.smEdge)),floor:$("smFloor").value,ceiling:$("smCeiling").value,holes:$("smHoles").value,wall_thickness:$("smWallsEnabled").checked?readInteger("smThickness","牆厚",true):null};if((state.source.loops?.length||0)>1&&input.settings.holes==='none'){setTab('setup');$('smHoles').scrollIntoView({block:'center'});$('smHoles').focus();throw new Error('此平面含有孔洞，請明確指定「平面孔洞的用途」，不會自動猜成門窗或柱。');}if($("smIncludeTimbers").checked&&(state.source.timbers||[]).length)input.timbers=state.source.timbers.map(t=>({kind:"timber",id:t.id}));}
    if(state.reconstruction)assertReconstructionEntry(true,input);
    return input;
  }
  function metric(value,maximumFractionDigits=3) { const number=typeof value==="string"&&/^-?\d+$/.test(value)?Number(value):value; return typeof number==="number"&&Number.isFinite(number) ? new Intl.NumberFormat("zh-TW",{maximumFractionDigits}).format(number/1e9)+" m³" : "尚未確定"; }
  function wallRequirementMissing(input,result) {
    return input?.mode==='plan' && input.settings?.wall_thickness!=null && (!result?.walls || !!result.summary?.wall_diagnostics?.length);
  }
  function assertWallRequirement(input,result) {
    if(wallRequirementMissing(input,result))throw new Error('指定的材料牆未完整產生，這次預覽不能建立或更新。請減少來源場景或選邊；若只需要空間邊界，請明確取消材料牆後重新預覽。');
  }
  function renderResult(result, fit = true) {
    const s=result.summary,wallMissing=wallRequirementMissing(state.input,result);
    const scopeNotice=state.reconstruction?.plan.completeness==='defined-subset'?'僅依本次已定資料的條件結果；仍有未納入的待補／待核對欄位。':'';
    $("smVolume").textContent=metric(s.volume_mm3); $("smClearance").textContent=metric(s.clearance_mm3); $("smWallVolume").textContent=s.wall_volume_mm3==null?(s.wall_diagnostics?.length?"未能建立":"未建立"):metric(s.wall_volume_mm3);
    $("smTimberVolume").textContent=result.timbers?metric(s.timber_volume_mm3,9):"未納入";
    $("smTimberVolume").title=result.timbers?`${s.timber_volume_mm3} mm³；各支角材材料量合計`:"";
    const timberObjects=result.timbers?.derived?.objects||[],count=s.timber_count||0;
    $("smTimberReview").textContent=count?`本次納入 ${count} 支角材。`:(state.input?.mode==="faces"?"本次組合已有面，未納入角材。":"本次未納入角材。");
    $("smTimberReviewList").hidden=!count;
    const list=$("smTimberReviewList");
    if(state.readonly&&!state.editing&&state.input?.mode==='plan'&&count){
      list.replaceChildren();
      dialog.querySelector('.sm-stage').append(list);
    }else{
      $('smTimberReview').after(list);
      list.innerHTML='<ul>'+timberObjects.map(o=>{const zs=o.vertices_mm.map(p=>p[2]),lo=Math.min(...zs),hi=Math.max(...zs);return `<li><strong>角材 #${esc(o.root?.id)}</strong><span>世界 z：${esc(lo)}～${esc(hi)} mm${typeof s.top==="number"&&hi>s.top?" · 高於空間牆頂，保留原位置":""}</span></li>`;}).join("")+'</ul>';
    }
    const runCount=s.profile_run_count||0;
    $("smProfileReview").hidden=!runCount;$("smProfileReviewList").hidden=!runCount;
    $("smProfileReview").innerHTML=runCount?`本次納入 ${esc(runCount)} 條拉伸件，共 ${esc(s.profile_member_count)} 個構件；材料量 <strong id="smProfileVolume">${esc(s.profile_material_volume_mm3)}</strong> mm³（未扣拉伸件間重疊）。`:"";
    const members=result.profile_runs?.derived?.objects?.filter(object=>object.role==="geometry")||[];
    $("smProfileReviewList").innerHTML=runCount?(members.length?'<ul>'+members.map(object=>`<li><strong>拉伸件 #${esc(object.root.id)} · 構件 #${esc(object.member_path[0])}</strong><span>世界 x/y/z：${[0,1,2].map(axis=>`${esc(object.section_profile.bounds_mm[0][axis])}～${esc(object.section_profile.bounds_mm[1][axis])}`).join('、')} mm</span><span>材料量 ${esc(object.section_profile.material_volume_mm3)} mm³ · 來源快照</span></li>`).join("")+'</ul>':'零構件；保留已明選拉伸件，參考包絡不計材料量。'):"";
    $("smResultBadge").textContent=wallMissing?"材料牆缺失 · 未滿足建模要求":s.closed?"已封閉 · 可計算體積":"開放空間 · 體積未定"; $("smResultBadge").dataset.state=wallMissing?"stale":s.closed?"complete":"open";
    $("smPreviewDetails").hidden=false;
    $("smPreviewDescription").textContent=`${scopeNotice}共 ${s.face_count} 個面${typeof s.bottom==="number"?`，牆底 ${s.bottom} mm、牆頂 ${s.top} mm`:""}。${s.closed?"邊界已封閉。":"可建立部分空間；尚未封閉，因此沒有確定的內部體積。"}`;
    const purposes=(s.generated_faces||[]).reduce((totals,face)=>{totals[face.purpose]=(totals[face.purpose]||0)+1;return totals;},{});
    const purposeSummary=[purposes.boundary?`${purposes.boundary} 面實際邊界`:null,purposes['calculation-cap']?`${purposes['calculation-cap']} 面計算封口`:null].filter(Boolean).join('、');
    const wallSummary=wallMissing?'要求的材料牆未完整產生':result.walls?`材料牆 ${state.input?.settings?.wall_thickness} mm`:s.wall_diagnostics?.length?'材料牆未能建立':'未建立材料牆';
    $('smCommitSummary').textContent=`${scopeNotice}${s.closed?'封閉空間':'開放空間，體積未定'} · ${s.face_count} 個面${typeof s.bottom==='number'?` · z ${s.bottom}～${s.top} mm`:''}。${purposeSummary?purposeSummary+'。':''}${wallSummary}；角材 ${count} 支${runCount?`，拉伸件 ${runCount} 條 · 來源快照`:""}。`;
    $('smReviewFaces').open=false;
    $("smGeneratedFaces").innerHTML=(s.generated_faces||[]).map(f=>`<li><strong>${esc(f.label||"放置面 #"+f.placement_id)}</strong><span>#${f.placement_id} · ${f.orientation===-1?"−1":"+1"} · ${f.purpose==="calculation-cap"?"僅作體積計算封口":"實際邊界"}</span>${state.spaceFinishCopyDeclared===true&&state.input?.mode==='plan'&&f.purpose==='boundary'?`<button type="button" class="sm-button" data-sm-finish-face="${f.placement_id}"${!state.createdId||state.editing?' disabled':''}>完成面與鋪排…</button>`:''}</li>`).join(""); // D41a_SPACE_FACE_ENTRY：原位置；能力宣告前不呈現
    const missing=[...(s.missing||[]),...(s.wall_diagnostics||[]).map(d=>typeof d==="string"?d:d.message||d.code||"材料牆尚未確定"),...(wallMissing?['此保存模型要求材料牆，但結果未完整包含材料牆。原記錄保留；不能把它當成已完成材料的模型。']:[])];
    $("smMissing").hidden=!missing.length; $("smMissing").innerHTML=missing.map(d=>`<p>${esc(d)}</p>`).join("");
    for(const option of $("smExportKind").options)option.disabled=!result[option.value];
    drawResult(fit);
  }
  function drawResult(fit = false) {
    if(!state.result||!state.viewer)return;
    const objects=GeometryModelViewer.spacePreviewObjects(state.result,{space:$("smShowSpace").checked,walls:$("smShowWalls").checked,timbers:$("smShowTimbers").checked,roof:$("smShowRoof").checked});
    const selected=state.viewer.getState().selection;
    state.viewer.setPlanFrame(state.source?.frame||GeometryModelViewer.placementFrame(state.input?.base_scene,state.source?.placement_id));
    state.viewer.setObjects(objects); if(fit)state.viewer.fit();
    if(snapshotRecord()&&snapshotNavigation?.isCurrent()){state.viewer.setSelectableRoots(state.input.timbers);if(selected&&!state.viewer.selectRoot(selected))selectSnapshotTimber(null,false);}
  }
  async function preview() {
    let input; try{input=makeInput();}catch(e){state.phase="error";state.previewRevision=-1;$("smConfirmFaces").checked=false;$("smResultBadge").textContent="預覽已失效，請重新確認來源與設定";$("smResultBadge").dataset.state="stale";message(e.message,"error");setTab("setup");updateActions();return;}
    const seq=state.sequence,revision=state.revision,source=state.source,sourceContextId=contextId(); state.phase="previewing"; state.createdId=null; $("smConfirmFaces").checked=false; updateActions(); message("正在推導各面、檢查封閉狀態與材料幾何…");
    try {
      const reconstruction=state.reconstruction,reconstructionOwner=reconstruction?creationOwner():null;
      const assertPreview=()=>{
        if(reconstructionOwner){assertCreationOwner(reconstructionOwner);if(state.reconstruction!==reconstruction)throw new Error('明選高度已切換，預覽失效。');assertReconstructionEntry(true,input);}
        if(state.editing?.reconstructionOwner)assertEditableRecord();
      };
      if(input.timbers){await requireTimberCapability();assertPreview();}
      if(input.profile_runs){await requireProfileRunCapability();assertPreview();}
      if(seq!==state.sequence)return;
      if(sourceContextId!==contextId())throw new Error("目前專案已切換，請重新選取來源。");
      assertSourceHistory();
      if(!state.editing&&source.kind==="scene"&&!await checkProfileSource(source,seq))return;
      assertPreview();
      const result=await request("/model/space-preview",input);
      if(seq!==state.sequence)return;
      assertPreview();
      if(sourceContextId!==contextId())throw new Error("目前專案已切換，請重新選取來源。");
      if(!state.editing&&source.kind==="scene"&&!await checkProfileSource(source,seq))return;
      assertPreview();
      if(revision!==state.revision){state.phase="ready";message("計算途中設定已變更，請重新更新預覽。","warning");return;}
      assertSourceHistory();
      assertPlanProjection();
      if(!result.summary||!result.space)throw new Error("預覽回應缺少空間或摘要，無法建立。");
      assertWallRequirement(input,result);
      if(input.timbers&&(!result.timbers||result.summary.timber_count!==input.timbers.length))throw new Error("指定角材未完整產生，這次預覽不能建立。請查看來源角材，或明確取消納入後重試。");
      if(input.profile_runs&&(result.schema!=="geometry-space-preview/3"||!result.profile_runs||result.summary.profile_run_count!==input.profile_runs.length))throw new Error("指定拉伸件未完整產生，這次預覽不能建立。請核對全部明選內容後重試。");
      state.result=result; state.input=input; state.previewRevision=revision; state.phase="preview"; renderResult(result);
      message(state.editing?"新牆高的預覽已完成，原模型仍保持不變。核對面清單並勾選確認後，按「更新空間」。":result.summary.closed?"預覽已完成。核對面清單並勾選確認後，即可建立空間。":"這是合法的開放空間。體積尚未確定；核對面清單後仍可建立。",!result.summary.closed?"warning":"success");
    } catch(e) {if(e.name!=="AbortError"&&seq===state.sequence){state.phase="error";state.previewRevision=-1;$("smResultBadge").textContent="預覽未完成";$("smResultBadge").dataset.state="stale";message(e.message,"error");}}
    finally{if(seq===state.sequence)updateActions();}
  }
  async function create() {
    if($("smCreate").disabled)return;
    const revision=state.revision,seq=state.sequence; state.phase="creating";updateActions();
    try {
      if(state.reconstruction)assertReconstructionEntry(true,state.input);
      assertWallRequirement(state.input,state.result);
      if(state.source.context_id!==contextId())throw new Error("目前專案已切換，請重新選取來源並更新預覽。");
      if(state.editing) {
        assertEditableRecord();
        if(state.editing.reconstructionReview&&!$('smReleaseReconstruction').checked)throw new Error('這個模型帶有房間高度核對；請明選這次更新解除原核對。');
        if(seq!==state.sequence||revision!==state.revision||state.previewRevision!==revision)throw new Error("牆高已改變，請更新預覽後再保存。");
        const record={...copy(state.editing.record),input:copy(state.input),result:copy(state.result)};
        if(record.input.profile_runs) {
          const editing=state.editing,source=state.source,owner=creationOwner();
          await GeometryProject.validateSpaceModelHashes(record);
          assertCreationOwner(owner,owner.evidence.nativeRevision);
          if(seq!==state.sequence||revision!==state.revision||state.previewRevision!==revision||state.source!==source||state.editing!==editing)
            throw new Error("設定、預覽或原模型已改變，未更新模型；請重新預覽。");
          assertEditableRecord();
        }
        if(state.editing.reconstructionReview&&!$('smReleaseReconstruction').checked)throw new Error('解除核對的選擇已取消，未更新模型。');
        state.committingId=record.id;
        try { ReferenceWorkspace.updateSpaceModel(record.id,record,{releaseReconstructionReview:!!state.editing.reconstructionReview&&$('smReleaseReconstruction').checked}); } finally { state.committingId=null; }
        openRecord(record.id); setTab("setup");
        message(`「${record.name}」牆高已更新為 ${record.input.settings.height} mm。可復原這次修改；請保存專案。`,"success");
        return;
      }
      if(state.input.profile_runs&&state.source.kind==="scene"&&!await checkProfileSource(state.source,seq))return;
      const source=state.source,owner=creationOwner();let pin=null;
      if(source.kind==="scene") {pin=creationPin(await api("dump-deidentified"),source.base_scene);assertCreationOwner(owner,pin.revision);}
      if(seq!==state.sequence||revision!==state.revision)throw new Error("設定已改變，請更新預覽後再建立。");
      assertSourceHistory();
      if(state.source.context_id!==contextId())throw new Error("目前專案已切換，請重新選取來源並更新預覽。");
      assertPlanProjection();
      const record={id:crypto.randomUUID(),name:$("smModelName").value.trim()||"未命名空間",created_at:new Date().toISOString(),source:{kind:state.source.kind,placement_id:state.source.placement_id,boundary_id:state.source.boundary_id,scene_hash:state.result.source_sha256,...(state.input.mode==="plan"?{projection:copy(state.source.projection)}:{})},input:copy(state.input),result:copy(state.result)};
      await attachSourceIdentity(record,owner,pin);
      if(record.input.profile_runs)await GeometryProject.validateSpaceModelHashes(record);
      assertCreationOwner(owner,pin?.revision??null);
      if(seq!==state.sequence||revision!==state.revision||state.previewRevision!==revision||state.source!==source)throw new Error("設定或預覽已改變，未建立模型；請重新預覽。");
      assertSourceHistory();assertPlanProjection();
      if(state.reconstruction){
        const selected=state.reconstruction;assertReconstructionEntry(true,record.input);
        const prepared=await ReferenceWorkspace.prepareReconstructionModel(record,selected.recordId,owner.model,{scopeMode:selected.plan.completeness});
        assertCreationOwner(owner,pin?.revision??null);
        if(seq!==state.sequence||revision!==state.revision||state.previewRevision!==revision||state.source!==source||state.reconstruction!==selected)
          throw new Error('建立期間來源、預覽或明選高度已變更，未建立模型與核對。');
        assertSourceHistory();assertPlanProjection();assertReconstructionEntry(true,record.input);
        ReferenceWorkspace.commitReconstructionModel(prepared);
      }else ReferenceWorkspace.addSpaceModel(record);
      draft=null;state.createdId=record.id;state.recordSignature=JSON.stringify(record);state.phase="created";message(`「${record.name}」已加入目前專案，尚未保存成檔案。請按「保存專案 .gcanvas」，之後可完整重開。`,"success");renderResult(state.result,false);refresh();
    }catch(e){if(seq===state.sequence){state.phase="error";state.previewRevision=-1;message(e.message,"error");}}
    finally{updateActions();}
  }
  let libraryReadSignature = "";
  function syncModelReadPresentation() {
    const read=ReferenceWorkspace.getModelReadState?.() || {phase:"ready",message:""};
    if(libraryReadSignature!==JSON.stringify(read))sectionProfileLibraryList();
  }
  function sectionProfileLibraryList() {
    const list = $("smLibraryList"), models = ReferenceWorkspace.getSpaceModels?.() || [], runs = window.SectionProfileWorkspace?.runCount || 0;
    const read=ReferenceWorkspace.getModelReadState?.() || {phase:"ready",message:""};
    libraryReadSignature=JSON.stringify(read);
    const count=read.phase==="loading"?"載入中":read.phase==="unavailable"?"未載回":String(models.length+runs);
    $("smModelCount").textContent=count;
    if($("spaceModelCount"))$("spaceModelCount").textContent=count;
    list.setAttribute("aria-busy",String(read.phase==="loading"));
    // A late profile read must not replace saved-model cards or their open source inspectors.
    for (const button of list.querySelectorAll("[data-sp-open-run]")) button.closest(".sm-model-card")?.remove();
    list.querySelector(".sm-library-empty")?.remove();
    if (runs) {
      list.insertAdjacentHTML("beforeend", SectionProfileWorkspace.libraryMarkup());
      for (const button of list.querySelectorAll("[data-sp-open-run]")) {
        button.disabled = !!(WorkspaceShell.historyBusy(dialog) || ReferenceWorkspace.busy || oc.busy);
        button.onclick = () => {
          if (!libraryActionAllowed("view")) return;
          const profile = Number(button.dataset.spProfile), run = Number(button.dataset.spOpenRun);
          close(); SectionProfileWorkspace.open(profile, run).catch(error => toast(error.message));
        };
      }
    }
    if(read.phase!=="ready")list.insertAdjacentHTML("beforeend",'<div class="sm-library-empty" role="status"><h3>'+(read.phase==="loading"?"正在載入 3D 模型…":"3D 模型尚未載回")+'</h3><p>'+esc(read.message)+'</p></div>');
    else if (!models.length && !runs) list.innerHTML = '<div class="sm-library-empty"><h3>還沒有建立空間</h3><p>選一個範例，核對預覽後按「建立空間」，它就會出現在這裡。</p><button class="sm-button sm-primary" data-sm-library-trial type="button">試用矩形範例 →</button></div>';
  }
  function refreshReconstructionSummaries() {
    const summary=id=>window.ReconstructionWorkspace?.reviewSummary?.(id)||'';
    for(const label of dialog.querySelectorAll('[data-sm-reconstruction-model]')){
      const text=summary(label.dataset.smReconstructionModel);label.textContent=text;label.hidden=!text;
    }
    const text=state.createdId?summary(state.createdId):'';
    $('smReconstructionSummary').textContent=text;$('smReconstructionSummary').hidden=!text;
  }
  function libraryList() {
    const models = ReferenceWorkspace.getSpaceModels?.() || [];
    $("smLibraryList").innerHTML=models.length?models.map(m=>`<article class="sm-model-card"><div class="sm-model-symbol" aria-hidden="true">▱</div><div><h3>${esc(m.name)}</h3><p>${wallRequirementMissing(m.input,m.result)?"材料牆缺失 · 未滿足要求":m.result.summary.closed?"封閉空間":"開放空間"} · ${m.result.summary.face_count} 個面 · ${esc(metric(m.result.summary.volume_mm3))} · 角材 ${esc(m.result.summary.timber_count||0)} 支${m.input.profile_runs?` · 拉伸件 ${m.input.profile_runs.length} 條 · 來源快照`:""}</p><small>${esc(new Date(m.created_at).toLocaleString("zh-TW"))} · 來源${m.source.kind==="example"?"範例":"面 #"+m.source.boundary_id}</small><small data-sm-reconstruction-model="${esc(m.id)}" hidden></small></div><div class="sm-model-actions"><button class="sm-button" data-sm-open-model="${esc(m.id)}" type="button">開啟 3D</button><button class="sm-button" ${m.input.mode==="plan"?"data-sm-edit-height":"data-sm-edit-model"}="${esc(m.id)}" type="button">修改模型</button><button class="sm-button sm-danger" data-sm-remove-model="${esc(m.id)}" type="button">移除</button></div></article>`).join(""):"";
    sectionProfileLibraryList();
    if(window.ReconstructionWorkspace?.reviewSummary)refreshReconstructionSummaries();
  }
  function openLibrary(){void window.SectionProfileWorkspace?.refreshLibrary();clearSnapshotNavigation();if(state.editing)cancelHeightEdit();if(!show(openLibrary))return;libraryList();$("smLibraryPanel").hidden=false;$("smMain").hidden=true;libraryLease=captureLibraryLease();dialog.classList.add("sm-in-library");WorkspaceShell.refresh(dialog);syncLibraryActions();window.dispatchEvent(new Event('space-model-view-changed'));}
  window.addEventListener("section-profile-library-changed",sectionProfileLibraryList);
  function openRecord(id, display = true) {
    const record=ReferenceWorkspace.getSpaceModels().find(m=>m.id===id); if(!record)return;
    const ctx=ReferenceWorkspace.context(),pin=JSON.stringify(record);
    // show() refreshes saved records; clear the previous signature before entering it.
    state.recordSignature=null;
    if(display&&!show(()=>{const current=ReferenceWorkspace.getSpaceModels().filter(m=>m.id===id);if(ReferenceWorkspace.context()===ctx&&current.length===1&&JSON.stringify(current[0])===pin)openRecord(id,display);}))return;
    state.recordSignature=null;startSource();const input=record.input,s=record.result.summary;
    // A saved definition keeps its source snapshot. Height editing changes only its explicit height.
    state.source={kind:record.source.kind,name:record.name,base_scene:input.base_scene,placement_id:record.source.placement_id,boundary_id:record.source.boundary_id,source_z:s.source_z,projection:record.source.projection?copy(record.source.projection):null,context_id:contextId()};
    state.result=copy(record.result);state.input=copy(input);state.previewRevision=state.revision;state.createdId=id;state.recordSignature=JSON.stringify(record);state.phase="created";state.readonly=true;
    savedContext=ctx;
    $("smPreviewTitle").textContent=record.name;$("smModelName").value=record.name;$("smSourceSummary").innerHTML=`<strong>${esc(record.name)}</strong><span>已建立的空間 · ${s.face_count} 個面 · 角材 ${s.timber_count||0} 支${input.profile_runs?` · 拉伸件 ${input.profile_runs.length} 條 · 來源快照`:""}${input.mode==="plan"?` · 牆高 ${esc(input.settings.height)} mm`:""}</span><small>${input.mode==="plan"?"可用「修改牆高」更新此模型。輪廓沿用保存的定義，不會自動讀取畫布的新變更。":"這是保存的各面定義。可從「已建立空間」的「修改模型」明選現行來源，保留面數、順序、朝向與用途。"}</small>`;
    $("smMode").value=input.mode;$("smSourceSelectWrap").hidden=true;$("smSettings").disabled=true;$("smConfirmFaces").checked=true;toggleMode(false);renderResult(state.result);updateActions();$("smPreview").disabled=true;setTab("preview");message(wallRequirementMissing(input,state.result)?"此保存模型的材料牆缺失，未滿足原建模要求。原記錄保留；可查看已有邊界，修改仍須完整通過預覽。":"已開啟保存的模型。可旋轉查看、匯出模型或保存專案。",wallRequirementMissing(input,state.result)?"warning":"success");
    window.dispatchEvent(new Event('space-model-view-changed'));
    if(window.ReconstructionWorkspace?.reviewSummary)refreshReconstructionSummaries();
  }
  function assertEditableRecord() {
    const editing=state.editing;
    if(!editing||editing.context_id!==contextId())throw new Error("專案已切換，這次修改已失效。請重新開啟要修改的模型。");
    const current=ReferenceWorkspace.getSpaceModels().find(m=>m.id===editing.record.id);
    if(!current||JSON.stringify(current)!==JSON.stringify(editing.record))throw new Error("位置：已建立空間／修改牆高。\n原因：原記錄與開始修改時不一致，或已不存在，這次設定無法套用。\n修改：從「已建立空間」重新開啟要修改的模型，核對目前牆高後重新輸入，再按「更新預覽」。\n診斷：原模型已被修改、移除或復原。請重新開啟模型後再修改牆高。");
    if(editing.reconstructionOwner)assertCreationOwner(editing.reconstructionOwner);
  }
  function beginHeightEdit(id = state.createdId) {
    const record=ReferenceWorkspace.getSpaceModels().find(m=>m.id===id);
    if(!record)return;
    if(record.input.mode==="faces") {
      if(typeof window.ModelUpdateApp?.open!=="function"){message("目前缺少來源更新能力，未修改模型。","warning");return;}
      close();void window.ModelUpdateApp.open(id);return;
    }
    if(record.input.mode!=="plan")return;
    if(!state.viewer&&!show(()=>beginHeightEdit(id)))return;
    openRecord(id);
    const reconstructionReview=!!window.ReconstructionWorkspace?.hasReview?.(record.id);
    state.editing={record:copy(record),context_id:contextId(),...(reconstructionReview?{reconstructionReview:true,reconstructionOwner:creationOwner()}:{})};state.createdId=null;state.phase="editing";state.previewRevision=-1;
    if(window.ReconstructionWorkspace){$('smReleaseReconstructionWrap').hidden=!reconstructionReview;$('smReleaseReconstruction').checked=false;}
    $("smEditHeight").value=record.input.settings.height;$("smConfirmFaces").checked=false;
    $("smHeightEditSummary").textContent=`目前牆高 ${record.input.settings.height} mm，牆底 ${record.input.settings.bottom} mm。此處沿用保存來源只改牆高；採用現行畫布來源須另行明選及核對差異。`;
    $("smResultBadge").textContent="原模型 · 修改後請更新預覽";$("smResultBadge").dataset.state="stale";
    updateActions();setTab("setup");$("smHeightEditPanel").scrollIntoView({block:"start"});$("smEditHeight").focus();
    message("輸入新牆高後，按「更新預覽」。只有核對並按「更新空間」才會修改原模型。");
  }
  function cancelHeightEdit() {
    const id=state.editing?.record.id;if(!id)return;
    if(ReferenceWorkspace.getSpaceModels().some(m=>m.id===id))openRecord(id,dialog.open);
    else {startSource();state.phase="empty";updateActions();}
    message("已取消牆高修改，未改動已保存的模型。");
  }
  function refresh() {
    libraryList();
    syncLibraryActions(); WorkspaceShell.refresh(dialog);
    if(state.editing && state.committingId!==state.editing.record.id) {
      try { assertEditableRecord(); }
      catch(e) {state.controller?.abort();state.sequence++;state.editing=null;state.source=null;state.result=null;state.input=null;state.createdId=null;state.previewRevision=-1;state.phase="stale";state.viewer?.setObjects([]);$("smPreviewDetails").hidden=true;$("smSourceSummary").textContent="這次修改已失效。請從「已建立空間」重新開啟模型。";$("smResultBadge").textContent="模型已變更，請重新開啟";for(const id of ["smVolume","smClearance","smWallVolume","smTimberVolume"])$(id).textContent="—";message(e.message,"warning");updateActions();}
    }
    if(state.createdId && state.recordSignature && dialog.open && !$('smMain').hidden) {
      const current=ReferenceWorkspace.getSpaceModels().find(m=>m.id===state.createdId);
      if(current && JSON.stringify(current)!==state.recordSignature){openRecord(current.id);message("模型已更新或復原，目前顯示專案中的最新保存內容。");return;}
    }
    if(state.createdId && !(ReferenceWorkspace.getSpaceModels?.()||[]).some(m=>m.id===state.createdId)){clearSnapshotNavigation();state.viewer?.setObjects([]);state.result=null;state.createdId=null;state.previewRevision=-1;state.phase="stale";message("這個模型已移除或復原。請重新選取來源再建立。","warning");updateActions();}
    if(state.source&&state.source.context_id!==contextId()&&state.previewRevision===state.revision){state.previewRevision=-1;message("目前專案已切換。請重新選擇來源，以免使用上個專案的預覽。","warning");updateActions();}
  }
  function invalidateLiveSource(force=false) {
    const source=state.source;
    if(!source||source.kind!=="scene"||state.readonly||state.editing||state.createdId||state.projectionPending||state.phase==="stale")return;
    if(!force&&source.context_id===contextId()&&(sameSourceHistory(source.history_token)||onlyProjectionChanged(source)))return;
    state.controller?.abort();state.sequence++;state.previewRevision=-1;state.phase="stale";$("smConfirmFaces").checked=false;
    message("來源或歷史已變更。請重新「使用目前面」，核對納入清單後再預覽。","warning");updateActions();
  }
  function exportModel(){const pack=state.result?.[$("smExportKind").value];if(!pack){message("這個結果尚未確定，沒有可匯出的模型。","warning");return;}const a=document.createElement("a"),url=URL.createObjectURL(new Blob([JSON.stringify(pack,null,2)],{type:"application/json"}));a.href=url;a.download=($("smModelName").value.trim()||"空間").replace(/[\\/:*?"<>|]/g,"_")+"-"+$("smExportKind").value+".model.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);message("模型下載已開始；.model.json 保留完整定義與推導資料。","success");}
  $("smActivateIdentity").onclick=()=>{void activateIdentity();};
  $("smClose").onclick=close;$("smTryTimberFrame").onclick=()=>openExample("timber-frame"); $("smTryRectangle").onclick=()=>openExample();$("smTryLShape").onclick=()=>openExample("l-shape");$("smWelcomeTry").onclick=()=>openExample();$("smUseCurrent").onclick=()=>openCurrentFace();$("smLibrary").onclick=openLibrary;$("smBackToBuild").onclick=buildView;
  $("smBackToTimbers").onclick=async()=>{const source=state.source;if(!source||source.kind!=="scene"||source.context_id!==contextId())return;close();if(oc.edit?.bid!==source.boundary_id)await enterFocus("face",source.boundary_id);if(source.context_id!==contextId())return;fiShowTab("timber");if(innerWidth<=680)openPanel("right",$("workspaceToggleRight"));};
  $("smTabPreview").onclick=()=>setTab("preview");$("smTabSetup").onclick=()=>setTab("setup");$("smPreview").onclick=preview;$("smCreate").onclick=create;$("smConfirmFaces").onchange=updateActions;
  $("smCurrentSourceUpdate").onclick=()=>{const id=state.editing?.record.id;if(id){close();void window.ModelUpdateApp.open(id);}};
  $("smEditHeightButton").onclick=()=>beginHeightEdit();$("smCancelHeightEdit").onclick=cancelHeightEdit;$("smEditHeight").addEventListener("input",stale);
  $('smReleaseReconstruction').addEventListener('change',updateActions);
  $('smReconstructionSubset').addEventListener('change',stale);
  $("smSetProjection").onclick=editProjection;
  $('smConfirmProjection').onclick=confirmProjection;
  $('smProjectionView').onchange=()=>{const pending=state.projectionPending;cancelProjectionConfirmation();updateActions();if(pending)message('觀看方向已變更，請重新確認用途與觀看方向。');};
  $('smBottomZero').onclick=()=>{if(state.reconstruction)return;$('smBottom').value='0';stale();message('牆底已明確設為 0 mm；圖面維持原來的 z。確認設定後按「更新預覽」。');$('smBottom').focus();};
  dialog.addEventListener("cancel",()=>{viewerOpenSequence++;state.viewerLoading=false;rememberDraft();cancelProjectionConfirmation();cancelSourceLoad();});
  dialog.addEventListener("close",()=>{libraryLease=null;viewerOpenSequence++;clearSnapshotNavigation();state.viewerLoading=false;rememberDraft();cancelProjectionConfirmation();cancelSourceLoad();if(state.editing)cancelHeightEdit();window.dispatchEvent(new Event('space-model-view-changed'));});
  const reviewJump=()=>{setTab("setup");if(state.result&&state.previewRevision===state.revision){$('smReviewFaces').open=true;$("smPreviewDetails").scrollIntoView({block:"start"});}};$("smReviewJump").onclick=reviewJump;
  $('smMobileNext').onclick=()=>{setTab('setup');if(state.result&&state.previewRevision===state.revision&&!state.createdId)$('smConfirmFaces').focus({preventScroll:true});};
  $("smSourceSelect").onchange=()=>{const next=state.reconstruction?openReconstruction(state.reconstruction.recordId,$('smSourceSelect').value):openCurrentFace($('smSourceSelect').value);void next.catch(error=>message(error.message,'error'));};$("smMode").onchange=()=>toggleMode();$("smFit").onclick=()=>state.viewer?.fit();
  for(const id of ["smShowSpace","smShowWalls","smShowTimbers","smShowRoof"])$(id).onchange=()=>drawResult();
  dialog.querySelectorAll("[data-sm-view]").forEach(button=>button.onclick=()=>{state.viewer?.setView(button.dataset.smView);dialog.querySelectorAll("[data-sm-view]").forEach(b=>{b.classList.toggle("active",b===button);b.setAttribute("aria-pressed",String(b===button));});});
  $("smSettings").addEventListener("input",()=>{stale();$("smObstacleCount").textContent=String(dialog.querySelectorAll("[data-sm-obstacle]:checked").length);});
  $("smModelName").addEventListener("input",()=>{if(state.createdId)message("若要以新名稱建立模型，請重新選擇來源。此處不會改動已保存的模型。","warning");});
  $("smExport").onclick=exportModel;
  const finishFacePane=document.createElement('section');finishFacePane.id='smFinishFaceSource';finishFacePane.hidden=true;finishFacePane.className='sm-section';finishFacePane.setAttribute('aria-label','由保存空間面建立獨立完成面');$('smGeneratedFaces').after(finishFacePane);
  $('smGeneratedFaces').addEventListener('click',event=>{
    const button=event.target.closest('[data-sm-finish-face]');if(!button||button.disabled||!spaceFinishCopyAvailable())return;
    void finishFaceController().prepare(Number(button.dataset.smFinishFace)).catch(error=>message(error.message,'error'));
  });
  finishFacePane.addEventListener('click',event=>{
    if(!finishFaceEntry)return;
    const run=action=>void action().catch(error=>message(error.message,'error'));
    if(event.target.closest('[data-sm-finish-preview]'))run(()=>finishFaceEntry.preview());
    else if(event.target.closest('[data-sm-finish-confirm]'))run(()=>finishFaceEntry.confirm());
    else if(event.target.closest('[data-sm-finish-open]'))run(()=>finishFaceEntry.open());
    else if(event.target.closest('[data-sm-finish-cancel]'))run(()=>finishFaceEntry.cancel());
  });
  finishFacePane.addEventListener('change',event=>{
    if(!finishFaceEntry)return;const el=event.target,run=action=>void action.catch(error=>message(error.message,'error'));
    if(el.dataset.smSfc&&el.tagName==='SELECT')run(finishFaceEntry.update(el.dataset.smSfc,el.value));
    else if(el.dataset.smSfcFixity){const [loop,edge]=el.dataset.smSfcFixity.split(':').map(Number);run(finishFaceEntry.update('fixity',{loop,edge,value:el.value}));}
    else if(el.dataset.smSfcObstacle)run(finishFaceEntry.update('obstacle',{ref:el.dataset.smSfcObstacle,checked:el.checked}));
  });
  finishFacePane.addEventListener('input',event=>{
    const el=event.target;if(!finishFaceEntry||el.tagName!=='INPUT'||!el.dataset.smSfc)return;
    void finishFaceEntry.update(el.dataset.smSfc,el.value,{quiet:true}).catch(error=>message(error.message,'error'));
  });
  dialog.addEventListener('close',()=>{void finishFaceEntry?.cancel().catch(error=>message(error.message,'error'));});
  $("smLibraryList").addEventListener("click",e=>{const open=e.target.closest("[data-sm-open-model]"),edit=e.target.closest("[data-sm-edit-height]")||e.target.closest("[data-sm-edit-model]"),remove=e.target.closest("[data-sm-remove-model]"),trial=e.target.closest("[data-sm-library-trial]");if(!(open||edit||remove||trial)||!libraryActionAllowed(remove?'remove':'view'))return;if(open)openRecord(open.dataset.smOpenModel);else if(edit)beginHeightEdit(edit.dataset.smEditHeight||edit.dataset.smEditModel);else if(remove){ReferenceWorkspace.removeSpaceModel(remove.dataset.smRemoveModel);refresh();}else if(trial)openExample();});
  window.addEventListener("space-models-changed",refresh);
  window.addEventListener("face-projections-changed",projectionChanged);
  $("btnSpaceModelTrial")?.addEventListener("click",()=>openExample());$("btnSpaceModels")?.addEventListener("click",openLibrary);
  window.addEventListener("project-info-changed",()=>{invalidateLiveSource();if(window.ReconstructionWorkspace?.reviewSummary)refreshReconstructionSummaries();syncModelReadPresentation();});
  window.addEventListener("geometry-definition-changed",()=>invalidateLiveSource(true));
  syncModelReadPresentation();
  probeCapabilities();
  void probeSpaceFinishCopy();
  if(["#space-model-v1","#timber-space-v1"].includes(location.hash)) { const deadline=Date.now()+30000; const autoOpen=()=>{if(connection.phase==="ready")openExample(location.hash==="#timber-space-v1"?"timber-frame":"rectangle");else if(Date.now()<deadline)setTimeout(autoOpen,150);};setTimeout(autoOpen,0); }
  return {openCurrentFace,openReconstruction,openLibrary,openExample,close,refresh,settleSpaceFinishCopy,snapshotRecord,authorizeSnapshotSchedule,selectSnapshotTimber,snapshot:()=>({phase:state.phase,sourceKind:state.source?.kind||null,reconstructionRecordId:state.reconstruction?.recordId||null,resultSummary:state.result?copy(state.result.summary):null,createdId:state.createdId,editingId:state.editing?.record.id||null,supportsTimbers,supportsProfileRuns,timberCandidates:copy(state.source?.timbers||[]),profileRunCandidates:copy(state.source?.profileRuns||[]),profileUnavailable:state.source?.profileUnavailable||0,stale:state.previewRevision!==state.revision,previewRevision:state.previewRevision,inputRevision:state.revision,viewer:state.viewer?.getState()||null})};
})();
