/* PF-4B displays native D29 values inside the existing face inspector. */
window.PanelFillSnapshotWorkspace=(()=>{
  'use strict';
  const M=window.PanelFillSnapshotSession;
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const list=value=>Array.isArray(value)?value:[],retired=new Set();let active=null;
  const option=(value,text,selected)=>`<option value="${esc(value)}"${value===selected?' selected':''}>${esc(text)}</option>`;
  function gridValues(grid){
    if(!grid)return '';
    const rows=[['面材尺寸','panel'],['縫寬','gap'],['起點','anchor'],['相鄰列錯開量','stagger']];
    return `<table class="pf-readable-table" data-pf-columns="3"><caption>原生 D29 兩軸值（mm）</caption><thead><tr><th>欄位</th><th>U 軸</th><th>V 軸</th></tr></thead><tbody>${rows.map(([label,key])=>`<tr><th>${label}</th>${['u','v'].map(axis=>`<td data-pf4b-value="${axis}.${key}">${esc(grid[axis+'Definition']?.[key]??(key==='stagger'?'未設定':'未確認'))}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  function results(s){
    if(s.phase==='committed'){
      const grid=s.committedGrid;
      if(!grid)return '<p role="alert">確認結果已取得；新格識別未確認，請返回重新讀取正式來源。</p>';
      return `<section class="pf-results" aria-label="已確認的獨立網格"><h3 data-pf4b-formal-id="${grid.id}">已建立一般 D29 #${grid.id}</h3><p>${esc(grid.name)} · 主支方向：${esc(grid.mainAlong===null?'無':String(grid.mainAlong).toUpperCase())}</p><p>快照已獨立保存。修改來源鋪排不會更新此網格；修改此網格也不會改動來源鋪排。</p>${gridValues(grid)}<button type="button" data-pf4b-action="open-grid">開啟此網格的既有編輯器</button></section>`;
    }
    const p=s.candidate;if(!p)return '';
    const grid=list(p.after?.geometry?.gridSystems).find(g=>g.id===s.gridId);
    return `<section class="pf-results" data-pf4b-preview aria-label="原生獨立網格候選"><h3>${p.valid?'即將建立':'尚不可確認'}：普通 D29 候選 #${s.gridId}</h3><p>尚未寫入正式場景。確認後為獨立數值，不跟隨鋪排、材料或參數卡。</p>${grid?`<p>${esc(grid.name)} · 主支方向：${esc(grid.mainAlong===null?'無':String(grid.mainAlong).toUpperCase())}</p>${gridValues(grid)}`:''}${list(p.violations).length?`<div role="alert"><h4>原生拒絕原因</h4><ul>${p.violations.map(v=>`<li>${esc(v.clause||v.code||'原生檢查')}：${esc(v.message||v.actual||'未通過')}</li>`).join('')}</ul></div>`:''}<details><summary>查看完整原生 D29 候選定義</summary><pre>${esc(JSON.stringify(grid??null,null,2))}</pre></details></section>`;
  }
  function markup(v){
    const s=v.session,d=v.draft,committed=s.phase==='committed',locked=s.pending||s.retired||committed;
    const fill=list(s.snapshot?.panelFills).find(f=>f.definition.id===s.fillId),finish=list(s.snapshot?.finishSurfaces).find(f=>f.id===fill?.definition.finishSurfaceId);
    return `<section class="pf-workspace pf4b-workspace" data-pf4b-workspace="${s.boundaryId}" aria-labelledby="pf4bTitle"><div class="pf-heading"><h2 id="pf4bTitle" tabindex="-1">取獨立網格快照</h2><button type="button" data-pf4b-action="close"${s.pending?' disabled':''}>返回完成面與鋪排</button></div><p>${esc(finish?.name||'完成面')} · 正式鋪排 #${s.fillId}</p><p class="pf-status" data-pf4b-status="${s.phase}" role="status" aria-live="polite">${esc(s.reason)}</p><fieldset${locked?' disabled':''}><legend>明取當下數值</legend><label>快照名稱<input data-pf4b-field="name" value="${esc(d.name)}" maxlength="96" autocomplete="off"></label><label>主支方向<select data-pf4b-field="mainAlong">${option('','請明選',d.mainAlong)}${option('none','無主支方向',d.mainAlong)}${option('u','主支沿 U',d.mainAlong)}${option('v','主支沿 V',d.mainAlong)}</select></label><p>此份快照獨立於來源鋪排；名稱只是標示，不建立跟隨關係。</p></fieldset>${results(s)}<details><summary>本次快照範圍</summary><p>取來源鋪排當下經原生確認可表示的兩軸數值，建立一般網格來源。之後可各自修改、保存、復原與重做；不會自動把新格套用到面上。</p><p>本片支援原生接受的規則型鋪排；局部板縫覆寫的完整表示尚未提供。若原生拒絕，請依診斷修正來源，不會自動換成近似格線。</p></details><div class="pf-actions"><button type="button" data-pf4b-action="preview"${locked?' disabled':''}>預覽獨立快照</button><button type="button" data-pf4b-action="confirm"${s.confirmable?'':' disabled'}>確認建立（一筆歷史）</button><button type="button" data-pf4b-action="cancel"${s.busy?' disabled':''}>${committed?'返回鋪排結果':'取消本次快照'}</button></div></section>`;
  }
  function display(){if(!active)return;const pane=document.querySelector('#faceInspectorContent [data-fi-pane="prop"]');if(pane)render(pane,active.session.boundaryId,true);}
  function render(pane,bid,force=false){
    const v=active;if(!v||v.session.boundaryId!==Number(bid))return false;
    if(pane.id==='faceInspectorContent')pane=pane.querySelector('[data-fi-pane="prop"]')||pane;
    if(!force&&pane.querySelector('[data-pf4b-workspace]')===v.region)return true;
    const focused=v.region?.contains(document.activeElement)?document.activeElement:null,field=focused?.dataset.pf4bField,action=focused?.dataset.pf4bAction;
    const range=focused?.tagName==='INPUT'?[focused.selectionStart,focused.selectionEnd]:null;
    pane.innerHTML=markup(v);const region=pane.querySelector('[data-pf4b-workspace]');v.region=region;
    region.addEventListener('input',event=>change(v,event));region.addEventListener('change',event=>change(v,event));
    region.addEventListener('click',event=>{const button=event.target.closest('[data-pf4b-action]');if(button&&!button.disabled){event.preventDefault();void act(v,button.dataset.pf4bAction);}});
    region.addEventListener('keydown',event=>{if(event.isComposing||event.keyCode===229)return;if(event.key==='Escape'){event.preventDefault();event.stopPropagation();void act(v,'cancel');}if(event.key==='Enter'&&event.target.matches('input,select'))event.preventDefault();});
    const target=field?region.querySelector(`[data-pf4b-field="${field}"]`):action?region.querySelector(`[data-pf4b-action="${action}"]`):null;
    const focus=target&&!target.disabled&&!target.closest('fieldset[disabled]')?target:region.querySelector('#pf4bTitle');
    focus?.focus({preventScroll:true});if(range&&range[0]!==null&&focus?.setSelectionRange)try{focus.setSelectionRange(...range);}catch(_){}return true;
  }
  function change(v,event){
    if(v!==active||v.session.pending||v.session.retired||v.session.phase==='committed')return;
    const el=event.target,key=el.dataset.pf4bField;if(!['name','mainAlong'].includes(key))return;
    if(event.type==='input'&&el.tagName==='SELECT'||event.type==='change'&&el.tagName==='INPUT')return;
    v.draft[key]=el.value;
  }
  async function back(v){
    if(active!==v)return;active=null;
    await window.PanelFillWorkspace.resumeBuilder(v.session.boundaryId,v.session.fillId,v.trigger);
    const button=document.querySelector(`[data-pf-action="grid-snapshot"][data-pf-fill-id="${v.session.fillId}"]`),actions=button?.closest('[data-pf-fill-actions]');if(actions)actions.open=true;
    button?.focus({preventScroll:true});ReferenceWorkspace.present?.();
  }
  async function act(v,action){
    if(active!==v)return;const s=v.session;
    try{
      if(action==='close'){if(s.pending){s.reason='請先取消或確認本次快照；結果待查時須先核對原回執。';display();return;}await back(v);return;}
      if(action==='cancel'){if(s.phase==='committed'){await back(v);return;}await s.cancel();if(s.phase==='cancelled'&&!s.pending)await back(v);return;}
      if(action==='preview'){
        if(!['none','u','v'].includes(v.draft.mainAlong))throw Error('請明選主支方向，包含「無主支方向」。');
        await s.preview({name:v.draft.name,mainAlong:v.draft.mainAlong});
      }
      if(action==='confirm'){
        const r=await s.confirm();if(r?.ok&&s.phase==='committed'){
          const context=ReferenceWorkspace.context(),frame=ReferenceWorkspace.history.frame,session=connection.session;
          const current=()=>active===v&&ReferenceWorkspace.context()===context&&ReferenceWorkspace.history.frame===frame&&connection.session===session;
          await renderObjects({current});if(current())await feAfterChange(current);
        }
      }
      if(action==='open-grid'){
        if(s.phase!=='committed'||s.pending||!s.committedGrid)throw Error('請先取得本次成功確認回執。');
        const id=s.committedGrid.id;active=null;
        if(!window.PanelFillWorkspace.close()){active=v;display();return;}
        await GridSystemEditor.open(id);return;
      }
      if(active===v)display();ReferenceWorkspace.present?.();
    }catch(error){if(active===v){s.reason=(s.phase==='committed'?'快照已確認，畫面重讀未完成：':'')+error.message;display();}}
    finally{if(s.retired)await finishRetirement(s);}
  }
  function open(parent,fillId,trigger){
    if(active)return false;
    const s=new M.Session({host:ReferenceWorkspace,transport:{post:panelFillSnapshotPost,command:panelFillSnapshotCommand},boundaryId:parent.boundaryId,fillId,gridId:parent.ids?.gridSystem,revision:parent.contract.revision,snapshot:parent.snapshot,sources:parent.sources,onChange:display});
    active={session:s,draft:{name:`試排 ${fillId} 快照`,mainAlong:''},trigger};display();return true;
  }
  function close(){if(!active)return true;if(active.session.pending){active.session.reason='請先取消或確認快照；結果待查時只核對原回執。';display();return false;}active=null;return true;}
  function invalidate(reason){if(active){active.session.invalidate(reason);display();}}
  async function cleanRetired(s){
    if(!retired.has(s)||s.busy)return;
    if(s.pending){if(s.cleanupToken!==null&&!['ready','loading'].includes(connection.phase))return;await s.cancel();}
    if(!s.pending)retired.delete(s);ReferenceWorkspace.present?.();
  }
  async function finishRetirement(s){try{await cleanRetired(s);}catch(error){connectionFailed(error.message);}}
  async function recoverRetired(){for(const s of retired)await cleanRetired(s);}
  function retireContext(){if(!active)return;const s=active.session;active=null;s.retire();if(s.pending){retired.add(s);return finishRetirement(s);}}
  async function settleRecovered(command,result,origin){
    for(const s of [...(active?[active.session]:[]),...retired]){
      if(await s.settleRecovered(command,result,origin)){if(!s.pending)retired.delete(s);display();ReferenceWorkspace.present?.();return true;}
    }return false;
  }
  function isRecoveryCancel(command){return [...(active?[active.session]:[]),...retired].some(s=>s.owner.session===connection.session&&s.cleanupToken!==null&&command==='engineering-cancel '+s.cleanupToken);}
  window.addEventListener('geometry-definition-changed',event=>{if(active?.session.pendingCommand===event.detail?.command)return;invalidate('來源已改變；舊快照不能確認，請取消後重新取值。');});
  window.addEventListener('space-models-changed',()=>{if(active&&!active.session.busy&&!active.session.current()&&active.session.phase!=='committed')invalidate('原專案、面或來源已改變；請先取消本次快照。');});
  return {open,render,close,invalidate,retireContext,recoverRetired,settleRecovered,isRecoveryCancel,mayLeave:()=>close(),activeFor:bid=>active?.session.boundaryId===Number(bid),get pending(){return !!active&&(active.session.pending||active.session.phase==='editing')||[...retired].some(s=>s.pending);},get isOpen(){return !!active;},_test:{markup,gridValues}};
})();
