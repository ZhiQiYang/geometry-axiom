/* #116 B: presentation adapter for the existing face commands and op panel.
   Visual measurements come from the supplied menu-v2 / prototype B; model
   authority stays in feRunAction, feStartOp, emitBoundary and ReferenceWorkspace.
   K4 PR-a: opening / closing, rendering, keyboard, clamping and the "still current?" re-check
   before an item runs live in context-menu-shell.js; this file keeps what is face-specific --
   the model, the stamp, the write guard, the item effects and the side form (#feOpPanel). */
(function () {
  'use strict';
  const menu = document.getElementById('feCtxMenu');
  const panel = document.getElementById('feOpPanel');
  const vp = document.getElementById('faceEditorViewport');
  // Keep the unique form, but escape workspace stacking while B is open.
  const panelHome=document.createComment('#116 existing operation panel home');
  panel.before(panelHome);document.body.append(menu);
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(n, Math.max(lo, hi)));
  // 範圍限制（決策包第 10 題 H3-3），不是條文規定：D45 921 確認後的是一般 D7 角材，R41 2597 允許在派生承載面上放置。
  function readonlyReason() {
    if (oc.edit?.readonly) return '這一版還沒開放在派生承載面上編輯角材；此頁僅供查看。';
    if (fe.sel?.kind === 'skeleton') return '這一版還沒開放從骨架疊圖編輯這支角材；疊圖僅供查看。';
    return '';
  }
  function stamp() {
    const p=ReferenceWorkspace.getProjectState(),h=ReferenceWorkspace.history;
    return {edit:oc.edit, focus:oc.focus, context:ReferenceWorkspace.context(),
      projectId:p.id, contextToken:p.contextToken, revision:p.revision,
      nativeRevision:ReferenceWorkspace.getEvidenceState().nativeRevision,
      frame:h.frame, undo:h.undo.at(-1), redo:h.redo.at(-1), group:h.group,
      session:connection.session, phase:connection.phase, navigation:oc.navigationSequence,
      loops:JSON.stringify(oc.bmap[oc.edit?.bid]), selection:JSON.stringify(fe.sel),
      timbers:[...fe.timberSelection].sort().join(','), tool:fe.tool, readonly:readonlyReason()};
  }
  function current(s) {
    const p=ReferenceWorkspace.getProjectState(),h=ReferenceWorkspace.history;
    return !!s && s.edit === oc.edit && s.focus === oc.focus &&
      s.context === ReferenceWorkspace.context() && s.frame === h.frame &&
      s.projectId === p.id && s.contextToken === p.contextToken && s.revision === p.revision &&
      s.nativeRevision === ReferenceWorkspace.getEvidenceState().nativeRevision &&
      s.undo === h.undo.at(-1) && s.redo === h.redo.at(-1) && s.group === h.group &&
      s.session === connection.session && s.phase === connection.phase && s.navigation === oc.navigationSequence &&
      s.loops === JSON.stringify(oc.bmap[oc.edit?.bid]) &&
      s.selection === JSON.stringify(fe.sel) && s.timbers === [...fe.timberSelection].sort().join(',') &&
      s.tool === fe.tool && s.readonly === readonlyReason() && oc.focus?.t === 'face';
  }
  function writable() {
    if (readonlyReason()) return readonlyReason();
    if (oc.busy || connection.phase !== 'ready') return '正在等待目前操作完成';
    try { ReferenceWorkspace.assertEditable?.(); ReferenceWorkspace.assertAssemblyIdle(); }
    catch (error) { return error.message; }
    if (window.RoomCollectionWorkspace?.hasWork || window.RoomOutlineWorkspace?.hasWork)
      return '請先完成或取消房間草稿';
    return '';
  }
  // View-level items (zoom / grid / snap / open the right panel) never change the world, so the
  // shell exempts them from the write guard; every other item is world-level (DP-33).
  const READONLY_ACTS = ['view','fit','z100','grid','snap','props'];
  const VIEW_ACTS = [...READONLY_ACTS,'reuse','timber-copy'];
  const item = (act, label, iconName, reason = '', extra = {}) => ({act,label,iconName,reason,...(VIEW_ACTS.includes(act)?{level:'view'}:{}),...extra});
  const guidePrerequisite = () => !feSid(oc.edit?.bid) ? '游離面不能放參考線（先在檢視器「放置」）' : '';
  function model(target) {
    const views = [item('fit','顯示全部','fit'),item('z100','回到 100%',null),item('grid','顯示格點','grid','',{checked:$('faceGridToggle').checked}),item('snap','吸附格點',null,'',{checked:$('faceSnapToggle').checked})];
    if (readonlyReason()) {
      const skeleton = fe.sel?.kind === 'skeleton';
      return {title:skeleton ? `骨架角材 ${fe.sel.id}` : '派生承載面',meta:'唯讀 · 尺寸請於右欄查看',chip:'',typeIcon:skeleton?'timber':'inspect',
        tiles:[item('fit','顯示全部','fit'),item('props','在右欄查看','inspect')],
        groups:[[item('view','檢視','fit','',{sub:true})]],submenus:{view:views}};
    }
    const sel = fe.sel, loops = feCurLoops();
    const blocked = writable();
    const anchorReason = target.point ? '' : '請先在面內指定位置';
    const guideBlocked = blocked || guidePrerequisite() || anchorReason;
    let title = '畫布', meta = target.point ? `面外 · u ${target.point.x} · v ${target.point.y}` : '鍵盤選單 · 尚未指定位置', chip = '', typeIcon = 'fit';
    let tiles = [], groups = [];
    const acts = feActionsFor(sel).map(a => item(a.act, a.label, a.iconName, blocked));
    const reuseState = window.TimberEdit?.menuItems() || {copy:'角材服務尚未載入',paste:'角材服務尚未載入',repeat:'角材服務尚未載入',batch:'角材服務尚未載入'};
    const unavailable = [item('reuse','重用角材','timber','',{sub:true})];
    const reuse = [item('timber-copy','複製定義',null,reuseState.copy),item('timber-paste','貼上…',null,reuseState.paste),item('timber-repeat','重複建立…',null,reuseState.repeat)];
    const create = item('create','在此建立','plus','',{sub:true});
    const view = item('view','檢視','fit','',{sub:true});
    const props = item('props','在右欄編輯','inspect');
    if (target.kind === 'guide') {
      const guide = fe.guides.find(g => g.id === target.id);
      title = `參考線 ${target.id}`; typeIcon = 'guide';
      meta = guide ? `${guide.axis} 方向 · ${guide.offset ?? guide.off ?? ''}` : '位置引用';
      tiles = [item('guide-edit','編輯','edit',blocked), item('guide-timber','放角材','timber',blocked || (!feSid(oc.edit.bid)?'請先放置這片面':!feTimberSuggestion(oc.edit.bid,`at-line guide ${target.id}`)?.role?'請在右欄確認角材方向與角色':''))];
      groups = [[item('guide-edit','編輯位置引用…','guide',blocked)], unavailable, [view,props]];
    } else if (sel?.kind === 'edge') {
      const lp = loops[sel.loop], a = lp?.verts[sel.i], b = lp?.verts[(sel.i+1)%lp.verts.length];
      const edge = sel.loop === 0 ? feEdges(lp.verts)[sel.i] : null;
      title = sel.loop ? `孔 ${sel.loop} · 邊 ${sel.i}` : `邊 ${sel.i}`; typeIcon = sel.loop ? 'hole' : 'push';
      meta = `${sel.loop ? '孔邊' : '外環 · '+feEdgeSideName(edge)} · 長 ${a && b ? Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]) : 0}`;
      chip = lp?.fixity[sel.i] ? 'F 固定' : 'X 自由';
      tiles = acts.filter(a => a.act.startsWith('op:') || a.act === 'timber');
      const timber = tiles.find(a => a.act === 'timber');
      if (timber) {timber.label = '沿此邊放…'; timber.reason ||= !feSid(oc.edit.bid) ? '請先放置這片面，再放角材' : !feTimberSuggestion(oc.edit.bid,`at-face e${sel.i}`)?.role ? '請在右欄確認角材方向與角色' : '';}
      const fix = acts.find(a => a.act === 'fixity');
      if (fix) fix.label = lp.fixity[sel.i] ? '改為自由（F → X）' : '改為固定（X → F）';
      groups = [[fix].filter(Boolean), [create], unavailable, [view,props]];
      if (sel.loop) {
        tiles = [props];
        groups.unshift([item('op:notch','凹口…','notch','凹口／外凸／推拉只對外環邊'), item('timber','沿此邊放角材','timber','孔邊快捷放置未提供，請在右欄指定定位引用')]);
      }
    } else if (sel?.kind === 'corner') {
      title = `角 ${sel.i}`; meta = '外環凸角'; typeIcon = 'corner'; tiles = acts;
      groups = [[create], [view,props]];
    } else if (target.kind === 'concave') {
      title = `角 ${target.index}`; meta = '外環凹角'; typeIcon = 'corner';
      groups = [[item('op:corner','切角…','corner','凹角不能切角，只支援外環凸角')],[create],[view,props]];
    } else if (fe.timberSelection.size > 1 || sel?.kind === 'timber') {
      const multi = fe.timberSelection.size > 1;
      const timber = fe.timbers.find(t => t.id === sel?.id);
      title = multi ? `已選 ${fe.timberSelection.size} 支角材` : `角材 ${sel.id}`; typeIcon = 'timber';
      meta = multi ? `角材 ${[...fe.timberSelection].join('、')}` : `${timber?.A ?? '—'} × ${timber?.B ?? '—'} · 長 ${timber?.L ?? '—'}`;
      tiles = [item(multi?'timber-batch':'edit',multi?'批改欄位':'編輯欄位','edit',reuseState.batch), item('fit','顯示全部','fit'), item('delete','刪除','trash',multi?'刪除要先單選一支角材':blocked,{danger:true})];
      groups = [unavailable, [props]];
    } else if (sel?.kind === 'point') {
      title = '面內一點'; meta = `u ${sel.x} · v ${sel.y}`; typeIcon = 'plus';
      tiles = [...acts, item('guide-u','u 線','guide',guideBlocked), item('guide-v','v 線','guide',guideBlocked), item('timber-form','角材','timber',blocked || (!feSid(oc.edit.bid)?'請先放置這片面':'在右欄明選定位引用，不能以游標位置放角材'))];
      groups = [unavailable, [view]];
    } else {
      tiles = [item('fit','顯示全部','fit'),item('grid','格點','grid')];
      groups = [unavailable,[create],[view]];
    }
    const creations = [item('guide-u','u 線（水平）','guide',guideBlocked),item('guide-v','v 線（垂直）','guide',guideBlocked),
      item('op:hole','在此開口…','hole',blocked || (sel?.kind === 'point'?'':'開口要點在面內'))];
    return {title,meta,chip,typeIcon,tiles,groups,submenus:{create:creations,view:views,reuse}};
  }
  // The effect of one item. The shell has already re-checked that the menu is still current,
  // applied the level guard and the guide prerequisite before calling this.
  async function execute(a, node, state) {
    const reason = readonlyReason();
    if (reason && !READONLY_ACTS.includes(a.act)) {shell.hide();toast(reason);return;}
    if (a.act.startsWith('op:')) {
      const t = a.act.slice(3); if (!FE_OPS[t] || !feActionsFor(fe.sel).some(x=>x.act===a.act)) return;
      // R11 sheet: the side form has no card to sit beside. Close the sheet and
      // open the same #feOpPanel at its existing in-canvas home instead.
      if (state.presentation === 'sheet') {
        shell.hide(); feStartOp(t,FE_OPS[t].target,fe.sel.kind==='point'?[fe.sel.x,fe.sel.y]:fe.sel.i); return;
      }
      feStartOp(t,FE_OPS[t].target,fe.sel.kind==='point'?[fe.sel.x,fe.sel.y]:fe.sel.i);
      decoratePanel(); shell.render(); shell.position(); return;
    }
    const target = state.target;
    shell.hide();
    if (a.act==='timber-copy') await TimberEdit.copy();
    else if (a.act==='timber-paste' || a.act==='timber-repeat') TimberEdit.openCreate(a.act==='timber-repeat'?'repeat':'paste');
    else if (a.act==='timber-batch') await TimberEdit.openBatch();
    else if (a.act==='fit') $('feZoomFit').click();
    else if (a.act==='z100') $('feZoomLevel').click();
    else if (a.act==='grid' || a.act==='snap') {
      const control = $(a.act==='grid'?'faceGridToggle':'faceSnapToggle'); control.checked=!control.checked; control.dispatchEvent(new Event('change'));
    } else if (a.act==='props') {fiShowTab('prop'); if(innerWidth<=680)openPanel('right',$('workspaceToggleRight')); $('faceInspectorPane')?.focus();}
    else if (a.act==='guide-u' || a.act==='guide-v') {
      const p = target.point; feGuidePickShow(p.x,p.y,target.x,target.y);
      document.querySelector(`#feGuidePick [data-axis="${a.act==='guide-u'?'u':'v'}"]`).click();
    } else if (a.act==='guide-edit') {fiShowTab('guide'); document.querySelector(`[data-guide-edit="${target.id}"]`)?.click();}
    else if (a.act==='guide-timber') {fiShowTab('timber'); $('tbAnchor').value=`at-line guide ${target.id}`; feTimberSuggestForm({forceRole:true}); await fePlaceTimberFromForm(oc.edit.bid);}
    else if (['fixity','timber','edit','delete'].includes(a.act)) await feRunAction(a.act,{timberFields:a.act==='edit'});
  }
  function decoratePanel() {
    if (!shell.state || !fe.op) return;
    panel.classList.add('fcm-panel');
    const head=panel.querySelector('.fe-op-head');
    for(const b of panel.querySelectorAll('[data-fe-anchor]'))b.textContent=b.textContent.replace('從','距');
    if (head && !head.querySelector('.fcm-form-icon')) {
      head.insertAdjacentHTML('afterbegin',`<span class="fcm-form-icon">${icon(FE_OPS[fe.op.type].icon)}</span>`);
      const close=document.createElement('button');close.type='button';close.className='fcm-close';close.setAttribute('aria-label','關閉參數表單');close.innerHTML=FaceMenuIcons.x;
      close.addEventListener('click',cancelForm);head.append(close);
    }
    const cancel=panel.querySelector('#feOpCancel');
    if(cancel)cancel.onclick=()=>{shell.render();shell.position();menu.querySelector(`[data-fe-act="op:${shell.state?.lastOp}"]`)?.focus();};
    shell.state.lastOp=fe.op.type;
  }
  function cancelForm() {
    feCancelOp(); if(!shell.state)return;
    shell.render();shell.position();menu.querySelector(`[data-fe-act="op:${shell.state.lastOp}"]`)?.focus();
  }
  // Called by the shell once it has placed the menu card: put the side form next to it.
  function layout({left, top, mw, mh, rect:r, gap}) {
    panel.style.maxHeight=(r.height-16)+'px';
    if(fe.op && !panel.hidden){
      decoratePanel();
      const pw=Math.min(296,r.width-16), ph=panel.offsetHeight;
      panel.style.width=pw+'px';
      let px=left+mw+8, py=top;
      let side='right';
      if(px+pw>r.right-gap){px=left-pw-8;side='left';}
      if(px<r.left+gap){px=clamp(left,r.left+gap,r.right-pw-gap);py=top+mh+8;side='below';
        if(py+ph>r.bottom-gap) {py=clamp(top,r.top+gap,r.bottom-ph-gap);menu.hidden=true;side='compact';}}
      panel.dataset.formSide=side;
      panel.style.left=px+'px';panel.style.top=clamp(py,r.top+gap,r.bottom-ph-gap)+'px';
    }
    $('feActionBar').classList.add('fcm-suppressed');
  }
  function onHide(was) {
    const hadForm=!!was && !!fe.op;
    panelHome.after(panel);
    panel.classList.remove('fcm-panel');panel.style.width='';panel.style.maxHeight='';delete panel.dataset.formSide;
    $('feActionBar').classList.remove('fcm-suppressed');
    vp.classList.remove('fcm-active');
    anchor.style.display='none';
    if(hadForm)feCancelOp();
  }
  const anchor=document.createElementNS('http://www.w3.org/2000/svg','svg');
  anchor.classList.add('fcm-anchor');anchor.setAttribute('viewBox','-14 -14 28 28');anchor.innerHTML=CursorV2.anchor(0,0);vp.append(anchor);
  let openPoint=null; // snapped scene point of the pending open, for the anchor mark
  const shell = ContextMenuShell.create({
    host:'fe', menu, viewport:vp, actAttr:'data-fe-act',
    escape:value=>ReferenceWorkspace.escape(value), icon:name=>icon(name),
    model, stamp, current, guards:{world:writable},
    prerequisite:a=>['guide-u','guide-v'].includes(a.act) && guidePrerequisite(),
    isOn:a=>!!fe.op && a.act === 'op:'+fe.op.type,
    begin(x,y,target){
      if(!oc.edit || oc.focus?.t!=='face' || fe.tool!=='select' || oc.busy || fe.drag || connection.phase!=='ready')return null;
      // A keyboard menu has a screen position, not a new geometric anchor.
      // Only the already selected point may authorize a position-dependent action.
      openPoint=target?.invocation==='keyboard'
        ? (fe.sel?.kind==='point' ? {x:fe.sel.x,y:fe.sel.y} : null)
        : feSnap(fePoint({clientX:x,clientY:y}));
      return {x,y,...target,point:openPoint ? {x:Math.round(openPoint.x),y:Math.round(openPoint.y)} : null};
    },
    beforeShow(){if(readonlyReason() && fe.op)feCancelOp();document.body.append(panel);vp.classList.add('fcm-active');},
    afterShow(){if(openPoint){const p=cxFeSceneToVp(openPoint.x,openPoint.y);anchor.style.left=p.x+'px';anchor.style.top=p.y+'px';anchor.style.display='block';}if(!readonlyReason())window.TimberEdit?.prepareMenu();},
    onSync(){if(menu.hidden && !fe.op)menu.hidden=false;decoratePanel();},
    onEscape(){if(fe.op){cancelForm();return true;}return false;},
    related:node=>panel.contains(node),
    layout, onHide, execute, onError:error=>toast(error.message),
  });
  // Capture keyboard-origin contextmenu before app.js's pointer-only bubble
  // listener. Button/coordinates alone do not prove a pointer invocation.
  let keyboardEntry=null, pointerEntry=null, composing=false;
  const textOrControl=node=>!!node?.isContentEditable || !!node?.closest?.(
    'input,textarea,select,button,a,[contenteditable],[role="textbox"],#feGuidePick,#feActionBar,#feOpPanel,#feCtxMenu');
  const menuKey=event=>event.key==='ContextMenu' ||
    (event.key==='F10' && event.shiftKey && !event.altKey && !event.ctrlKey && !event.metaKey);
  function openKeyboard() {
    const r=vp.getBoundingClientRect();
    return shell.open(r.left+r.width/2,r.top+r.height/2,{invocation:'keyboard'});
  }
  function takePointer(event) {
    const pending=pointerEntry;pointerEntry=null;
    return !!pending && pending.target===event.target && current(pending.stamp);
  }
  vp.addEventListener('compositionstart',()=>{pointerEntry=null;composing=true;keyboardEntry=null;});
  vp.addEventListener('compositionend',()=>{composing=false;});
  vp.addEventListener('keydown',event=>{
    if(!menuKey(event) || textOrControl(event.target))return;
    event.preventDefault();event.stopImmediatePropagation();
    pointerEntry=null;
    keyboardEntry={key:event.key};
    if(composing || event.isComposing || event.keyCode===229 || event.repeat)return;
    openKeyboard();
  },true);
  vp.addEventListener('pointerdown',event=>{
    pointerEntry=null;
    if(event.button!==2 || composing || textOrControl(event.target))return;
    keyboardEntry=null;
    const pending=pointerEntry={target:event.target,stamp:stamp()};
    // One native right-button sequence owns at most one menu, for one second.
    // Never reuse a prior click after keyboard input, blur or a context change.
    setTimeout(()=>{if(pointerEntry===pending)pointerEntry=null;},1000);
  },true);
  vp.addEventListener('contextmenu',event=>{
    const pointerOwned=takePointer(event);
    if(textOrControl(event.target))return;
    if(composing || event.isComposing || event.keyCode===229){
      event.preventDefault();event.stopImmediatePropagation();return;
    }
    if(pointerOwned && !keyboardEntry)return;
    event.preventDefault();event.stopImmediatePropagation();
    if(!keyboardEntry)openKeyboard();
  },true);
  document.addEventListener('keyup',event=>{
    if(!keyboardEntry || event.key!==keyboardEntry.key)return;
    const pending=keyboardEntry;
    setTimeout(()=>{if(keyboardEntry===pending)keyboardEntry=null;},0);
  });
  window.addEventListener('blur',()=>{pointerEntry=null;keyboardEntry=null;composing=false;shell.hide();});
  function refreshEligibility() {
    if (!shell.state || !current(shell.state.stamp)) {shell.sync();return;}
    if(shell.state.composing){menu.querySelector('input')?.addEventListener('compositionend',refreshEligibility,{once:true});return;}
    const focused=document.activeElement,act=focused?.getAttribute('data-fe-act'),search=menu.querySelector('input'),query=search?.value || '';
    const searchFocused=focused===search,submenu=menu.querySelector('[aria-expanded="true"]')?.getAttribute('data-fe-act');
    shell.render();
    if(query){const next=menu.querySelector('input');next.value=query;next.dispatchEvent(new Event('input'));}
    if(submenu)menu.querySelector(`[data-fe-act="${CSS.escape(submenu)}"][aria-haspopup="menu"]`)?.click();
    if(searchFocused)menu.querySelector('input')?.focus({preventScroll:true});
    else if(act)menu.querySelector(`[data-fe-act="${CSS.escape(act)}"]`)?.focus({preventScroll:true});
    shell.position();
  }
  window.FaceContextMenu={show(x,y,target){return shell.open(x,y,target);},hide:shell.hide,sync:shell.sync,refreshEligibility,position:shell.position,current,stamp,get open(){return shell.isOpen;}};
})();
