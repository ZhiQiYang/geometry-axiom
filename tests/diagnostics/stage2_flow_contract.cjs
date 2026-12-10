'use strict';

// H7 的獨立讀取裁判。只比原生回覆／同次操作留下的身分與匯出，
// 不呼叫產品 CuttingPlan.verify、不合成場景、不重做骨架推導。
// CSV 契約：geometry-web/cutting-plan.js；加工語義：D47、D50、I60、R48–R50。
const uint = n => Number.isSafeInteger(n) && n >= 0 && n <= 4294967295;
const mm = (n, min = 0) => Number.isSafeInteger(n) && n >= min && n <= 100000000;
const fingerprint = s => typeof s === 'string' && /^[a-f0-9]{64}$/.test(s);
const vec = p => Array.isArray(p) && p.length === 3 && p.every(Number.isSafeInteger);
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const fail = (code,detail='') => { throw Object.assign(new Error(code+(detail?': '+detail:'')),{code}); };
const demand = (condition,code,detail) => { if (!condition) fail(code,detail); };
const result = errors => ({ok:errors.length===0,errors});

function nativeRows(references) {
  demand(references?.ok === true && fingerprint(references.sourceFingerprint) && Array.isArray(references.timbers),'H7_NATIVE_REFERENCES');
  const seen = new Set(), rows = [];
  for (const timber of references.timbers) {
    demand(uint(timber?.id),'H7_NATIVE_ID');
    demand(!seen.has(timber.id),'H7_NATIVE_DUPLICATE_ID',String(timber.id));
    seen.add(timber.id);
    const g=timber.geometry;
    demand(g && uint(g.surface) && [g.A,g.B,g.length].every(n=>mm(n,1)) && vec(g.origin) &&
      Array.isArray(g.axes) && g.axes.length===3 && g.axes.every(axis=>vec(axis) && axis.reduce((s,v)=>s+Math.abs(v),0)===1) &&
      g.axes.every((axis,i)=>g.axes.every((other,j)=>i===j || axis.reduce((sum,v,k)=>sum+v*other[k],0)===0)), 'H7_NATIVE_GEOMETRY',String(timber.id));
    // 僅驗讀取端點；L 直接取原生值，不從圖面、料單或尺寸重算。
    const finish=g.origin.map((value,i)=>value+g.axes[0][i]*g.length);
    demand(vec(finish),'H7_NATIVE_ENDPOINT_RANGE',String(timber.id));
    rows.push({id:timber.id,surface:g.surface,A:g.A,B:g.B,L:g.length,origin:[...g.origin],finish});
  }
  return rows.sort((a,b)=>a.id-b.id);
}

function memberMap(rows) {
  demand(Array.isArray(rows),'H7_MEMBERS_ARRAY');
  const map=new Map();
  for(const row of rows) {
    demand(row && uint(row.id) && uint(row.surface) && [row.A,row.B,row.L].every(n=>mm(n,1)) && vec(row.origin) && vec(row.finish),'H7_MEMBERS_INVALID');
    demand(!map.has(row.id),'H7_MEMBERS_DUPLICATE',String(row.id));
    map.set(row.id,row);
  }
  return map;
}

function sameMembers(expected,actual) {
  const errors=[];
  try {
    const before=memberMap(expected),after=memberMap(actual);
    for(const [id,row] of before) {
      const next=after.get(id);
      if(!next) errors.push('H7_MEMBERS_MISSING: '+id);
      else if(['surface','A','B','L','origin','finish'].some(key=>!same(row[key],next[key]))) errors.push('H7_MEMBERS_CHANGED: '+id);
    }
    for(const id of after.keys()) if(!before.has(id)) errors.push('H7_MEMBERS_FOREIGN: '+id);
  } catch(error) { errors.push(error.message); }
  return result(errors);
}

function lineageMap(value) {
  demand(value && typeof value.projectId==='string' && value.projectId.length>0 && Array.isArray(value.sourceIds) &&
    value.sourceIds.every(id=>typeof id==='string' && id.length>0) && new Set(value.sourceIds).size===value.sourceIds.length &&
    Array.isArray(value.rooms),'H7_LINEAGE_INVALID');
  const keys=new Map(),ids=new Set(),bids=new Set();
  for(const room of value.rooms) {
    demand(room && typeof room.key==='string' && room.key.length>0 && typeof room.id==='string' && room.id.length>0 &&
      uint(room.bid) && Object.hasOwn(room,'pin') && room.pin!==undefined,'H7_LINEAGE_ROOM');
    demand(!keys.has(room.key) && !ids.has(room.id) && !bids.has(room.bid),'H7_LINEAGE_DUPLICATE');
    keys.set(room.key,room);ids.add(room.id);bids.add(room.bid);
  }
  return keys;
}

function continues(before,after) {
  const errors=[];
  try {
    const oldRooms=lineageMap(before),newRooms=lineageMap(after);
    if(before.projectId!==after.projectId) errors.push('H7_LINEAGE_PROJECT');
    if(!same([...before.sourceIds].sort(),[...after.sourceIds].sort())) errors.push('H7_LINEAGE_SOURCES');
    for(const [key,room] of oldRooms) {
      const next=newRooms.get(key);
      if(!next || ['id','bid','pin'].some(field=>!same(room[field],next[field]))) errors.push('H7_LINEAGE_CHANGED_ROOM: '+key);
    }
  } catch(error) { errors.push(error.message); }
  return result(errors);
}

function parseCSV(text) {
  demand(typeof text==='string','H7_CSV_TEXT');
  if(text.charCodeAt(0)===0xfeff) text=text.slice(1);
  if(text==='') return [];
  const rows=[];let row=[],field='',state='plain',started=false;
  const finishField=()=>{row.push(field);field='';state='plain';started=false;};
  const finishRow=()=>{finishField();rows.push(row);row=[];};
  for(let i=0;i<text.length;i++) {
    const ch=text[i];
    if(state==='quoted') {
      if(ch==='"') { if(text[i+1]==='"'){field+='"';i++;} else state='closed'; }
      else field+=ch;
      continue;
    }
    if(ch===',') { finishField();continue; }
    if(ch==='\r'||ch==='\n') { if(ch==='\r'&&text[i+1]==='\n')i++;finishRow();continue; }
    if(state==='closed') fail('H7_CSV_QUOTE','引號結束後只有欄位或列分隔符。');
    if(ch==='"') { demand(!started && field==='','H7_CSV_QUOTE');state='quoted';started=true; }
    else { field+=ch;started=true; }
  }
  demand(state!=='quoted','H7_CSV_TRUNCATED','引號欄位未結束。');
  if(started || state==='closed' || row.length || field.length) finishRow();
  return rows;
}

const CSV_HEADER=['row_kind','plan_status','plan_label','world_fingerprint','settings_fingerprint','stock_type_key','stock_type_name','section_mm','material_id','material_version','material_fingerprint','stock_label','stock_length_mm','head_trim_mm','tail_trim_mm','kerf_mm','seq','timber_id','surface_id','finished_length_mm','allowance_mm','cut_length_mm','start_mm','end_mm','tail_kind','tail_consumed_mm','cuts','leftover_mm','leftover_usable_mm','leftover_class'];
const numeric=(text,min=0,max=100000000)=>typeof text==='string' && /^(0|[1-9][0-9]*)$/.test(text) && Number.isSafeInteger(Number(text)) && Number(text)>=min && Number(text)<=max;
const sectionKey=section=>[...section].sort((a,b)=>a-b).join('x');
// Schedule.csvCell 為公式樣式文字加單引號；這只供顯示字串的格式檢查，
// 不改任何原生 id、尺寸或指紋，也不據此推定材料來源。
const unprotect=text=>text.startsWith("'")&&/^[\s\u0000-\u001f]*[=+\-@]/u.test(text.slice(1))?text.slice(1):text;

function verifyPurchase(csv,rows,expectedFingerprint) {
  const errors=[],pieces=[],stocks=[],totals={stockLength:0,finishedLength:0,allowance:0,cutLength:0,headTrim:0,interiorKerf:0,tailConsumed:0,leftover:0,leftoverUsable:0,cuts:0};
  const expected=typeof expectedFingerprint==='string'?{worldFingerprint:expectedFingerprint}:expectedFingerprint||{};
  const hasMin=Object.hasOwn(expected,'minRemnant');
  const coverage={nativeIdentity:true,perStockConservation:true,settingsFingerprintPinned:fingerprint(expected.settingsFingerprint),leftoverClassification:hasMin,
    materialTerminals:false,requestFreshness:false};
  // CSV 不帶材料末端、context／revision／scope。runner 另存原生與 UI 設定核對；
  // 缺 minRemnant 時只驗可用長度，不猜留用閾值，也不將該項覆蓋標成通過。
  let newStockCount=0;
  const report=(code,detail='')=>errors.push(code+(detail?': '+detail:''));
  const final=()=>({ok:errors.length===0,errors,totals,newStockCount,pieces,stocks,coverage});
  if(!fingerprint(expected.worldFingerprint)) report('H7_PURCHASE_WORLD_FINGERPRINT','缺已核對來源指紋');
  if(Object.hasOwn(expected,'settingsFingerprint')&&!fingerprint(expected.settingsFingerprint)) report('H7_PURCHASE_SETTINGS_FINGERPRINT','無效的設定指紋');
  if(hasMin&&!mm(expected.minRemnant,1)) report('H7_PURCHASE_MIN_REMNANT');
  let native,table;
  try { native=memberMap(rows);table=parseCSV(csv); }
  catch(error) { report(error.code||'H7_PURCHASE_INPUT',error.message);return final(); }
  if(!table.length||!same(table[0],CSV_HEADER)) { report('H7_PURCHASE_HEADER');return final(); }
  if(table.length<2||native.size===0) report('H7_PURCHASE_EMPTY');
  const observed=new Set(),containers=new Map(),groups=new Map(),newNumbers=new Map();
  let active=null,lastKey=0,settingsPin=null,kerfPin=null,allowancePin=null;
  for(let i=1;i<table.length;i++) {
    const raw=table[i],where='CSV 第 '+(i+1)+' 列';
    if(raw.length!==CSV_HEADER.length) { report('H7_PURCHASE_COLUMNS',where);continue; }
    const r=Object.fromEntries(CSV_HEADER.map((key,j)=>[key,raw[j]]));
    if(r.plan_status!=='COMPLETE') report('H7_PURCHASE_COMPLETE',where);
    if(r.plan_label!=='本次找到的方案') report('H7_PURCHASE_PLAN_LABEL',where);
    if(r.world_fingerprint!==expected.worldFingerprint||!fingerprint(r.world_fingerprint)) report('H7_PURCHASE_WORLD_FINGERPRINT',where);
    settingsPin??=r.settings_fingerprint;
    if(!fingerprint(r.settings_fingerprint)||r.settings_fingerprint!==settingsPin||expected.settingsFingerprint&&r.settings_fingerprint!==expected.settingsFingerprint) report('H7_PURCHASE_SETTINGS_FINGERPRINT',where);
    const dims=r.section_mm.split('x');
    if(!numeric(r.stock_type_key,1,4294967295)||dims.length!==2||!dims.every(d=>numeric(d,1))||
      !r.stock_type_name||Buffer.byteLength(unprotect(r.stock_type_name),'utf8')>96||
      !numeric(r.stock_length_mm,1)||!numeric(r.head_trim_mm)||!numeric(r.tail_trim_mm)||!numeric(r.kerf_mm,1)) {
      report('H7_PURCHASE_STOCK',where);continue;
    }
    const key=Number(r.stock_type_key),length=Number(r.stock_length_mm),head=Number(r.head_trim_mm),tail=Number(r.tail_trim_mm),kerf=Number(r.kerf_mm),section=dims.map(Number);
    const isNew=/^S[1-9][0-9]*-N[1-9][0-9]*$/.test(r.stock_label),isRemnant=/^R[1-9][0-9]*$/.test(r.stock_label);
    if(length-head-tail<1||!isNew&&!isRemnant||isNew&&(Number(r.stock_label.split('-')[0].slice(1))!==key||head!==tail)) report('H7_PURCHASE_STOCK',where);
    const material=[r.material_id,r.material_version,r.material_fingerprint];
    if(!material.every(v=>v==='') && !(/^[A-Za-z0-9_-]{1,64}$/.test(unprotect(material[0]))&&numeric(material[1],1,4294967295)&&fingerprint(material[2]))) report('H7_PURCHASE_MATERIAL',where);
    kerfPin??=kerf;if(kerf!==kerfPin) report('H7_PURCHASE_KERF',where);
    const groupIdentity=[r.stock_type_name,sectionKey(section),...material];
    if(groups.has(key)&&!same(groups.get(key),groupIdentity)) report('H7_PURCHASE_STOCK_TYPE',where);
    groups.set(key,groupIdentity);
    let stock=containers.get(r.stock_label);
    if(!stock) {
      if(active&&!active.closed) report('H7_PURCHASE_END_ROW',active.label);
      if(key<lastKey) report('H7_PURCHASE_ORDER',where);lastKey=key;
      stock={label:r.stock_label,key,length,headTrim:head,tailTrim:tail,kerf,section,new:isNew,pieces:[],end:null,closed:false,common:raw.slice(1,16)};
      containers.set(stock.label,stock);stocks.push(stock);active=stock;
      if(isNew) {
        const number=Number(r.stock_label.split('-N')[1]),previous=newNumbers.get(key)||0;
        if(number!==previous+1) report('H7_PURCHASE_STOCK_LABEL',where);
        newNumbers.set(key,number);newStockCount++;
      }
    } else if(active!==stock||stock.closed) report('H7_PURCHASE_STOCK_ORDER',where);
    if(!same(stock.common,raw.slice(1,16))) report('H7_PURCHASE_STOCK_COMMON',where);
    if(r.row_kind==='piece') {
      if(raw.slice(24).some(value=>value!=='')) report('H7_PURCHASE_PIECE_FIELDS',where);
      const fields=['seq','timber_id','surface_id','finished_length_mm','allowance_mm','cut_length_mm','start_mm','end_mm'];
      if(!fields.every(field=>numeric(r[field],['seq','finished_length_mm','cut_length_mm'].includes(field)?1:0,['timber_id','surface_id'].includes(field)?4294967295:100000000))) { report('H7_PURCHASE_PIECE',where);continue; }
      const p={seq:Number(r.seq),id:Number(r.timber_id),surface:Number(r.surface_id),L:Number(r.finished_length_mm),allowance:Number(r.allowance_mm),C:Number(r.cut_length_mm),start:Number(r.start_mm),end:Number(r.end_mm),stock:stock.label};
      if(observed.has(p.id)) report('H7_PURCHASE_DUPLICATE_ID',String(p.id));observed.add(p.id);
      const nativeRow=native.get(p.id);
      if(!nativeRow||p.surface!==nativeRow.surface||p.L!==nativeRow.L||sectionKey(section)!==sectionKey([nativeRow.A,nativeRow.B])) report('H7_PURCHASE_NATIVE_ROW',String(p.id));
      if(p.C!==p.L+p.allowance||p.end-p.start!==p.C) report('H7_PURCHASE_CUT_LENGTH',String(p.id));
      allowancePin??=p.allowance;if(p.allowance!==allowancePin) report('H7_PURCHASE_ALLOWANCE',String(p.id));
      const previous=stock.pieces.at(-1);
      if(p.seq!==stock.pieces.length+1||p.start!==(previous?previous.end+stock.kerf:stock.headTrim)||p.end>stock.length-stock.tailTrim||p.start<stock.headTrim) report('H7_PURCHASE_POSITION',String(p.id));
      if(previous&&(p.C>previous.C||p.C===previous.C&&p.id<previous.id)) report('H7_PURCHASE_ORDER',String(p.id));
      stock.pieces.push(p);pieces.push(p);
    } else if(r.row_kind==='end') {
      if(raw.slice(16,24).some(value=>value!=='')) report('H7_PURCHASE_END_FIELDS',where);
      if(stock.end) report('H7_PURCHASE_END_ROW',where);
      stock.end=r;stock.closed=true;
    } else report('H7_PURCHASE_ROW_KIND',where);
  }
  for(const id of native.keys()) if(!observed.has(id)) report('H7_PURCHASE_MISSING_ID',String(id));
  for(const stock of stocks) {
    if(!stock.end||!stock.pieces.length) { report('H7_PURCHASE_END_ROW',stock.label);continue; }
    const end=stock.end,y=stock.pieces.at(-1).end,atTrim=y===stock.length-stock.tailTrim;
    const kind=atTrim?(stock.tailTrim?'trim':'none'):'separate';
    const consumed=atTrim?stock.tailTrim:Math.min(stock.kerf,stock.length-y);
    const cuts=(stock.headTrim>0?1:0)+stock.pieces.length-1+(atTrim?(stock.tailTrim>0?1:0):1);
    const leftover=stock.length-y-consumed,usable=Math.max(0,leftover-stock.tailTrim);
    if(end.tail_kind!==kind||!numeric(end.tail_consumed_mm)||Number(end.tail_consumed_mm)!==consumed||!numeric(end.cuts)||Number(end.cuts)!==cuts) report('H7_PURCHASE_TAIL',stock.label);
    const blank=[end.leftover_mm,end.leftover_usable_mm,end.leftover_class].every(value=>value==='');
    if(leftover<0||leftover===0&&!blank||leftover>0&&(!numeric(end.leftover_mm,1)||Number(end.leftover_mm)!==leftover||!numeric(end.leftover_usable_mm)||Number(end.leftover_usable_mm)!==usable||!['reusable','waste'].includes(end.leftover_class))) report('H7_PURCHASE_LEFTOVER',stock.label);
    if(leftover>0&&hasMin&&mm(expected.minRemnant,1)&&end.leftover_class!==(usable>=expected.minRemnant?'reusable':'waste')) report('H7_PURCHASE_LEFTOVER_CLASS',stock.label);
    const cutLength=stock.pieces.reduce((sum,p)=>sum+p.C,0),finishedLength=stock.pieces.reduce((sum,p)=>sum+p.L,0),allowance=stock.pieces.reduce((sum,p)=>sum+p.allowance,0),interior=(stock.pieces.length-1)*stock.kerf;
    if(stock.length!==stock.headTrim+cutLength+interior+consumed+(blank?0:Number(end.leftover_mm))) report('H7_PURCHASE_CONSERVATION',stock.label);
    Object.assign(stock,{tail:{kind,consumed},cuts,leftover,leftoverUsable:usable});delete stock.common;
    const values={stockLength:stock.length,finishedLength,allowance,cutLength,headTrim:stock.headTrim,interiorKerf:interior,tailConsumed:consumed,leftover,leftoverUsable:usable,cuts};
    for(const key of Object.keys(totals)) { totals[key]+=values[key];if(!Number.isSafeInteger(totals[key])) report('H7_PURCHASE_TOTAL_RANGE',key); }
  }
  return final();
}

module.exports={nativeRows,sameMembers,continues,parseCSV,verifyPurchase};
