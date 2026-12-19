/* R09b S2 owns saved metadata. Native D1/D2 remain the replay authority. */
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.GeometryModelCarrierStore=api;})(typeof globalThis!=='undefined'?globalThis:this,function(){
  'use strict';
  const SCHEMA='geometry-saved-space-model/1',IDENTITY='model-source-identity/2',DECISION='manual-carrier-decision/1';
  const CAPABILITIES=Object.freeze(['model-carrier-edit/1','source-reassociation/1']);
  const MAX_RECORD=8*1024*1024,MAX_SCENE=1024*1024,MAX_HISTORY=64,MAX_ROWS=16;
  const baseKeys=['id','name','created_at','source','input','result'];
  const formalKeys=[...baseKeys,'schema','sourceIdentity','carrierIdHighWater'];
  const entryKeys=['schema','before','beforeSha256','recordProjectId','projectId','sourceScene','carrierIds','selection','comparison','after'];
  const copy=v=>JSON.parse(JSON.stringify(v)),fail=m=>{throw new Error('載體保存：'+m);};
  const bytes=s=>new TextEncoder().encode(s).length;
  const object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
  const keys=(v,required,optional=[])=>object(v)&&required.every(k=>Object.hasOwn(v,k))&&Object.keys(v).every(k=>required.includes(k)||optional.includes(k));
  const equal=(a,b)=>canonical(a)===canonical(b);
  const omit=(v,...names)=>Object.fromEntries(Object.entries(v).filter(([k])=>!names.includes(k)));
  const canonical=v=>Array.isArray(v)?'['+v.map(canonical).join(',')+']':object(v)?'{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}':JSON.stringify(v);
  const scope=v=>typeof v==='string'&&v.trim().length>0&&!v.includes('\0')&&bytes(v)<=256;
  const carrier=(v,high)=>typeof v==='string'&&/^c:[1-9][0-9]*$/.test(v)&&BigInt(v.slice(2))<=BigInt(high);
  const mark=v=>typeof v==='string'&&/^[a-f0-9]{32}:[1-9][0-9]{0,19}$/.test(v)&&BigInt(v.slice(33))<=18446744073709551615n;
  const uint=v=>Number.isSafeInteger(v)&&v>=0&&v<=4294967295;
  function use(row,withKey){return keys(row,withKey?['carrierId','placement_id','orientation','purpose']:['placement_id','orientation','purpose'])&&uint(row.placement_id)&&[1,-1].includes(row.orientation)&&['boundary','calculation-cap'].includes(row.purpose)&&(!withKey||typeof row.carrierId==='string'&&row.carrierId.trim()&&!row.carrierId.includes('\0')&&bytes(row.carrierId)<=128);}
  function geometryRecord(record){
    if(record.schema!==SCHEMA)return copy(record);
    const out=Object.fromEntries(baseKeys.map(k=>[k,copy(record[k])]));
    out.input.uses=record.input.uses.map(row=>omit(row,'carrierId'));
    if(record.sourceIdentity.roots.every(root=>root.pin.incarnation!==null))out.sourceIdentity={schema:'model-source-identity/1',roots:record.sourceIdentity.roots.map(root=>({role:'use',kind:'placement',id:root.pin.id,incarnation:root.pin.incarnation}))};
    return out;
  }
  function bare(record,formal,validateLegacy){
    if(!formal){if(!keys(record,baseKeys,['sourceIdentity']))fail('舊前像混入新欄位。');validateLegacy(record);return;}
    if(!keys(record,formalKeys)||record.schema!==SCHEMA||!Number.isSafeInteger(record.carrierIdHighWater)||record.carrierIdHighWater<1)fail('正式欄位、版本或高水位不合法。');
    const input=record.input,high=record.carrierIdHighWater;
    if(!keys(input,['mode','base_scene','uses','obstacles'])||input.mode!=='faces'||!Array.isArray(input.obstacles)||input.obstacles.length||!Array.isArray(input.uses)||input.uses.length<1||input.uses.length>MAX_ROWS||!input.uses.every(row=>use(row,true)&&carrier(row.carrierId,high)))fail('僅支援一至十六列、無障礙物的普通面。');
    if(new Set(input.uses.map(r=>r.carrierId)).size!==input.uses.length||new Set(input.uses.map(r=>r.placement_id)).size!==input.uses.length)fail('載體鍵或目標重複。');
    const identity=record.sourceIdentity;
    if(!keys(identity,['schema','projectId','roots'])||identity.schema!==IDENTITY||!scope(identity.projectId)||!Array.isArray(identity.roots)||identity.roots.length!==input.uses.length)fail('來源根不完整。');
    for(let i=0;i<input.uses.length;i++){
      const row=input.uses[i],root=identity.roots[i],pin=root?.pin;
      if(!keys(root,['carrierId','pin','unknownReason'])||!keys(pin,['projectId','kind','id','incarnation'])||root.carrierId!==row.carrierId||pin.projectId!==identity.projectId||pin.kind!=='placement'||pin.id!==row.placement_id||
         (pin.incarnation===null?root.unknownReason!=='ledger-inactive':!mark(pin.incarnation)||root.unknownReason!==null))fail('來源引用與唯一使用清單不一致。');
    }
    const known=identity.roots.filter(root=>root.pin.incarnation!==null).length;
    if(known&&known!==input.uses.length)fail('同一完整普通來源不能混用已啟用與未啟用的帳。');
    validateLegacy(geometryRecord(record));
  }
  function allocate(before,selection,index){
    const current=index?before.input.uses.map(r=>r.carrierId):before.input.uses.map((_,i)=>'legacy:'+i);
    if(!Array.isArray(selection)||selection.length<1||selection.length>MAX_ROWS||!selection.every(row=>use(row,true))||new Set(selection.map(r=>r.carrierId)).size!==selection.length||new Set(selection.map(r=>r.placement_id)).size!==selection.length)fail('明選清單不完整或重複。');
    let high=index?before.carrierIdHighWater:0;
    const uses=selection.map(row=>{
      const pos=current.indexOf(row.carrierId),old=before.input.uses[pos];
      if(pos<0&&(!row.carrierId.startsWith('new:')||row.carrierId.length<=4))fail('新增列不能冒用舊正式鍵。');
      if(old&&old.placement_id===row.placement_id&&(old.orientation!==row.orientation||old.purpose!==row.purpose))fail('保留列不能暗換用途與朝向。');
      const carrierId=pos>=0&&index?row.carrierId:'c:'+(++high);
      if(!Number.isSafeInteger(high))fail('配號容量耗盡。');
      return {...row,carrierId};
    });
    return {current,uses,high};
  }
  function validate(record,validateLegacy){
    if(typeof validateLegacy!=='function')fail('缺少既有幾何驗證器。');
    if(bytes(JSON.stringify(record))>MAX_RECORD)fail('完整紀錄超過八 MiB。');
    if(!keys(record,[...formalKeys,'carrierHistory'])||!Array.isArray(record.carrierHistory)||record.carrierHistory.length<1||record.carrierHistory.length>MAX_HISTORY)fail('足跡須完整保存一至六十四步。');
    bare(omit(record,'carrierHistory'),true,validateLegacy);
    const owner=record.sourceIdentity.projectId;let previous=null;
    for(let index=0;index<record.carrierHistory.length;index++){
      const entry=record.carrierHistory[index];
      if(!keys(entry,entryKeys)||entry.schema!==DECISION||entry.projectId!==owner||entry.recordProjectId!==owner&&!(index===0&&entry.recordProjectId===null)||typeof entry.sourceScene!=='string'||entry.sourceScene.includes('\0')||bytes(entry.sourceScene)>MAX_SCENE||typeof entry.beforeSha256!=='string'||!/^[a-f0-9]{64}$/.test(entry.beforeSha256))fail('足跡來源、版本或專案不完整。');
      bare(entry.before,index>0,validateLegacy);bare(entry.after,true,validateLegacy);
      if(entry.after.sourceIdentity.projectId!==owner||index&&entry.before.sourceIdentity.projectId!==owner)fail('足跡不得跨案或降回未知。');
      if(previous&&!equal(omit(previous,'name'),omit(entry.before,'name')))fail('沿革中斷。');
      if(['id','name','created_at'].some(k=>entry.before[k]!==entry.after[k]))fail('足跡不能改換模型身分。');
      const planned=allocate(entry.before,entry.selection,index);
      if(!equal(entry.carrierIds,planned.current)||!equal(entry.after.input.uses,planned.uses)||entry.after.carrierIdHighWater!==planned.high)fail('永久配號或使用清單與明選不符。');
      const allowed=['carrierId','role','kind','id','incarnation','currentIncarnation','confirmed','status','definitionChanged','valueChanged'];
      const optional=['fieldId','uncovered','definitionPin','previousDefinitionPin','decision'];
      if(!Array.isArray(entry.comparison)||entry.comparison.length!==planned.current.length)fail('比較缺少舊列或被刪列。');
      for(let i=0;i<entry.comparison.length;i++){
        const row=entry.comparison[i];
        if(!keys(row,allowed,optional)||row.carrierId!==planned.current[i]||row.role!=='use'||row.kind!=='placement'||row.id!==entry.before.input.uses[i].placement_id||row.confirmed!==false||!['unknown','continuous','absent','replaced','conflict'].includes(row.status)||![true,false,null].includes(row.definitionChanged)||![true,false,null].includes(row.valueChanged)||row.currentIncarnation!==null&&!mark(row.currentIncarnation))fail('舊比較的具型別欄位不完整。');
      }
      previous=entry.after;
    }
    if(!equal(omit(previous,'name'),omit(record,'name','carrierHistory')))fail('現行模型不等於最後後像。');
    return record;
  }
  async function verifyHashes(record,sha){
    for(let index=0;index<record.carrierHistory.length;index++){
      const entry=record.carrierHistory[index],before=copy(entry.before);
      if(index)before.carrierHistory=copy(record.carrierHistory.slice(0,index));
      if(await sha(new TextEncoder().encode(canonical(before)))!==entry.beforeSha256)fail('包含既有沿革的完整前像 SHA-256 不符。');
    }
    return record;
  }
  return Object.freeze({SCHEMA,CAPABILITIES,geometryRecord,validate,verifyHashes});
});
