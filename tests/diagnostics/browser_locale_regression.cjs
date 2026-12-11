/* Exercise each current launcher environment against the unchanged #550 probe.
 * Parent must be LC_ALL=C. Launcher calls run in a VM with only spawn/launch
 * captured; their resulting environment then launches real Chromium downloads.
 * This isolates process locale without replacing any product download code.
 */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm'),crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const ROOT=path.resolve(__dirname,'../..');
assert.equal(process.env.LC_ALL,'C','run this regression with LC_ALL=C');
assert.ok(process.env.GEOMETRY_CHROME,'GEOMETRY_CHROME must identify the real executable');
const OUT=process.env.GEOMETRY_LOCALE_OUT||fs.mkdtempSync(path.join(os.tmpdir(),'geometry-browser-locale-'));
fs.mkdirSync(OUT,{recursive:true});
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const report={schema:'geometry-browser-locale/1',parent:{LANG:process.env.LANG,LC_ALL:process.env.LC_ALL},launchers:[]};
function unique(source,re,label){
 const matches=[...source.matchAll(re)];
 assert.equal(matches.length,1,'exactly one current launch expression: '+label);
 return matches[0][0];
}
function capture(id,file){
 const bytes=fs.readFileSync(path.join(ROOT,file)),source=bytes.toString('utf8').replace(/\r\n/g,'\n');
 const calls=[],child={pid:undefined,stdout:{on(){}},stderr:{on(){}},on(){return this;}};
 const captureSpawn=(executable,args,options)=>{calls.push({executable,args,options});return child;};
 const sandbox={process:{env:{...process.env},platform:process.platform},fs,path,os,
  ROOT,CHROME:process.env.GEOMETRY_CHROME,PORT:9331,PROFILE:path.join(OUT,'capture-profile'),
  profile:path.join(OUT,'capture-cold-profile'),EXTRA_FLAGS:[],flags:[],scope:{},_log(){},spawn:captureSpawn,
  chromium:{launch(options){calls.push({executable:options.executablePath,args:options.args,options});return child;}}};
 let code;
 if(id==='multiroom')code=unique(source,/chromium\.launch\([\s\S]*?\);/g,id);
 else if(id==='space')code=unique(source,/chrome = spawn\(CHROME,[\s\S]*?\);/g,id);
 else if(id==='canvas'){
  code=unique(source,/function startBrowser\(\) \{[\s\S]*?\n\}/g,id)+'\nstartBrowser();';
 }else{
  code=unique(source,/function ownedSpawn\(executable,args,options=\{\}\)\{[\s\S]*?\n\}/g,id)+'\n'+
   unique(source,/chrome=ownedSpawn\(process\.env\.GEOMETRY_CHROME[\s\S]*?\);/g,id);
 }
 vm.runInNewContext(code,sandbox,{filename:file,timeout:1000});
 assert.equal(calls.length,1,'one launch captured: '+id);
 assert.equal(calls[0].executable,process.env.GEOMETRY_CHROME);
 return {environment:{...(calls[0].options?.env||process.env)},sourceSHA256:sha(bytes),launchSHA256:sha(code)};
}
for(const [id,file] of [
 ['multiroom','tests/room_multi_candidate_browser.js'],
 ['space','geometry-web/space_model_test.js'],
 ['canvas','geometry-web/cdp_test.js'],
 ['cold-archive','geometry-web/cdp_room_candidate_io.js']
]){
 const directory=path.join(OUT,id);fs.mkdirSync(directory,{recursive:true});
 let record={id,file,ok:false};
 try{
  const launch=capture(id,file);
  record={...record,sourceSHA256:launch.sourceSHA256,launchSHA256:launch.launchSHA256,
   browserEnvironment:{LANG:launch.environment.LANG,LC_ALL:launch.environment.LC_ALL}};
  const probe=spawnSync(process.execPath,[path.join(__dirname,'download_filename_probe.cjs')],
   {cwd:ROOT,env:launch.environment,encoding:'utf8',timeout:120000,maxBuffer:8*1024*1024});
  fs.writeFileSync(path.join(directory,'stdout.txt'),probe.stdout||'');
  fs.writeFileSync(path.join(directory,'stderr.txt'),probe.stderr||'');
  process.stdout.write(probe.stdout||'');process.stderr.write(probe.stderr||'');
  record.exitCode=probe.status;record.signal=probe.signal;record.error=probe.error?.message;
  const probeDirectory=(probe.stdout||'').match(/^A550_PROBE_OUT (.+)$/m)?.[1];
  if(probeDirectory){
   const result=JSON.parse(fs.readFileSync(path.join(probeDirectory,'result.json'),'utf8'));
   fs.cpSync(probeDirectory,path.join(directory,'probe'),{recursive:true,
    filter:source=>path.relative(probeDirectory,source).split(path.sep)[0]!=='profile'});
   record.version=result.version;record.cases=result.cases;
   record.ok=!probe.error&&probe.status===0&&result.ok===true&&result.cases.length===4&&result.cases.every(item=>item.ok);
  }
 }catch(error){record.error=error.stack;process.stderr.write(error.stack+'\n');}
 report.launchers.push(record);
 process.stdout.write((record.ok?'PASS ':'FAIL ')+'UTF8_BROWSER_LAUNCH '+id+' '+JSON.stringify(record)+'\n');
}
report.ok=report.launchers.length===4&&report.launchers.every(item=>item.ok);
fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify(report,null,2)+'\n');
process.stdout.write('BROWSER_LOCALE_OUT '+OUT+'\n');
if(!report.ok)process.exitCode=1;
