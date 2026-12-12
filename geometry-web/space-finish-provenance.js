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
  const DECLARED=false;
  const MAX_RECORDS=128,LIMIT=100000000,AXES=Object.freeze({'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]});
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
    if(!Number.isSafeInteger(record.retreat)||record.retreat<0||record.retreat>2*LIMIT)fail('退縮距離 d 必須是非負整數 mm。');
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
    if(!exact(value,['schema','records'])||value.schema!==SCHEMA||!Array.isArray(value.records)||value.records.length>MAX_RECORDS)
      fail('附件版本或清單不支援。');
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
  const sameNative=(a,b)=>{try{validateNative(a);validateNative(b);}catch(_){return false;}return JSON.stringify(NATIVE_FIELDS.map(k=>a[k]))===JSON.stringify(NATIVE_FIELDS.map(k=>b[k]));};
  return Object.freeze({KIND,SCHEMA,RECORD_SCHEMA,CAPABILITY,FACE_KIND,DECLARED,MAX_RECORDS,validate,validateRecord,validateNative,empty,fromNative,append,sameNative});
});
