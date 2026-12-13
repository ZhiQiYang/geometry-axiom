/* Face properties R03. Displays native candidates; never computes layout geometry. */
window.FramingWorkspace=(()=>{
  'use strict';
  const F=window.GeometryFramingRecipes,S=window.GeometryFramingSession,Session=S.Session;
  const clone=v=>JSON.parse(JSON.stringify(v)),esc=v=>ReferenceWorkspace.escape(String(v??''));
  const memberName=(kind,role,priority,template)=>S.profile(template).generator==='column'&&kind==='column:perpendicular'?'柱邊料（垂直主支）':S.profile(template).generator==='column'&&kind==='column:parallel'?'柱邊料（平行主支）':S.profile(template).generator==='notch'&&role==='custom'&&priority===3?'凹角沿牆料':S.profile(template).generator==='notch'&&role==='custom'&&priority===4?'承接沿牆料的副支':({'boundary':'邊界材','rc_parallel':'平行邊界材','main':'主支','secondary:mark':'記號副支','secondary:seam':'板縫副支','opening:header':'孔橫框','opening:trimmer':'孔側框','opening:residual':'孔側副支殘段'}[kind]||kind);
  function refusal(s){
    const reason=s.reason,at=typeof reason==='string'?reason.indexOf('：'):-1;
    if(at<0)return null;
    const code=reason.slice(0,at),raw=reason.slice(at+1),explanation=window.NativeWorkflowRefusals?.explain(raw,
      {flow:'framing',boundaryId:s.boundaryId,on:s.selectedSource?.on,template:s.template});
    const codes={SOURCE_STALE:'STALE',PANEL_VERSION:'SCHEMA',THRESHOLD_REF:'SCHEMA',
      SCOPE_SHAPE:'UNSUPPORTED_SCOPE',FRAME_UP:'UNSUPPORTED_SCOPE',EXISTING_GRID:'UNSUPPORTED_SCOPE'};
    return explanation&&codes[explanation.id]===code?{...explanation,code}:null;
  }
  let active=null;const retired=new Set(),reportedRefusals=new WeakSet();
  const emptySources=session=>({on:'',panel:'',threshold:'',obstacles:'',materials:false,rc:{},...(session&&S.profile(session.template).generator==='openings'?{openings:(session.readResult?.source.openings||[]).map(o=>({key:o.key,kind:'',classificationSource:''}))}:{})});
  /* L511-2 W7_EXPLICIT_TEMPLATE_DISPATCH: mode ↔ (id, version) is listed; no default mode, version or name. */
  const MODES=Object.freeze([['framing','flat-ceiling/1','平釘天花骨架（矩形第一片）','平釘天花'],['framing-fixed','flat-ceiling/2','平釘天花骨架（政策 A 固定治具）','平釘天花（固定治具）'],['framing-beam','flat-ceiling/7','平釘天花骨架（單一直樑）','平釘天花（單一直樑）'],['framing-notch','flat-ceiling/3','平釘天花骨架（政策 A L 形第一片）','平釘天花（L 形第一片）'],['framing-rbutt','flat-ceiling-rbutt/1','平釘天花骨架（沿 RC 對接）','平釘天花（沿 RC 對接）'],['framing-openings','flat-ceiling/4','平釘天花骨架（普通孔）','平釘天花（普通孔）'],['framing-rc-column','flat-ceiling-rc-column/1','RC 柱（第一片）','平釘天花（RC 柱）']]);
  const modeRow=template=>{const key=S.templateKey(template),row=MODES.find(m=>m[1]===key);if(!row)throw Object.assign(Error('FT_TEMPLATE_DISPATCH：此模板 id／版本組合沒有對應的面內工作；不改用其他版本。'),{code:'FT_TEMPLATE_DISPATCH'});return row;};
  const modeFor=template=>modeRow(template)[0];
  const templateForMode=mode=>{const row=MODES.find(m=>m[0]===mode);return row&&F.TEMPLATES.find(t=>S.templateKey(t)===row[1])||null;};
  const framingModes=[...MODES.map(([mode,,label])=>[mode,label]),['framing-batch','平釘天花骨架（多面整批）']];
  const stableOwner=bid=>({context:ReferenceWorkspace.context(),incarnation:ReferenceWorkspace.history.frame.ids.get(bid),session:connection.session,bid});
  const owns=o=>o.context===ReferenceWorkspace.context()&&o.incarnation===ReferenceWorkspace.history.frame.ids.get(o.bid)&&o.session===connection.session&&connection.phase==='ready';
  async function post(path,body,originSession=connection.session,owner=null,beforeSend=null){
    const session=originSession,input=JSON.stringify(body);
    if(path==='/framing-template/preview'){
      await ReferenceWorkspace.prepareExternalPreview({kind:'framing-template',owner});
      ReferenceWorkspace.assertTimberPreview(owner); // H4_R03_POST_EXACT_OWNER
      if(!session||session!==connection.session||connection.phase!=='ready'||input!==JSON.stringify(body))
        throw Error('等候期間骨架輸入或服務工作階段已變更，未送出原預覽。');
      beforeSend?.();
    }
    const previewCommand=({'/framing-template/preview':'framing-template-preview','/framing-template/batch-preview':'framing-template-batch-preview'})[path],requestId=previewCommand?crypto.randomUUID():null;
    try{
      const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Geometry-Version':pageRuntimeVersion,...(requestId?{'X-Geometry-Request-Id':requestId,'X-Geometry-Session':session}:{})},body:JSON.stringify(body),signal:AbortSignal.timeout(30000)});
      checkApiSession(response);
      if(!session||session!==connection.session||response.headers.get('X-Geometry-Session')!==session)throw Error('骨架服務的工作階段已改變，請重新連線核對。');
      const result=await response.json();if(!response.ok||typeof result?.ok!=='boolean')throw Error('骨架服務回應不完整。');
      if(requestId&&result.ok&&!S.previewCleanupComplete(result))throw Error('骨架預覽回應缺少有效的清理身分。'); // H4_R03_VALIDATE_BEFORE_ACK
      if(requestId)acknowledgedApiResults.add(requestId);return result;
    }catch(error){
      if(requestId){const command=previewCommand+' '+requestId;pendingApiResults.set(requestId,command);
        try{
          if(session!==connection.session)throw error;const result=await readApiReceipt(requestId);
          if(result.ok&&!S.previewCleanupComplete(result))throw Error('骨架預覽回執缺少有效的清理身分。'); // H4_R03_VALIDATE_RECOVERED_PREVIEW
          pendingApiResults.delete(requestId);acknowledgedApiResults.add(requestId);return result;
        }
        catch(_){connectionFailed('骨架預覽結果未明，重新連線將只核對原回執。');throw Object.assign(error,{transport:true,command});}
      }throw error;
    }
  }
  const transport={post,command:async cmd=>{
    const result=await apiRequest(cmd);
    // apiRequest records every uncertain sent mutation before returning transport:true.
    // Its early connection gate has no receipt, so it remains cancellable instead.
    if(result?.transport&&![...pendingApiResults.values()].includes(cmd))return {...result,sent:false}; // Z3_R03_TRACKED_RECEIPT
    return result;
  }};
  const panelList=v=>(v.session.readResult?.sources.panels||[]).map(p=>p.value||p);
  const existingKey=p=>`existing:${p.fillId}:${p.hostId}:${p.gridId}:${p.on}`;
  const existingChoice=v=>(v.session.readResult?.source.existing||[]).find(p=>existingKey(p)===v.sources.on);
  const sourceChoices=v=>[...(v.session.readResult?.source.placements||[]).map(p=>[p.id,`建立新鋪排 · 放置面 ${p.id} · 原點 ${p.frame.origin.join(', ')} · u ${p.frame.u}／v ${p.frame.v}`]),...(v.session.readResult?.source.existing||[]).map(p=>[existingKey(p),`沿用鋪排 ${p.fillId} · 宿主 ${p.hostId} · 來源主格 ${p.gridId} · 框架 ${p.on}`])];
  const thresholds=v=>(v.session.readResult?.sources.parameters||[]).flatMap(p=>(p.fields||[]).filter(f=>f.type==='dimension').map(f=>({key:p.id+':'+f.id,label:`${p.name}／${f.name} · ${f.value?.num}/${f.value?.den} mm`,parameterId:p.id,fieldId:f.id})));
  const option=(value,label,current)=>`<option value="${esc(value)}"${String(value)===String(current)?' selected':''}>${esc(label)}</option>`;
  function sourceSelect(name,label,items,value,disabled=false){return `<label>${esc(label)}<select data-ft-field="${name}"${disabled?' disabled':''}>${option('','請明選',value)}${items.map(([id,text])=>option(id,text,value)).join('')}</select></label>`;}
  function display(){if(!active)return;const pane=document.querySelector('#faceInspectorContent [data-fi-pane="prop"]');if(pane)render(pane,active.session.boundaryId,true);}
  function draft(template){return F.create(crypto.randomUUID(),modeRow(template)[3],{...F.DEFAULTS},{corner:'min-min',lengthAlong:'v'},template);}
  function openingFields(v){
    if(S.profile(v.session.template).generator!=='openings')return '';
    return (v.session.readResult?.source.openings||[]).map(o=>{
      const value=v.sources.openings?.find(x=>x.key===o.key)||{kind:'',classificationSource:''};
      return `<fieldset data-ft-opening="${esc(o.key)}"><legend>本次孔 ${esc(o.key)} · ${o.rect.join(', ')} mm</legend>${sourceSelect('opening.'+o.key+'.kind','用途',[['light_recessed','輕型崁燈：板內避骨、不加框'],['large_opening','較大開口：四周角材收邊'],['loaded_equipment','重量設備：需獨立吊筋（本片不能確認）']],value.kind)}<label>用途適用依據<input data-ft-field="opening.${esc(o.key)}.classificationSource" maxlength="512" value="${esc(value.classificationSource)}" placeholder="請填明選設備或開口的適用依據"></label></fieldset>`;
    }).join('');
  }
  function isSaved(v){return !!v.session.currentRecipe&&!v.dirty&&JSON.stringify(v.recipe)===JSON.stringify(v.session.currentRecipe);}
  function results(v){
    const p=v.session.candidate;if(!p?.members)return '';
    const outer=v.session.readResult?.source.outer||[],xs=outer.map(q=>q[0]),ys=outer.map(q=>q[1]),minX=Math.min(...xs),minY=Math.min(...ys),width=Math.max(...xs)-minX,height=Math.max(...ys)-minY;
    const b=p.beam,beamSummary=b?`<p data-ft-beam-result><strong>${esc(b.ref)} · ${b.mode==='split'?'樑將本完成面分成兩跨':'本完成面的板層與木層均不侵入樑'}</strong>；原生判定：板層${b.panelIntersects?'相交':'不相交'}、木層${b.timberIntersects?'相交':'不相交'}。${b.mode==='split'?'每跨保留原板縫與治具來源，先貼 RC 邊材，再承接跨內主支。':'原骨架逐支保留。'}</p>`:'';
    const rbuttSummary=Array.isArray(p.rbuttShifts)?`<section aria-label="沿 RC 對接位移"><h4>沿 RC 對接 · 原板縫保持不動</h4>${p.rbuttShifts.length?`<div class="pf-table-scroll"><table><thead><tr><th>方向</th><th>原板縫編號</th><th>原板縫中心（mm）</th><th>主支位移（mm）</th></tr></thead><tbody>${p.rbuttShifts.map((row,i)=>`<tr data-ft-rbutt-shift="${i}"><td>${esc(row.axis)}</td><td>${row.k}</td><td>${row.seamCenter}</td><td>${row.shift>0?'+':''}${row.shift}</td></tr>`).join('')}</tbody></table></div>`:'<p>本次沒有需要靠向 RC 邊材的主支，保留原位置。</p>'}</section>`:'';
    /* N3 / W-C7: the executed search range is one row of the candidate table, not a standing note. */
    const search=p.search?.kind==='none'&&Array.isArray(p.search.layouts)?`<tfoot><tr data-ft-search="none"><td colspan="4">已執行搜索範圍：不搜索，只評估本次明選的 ${p.search.layouts.map(l=>`起鋪角 ${esc(l.corner)}、板長沿 ${esc(l.lengthAlong)}`).join('；')}</td></tr></tfoot>`:'';
    const beamRect=b?.projectedRect,beamOverlay=beamRect?`<rect data-ft-beam="${esc(b.ref)}" data-ft-beam-mode="${b.mode}" x="${beamRect[0]}" y="${beamRect[1]}" width="${beamRect[2]-beamRect[0]}" height="${beamRect[3]-beamRect[1]}"><title>${esc(b.ref)} · ${b.mode==='split'?'樑切邊':'樑投影，未裁切此完成面'}</title></rect>`:'';
    return `<section class="ft-results" aria-label="整組骨架候選"><h3>候選 ${p.members.length} 支 · 確認前未寫入</h3><p>圖與表逐項來自本次原生候選，尺寸單位為 mm。</p>${beamSummary}${rbuttSummary}<svg role="img" aria-label="邊界材、主支與副支候選" viewBox="${minX} ${minY} ${width} ${height}"><polygon points="${outer.map(q=>q.join(',')).join(' ')}"/>${beamOverlay}${p.members.map((m,i)=>`<rect data-ft-member="${i}" data-ft-kind="${esc(m.kind)}" x="${m.rect[0]}" y="${m.rect[1]}" width="${m.rect[2]-m.rect[0]}" height="${m.rect[3]-m.rect[1]}"><title>${esc(memberName(m.kind,m.role,m.priority,v.session.template))} · ${m.length} mm</title></rect>`).join('')}</svg><div class="pf-table-scroll"><table><thead><tr><th>角色</th><th>位置矩形</th><th data-ft-length>長度</th><th>寬×厚</th></tr></thead><tbody>${p.members.map((m,i)=>`<tr data-ft-member-row="${i}"><td>${esc(memberName(m.kind,m.role,m.priority,v.session.template))}</td><td>${m.rect.join(', ')}</td><td data-ft-length>${m.length}</td><td>${m.A} × ${m.B}</td></tr>`).join('')}</tbody>${search}</table></div></section>`;
  }
  function render(pane,bid,force=false){
    const v=active;if(!v||v.session.boundaryId!==Number(bid))return false;
    if(pane.id==='faceInspectorContent')pane=pane.querySelector('[data-fi-pane="prop"]')||pane;
    const previous=pane.querySelector('[data-ft-workspace]');if(!force&&previous===v.region)return true;
    const focused=previous?.contains(document.activeElement)?document.activeElement:null,focusKey=focused?.dataset.ftField||focused?.dataset.ftAction,focusAction=!!focused?.dataset.ftAction,selection=focused?.tagName==='INPUT'?[focused.selectionStart,focused.selectionEnd]:null;
    const s=v.session,mode=modeFor(s.template),beamMode=S.profile(s.template).beam,r=v.recipe,readonly=!F.availability(r).canGenerate,busy=s.pending,locked=busy||readonly||s.retired,available=!!s.readResult&&!s.retired&&!['stale','unknown'].includes(s.phase);
    const explanation=readonly?null:refusal(s);
    const numeric=[['panelWidth','板寬 width'],['panelLength','板長 length'],['gap','板縫'],['timberWidth','角材寬 A'],['timberDepth','角材厚 B'],['maxSecondarySpacing',mode==='framing'?'副支最大間距 M':'固定治具步距 M']];
    pane.innerHTML=`<section class="pf-workspace ft-workspace" data-ft-workspace="${bid}" aria-labelledby="ftTitle"><div class="pf-heading"><h2 id="ftTitle" tabindex="-1">平釘天花骨架</h2><button type="button" data-ft-action="close"${['previewing','confirming','cancelling','unknown'].includes(s.phase)?' disabled':''}>返回面設定</button></div>
      <label>面內工作<select data-face-product-mode${busy||v.dirty?' disabled':''}><option value="finish">完成面與鋪排</option>${framingModes.map(([value,label])=>option(value,label,mode)).join('')}</select></label>
      ${mode==='framing-rc-column'?'<section class="ft-scope" aria-label="獨立 RC 柱範圍"><strong>獨立 RC 柱：無孔矩形，柱不碰牆、不互碰；角材寬 27 mm。</strong><p>每根柱四邊各貼一支完整角材；主支整支連續，碰到柱或柱邊料就整組拒絕，並列出哪根主支、哪根柱，請改起鋪角或板長方向。柱太靠牆或兩柱太近也拒絕，不共用、不截短、不挪料。</p></section>':mode==='framing-openings'?'<section class="ft-scope" aria-label="普通孔範圍"><strong>固定治具矩形：零或一個矩形真孔，無柱樑。</strong><p>輕型崁燈只接受單板內避骨切口；較大開口依既有主支加四周角材。孔不當成 RC，不移主支、孔或板縫。重量設備的獨立吊筋尚無驗證能力，本片明確拒絕確認。</p><p>先在面輪廓建立真孔，再於下方明選用途與適用依據；依據文字不代表設備荷載、固定或施工合格。需退縫或貼邊移主支的排法仍拒絕。</p></section>':mode==='framing-rbutt'?/* R03R_SCOPE_NOTICE */'<section class="ft-scope" aria-label="沿 RC 對接第一片範圍"><strong>沿 RC 對接：無孔矩形、無柱樑，邊界明設 RC。</strong><p>沿用政策 A 的固定治具與原板縫；只有原生逐側承接通過時，主支才靠向平行 RC 邊材，副支端點一起重建。兩側都可貼時選距離較近的一側；同距採座標負向，已接觸者保持原位。</p><p>本片不退縫、不處理相鄰主支互貼、L 形、孔柱樑或多面組合；不自動換角或換方向。原板縫保持不動，整組原生合法性與逐側承接通過後才可確認。</p></section>':mode==='framing-notch'?/* R03B_V3_SCOPE_NOTICE */'<section class="ft-scope" aria-label="L 形第一片範圍"><strong>政策 A L 形第一片：單一凹角或矩形、無孔、無柱樑，邊界明設 RC。</strong><p>全室沿用一組原點、板縫與固定治具；主支以 RC 相連區段為單位；凹角邊界材按規則延長，沿牆料與承接它的副支保持明確角色，不重新起算。</p><p>只接受置中板縫即可承接的排法。需退縫、靠 RC 對接、移動副支、補支或併支時明確拒絕；本片不涵蓋任意 L 形、U 形或多面。配方不自動換版；整組原生驗證通過後才可確認。</p></section>':mode==='framing-beam'?'<section class="ft-scope" aria-label="單一直樑範圍"><strong>單一直 RC 樑：與牆平行、貫穿無孔矩形。</strong><p>依明選的完成面高度，原生分別檢查板層與木層；樑切分的各跨先有沿 RC 貼料，主支跨內通長。保留原起鋪與固定治具，不自動降高、挪縫或建立樑底／側封；孔柱組合、交叉樑與僅一層相交明確拒絕。</p></section>':mode==='framing-fixed'?'<section class="ft-scope" aria-label="第二片範圍"><strong>政策 A 固定治具：矩形、無孔、無柱樑，邊界明設 RC。</strong><p>副支沿用同一治具的固定 M 步距；不足一格仍沿用治具，末兩步重疊時依既定規則合併或分段。主支整支連續，裁切只在對牆。</p><p>需退縫或貼邊移主支的排法仍明確拒絕；不自動換角、換方向或改舊配方版本。確認前仍須整組通過原生合法性與逐側承接。</p></section>':'<section class="ft-scope" aria-label="第一片範圍"><strong>矩形第一片：無孔、無柱，邊界明設 RC。</strong><p>從起鋪牆整片開始，裁切只在對牆；主支整支連續。副支每條板端縫重新起算，採上界公式。與既有模板規則不相容的尺寸或排法會明確拒絕，不能確認。</p><p>例如既有 3700 mm 案例需要退縫，本片回報規則衝突。現在不搜尋其他角或方向；請自行明選後重新預覽。</p></section>'}
      <p class="pf-status" data-ft-status="${s.phase}" role="status" aria-live="polite">${esc(readonly?F.availability(r).reason:explanation?.text??s.reason)}</p>
      ${!readonly&&s.phase==='rejected'&&s.failure?.detail?`<details data-ft-rc-diagnostic><summary>柱衝突明細 · ${esc(s.failure.code)} · ${esc(s.failure.detail)}</summary><pre>${esc(JSON.stringify(s.failure.diagnostic,null,1))}</pre></details>`:''}
      ${explanation?`<details data-y6-native-diagnostic><summary>原始診斷 · ${esc(explanation.code)}</summary><pre data-y6-native-raw>${esc(explanation.raw)}</pre></details>`:''}
      <fieldset${busy?' disabled':''}><legend>1 · 保存配方意圖（獨立一筆歷史）</legend>${sourceSelect('recipe','專案配方',s.recipes.map(r=>[r.id,r.name+' · '+r.template.id+'/'+r.template.version]),s.currentRecipe?.id||'')}<div class="ft-recipe-actions"><button type="button" data-ft-action="new">新增配方</button><button type="button" data-ft-action="copy"${readonly?' disabled':''}>複製為新配方</button><button type="button" data-ft-action="delete"${!s.currentRecipe?' disabled':''}>刪除所選配方</button></div>
      <fieldset${readonly?' disabled':''}><legend>配方預設</legend><label>配方名稱<input data-ft-field="name" maxlength="160" value="${esc(r.name)}"></label><div class="pf-fields">${numeric.map(([key,label])=>`<label>${label}（mm）<input data-ft-field="defaults.${key}" type="number" step="1" min="${key==='gap'?0:1}" value="${esc(r.defaults[key])}"></label>`).join('')}
      <label>起鋪角<select data-ft-field="corner">${[['min-min','預覽圖左上'],['max-min','預覽圖右上'],['min-max','預覽圖左下'],['max-max','預覽圖右下']].map(([key,label])=>option(key,label,r.preference.corner)).join('')}</select></label><label>板長欄位沿<select data-ft-field="lengthAlong">${[['u','面 u 軸'],['v','面 v 軸']].map(([key,label])=>option(key,label,r.preference.lengthAlong)).join('')}</select></label></div><button type="button" data-ft-action="save">保存配方</button></fieldset><p class="ft-source-note">固定模板 ${esc(r.template.id)}/${r.template.version}；保存配方不生成骨架。保存重開不升版，也不重新搜尋。</p></fieldset>
      <fieldset${locked||!available?' disabled':''}><legend>2 · 本次明選來源（不存入配方）</legend>${sourceSelect('on','放置框架／已確認鋪排',sourceChoices(v),v.sources.on)}${sourceSelect('panel','已發布板材固定版本',panelList(v).map(p=>[JSON.stringify([p.id,p.version]),`${p.name} · v${p.version} · ${p.width} × ${p.length} × ${p.thickness} mm`]),v.sources.panel,!!existingChoice(v))}${sourceSelect('threshold','承接門檻 X 的參數欄位',thresholds(v).map(p=>[p.key,p.label]),v.sources.threshold,!!existingChoice(v))}${beamMode?sourceSelect('obstacles','本次正式 RC 樑（世界標高，mm）',[['none','本次無障礙'],...(s.readResult?.sources.beams||[]).map(b=>[b.ref,`${b.ref} · ${b.axis} 向 · 底 ${b.world.min[2]}／頂 ${b.world.max[2]} · ${b.world.min.slice(0,2).join(', ')} 至 ${b.world.max.slice(0,2).join(', ')}`])],v.sources.obstacles):''}${s.isRcColumn()?(s.readResult?.sources.columns||[]).map(c=>sourceSelect('rc.c'+c.id,`正式柱 c${c.id}（世界 ${c.rect[0]}, ${c.rect[1]} 至 ${c.rect[2]}, ${c.rect[3]}；底 ${c.bottom_z}／頂 ${c.top_z}）的人工補資料（不選＝不納入）`,[...s.rcRecords().map(r=>[r.id,`${r.name||r.id} · ${r.id} · 核對版 ${r.revision}`])],v.sources.rc?.['c'+c.id]||'')).join(''):''}<label class="pf-toggle"><input data-ft-field="materials" type="checkbox"${v.sources.materials?' checked':''}>本次${mode==='framing-openings'?'外環':'邊界'}採 RC，角材寬 A／厚 B 採配方明設整數。板寬／板長須與選定材料版本相符。</label>${openingFields(v)}</fieldset>
      <div class="ft-recipe-actions"><button type="button" data-ft-action="materials"${busy?' disabled':''}>準備板材來源／返回骨架</button><button type="button" data-ft-action="threshold"${busy?' disabled':''}>獨立建立 8 mm 門檻 X</button><button type="button" data-ft-action="reload"${busy?' disabled':''}>重新讀取來源</button></div><p class="ft-source-note">${mode==='framing-openings'?'配方只保存版本、尺寸與排向；孔隨面輪廓保存，用途與依據僅用於本次生成，重讀後須再明選。':existingChoice(v)?'沿用明選的鋪排、宿主與來源主格，保留原材料和門檻。配方須與既有直排、起點、板縫、框架及高度一致；宿主已有角材或輔助線時拒絕。取消本次生成保留原鏈；重讀後須重新明選。':'來源須各自預覽並確認；取消本次骨架不撤回先前已保存的配方或來源。返回後仍須明選，不會沿用已失效的綁定。'}</p>
      ${results(v)}<div class="pf-actions"><button type="button" data-ft-action="preview"${locked||!available||!isSaved(v)?' disabled':''}>預覽整組骨架</button><button type="button" data-ft-action="confirm"${s.phase!=='confirmable'||s.retired?' disabled':''}>確認骨架（一筆歷史）</button><button type="button" data-ft-action="cancel"${['previewing','confirming','cancelling','unknown'].includes(s.phase)?' disabled':''}>取消本次生成</button></div></section>`;
    const region=pane.querySelector('[data-ft-workspace]');v.region=region;
    region.addEventListener('input',event=>change(v,event));region.addEventListener('change',event=>change(v,event));
    region.addEventListener('click',event=>{const button=event.target.closest('[data-ft-action]');if(button&&!button.disabled){event.preventDefault();act(v,button.dataset.ftAction);}});
    region.addEventListener('keydown',event=>{if(event.isComposing||event.keyCode===229)return;if(event.key==='Escape'){event.preventDefault();event.stopPropagation();act(v,'cancel');}if(event.key==='Enter'&&event.target.matches('input,select'))event.preventDefault();});
    region.querySelector('[data-face-product-mode]').addEventListener('change',event=>{const mode=event.target.value;if(mode==='finish'&&close())window.PanelFillWorkspace.open(bid,v.trigger);else if(framingModes.some(([value])=>mode===value)&&close())open(bid,v.trigger,mode);});
    let focus=focusKey?region.querySelector(`[data-ft-${focusAction?'action':'field'}="${focusKey}"]`):region.querySelector('#ftTitle');
    if(focus?.disabled||focus?.closest('fieldset[disabled]'))focus=region.querySelector('#ftTitle');focus?.focus({preventScroll:true});if(selection&&focus?.setSelectionRange&&selection[0]!==null)try{focus.setSelectionRange(...selection);}catch(_){}return true;
  }
  function change(v,event){
    if(v!==active||v.session.pending)return;const el=event.target,key=el.dataset.ftField;if(!key)return;if(event.type==='input'&&el.tagName==='SELECT')return;if(event.type==='change'&&el.tagName==='INPUT'&&el.type!=='checkbox')return;
    if(key==='recipe'){if(el.value)selectRecipe(v,el.value);return;}
    if(key.startsWith('opening.')){const parts=key.split('.'),row=v.sources.openings?.find(o=>o.key===parts[1]);if(row&&['kind','classificationSource'].includes(parts[2]))row[parts[2]]=el.value;v.session.selectedSource=null;return;}
    if(key.startsWith('rc.c')){v.sources.rc={...(v.sources.rc||{}),[key.slice(3)]:el.value};v.session.selectedSource=null;return;}
    if(['on','panel','threshold','obstacles','materials'].includes(key)){v.sources[key]=key==='materials'?el.checked:el.value;v.session.selectedSource=null;
      if(key==='on'){const selected=existingChoice(v);v.sources.panel=selected?JSON.stringify([selected.sources.panel.id,selected.sources.panel.version]):'';v.sources.threshold=selected?selected.sources.threshold.parameterId+':'+selected.sources.threshold.fieldId:'';v.sources.materials=false;display();}return;}
    if(!F.availability(v.recipe).canGenerate)return;
    if(key.startsWith('defaults.'))v.recipe.defaults[key.slice(9)]=el.value;else if(key==='corner'||key==='lengthAlong')v.recipe.preference[key]=el.value;else v.recipe.name=el.value;
    v.dirty=true;v.session.reason='配方預設尚未保存；先保存配方，再預覽本次骨架。';
    v.region?.querySelector('[data-y6-native-diagnostic]')?.remove();
    const status=v.region?.querySelector('[data-ft-status]');if(status)status.textContent=v.session.reason;v.region?.querySelector('[data-ft-action="preview"]')?.setAttribute('disabled','');
  }
  async function selectRecipe(v,id){
    try{const selected=v.session.recipes.find(r=>r.id===id);if(!selected)throw Error('所選配方已不存在，請重新讀取。');
      if(F.availability(selected).canGenerate&&S.templateKey(selected.template)!==S.templateKey(v.session.template)){const pending=v.session.open(selected.template);display();await pending;if(active!==v)return;}
      v.recipe=v.session.select(id);v.dirty=false;v.sources=emptySources(v.session);display();
    }catch(error){if(active===v){v.session.reason=error.message;display();}}
  }
  function validatedRecipe(v){const r=clone(v.recipe);for(const key of Object.keys(F.DEFAULTS)){const raw=String(r.defaults[key]);if(!/^\d+$/.test(raw)||!Number.isSafeInteger(Number(raw)))throw Error('尺寸須明設整數 mm。');r.defaults[key]=Number(raw);}return F.validateRecipe(r);}
  async function takeSources(v){
    if(v.sources.on===''||!v.sources.materials||!v.sources.panel||!v.sources.threshold)throw Error('請明選放置框架或既有鋪排、固定板材、承接門檻，並確認 RC／角材語意。');
    const panel=JSON.parse(v.sources.panel),[parameterId,fieldId]=v.sources.threshold.split(':').map(Number),sources={panel:{id:panel[0],version:panel[1]},threshold:{parameterId,fieldId}},selected=existingChoice(v);
    if(S.profile(v.session.template).beam){if(!v.sources.obstacles)throw Error('請明選本次正式 RC 樑，或明選本次無障礙；樑深不會自動補值。');sources.obstacles=v.sources.obstacles==='none'?[]:[v.sources.obstacles];}
    v.session.selectSource(selected?selected.on:Number(v.sources.on),{boundary:'rc',timber:'literal'},sources,S.profile(v.session.template).generator==='openings'?v.sources.openings:selected?{fillId:selected.fillId,hostId:selected.hostId,gridId:selected.gridId}:undefined);
    if(v.session.isRcColumn())await v.session.selectRcSources(Object.entries(v.sources.rc||{}).filter(([,record])=>record).map(([target,recordId])=>({recordId,target})));
  }
  async function returnTo(v,owner){
    if(!owns(owner))throw Error('原專案、封閉面或服務已變更，請重新由面設定開啟骨架。');
    const before=oc.navigationSequence,pending=enterFocus('face',owner.bid),focus=oc.focus,nav=oc.navigationSequence;await pending;
    if(!owns(owner)||nav!==before+1||oc.navigationSequence!==nav||oc.focus!==focus||focus?.id!==owner.bid)return;
    fiShowTab('prop');if(innerWidth<=900)openPanel('right',document.getElementById('workspaceToggleRight'));
    const okay=await open(owner.bid,null,modeFor(v.session.template));if(!okay||!active||!owns(owner))return;
    const next=active;next.recipe=clone(v.recipe);next.dirty=v.dirty;const saved=next.session.recipes.find(r=>r.id===v.session.currentRecipe?.id);if(saved)next.session.select(saved.id);
    next.sources=emptySources(next.session);next.session.reason='已返回骨架並重讀來源；配方輸入保留，請重新明選本次框架、板材與 X。';display();
  }
  async function prepareSource(v,kind){
    v.session.assertIdle();const owner=stableOwner(v.session.boundaryId);if(!close())return;
    if(kind==='threshold'){await window.ParameterUI.create({proposal:'framing-template-threshold',isCurrent:()=>owns(owner),onConfirmed:()=>{},onReturn:()=>returnTo(v,owner)});return;}
    await window.EngineeringWorkspace.open({section:'materials',returnLabel:'返回原面骨架（重新讀取）'});
    const dialog=document.getElementById('ewWorkspace');if(dialog?.open)dialog.addEventListener('close',()=>{returnTo(v,owner).catch(error=>toast(error.message));},{once:true});
  }
  async function act(v,action){
    if(v!==active)return;const s=v.session;
    try{
      if(action==='close'){close();return;}
      if(action==='cancel'){await s.cancel();if(active!==v)return;v.sources=emptySources(v.session);v.dirty=false;v.recipe=s.currentRecipe?clone(s.currentRecipe):draft(s.template);display();return;}
      if(action==='materials'||action==='threshold'){await prepareSource(v,action);return;}
      if(action==='reload'){await s.open();v.sources=emptySources(v.session);const saved=s.recipes.find(r=>r.id===v.recipe.id);if(saved)s.select(saved.id);display();return;}
      if(action==='new'||action==='copy'){s.assertIdle();const r=action==='new'?draft(s.template):validatedRecipe(v);if(action==='copy'){F.assertGeneratable(r);r.id=crypto.randomUUID();r.name+=' 副本';}s.currentRecipe=null;v.recipe=r;v.sources=emptySources(v.session);v.dirty=true;display();return;}
      if(action==='delete'){s.remove(s.currentRecipe.id);v.recipe=draft(s.template);v.sources=emptySources(v.session);v.dirty=false;display();return;}
      if(action==='save'){v.recipe=s.save(validatedRecipe(v));v.dirty=false;v.sources=emptySources(v.session);display();ReferenceWorkspace.present();return;}
      if(action==='preview'){
        if(!isSaved(v))throw Error('配方仍有未保存內容。');await takeSources(v);if(active!==v)return;
        const intent=JSON.stringify({recipe:v.recipe,sources:v.sources});
        const isCurrent=()=>active===v&&!v.dirty&&intent===JSON.stringify({recipe:v.recipe,sources:v.sources}); // H4_R03_WORKSPACE_INTENT
        const pending=s.preview(isCurrent);display();await pending;
      }
      if(action==='confirm'){const pending=s.confirm();display();const result=await pending;if(result.ok&&s.phase==='committed'){
        const context=ReferenceWorkspace.context(),frame=ReferenceWorkspace.history.frame,session=connection.session;
        const current=()=>active===v&&context===ReferenceWorkspace.context()&&frame===ReferenceWorkspace.history.frame&&session===connection.session;
        await renderObjects({current});if(current())await feAfterChange(current);
      }}
      if(active===v)display();ReferenceWorkspace.present();
    }catch(error){if(active===v){s.reason=(s.phase==='committed'?'骨架已確認，但畫面重新讀取未完成；請重新讀取來源。':'')+error.message;display();}}finally{if(s.retired)await finishRetirement(s);}
  }
  async function open(bid,trigger,mode='framing'){if(active&&!close())return false;if(mode==='framing-batch')return window.FramingBatchWorkspace.open(bid,trigger);if(window.FramingBatchWorkspace?.isOpen&&!window.FramingBatchWorkspace.close())return false;const template=templateForMode(mode);if(!template)return false;const s=new Session({host:ReferenceWorkspace,transport,boundaryId:Number(bid),template}),v={session:s,recipe:draft(template),sources:emptySources(s),dirty:false,trigger};active=v;display();try{const pending=s.open();display();await pending;if(active!==v||s.retired)return false;v.sources=emptySources(s);const recipes=s.recipes,selected=recipes.find(r=>S.templateKey(r.template)===S.templateKey(template))||(mode==='framing'?recipes.find(r=>!F.availability(r).canGenerate):null);if(selected){v.recipe=s.select(selected.id);}display();return true;}catch(error){if(active===v){s.reason=error.message;display();}return false;}finally{if(s.retired)await finishRetirement(s);}}
  function close(){const v=active;if(!v)return true;const s=v.session;if(s.pending){s.reason='請先按取消本次生成；結果未明時須先重新連線核對原回執。';display();return false;}active=null;renderFaceInspector();const entry=document.querySelector(`[data-face-settings="${s.boundaryId}"]`);(entry||(v.trigger?.isConnected?v.trigger:null))?.focus({preventScroll:true});ReferenceWorkspace.present();return true;}
  function invalidate(reason){if(active){active.session.invalidate(reason);display();}}
  function reportRetiredRefusal(s){
    if(reportedRefusals.has(s))return;
    reportedRefusals.add(s);toast('骨架退役清理遭拒，候選仍待核對：'+s.cancelRejection.message);
  }
  async function cleanRetired(s){
    if(!retired.has(s)||['reading','previewing','confirming','cancelling','unknown'].includes(s.phase))return;
    if(s.pending){
      if(s.candidate&&connection.phase==='error')return;
      // A refusal is not a disconnected service and retrying the connection is
      // not permission to resend this cancel. A verified replacement epoch can
      // still retire the old lease locally via Session.cancel().
      if(s.cancelRejection&&(!connection.session||s.owner.session===connection.session)){reportRetiredRefusal(s);return;}
      try{await s.cancel();}catch(error){
        if(error!==s.cancelRejection)throw error;
        reportRetiredRefusal(s);
      } // Z3_R03_RETIRED_EXACT_CANCEL
    }
    if(!s.pending)retired.delete(s);ReferenceWorkspace.present();
  }
  async function finishRetirement(s){try{await cleanRetired(s);}catch(error){connectionFailed(error.message);}}
  async function recoverRetired(){for(const s of retired)await cleanRetired(s);}
  function retireContext(){const v=active;if(!v)return;active=null;v.session.retire();if(v.session.pending){retired.add(v.session);return finishRetirement(v.session);}}
  async function settleRecovered(command,result){
    for(const s of [...(active?[active.session]:[]),...retired]){
      let handled;
      try{handled=command.startsWith('framing-template-preview ')?await s.settlePreviewReceipt(command,result):s.settleRecovered(command,result);}
      catch(error){
        // A recovered preview may reveal a live candidate and immediately
        // attempt its first cancellation. Preserve the same refusal state.
        if(!retired.has(s)||error!==s.cancelRejection)throw error;
        handled=true;
      }
      if(handled){
        if(!s.pending)retired.delete(s);else if(retired.has(s))await cleanRetired(s);
        display();ReferenceWorkspace.present();return true;
      }
    }
    return false;
  }
  function isRecoveryCancel(command){return [...(active?[active.session]:[]),...retired].some(s=>s.candidate&&command===`framing-template-cancel ${s.candidate.token} ${s.ownerKey}`);}
  window.addEventListener('geometry-definition-changed',event=>{if(active?.session.pendingCommand===event.detail?.command)return;invalidate('定義來源已變更，舊候選不可確認；請取消並重新讀取來源。');});
  window.addEventListener('space-models-changed',()=>{if(active&&!active.session.current()&&!['confirming','cancelling','unknown'].includes(active.session.phase))invalidate('專案或歷史已改變，請取消並重新讀取來源。');});
  // The batch workspace shares this menu and lifecycle; the single-face export
  // site stays one literal so the shipped renderer harness can still find it.
  const own={close,render,invalidate,retireContext,recoverRetired,settleRecovered,isRecoveryCancel},batch=()=>window.FramingBatchWorkspace;
  {const close=()=>own.close()&&(!batch()||batch().close()),render=(...args)=>own.render(...args)||!!batch()?.render(...args);
  const invalidate=reason=>{own.invalidate(reason);batch()?.invalidate(reason);},retireContext=()=>{const retiring=own.retireContext();batch()?.retireContext();return retiring;};
  const recoverRetired=async()=>{await own.recoverRetired();await batch()?.recoverRetired?.();};
  const settleRecovered=async(command,result)=>await own.settleRecovered(command,result)||!!(await batch()?.settleRecovered(command,result));
  const isRecoveryCancel=command=>own.isRecoveryCancel(command)||!!batch()?.isRecoveryCancel(command);
  return {open,close,render,invalidate,retireContext,recoverRetired,settleRecovered,isRecoveryCancel,transport,modes:framingModes,
    activeFor:bid=>active?.session.boundaryId===Number(bid)||!!batch()?.activeFor(bid),
    get pending(){return !!active&&(active.session.pending||active.dirty)||[...retired].some(s=>s.pending)||!!batch()?.pending;},
    get isOpen(){return !!active||!!batch()?.isOpen;}};}
})();
