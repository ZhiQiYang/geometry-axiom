'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),vm=require('node:vm');
const zip=require('../../geometry-web/vendor/fflate/umd/index.js');
const {createHash}=require('node:crypto');
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const source=fs.readFileSync(require.resolve('./x7_browser_measure.cjs'),'utf8');
const start=source.indexOf('  async function save(context,expected){');
const end=source.indexOf('\n  for(const width of [1400,390])',start);
assert.ok(start>=0&&end>start,'X7_SAVE_SOURCE_PRESENT');
const out=fs.mkdtempSync(path.join(os.tmpdir(),'x7-same-name-'));
const downloads=path.join(out,'downloads');fs.mkdirSync(downloads);
let directory=downloads,scene='first scene',observed=[];
const options={out,downloads};
const sandbox={
  fs,path,Buffer,zip,digest,options,OPERATION_LIMIT_MS:30000,
  demand(ok,message){if(!ok)throw Error(message);},
  read:async()=>0,ctl:async()=>{},
  client:{async send(method,params){
    assert.equal(method,'Browser.setDownloadBehavior');
    directory=params.downloadPath;
  }},
  clickMeasure:async()=>{
    const world=Buffer.from(scene);
    const manifest=Buffer.from(JSON.stringify({sceneHash:digest(world),format:'fixture'}));
    fs.writeFileSync(path.join(directory,'same.gcanvas'),zip.zipSync({'world.scene':world,'manifest.json':manifest}));
    return {start:0};
  },
  until:async(probe,_budget,name)=>{
    const value=probe();
    if(!value)throw Error(name);
    return value;
  },
  record:row=>observed.push(row)
};
async function main(){
  const save=vm.runInNewContext(source.slice(start,end)+'\nsave;',sandbox);
  await save({case:'room53',width:1400,sample:1},scene);
  scene='next scene';
  try{await save({case:'f1_111',width:1400,sample:1},scene);}
  catch(error){throw new Error('X7_REPEATED_NAME_FRESH_DOWNLOAD_EXPECTED',{cause:error});}
  assert.equal(observed.length,2);
  assert.notEqual(observed[0].file,observed[1].file,'X7_EACH_SAVE_RETAINS_ITS_OWN_ORIGINAL_BYTES');
  assert.notEqual(observed[0].sceneSha256,observed[1].sceneSha256);
  assert.deepEqual(observed.map(row=>path.basename(row.file)),['same.gcanvas','same.gcanvas']);
  console.log('X7_REPEATED_NAME_DOWNLOAD_SELFTEST_OK');
}
main().finally(()=>fs.rmSync(out,{recursive:true,force:true})).catch(error=>{console.error(error);process.exitCode=1;});
