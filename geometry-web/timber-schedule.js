/* F4a: a read-only view of native placed timbers. No dimension evaluation. */
(function(root,factory){const api=factory(typeof module==='object'&&module.exports?require('./assembly-provenance.js'):root.AssemblyProvenance);if(typeof module==='object'&&module.exports)module.exports=api;else root.TimberSchedule=api;})(typeof globalThis!=='undefined'?globalThis:this,provenance=>{
  'use strict';
  const positive=n=>Number.isSafeInteger(n)&&n>0;
  const timberId=n=>Number.isSafeInteger(n)&&n>=0&&n<=4294967295;
  const failure=(code,message)=>Object.assign(Error(message),{code});
  function assemblySource(references,t,g){
    const state=references.assembly,owners=[];
    for(const instance of state?.instances || []){
      const members=instance.members || [];
      if(instance.value?.source?.layout==='bay-repeat'&&instance.value.mapping?.some(m=>m.timberId===t.id)&&
        !members.some(m=>m.timberId===t.id))throw Error(`角材 ${t.id} 的生成來源映射與成員無法核對。`);
      for(const member of members)if(member.timberId===t.id)owners.push({instance,member});
    }
    if(!owners.length)return null;
    if(owners.length!==1)throw failure('ASSEMBLY_OWNER_AMBIGUOUS',`角材 ${t.id} 的生成來源身分不唯一。`);
    const {instance,member}=owners[0],source=instance.value?.source;
    const rule=state.rules?.find(r=>r.value.id===source?.rule?.id&&r.value.version===source.rule.version&&r.fingerprint===source.rule.fingerprint);
    const binding=state.bindings?.find(b=>b.value.id===source?.bindingId&&b.complete);
    const repeated=source?.layout==='bay-repeat';
    if(repeated&&(state.rules.filter(r=>r.value.id===source.rule.id&&r.value.version===source.rule.version).length!==1||
      state.bindings.filter(b=>b.value.id===source.bindingId).length!==1||
      binding?.value.rule?.id!==source.rule.id||binding.value.rule.version!==source.rule.version))
      throw Error(`角材 ${t.id} 的生成來源固定規則與材料配置無法核對。`);
    const identity=repeated?provenance.verifyRepeatMember(instance,member):null;
    const slotId=repeated?provenance.memberSlot(rule?.value,member):rule?.value.members.find(m=>m.id===member.memberId)?.slotId;
    const slot=binding?.value.slots.find(s=>s.slotId===slotId),effective=binding?.effective.find(s=>s.slotId===slotId);
    if(!slot||!effective||effective.A?.value!==g.A||effective.B?.value!==g.B)
      throw failure('ASSEMBLY_SOURCE_UNVERIFIED',`角材 ${t.id} 的生成尺寸來源尚未核對，料單未就緒。`);
    const origin={instanceId:source.id,...(repeated?{identity}:{memberId:member.memberId}),bindingId:source.bindingId,
      ruleId:source.rule.id,ruleVersion:source.rule.version,ruleFingerprint:source.rule.fingerprint,bindingFingerprint:binding.fingerprint};
    return {provenance:origin,sources:['A','B'].map(field=>({target:{kind:'timber',id:t.id,field},
      source:JSON.parse(JSON.stringify(slot[field])),effective:effective[field].value,path:effective[field].path,override:false,
      ...(Object.hasOwn(effective[field],'terminal')?{terminal:JSON.parse(JSON.stringify(effective[field].terminal))}:{})}))};
  }
  function derive(references,surface,ids=null){
    if(!references?.ok || !/^[a-f0-9]{64}$/.test(references.sourceFingerprint || '') || !timberId(surface) || !Array.isArray(references.timbers))
      throw failure('REFERENCES_UNVERIFIED','位置：角材料單／來源核對。\n原因：目前承載面或角材來源資料無法核對，尚不能列出可靠的料單。\n修改：重新開啟此承載面，等待角材清單載入後再查看料單；若仍失敗，保留以下診斷供查核。\n診斷：REFERENCES_UNVERIFIED；無法核對原生角材來源，料單尚未就緒。');
    const selected=ids===null?null:new Set(ids),seen=new Set(),rows=[];
    if(selected && [...selected].some(id=>!timberId(id)))throw failure('SCOPE_ID_INVALID','料單範圍身分不合法。');
    for(const t of references.timbers){
      if(!timberId(t.id)||seen.has(t.id))throw failure('TIMBER_ID_INVALID','原生角材身分不合法或重複。');
      seen.add(t.id);const g=t.geometry;
      if(g?.surface!==surface || selected && !selected.has(t.id))continue;
      if(![g.A,g.B,g.length].every(positive)||!['+u','-u','+v','-v'].includes(g.dir)||!['+n','-n'].includes(g.side)||
          !g.origin?.every(Number.isSafeInteger)||g.origin.length!==3||!g.axes?.[0]?.every(Number.isSafeInteger))
        throw failure('NOT_EVALUATED',`位置：角材料單／角材 ${t.id}。\n原因：正式完成尺寸、位置或方向資料不完整，無法可靠列入料單。\n修改：回到此面的角材清單，核對該角材的放置及尺寸來源，重新開啟此面取得求值結果後再查看料單。\n診斷：NOT_EVALUATED；角材 ${t.id} 的正式完成尺寸尚未求值，未加入料單。`);
      const assembly=assemblySource(references,t,g);
      const sources=assembly?.sources || (references.engineeringSources || []).filter(s=>s.target?.kind==='timber'&&s.target.id===t.id);
      const finish=g.origin.map((v,i)=>v+g.axes[0][i]*g.length);
      if(!finish.every(Number.isSafeInteger))throw failure('ENDPOINT_RANGE',`角材 ${t.id} 的端面座標超出精確範圍。`);
      rows.push({kind:'timber',id:t.id,surface,role:t.role,A:g.A,B:g.B,L:g.length,dir:g.dir,side:g.side,
        origin:[...g.origin],finish,anchor:t.definition?.anchor || '未提供',selector:t.definition?.selector || '依 R6 自動推導；支撐身分未提供',
        sources:JSON.parse(JSON.stringify(sources)),assembly:assembly?.provenance || null,sourceFingerprint:references.sourceFingerprint});
    }
    if(selected && rows.length!==selected.size)throw failure('SELECTION_STALE',`位置：承載面 ${surface} 的角材料單／選取範圍。\n原因：範圍內有角材已移除或不在此面。\n修改：在此面的角材清單重新選取仍存在的角材，再把料單範圍設為「所選角材集合」；也可明選「此承載面的全部角材」。\n診斷：SELECTION_STALE；所選角材已移除或不在此承載面，請重新選定範圍。`);
    return {schema:'native-timber-schedule/1',surface,scope:ids===null?'surface':'selection',ids:rows.map(r=>r.id),rows,
      sourceFingerprint:references.sourceFingerprint};
  }
  function sorted(rows,order='id'){return [...rows].sort(order==='length'?(a,b)=>a.L-b.L||a.id-b.id:(a,b)=>a.id-b.id);}
  /* U1: native declares the boundary -> finish -> fill -> host relationship.
     This is a view of that explicit union, never a change of timber ownership.
     Keep derive() host-exact: cutting-plan/1 and saved-model callers rely on it. */
  function deriveSource(references,surface,ids=null,deriveHost=derive){
    const index=references?.scheduleScopes;
    const unavailable=()=>{throw failure('SOURCE_SCOPE_UNVERIFIED','無法核對此面的派生宿主來源，料單尚未就緒。');};
    if(!timberId(surface)||index?.schema!=='native-timber-scopes/1'||index.ok!==true||!Array.isArray(index.scopes))unavailable();
    const declared=new Set();
    for(const s of index.scopes){if(!timberId(s?.surface)||declared.has(s.surface))unavailable();declared.add(s.surface);}
    const scope=index.scopes.find(s=>s.surface===surface),hosts=new Set();
    if(!scope||!(scope.boundaryId===null||timberId(scope.boundaryId))||!Array.isArray(scope.hosts)||!scope.hosts.length)unavailable();
    for(const h of scope.hosts){
      if(!timberId(h?.surface)||hosts.has(h.surface)||!declared.has(h.surface)||
        (h.surface!==surface&&(!timberId(h.fillId)||!timberId(h.finishId)||scope.boundaryId===null)))unavailable();
      hosts.add(h.surface);
    }
    if(!hosts.has(surface))unavailable();
    if(ids!==null&&(!Array.isArray(ids)||ids.some(id=>!timberId(id))))throw failure('SCOPE_ID_INVALID','料單範圍身分不合法。');
    const selected=ids===null?null:new Set(ids),rows=[];
    for(const host of hosts)for(const row of deriveHost(references,host).rows)if(!selected||selected.has(row.id))rows.push(row);
    rows.sort((a,b)=>a.id-b.id);
    if(selected&&rows.length!==selected.size)throw failure('SELECTION_STALE',`位置：承載面 ${surface} 與來源宿主的角材料單／選取範圍。\n原因：所選集合內有角材已移除，或不在此面及其來源宿主的範圍。\n修改：在此面的角材清單重新選取仍存在的角材，再選「所選角材集合」；也可明選「此承載面的全部角材」，或在選單提供時明選「本承載面與此邊界的派生宿主」。\n診斷：SELECTION_STALE；所選角材已移除或不在此來源範圍，請重新選定範圍。`);
    return {schema:'native-timber-schedule/1',surface,boundaryId:scope.boundaryId,scope:ids===null?'source':'selection',
      hosts:scope.hosts.map(h=>({...h})),ids:rows.map(r=>r.id),rows,sourceFingerprint:references.sourceFingerprint};
  }
  function cuttingScopes(snapshot){
    if(!snapshot?.rows?.length)throw failure('SCOPE_EMPTY','此料單沒有正式角材，無法建立裁切需求。');
    const groups=new Map(),seen=new Set();
    for(const row of snapshot.rows){
      if(row.kind!=='timber'||!timberId(row.id)||!timberId(row.surface)||seen.has(row.id)||
        !/^[a-f0-9]{64}$/.test(snapshot.sourceFingerprint||'')||row.sourceFingerprint!==snapshot.sourceFingerprint)
        throw failure('SOURCE_SCOPE_UNVERIFIED','無法核對料單的構件與實際宿主。');
      seen.add(row.id);if(!groups.has(row.surface))groups.set(row.surface,[]);groups.get(row.surface).push(row.id);
    }
    return [...groups].sort(([a],[b])=>a-b).map(([surface,ids])=>({surface,ids:ids.sort((a,b)=>a-b)}));
  }
  function dimension(mm,unit='mm'){return unit==='cm'?String(mm/10):String(mm);}
  function sourceText(row){const a=row.assembly,prefix=a?`組構實例 ${a.instanceId}／${provenance.identityLabel(provenance.ownerIdentity(a))}；配置 ${a.bindingId}；規則 ${a.ruleId} 第 ${a.ruleVersion} 版；`:'';return prefix+(row.sources.length?row.sources.map(s=>`${s.target.field}: ${s.path || JSON.stringify(s.source)}${s.override?'（物件覆寫）':''}`).join('；'):'直接尺寸；材料未設定');}
  function csvCell(value){let s=String(value??'');if(/^[\s\u0000-\u001f]*[=+\-@]/u.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';}
  function csv(snapshot,order='id'){
    const repeated=snapshot.assemblyIdentityColumns===true||snapshot.rows.some(r=>r.assembly?.identity);
    const header=['kind','timber_id','surface_id','role','A_mm','B_mm','finished_length_mm','direction','depth_side','dimension_source',
      'anchor','span_selector','start_world_mm','finish_world_mm','source_fingerprint','material','machining','dimension_source_definitions',
      'assembly_instance_id','assembly_member_id','binding_id','rule_id','rule_version','rule_fingerprint','binding_fingerprint',...(repeated?['assembly_identity']:[])];
    // 每次匯出重新讀取各列，共用本次已跳脫的相同文字。
    const encoded=new Map();
    function encode(value){
      const text=String(value??'');
      let cell=encoded.get(text);
      if(cell===undefined){
        cell=csvCell(text);
        encoded.set(text,cell);
      }
      return cell;
    }
    const lines=[header.map(encode).join(',')];
    for(const r of sorted(snapshot.rows,order)){
      const fields=[r.kind,r.id,r.surface,r.role,r.A,r.B,r.L,r.dir,r.side,sourceText(r),
      r.anchor,r.selector,JSON.stringify(r.origin),JSON.stringify(r.finish),r.sourceFingerprint,'未知／未設定','未知／未設定',JSON.stringify(r.sources,(key,value)=>key==='terminal'?undefined:value),
      r.assembly?.instanceId,r.assembly?.memberId,r.assembly?.bindingId,r.assembly?.ruleId,r.assembly?.ruleVersion,r.assembly?.ruleFingerprint,r.assembly?.bindingFingerprint,...(repeated?[r.assembly?.identity?JSON.stringify(r.assembly.identity):'']:[])];
      lines.push(fields.map(encode).join(','));
    }
    return '\ufeff'+lines.join('\r\n')+'\r\n';
  }
  return {derive,deriveSource,cuttingScopes,sorted,dimension,sourceText,csvCell,csv};
});
