/* Exact provider excerpt from PR #514 head 76d5f43f8cde0d9c7eae8e1cd185c7a52c25b823,
 * geometry-web/grid-system-workspace.js, queue through retireForExternalPreview.
 * It is a pinned compatibility fixture, never shipped or used as a grid oracle.
 * DOM/input ports are supplied by test_h4_reload_native.js; cancellation uses
 * the real bridge. This is provider integration evidence, not R14 browser UI.
 */
  // Only native preview/query owns candidate geometry. This queue serializes
  // prepare/query/cancel, including a response arriving after its editor left.
  let candidateQueue=Promise.resolve(),candidateOwner=null;
  const queueCandidate=run=>{const next=candidateQueue.then(run);candidateQueue=next.catch(()=>{});return next;};
  const candidateInput=s=>JSON.stringify([rawForm(s),ruleDraftValue(s)]);
  const candidateSelector=s=>s.sel?`cell ${s.sel.map(String).join(' ')}`:
    `rect ${s.camera.map((n,i)=>Math.max(-LIMIT,Math.min(LIMIT,i<2?Math.floor(n):Math.ceil(n)))).join(' ')} mode sample limit 32`;
  const candidateKey=s=>JSON.stringify([candidateInput(s),candidateSelector(s)]);
  const candidateCurrent=job=>current(job.s)&&job.session===connection.session&&!job.s.nativeChanged&&
    job.generation===job.s.candidateGeneration&&job.key===candidateKey(job.s);
  function clearCandidate(s,note=''){
    if(!s)return;
    clearTimeout(s.candidateTimer);s.candidateTimer=null;s.candidateGeneration=(s.candidateGeneration||0)+1;
    s.candidate=null;s.candidateNote=note;
  }
  async function cancelCandidateOwner(){
    const job=candidateOwner;if(!job)return {ok:true};
    // A different native session/project must never receive an old, unscoped cancel.
    if(job.session!==connection.session||job.s.context!==ReferenceWorkspace.context()||
       job.s.contextToken!==ReferenceWorkspace.getProjectState().contextToken){candidateOwner=null;return {ok:true};}
    if(ReferenceWorkspace.getProjectInfo().editingBlocked)throw Error('目前編輯權限或專案狀態已暫停，未取消候選。');
    const result=await apiRequest('line cancel-preview',null,job);
    if(!result.ok)throw Error(result.error||'候選取消尚未確認，請重新連線後再操作。');
    if(candidateOwner===job)candidateOwner=null;
    return result;
  }
  function endCandidate(s,note=''){
    if(!s)return Promise.resolve({ok:true});
    clearCandidate(s,note);s.candidateSuppressed=candidateInput(s);
    return queueCandidate(()=>candidateOwner?.s===s?cancelCandidateOwner():{ok:true});
  }
  const ownsCandidateCleanup=(cmd,permit)=>cmd==='line cancel-preview'&&!!permit&&permit===candidateOwner;
  const ownsCandidatePreview=(cmd,permit)=>!!permit&&permit===candidateOwner&&cmd==='line preview '+permit.command;
  function beforeNativeRequest(cmd,permit){
    if(permit&&permit===candidateOwner)return null;
    if(!/^(?:line(?:\s|$)|drag |reset$|default$|undo$|redo$|loadfile |load-(?:prepare|confirm|cancel)\b|(?:engineering|assembly|section-profile|panel-fill|definition-import|timber-edit|boundary-pair|framing-template)-(?:preview|prepare|confirm|cancel)\b|pf6-)/.test(cmd))return null;
    const s=candidateOwner?.s||state;
    if(!s||!candidateOwner&&!s.candidateTimer&&!s.candidate&&!s.candidatePending)return null;
    return retireForExternalPreview();
  }
  function retireForExternalPreview(){
    // HTTP prepare entry points call this before obtaining their own lease.
    // Await even after close(): a retired prepare may still own the queue.
    for(const s of new Set([candidateOwner?.s,state].filter(Boolean))){
      clearCandidate(s,'候選已取消；重新修改輸入即可再預覽。');
      s.candidateSuppressed=candidateInput(s);
      if(current(s))drawGrid(s);
    }
    return queueCandidate(cancelCandidateOwner);
  }

