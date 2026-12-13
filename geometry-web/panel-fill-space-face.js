/* D41a / I52a / R41a: create one independent design face from a saved space
 * model by a single explicit value take.
 *
 * The server rebuilds the saved plan model from its stored definitions and
 * reads the selected boundary-purpose generated face; the browser never
 * derives a source value. The user then chooses the new face name, boundary
 * kind, every edge fixity, structure side s and the required retreat d (no
 * default; 0 is an explicit choice). Native computes O_t=O_s-d*n with n=s*N,
 * allocates fresh ids and validates D3 + ordinary D4 + D41 in one candidate.
 * Preview, refusal and cancel write nothing; one confirm adds one history
 * entry together with the explanation (取值說明). A lost reply is settled only
 * through the same operation id; the commit is never sent again.
 */
(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.PanelFillSpaceFace=api;
})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  'use strict';
  const CAPABILITY='saved-space-finish-copy/1',FACE_KIND='generated-face',READ_SCHEMA='saved-space-finish-copy-read/1';
  const REQUEST_SCHEMA='saved-space-finish-copy-request/1',PREVIEW_SCHEMA='saved-space-finish-copy-preview/1',NATIVE_SCHEMA='saved-space-finish-copy-transaction/1';
  const KINDS=Object.freeze([['room_plan','平面空間面'],['wall_elevation','牆立面'],['unspecified','未分類']]);
  const FIXITY=Object.freeze([['FIXED','固定'],['FREE','自由']]);
  const AXES=Object.freeze({'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]});
  const LIMIT=100000000,NAME_BYTES=63;
  const clone=value=>JSON.parse(JSON.stringify(value));
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const fail=message=>{throw new Error(message);};
  const uint=value=>Number.isSafeInteger(value)&&value>=0&&value<=4294967295;
  const hash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
  const coordinate=value=>Number.isSafeInteger(value)&&Math.abs(value)<=LIMIT;
  function checkedFrame(frame,label){
    if(!frame||!Array.isArray(frame.origin)||frame.origin.length!==3||!frame.origin.every(coordinate))fail(label+'不是完整 D1 整數座標。');
    const u=AXES[frame.U],v=AXES[frame.V],n=AXES[frame.N];
    if(!u||!v||!n||[0,1,2].some(i=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]!==n[i]))fail(label+'缺少明確的右手框架。');
    return {origin:[...frame.origin],U:frame.U,V:frame.V,N:frame.N};
  }
  function checkedRegion(region){
    const ring=loop=>Array.isArray(loop)&&loop.length>=3&&loop.every(point=>Array.isArray(point)&&point.length===2&&point.every(coordinate));
    if(!region||!ring(region.outline)||!Array.isArray(region.holes)||!region.holes.every(ring))fail('所選面缺少完整外環與孔環；未產生候選。');
    return clone(region);
  }
  // The retreated frame of D41a, used only to check what native returned.
  function targetFrame(source,side,retreat){
    const n=AXES[source.N].map(value=>value*side);
    return {origin:source.origin.map((value,i)=>value-retreat*n[i]),U:source.U,V:source.V,N:source.N};
  }
  // I52a: a refusal shows its own reason (message, else every diagnostic with
  // its clause and code), never only a generic sentence.
  function refusalText(reply){
    if(typeof reply?.message==='string'&&reply.message)return reply.message;
    if(typeof reply?.error==='string'&&reply.error)return reply.error;
    const items=Array.isArray(reply?.diagnostics)?reply.diagnostics.filter(d=>typeof d?.message==='string'&&d.message):[];
    return items.map(d=>{const tag=[d.clause,d.code].filter(v=>typeof v==='string'&&v).join(' ');return d.message+(tag?'（'+tag+'）':'');}).join('；')||null;
  }
  // The native engine words its own refusals in English. The pane says the
  // reason in the user's language first and keeps the original sentence and
  // code; a message that is already in Chinese, or an unknown code, is shown as is.
  const NATIVE_REFUSALS=Object.freeze({
    RANGE:'新面的原點、頂點或退縮距離超出可表示範圍（D1：±100,000,000 mm）',
    CAPACITY:'已達容量上限；沒有建立任何物件',
    INVALID:'候選未通過原生驗證',
    SCHEMA:'送出的取值資料格式不符',
    SOURCE_INCOMPLETE:'來源面的資料不完整',
    SOURCE_ROLE:'只有用途為實際邊界的生成面可以取值；計算封口不行',
    SOURCE_FINGERPRINT:'來源值與讀取時核對的不同；請重新讀取保存模型',
    FIXITY_REQUIRED:'每一邊都要明選 fixity（固定或自由）',
    RETREAT_REQUIRED:'退縮距離 d 必填（可填 0）',RETREAT_NOT_INTEGER:'退縮距離 d 必須是整數 mm',RETREAT_NEGATIVE:'退縮距離 d 不得為負',
    SIDE_REQUIRED:'結構側 s 必須明選 +1 或 −1',KIND_REQUIRED:'邊界分類必須明選',NAME_REQUIRED:'請填新面名稱'});
  function nativeRefusal(violation){
    const message=typeof violation?.message==='string'?violation.message:'',said=NATIVE_REFUSALS[violation?.code];
    if(!message)return null;
    return said&&!/[\u3400-\u9fff]/.test(message)?`${said}（${violation.code}：${message}）`:message;
  }
  function checkedSource(reply,record,placementId){
    if(!reply||reply.ok!==true)fail(refusalText(reply)||'服務未完成保存模型的重建核對；未產生候選。');
    const s=reply.source,native=reply.native;
    if(!s||s.schema!==READ_SCHEMA||s.modelId!==record.id||!same(s.faceKey,{kind:FACE_KIND,placementId})||s.purpose!=='boundary'||
       !hash(s.inputSha256)||!hash(s.resultSha256)||!hash(s.sourceSha256))fail('服務回傳的來源不是所選保存模型版本的邊界面；未產生候選。');
    if(!native||native.declared!==true||native.capability!==CAPABILITY||!Number.isSafeInteger(native.revision)||native.revision<0)
      fail('此服務尚未宣告 saved-space-finish-copy/1；未開放一次取值。');
    return {modelId:s.modelId,modelName:String(s.modelName||record.name||'未命名空間'),faceKey:clone(s.faceKey),label:String(s.label||'面 #'+placementId),
      orientation:s.orientation===-1?-1:1,purpose:'boundary',frame:checkedFrame(s.frame,'來源框架'),region:checkedRegion(s.region),
      inputSha256:s.inputSha256,resultSha256:s.resultSha256,sourceSha256:s.sourceSha256,revision:native.revision};
  }
  function emptyChoices(source){
    return {name:'',kind:'',side:'',retreat:'',obstacles:[],
      fixity:{outline:source.region.outline.map(()=>''),holes:source.region.holes.map(hole=>hole.map(()=>''))}};
  }
  // Every explicit choice of D41a; nothing is defaulted, inferred or rounded.
  function target(choices,source){
    const missing=[],name=String(choices.name||'').trim(),bytes=new TextEncoder().encode(name).length;
    if(!name)missing.push('請填新面名稱。');else if(bytes>NAME_BYTES)missing.push('新面名稱超過 '+NAME_BYTES+' 位元組。');
    if(!KINDS.some(([value])=>value===choices.kind))missing.push('請明選邊界分類。');
    if(choices.side!=='1'&&choices.side!=='-1')missing.push('請明選結構側 s。');
    const text=String(choices.retreat??'').trim();let retreat=null;
    if(text==='')missing.push('請明填退縮距離 d（mm，可明填 0）；未填不會預設為 0。');
    else if(!/^(0|[1-9]\d{0,9})$/.test(text))missing.push('退縮距離 d 必須是非負整數 mm。');
    else if(Number(text)>LIMIT)missing.push('退縮距離 d 是輸入尺寸，須在 D1 範圍內（不超過 100,000,000 mm）。');
    else retreat=Number(text);
    const loops=[choices.fixity?.outline,...(choices.fixity?.holes||[])],expected=[source.region.outline,...source.region.holes];
    if(loops.length!==expected.length||loops.some((loop,i)=>!Array.isArray(loop)||loop.length!==expected[i].length||loop.some(value=>!FIXITY.some(([word])=>word===value))))
      missing.push('請逐邊明選固定或自由（外環與每個孔環）。');
    if(!Array.isArray(choices.obstacles)||choices.obstacles.some(ref=>typeof ref!=='string'||!/^[bc]\d+$/.test(ref))||new Set(choices.obstacles).size!==choices.obstacles.length)
      missing.push('障礙只能從目前場景的 RC 柱／樑明選。');
    if(missing.length)return {missing,target:null};
    return {missing,target:{name,kind:choices.kind,structureSide:Number(choices.side),retreat,
      fixity:{outline:[...choices.fixity.outline],holes:choices.fixity.holes.map(loop=>[...loop])},obstacles:[...choices.obstacles].sort()}};
  }
  function request(record,source,value){
    return {schema:REQUEST_SCHEMA,expectedRevision:source.revision,record:clone(record),faceKey:clone(source.faceKey),
      expected:{inputSha256:source.inputSha256,resultSha256:source.resultSha256,sourceSha256:source.sourceSha256},target:clone(value)};
  }
  // A preview is shown only when native returned exactly the read source and choices.
  function checkedPreview(reply,source,value){
    if(!reply||reply.ok!==true)return {refused:refusalText(reply)||'候選遭拒；場景保持原狀。',code:reply?.code||reply?.diagnostics?.[0]?.code||null};
    const p=reply.preview;
    if(!p||p.schema!==PREVIEW_SCHEMA||!uint(p.token)||p.token===0||typeof p.valid!=='boolean'||!Array.isArray(p.violations))fail('原生候選資料不完整；請重新連線核對。');
    if(!p.valid)return {refused:nativeRefusal(p.violations[0])||'候選未通過驗證；場景保持原狀。',code:p.violations[0]?.code||null,token:p.token};
    const t=targetFrame(source.frame,value.structureSide,value.retreat),v=p.provenance,c=p.created;
    if(p.capability!==CAPABILITY||!v||v.modelId!==source.modelId||!same(v.faceKey,source.faceKey)||v.sourceSha256!==source.sourceSha256||
       v.inputSha256!==source.inputSha256||v.resultSha256!==source.resultSha256||!same(v.sourceFrame,source.frame)||
       v.structureSide!==value.structureSide||v.retreat!==value.retreat||!same(v.targetFrame,t)||!same(p.targetFrame,t)||!same(p.sourceFrame,source.frame)||
       !c||!same(c.placement?.frame,t)||!same(c.finishSurface?.frame,t)||c.finishSurface?.name!==value.name||c.finishSurface?.structureSide!==value.structureSide||
       c.boundary?.kind!==value.kind||c.placement?.boundaryId!==c.boundary?.id||c.finishSurface?.boundaryId!==c.boundary?.id||
       !same(c.boundary?.outline?.vertices,source.region.outline)||!same(c.boundary?.outline?.fixity,value.fixity.outline)||
       !same((c.boundary?.holes||[]).map(h=>h.vertices),source.region.holes)||!same((c.boundary?.holes||[]).map(h=>h.fixity),value.fixity.holes)||
       !same(c.finishSurface?.obstacles,value.obstacles))fail('原生候選與讀取的來源或明選值不符；未開放確認。');
    return {preview:clone(p)};
  }
  function operation(host,record){
    const pin=host.getState(),signature=JSON.stringify(record);
    const sameModel=()=>JSON.stringify(host.getRecord())===signature;
    const sameView=()=>{const now=host.getState();return sameModel()&&pin.context===now.context&&pin.session===now.session&&now.phase==='ready'&&
      pin.frame===now.frame&&pin.view===now.view&&pin.projectId===now.projectId&&pin.contextToken===now.contextToken;};
    const sameDefinition=()=>{const now=host.getState();return sameView()&&pin.projectRevision===now.projectRevision&&pin.nativeRevision===now.nativeRevision&&
      pin.undo===now.undo&&pin.redo===now.redo&&now.group===null;};
    return {sameView,current:sameDefinition};
  }
  function create(host){
    let generation=0,record=null,owner=null,source=null,choices=null,lease=null,preview=null,created=null,world=null;
    let phase='empty',reason='',missing=[],uncertain=false,pendingToken=null,obstacles=[];
    const snapshot=()=>({phase,reason,missing:[...missing],uncertain,source:source&&clone(source),choices:choices&&clone(choices),
      preview:preview&&clone(preview),created:created&&clone(created),obstacles:clone(obstacles)});
    const emit=()=>host.onChange?.(snapshot());
    const assert=condition=>{if(!condition)fail('保存模型、專案或場景已改變；請重新選取空間面。');};
    const busy=()=>['loading','previewing','confirming','cancelling','opening'].includes(phase)||uncertain;
    function release(){if(lease){host.releaseLease(lease);lease=null;}}
    async function discard(){
      // A native candidate is cancelled before inputs may change or the pane closes.
      const token=preview?.token??pendingToken;preview=null;pendingToken=null;
      if(token!==null&&token!==undefined){
        phase='cancelling';emit();
        const result=await host.cancel(token);
        if(result?.transport){uncertain=true;phase='unknown';reason='取消結果尚未取得；重新連線只查本次回執，不重送。';emit();fail(reason);}
        if(!result?.ok){release();fail(result?.error||'取消未完成，請再次取消此候選。');}
      }
      release();
    }
    async function quietDiscard(){try{await discard();}catch(_){}}
    return {
      async prepare(placementId){
        if(busy())fail('目前的一次取值尚未結束，請先完成或取消。');
        if(preview||pendingToken)await discard();
        const run=++generation;host.assertEditable();record=host.getRecord();
        if(!record)fail('請先開啟已確認保存的空間模型。');
        owner=operation(host,record);source=null;choices=null;created=null;world=null;missing=[];phase='loading';reason='正在由保存模型重建並核對所選面…';emit();
        try{
          const [reply,found]=await Promise.all([host.read({record:clone(record),faceKey:{kind:FACE_KIND,placementId}}),host.obstacles()]);
          assert(run===generation&&owner.current());
          source=checkedSource(reply,record,placementId);choices=emptyChoices(source);obstacles=clone(found||[]);
          phase='choosing';reason='已核對來源；請逐項明選新面的值，再預覽。尚未寫入場景。';emit();return clone(source);
        }catch(error){if(run===generation){phase='error';reason=error.message;emit();}throw error;}
      },
      async update(field,value,options={}){
        if(busy()||!choices||!['choosing','confirmable','refused'].includes(phase))return false;
        const next=clone(choices);
        if(field==='obstacle'){const set=new Set(next.obstacles);if(value.checked)set.add(value.ref);else set.delete(value.ref);next.obstacles=[...set].sort();}
        else if(field==='fixity'){const loop=value.loop===0?next.fixity.outline:next.fixity.holes[value.loop-1];if(!loop||!(value.edge in loop))return false;loop[value.edge]=value.value;}
        else if(['name','kind','side','retreat'].includes(field))next[field]=String(value);
        else return false;
        if(same(next,choices))return false;
        // I52a: a changed s, d or any other input expires the candidate.
        if(preview)await discard();
        // Typing keeps the field and its focus; a changed phase is always shown.
        const quiet=options.quiet===true&&phase==='choosing';
        choices=next;if(quiet)return true;
        missing=[];phase='choosing';reason='輸入已變更；請重新預覽。尚未寫入場景。';emit();return true;
      },
      async preview(){
        if(busy())fail('目前的一次取值尚未結束，請先完成或取消。');
        if(!source||!choices)fail('請先選一個保存模型的邊界面。');
        if(preview||pendingToken)await discard();
        const run=generation,chosen=target(choices,source);missing=chosen.missing;
        if(!chosen.target){phase='choosing';reason='尚有未明選的值；未產生候選。';emit();return false;}
        host.assertEditable();assert(owner.current());
        lease=host.beginLease();phase='previewing';reason='正在建立候選並驗證新 D3、D4 與完成面…';emit();
        let reply,checked;
        try{reply=await host.preview(request(record,source,chosen.target));}
        catch(error){
          if(error?.uncertain){uncertain=true;phase='unknown';reason='預覽結果尚未取得；重新連線只查本次回執，不重送。';emit();throw error;}
          release();phase='choosing';reason=error.message;emit();throw error;
        }
        try{checked=checkedPreview(reply,source,chosen.target);}
        catch(error){pendingToken=tokenOf(reply);await quietDiscard();if(!uncertain){phase='choosing';reason=error.message;emit();}throw error;}
        if(checked.refused){
          pendingToken=checked.token??null;await quietDiscard();
          if(!uncertain){phase='refused';reason=checked.refused;emit();}return false;
        }
        if(run!==generation||!owner.current()){
          pendingToken=checked.preview.token;await quietDiscard();
          if(!uncertain){phase='choosing';reason='保存模型、專案或場景已改變；請重新選取空間面。';emit();}fail(reason);
        }
        preview=checked.preview;
        try{host.prepareConfirmation(lease,preview);}
        catch(error){await quietDiscard();if(!uncertain){phase='choosing';reason=error.message;emit();}throw error;}
        phase='confirmable';reason='請核對全部新定義與取值說明，再明示確認；目前尚未寫入。';emit();return true;
      },
      async confirm(){
        if(phase!=='confirmable'||!preview||uncertain)fail('沒有可確認的候選，請先預覽。');
        // The held candidate lease is the write permission here; the confirm
        // request rechecks it by token (ordinary edits stay blocked meanwhile).
        if(!owner.current()){
          // I52a: a changed source record, project or World expires the candidate;
          // the face must be read and previewed again, never confirmed by token.
          pendingToken=preview.token;preview=null;await quietDiscard();
          if(!uncertain){source=null;choices=null;missing=[];phase='error';reason='保存模型、專案或場景已改變；候選已取消，請重新選取空間面並預覽。';emit();}
          fail('保存模型、專案或場景已改變；候選已取消，請重新選取空間面並預覽。');
        }
        const token=preview.token;phase='confirming';reason='正在確認同一候選…';emit();
        const result=await host.confirm(token);
        if(result?.transport){uncertain=true;phase='unknown';reason='確認結果尚未取得；重新連線只沿同一操作識別查回，不重送、不宣稱已回滾。';emit();return false;}
        return this.settle('space-finish-copy-confirm '+token,result);
      },
      async settle(command,result){
        if(command.startsWith('space-finish-copy-confirm ')){
          const token=Number(command.split(' ')[1]),expected=preview?.token===token?preview.created:null;
          uncertain=false;
          if(!result?.ok||!expected){
            // Not committed: native already dropped a stale candidate; cancel is a no-op then.
            pendingToken=preview?.token??null;preview=null;await quietDiscard();
            if(!uncertain){phase='refused';reason=(result?.error||'候選未提交')+'；場景保持原狀。';emit();}return false;
          }
          lease=null;preview=null;
          // D41a (公理層.md:877): the typed ids identify the historical targets
          // only in the World this receipt produced; opening is checked against it.
          world=host.getState();
          created={boundaryId:expected.boundary.id,placementId:expected.placement.id,finishId:expected.finishSurface.id,name:expected.finishSurface.name};
          phase='opening';reason='已建立獨立面 #'+created.boundaryId+' 與完成面 #'+created.finishId+'（一筆可復原歷史）；正在開啟完成面與鋪排…';emit();
          return this.open();
        }
        if(command.startsWith('space-finish-copy-preview ')){
          // A recovered preview is not resumed: cancel it and keep the inputs.
          uncertain=false;pendingToken=result?.ok?tokenOf(result):null;await quietDiscard();
          if(!uncertain){phase=choices?'choosing':'empty';reason='已查回上次預覽；候選已結束且未寫入，請重新預覽。';emit();}return false;
        }
        if(command.startsWith('space-finish-copy-cancel ')){
          uncertain=false;
          if(result?.ok){preview=null;pendingToken=null;release();phase=choices?'choosing':'empty';reason='已查回取消結果；場景保持原狀。';}
          else{phase='error';reason=result?.error||'取消未送達，請再次取消此候選。';}
          emit();return !!result?.ok;
        }
        return false;
      },
      async open(){
        if(!created)fail('沒有已建立的獨立面。');
        const now=host.getState();
        if(!world||['context','session','projectId','contextToken','nativeRevision','undo','redo'].some(key=>now[key]!==world[key])||now.group!==null){
          // Never located by historical id: the World changed since the receipt.
          phase='unverified';reason='場景已在建立後改變；歷史目標（獨立面 #'+created.boundaryId+'、完成面 #'+created.finishId+'）與目前物件的同一性未證明，不依編號開啟。請由場景自行選取。';emit();return false;
        }
        phase='opening';emit();
        const opened=await host.openCreated(clone(created),world);
        if(!opened){phase='created';reason='獨立面 #'+created.boundaryId+' 已建立，尚未開啟鋪排；請核對目前場景後再開啟。';emit();return false;}
        phase='opened';reason='已開啟完成面 #'+created.finishId+' 與鋪排。';emit();return true;
      },
      async cancel(){
        if(uncertain||['confirming','previewing','cancelling','opening'].includes(phase))return false;
        ++generation;await discard();
        record=null;owner=null;source=null;choices=null;created=null;world=null;missing=[];phase='empty';reason='';emit();return true;
      },
      snapshot,
      get busy(){return busy();},
      get hasWork(){return !!preview||!!pendingToken||uncertain||busy();}
    };
  }
  function tokenOf(reply){const t=reply?.preview?.token;return uint(t)&&t>0?t:null;}
  return Object.freeze({CAPABILITY,KINDS,FIXITY,targetFrame,checkedSource,emptyChoices,target,request,checkedPreview,operation,create});
});
