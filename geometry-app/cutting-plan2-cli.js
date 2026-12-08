/* H: read-only native CLI. Input declarations are never saved or upgraded. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),{spawn}=require('node:child_process'),{randomUUID}=require('node:crypto');
const Project=require('../geometry-web/project-store.js'),Takeoff=require('../geometry-web/timber-takeoff.js');
const Native=require('../geometry-web/timber-takeoff-native.js'),Legacy=require('../geometry-web/cutting-plan.js');
const Plan=require('./cutting-plan2.js'),Settings=require('../geometry-web/cutting-settings.js');
const Schedule=require('../geometry-web/timber-supports.js')(require('../geometry-web/timber-schedule.js'));
const zip=require('../geometry-web/vendor/fflate/umd/index.js');
const ROOT=path.resolve(__dirname,'..'),MAX_INPUT=9*1024*1024,MAX_REPLY=16*1024*1024;
const CAPABILITIES=Object.freeze(['cutting-plan/1','cutting-plan/2','timber-takeoff-sets/1']);
const fail=(code,message,detail=null)=>{throw Object.assign(Error(message),{code,detail});};
const exact=(value,required,optional=[])=>value&&typeof value==='object'&&!Array.isArray(value)&&
 required.every(key=>Object.hasOwn(value,key))&&Object.keys(value).every(key=>required.includes(key)||optional.includes(key));

function options(argv){
 const action=argv.shift();
 if(!['capabilities','inspect','solve','csv'].includes(action))fail('TAKEOFF_CLI_ARGUMENT','使用 capabilities、inspect、solve 或 csv。');
 const result={action};
 while(argv.length){
  const flag=argv.shift(),name={'--input':'input','--project':'project','--bridge':'bridge','--base':'base','--output':'output'}[flag];
  if(!name||Object.hasOwn(result,name)||!argv.length)fail('TAKEOFF_CLI_ARGUMENT','參數未知、重複或缺少值。');
  result[name]=argv.shift();
 }
 if(action==='capabilities'&&Object.keys(result).length!==1||action!=='capabilities'&&!result.input||result.output&&action!=='csv')
  fail('TAKEOFF_CLI_ARGUMENT','求值需要 --input；--output 僅用於 CSV。');
 return result;
}

function pinnedFile(filename,limit){
 const absolute=path.resolve(filename);let stat,bytes;
 try{stat=fs.statSync(absolute,{bigint:true});}
 catch(error){fail('TAKEOFF_INPUT_UNREADABLE','無法讀取請求或專案檔。',{ioCode:error.code});}
 if(!stat.isFile()||stat.size>BigInt(limit))fail('CAPACITY','輸入檔不是普通檔案或超過容量。');
 try{bytes=fs.readFileSync(absolute);}
 catch(error){fail('TAKEOFF_INPUT_UNREADABLE','無法讀取請求或專案檔。',{ioCode:error.code});}
 if(bytes.length>limit)fail('CAPACITY','輸入檔超過容量。');
 const current=()=>{
  const now=fs.statSync(absolute,{bigint:true});
  return ['dev','ino','size','mtimeNs','ctimeNs'].every(key=>now[key]===stat[key])&&fs.readFileSync(absolute).equals(bytes);
 };
 return {absolute,bytes,current,identity:stat};
}

function requestJSON(bytes){
 let request;
 try{request=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));}
 catch{fail('TAKEOFF_REQUEST_INVALID','請求必須為完整 UTF-8 JSON。');}
 Project.Features.jsonBytes(request,MAX_INPUT);
 if(!exact(request,['schema','owner'],['scene','models','settings','takeoff','scopes'])||request.schema!=='cutting-plan2-request/1'||
    !exact(request.owner,['id','scenario','revision'])||!([request.owner.id,request.owner.scenario].every(value=>typeof value==='string'&&value.length>0&&value.length<=100))||
    !Number.isSafeInteger(request.owner.revision)||request.owner.revision<0)
  fail('TAKEOFF_REQUEST_INVALID','請求必須明示專案、方案及 revision，不接受推導方案或執行期 token。');
 return request;
}

async function acquire(options,pins){
 const input=pinnedFile(options.input,MAX_INPUT);pins.push(input);
 const request=requestJSON(input.bytes);
 if(options.project){
  if(['scene','models','takeoff'].some(key=>Object.hasOwn(request,key)))
   fail('TAKEOFF_REQUEST_INVALID','讀取專案時，場景、模型與計量附件必須來自所選保存方案。');
  const archive=pinnedFile(options.project,256*1024*1024);pins.push(archive);
  const loaded=await Project.unpack(new Uint8Array(archive.bytes),zip);
  let manifest=loaded.manifest,scene=loaded.scene;
  if(manifest.scenarioCatalog){
   const selected=manifest.scenarioCatalog.scenarios.find(row=>row.scenarioId===request.owner.scenario);
   if(!selected)fail('TAKEOFF_CONTEXT_OUTSIDE_SCOPE','所選方案不存在於保存的方案快照。');
   manifest=selected.snapshot.projectManifest;scene=selected.snapshot.worldScene;
  }
  if(manifest.projectId!==request.owner.id)fail('TAKEOFF_CONTEXT_OUTSIDE_SCOPE','所選專案與請求的專案身分不同。');
  const takeoff=manifest.featureAttachments?.records.find(row=>row.kind===Takeoff.KIND)?.value;
  if(!loaded.manifest.scenarioCatalog&&request.owner.scenario!==(takeoff?.scenario||'main'))
   fail('TAKEOFF_CONTEXT_OUTSIDE_SCOPE','沒有方案目錄的專案僅能讀取其目前保存方案。');
  request.scene=scene;request.models=manifest.models||[];
  if(takeoff)request.takeoff=takeoff;
  if(!Object.hasOwn(request,'settings'))request.settings=manifest.featureAttachments?.records.find(row=>row.kind===Settings.KIND)?.value;
 }
 if(typeof request.scene!=='string'||!Array.isArray(request.models)||request.models.length>64||!request.settings)
  fail('TAKEOFF_REQUEST_INVALID','請提供完整場景、模型清單與裁切設定。');
 if(Object.hasOwn(request,'takeoff')&&Object.hasOwn(request,'scopes'))
  fail('TAKEOFF_REQUEST_INVALID','一次請求只能明選計量集合或舊版範圍。');
 Settings.validate(request.settings);
 if(!Object.hasOwn(request,'takeoff')&&(options.action==='inspect'||!Array.isArray(request.scopes)))
  fail('TAKEOFF_REQUEST_INVALID','舊檔不會自動產生計量集合；求 /1 方案須明示 scopes。');
 return request;
}

function actor(options){
 const args=['-B',path.join(__dirname,'takeoff_native.py')];
 for(const key of ['bridge','base'])if(options[key])args.push('--'+key,options[key]);
 const child=spawn(process.env.PYTHON||'python',args,{cwd:ROOT,stdio:['pipe','pipe','pipe'],detached:process.platform!=='win32'});
 const pending=new Map();let next=0,buffer=Buffer.alloc(0),errors=Buffer.alloc(0),dead=false;
 let resolveExit;const exited=new Promise(resolve=>resolveExit=resolve);
 const errorOf=(code,message,detail=null)=>Object.assign(Error(message),{code,detail});
 const rejectAll=error=>{for(const item of pending.values()){clearTimeout(item.timer);item.reject(error);}pending.clear();};
 const stop=()=>{if(!dead)try{if(process.platform==='win32')child.kill('SIGKILL');else process.kill(-child.pid,'SIGKILL');}catch{}};
 child.on('error',error=>{dead=true;rejectAll(errorOf('NATIVE_CAPABILITY',error.message));resolveExit();});
 child.on('exit',(code,signal)=>{dead=true;rejectAll(errorOf('TAKEOFF_NATIVE_READ_FAILED','原生讀取程序提前結束。',
  {code,signal,stderr:errors.toString('utf8')}));resolveExit();});
 child.stderr.on('data',chunk=>{if(errors.length+chunk.length>65536){rejectAll(errorOf('CAPACITY','原生錯誤輸出超過容量。'));stop();}
  else errors=Buffer.concat([errors,chunk]);});
 child.stdout.on('data',chunk=>{
  if(buffer.length+chunk.length>MAX_REPLY){rejectAll(errorOf('CAPACITY','原生回覆超過容量。'));stop();return;}
  buffer=Buffer.concat([buffer,chunk]);
  let at;
  while((at=buffer.indexOf(10))>=0){
   const line=buffer.subarray(0,at);buffer=buffer.subarray(at+1);let reply;
   try{reply=JSON.parse(line.toString('utf8'));}catch{rejectAll(errorOf('TAKEOFF_NATIVE_READ_FAILED','原生回覆不是完整 JSON。'));stop();return;}
   const item=pending.get(reply.id);if(!item){rejectAll(errorOf('TAKEOFF_NATIVE_READ_FAILED','原生回覆無對應請求。'));stop();return;}
   pending.delete(reply.id);clearTimeout(item.timer);
   if(reply.ok===true)item.resolve(reply.result);
   else item.reject(Object.assign(Error(reply.error?.message||'原生讀取失敗。'),reply.error||{code:'TAKEOFF_NATIVE_READ_FAILED'}));
  }
 });
 function call(op,values={},signal){
  if(dead||signal?.aborted)return Promise.reject(errorOf('TAKEOFF_READ_STALE','讀取已取消或關閉。'));
  return new Promise((resolve,reject)=>{
   const id=++next,timer=setTimeout(()=>{pending.delete(id);reject(errorOf('TAKEOFF_NATIVE_READ_FAILED','原生讀取逾時。'));stop();},90000);
   pending.set(id,{resolve,reject,timer});
   const wire=JSON.stringify({id,op,...values})+'\n';
   if(Buffer.byteLength(wire)>MAX_INPUT){pending.delete(id);clearTimeout(timer);reject(errorOf('CAPACITY','原生請求超過容量。'));return;}
   child.stdin.write(wire,error=>{if(error){const item=pending.get(id);if(item){pending.delete(id);clearTimeout(timer);reject(error);}}});
  });
 }
 return {call,async close(){if(!dead){try{await call('close');child.stdin.end();}catch{stop();}}
   await Promise.race([exited,new Promise(resolve=>{const timer=setTimeout(()=>{stop();resolve();},3000);exited.then(()=>clearTimeout(timer));})]);},stop};
}

function checkPins(pins){
 try{if(pins.every(pin=>pin.current()))return;}catch{}
 fail('TAKEOFF_READ_STALE','輸入檔、專案或所選方案在讀取期間已替換、移除或變更。');
}

function emit(bytes,options,pins){
 if(!options.output){checkPins(pins);process.stdout.write(bytes);return;}
 const target=path.resolve(options.output);
 let existing=null;
 try{existing=fs.statSync(target,{bigint:true});}catch(error){if(error.code!=='ENOENT')fail('TAKEOFF_OUTPUT_FAILED','無法檢查 CSV 輸出路徑。',{ioCode:error.code});}
 if(pins.some(pin=>target===pin.absolute||existing&&existing.dev===pin.identity.dev&&existing.ino===pin.identity.ino))
  fail('TAKEOFF_OUTPUT_CONFLICT','輸出路徑不可覆寫來源專案或請求。');
 const temporary=path.join(path.dirname(target),'.'+path.basename(target)+'.'+randomUUID()+'.tmp');
 try{
  const fd=fs.openSync(temporary,'wx',0o600);
  try{fs.writeFileSync(fd,bytes);fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
  checkPins(pins);fs.renameSync(temporary,target);
 }catch(error){if(error.code==='TAKEOFF_READ_STALE')throw error;fail('TAKEOFF_OUTPUT_FAILED','CSV 原子寫入失敗。',{ioCode:error.code});}
 finally{try{fs.unlinkSync(temporary);}catch(error){if(error.code!=='ENOENT')fail('TAKEOFF_OUTPUT_FAILED','CSV 暫存清理失敗。',{ioCode:error.code});}}
}

async function main(argv){
 const opts=options([...argv]);
 if(opts.action==='capabilities'){process.stdout.write(JSON.stringify({schema:'cutting-plan-cli/1',capabilities:CAPABILITIES,
  limits:{requestBytes:MAX_INPUT,replyBytes:MAX_REPLY,sceneBytes:1024*1024,archiveBytes:256*1024*1024,modelRecords:64,takeoff:Takeoff.LIMITS}})+'\n');return;}
 const pins=[],request=await acquire(opts,pins),inputBytes=JSON.stringify(request),native=actor(opts);
 let bytes;
 try{
  await native.call('open',{scene:request.scene});
  if(request.takeoff){
   const owner={id:request.owner.id,models:request.models};
   const session=Native.createSession({context:()=>owner,stamp:()=>request.owner.revision,scenario:()=>request.owner.scenario,
    read:signal=>native.call('source',{},signal),readReferences:signal=>native.call('references',{},signal),
    readSnapshot:(scene,signal)=>native.call('snapshot',{scene},signal),replayModel:(record,signal)=>native.call('replay',{record},signal),
    project:Project,timberSchedule:Schedule});
   // CSV enters the same complete acquisition as solve; no saved plan is accepted.
   const read=await session.inspect(request.takeoff);
   const result=opts.action==='inspect'?read:await Plan.evaluate(read,request.settings);
   if((read.status==='COMPLETE'||read.status==='EMPTY')&&!session.valid(read))fail('TAKEOFF_READ_STALE','原生讀取授權已失效。');
   if(opts.action==='csv'){
    if(result.status!=='COMPLETE')fail('TAKEOFF_CSV_REQUIRES_COMPLETE','只有 COMPLETE 方案可以匯出 CSV。',{status:result.status,diagnostics:result.diagnostics});
    bytes=Plan.csv(result);
   }else bytes=JSON.stringify(result)+'\n';
   const last=await native.call('source');
   if(read.sourceReads?.live&&(last.sourceFingerprint!==read.sourceReads.live.sourceFingerprint||last.revision!==read.sourceReads.live.revision))
    fail('TAKEOFF_NATIVE_READ_CHANGED','輸出前的原生來源已改變。');
   if((read.status==='COMPLETE'||read.status==='EMPTY')&&!session.valid(read))fail('TAKEOFF_READ_STALE','輸出前的讀取授權已失效。');
  }else{
   const before=await native.call('source'),references=await native.call('references');
   const plan=await Legacy.evaluate(references,request.settings,{world:{kind:'live'},scopes:request.scopes});
   if(opts.action==='csv'){
    if(plan.status!=='COMPLETE')fail('TAKEOFF_CSV_REQUIRES_COMPLETE','只有 COMPLETE 方案可以匯出 CSV。',{status:plan.status,diagnostics:plan.diagnostics});
    bytes=Legacy.csv(plan);
   }else bytes=JSON.stringify(plan)+'\n';
   if(JSON.stringify(await native.call('source'))!==JSON.stringify(before))fail('TAKEOFF_NATIVE_READ_CHANGED','輸出前的原生來源已改變。');
  }
  if(JSON.stringify(request)!==inputBytes)fail('TAKEOFF_READ_STALE','請求、裁切設定或計量附件在求值期間已變更。');
 }finally{await native.close();}
 emit(bytes,opts,pins);
}
if(!module.parent)main(process.argv.slice(2)).catch(error=>{
 process.stderr.write(JSON.stringify({status:'ERROR',code:error.code||'TAKEOFF_CLI_FAILED',message:error.message,detail:error.detail||null})+'\n');
 process.exitCode=2;
});
module.exports=Object.freeze({main,CAPABILITIES});
