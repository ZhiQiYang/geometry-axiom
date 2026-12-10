/* Face properties UI-1: form definitions only; native owns geometry and support. */
"use strict";
window.PanelFillWorkspace = (() => {
  const A=window.PanelFillAdapter,clone=A.clone,esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  let active=null,sourceReturn=null;const retiredSessions=new Set();
  const scalar=(value,label)=>{
    if(!/^-?\d+$/.test(String(value)))throw new Error(label+'須明設整數 mm。');
    const n=Number(value);if(!Number.isSafeInteger(n)||Math.abs(n)>100000000)throw new Error(label+'超出 D1 範圍。');return n;
  };
  const list=v=>Array.isArray(v)?v:[];
  const material=r=>r.value?{...r.value,fingerprint:r.fingerprint,archived:r.archived}:r;
  const ref=r=>JSON.stringify([r.id,r.version]);
  const finishRecords=s=>s.snapshot.finishSurfaces.filter(r=>r.boundaryId===s.boundaryId);
  const fillRecords=(s,id)=>s.snapshot.panelFills.filter(r=>r.definition.finishSurfaceId===id);
  const hostRecords=(s,id)=>s.snapshot.derivedPlacements.filter(r=>r.definition.fillId===id);
  const gridRecords=(s,id)=>list(s.snapshot.fillGrids).filter(r=>r.definition.hostId===id);
  function refusalPresentation(s){
    const diagnostic=s.candidate?{violations:s.candidate.violations,errors:s.candidate.uiContract.errors}:s.refusalDiagnostics;
    if(!diagnostic)return {diagnostic:null,messages:[]};
    const seen=new Set(),messages=[];
    for(const item of [...list(diagnostic.errors),...list(diagnostic.violations)]){
      const message=window.NativeWorkflowRefusals?.explain(item?.message,{flow:'panel-fill',
        fillId:item?.recordType==='panel-fill'?item.id:undefined});
      if(message&&!seen.has(message.raw)){seen.add(message.raw);messages.push(message);}
    }
    return {diagnostic,messages};
  }
  const parameters=s=>list(s.sources?.parameters).flatMap(p=>list(p.fields).filter(f=>f.type==='dimension').map(f=>({
    key:p.id+':'+f.id,label:`${p.name} / ${f.name}（${p.id}:${f.id}）`,parameterId:p.id,fieldId:f.id,value:f.value})));
  function sourceDraft(value,host=false) {
    if(typeof value==='number')return {kind:'literal',value:String(value),original:value};
    if(!value)return {kind:'literal',value:'',original:undefined};
    if(value.parameterId!==undefined)return {kind:'parameter',value:value.parameterId+':'+value.fieldId,original:clone(value)};
    if(host&&value.kind==='literal')return {kind:'literal',value:String(value.value),original:clone(value)};
    if(host&&value.kind==='spec')return {kind:'spec',value:value.name,original:clone(value)};
    if(host&&value.kind==='material')return {kind:'material',value:ref(value),original:clone(value)};
    throw new Error('來源型別不受本片支援；保留原定義，禁止轉換成明設值。');
  }
  function sourceValue(source,host=false) {
    let result;
    if(source.kind==='literal')result=scalar(source.value,'明設尺寸');
    else if(source.kind==='parameter'){
      if(!/^\d+:\d+$/.test(source.value))throw new Error('請明選尺寸參數欄位。');
      const [parameterId,fieldId]=source.value.split(':').map(Number);
      result={...(host?{kind:'parameter'}:{}),parameterId,fieldId};
    }else if(host&&source.kind==='spec'){
      if(!source.value)throw new Error('請明選具名尺寸。');result={kind:'spec',name:source.value};
    }else if(host&&source.kind==='material'){
      const value=JSON.parse(source.value||'null');if(!Array.isArray(value)||value.length!==2)throw new Error('請明選固定角材材料版本。');
      result={kind:'material',id:value[0],version:value[1],field:'B'};
    }else throw new Error('未知尺寸來源，禁止提交。');
    // Preserve literal-vs-source identity on an unchanged form, including kind:literal.
    if(host&&source.original?.kind==='literal'&&source.kind==='literal'&&source.original.value===result)return clone(source.original);
    return result;
  }
  function selectFinish(s,idValue) {
    const record=finishRecords(s).find(r=>String(r.id)===idValue),value=record?A.definition(record,'finish'):null;
    const frame=value?.frame||s.spaceFace?.frame;
    s.selection={finish:record?.id??null,fill:null,host:null};
    s.draft={finishId:value?.id??s.ids.finishSurface,name:value?.name??'',origin:frame?.origin.map(String)??['','',''],
      U:frame?.U??'',V:frame?.V??'',N:frame?.N??'',side:value?String(value.structureSide):'',
      obstacles:value?clone(value.obstacles):[],fill:false,host:false,remove:null};
    selectFill(s,record?String(fillRecords(s,record.id)[0]?.definition.id??'new'):'new');
  }
  function selectFill(s,idValue) {
    const record=fillRecords(s,s.draft.finishId).find(r=>String(r.definition.id)===idValue),value=record?.definition;
    s.selection.fill=value?.id??null;s.selection.host=null;
    Object.assign(s.draft,{fill:!!value,fillId:value?.id??s.ids.panelFill,panel:value?ref(value.panel):'',lengthAlong:value?.lengthAlong??'',
      fillOrigin:value?.origin.map(String)??['',''],gap:sourceDraft(value?.gap),pattern:value?.pattern??'',
      staggerAxis:value?.stagger?.axis??'',stagger:sourceDraft(value?.stagger?.value),
      threshold:value?value.threshold.parameterId+':'+value.threshold.fieldId:'',remove:null});
    selectHost(s,value?String(hostRecords(s,value.id)[0]?.definition.id??'new'):'new');
  }
  function selectHost(s,idValue) {
    const record=hostRecords(s,s.draft.fillId).find(r=>String(r.definition.id)===idValue),value=record?.definition;
    const grid=value?gridRecords(s,value.id)[0]:null;
    s.selection.host=value?.id??null;Object.assign(s.draft,{host:!!value,hostId:value?.id??s.ids.placement,h:sourceDraft(value?.h,true),remove:null,
      createGrid:false,gridMainAlong:grid?(grid.definition.mainAlong??'none'):''});
  }
  function operations(s) {
    const d=s.draft,ops=[],defs=s.snapshot;
    if(d.remove){const [kind,id]=d.remove;return [{op:'delete-'+kind,id}];}
    if(!d.name.trim())throw new Error('請填完成面名稱。');
    const axes=['+X','-X','+Y','-Y','+Z','-Z'];if(![d.U,d.V,d.N].every(a=>axes.includes(a)))throw new Error('請明選 U、V、N 三個軸向。');
    if(!['-1','1'].includes(d.side))throw new Error('請明選結構側。');
    const finish={id:d.finishId,name:d.name,boundaryId:s.boundaryId,frame:{origin:d.origin.map(v=>scalar(v,'框架原點')),U:d.U,V:d.V,N:d.N},
      structureSide:Number(d.side),obstacles:clone(d.obstacles)};
    const oldFinish=defs.finishSurfaces.find(r=>r.id===finish.id);
    if(!A.sameDefinition(finish,oldFinish?A.definition(oldFinish,'finish'):null,'finish'))ops.push({op:'put-finish-surface',value:finish});
    if(d.fill){
      const panel=JSON.parse(d.panel||'null');if(!Array.isArray(panel)||panel.length!==2)throw new Error('請明選已發布的固定面材版本。');
      if(!['u','v'].includes(d.lengthAlong))throw new Error('請明選面材長邊軸向，正方形面材亦需明選。');
      if(!['straight','stagger'].includes(d.pattern))throw new Error('請明選鋪排方式。');
      if(!/^\d+:\d+$/.test(d.threshold))throw new Error('請明選支撐門檻 X 的尺寸參數欄位。');
      const [parameterId,fieldId]=d.threshold.split(':').map(Number);
      const fill={id:d.fillId,finishSurfaceId:d.finishId,panel:{id:panel[0],version:panel[1]},lengthAlong:d.lengthAlong,
        origin:d.fillOrigin.map(v=>scalar(v,'鋪排原點')),gap:sourceValue(d.gap),pattern:d.pattern,threshold:{parameterId,fieldId}};
      if(d.pattern==='stagger'){if(!['u','v'].includes(d.staggerAxis))throw new Error('請明選交丁軸向。');fill.stagger={axis:d.staggerAxis,value:sourceValue(d.stagger)};}
      const previous=defs.panelFills.find(r=>r.definition.id===fill.id)?.definition;
      if(A.canonical(fill)!==A.canonical(previous))ops.push({op:'put-panel-fill',value:fill});
      if(d.host){const host={id:d.hostId,fillId:d.fillId,h:sourceValue(d.h,true)},previous=defs.derivedPlacements.find(r=>r.definition.id===d.hostId)?.definition;
        if(A.canonical(host)!==A.canonical(previous))ops.push({op:'put-derived-placement',value:host});}
      else if(s.selection.host!==null)throw new Error('已有宿主請使用「刪除宿主候選」，不可暗中移除。');
    }else if(s.selection.fill!==null)throw new Error('已有鋪排請使用「刪除鋪排候選」，不可暗中移除。');
    if(d.createGrid){
      if(!s.contract?.supportedActions.includes('create-from-fill-grid'))throw new Error('目前服務尚未提供來源主格建立能力。');
      if(!d.fill||!d.host||s.selection.fill===null||s.selection.host===null)throw new Error('請先確認正式鋪排與派生宿主，再建立來源主格。');
      if(!['u','v','none'].includes(d.gridMainAlong))throw new Error('請明選來源主格的主支偏好，或明選未設定。');
      const value={fillId:d.fillId,hostId:d.hostId,mainAlong:d.gridMainAlong==='none'?null:d.gridMainAlong};
      const existing=gridRecords(s,d.hostId)[0]?.definition;
      if(existing){
        if(existing.fillId!==value.fillId||existing.mainAlong!==value.mainAlong)throw new Error('宿主已有不同來源或主支偏好的主格；本次建立不替換既有定義。');
      }else ops.push({op:'create-from-fill-grid',value}); // PF4_CREATE_FORM_WIRE
    }
    return ops;
  }
  const input=(label,key,value,attrs='')=>`<label>${esc(label)}<input data-pf-field="${key}" value="${esc(value)}" ${attrs}></label>`;
  const select=(label,key,value,options)=>{
    const retained=value!==''&&value!==null&&value!==undefined&&!options.some(([v])=>String(v)===String(value));
    const rows=retained?[...options,[value,`目前無此選項：${value}（請重新選擇）`]]:options;
    return `<label>${esc(label)}<select data-pf-field="${key}">${rows.map(([v,t])=>`<option value="${esc(v)}"${String(v)===String(value)?' selected':''}>${esc(t)}</option>`).join('')}</select></label>`;
  };
  const options=(items,label)=>[['','請明選'],...items.map(item=>[item.key,label?label(item):item.label])];
  function sourceFields(s,label,key,d,host=false,extension='') {
    const kinds=[['literal','明設整數 mm'],['parameter','尺寸參數欄位'],...(host?[['spec','具名尺寸'],['material','固定角材版本 B']]:[])];
    let value;
    if(d.kind==='literal')value=input('明設值',key+'.value',d.value,'inputmode="numeric"');
    else if(d.kind==='parameter')value=select('來源欄位',key+'.value',d.value,options(parameters(s)));
    else if(d.kind==='spec')value=select('具名尺寸',key+'.value',d.value,[['','請明選'],...list(s.sources.specs).map(r=>[r.name,r.name+' = '+r.value+' mm'])]);
    else value=select('固定材料版本',key+'.value',d.value,[['','請明選'],...list(s.sources.materials).map(material).filter(r=>r.kind==='timber').map(r=>[ref(r),`${r.name} · ${r.id} v${r.version} · B=${r.B}`])]);
    let typed;try{typed=sourceValue(d,host);}catch(_){typed={kind:d.kind,input:d.value};}
    return `<fieldset class="pf-source"><legend>${esc(label)}</legend>${select('來源種類',key+'.kind',d.kind,kinds)}${value}<output data-pf-source="${key}">定義來源：${esc(JSON.stringify(typed))}</output>${extension}</fieldset>`;
  }
  function form(s) {
    const d=s.draft,axes=[['','請明選'],...['+X','-X','+Y','-Y','+Z','-Z'].map(a=>[a,a])];
    const finishes=finishRecords(s),fills=fillRecords(s,d.finishId),hosts=hostRecords(s,d.fillId);
    const obstacleOptions=[...list(s.objects.columns).map(r=>({ref:'c'+r.id,name:r.name||'柱 '+r.id})),...list(s.objects.beams).map(r=>({ref:'b'+r.id,name:r.name||'樑 '+r.id}))];
    for(const value of d.obstacles)if(!obstacleOptions.some(r=>r.ref===value))obstacleOptions.push({ref:value,name:value+'（目前來源不存在）'});
    const disabled=['loading','confirming','unknown'].includes(s.phase)||s.retired;
    const gridControls=s.contract?.supportedActions.includes('create-from-fill-grid')&&s.selection.fill!==null&&s.selection.host!==null?`<div data-pf-grid-setup>
      ${gridRecords(s,d.hostId).length?`<p data-pf-grid-existing>來源主格 #${gridRecords(s,d.hostId)[0].id} 已引用此鋪排；有效值隨來源重算。本入口不替換其來源或主支偏好。</p>`:
        `<label class="pf-toggle"><input type="checkbox" data-pf-field="createGrid"${d.createGrid?' checked':''}>建立跟隨此鋪排的主格</label>
        ${d.createGrid?select('主支偏好（不改變格線幾何）','gridMainAlong',d.gridMainAlong,[['','請明選'],['u','沿 u'],['v','沿 v'],['none','未設定']]):''}`}</div>`:'';
    // 門檻提議的常駐句陳述兩種返回結果（決策包第 6 題第 3 項；I8a，公理層.md:1313-1314、:1326）：
    // 定義未變保留輸入；外部變更依目前定義重讀、不帶回。只改字，不新增可見元素。
    return `<fieldset class="pf-form"${disabled?' disabled':''}><legend>本面定義</legend>
      ${select('完成面','selectFinish',s.selection.finish??'new',[...finishes.map(r=>[r.id,`${r.name} · #${r.id}`]),['new','新增完成面']])}
      ${d.remove?`<p class="pf-warning">待刪除 ${esc(d.remove[0])} #${esc(d.remove[1])}。預覽會檢查全部依賴，確認前正式資料保持不變。</p><button type="button" data-pf-action="restore-edit">返回編輯</button>`:`
      ${input('完成面名稱','name',d.name,'maxlength="160"')}
      <fieldset><legend>明設完成面框架（值快照，不會改寫投影定義）</legend><div class="pf-fields">${d.origin.map((v,i)=>input(['O.x mm','O.y mm','O.z mm'][i],'origin.'+i,v,'inputmode="numeric"')).join('')}${['U','V','N'].map(k=>select(k+' 軸向',k,d[k],axes)).join('')}${select('結構側','side',d.side,[['','請明選'],['1','+N 側'],['-1','−N 側']])}</div></fieldset>
      <fieldset><legend>明選障礙（只有勾選來源參與）</legend><div class="pf-obstacles">${obstacleOptions.map(r=>`<label><input type="checkbox" data-pf-obstacle="${esc(r.ref)}"${d.obstacles.includes(r.ref)?' checked':''}>${esc(r.name)} · ${esc(r.ref)}</label>`).join('')||'<p>目前沒有柱樑；空集合不套用障礙。</p>'}</div></fieldset>
      ${s.selection.finish!==null?'<button type="button" data-pf-action="delete-finish">刪除此完成面候選</button>':''}
      ${select('鋪排定義','selectFill',s.selection.fill??'new',[...fills.map(r=>[r.definition.id,'鋪排 #'+r.definition.id]),['new','新增鋪排']])}
      <label class="pf-toggle"><input type="checkbox" data-pf-field="fill"${d.fill?' checked':''}>設定鋪排（PF-2／3）</label>
      ${d.fill?`<fieldset><legend>鋪排 #${d.fillId}</legend><div class="pf-fields">${select('固定面材版本','panel',d.panel,[['','請明選'],...list(s.sources.materials).map(material).filter(r=>r.kind==='panel').map(r=>[ref(r),`${r.name} · ${r.id} v${r.version} · ${r.width}×${r.length} · 厚 ${r.thickness??'未設'}`])])}${select('面材長邊軸向','lengthAlong',d.lengthAlong,[['','請明選'],['u','u 軸'],['v','v 軸']])}${d.fillOrigin.map((v,i)=>input(['鋪排原點 u mm','鋪排原點 v mm'][i],'fillOrigin.'+i,v,'inputmode="numeric"')).join('')}${select('鋪排方式','pattern',d.pattern,[['','請明選'],['straight','正排'],['stagger','交丁']])}${select('支撐門檻 X（尺寸參數）','threshold',d.threshold,options(parameters(s)))}</div>
      ${s.selection.fill===null?'<section data-pf-threshold-proposal><p>建議新建 8 mm 的 D31 尺寸欄位作為 X，也可在上方改選既有欄位。來源將另行建立並獨立確認、可復原；取消鋪排不撤銷來源操作。返回時重新讀取來源並保留本次輸入；原完成面、鋪排或宿主定義若已在外部變更，改依目前定義、不帶回先前輸入。舊候選不可確認。</p><button type="button" data-pf-action="propose-threshold">準備新的 8 mm 門檻欄位…</button></section>':''}
      ${sourceFields(s,'板縫 gap','gap',d.gap)}${d.pattern==='stagger'?select('交丁軸向','staggerAxis',d.staggerAxis,[['','請明選'],['u','u 軸'],['v','v 軸']])+sourceFields(s,'交丁量','stagger',d.stagger):''}
      ${s.selection.fill!==null?'<button type="button" data-pf-action="delete-fill">刪除此鋪排候選</button>':''}
      ${select('宿主定義','selectHost',s.selection.host??'new',[...hosts.map(r=>[r.definition.id,'宿主 #'+r.definition.id]),['new','新增宿主']])}
      <label class="pf-toggle"><input type="checkbox" data-pf-field="host"${d.host?' checked':''}>設定派生宿主（PF-H）</label>
      ${d.host?sourceFields(s,'宿主與主格：角材層厚 h（不暗設為 0）','h',d.h,true,gridControls):''}
      ${s.selection.host!==null?'<button type="button" data-pf-action="delete-host">刪除此宿主候選</button>':''}</fieldset>`:''}`}</fieldset>`;
  }
  function exact(value) {return typeof value==='object'?JSON.stringify(value):String(value??'未提供');}
  const table=(headers,rows)=>`<div class="pf-table-scroll"><table><thead><tr>${headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>'<td>'+esc(exact(v))+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
  // Presentation only: retain every native leaf and its original path. Decimal
  // strings and signed indices never pass through Number or geometry helpers.
  const fieldNames={id:'編號',name:'名稱',hostId:'宿主編號',fillId:'鋪排編號',finishSurfaceId:'完成面編號',boundaryId:'邊界編號',
    mainAlong:'主支偏好',definition:'定義來源',derived:'原生有效值',indexSpace:'格線索引空間',bandIndexSpace:'列索引空間',
    side:'結構側',fillSide:'結構側',structureSide:'結構側',staggerAxis:'交丁軸',staggerDelta:'交丁量（mm）',
    axes:'各軸',u:'u 軸',v:'v 軸',U:'U 軸向',V:'V 軸向',N:'N 軸向',baseCoordinate:'基準座標（mm）',pitch:'節距（mm）',baseIndex:'基準索引 k',
    frame:'框架',origin:'原點（mm）',obstacles:'明選障礙',panel:'固定面材',version:'版本',lengthAlong:'面材長邊軸向',
    gap:'板縫（mm）',pattern:'鋪排方式',stagger:'交丁設定',axis:'軸向',value:'值',threshold:'支撐門檻來源',parameterId:'參數編號',fieldId:'欄位編號',h:'角材層厚（mm）',
    kind:'種類',mode:'模式',field:'來源欄位',surface:'宿主編號',bindingId:'配置編號',evaluatedFill:'鋪排有效值',sourceSystem:'來源系統',
    parentId:'父格編號',cell:'所屬格單元',divisions:'分割數',bounds:'可見範圍（mm）',geometryMode:'幾何列舉方式',geometryExact:'完整幾何列舉',
    query:'原生查詢',ok:'查詢成功',exact:'完整列舉',rect:'查詢範圍（mm）',defined:'已有定義',firstIndex:'首索引 k',lastIndex:'末索引 k',total:'總數',stride:'抽樣步幅',
    lines:'格線',index:'格線索引 k',coordinate:'座標（mm）',segments:'可見線段（mm）',a:'起點',b:'終點',
    uDefinition:'u 軸來源',vDefinition:'v 軸來源',indices:'格線索引',lattice:'週期基準',role:'角色',priority:'優先序',
    dependencies:'下游依賴',children:'子格',guides:'參考線',timbers:'角材',off:'位置（mm）',source:'引用來源',band:'面材列索引 band',
    seamOverrides:'明示縫中心',center:'中心座標（mm）',k:'格線索引 k',bands:'面材列範圍',lo:'下界',hi:'上界'};
  function displayScalar(value,key) {
    if(value===null)return '未設定';if(value===undefined)return '未提供';
    if(typeof value==='boolean')return value?'是':'否';
    if(key==='mainAlong'&&['u','v'].includes(value))return '沿 '+value;
    const words={indexSpace:{lattice:'帶符號格線索引 k'},bandIndexSpace:{'panel-row':'面材列索引 band'},
      pattern:{straight:'正排',stagger:'交丁'},kind:{main:'主格',literal:'明設值',parameter:'參數引用',material:'材料引用',spec:'具名尺寸'},
      mode:{'from-fill':'跟隨鋪排',sample:'抽樣',exact:'完整'},geometryMode:{sample:'抽樣',exact:'完整'},role:{primary:'主支',secondary:'次支'}};
    return Object.hasOwn(words,key)&&Object.hasOwn(words[key],value)?words[key][value]:String(value);
  }
  function nativeFields(record) {
    const fields=new Map();
    function visit(value,parts,labels) {
      const key=parts.at(-1),name=parts.join('.');
      if(value!==null&&typeof value==='object'&&Object.keys(value).length){
        if(Array.isArray(value)&&value.every(v=>v===null||typeof v!=='object')){
          fields.set(name,{label:labels.join(' · '),value:value.map(v=>displayScalar(v,key)).join('、')});return;
        }
        for(const [child,item] of Object.entries(value)){
          const label=Array.isArray(value)?'第 '+(Number(child)+1)+' 筆':child==='value'&&['h','gap','stagger'].includes(parts[0])?'值（mm）':Object.hasOwn(fieldNames,child)?fieldNames[child]:child;
          visit(item,[...parts,child],[...labels,label]);
        }
        return;
      }
      fields.set(name,{label:labels.join(' · '),value:value&&typeof value==='object'?'無項目':displayScalar(value,key)});
    }
    if(record!==null&&record!==undefined)for(const [key,value] of Object.entries(record))visit(value,[key],[Object.hasOwn(fieldNames,key)?fieldNames[key]:key]);
    return fields;
  }
  function readableTable(title,states,attributes='') {
    const columns=states.map(nativeFields),keys=[...new Set(columns.flatMap(c=>[...c.keys()]))];
    const headers=states.length===2?['欄位','確認前','候選後']:['欄位','原生值'];
    const rows=keys.map(key=>`<tr data-pf-field-path="${esc(key)}"><th scope="row">${esc(columns.find(c=>c.has(key)).get(key).label)}</th>${columns.map((c,i)=>'<td>'+esc(states[i]===null||states[i]===undefined?'不存在':c.get(key)?.value??'未提供')+'</td>').join('')}</tr>`).join('');
    return `<article class="pf-record-card" ${attributes}><table class="pf-readable-table" data-pf-columns="${headers.length}"><caption>${esc(title)}</caption><thead><tr>${headers.map(h=>'<th scope="col">'+h+'</th>').join('')}</tr></thead><tbody>${rows||'<tr><th scope="row">存在狀態</th>'+states.map(s=>'<td>'+(s==null?'不存在':'無欄位')+'</td>').join('')+'</tr>'}</tbody></table></article>`;
  }
  function gridDisplayRecord(record) {
    if(!record)return record;
    const pick=(value,keys)=>Object.fromEntries(keys.filter(k=>Object.hasOwn(value,k)).map(k=>[k,value[k]]));
    const result=pick(record,['id','surface','fillId','mainAlong','indexSpace','bandIndexSpace','fillSide','geometryMode','geometryExact']);
    if(record.evaluatedFill)result.evaluatedFill=pick(record.evaluatedFill,['staggerAxis','staggerDelta']);
    if(record.lattice)result.lattice=Object.fromEntries(Object.entries(record.lattice).map(([axis,value])=>[axis,pick(value,['baseCoordinate','pitch','baseIndex'])]));
    // The primary comparison is about the live source and exact axis basis.
    // Sampled lines/segments/query metadata stay in the complete native
    // before/after JSON below; sampling is never presented as full geometry.
    return result;
  }
  function impact(candidate) {
    const kinds={'finish-surface':['完成面','finishSurfaces'],'panel-fill':['鋪排','panelFills'],'derived-placement':['派生宿主','derivedPlacements'],'fill-grid':['來源主格','fillGrids']};
    const changes={created:'新增',modified:'定義修改',deleted:'刪除',derived:'原生派生結果變動'};
    const record=(state,key,id)=>list(state?.[key]).find(r=>(r.definition?.id??r.id)===id);
    const definition=r=>{if(!r)return null;if(r.definition)return r.definition;const {derived,...value}=r;return value;};
    const rows=list(candidate.changes).map(change=>{
      const kind=change.record??'finish-surface',entry=kinds[kind],key=entry?.[1];
      return [`${entry?.[0]??kind} #${change.id}`,changes[change.change]??change.change,
        definition(record(candidate.before,key,change.id)),definition(record(candidate.after,key,change.id))];
    });
    const dependencies=candidate.dependencies;
    const beforeTimbers=list(dependencies?.before?.geometry?.timbers),afterTimbers=list(dependencies?.after?.geometry?.timbers);
    const timberIds=[...new Set([...beforeTimbers,...afterTimbers].map(t=>t.id))];
    const beforeHosts=list(candidate.before?.derivedPlacements),afterHosts=list(candidate.after?.derivedPlacements);
    const hostIds=[...new Set([...beforeHosts,...afterHosts].map(h=>h.definition.id))];
    const dependencyTables=(key,label)=>{const before=list(dependencies?.before?.geometry?.[key]),after=list(dependencies?.after?.geometry?.[key]);
      return [...new Set([...before,...after].map(r=>r.id))].map(id=>readableTable(label+' #'+id,[before.find(r=>r.id===id),after.find(r=>r.id===id)].map(r=>key==='grids'?gridDisplayRecord(r):r))).join('')||'<p>沒有'+label+'紀錄。</p>';};
    return `<section class="pf-impact" data-pf-impact aria-label="確認前後的原生變更與下游影響"><h4>確認前後影響（尚未套用）</h4>
      <p data-pf-native-changes>原生列出 ${rows.length} 筆變更：${rows.map(r=>esc(r[0]+'・'+r[1])).join('、')||'沒有變更紀錄'}。</p>
      <section data-pf-definition-impact>${rows.map((r,i)=>readableTable(r[0]+' · '+r[1],[r[2],r[3]],`data-pf-record="${esc((candidate.changes[i].record??'finish-surface')+':'+candidate.changes[i].id)}"`)).join('')}</section>
      ${list(candidate.before?.fillGrids).length||list(candidate.after?.fillGrids).length?`<section data-pf-grid-impact><h5>主格與引用的參考線</h5>
        ${dependencyTables('grids','主格')}
        <div data-pf-guide-impact>${dependencyTables('guides','參考線')}</div></section>`:''}
      ${hostIds.length?`<section data-pf-dependency-impact aria-label="宿主與既有角材前後影響"><h5>宿主與既有角材</h5>
        <p>宿主 ${hostIds.map(id=>'#'+id).join('、')}；原生回覆的下游角材 ${timberIds.length} 支${timberIds.length?'（'+timberIds.map(id=>'#'+id).join('、')+'）':''}。以下保留確認前後紀錄，未變更的紀錄也列出。</p>
        ${table(['宿主','確認前原生結果','候選原生結果'],hostIds.map(id=>['#'+id,record(candidate.before,'derivedPlacements',id)?.derived??'不存在',record(candidate.after,'derivedPlacements',id)?.derived??'不存在']))}
        ${dependencies?table(['既有角材','確認前原生紀錄','候選原生紀錄'],timberIds.map(id=>['#'+id,beforeTimbers.find(t=>t.id===id)??'不存在',afterTimbers.find(t=>t.id===id)??'不存在'])):'<p role="alert">原生未提供宿主下游前後資料，無法核對影響。</p>'}</section>`:''}
      <details data-pf-impact-full><summary>查看原生完整前後資料與變更清單</summary>
        <h5>確認前</h5><pre data-pf-impact-before>${esc(JSON.stringify(candidate.before,null,2))}</pre>
        <h5>候選後</h5><pre data-pf-impact-after>${esc(JSON.stringify(candidate.after,null,2))}</pre>
        <h5>原生變更清單</h5><pre data-pf-impact-changes>${esc(JSON.stringify(candidate.changes,null,2))}</pre>
        <h5>下游依賴：確認前</h5><pre data-pf-dependencies-before>${esc(JSON.stringify(dependencies?.before??null,null,2))}</pre>
        <h5>下游依賴：候選後</h5><pre data-pf-dependencies-after>${esc(JSON.stringify(dependencies?.after??null,null,2))}</pre>
      </details></section>`;
  }
  function picture(fill) {
    const d=fill.derived;if(d?.error)return '';
    const loops=list(d?.tiles).flatMap(t=>list(t.fragments).map(f=>f.outer));
    const points=loops.flat();if(!points.length)return '<p>原生結果：零片。</p>';
    // Viewport arithmetic only. Never create/cut geometry or recompute native values.
    const display=points.map(p=>p.map(v=>Number(v)));
    if(display.some(p=>p.length!==2||p.some(v=>!Number.isSafeInteger(v))))return '<p>此座標無法安全繪圖，以下保留完整精確資料。</p>';
    const xs=display.map(p=>p[0]),ys=display.map(p=>p[1]),x=Math.min(...xs),y=Math.min(...ys),width=Math.max(...xs)-x,height=Math.max(...ys)-y;
    const paths=list(d.tiles).flatMap(t=>list(t.fragments).map(f=>`<path d="${[f.outer,...list(f.holes)].map(loop=>'M '+loop.map(p=>p.map(esc).join(' ')).join(' L ')+' Z').join(' ')}" fill-rule="evenodd"><title>片 ${esc(JSON.stringify(f.key))} · 面積 ${esc(f.area)} mm²</title></path>`)).join('');
    const seams=list(d.support).map((p,index)=>{
      const seam=d.effectiveSeams[p.seam];
      return `<line data-pf-support="${index}" data-supported="${p.supported}" x1="${esc(seam.axis==='u'?seam.coordinate:p.range[0])}" y1="${esc(seam.axis==='u'?p.range[0]:seam.coordinate)}" x2="${esc(seam.axis==='u'?seam.coordinate:p.range[1])}" y2="${esc(seam.axis==='u'?p.range[1]:seam.coordinate)}"><title>原生子段 ${esc(JSON.stringify(p.range))}：左側實寬 ${esc(p.left)} mm；右側實寬 ${esc(p.right)} mm；X ${esc(d.threshold?d.threshold.num+'/'+d.threshold.den:'未提供')} mm；${p.supported?'支撐足夠':'支撐不足（可保存）'}</title></line>`;
    }).join('');
    return `<svg class="pf-layout" role="img" aria-label="原生裁片與有效板縫；支撐狀態另列文字" viewBox="${x} ${y} ${width||1} ${height||1}" preserveAspectRatio="xMidYMid meet"><g class="pf-tiles">${paths}</g><g class="pf-seams">${seams}</g></svg>`;
  }
  // 供 PF-6 子表單使用：只讀呼叫方的 selected after，不從父表單取正式世界。
  function projectionDetails(state,fillId){
    const fill=list(state?.panelFills).find(r=>r.definition.id===fillId),d=fill?.derived;
    const host=list(state?.derivedPlacements).find(r=>r.definition.fillId===fillId);
    const grid=list(state?.fillGrids).find(r=>r.definition.fillId===fillId&&r.definition.hostId===host?.id);
    return `<details><summary>本次候選：裁片與來源明細</summary>
      ${d&&!d.error?table(['裁片完整鍵','面積 mm²'],list(d.tiles).flatMap(t=>list(t.fragments).map(f=>[f.key,f.area]))):'<p>裁片資料未提供。</p>'}
      ${table(['有效板縫完整鍵'],list(d?.effectiveSeams).map(seam=>[seam]))}
      ${host?readableTable('派生宿主：來源與框架',[{definition:host.definition,frame:host.derived?.frame}]):'<p>未提供宿主。</p>'}
      ${table(['宿主邊完整鍵','起點','終點','固定狀態'],list(host?.derived?.components).flatMap(c=>list(c.edges).map(e=>[e.key,e.start,e.end,e.fixity])))}
      ${grid?readableTable('來源主格：定義與原生有效值',[{definition:grid.definition,derived:grid.derived}]):'<p>未提供來源主格。</p>'}</details>`;
  }
  function results(s) {
    if(s.phase==='committed'&&!s.snapshotFresh)return '<p>確認回執已取得；請重新開啟讀取正式來源。本視圖不沿用舊結果。</p>';
    if(s.phase==='editing'&&s.dirty)return '<p>輸入已變更；尚無目前輸入的原生結果。</p>';
    const state=s.candidate?.after||(['editing','committed'].includes(s.phase)?s.snapshot:null);
    if(!state)return '<p>尚無目前輸入的原生結果。</p>';
    const finishes=state.finishSurfaces.filter(f=>f.boundaryId===s.boundaryId),ids=new Set(finishes.map(f=>f.id));
    const fills=state.panelFills.filter(f=>ids.has(f.definition.finishSurfaceId)).map(f=>f.derived?f:{...f,derived:{error:'原生結果未完整提供'}}),fillIds=new Set(fills.map(f=>f.definition.id));
    const spatial=s.candidate?.spatial?.after||(['editing','committed'].includes(s.phase)?s.spatial:null);
    return `<section class="pf-results" aria-label="原生完成面結果"><h3>${s.candidate?'候選結果（尚未套用）':'正式來源結果'}</h3>
      ${s.candidate?impact(s.candidate):''}
      ${builderSupported(s)||snapshotSupported(s)?fills.map(f=>`<details data-pf-fill-actions="${f.definition.id}"><summary>鋪排 #${f.definition.id} 動作</summary><div class="pf-fill-actions">${builderSupported(s)?`<button type="button" data-pf-action="suggest-timbers" data-pf-fill-id="${f.definition.id}"${builderAvailable(s)?'':' disabled'}>建議角材</button>`:''}${snapshotSupported(s)?`<button type="button" data-pf-action="grid-snapshot" data-pf-fill-id="${f.definition.id}"${snapshotAvailable(s)?'':' disabled'}>取獨立網格快照</button>`:''}</div></details>`).join(''):''}
      ${window.PanelFillSpatial?window.PanelFillSpatial.render(spatial):''}
      ${spatial?`<details data-pf5-source-details><summary>完整完成面與宿主來源</summary><pre>${esc(JSON.stringify({finishSurfaces:finishes,derivedPlacements:state.derivedPlacements.filter(h=>fillIds.has(h.definition.fillId))},null,2))}</pre></details>`:finishes.map(f=>`<details><summary>${esc(f.name)} · 完成面 #${f.id} · ${f.derived?.error?'錯誤':'原生框架與障礙'}</summary>${table(['欄位','精確原生值'],[['frame',f.frame],['結構側',f.structureSide],['明選障礙',f.obstacles],['region',f.derived?.region],['障礙判定',f.derived?.obstacles],...(f.derived?.error?[['錯誤',f.derived.error]]:[])])}</details>`).join('')}
      ${fills.map(f=>{const d=f.derived;return `<article data-pf-fill-result="${f.definition.id}"><h4>鋪排 #${f.definition.id}</h4>${d?.error?'<p role="alert">原生錯誤：'+esc(d.error)+'</p>':`${picture(f)}<p>片數 ${esc(d.tileCount)} · 裁片數 ${esc(d.fragmentCount)} · 整片 ${esc(d.wholeCount)} · 厚 ${esc(d.thickness)} mm</p>${table(['裁片完整 key','面積 mm²'],list(d.tiles).flatMap(t=>list(t.fragments).map(p=>[p.key,p.area])))}<h5>有效板縫／支撐</h5><p>X 來源：參數 ${esc(f.definition.threshold.parameterId)}／欄位 ${esc(f.definition.threshold.fieldId)}</p>${table(['seam','區間','左側實寬 mm','右側實寬 mm','有效 X mm','判定'],list(d.support).map(p=>[p.seam,p.range,p.left,p.right,d.threshold?d.threshold.num+'/'+d.threshold.den:'未提供',p.supported?'支撐足夠':'支撐不足（可保存）']))}<details><summary>完整板縫鍵、非板縫與障礙分層</summary>${table(['類型','精確原生值'],[['有效板縫',d.effectiveSeams],['非板縫（不是支撐不足）',d.nonSeams],['非板縫原因',d.nonSeamReason],['障礙分層',d.obstacles]])}</details>`}<details><summary>定義來源（與有效值分開）</summary><pre>${esc(JSON.stringify(f.definition,null,2))}</pre></details></article>`;}).join('')}
      ${spatial?'':state.derivedPlacements.filter(h=>fillIds.has(h.definition.fillId)).map(h=>`<details><summary>宿主 #${h.definition.id} · ${h.derived?.error?'錯誤':'原生 h／框架／完整邊鍵'}</summary>${table(['欄位','精確原生值'],[['h 來源',h.definition.h],['h 有效值',h.derived?.h],['frame',h.derived?.frame],['components／完整邊鍵',h.derived?.components],...(h.derived?.error?[['錯誤',h.derived.error]]:[])])}</details>`).join('')}
      ${list(state.fillGrids).filter(g=>fillIds.has(g.definition.fillId)).map(g=>`<details data-pf-grid-result="${g.id}"><summary>來源主格 #${g.id} · 跟隨鋪排 #${g.definition.fillId}</summary>
        <p>定義來源與下方原生有效值分開保存；修改來源鋪排需重新預覽，取消不改正式主格。</p>
        ${readableTable('主格定義與有效值',[{definition:g.definition,derived:g.derived}])}</details>`).join('')}</section>`;
  }
  function display() {
    if(!active)return;const pane=document.querySelector('#faceInspectorContent [data-fi-pane="prop"]');if(pane)render(pane,active.boundaryId,true);
  }
  const builderSupported=s=>s.contract?.supportedActions.includes('suggest-timbers')===true;
  const snapshotSupported=s=>s.sources?.panel_fill_snapshot?.schema==='panel-fill-snapshot-native/1'&&s.sources.panel_fill_snapshot.supported===true&&s.sources.panel_fill_snapshot.complete===false;
  function definitionActionsAvailable(s) {
    if(s.retired||s.dirty||s.candidate||!s.snapshotFresh||!['editing','committed'].includes(s.phase))return false;
    try{return operations(s).length===0;}catch(_){return false;}
  }
  const builderAvailable=s=>builderSupported(s)&&definitionActionsAvailable(s);
  const snapshotAvailable=s=>snapshotSupported(s)&&definitionActionsAvailable(s);
  function render(pane,bid,force=false) {
    if(window.PanelFillSnapshotWorkspace?.activeFor(bid))return window.PanelFillSnapshotWorkspace.render(pane,bid,force);
    if(window.PanelFillBuilderWorkspace?.activeFor(bid))return window.PanelFillBuilderWorkspace.render(pane,bid,force);
    const s=active;if(!s||s.boundaryId!==Number(bid))return false;
    if(pane.id==='faceInspectorContent')pane=pane.querySelector('[data-fi-pane="prop"]')||pane;
    const previous=pane.querySelector('[data-pf-workspace]');if(!force&&previous===s.renderedRegion)return true;
    const focused=previous?.contains(document.activeElement)?document.activeElement:null;
    const focusField=focused?.dataset.pfField,focusAction=focused?.dataset.pfAction,focusFill=focused?.dataset.pfFillId,focusObstacle=focused?.dataset.pfObstacle;
    const focusTitle=focused?.id==='pfTitle',selection=focused?.tagName==='INPUT'?[focused.selectionStart,focused.selectionEnd]:null;
    const first=!previous;
    const refusal=refusalPresentation(s);
    pane.innerHTML=`<section class="pf-workspace" data-pf-workspace="${s.boundaryId}" aria-labelledby="pfTitle"><div class="pf-heading"><h2 id="pfTitle" tabindex="-1">完成面與鋪排</h2><button type="button" data-pf-action="close"${['confirming','unknown'].includes(s.phase)?' disabled':''}>返回面設定</button></div>
      <label>面內工作<select data-face-product-mode${s.dirty||['loading','previewing','confirmable','confirming','unknown'].includes(s.phase)?' disabled':''}><option value="finish">完成面與鋪排</option><option value="framing">平釘天花骨架（矩形第一片）</option><option value="framing-fixed">平釘天花骨架（政策 A 固定治具）</option><option value="framing-beam">平釘天花骨架（單一直樑）</option><option value="framing-notch">平釘天花骨架（政策 A L 形第一片）</option><option value="framing-rbutt">平釘天花骨架（沿 RC 對接）</option><option value="framing-openings">平釘天花骨架（普通孔）</option><option value="framing-rc-column">平釘天花骨架（獨立 RC 柱）</option><option value="framing-batch">平釘天花骨架（多面整批）</option></select></label>
      <p class="pf-status" data-pf-status="${s.phase}" role="status" aria-live="polite">${esc(s.reason)}</p>
      ${refusal.messages.map(message=>`<section data-y6-native-message role="alert"><p>${esc(message.text)}</p><details data-y6-native-diagnostic><summary>原始診斷與條文</summary><pre data-y6-native-raw>${esc(message.raw)}</pre></details></section>`).join('')}
      ${s.spaceFace?`<p data-pf-space-source>獨立副本來源：${esc(s.spaceFace.modelName)}／${esc(s.spaceFace.label)}。框架已核對；副本不跟隨空間模型，結構側與物理來源仍需明選。</p>`:''}
      ${s.draft?form(s):''}
      <details class="pf-source-preparation"><summary>來源與本片能力</summary><p>材料與尺寸參數須先在既有工程規格獨立確認。取消本次鋪排不會撤回先前已正式確認的來源。</p><button type="button" data-pf-action="sources"${['confirming','unknown'].includes(s.phase)?' disabled':''}>前往既有工程規格準備來源</button><p>本片：完成面、鋪排、板縫支撐與派生宿主（PF1–3＋PF-H）${s.contract?.supportedActions.includes('create-from-fill-grid')?'，以及既有宿主的跟隨鋪排主格（PF-4A）':''}。${builderSupported(s)?'正式鋪排可進入「建議角材」明選、預覽與確認（PF-6）。':''}${snapshotSupported(s)?'可從正式鋪排明取獨立網格快照（PF-4B），只含原生接受的規則型鋪排，完整局部覆寫尚未提供。':'PF-4B 獨立網格快照尚未提供。'}整體 complete:false。</p><p>服務支援：${esc(s.contract?.supportedActions.join('、')??'尚未取得相容契約')}；範圍完整：${s.contract?String(s.contract.completeForScope):'未知'}。</p></details>
      ${s.draft?results(s):''}
      ${(refusal.diagnostic?.violations?.length||refusal.diagnostic?.errors?.length)?(refusal.messages.length?`<details class="pf-diagnostics"><summary>完整原生診斷（代碼與條文）</summary><pre>${esc(JSON.stringify(refusal.diagnostic,null,2))}</pre></details>`:`<section class="pf-diagnostics" role="alert"><h3>原生診斷</h3><pre>${esc(JSON.stringify(refusal.diagnostic,null,2))}</pre></section>`):''}
      <div class="pf-actions"><button type="button" data-pf-action="preview"${!s.draft||(s.retired&&!s.resumeBookmark)||['loading','previewing','confirming','unknown'].includes(s.phase)?' disabled':''}>${s.resumeBookmark?'重新讀取來源':'預覽'}</button><button type="button" data-pf-action="confirm"${s.phase!=='confirmable'||s.retired?' disabled':''}>確認一次變更</button><button type="button" data-pf-action="cancel"${['confirming','unknown'].includes(s.phase)?' disabled':''}>取消／返回</button></div></section>`;
    const region=pane.querySelector('[data-pf-workspace]');
    s.renderedRegion=region;
    region.querySelector('[data-face-product-mode]').addEventListener('change',event=>{const mode=event.target.value;if(['framing','framing-fixed','framing-beam','framing-notch','framing-rbutt','framing-openings','framing-rc-column','framing-batch'].includes(mode)&&active===s&&close())window.FramingWorkspace?.open(s.boundaryId,s.trigger,mode);});
    region.addEventListener('input',event=>update(s,event));region.addEventListener('change',event=>update(s,event));
    region.addEventListener('click',event=>{const button=event.target.closest('[data-pf-action]');if(button&&!button.disabled){event.preventDefault();act(s,button.dataset.pfAction,button);}});
    region.addEventListener('keydown',event=>{
      if(event.isComposing||event.keyCode===229)return;
      if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}
      // No implicit submit: Enter in an input (including IME completion) cannot confirm.
      if(event.key==='Enter'&&event.target.matches('input,select,textarea'))event.preventDefault();
    });
    // Preserve the logical control across its temporary busy/disabled rendering.
    // The title keeps keyboard ownership inside this inspector while that control
    // cannot take focus; a later response restores the original enabled control.
    let target={field:focusField,action:focusAction,fill:focusFill,obstacle:focusObstacle},focus;
    if(focusTitle&&s.deferredFocus)target=s.deferredFocus;
    else if(focused)s.deferredFocus=null;
    if(target.field)focus=[...region.querySelectorAll('[data-pf-field]')].find(e=>e.dataset.pfField===target.field);
    else if(target.action)focus=region.querySelector(`[data-pf-action="${target.action}"]${target.fill?'[data-pf-fill-id="'+target.fill+'"]':''}`);
    else if(target.obstacle)focus=[...region.querySelectorAll('[data-pf-obstacle]')].find(e=>e.dataset.pfObstacle===target.obstacle);
    else if(first||focusTitle)focus=region.querySelector('#pfTitle');
    if(focus&&(focus.disabled||focus.closest('fieldset[disabled]'))){
      s.deferredFocus=target;
      focus=region.querySelector('#pfTitle'); // PF_UI12_DISABLED_FOCUS_FALLBACK
    }else if(focus)s.deferredFocus=null;
    focus?.focus({preventScroll:true});if(selection&&focus?.setSelectionRange&&selection[0]!==null)try{focus.setSelectionRange(...selection);}catch(_){}
    return true;
  }
  function update(s,event) {
    if(active!==s||!s.draft||['confirming','unknown'].includes(s.phase)||s.retired)return;
    const el=event.target,key=el.dataset.pfField,obstacle=el.dataset.pfObstacle;
    if(!key&&!obstacle)return;
    if(event.type==='input'&&el.tagName==='SELECT')return;
    if(event.type==='change'&&el.tagName==='INPUT'&&el.type!=='checkbox')return;
    if(!s.changed())return;
    if(obstacle){s.draft.obstacles=s.draft.obstacles.filter(v=>v!==obstacle);if(el.checked)s.draft.obstacles.push(obstacle);}
    else if(key==='selectFinish')selectFinish(s,el.value);
    else if(key==='selectFill')selectFill(s,el.value);
    else if(key==='selectHost')selectHost(s,el.value);
    else {const parts=key.split('.');let target=s.draft;for(const p of parts.slice(0,-1))target=target[p];
      target[parts.at(-1)]=el.type==='checkbox'?el.checked:el.value;
      if(parts.at(-1)==='kind'){target.value='';target.original=undefined;}}
    if(key?.startsWith('select')||['fill','host','pattern','createGrid'].includes(key)||key?.endsWith('.kind')){
      display();document.querySelector(`[data-pf-field="${key}"]`)?.focus({preventScroll:true});
    }else{
      const region=el.closest('[data-pf-workspace]');region.querySelector('[data-pf-action="confirm"]').disabled=true;
      region.querySelector('[data-pf-action="preview"]').disabled=false;
      region.querySelector('[data-pf-status]').textContent=s.reason;region.querySelector('[data-pf-status]').dataset.pfStatus=s.phase;
      region.querySelector('.pf-results')?.remove();region.querySelector('.pf-diagnostics')?.remove();
      region.querySelectorAll('[data-y6-native-message]').forEach(node=>node.remove());
      const sourceKey=key?.split('.')[0],output=region.querySelector(`[data-pf-source="${sourceKey}"]`);
      if(output){let value;try{value=sourceValue(s.draft[sourceKey],sourceKey==='h');}catch(_){value={kind:s.draft[sourceKey].kind,input:s.draft[sourceKey].value};}output.textContent='定義來源：'+JSON.stringify(value);}
    }
  }
  function selectedDefinitions(s) {
    return {finish:A.definition(s.snapshot.finishSurfaces.find(r=>r.id===s.selection.finish),'finish'),
      fill:A.definition(s.snapshot.panelFills.find(r=>r.definition.id===s.selection.fill),'fill'),
      host:A.definition(s.snapshot.derivedPlacements.find(r=>r.definition.id===s.selection.host),'host')};
  }
  function navigationOwner() {
    const focus=oc.focus;
    return {sequence:oc.navigationSequence,focus,type:focus?.t,id:focus?.id,placementId:focus?.placementId??null};
  }
  function sameNavigation(pin) {
    return oc.navigationSequence===pin.sequence&&oc.focus===pin.focus&&oc.focus?.t===pin.type&&
      oc.focus?.id===pin.id&&(oc.focus?.placementId??null)===pin.placementId;
  }
  function suspendForSource(s) {
    if(s.retired||!A.isCurrent(s.owner)||!s.draft)return null;
    const pin=s.owner,bookmark={boundaryId:s.boundaryId,placementId:s.sourcePlacementId,draft:clone(s.draft),selection:clone(s.selection),definitions:selectedDefinitions(s),spaceFace:s.spaceFace?clone(s.spaceFace):null,
      navigation:navigationOwner(),view:{snapshot:s.snapshot,sources:s.sources,objects:s.objects,ids:s.ids,contract:s.contract}};
    bookmark.sameSource=()=>{
      const p=ReferenceWorkspace.getProjectState();
      return ReferenceWorkspace.context()===pin.context&&p.contextToken===pin.contextToken&&p.id===pin.projectId&&
        ReferenceWorkspace.history.frame.ids.get(s.boundaryId)===pin.incarnation&&
        connection.phase==='ready'&&connection.session===pin.session;
    };
    if(!close())return null;
    sourceReturn=bookmark;return bookmark;
  }
  async function resumeFromSource(bookmark,outcome={}) {
    if(sourceReturn!==bookmark)return null; // B183_SOURCE_RETURN_OWNER
    if(!bookmark.sameSource())throw new Error('原專案或來源面已變更，請重新從面設定開啟。');
    if(!sameNavigation(bookmark.navigation))return null; // B183_SOURCE_NAVIGATION_OWNER
    const beforeNavigation=oc.navigationSequence,sameFocus=oc.focus?.t==='face'&&oc.focus.id===bookmark.boundaryId&&
      (oc.focus.placementId??null)===bookmark.placementId;
    const pending=sameFocus?null:enterFocus('face',bookmark.boundaryId,
      bookmark.placementId===null?{}:{placementId:bookmark.placementId}),focus=oc.focus,navigation=oc.navigationSequence;
    const ownsReturn=()=>sourceReturn===bookmark&&bookmark.sameSource()&&navigation===beforeNavigation+(sameFocus?0:1)&&
      oc.navigationSequence===navigation&&oc.focus===focus&&focus?.t==='face'&&focus.id===bookmark.boundaryId&&
      (focus.placementId??null)===bookmark.placementId;
    await pending;if(!ownsReturn())return null;
    bookmark.navigation=navigationOwner();
    fiShowTab('prop');if(innerWidth<=900)openPanel('right',document.getElementById('workspaceToggleRight'));
    const opening=open(bookmark.boundaryId,null,bookmark,bookmark.spaceFace?{spaceFace:bookmark.spaceFace}:{}),next=active,opened=await opening;
    if(!ownsReturn()||active!==next){if(active===next)close();return null;}
    if(!opened){
      const failure=next.reason;
      Object.assign(next,bookmark.view,{draft:clone(bookmark.draft),selection:clone(bookmark.selection),resumeBookmark:bookmark,
        snapshotFresh:false,retired:true,phase:'invalid',dirty:true});
      next.reason=`來源重讀失敗：${failure}。保留原輸入供核對，禁止確認；請重新讀取來源。`;
      display();return null;
    }
    const unchanged=A.canonical(selectedDefinitions({snapshot:next.snapshot,selection:bookmark.selection}))===A.canonical(bookmark.definitions);
    if(!unchanged){
      // 決策包第 6 題第 3 項：I8a（公理層.md:1313-1326）只要求重新預覽，推不出「禁止套回」。
      // 回到 main 16f64b652 的返回行為：依目前定義重讀，原完成面仍在就重選，不帶回舊輸入，也不退役表單。
      // 下面的狀態句只陳述這個事實；題號留在註解，不放進使用者可見文字。
      sourceReturn=null;outcome.kept=false;const finish=bookmark.selection.finish;
      if(finish!==null&&finishRecords(next).some(r=>r.id===finish))selectFinish(next,String(finish));
      outcome.sourceApplied=bookmark.afterResume?.(next,false)===true;
      next.reason='原完成面、鋪排或宿主定義已在外部變更；已依目前定義重新讀取，先前輸入未帶回。'+
        (bookmark.afterResume?next.reason:'');
      display();return next;
    }
    next.selection=clone(bookmark.selection);
    next.draft=clone(bookmark.draft); // B183_SOURCE_RETURN_RAW_DRAFT
    if(next.selection.finish===null)next.draft.finishId=next.ids.finishSurface;
    if(next.selection.fill===null)next.draft.fillId=next.ids.panelFill;
    if(next.selection.host===null)next.draft.hostId=next.ids.placement;
    next.changed();sourceReturn=null;outcome.kept=true;
    next.reason='已保留輸入並重讀來源；請重新預覽，舊候選不可確認。';
    outcome.sourceApplied=bookmark.afterResume?.(next,true)===true; // B183_SOURCE_RETRY_CONTINUATION
    display();return next;
  }
  async function startSource(bookmark,start,opened=()=>false) {
    const navigation=oc.navigationSequence,focus=oc.focus;let failure='';
    try{
      const started=await start();
      // Parameter create reports success only after its own navigation checks.
      // A material modal keeps the original navigation owner even while loading.
      if(started&&sourceReturn===bookmark)bookmark.navigation=navigationOwner();
      if(started||opened())return;
    }catch(error){if(opened())return;failure=error.message;}
    if(sourceReturn!==bookmark||!bookmark.sameSource()||oc.navigationSequence!==navigation||oc.focus!==focus)return;
    const outcome={},next=await resumeFromSource(bookmark,outcome);if(!next)return;
    // 本次來源已確認並帶入表單時，來源其實已開啟；保留 resumeFromSource 的狀態句，不加「來源未開啟」。
    if(outcome.sourceApplied)return;
    // 只有真的保留了原輸入才說「已保留原輸入」；外部變更時舊輸入已丟，沿用 resumeFromSource 的狀態句。
    const failed=`來源未開啟${failure?'：'+failure:''}。`;
    next.reason=outcome.kept?failed+'已保留原輸入；請重新開啟來源或繼續編輯。':failed+next.reason;display();
  }
  async function act(s,action,button) {
    if(active!==s)return;
    try {
      if(action==='close'||action==='cancel'){close();return;}
      if(action==='sources'){
        const bookmark=suspendForSource(s);
        // 決策包第 6 題第 6 項：退役或未讀到的表單沒有可保存的輸入，照 main 16f64b652 關表單並開工程規格。
        if(!bookmark){if(active===s&&close())await window.EngineeringWorkspace.open();return;}
        await startSource(bookmark,()=>window.EngineeringWorkspace.open({section:'materials',returnLabel:'返回原面鋪排',
          onReturn:()=>resumeFromSource(bookmark)}),()=>window.EngineeringWorkspace.isOpen);return; // B183_MATERIAL_RETURN
      }
      if(action==='suggest-timbers'){
        if(!builderAvailable(s))throw Error('目前服務未提供角材建議，或完成面／鋪排仍有待確認的編輯。');
        const fillId=Number(button?.dataset.pfFillId),fill=s.snapshot.panelFills.find(row=>row.definition.id===fillId);
        if(!Number.isInteger(fillId)||!fill||!finishRecords(s).some(row=>row.id===fill.definition.finishSurfaceId))throw Error('請從本面已正式確認的鋪排進入角材建議。');
        window.PanelFillBuilderWorkspace.open(s,fillId,button);return;
      }
      if(action==='grid-snapshot'){
        if(!snapshotAvailable(s))throw Error('目前服務未提供獨立快照，或完成面／鋪排仍有待確認的編輯。');
        const fillId=Number(button?.dataset.pfFillId),fill=s.snapshot.panelFills.find(row=>row.definition.id===fillId);
        if(!Number.isInteger(fillId)||!fill||!finishRecords(s).some(row=>row.id===fill.definition.finishSurfaceId))throw Error('請從本面已正式確認的鋪排明取快照。');
        window.PanelFillSnapshotWorkspace.open(s,fillId,button);return;
      }
      if(action==='propose-threshold'){
        if(s.retired||!A.isCurrent(s.owner)||s.selection.fill!==null)return;
        const bookmark=suspendForSource(s);if(!bookmark)return;
        let confirmed=null,confirmedOwner=null;
        bookmark.afterResume=(next,kept)=>{
          const card=next.sources.parameters.find(c=>c.id===confirmed?.id),field=card?.fields.find(f=>f.id===1);
          const valid=confirmedOwner&&A.isCurrent(confirmedOwner)&&A.canonical(card)===A.canonical(confirmed)&&field?.type==='dimension'&&BigInt(field.value?.num??'0')>0n&&BigInt(field.value?.den??'0')>0n;
          if(valid){next.draft.fill=true;next.draft.threshold=card.id+':'+field.id;
            next.reason=`已建立來源：${card.name}／${field.name}（${card.id}:${field.id}）。來源獨立保存，可復原；本次鋪排尚未提交。`;return true;}
          next.reason=kept?'已保留輸入並重讀原面；未帶入未確認或已變更的來源。請明選有效尺寸欄位並重新預覽。':'未帶入未確認或已變更的來源。請明選有效尺寸欄位。'; // kept=false 只接在外部變更的「已依目前定義重新讀取」之後
        };
        await startSource(bookmark,()=>window.ParameterUI.create({proposal:'panel-fill-threshold',isCurrent:()=>sourceReturn===bookmark&&bookmark.sameSource(),
          onConfirmed:card=>{confirmed=clone(card);confirmedOwner=A.owner(s.boundaryId);},
          onConfirmedSelection:(id,previousSequence)=>{
            const pin=bookmark.navigation;
            if(sourceReturn===bookmark&&confirmed?.id===id&&previousSequence===pin.sequence&&
                oc.sel?.kind==='parameter'&&oc.sel.id===id&&sameNavigation({...pin,sequence:previousSequence+1})){
              bookmark.navigation=navigationOwner();
            }
          },
          onReturn:()=>resumeFromSource(bookmark)}));return;
      }
      if(action==='restore-edit'){s.changed();s.draft.remove=null;display();return;}
      if(action.startsWith('delete-')){
        const kind=action.slice(7),map={finish:['finish-surface',s.selection.finish],fill:['panel-fill',s.selection.fill],host:['derived-placement',s.selection.host]};
        if(map[kind]?.[1]!=null){s.changed();s.draft.remove=map[kind];display();}return;
      }
      if(action==='preview'&&s.resumeBookmark){await resumeFromSource(s.resumeBookmark);return;}
      if(action==='preview')await s.preview(operations(s));
      if(action==='confirm'){
        await s.confirm();if(active!==s||s.retired||s.phase!=='committed')return;
        const selection=s.selection,finish=selection.finish??s.draft.finishId,fill=selection.fill??s.draft.fillId,host=selection.host??s.draft.hostId;
        selectFinish(s,String(finish));if(fillRecords(s,s.draft.finishId).some(f=>f.definition.id===fill))selectFill(s,String(fill));
        if(hostRecords(s,s.draft.fillId).some(h=>h.definition.id===host))selectHost(s,String(host));display();ReferenceWorkspace.present?.();ReferenceWorkspace.sync?.();
      }
    }catch(error){if(active===s){s.reason=error.message;display();}}
  }
  async function open(boundaryId,trigger,continuation=null,options={}) {
    if(options.isCurrent&&!options.isCurrent())return false;
    if(continuation){if(sourceReturn!==continuation)return false;}else sourceReturn=null;
    if(active&&!close(continuation))return false;
    const s=new A.Session(Number(boundaryId),()=>{if(active===s)display();});active=s;s.trigger=trigger;
    const placement=typeof oc!=='undefined'&&oc.focus?.t==='face'&&oc.focus.id===s.boundaryId?oc.focus.placementId:null;
    s.sourcePlacementId=Number.isSafeInteger(placement)&&placement>=0?placement:null;
    const owns=()=>active===s&&!s.retired&&(!options.isCurrent||options.isCurrent());
    const rejectLate=()=>{if(active===s)retireContext();return false;};
    display();
    try{await s.read();if(!owns())return rejectLate();
      if(options.spaceFace){
        const all=await apiRequest('surfaces');s.assertCurrent();if(!owns())return rejectLate();
        const placements=all.ok===true&&Array.isArray(all.surfaces)?all.surfaces.filter(item=>item.id===Number(boundaryId)&&item.boundary===Number(boundaryId)):[];
        const expected=options.spaceFace.frame,axes={'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]},placement=placements[0];
        if(placements.length!==1||JSON.stringify([placement.origin,placement.u,placement.v])!==JSON.stringify([expected.origin,axes[expected.U],axes[expected.V]]))throw new Error('已複製面的原生框架已改變，請重新核對此面；沒有套用舊空間框架。');
        s.spaceFace=clone(options.spaceFace); // PF5_SPACE_FORM_EXACT_NATIVE_FRAME
      }
      selectFinish(s,String(finishRecords(s)[0]?.id??'new'));display();return true;}
    catch(error){if(!owns())return rejectLate();if(active===s){s.phase='invalid';s.reason=error.message;display();}return false;}
  }
  function close(continuation=null) {
    if(window.PanelFillSnapshotWorkspace?.close()===false)return false;
    if(window.PanelFillBuilderWorkspace?.close()===false)return false;
    const s=active;if(!s)return true;if(!s.close()){s.reason='原確認回執尚未取得，禁止放棄或重送。';display();return false;}
    if(sourceReturn!==continuation)sourceReturn=null;
    active=null;if(typeof renderFaceInspector==='function')renderFaceInspector();
    const entry=document.querySelector(`[data-face-settings="${s.boundaryId}"]`);
    (entry||(s.trigger?.isConnected?s.trigger:null))?.focus({preventScroll:true});ReferenceWorkspace.present?.();return true;
  }
  async function resumeBuilder(boundaryId,fillId,trigger) {
    if(!await open(boundaryId,trigger))return false;
    const s=active,fill=s?.snapshot.panelFills.find(r=>r.definition.id===fillId);
    if(!s||s.boundaryId!==Number(boundaryId)||!fill)return false;
    const finish=finishRecords(s).find(r=>r.id===fill.definition.finishSurfaceId);if(!finish)return false;
    selectFinish(s,String(finish.id));selectFill(s,String(fillId));display();
    const actions=document.querySelector(`[data-pf-fill-actions="${fillId}"]`);if(actions)actions.open=true;return true;
  }
  function invalidate(reason) {if(active)active.invalidate(reason);}
  function retireContext() {
    sourceReturn=null;
    const s=active;if(!s)return;active=null;
    if(['confirming','unknown'].includes(s.phase))retiredSessions.add(s);
    s.invalidate('專案或面已退出；舊視圖已退役，原確認仍只接收既有回執。');
  }
  window.addEventListener('geometry-definition-changed',event=>{
    if(active?.confirmationCommand===event.detail?.command)return;
    if(active)invalidate('定義來源已變更；舊候選已失效，請重新開啟。');
  });
  window.addEventListener('space-models-changed',()=>{if(active&&!['confirming','unknown'].includes(active.phase)&&!A.isCurrent(active.owner))invalidate('專案或歷史身分已變更，請重新開啟。');});
  return {open,render,close,resumeBuilder,projectionDetails,invalidate,retireContext,activeFor:bid=>!!active&&active.boundaryId===Number(bid),
    async reconcileReceipt(result,command){
      const candidates=[...(active?[active]:[]),...retiredSessions];
      for(const session of candidates)if(await session.reconcileReceipt(result,command)){retiredSessions.delete(session);ReferenceWorkspace.present?.();return true;}
      return false;
    },
    get pending(){return !!active && (active.dirty||['previewing','confirmable','confirming','unknown'].includes(active.phase));},
    mayLeave:()=>close(),get isOpen(){return !!active;},_test:{sourceDraft,sourceValue,operations,scalar,impact}};
})();
