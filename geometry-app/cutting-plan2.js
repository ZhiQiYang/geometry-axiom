/* H: cutting-plan/2 serialization and the fixed woodworking policy.
 * Native receipts are obtained and revalidated by the CLI reader session;
 * this pure adapter is also the deterministic planning test seam. */
'use strict';
const Settings=require('../geometry-web/cutting-settings.js');
const Schedule=require('../geometry-web/timber-schedule.js');
const Takeoff=require('../geometry-web/timber-takeoff.js');
const Policy=require('./application.js').cutting;
const copy=value=>JSON.parse(JSON.stringify(value));
const hash=value=>typeof value==='string'&&/^[a-f0-9]{64}$/.test(value);
const positive=value=>Number.isSafeInteger(value)&&value>0&&value<=4294967295;
const fail=(code,detail)=>{throw Object.assign(Error(code+'：'+detail),{code});};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

// A piece has one physical demand and all explicitly declared representations.
// Source identity includes both typed roots and their current K3 incarnations.
function trace(piece,seenAliases,seenSources,seenWorlds){
 if(!positive(piece.itemKey)||!Array.isArray(piece.aliases)||!piece.aliases.length||!Array.isArray(piece.representative))
  fail('TAKEOFF_PLAN_TRACE','件 key、代表或完整表示清單缺失。');
 let representative=false,source=null,content=null;
 for(const alias of piece.aliases){
  const {sourceFingerprint,...member}=alias;
  Takeoff.bounded(member);Takeoff.validateMember(member,member);
  if(!hash(sourceFingerprint)||!member.projectScope||!member.scenario||member.placement.id!==piece.surface)
   fail('TAKEOFF_PLAN_TRACE','表示來源指紋或放置面不一致。');
  seenWorlds.add(JSON.stringify([member.projectScope,member.scenario]));
  if(seenWorlds.size!==1)fail('TAKEOFF_PLAN_TRACE','同份方案的表示必須屬於同一專案及方案。');
  const pins=JSON.stringify([member.definitionPin.timber,member.definitionPin.placement,member.effectivePin.timber,member.effectivePin.placement]);
  if(content!==null&&content!==pins)fail('TAKEOFF_PLAN_TRACE','同件表示的定義或有效值指紋不同。');content=pins;
  const tuple=Takeoff.tupleOf(member),key=JSON.stringify(tuple);
  if(seenAliases.has(key))fail('TAKEOFF_PLAN_TRACE','表示重複。');seenAliases.add(key);
  if(same(tuple,piece.representative))representative=true;
  const identity=JSON.stringify([member.projectScope,member.scenario,member.timber.kind,member.timber.id,member.timber.mark,
   member.placement.kind,member.placement.id,member.placement.mark]);
  if(source!==null&&source!==identity)fail('TAKEOFF_PLAN_TRACE','同件的完整來源身分不同。');source=identity;
 }
 if(!representative||seenSources.has(source))fail('TAKEOFF_PLAN_TRACE','代表不屬於本件或不同件重複使用來源。');
 seenSources.add(source);
}
async function evaluate(read,settings){
 Settings.validate(settings);
 if(read?.schema!=='timber-takeoff-read/1'||!['EMPTY','COMPLETE','INVALID','UNSUPPORTED','INCOMPLETE'].includes(read.status)||!Array.isArray(read.diagnostics))
  fail('TAKEOFF_READ_INVALID','計量來源讀取格式不合法。');
 const plan={schema:'cutting-plan/2',status:read.status,diagnostics:copy(read.diagnostics),label:'本次找到的方案',units:'mm',
  takeoffFingerprint:read.attachmentFingerprint??null,sourceReadsFingerprint:read.sourceReadsFingerprint??null,
  settingsFingerprint:await Settings.fingerprint(settings),groups:[]};
 if(read.status!=='COMPLETE')return plan;
 if(!hash(plan.takeoffFingerprint)||!hash(plan.sourceReadsFingerprint)||!Array.isArray(read.items)||!read.items.length||read.items.length!==read.itemCount||read.diagnostics.length)
  fail('TAKEOFF_READ_INVALID','完整計量來源缺少證據或件數不符。');
 const aliases=new Set(),sources=new Set(),worlds=new Set(),byKey=new Map();
 for(const item of read.items){
  if(byKey.has(item.itemKey)||!item.nativeRow||item.nativeRow.L!==item.L||item.nativeRow.A!==item.A||item.nativeRow.B!==item.B)
   fail('TAKEOFF_READ_INVALID','來源件重複或原生尺寸不符。');
  trace({...item,surface:item.nativeRow.surface},aliases,sources,worlds);byKey.set(item.itemKey,item);
 }
 plan.status='EMPTY';
 Policy.evaluateItems(read.items.map(item=>({...copy(item.nativeRow),itemKey:item.itemKey})),settings,plan);
 if(plan.status==='COMPLETE'){
  for(const group of plan.groups)for(const stock of group.stocks)for(const piece of stock.pieces){
   const item=byKey.get(piece.itemKey);piece.representative=copy(item.representative);piece.aliases=copy(item.aliases);
  }
  verify(plan,read.items.map(item=>item.itemKey));
 }
 return plan;
}
function verify(plan,expectedKeys=null){
 if(plan?.schema!=='cutting-plan/2'||plan.status!=='COMPLETE'||plan.units!=='mm'||!hash(plan.takeoffFingerprint)||
  !hash(plan.sourceReadsFingerprint)||!hash(plan.settingsFingerprint)||!Array.isArray(plan.diagnostics)||plan.diagnostics.length||!Array.isArray(plan.groups))
  fail('TAKEOFF_PLAN_INVALID','只有證據完整的 COMPLETE /2 方案可以驗證或匯出。');
 Policy.verifyItems(plan,expectedKeys);
 const aliases=new Set(),sources=new Set(),worlds=new Set();
 for(const group of plan.groups)for(const stock of group.stocks)for(const piece of stock.pieces)trace(piece,aliases,sources,worlds);
 if(!sources.size)fail('TAKEOFF_PLAN_INVALID','COMPLETE 方案缺少需求件。');
 return true;
}
function csv(plan){
 verify(plan);
 const lines=[['row_kind','schema','units','plan_status','plan_label','takeoff_fingerprint','source_reads_fingerprint','settings_fingerprint',
  'stock_type_key','stock_type_name','section_mm','material_id','material_version','material_fingerprint','stock_label','stock_length_mm',
  'head_trim_mm','tail_trim_mm','kerf_mm','seq','itemKey','surface_id','finished_length_mm','allowance_mm','cut_length_mm','start_mm','end_mm',
  'representative','aliases','tail_kind','tail_consumed_mm','cuts','leftover_mm','leftover_usable_mm','leftover_class']];
 for(const group of plan.groups){const type=group.stockType;for(const stock of group.stocks){
  const common=[plan.schema,plan.units,plan.status,plan.label,plan.takeoffFingerprint,plan.sourceReadsFingerprint,plan.settingsFingerprint,
   type.key,type.name,type.section.join('x'),type.material?.id,type.material?.version,type.material?.fingerprint,stock.label,stock.length,
   stock.headTrim,stock.tailTrim,group.kerf];
  for(const piece of stock.pieces)lines.push(['piece',...common,piece.seq,piece.itemKey,piece.surface,piece.L,piece.allowance,piece.C,piece.start,piece.end,
   JSON.stringify(piece.representative),JSON.stringify(piece.aliases),'','','','','','']);
  lines.push(['end',...common,'','','','','','','','','','',stock.tail.kind,stock.tail.consumed,stock.cuts,
   stock.leftover?.length,stock.leftover?.usable,stock.leftover?.class]);
 }}
 return '\ufeff'+lines.map(line=>line.map(Schedule.csvCell).join(',')).join('\r\n')+'\r\n';
}
module.exports=Object.freeze({evaluate,verify,csv});
