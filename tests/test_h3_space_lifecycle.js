'use strict';
// Real producer, native load transaction, ZIP, owner and history. Only the DOM
// and HTTP transport ports are controlled; this is not a Chromium receipt.
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm');
const readline=require('node:readline'),{spawn,spawnSync}=require('node:child_process');
const crypto=require('node:crypto');
const P=require('../geometry-web/project-store.js'),M=require('../geometry-web/model-update.js');
const zip=require('../geometry-web/vendor/fflate/umd/index.js');
const ROOT=path.resolve(__dirname,'..'),copy=structuredClone;
function run(file,args=[],input){
  const r=spawnSync('python3',['-B',file,...args],{cwd:ROOT,input:input===undefined?undefined:JSON.stringify(input),
    encoding:'utf8',timeout:60000,maxBuffer:16*1024*1024});
  assert.equal(r.status,0,'H3_LIFECYCLE_NATIVE_COMMAND: '+r.stderr);return JSON.parse(r.stdout);
}
let data;
function fixture(){return copy(data ||= run('tests/diagnostics/h3_snapshot_input.py'));}
const engine=(operation,value)=>run('tests/diagnostics/h3_model_operation.py',[operation],value);
class Bridge {
  constructor(directory){
    assert.ok(process.env.GEOMETRY_TEST_BRIDGE,'H3_LIFECYCLE_OFFICIAL_BRIDGE_REQUIRED');
    this.child=spawn(process.env.GEOMETRY_TEST_BRIDGE,[],{cwd:directory,stdio:['pipe','pipe','pipe']});
    this.pending=[];this.stderr='';this.child.stderr.on('data',b=>this.stderr+=b);
    readline.createInterface({input:this.child.stdout}).on('line',line=>{
      const p=this.pending.shift();if(!p)return;clearTimeout(p.timer);
      try{p.resolve(JSON.parse(line));}catch(error){p.reject(error);}
    });
    this.child.on('exit',(code,signal)=>{for(const p of this.pending.splice(0)){clearTimeout(p.timer);p.reject(Error('native '+code+'/'+signal+': '+this.stderr));}});
  }
  command(command){return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{this.child.kill();reject(Error('H3_LIFECYCLE_NATIVE_TIMEOUT: '+command));},20000);
    this.pending.push({resolve,reject,timer});this.child.stdin.write(command+'\n');
  });}
  async ok(command){const r=await this.command(command);assert.equal(r.ok,true,'H3_LIFECYCLE_NATIVE_OK: '+command+' '+JSON.stringify(r));return r;}
  close(){this.child.stdin.end();if(this.child.exitCode===null)this.child.kill();}
}
async function workspace(t,scene,record=null){
  const directory=fs.mkdtempSync(path.join(os.tmpdir(),'h3-space-lifecycle-')),b=new Bridge(directory),requests=[];
  t.after(()=>{b.close();fs.rmSync(directory,{recursive:true,force:true});});
  const file=path.join(directory,'incoming.scene');fs.writeFileSync(file,scene);await b.ok('loadfile '+file);
  const env={GeometryProject:P,JSON,fflate:zip,crypto:globalThis.crypto,TextEncoder,TextDecoder,AbortSignal,
    Uint8Array,Map,Set,console,structuredClone,requestAnimationFrame:()=>1,
    CustomEvent:class{constructor(type){this.type=type;}},
    window:{dispatchEvent(){},confirm:()=>true},
    document:{getElementById:id=>id==='sceneMenuLabel'?{textContent:''}:null,querySelectorAll:()=>[]},
    oc:{busy:false},fe:{feats:{}},connection:{phase:'ready'},
    api:command=>b.command(command),apiRequest:command=>b.command(command),
    resetSceneFocus(){},refreshActive:async()=>{},setStatus(){},sceneMenuDisplay:value=>value,curScene:{},
    fetch:async(url,options)=>{
      requests.push(url);let value;
      if(url==='/upload/prepare'||url==='/upload'){
        fs.writeFileSync(file,options.body);value=await b.command((url==='/upload/prepare'?'load-prepare ':'loadfile ')+file);
      }else if(url==='/upload/confirm'||url==='/upload/cancel')value=await b.command((url.endsWith('confirm')?'load-confirm ':'load-cancel ')+JSON.parse(options.body));
      else if(url==='/model/verify')value=engine('verify',JSON.parse(options.body));
      else if(url==='/model/space-replay')value=engine('replay',JSON.parse(options.body));
      else throw Error('Unexpected request '+url);
      return {ok:true,json:async()=>value};
    }};
  vm.runInNewContext(fs.readFileSync(path.join(ROOT,'geometry-web/reference-workspace.js'),'utf8')+'\nglobalThis.workspace=ReferenceWorkspace;',env);
  const w=env.workspace;if(record)w.addSpaceModel(record);
  return {w,b,env,requests};
}
function controller(ws,produce=async request=>engine('update',request)){
  return M.create({getState:()=>ws.w.getModelOperationState(),getRecord:id=>ws.w.getSpaceModels().find(r=>r.id===id),
    readSource:async()=>{const r=await ws.b.ok('dump');return {scene:r.text,revision:r.revision};},
    produce,validateRecord:P.validateSpaceModel,sha:async bytes=>crypto.createHash('sha256').update(bytes).digest('hex'),
    commit:(id,record)=>ws.w.updateSpaceModel(id,record)});
}
const selection=()=>({placement_id:8,boundary_id:8,edges:[0,1,2,3],obstacles:[],
  timbers:[1,2,3].map(id=>({kind:'timber',id})),profile_runs:[],projection:null});

test('H3_REAL_EXISTING_MODEL_EXPLICIT_UPDATE_HISTORY_ZIP_AND_COLD_REOPEN',{timeout:120000},async t=>{
  const d=fixture(),ws=await workspace(t,d.scene,d.old_record),w=ws.w,old=copy(w.getSpaceModels()),undo=w.history.undo.length;
  assert.equal(old[0].result.summary.timber_count??0,0,'H3_OLD_SNAPSHOT_NEVER_SILENTLY_ADOPTS_LIVE_FRAMING');
  const before=(await ws.b.ok('dump')).text,update=controller(ws);
  update.begin(d.old_record.id);await update.prepare(selection());update.cancel();
  assert.deepEqual(copy(w.getSpaceModels()),old,'H3_CANCEL_UPDATE_ZERO_MODEL_WRITE');
  assert.equal(w.history.undo.length,undo,'H3_CANCEL_UPDATE_ZERO_HISTORY');
  update.begin(d.old_record.id);const review=await update.prepare(selection());
  const saved=await update.confirm(review.reviewId);
  assert.equal(saved.id,d.old_record.id,'H3_UPDATE_PRESERVES_EXISTING_MODEL_ID');
  assert.equal(saved.result.summary.timber_count,3,'H3_UPDATE_SAVES_ALL_NATIVE_MEMBERS');
  assert.deepEqual(copy(w.getSpaceModels()),[saved],'H3_UPDATE_WHOLE_RECORD_ONCE');
  assert.equal(w.history.undo.length,undo+1,'H3_UPDATE_SINGLE_HISTORY');
  assert.equal((await ws.b.ok('dump')).text,before,'H3_UPDATE_NATIVE_SOURCE_UNCHANGED');
  assert.equal(w.tryLocalHistory('line undo').ok,true);assert.deepEqual(copy(w.getSpaceModels()),old,'H3_MODEL_UNDO_EXACT');
  assert.equal(w.tryLocalHistory('line redo').ok,true);assert.deepEqual(copy(w.getSpaceModels()),[saved],'H3_MODEL_REDO_EXACT');
  const bytes=await w.exportBytes(),opened=await P.unpack(bytes,zip);
  assert.deepEqual(opened.manifest.models,[saved],'H3_REAL_ZIP_FULL_MODEL');
  assert.equal(opened.scene,before,'H3_REAL_ZIP_SOURCE_UNCHANGED');
  const cold=await workspace(t,'reset\n');await cold.w.importBytes(bytes);
  assert.deepEqual(copy(cold.w.getSpaceModels()),[saved],'H3_COLD_REOPEN_FULL_MODEL');
  assert.equal((await cold.b.ok('dump')).text,before,'H3_COLD_REOPEN_NATIVE_EXACT');
  const packages=['space','volume','clearance','walls','timbers','profile_runs'].filter(k=>saved.result[k]);
  assert.equal(cold.requests.filter(url=>url==='/model/verify').length,packages.length,'H3_COLD_REVERIFY_EVERY_PACKAGE');
  assert.equal(cold.requests.filter(url=>url==='/model/space-replay').length,1,'H3_COLD_NATIVE_COMPLETE_REPLAY');
  const Inspector=require('../geometry-web/source-inspector.js'),Schedule=require('../geometry-web/timber-supports.js')(require('../geometry-web/timber-schedule.js'));
  const schedule=Inspector.deriveModelSchedule(saved,{baseline:Inspector.index(d.snapshot),packageBaseline:Inspector.index(d.packageSnapshot),
    packageSourceSha:saved.result.source_sha256,graph:Inspector.index(d.live),context:{id:cold.w.getProjectState().id}},Schedule,P);
  assert.deepEqual(schedule.ids,[1,2,3],'H3_REOPEN_SCHEDULE_NATIVE_TYPED_ROOTS');
  for(const row of schedule.rows){const g=d.references.timbers.find(v=>v.id===row.id).geometry;
    assert.deepEqual([row.L,row.A,row.B,row.surface],[g.length,g.A,g.B,g.surface],'H3_REOPEN_SCHEDULE_NATIVE_DIMENSIONS_HOST');
  }
  assert.equal(await cold.w.newProject(),true,'H3_NEW_PROJECT_REAL_NATIVE_SWITCH');
  assert.deepEqual(copy(cold.w.getSpaceModels()),[],'H3_PROJECT_SWITCH_CLEARS_SAVED_MODELS');
});

test('H3_LATE_NATIVE_CANDIDATE_CANNOT_WRITE_AFTER_REAL_PROJECT_SWITCH',{timeout:120000},async t=>{
  const d=fixture(),ws=await workspace(t,d.scene,d.old_record);
  let release,reached;const held=new Promise(resolve=>release=resolve),ready=new Promise(resolve=>reached=resolve);
  const update=controller(ws,async request=>{const actual=engine('update',request);reached();await held;return actual;});
  update.begin(d.old_record.id);const pending=update.prepare(selection());
  const rejected=assert.rejects(pending,/變更|取代|替換|取消/,'H3_LATE_NATIVE_CANDIDATE_REJECTED');
  await ready;assert.equal(await ws.w.newProject(),true);
  const state=copy(ws.w.getProjectState()),models=copy(ws.w.getSpaceModels()),undo=ws.w.history.undo.length;
  release();await rejected;
  assert.deepEqual(copy(ws.w.getProjectState()),state,'H3_LATE_NATIVE_NO_CONTEXT_WRITE');
  assert.deepEqual(copy(ws.w.getSpaceModels()),models,'H3_LATE_NATIVE_NO_MODEL_WRITE');
  assert.equal(ws.w.history.undo.length,undo,'H3_LATE_NATIVE_NO_HISTORY');
  assert.equal(update.getReview(),null,'H3_LATE_NATIVE_NO_REVIEW');
});
