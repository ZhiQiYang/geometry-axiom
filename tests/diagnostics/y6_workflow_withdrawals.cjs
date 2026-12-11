'use strict';
/* Independent message withdrawals: each run restores ONE literal to the
 * fixed-main text, keeps the other nine improvements, and runs its named real
 * consumer test. No product source, guard, fixture, golden or gate is changed.
 */
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {spawnSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const ROOT=path.resolve(__dirname,'../..');
const BASE='1f0716dfaa74ca86ad607e08e6e6a1016c7284cf';
const output=path.resolve(process.env.GEOMETRY_Y6_WITHDRAWAL_OUTPUT||path.join(os.tmpdir(),'geometry-y6-workflow-withdrawals'));
const cases=[
  ['Y6-W01','room-outline-workspace.js','`位置：面 #${bid} 的房間輪廓／目前底圖。',"'請先校準目前來源頁，再取得房間候選。'"],
  ['Y6-W02','room-outline-workspace.js','`位置：房間輪廓的「線寬至少」與「最短線」。',"'線寬與最短線須為正值。'"],
  ['Y6-W03','room-outline-workspace.js','`位置：面 #${bid} 的房間輪廓。',"'請先套用或取消人工外環草稿。'"],
  ['Y6-W04','room-outline-workspace.js',"'位置：房間輪廓／候選頂點。","'頂點須為整數 mm、至少四點且每邊正交，不能偷偷修整斜邊。'"],
  ['Y6-W05','space-workspace.js','"位置：建立空間／牆底標高。','"請明確填寫牆底標高；若從 z=0 起請填 0。圖面 z 是位置，不能代替牆底。"'],
  ['Y6-W06','space-workspace.js','`位置：空間設定／${label}。','`請填寫${label}${positive?"（大於 0 的整數 mm）":"（整數 mm）"}。`'],
  ['Y6-W07','space-workspace.js','"位置：已建立空間／修改牆高。','"原模型已被修改、移除或復原。請重新開啟模型後再修改牆高。"'],
  ['Y6-W08','timber-schedule.js',"'位置：角材料單／來源核對。","'無法核對原生角材來源，料單尚未就緒。'"],
  ['Y6-W09','timber-schedule.js','`位置：角材料單／角材 ${t.id}。','`角材 ${t.id} 的正式完成尺寸尚未求值，未加入料單。`'],
  ['Y6-W10','timber-schedule.js','`位置：承載面 ${surface} 的角材料單／選取範圍。',"'所選角材已移除或不在此承載面，請重新選定範圍。'"],
  ['Y6-W10-source','timber-schedule.js','`位置：承載面 ${surface} 與來源宿主的角材料單／選取範圍。',"'所選角材已移除或不在此來源範圍，請重新選定範圍。'",'Y6-W10','Y6-W10_SOURCE_WHERE'],
];
const hash=value=>createHash('sha256').update(value).digest('hex');
function literal(text,prefix) {
  const start=text.indexOf(prefix),quote=prefix[0];
  assert.ok(start>=0&&text.indexOf(prefix,start+1)<0,'Y6_WITHDRAW_UNIQUE_LITERAL: '+prefix);
  assert.ok(['"',"'",'`'].includes(quote));
  for(let at=start+1;at<text.length;at++){
    if(text[at]==='\\'){at++;continue;}
    if(text[at]===quote)return text.slice(start,at+1);
  }
  assert.fail('Y6_WITHDRAW_UNCLOSED_LITERAL');
}
function copyModule(relative,destination,seen=new Set()) {
  relative=path.normalize(relative);if(seen.has(relative))return;seen.add(relative);
  const from=path.join(ROOT,relative),to=path.join(destination,relative);
  fs.mkdirSync(path.dirname(to),{recursive:true});fs.copyFileSync(from,to);
  const source=fs.readFileSync(from,'utf8');
  for(const match of source.matchAll(/require\(['"](\.[^'"]+)['"]\)/g)){
    let dependency=path.normalize(path.join(path.dirname(relative),match[1]));
    if(!path.extname(dependency))dependency+='.js';
    assert.ok(!dependency.startsWith('..'),'Y6_WITHDRAW_DEPENDENCY_WITHIN_REPO');
    copyModule(dependency,destination,seen);
  }
}
function run(id,label,sourceRoot,testId=id,marker=id+'_WHERE') {
  const command=[process.execPath,'--test','--test-reporter=tap','--test-name-pattern=^'+testId+'$',path.join(ROOT,'tests/test_y6_workflow_refusals.js')];
  const env={...process.env,GEOMETRY_Y6_WORKFLOW_CASE:testId,GEOMETRY_Y6_SOURCE_ROOT:sourceRoot,
    GEOMETRY_Y6_WORKFLOW_RECEIPTS:path.join(output,id,label+'-receipts')};
  const result=spawnSync(command[0],command.slice(1),{cwd:ROOT,env,encoding:'utf8',timeout:60000,maxBuffer:8*1024*1024});
  const text=result.stdout+result.stderr,log=path.join(output,id,label+'.log');
  fs.mkdirSync(path.dirname(log),{recursive:true});fs.writeFileSync(log,text);
  assert.equal(result.signal,null,id+'_'+label+'_NO_SIGNAL');
  assert.ok(!result.error,id+'_'+label+'_NO_RUNNER_ERROR: '+result.error);
  assert.match(text,/# tests 1\b/u,id+'_'+label+'_EXACT_CASE');
  assert.match(text,/# skipped 0\b/u,id+'_'+label+'_NO_SKIP');
  if(label==='withdrawn'){
    assert.equal(result.status,1,id+'_WITHDRAW_RED');
    assert.ok(text.includes(marker),id+'_NAMED_MESSAGE_ASSERTION');
    assert.doesNotMatch(text,/MODULE_NOT_FOUND|SyntaxError|ReferenceError|Y6_PRODUCT_FUNCTION|Y6_SETUP|Y6_NATIVE_OBSERVER_REQUIRED/u,id+'_NOT_SETUP_RED');
  }else assert.equal(result.status,0,id+'_'+label+'_GREEN: '+text);
  return {label,exit:result.status,log:path.relative(output,log),sha256:hash(text),command};
}
fs.mkdirSync(output,{recursive:true});
const summary=[];
for(const [id,file,prefix,oldLiteral,testId=id,marker=id+'_WHERE']of cases){
  if(process.env.GEOMETRY_Y6_WORKFLOW_CASE&&process.env.GEOMETRY_Y6_WORKFLOW_CASE!==id)continue;
  const relative='geometry-web/'+file,source=fs.readFileSync(path.join(ROOT,relative),'utf8');
  const baseline=spawnSync('git',['show',BASE+':'+relative],{cwd:ROOT,encoding:'utf8',maxBuffer:4*1024*1024});
  assert.equal(baseline.status,0,id+'_FIXED_BASE_READ');
  assert.ok(baseline.stdout.includes(oldLiteral),id+'_ORIGINAL_LITERAL_PRESENT');
  const currentLiteral=literal(source,prefix);
  assert.notEqual(currentLiteral,oldLiteral,id+'_REAL_CHANGE');
  const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'geometry-y6-'+id+'-'));
  try{
    const seen=new Set();
    for(const name of ['room-outline-workspace.js','space-workspace.js','timber-schedule.js','assembly-provenance.js'])copyModule('geometry-web/'+name,temporary,seen);
    // app.js is evaluated only for the exact two schedule consumers; copying
    // its Node-unreachable require closure is neither necessary nor desirable.
    fs.copyFileSync(path.join(ROOT,'geometry-web/app.js'),path.join(temporary,'geometry-web/app.js'));
    const target=path.join(temporary,relative),withdrawn=source.replace(currentLiteral,oldLiteral);
    assert.equal(withdrawn.replace(oldLiteral,currentLiteral),source,id+'_ONLY_ONE_LITERAL_CHANGED');
    const before=run(id,'before',temporary,testId,marker);
    fs.writeFileSync(target,withdrawn);const red=run(id,'withdrawn',temporary,testId,marker);
    fs.writeFileSync(target,source);const restored=run(id,'restored',temporary,testId,marker);
    const row={id,base:BASE,file:relative,originalLiteral:oldLiteral,withdrawnLiteral:currentLiteral,
      productSha256:hash(source),mutantSha256:hash(withdrawn),testId,assertion:marker,results:[before,red,restored]};
    summary.push(row);fs.writeFileSync(path.join(output,'summary.json'),JSON.stringify(summary,null,2)+'\n');
    process.stdout.write(id+' 0/1/0: '+marker+'\n');
  }finally{fs.rmSync(temporary,{recursive:true,force:true});}
}
assert.equal(summary.length,process.env.GEOMETRY_Y6_WORKFLOW_CASE?1:cases.length,'Y6_ALL_WITHDRAWALS_EXECUTED');
process.stdout.write('Y6 workflow withdrawals: '+summary.length+' independent literals verified.\n');
