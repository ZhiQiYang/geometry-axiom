/* D41a / I52a: non-geometric explanation (取值說明) of saved-space finish copies.
 *
 * Each record says only which project, saved-model version, generated face,
 * explicit structure side s and retreat d produced which historical targets.
 * It never takes part in geometry evaluation, never grants identity
 * continuity and never locates or rewrites a current object (D62 still
 * decides any later link). Records are appended in the same history step as
 * the native commit that created the three targets; nothing else writes them.
 *
 * I52a: the operation capability is declared separately. DECLARED and the
 * native SFC_CAPABILITY_DECLARED change together; until then a project that
 * requires saved-space-finish-copy/1 is an unknown capability and is refused.
 */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometrySpaceFinishProvenance=api;})(typeof globalThis!=='undefined'?globalThis:this,()=>{
  'use strict';
  const KIND='space-finish-provenance',SCHEMA='saved-space-finish-provenance-set/1',RECORD_SCHEMA='saved-space-finish-provenance/1';
  const CAPABILITY='saved-space-finish-copy/1',FACE_KIND='generated-face';
  const DECLARED=true;
  // I52a capacity: 64 records. A full set with the longest ASCII ids and
  // D1-extreme values fits the generic feature-attachment budget (4096 nodes,
  // 128 KiB). That holds for ASCII ids only: the id limits count characters,
  // so the longest ids in 3-byte UTF-8 take more bytes per record and the
  // generic budget refuses such a set before it reaches 64 (61 fit), with its
  // own message. Either way an over-capacity set is never stored.
  const MAX_RECORDS=64,LIMIT=100000000,AXES=Object.freeze({'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]});
  const TARGET_TYPES=Object.freeze(['boundary','placement','finish-surface']);
  const RECORD_FIELDS=['schema','projectScope','modelId','inputSha256','resultSha256','faceKey','sourceSha256','sourceFrame','structureSide','retreat','targetFrame','targets'];
  const NATIVE_FIELDS=RECORD_FIELDS.filter(field=>field!=='projectScope');
  const clone=value=>JSON.parse(JSON.stringify(value));
  function fail(message){throw new Error('取值說明不合法：'+message);}
  function exact(value,fields){
    return !!value&&typeof value==='object'&&!Array.isArray(value)&&Object.getPrototypeOf(value)===Object.prototype&&
      Object.getOwnPropertySymbols(value).length===0&&Object.keys(value).length===fields.length&&
      fields.every(key=>{const d=Object.getOwnPropertyDescriptor(value,key);return d?.enumerable&&Object.hasOwn(d,'value');});
  }
  const hash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
  const uint=value=>Number.isSafeInteger(value)&&value>=0&&value<=4294967295;
  const text=(value,max)=>typeof value==='string'&&value.length>0&&value.length<=max&&!/[\u0000-\u001f\u007f]/.test(value);
  function frame(value,label){
    if(!exact(value,['origin','U','V','N'])||!Array.isArray(value.origin)||value.origin.length!==3||
       !value.origin.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<=LIMIT))fail(label+'不是完整 D1 整數框架。');
    const u=AXES[value.U],v=AXES[value.V],n=AXES[value.N];
    if(!u||!v||!n||[0,1,2].some(i=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]!==n[i]))fail(label+'不是右手正交框架。');
    return value;
  }
  function validateNative(record){
    if(!exact(record,NATIVE_FIELDS)||record.schema!==RECORD_SCHEMA)fail('欄位或版本不符。');
    return validateBody(record);
  }
  function validateBody(record){
    if(!text(record.modelId,128))fail('缺少來源模型 id。');
    if(!hash(record.inputSha256)||!hash(record.resultSha256)||!hash(record.sourceSha256))fail('模型或來源值指紋不完整。');
    if(!exact(record.faceKey,['kind','placementId'])||record.faceKey.kind!==FACE_KIND||!uint(record.faceKey.placementId))fail('生成面的具型別鍵不完整。');
    frame(record.sourceFrame,'來源框架');frame(record.targetFrame,'目標框架');
    if(record.structureSide!==1&&record.structureSide!==-1)fail('結構側必須明選 +1 或 -1。');
    if(!Number.isSafeInteger(record.retreat)||record.retreat<0||record.retreat>LIMIT)fail('退縮距離 d 必須是 D1 範圍內的非負整數 mm（不超過 100,000,000）。');
    const s=record.sourceFrame,t=record.targetFrame,n=AXES[s.N].map(v=>v*record.structureSide);
    if(s.U!==t.U||s.V!==t.V||s.N!==t.N||[0,1,2].some(i=>t.origin[i]!==s.origin[i]-record.retreat*n[i]))
      fail('目標框架不是 O_s−d·n（n=s·N）且 U／V／N 不變。');
    if(!Array.isArray(record.targets)||record.targets.length!==3||
       record.targets.some((target,i)=>!exact(target,['type','id','definitionSha256'])||target.type!==TARGET_TYPES[i]||
         !uint(target.id)||target.id===0||!hash(target.definitionSha256)))fail('新建目標的具型別 id 或定義指紋不完整。');
    return record;
  }
  function validateRecord(record){
    if(!exact(record,RECORD_FIELDS)||record.schema!==RECORD_SCHEMA)fail('欄位或版本不符。');
    if(!text(record.projectScope,256))fail('缺少所屬專案。');
    return validateBody(record);
  }
  function validate(value){
    if(!exact(value,['schema','records'])||value.schema!==SCHEMA||!Array.isArray(value.records))fail('附件版本或清單不支援。');
    // I52a (公理層.md:1889): capacity is checked before any candidate is offered.
    if(value.records.length>MAX_RECORDS)fail(`取值說明已達 ${MAX_RECORDS} 筆容量上限；不再產生可確認候選。`);
    for(const record of value.records)validateRecord(record);
    return value;
  }
  function empty(){return {schema:SCHEMA,records:[]};}
  // The native confirm receipt plus the project it was committed in.
  function fromNative(provenance,projectScope){
    validateNative(provenance);
    const record={schema:RECORD_SCHEMA,projectScope,...Object.fromEntries(NATIVE_FIELDS.filter(k=>k!=='schema').map(k=>[k,clone(provenance[k])]))};
    return validateRecord(Object.fromEntries(RECORD_FIELDS.map(k=>[k,record[k]])));
  }
  function append(value,record){
    const next=clone(value===null||value===undefined?empty():validate(value));
    next.records.push(clone(validateRecord(record)));
    return validate(next);
  }
  // D41a (公理層.md:877): read-only presentation of saved explanations whose
  // historical targets carry the same typed numbers as the finish face being
  // inspected. Same number only (D62): identity stays unproven. The current
  // model is consulted only for whether an id still exists; its content is
  // never compared, so the text never claims the face is in sync with it.
  const flip=axis=>(axis[0]==='+'?'-':'+')+axis.slice(1);
  const frameText=f=>`原點 ${f.origin.join('、')} mm；U ${f.U}、V ${f.V}、N ${f.N}`;
  function presentation(value,{boundaryId,finishId,models}={}){
    if(value===null||value===undefined)return [];
    validate(value);
    const ids=new Set((Array.isArray(models)?models:[]).map(model=>model?.id));
    return value.records.filter(r=>r.targets[0].id===boundaryId&&r.targets[2].id===finishId).map(r=>({
      modelId:r.modelId,input:r.inputSha256.slice(0,12),result:r.resultSha256.slice(0,12),face:r.faceKey.placementId,
      normal:r.structureSide===1?r.sourceFrame.N:flip(r.sourceFrame.N),side:r.structureSide===1?'+1':'-1',retreat:r.retreat,
      sourceFrame:frameText(r.sourceFrame),targetFrame:frameText(r.targetFrame),targets:r.targets.map(t=>t.id),
      model:ids.has(r.modelId)?'present':'deleted'}));
  }
  function render(entries,esc){
    if(!Array.isArray(entries)||!entries.length)return '';
    return `<section class="pf-sfc-provenance" data-pf-sfc-provenance aria-label="取值說明"><h3>取值說明（歷史，唯讀）</h3>${entries.map(e=>`<div class="pf-sfc-provenance-entry">
      <p>來源：保存模型 ${esc(e.modelId)} 的一版（輸入 ${esc(e.input)}…、結果 ${esc(e.result)}…）、生成面 #${esc(e.face)}。</p>
      <p>${e.retreat===0?`d＝0，與來源面共面（s＝${esc(e.side)}）`:`沿 ${esc(e.normal)} 的反方向退縮 ${esc(e.retreat)} mm（s＝${esc(e.side)}）`}。來源框架：${esc(e.sourceFrame)}。新面框架：${esc(e.targetFrame)}。</p>
      <p>建立時的目標：邊界 #${esc(e.targets[0])}、承載面 #${esc(e.targets[1])}、完成面 #${esc(e.targets[2])}；與此面只是同編號，身分未證明。</p>
      <p>這是建立當時的歷史紀錄：新面不隨模型變動，也不表示目前與來源同步。</p>
      <p>${e.model==='present'?'目前專案仍有同 id 的保存模型，本說明不核對它是否仍為當時版本。':'目前專案已沒有此保存模型。'}</p></div>`).join('')}</section>`;
  }
  const sameNative=(a,b)=>{try{validateNative(a);validateNative(b);}catch(_){return false;}return JSON.stringify(NATIVE_FIELDS.map(k=>a[k]))===JSON.stringify(NATIVE_FIELDS.map(k=>b[k]));};
  return Object.freeze({KIND,SCHEMA,RECORD_SCHEMA,CAPABILITY,FACE_KIND,DECLARED,MAX_RECORDS,validate,validateRecord,validateNative,empty,fromNative,append,sameNative,presentation,render});
});
