/* Reference editing and the mandatory I8a confirmation flow. */
function referenceImpactExpected(issue) {
  const expected=issue.expected ?? '候選符合全部來源與幾何限制';
  // Presentation only: retain the native diagnostic and unfamiliar wording.
  // Match both the clause and full expectation so later constraints stay visible.
  if(issue.clause==='D16a' && expected==='two real end faces with opposite normals, one plane and positive contact')
    return '兩個真實端面須法向相反、位於同一平面，且有正長度接觸。';
  return expected;
}

async function confirmReferenceImpact(preview, adapter = null) {
  /* Train 3: one options object serves three callers — R11 passes
     current/ownsPreview, R17 passes boundaryPair + confirm/cancel, R01 passes
     confirm(token)/cancel(token)/isCurrent. Absent members keep the line route. */
  const {current = () => true, ownsPreview = () => true} = adapter || {};
  if (!current()) {
    if (ownsPreview()) await apiRequest('line cancel-preview');
    return {ok:false,error:'操作情境已變更，未確認連動變更'};
  }
  const {
    confirm = token => apiRequest(`line confirm ${token}`),
    cancel: cancelPreview = () => apiRequest('line cancel-preview'),
    isCurrent = () => true
  } = adapter || {};
  const token = preview.token;
  const repeat=(preview.timbers||[]).some(row=>row.owner?.identity)||
    ['before','after'].some(side=>preview.assembly?.[side]?.instances?.some(r=>r.value.source.layout==='bay-repeat'));
  const repeatComplete=!repeat||Array.isArray(preview.bayCells)&&(preview.timbers||[]).every(row=>!row.owner?.identity||['kept','moved','created','deleted'].includes(row.change));
  const pairComplete=boundaryPairImpactComplete(preview,adapter?.boundaryPair===true);
  const canApply=preview.valid&&repeatComplete&&pairComplete;
  const dialog = document.createElement('dialog');
  dialog.className = 'reference-impact';
  dialog.setAttribute('aria-labelledby', 'impact-title');
  const title = document.createElement('h2'); title.id = 'impact-title';
  title.textContent = canApply ? '確認連動變更' : '變更無法套用';
  dialog.append(title);
  const note = document.createElement('p');
  note.textContent = preview.gridCardUnbind
    ? '目前場景尚未改動。以下核對兩軸長度來源、網格及其依賴的原／新結果；尺寸單位為 mm。確認後整組解除，可一次復原。'
    : '目前場景尚未改動。以下列出來源、邊界、網格配置及其依賴的連動結果；尺寸單位為 mm。確認後整筆套用，取消則保留原狀。';
  dialog.append(note);
  const code = document.createElement('code'); code.textContent = preview.command;
  dialog.append(code);
  appendGridDefinitionImpact(dialog, preview);
  appendSectionProfileImpact(dialog, preview, preview.violations);
  appendBoundaryPairImpact(dialog, preview);
  const assemblyChanges=document.createElement('ul');
  for(const binding of preview.assembly?.after?.bindings||[]){const before=preview.assembly.before.bindings.find(b=>b.value.id===binding.value.id);
    for(const slot of binding.effective)for(const axis of ['A','B']){const a=before?.effective.find(v=>v.slotId===slot.slotId)?.[axis]?.value,b=slot[axis]?.value;
      if(a!==b){const row=document.createElement('li');row.dataset.impactAssembly=binding.value.id;row.textContent=`組構配置 ${binding.value.id} 槽位 ${slot.slotId}.${axis}：${a??'未設定'} → ${b??'未設定'} mm`;assemblyChanges.append(row);}}}
  if(assemblyChanges.children.length)dialog.append(assemblyChanges);
  const datumChanges=(preview.datums||[]).filter(row=>JSON.stringify(row.before)!==JSON.stringify(row.after));
  if(datumChanges.length){
    const list=document.createElement('ul');list.className='impact-datums';
    const describe=d=>d?`${d.axis}=${d.position} mm · ${d.expression}`:'不存在';
    for(const row of datumChanges){const item=document.createElement('li');item.dataset.impactDatum=row.id;item.textContent=`基準面 ${row.id}：${describe(row.before)} → ${describe(row.after)}`;list.append(item);}dialog.append(list);
  }
  const wrap = document.createElement('div'); wrap.className = 'impact-table-wrap';
  const table = document.createElement('table');
  const heading = document.createElement('tr');
  for (const text of ['角材／面／來源', '中線：原 → 新', '長度：原 → 新', '世界位置／方向']) {
    const th = document.createElement('th'); th.textContent = text; heading.append(th);
  }
  table.append(heading);
  for (const row of preview.timbers || []) {
    const tr = document.createElement('tr');
    tr.dataset.impactTimber = row.id;
    if(row.change)tr.dataset.impactChange = row.change;
    if(row.owner){tr.dataset.impactOwner = JSON.stringify(row.owner);}
    const absent = row.change === 'deleted' ? '已刪除' : '無合法結果';
    const value = (key) => `${row.before?.[key] ?? '尚未存在'} → ${row.after?.[key] ?? absent}`;
    const moved = JSON.stringify(row.before) !== JSON.stringify(row.after);
    if (moved) tr.className = 'impact-changed';
    const pose = g => g ? `[${g.origin.join(', ')}] · 長/A/B軸 ${g.axes?.map(a => '[' + a.join(', ') + ']').join(' / ') ?? '—'}` : '不存在';
    const identity=row.owner?.identity,secondary=identity?.secondary,
      owner=identity?.primary?`實例 #${row.owner.instance} · 主支 #${identity.primary}`:secondary?`實例 #${row.owner.instance} · 副支線 #${secondary.line}／主支 #${secondary.left} → #${secondary.right}`:row.owner?.memberId?`實例 #${row.owner.instance} · 構件 #${row.owner.memberId}`:'',
      change={kept:'身分保留',moved:'身分保留，幾何更新',created:'新增身分',deleted:'刪除身分'}[row.change];
    for (const text of [[`${row.id}／面 ${row.after?.surface??row.before?.surface??'—'}`,owner,change].filter(Boolean).join(' · '), value('centerline'), value('length'),
      row.after ? (moved ? `${pose(row.before)} → ${pose(row.after)}` : '保持原狀') : `${pose(row.before)} → ${absent}`]) {
      const td = document.createElement('td'); td.textContent = text; tr.append(td);
    }
    table.append(tr);
  }
  if(preview.timbers?.length) {wrap.append(table); dialog.append(wrap);}
  if(preview.bayCells?.length){
    const section=document.createElement('section');section.className='impact-bay-cells';
    const title=document.createElement('h3');title.textContent='逐線開間';section.append(title);
    const list=document.createElement('ul');
    for(const cell of preview.bayCells){
      const item=document.createElement('li');item.dataset.bayCell=`${cell.line}:${cell.left}:${cell.right}`;item.dataset.instanceId=cell.instanceId;item.dataset.bayStatus=cell.status;
      const status={generated:'生成',omitted:'明示略過',failed:'不能生成'}[cell.status]||'未確認',
        errors=(cell.violations||[]).map(v=>`${v.code||''} ${v.clause||''} · 預期：${v.expected??'—'} · 實際：${v.actual??'—'}`).join('；');
      item.textContent=`實例 #${cell.instanceId} · 副支線 #${cell.line} · 主支 #${cell.left} → #${cell.right}：${status}${cell.timberId?' · 角材 #'+cell.timberId:''}${errors?'；'+errors:''}`;list.append(item);
    }
    section.append(list);dialog.append(section);
  }
  const gridChanges=(preview.grids || []).filter(row=>JSON.stringify(row.before)!==JSON.stringify(row.after));
  if(gridChanges.length) {
    const section=document.createElement('section');section.className='impact-grids';
    const h=document.createElement('h3');h.textContent='網格範圍與格線';section.append(h);
    const list=document.createElement('ul');
    const describe=g=>{
      if(!g)return '不存在或無合法結果';
      const b=g.bounds,cell=g.cell;
      const ref=r=>r==='min' ? '面下界' : r==='max' ? '面上界' : `主格線 ${Number(r.split(':')[1])+1}`;
      const scope=g.kind==='subgrid' ? g.cellMode==='lattice' ? `父格 ${g.parentId}；cell (${cell.i}, ${cell.j})` : `父格 ${g.parentId}；分界 u ${cell?.u.map(ref).join('／')}，v ${cell?.v.map(ref).join('／')}` : '主網格';
      return `${scope}；範圍 u ${b?.u.join('–')}，v ${b?.v.join('–')}；座標 u [${g.u.join(', ')}]，v [${g.v.join(', ')}]；可見段 ${g.lines.map(l=>`${l.axis} ${g.indexSpace==='lattice' ? `索引 ${l.index}` : `第 ${Number(l.index)+1} 線`}：${l.segments?.length ? l.segments.map(s=>`(${s[0].join(', ')}) → (${s[1].join(', ')})`).join('、') : '無可見段'}`).join('；')}`;
    };
    for(const row of gridChanges) {
      const li=document.createElement('li');li.dataset.impactGrid=row.id;
      const title=document.createElement('strong');title.textContent=`${(row.after || row.before)?.kind==='subgrid' ? '子網格' : '主網格'} ${row.id}`;
      const before=document.createElement('p');before.textContent='原：'+describe(row.before);
      const after=document.createElement('p');after.textContent='新：'+describe(row.after);
      li.append(title,before,after);list.append(li);
    }
    section.append(list);dialog.append(section);
  }
  const changes = (preview.guides || []).filter(row => JSON.stringify(row.before) !== JSON.stringify(row.after));
  if (changes.length) {
    const guides = document.createElement('ul'); guides.className = 'impact-guides';
    for (const row of changes) {
      const li = document.createElement('li');
      li.dataset.impactGuide = row.id;
      const describe = g => g ? `來源 ${g.source === 'datum' ? '房間基準 datum '+g.datum : g.source === 'local' ? '局部參照 local' : '未確認'}；來源式 ${g.expression === '' ? '（空）' : g.expression ?? '未確認'}；面 ${g.surface}：${g.axis === 'u' ? 'v' : 'u'}=${g.off}，世界 [${g.worldPoint.join(', ')}]，方向 [${g.worldDirection.join(', ')}]，可見 ${g.segments.length} 段：${g.segments.map(s => `(${s[0].join(', ')}) → (${s[1].join(', ')})`).join('；') || '無可見線段'}` : '無唯一合法結果';
      li.textContent = `參考線 ${row.id}｜${describe(row.before)} → ${describe(row.after)}`;
      guides.append(li);
    }
    dialog.append(guides);
  }
  for (const issue of preview.violations || []) {
    const p = document.createElement('p'); p.className = 'impact-violation';
    const source=[issue.timber?'角材 '+issue.timber:'',issue.instanceId?'實例 #'+issue.instanceId:'',issue.primaryKey?'主支 #'+issue.primaryKey:'',issue.lineKey?'副支線 #'+issue.lineKey:''].filter(Boolean).join(' · ')||'場景';
    const raw=issue.actual??issue.message,diagnostics=window.GeometryRefusalMessages;
    const explanation=diagnostics?.explain(raw,{command:preview.command,issue});
    p.textContent = explanation?diagnostics.primary(explanation):`${source} · ${issue.code?issue.code+' · ':''}${issue.clause || ''}\n預期：${referenceImpactExpected(issue)}\n實際：${issue.actual ?? issue.message ?? '無合法結果'}`;
    if(explanation)p.dataset.refusalCode=explanation.code;
    dialog.append(p);
    if(explanation){
      const details=document.createElement('details');details.className='impact-diagnostic';
      const summary=document.createElement('summary');summary.textContent=`診斷細節：${explanation.code} · ${explanation.clause}`;
      const original=document.createElement('code');original.textContent=`${source} · ${issue.code?issue.code+' · ':''}${issue.clause||''}\n預期：${issue.expected??'候選符合全部來源與幾何限制'}\n實際：${raw}`;
      details.append(summary,original);dialog.append(details);
    }
  }
  if(!repeatComplete){const p=document.createElement('p');p.className='impact-violation';p.textContent='原生服務缺少逐線開間或角材增刪身分結果；請更新服務後重新預覽。';dialog.append(p);}
  if(!pairComplete){const p=document.createElement('p');p.className='impact-violation';p.textContent='互頂組的來源、區間或接觸資料不完整；未開放確認，請更新服務後重新預覽。';dialog.append(p);}
  const actions = document.createElement('div'); actions.className = 'impact-actions';
  const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'btn';
  cancel.id = 'impact-cancel';
  cancel.textContent = canApply ? '取消，保留原狀' : '返回修改';
  const apply = document.createElement('button'); apply.type = 'button'; apply.className = 'btn primary';
  apply.textContent = '確認套用'; apply.disabled = !canApply; apply.id = 'impact-confirm';
  actions.append(cancel, apply); dialog.append(actions); document.body.append(dialog);
  return new Promise(resolve => {
    let settled = false;
    const finish = async approved => {
      if(approved&&!canApply)return;
      if (settled) return; settled = true;
      apply.disabled = true; cancel.disabled = true;
      try {
        const allowed = approved && current();
        let stale = false, staleError = '';
        if (allowed) {
          try { stale = !await isCurrent(); }
          catch (error) { stale = true; staleError = '無法核對目前來源：' + (error.message || String(error)) + '；'; }
        }
        const owns = allowed && !stale || ownsPreview();
        const result = allowed && !stale
          ? await confirm(token)
          : owns ? await cancelPreview(token) : {ok:false};
        dialog.close(); dialog.remove();
        if (!allowed && (approved || !owns)) {
          resolve({ok:false, error:approved ? '操作情境已變更，未確認連動變更' : '已取消；場景保持原狀'});
        } else if (!result?.ok) {
          resolve({...(result || {}), ok:false, error:result?.error || (approved && !stale ? '確認未成功，請重新預覽。' : '未能確認取消成功，請重新讀取目前場景。')});
        } else resolve(approved && !stale ? result : {ok:false, error:stale ? staleError + '來源或專案已變更；本次預覽已取消，請重新預覽。' : '已取消；場景保持原狀'});
      } catch (error) {
        dialog.close(); dialog.remove();
        // EngineeringAdapter attaches a real native receipt when only the
        // subsequent presentation refresh failed. Never report that as a rollback.
        resolve(error.engineeringConfirmation?.ok === true
          ? {...error.engineeringConfirmation, engineeringConfirmation:error.engineeringConfirmation, refreshError:error.message}
          : {ok:false, error:error.message || String(error)});
      }
    };
    cancel.onclick = () => finish(false);
    apply.onclick = () => finish(true);
    dialog.addEventListener('cancel', event => { event.preventDefault(); finish(false); });
    dialog.showModal(); cancel.focus();
  });
}

/* Display native facts, including source-only and contact-only changes. A
   generic upstream preview can contain pairs too; only the caller's adapter
   chooses the confirmation route. No interval/contact is recomputed here. */
function boundaryPairImpactComplete(preview,required=false) {
  if (!preview.boundaryPairs?.length) return !required;
  const side = value => value === null || value && typeof value.role === 'string' && value.source &&
    Object.hasOwn(value,'geometry') && Object.hasOwn(value,'interval') && Object.hasOwn(value,'cross');
  const impactSide = value => side(value) && (value === null || Number.isInteger(value.source.surface) &&
    typeof value.source.dir === 'string' && typeof value.source.side === 'string' &&
    value.source.dimensions?.A && value.source.dimensions?.B);
  return Array.isArray(preview.timberImpacts) && preview.boundaryPairs.every(pair =>
    [pair.first,pair.second].every(id=>preview.timberImpacts.some(row=>row.id===id))&&
    [pair.before,pair.after].every(value => value === null || value && Array.isArray(value.members) &&
      value.members.length === 2 && value.members.every(side) && Array.isArray(value.contacts))) &&
    preview.timberImpacts.every(row => [row.before,row.after].every(value => impactSide(value) &&
      (value === null || Array.isArray(value.contacts) || value.contacts === null)));
}
function appendBoundaryPairImpact(container, preview) {
  if (!preview.boundaryPairs?.length) return;
  const section=document.createElement('section');section.className='impact-boundary-pairs';
  const title=document.createElement('h3');title.textContent='互頂組與下游的完整影響';section.append(title);
  const fmt=value=>value == null ? '不存在或無合法結果' : JSON.stringify(value);
  const roles={boundary:'壁邊材',primary:'主支',secondary:'副支',custom:'自訂'};
  const add=(parent,text)=>{const p=document.createElement('p');p.textContent=text;parent.append(p);};
  const describe=value=>{
    if(!value)return '不存在';
    const source=value.source,geometry=value.geometry;
    return `${roles[value.role]||value.role}（${value.role}）；截面 A ${value.A} × B ${value.B} mm；`+
      `來源 ${source.anchor || [source.kind,source.edge].filter(Boolean).join(' ')}；承載面 ${source.surface ?? geometry?.surface ?? '未確認'}；`+
      `方向 ${source.dir ?? geometry?.dir ?? '未確認'}、深度側 ${source.side ?? geometry?.side ?? '未確認'}；`+
      `選段 ${source.selector || '完整固定段'}；${source.dimensions ? '截面來源 '+fmt(source.dimensions)+'；' : ''}長軸區間 ${fmt(value.interval)}，寬向 ${fmt(value.cross)}；`+
      (geometry ? `中線 ${geometry.centerline}，長度 ${geometry.length}；世界原點 ${fmt(geometry.origin)}，長／A／B 軸 ${fmt(geometry.axes)}` : '無合法幾何結果');
  };
  const contacts=(parent,items,label,central=false)=>{
    const list=document.createElement('ul');list.className='impact-pair-contacts';
    if(!items?.length){const li=document.createElement('li');li.textContent=`${label}：${items === null ? '無合法結果' : '無接觸記錄'}`;list.append(li);}
    for(const contact of items || []){
      const li=document.createElement('li');
      li.textContent=central ? `${label}：角材 ${contact.member} ${contact.end} ↔ 角材 ${contact.peer} ${contact.peerEnd}；平面 ${contact.plane}；實際接觸 ${fmt(contact.contact)} mm` :
        `${label}：${contact.end} @ ${contact.at}；${contact.kind === 'timber' ? '角材 '+contact.timber : contact.kind === 'hole-edge' ? '孔 '+contact.hole+' 邊 e'+contact.edge : '外輪廓邊 e'+contact.edge}；實際接觸 ${fmt(contact.contact)} mm${contact.fixed === undefined ? '' : contact.fixed ? '；FIXED' : '；FREE'}`;
      list.append(li);
    }
    parent.append(list);
  };
  for(const pair of preview.boundaryPairs){
    const block=document.createElement('section');block.dataset.impactPair=`${pair.first}:${pair.second}`;
    const heading=document.createElement('h4');heading.textContent=`互頂組 ${pair.first}＋${pair.second} · ${{created:'新增',redeclared:'同組重宣告',removed:'整組刪除',unchanged:'組關係保留'}[pair.change]||pair.change}`;block.append(heading);
    for(const id of [pair.first,pair.second]){
      const row=document.createElement('div');row.dataset.impactPairMember=id;
      add(row,`角材 ${id} 原：${describe(pair.before?.members.find(member=>member.id===id))}`);
      add(row,`角材 ${id} 新：${describe(pair.after?.members.find(member=>member.id===id))}`);block.append(row);
    }
    contacts(block,pair.before?.contacts,'原中央接觸',true);contacts(block,pair.after?.contacts,'新中央接觸',true);
    section.append(block);
  }
  for(const impact of preview.timberImpacts || []){
    const block=document.createElement('section');block.dataset.impactTimberDetail=impact.id;
    const heading=document.createElement('h4');heading.textContent=`角材 ${impact.id} · ${impact.after?.boundaryPair || impact.before?.boundaryPair ? '組員' : '受影響下游／共享約束對象'}`;block.append(heading);
    add(block,'原：'+describe(impact.before));add(block,'新：'+describe(impact.after));
    contacts(block,impact.before?.contacts,'原端面接觸');contacts(block,impact.after?.contacts,'新端面接觸');
    const detail=document.createElement('details'),summary=document.createElement('summary'),code=document.createElement('pre');
    summary.textContent='完整來源定義';code.textContent=JSON.stringify({before:impact.before?.source ?? null,after:impact.after?.source ?? null},null,2);
    detail.append(summary,code);block.append(detail);section.append(block);
  }
  container.append(section);
}

/* R01: a caller may pass only its one unbind-grid-card-reference candidate.
   The transport does not echo operations; check the observable source delta
   as well, and never turn this into a general engineering transaction editor. */
async function confirmGridCardUnbindImpact(preview, {mode, gridSystemId, isCurrent = () => true} = {}) {
  const token = preview?.token;
  const cancel = token => EngineeringAdapter.cancel({token});
  const fail = async message => {
    try {
      const result = await cancel(token);
      if (!result?.ok) return {ok:false, error:message + '；取消預覽未成功：' + (result?.error || '服務未確認取消。')};
    } catch (error) { return {ok:false, error:message + '；取消預覽未成功：' + (error.message || String(error))}; }
    return {ok:false, error:message};
  };
  const stable = value => JSON.stringify(value, function (key, item) {
    return item && typeof item === 'object' && !Array.isArray(item)
      ? Object.fromEntries(Object.keys(item).sort().map(name => [name,item[name]])) : item;
  });
  const same = (a,b) => stable(a) === stable(b);
  const clone = value => JSON.parse(JSON.stringify(value));
  const rows = (key, select = row => row) => {
    const old = new Map(preview.before[key].map(row => [row.id,row]));
    const next = new Map(preview.after[key].map(row => [row.id,row]));
    if (old.size !== preview.before[key].length || next.size !== preview.after[key].length) throw Error('預覽物件身分重複，請重新預覽。');
    return [...new Set([...old.keys(),...next.keys()])].map(id => ({id,before:old.has(id)?select(old.get(id)):null,after:next.has(id)?select(next.get(id)):null}));
  };
  let shared;
  try {
    if (!['parameter','direct'].includes(mode) || !Number.isSafeInteger(gridSystemId) || gridSystemId < 0 || gridSystemId > 4294967295 ||
        !preview || typeof preview.valid !== 'boolean' || !Array.isArray(preview.violations)) throw Error('整卡解除預覽不完整，請重新預覽。');
    for (const side of ['before','after']) for (const key of ['gridSystems','grids','guides','timbers']) {
      if (!Array.isArray(preview[side]?.[key])) throw Error('原生服務未提供完整的整卡解除影響，請重新預覽。');
    }
    const systems = rows('gridSystems'), target = systems.find(row => row.id === gridSystemId), reference = target?.before?.cardReference;
    if (!reference || !target.after) throw Error('這個網格已沒有可整組解除的參數卡，請重新讀取來源。');
    if (preview.valid) {
      const expected = clone(target.before); delete expected.cardReference;
      const values = ['u','v'].map(axis => {
        const definition = expected[axis+'Definition'];
        const slot = definition?.source === 'repeat' ? 'step' : definition?.source === 'repeat-panel' ? 'panel' : null;
        if (!slot || definition[slot+'Source'] !== 'card') throw Error('整卡的兩軸長度來源不完整，不能解除。');
        const effective = 'effective'+slot[0].toUpperCase()+slot.slice(1), value = definition[effective];
        if (!Number.isSafeInteger(value) || value <= 0) throw Error('整卡長度不是合法直接整數，不能解除。');
        delete definition[effective]; delete definition[slot+'Source']; definition[slot] = value;
        if (mode === 'parameter') definition.parameterRefs = {...definition.parameterRefs,[slot]:{kind:'parameter',parameterId:reference.parameterId,fieldId:reference[axis+'FieldId']}};
        return value;
      });
      if (!same(expected,target.after) || systems.some(row => row.id !== gridSystemId && !same(row.before,row.after)))
        throw Error('預覽還包含整卡解除以外的網格來源變更，請單獨重新預覽解除。');
      // An unbind preserves geometry. Do not invent absent gridBindings or
      // claim to have inspected the unapplied binding clipping result.
      for (const key of ['guides','timbers']) if (!same(preview.before[key],preview.after[key])) throw Error('解除預覽含有額外幾何變更，請單獨重新預覽解除。');
      const gridGeometry = list => list.map(({uDefinition,vDefinition,...geometry}) => geometry);
      if (!same(gridGeometry(preview.before.grids),gridGeometry(preview.after.grids))) throw Error('解除預覽含有額外網格幾何變更，請單獨重新預覽解除。');
      for (const key of new Set([...Object.keys(preview.before),...Object.keys(preview.after)])) {
        if (['geometry','gridSystems','grids','guides','timbers'].includes(key)) continue;
        if (key === 'required_capabilities') {
          const capability='grid-card-reference/1', before=preview.before[key], after=preview.after[key];
          if (!Array.isArray(before) || !Array.isArray(after) || !same(before.filter(value=>value!==capability),after.filter(value=>value!==capability)) ||
              !before.includes(capability) || after.includes(capability)!==preview.after.gridSystems.some(row=>row.cardReference))
            throw Error('解除預覽的必要能力宣告不一致，請重新預覽。');
          continue;
        }
        if (!same(preview.before[key],preview.after[key])) throw Error('預覽含有整卡解除以外的工程變更，請單獨重新預覽解除。');
      }
      const captures = preview.cardCaptures;
      if (!Array.isArray(captures) || (mode === 'parameter' ? captures.length !== 0 : captures.length !== 1)) throw Error('原生服務未提供完整的整組解除取值紀錄。');
      if (mode === 'direct') {
        const capture = captures[0];
        if (capture.gridSystemId !== gridSystemId || capture.parameterId !== reference.parameterId || capture.uFieldId !== reference.uFieldId || capture.vFieldId !== reference.vFieldId ||
            capture.timing !== 'ordered-candidate-step' || !Number.isSafeInteger(capture.order) || capture.order < 1 || !same(capture.values,values)) throw Error('解除取值紀錄與這次兩軸來源不一致，請重新預覽。');
      }
    }
    shared = {
      token, valid:preview.valid, command:`網格系統 ${gridSystemId} · 整組解除 → ${mode === 'parameter' ? '兩個逐欄參數引用' : '當下直接整數'}`,
      gridCardUnbind:{mode,gridSystemId}, gridSystems:systems,
      grids:rows('grids'), guides:rows('guides'), timbers:rows('timbers',row => row.geometry),
      parameters:preview.before.parameters, cardCaptures:preview.cardCaptures || [],
      sectionProfiles:preview.sectionProfiles,
      violations:preview.violations.map(issue => ({...issue,actual:issue.actual ?? issue.message}))
    };
  } catch (error) { return fail(error.message || String(error)); }
  try { return await confirmReferenceImpact(shared, {confirm:token => EngineeringAdapter.confirm({token}), cancel, isCurrent}); }
  catch (error) { return fail(error.message || String(error)); }
}

/* The same native candidate is shared by DSL, engineering and parameter edits.
   Section diagnostics are nested for ordinary reference previews.
   `shownViolations` are the candidate's own violations that the caller renders
   next to this block. When the native side has no section finding it emits one
   id-less SECTION_PROFILE_INVALID fallback that only restates the candidate's
   rejection (or an internal I8a message); with the real reason already shown,
   that row is noise under a section heading and is skipped. */
function appendSectionProfileImpact(container, preview, shownViolations = null) {
  const impact = preview.sectionProfiles;
  if (!impact) return;
  const section = document.createElement('section');
  section.className = 'impact-section-profiles';
  const title = document.createElement('h3'); title.textContent = '斷面與拉伸的連動影響';
  const list = document.createElement('ul');
  const add = (text, key, id, error = false) => {
    const row = document.createElement('li'); row.textContent = text;
    if (key) row.setAttribute('data-impact-' + key, String(id));
    if (error) row.className = 'impact-violation';
    list.append(row);
  };
  for (const [kind, label] of [['profiles', '斷面'], ['members', '構件'], ['runs', '拉伸件']]) {
    const before = impact.before?.[kind] || [], after = impact.after?.[kind] || [];
    for (const id of new Set([...before, ...after].map(row => row.value.id))) {
      const old = before.find(row => row.value.id === id), next = after.find(row => row.value.id === id);
      if (JSON.stringify(old) === JSON.stringify(next)) continue;
      const describe = row => !row ? '不存在或無合法結果' : kind === 'members'
        ? `來源 ${JSON.stringify(row.value)}；矩形 ${JSON.stringify(row.rect)}`
        : kind === 'runs' ? `L=${row.length} mm；${row.coordinateSpace === 'local' ? '局部' : '世界'}座標；框架 ${JSON.stringify(row.frame)}；構件範圍 ${JSON.stringify(row.members)}`
        : `輪廓 ${JSON.stringify(row.value.outline)}`;
      add(`${label} #${id}：${describe(old)} → ${describe(next)}`, 'profile-' + kind, id);
    }
  }
  const candidateRejectionShown = Array.isArray(shownViolations) && shownViolations.length > 0;
  for (const issue of impact.violations || []) {
    if (candidateRejectionShown && issue.code === 'SECTION_PROFILE_INVALID' &&
      ['profileId', 'memberId', 'otherMemberId', 'runId'].every(key => issue[key] === undefined)) continue;
    const ids = [['profileId', '斷面'], ['memberId', '構件'], ['otherMemberId', '另一構件'], ['runId', '拉伸件']]
      .filter(([key]) => issue[key] !== undefined).map(([key, label]) => `${label} #${issue[key]}`).join(' · ');
    const facts = [['field', '欄位'], ['originalRectangle', '原矩形'], ['rectangle', '候選矩形'], ['otherOriginalRectangle', '另一原矩形'], ['otherRectangle', '另一候選矩形'], ['outsideRegions', '超出區域'], ['intersection', '交集'], ['outsideVertices', '超出座標頂點'], ['expected', '預期'], ['actual', '實際']]
      .filter(([key]) => issue[key] !== undefined).map(([key, label]) => `${label}：${JSON.stringify(issue[key])}`).join('；');
    add(`${ids} · ${issue.clause || ''} ${issue.message || issue.code}；${facts}`, 'profile-violation', issue.code, true);
  }
  for (const warning of impact.warnings || []) {
    add(`提醒：${warning.runId !== undefined ? '拉伸件 #' + warning.runId : '構件 #' + warning.memberId} · ${warning.message || warning.code}（${warning.clause || ''}）`, 'profile-warning', warning.code);
  }
  if (list.children.length) { section.append(title, list); container.append(section); }
}

/* D29/D30/I8a: independent sources and bindings must be reviewable even before
   a placement exists. Keep signed indices and exact translations as strings. */
function appendGridDefinitionImpact(dialog, preview) {
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const sourceDefinition = g => GeometryProject.Features.gridSourceDefinition(g);
  const sources = (preview.gridSystems || []).filter(r => !same(sourceDefinition(r.before),sourceDefinition(r.after)));
  const boundaries = (preview.boundaries || []).filter(r => !same(r.before,r.after));
  const sourceIds = new Set(sources.map(r=>r.id)), boundaryIds = new Set(boundaries.map(r=>r.id));
  const bindings = (preview.gridBindings || []).filter(r => !same(r.before,r.after) ||
    [r.before,r.after].some(b=>b && (sourceIds.has(b.system) || boundaryIds.has(b.boundary))));
  const textNode = (tag, text, className) => {const n=document.createElement(tag);n.textContent=text;if(className)n.className=className;return n;};
  const para = (parent,text,side) => {const n=textNode('p',text);if(side)n.dataset.impactSide=side;parent.append(n);return n;};
  function section(rows,title,kind,render) {
    if(!rows.length)return;
    const node=document.createElement('section');node.className='impact-definitions impact-'+kind;
    node.append(textNode('h3',title+' · '+rows.length));
    const list=document.createElement('ul');
    for(const row of rows){const item=document.createElement('li');item.setAttribute('data-impact-'+kind,row.id);render(item,row);list.append(item);}
    node.append(list);dialog.append(node);
  }
  function axis(d) {
    if(!d || d.source==='none')return '不設此軸';
    const stagger = d.stagger ? `，相鄰格子相位差 ${d.stagger} mm` : '';
    const slotNames={step:'間距',panel:'面材',phase:'第 0 線',gap:'縫寬',anchor:'起點',stagger:'相位差'};
    const references = Object.entries(d.parameterRefs || {}).map(([slot,ref]) => `${slotNames[slot] || slot} → 參數卡 #${ref.parameterId}／欄 #${ref.fieldId}`).join('；');
    const parameterText = references ? `；逐欄來源 ${references}` : '';
    // R01: a whole parameter card supplies the length; stored rows expose the effective value.
    const card = key => d[key+'Source']==='card' ? '（整張參數卡）' : '';
    if(d.source==='repeat')return `無限重複：間距 ${d.step ?? d.effectiveStep} mm${card('step')}，第 0 線 ${d.phase} mm${stagger}${parameterText}`;
    if(d.source==='repeat-panel'){const panel=d.panel ?? d.effectivePanel;return `無限面材 ${panel}${card('panel')}＋縫 ${d.gap} mm，起點 ${d.anchor} mm，間距 ${panel+d.gap} mm${stagger}${parameterText}`;}
    if(d.source==='explicit')return `舊版有限座標 [${(d.coordinates||[]).join(', ')}] mm`;
    if(d.source==='series')return `舊版有限等差：起點 ${d.start}、間距 ${d.step} mm，共 ${d.count} 條`;
    return `舊版有限面材 ${d.panel}＋縫 ${d.gap} mm，起點 ${d.anchor} mm`;
  }
  function cardText(r) {
    if(!r)return '';
    const cards=preview.parameters || ((typeof oc!=='undefined'&&oc.parameters)||[]).map(o=>o.card);
    const card=cards.find(c=>c?.id===r.parameterId),name=id=>card?.fields?.find(f=>f.id===id)?.name??`欄位 ${id}`;
    return `；長度來自整張參數卡「${card?.name??'#'+r.parameterId}」（卡 #${r.parameterId}；u = ${name(r.uFieldId)}（欄 #${r.uFieldId}）、v = ${name(r.vFieldId)}（欄 #${r.vFieldId}））`;
  }
  function source(g) {return g ? `「${g.name}」；${g.mainAlong ? '主支沿 '+g.mainAlong : '主支方向未設定'}；u ${axis(g.uDefinition)}；v ${axis(g.vDefinition)}${cardText(g.cardReference)}` : '不存在';}
  section(sources,'網格來源','system',(item,row)=>{
    item.append(textNode('strong','網格系統 '+row.id));
    para(item,'原：'+source(row.before),'before');para(item,'新：'+source(row.after),'after');
    for (const [side, value] of [['before',row.before],['after',row.after]]) {
      if (!value) continue;
      const details=document.createElement('div');details.dataset.impactRuleSide=side;
      para(details,`${side==='before'?'原':'候選'}來源 ${row.id}：下一 ruleKey ${value.nextRuleKey===0?'已耗盡':value.nextRuleKey??1}；${(value.rules||[]).length} 項來源規則。`);
      for (const rule of value.rules||[]) {
        const line=document.createElement('p');line.dataset.impactRuleKey=rule.ruleKey;
        const scope=rule.selector.kind==='all-cells'?'每個主格':`指定 cell (${rule.selector.cell.join(', ')})`;
        line.textContent=`來源 ${row.id}／rule ${rule.ruleKey}「${rule.name}」：${scope}；u→ ${rule.divisions[0]} 等分，v↓ ${rule.divisions[1]} 等分。`;
        // Display arithmetic only after the native candidate accepted its
        // exact divisions. Never query live World as if it were pending data.
        if (preview.valid && rule.divisions.every(n=>n>0) && [value.uDefinition,value.vDefinition].every(d=>['repeat','repeat-panel'].includes(d?.source))) {
          const sizes=[value.uDefinition,value.vDefinition].map((d,index)=>(d.source==='repeat-panel'?BigInt(d.panel ?? d.effectivePanel)+BigInt(d.gap):BigInt(d.step ?? d.effectiveStep))/BigInt(rule.divisions[index]));
          line.textContent+=` 每一主格為 ${rule.divisions[0]*rule.divisions[1]} 個 ${sizes[0]}×${sizes[1]} mm 小格；1 等分不加內線。`;
        }
        details.append(line);
      }
      item.append(details);
    }
  });
  if (preview.gridCardUnbind) {
    const result=textNode('p',preview.gridCardUnbind.mode==='parameter'
      ? '解除後，兩軸分別引用原本的參數欄位，仍隨該欄位更新。'
      : '解除後，兩軸保存下列原生取值；之後修改原參數卡，不會改變這兩個直接長度。');
    result.dataset.impactUnbindMode=preview.gridCardUnbind.mode;dialog.append(result);
    for (const capture of preview.cardCaptures || []) {
      const row=textNode('p',`網格系統 ${capture.gridSystemId}：原參數卡 #${capture.parameterId}；u 欄 #${capture.uFieldId} → ${capture.values[0]} mm，v 欄 #${capture.vFieldId} → ${capture.values[1]} mm；取值時點：本次解除時（候選第 ${capture.order} 步）。`);
      row.dataset.impactCardCapture=capture.gridSystemId;dialog.append(row);
    }
    if (preview.valid) dialog.append(textNode('p','本次解除的原生前後摘要中，網格幾何、參考線與角材幾何保持原狀。'));
  }
  const loopName = l => l<0 ? '外環' : '孔 '+(l+1);
  const points = b => (b?.loops||[]).flatMap((l,li)=>(l.vertices||l.verts.map((uv,index)=>({uv,index,key:null}))).map(v=>({...v,loop:l.loop??li-1,fixity:l.fixity?.[v.index]})));
  const vertex = v => v ? `${loopName(v.loop)}頂點 ${v.index+1} · ${v.key==null?'未設 key':'key '+v.key} · (${v.uv.join(', ')}) mm · 下一邊${v.fixity?'固定':'自由'}` : '不存在';
  const boundary = b => !b ? '不存在' : `${({room_plan:'平面輪廓',wall_elevation:'立面輪廓',unspecified:'用途未設定'})[b.kind]||b.kind}；${b.loops?.[0]?.verts.length||0} 個外環頂點、${Math.max(0,(b.loops?.length||1)-1)} 個孔；${b.keysPersisted?'已保存頂點身分':'尚未保存頂點身分'}`;
  section(boundaries,'邊界與頂點','boundary',(item,row)=>{
    item.append(textNode('strong','面 '+row.id));
    para(item,'原：'+boundary(row.before),'before');para(item,'新：'+boundary(row.after),'after');
    const before=points(row.before),after=points(row.after),detail=document.createElement('details');
    detail.open=true;detail.append(textNode('summary','核對頂點座標與身分'));
    const list=document.createElement('ul');
    if(row.before?.keysPersisted && row.after?.keysPersisted){
      const old=new Map(before.map(v=>[v.key,v])),next=new Map(after.map(v=>[v.key,v]));
      const keys=new Set([...old.keys(),...next.keys()]);let changes=0;
      for(const key of keys)if(!same(old.get(key),next.get(key))){const line=textNode('li',`${vertex(old.get(key))} → ${vertex(next.get(key))}`);line.dataset.impactVertexKey=key;list.append(line);changes++;}
      if(!changes)list.append(textNode('li','頂點座標、key 與固定狀態保持原狀。'));
    }else{
      // Before identity initialization, position is only a list location. Do
      // not imply that a newly allocated key was an old geometric identity.
      list.append(textNode('li','原頂點：'+(before.map(vertex).join('；')||'不存在')));
      list.append(textNode('li','新頂點：'+(after.map(vertex).join('；')||'不存在')));
    }
    detail.append(list);item.append(detail);
  });
  const fraction = a => a ? `${a.num}/${a.den}` : '未定義';
  const translation = b => {if(!b)return '不存在';const t=b.translationExact??b.translation;return t ? `(${t.join(', ')}) mm` : '超出整數平移顯示範圍；局部格線仍依錨點精確求值';};
  const binding = b => !b ? '不存在' : `來源 ${b.system} · 面 ${b.boundary} · 頂點 key ${b.vertexKey}；cell (${b.cell.join(', ')})；格內比例 u ${fraction(b.anchor?.[0])}、v ${fraction(b.anchor?.[1])}；平移 ${translation(b)}；${b.applications?.length ? b.applications.map(a=>`承載面 ${a.surface}／主網格 ${a.grid}`).join('、') : '尚未套用至承載面'}`;
  function querySummary(q) {
    if(!q)return '無配置';if(!q.ok)return q.error || '無合法裁切結果';
    const axes=['u','v'].map(a=>{const r=q.axes?.[a];return !r?.defined ? a+' 軸未設定' : `${a} 真實索引 ${r.firstIndex??'無'}…${r.lastIndex??'無'}，範圍內 ${r.total} 條，每 ${r.stride} 條取一線，顯示 ${(r.lines||[]).reduce((n,l)=>n+(l.segments?.length||0),0)} 段`;});
    return `範圍 (${q.rect.join(', ')}) mm；${q.exact?'完整查詢':'抽樣檢視，非完整格線清單'}；${axes.join('；')}`;
  }
  function queryLines(parent,q,title) {
    parent.append(textNode('h4',title));
    if(!q?.ok){para(parent,q?.error||'不存在');return;}
    const list=document.createElement('ul');
    for(const a of ['u','v'])for(const line of q.axes?.[a]?.lines||[]){list.append(textNode('li',`${a} 索引 ${line.index} · ${line.coordinate} mm：${line.segments?.length ? line.segments.map(s=>`(${s.a.join(', ')}) → (${s.b.join(', ')})`).join('；') : '無可見線段'}`));}
    if(!list.children.length)list.append(textNode('li','這個範圍沒有可見格線。'));
    parent.append(list);
  }
  section(bindings,'網格配置與裁切結果（含未放置邊界）','binding',(item,row)=>{
    item.append(textNode('strong','網格配置 '+row.id));
    para(item,'原：'+binding(row.before),'before');para(item,'新：'+binding(row.after),'after');
    para(item,'原裁切：'+querySummary(row.before?.preview));para(item,'新裁切：'+querySummary(row.after?.preview));
    if(same(row.before,row.after))para(item,'此配置重新檢查後，錨點與裁切結果保持原狀。');
    const details=document.createElement('details');details.append(textNode('summary','查看原／新裁切線段與真實索引'));
    queryLines(details,row.before?.preview,'原裁切線段');queryLines(details,row.after?.preview,'新裁切線段');item.append(details);
  });
}

function referenceGuidePreparation(sid, guide = null) {
  const edit=oc.edit,focus=oc.focus,state=ReferenceWorkspace.getEvidenceState();
  if(!edit || focus?.t!=="face" || focus.id!==edit.bid || feSid(edit.bid)!==sid || state.blocked) return null;
  const source=guide && JSON.stringify(guide);
  return () => oc.edit===edit && oc.focus===focus && feSid(edit.bid)===sid &&
    JSON.stringify(ReferenceWorkspace.getEvidenceState())===JSON.stringify(state) &&
    (!guide || JSON.stringify(fe.guides.find(g=>g.id===guide.id))===source);
}
async function createReferenceGuide(sid, axis, off) {
  const current=referenceGuidePreparation(sid);if(!current)return false;
  const snap = await api(`snap ${sid} ${axis} 0 ${off} ${Math.max(1, Math.round(12 / fe.zoom))}`);
  if(!current())return false;
  if (!snap.ok) { toast(snap.error); return false; }
  const ids = await api('newid');
  if(!current())return false;
  if(!ids.ok || !Number.isInteger(ids.guide) || ids.guide<0 || ids.guide>4294967295){toast(ids.error || '無法取得參考線識別，未新增。');return false;}
  return emitLine(`guide ${ids.guide} ${sid} ${axis} ${snap.expression}`);
}
async function moveReferenceGuide(id, axis, off) {
  const guide=fe.guides.find(g=>g.id===id);
  if (guide?.source === 'datum') {
    toast('這條線共用空間基準，請在「共用基準」修改來源'); return false;
  }
  const sid = oc.edit && feSid(oc.edit.bid);
  const current=guide && referenceGuidePreparation(sid,guide);if(!current)return false;
  const snap = await api(`snap ${sid} ${axis} ${id} ${off} ${Math.max(1, Math.round(12 / fe.zoom))}`);
  if(!current())return false;
  if (!snap.ok) { toast(snap.error); return false; }
  return emitLine(`move ${id} ${snap.expression}`);
}

/* D6c: UI submits definitions only; coordinates, clipping and guards live in C. */
function appendParameterSourceLinks(parent,expression,beforeJump=()=>{}) {
  const seen=new Set();
  for(const match of expression.matchAll(/param:(\d+):(\d+)/g)){
    const parameterId=Number(match[1]),fieldId=Number(match[2]),key=match[1]+':'+match[2];if(seen.has(key))continue;seen.add(key);
    const button=document.createElement('button');button.type='button';button.className='btn';button.dataset.referenceParameter=parameterId;
    button.textContent='查看 '+ParameterUI.sourceLabel({parameterId,fieldId});
    button.onclick=()=>{if(beforeJump()===false)return;ParameterUI.jump('parameter',parameterId);};parent.append(button);
  }
}
async function openDatumManager() {
  if (document.getElementById('datum-manager')) return;
  const dialog = document.createElement('dialog'); dialog.id = 'datum-manager';
  dialog.className = 'datum-manager'; dialog.setAttribute('aria-labelledby', 'datum-title');
  dialog.innerHTML = `<div class="datum-heading"><h2 id="datum-title">共用空間基準</h2><button type="button" id="datum-close" class="btn">關閉</button></div>
    <p>定義一次，各面引用。前／上共用 X，前／側共用 Z，上／側共用 Y；面外的線仍保留。</p>
    <section><h3>1 · 具名尺寸</h3><form id="datum-spec-form" class="datum-form">
      <label>名稱<input id="datum-spec-name" required placeholder="櫃頂高度" list="datum-spec-list"></label>
      <datalist id="datum-spec-list"></datalist>
      <label>尺寸（mm）<input id="datum-spec-value" type="number" step="1" required></label>
      <button class="btn" type="submit">儲存具名尺寸</button></form></section>
    <section><h3>2 · 基準面</h3><div id="datum-list"></div><form id="datum-form" class="datum-form">
      <label>基準 ID<input id="datum-id" type="number" min="0" max="4294967295" step="1" required></label>
      <label>世界軸<select id="datum-axis"><option>X</option><option>Y</option><option selected>Z</option></select></label>
      <label class="datum-expression">位置引用式<input id="datum-expression" required placeholder="spec:櫃頂高度"></label>
      <label>引用參數<select id="datum-parameter"><option value="">選擇尺寸欄位</option>${(window.ParameterUI?.options({dimensions:true})||[]).map(o=>`<option value="param:${o.ref.parameterId}:${o.ref.fieldId}">${ReferenceWorkspace.escape(o.text)}</option>`).join('')}</select></label>
      <small>可用具名尺寸、參數與比例；含參數的結果須為整數 mm。</small>
      <button class="btn primary" type="submit">儲存基準</button></form></section>
    <section><h3>3 · 讓承載面引用</h3><form id="datum-attach-form" class="datum-form">
      <label>基準<select id="datum-select" required></select></label>
      <label>承載面<select id="datum-surface" required></select></label>
      <button class="btn" type="submit">加入共用參考線</button></form><div id="datum-guide-list"></div></section>
    <p id="datum-feedback" role="status" aria-live="polite"></p>`;
  document.body.append(dialog);
  const find = id => dialog.querySelector('#' + id);
  find('datum-parameter').onchange=e=>{if(e.target.value)find('datum-expression').value=e.target.value;};
  let refs;
  const option = (value, text) => { const node = document.createElement('option'); node.value = value; node.textContent = text; return node; };
  const reload = async () => {
    const [r, surfaces, ids] = await Promise.all([apiRequest('references'), apiRequest('surfaces'), apiRequest('newid')]);
    if (!r.ok || !surfaces.ok || !ids.ok) throw new Error('無法讀取基準資料');
    refs = r;
    find('datum-spec-list').replaceChildren(...r.specs.map(s => option(s.name, `${s.name} · ${s.value} mm`)));
    const selected = find('datum-select').value;
    find('datum-select').replaceChildren(...r.datums.map(d => option(d.id, `基準 ${d.id} · ${d.axis}=${d.position} mm`)));
    if (r.datums.some(d => String(d.id) === selected)) find('datum-select').value = selected;
    const surface = find('datum-surface').value;
    find('datum-surface').replaceChildren(...surfaces.surfaces.map(s => option(s.id, `承載面 ${s.id} · ${surfNormalLabel(s)}`)));
    if (surfaces.surfaces.some(s => String(s.id) === surface)) find('datum-surface').value = surface;
    if (!find('datum-id').value) find('datum-id').value = ids.datum;
    const list = find('datum-list'); list.replaceChildren();
    if (!r.datums.length) list.textContent = '尚未建立基準。';
    for (const d of r.datums) {
      const row = document.createElement('div'); row.className = 'datum-row';
      const text = document.createElement('span'); text.textContent = `基準 ${d.id} · ${d.axis}=${d.position} mm · ${d.expression} · ${d.guides.length} 條引用`;
      const edit = document.createElement('button'); edit.type = 'button'; edit.className = 'btn'; edit.textContent = `編輯基準 ${d.id}`;
      edit.onclick = () => { find('datum-id').value = d.id; find('datum-axis').value = d.axis; find('datum-expression').value = d.expression; find('datum-select').value = d.id; };
      const remove = document.createElement('button'); remove.type = 'button'; remove.className = 'btn danger';
      remove.textContent = `刪除基準 ${d.id}`; remove.dataset.deleteDatum = d.id;
      remove.disabled = d.guides.length > 0;
      remove.title = d.guides.length ? `仍被參考線 ${d.guides.join('、')} 引用，請先處理引用` : '刪除未被引用的基準，可復原';
      remove.onclick = () => submit(`delete datum ${d.id}`);
      row.append(text, edit, remove);appendParameterSourceLinks(row,d.expression,()=>{if(dialog.dataset.busy==='true')return false;dialog.close();dialog.remove();});list.append(row);
    }
    const guides = find('datum-guide-list'); guides.replaceChildren();
    for (const g of r.guides.filter(g => g.source === 'datum')) {
      const p = document.createElement('p'); p.textContent = `線 ${g.id} → 基準 ${g.datum}／面 ${g.surface} · ${g.segments.length ? `可見 ${g.segments.length} 段` : '目前不可見，定義仍保留'}`; guides.append(p);
    }
  };
  const submit = async (command, notice = () => '') => {
    const feedback = find('datum-feedback'); feedback.textContent = '正在驗證…';
    if (dialog.dataset.busy === 'true') return;
    dialog.dataset.busy = 'true';
    const buttons = [...dialog.querySelectorAll('button')].map(b => [b, b.disabled]); buttons.forEach(([b]) => b.disabled = true);
    try {
      if (typeof command === 'function') command = await command();
      if (!command) return;
      const result = await api(`line ${command}`);
      feedback.textContent = result.ok ? `已儲存。所有引用已重新驗證。${notice()}` : result.error || '變更未套用';
      if (result.ok) { await refreshActive(); if (oc.edit) await feAfterChange(); }
      await reload();
    } catch (error) { feedback.textContent = error.message; }
    finally { delete dialog.dataset.busy; buttons.forEach(([b, disabled]) => b.disabled = disabled); }
  };
  find('datum-spec-name').onchange = () => {
    const spec = refs?.specs.find(s => s.name === find('datum-spec-name').value);
    if (spec) find('datum-spec-value').value = spec.value;
  };
  find('datum-spec-form').onsubmit = event => { event.preventDefault();
    const name = find('datum-spec-name').value.trim();
    if (!find('datum-expression').value) find('datum-expression').value = `spec:${name}`;
    submit(`spec ${name} ${find('datum-spec-value').value}`);
  };
  find('datum-form').onsubmit = event => { event.preventDefault(); submit(`datum ${find('datum-id').value} ${find('datum-axis').value.toLowerCase()} ${find('datum-expression').value}`); };
  find('datum-attach-form').onsubmit = async event => { event.preventDefault();
    const surface = find('datum-surface').value, datum = find('datum-select').value;
    const context = ReferenceWorkspace.context(), token = ReferenceWorkspace.getProjectState().contextToken;
    const owned = () => dialog.isConnected && dialog.open && ReferenceWorkspace.context() === context && ReferenceWorkspace.getProjectState().contextToken === token;
    // 公理層未規定同一承載面不得重複引用同一 datum（D6／D6c／I7a），核心也接受；只提示，不阻擋（決策包 2026-12-05 第 6 題第 1 項）。
    // 預讀 references 只為算提示：讀不到就不帶提示、照常寫入，不因提示算不出而拒絕。
    let notice = '';
    await submit(async () => {
      if (!/^\d+$/.test(surface) || !/^\d+$/.test(datum)) throw new Error('請選擇基準與承載面。');
      let latest = null;
      try { latest = await apiRequest('references'); } catch { latest = null; }
      if (!owned()) return null;
      const existing = latest?.ok && Array.isArray(latest.guides)
        ? latest.guides.find(g => g.source === 'datum' && String(g.surface) === surface && String(g.datum) === datum) : null;
      const ids = await apiRequest('newid');
      if (!owned()) return null;
      if (!ids.ok || ids.guide == null) throw new Error(ids.error || '無法取得參考線編號，未加入。');
      if (existing) notice = `此面原已引用基準 ${datum}（參考線 ${existing.id}），已另加參考線 ${ids.guide}。`;
      return `guide ${ids.guide} ${surface} datum ${datum}`;
    }, () => notice);
  };
  const close = () => { if (dialog.dataset.busy === 'true') return; dialog.close(); dialog.remove(); };
  find('datum-close').onclick = close;
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  dialog.showModal();
  try { await reload(); } catch (error) { find('datum-feedback').textContent = error.message; }
}
document.getElementById('btnDatums').addEventListener('click', openDatumManager);

/* Edit the stored LOCAL expression, never reconstruct it from its evaluated coordinate. */
function editReferenceGuide(id) {
  if (document.getElementById('guide-editor') || oc.busy) return;
  const guide = fe.guides.find(g => g.id === id);
  if (!guide) return;
  const context = ReferenceWorkspace.context(), edit = oc.edit;
  const definition = g => JSON.stringify(g && [g.id,g.surface,g.source,g.datum,g.axis,g.expression]);
  const before = definition(guide), datum = guide.source === 'datum';
  const dialog = document.createElement('dialog'); dialog.id = 'guide-editor'; dialog.className = 'datum-manager';
  dialog.setAttribute('aria-labelledby','guide-editor-title');
  dialog.innerHTML = `<h2 id="guide-editor-title"></h2><p id="guide-editor-source"></p>
    <form id="guide-editor-form"><label>位置引用式<input id="guide-editor-expression" required autocomplete="off"></label>
    <p>修改來源後，引用這條線的角材會重新驗證；有連動時須確認預覽。尺寸仍由具名規格或既有幾何引用決定。</p>
    <p id="guide-editor-error" role="status" aria-live="polite"></p>
    <div class="impact-actions"><button type="button" class="btn" id="guide-editor-close">取消</button>
    <button type="button" class="btn" id="guide-editor-datum">前往共用基準</button>
    <button type="submit" class="btn primary" id="guide-editor-apply">套用來源</button></div></form>`;
  document.body.append(dialog);
  const find = name => dialog.querySelector('#guide-editor-' + name);
  find('title').textContent = `參考線 ${id} · 來源`;
  find('source').textContent = `承載面 ${guide.surface} · 沿 ${guide.axis} · ${guide.axis === 'u' ? 'v' : 'u'} = ${guide.off} mm` +
    (datum ? ` · 共用基準 ${guide.datum}，請修改共用來源` : ' · 局部引用');
  find('expression').value = datum ? `datum ${guide.datum}` : guide.expression;
  if(!datum)appendParameterSourceLinks(find('source'),guide.expression,()=>{if(pending)return false;dialog.close();dialog.remove();});
  find('expression').readOnly = datum; find('apply').hidden = datum; find('datum').hidden = !datum;
  let pending = false;
  const close = () => { if (pending) return; dialog.close(); dialog.remove(); };
  find('close').onclick = close;
  dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
  find('datum').onclick = () => { close(); openDatumManager(); };
  find('form').onsubmit = async event => {
    event.preventDefault(); if (datum || pending || oc.busy) return;
    const expression = find('expression').value.trim();
    if (!expression || /[\r\n#]/.test(expression)) { find('error').textContent = '請填寫單行合法位置引用式。'; return; }
    pending = true; find('apply').disabled = true; find('close').disabled = true;
    try {
      const refs = await apiRequest('references');
      if (ReferenceWorkspace.context() !== context || oc.edit !== edit || !refs.ok ||
          definition(refs.guides?.find(g => g.id === id)) !== before) {
        find('error').textContent = '來源或專案已變更，請關閉後重新開啟來源。'; return;
      }
      if (await emitLine(`move ${id} ${expression}`)) {
        pending = false; close();
        if (ReferenceWorkspace.context() === context && oc.edit === edit) await feAfterChange();
      } else find('error').textContent = '變更未套用；請檢查引用或重新確認連動預覽。';
    } catch (error) { find('error').textContent = error.message; }
    finally { pending = false; find('apply').disabled = false; find('close').disabled = false; }
  };
  dialog.showModal(); find(datum ? 'datum' : 'expression').focus();
}
/* GEO-195:選項來源改抽到 app.js::referenceAnchorEntries(bid,surf)(給占用判斷/錯誤訊息/
   這裡的排序共用同一份);這裡只負責排版成 <option>——占用的排到未占用之後,文字後綴
   「(已有角材 N)」,兩組各自維持原本順序。全部占用時不重排,第一個 <option> 仍是原順序
   第一條(瀏覽器預設選第一個 <option>,因此「預設選第一條未占用」不需要另外設 selected)。 */
function referenceAnchorOptions(bid, surf) {
  const entries = referenceAnchorEntries(bid, surf);
  const free = entries.filter(e => e.occupied == null);
  const busy = entries.filter(e => e.occupied != null);
  const groups = new Map();
  for (const entry of [...free, ...busy]) {
    const match = /^at-line grid (\d+) ([uv]) (-?\d+)(?: band (-?\d+))?/.exec(entry.value);
    const rule=GridRuleLines.parseAnchor(entry.value);
    const grid=match && fe.grids.find(g=>g.id===+match[1]);
    const group = (entry.occupied != null ? "已有角材 · " : "可用 · ") +
      (rule ? `來源規則 ${rule.systemId}/${rule.ruleKey} · 套用 ${rule.appliedGridId}` : match ? `${grid?.kind === 'subgrid' ? '子網格' : '主網格'} ${match[1]} · ${match[2]} 座標線` : entry.value.startsWith("at-line") ? "參考線" : entry.value.startsWith("at-face t") ? "角材側面" : "輪廓邊");
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(entry);
  }
  return [...groups].map(([label, items]) => `<optgroup label="${label}">` + items.map(({value,label,occupied}) =>
    `<option value="${ReferenceWorkspace.escape(value)}">${ReferenceWorkspace.escape(label)}${occupied != null ? `(已有角材 ${occupied})` : ""}</option>`).join('') + '</optgroup>').join('');
}
