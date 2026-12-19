'use strict';
// Real native bridge protocol. The page uses real production JS in Node VM;
// its fetch port sends the unchanged JSON to native, not an HTTP server.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawn}=require('node:child_process'),{createHash,randomBytes}=require('node:crypto');
const {ROOT,clone,workspaceFixture,r14Provider}=require('./h4_pf6_handoff_vm.cjs');
const F=require(path.join(ROOT,'geometry-web/framing-recipes.js'));
const sha=value=>createHash('sha256').update(value).digest('hex');
class Bridge{
  constructor(){
    this.exe=process.env.GEOMETRY_TEST_BRIDGE;assert.ok(this.exe&&fs.existsSync(this.exe),'H4_PF6_NATIVE_BINARY_REQUIRED');
    this.directory=fs.mkdtempSync(path.join(os.tmpdir(),'h4-pf6-native-'));this.rows=[];this.buffer='';this.pending=null;this.stderr='';
    this.process=spawn(this.exe,[],{cwd:ROOT,stdio:['pipe','pipe','pipe']});
    this.process.stdout.setEncoding('utf8');this.process.stderr.setEncoding('utf8');this.process.stderr.on('data',text=>{this.stderr+=text;});
    this.process.stdout.on('data',text=>{this.buffer+=text;for(;;){const n=this.buffer.indexOf('\n');if(n<0)break;const raw=this.buffer.slice(0,n+1);this.buffer=this.buffer.slice(n+1);const pending=this.pending;this.pending=null;assert.ok(pending,'H4_PF6_UNSOLICITED_NATIVE_REPLY');clearTimeout(pending.timer);this.rows.push({command:pending.command,request:pending.request,raw});try{pending.resolve(JSON.parse(raw));}catch(error){pending.reject(error);}}});
    this.exit=new Promise(resolve=>this.process.once('close',(code,signal)=>{this.closed={code,signal};if(this.pending){clearTimeout(this.pending.timer);this.pending.reject(Error('H4_PF6_NATIVE_EXIT '+JSON.stringify(this.closed)+' '+this.stderr));this.pending=null;}resolve(this.closed);}));
    this.process.on('error',error=>{if(this.pending){clearTimeout(this.pending.timer);this.pending.reject(error);this.pending=null;}});
  }
  ask(command,request){assert.equal(this.pending,null,'H4_PF6_SERIAL_NATIVE_COMMANDS');return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.process.kill('SIGKILL');reject(Error('H4_PF6_NATIVE_RESPONSE_TIMEOUT '+command));},10000);this.pending={command,request,resolve,reject,timer};this.process.stdin.write(command+'\n');});}
  async ok(command){const result=await this.ask(command);assert.equal(result.ok,true,'H4_PF6_NATIVE_ENTRY '+command+' '+JSON.stringify(result));return result;}
  packet(command,value){const file=path.join(this.directory,'request.json');fs.writeFileSync(file,JSON.stringify(value));return this.ask(command+' '+file,clone(value));}
  async formal(){const state={};for(const command of ['dump','identity-read','newid','engineering-read']){await this.ok(command);state[command]=this.rows.at(-1).raw;}return state;}
  async stop(label){
    if(!this.closed)this.process.stdin.end();const timer=setTimeout(()=>this.process.kill('SIGKILL'),3000),result=await this.exit;clearTimeout(timer);
    if(process.env.GEOMETRY_H4_PF6_RECEIPTS){const directory=process.env.GEOMETRY_H4_PF6_RECEIPTS;fs.mkdirSync(directory,{recursive:true});const filename=path.join(directory,label+'.json');assert.equal(fs.existsSync(filename),false,'H4_PF6_RECEIPTS_NOT_OVERWRITTEN');fs.writeFileSync(filename,JSON.stringify({schema:'h4-pf6-page-vm-native/1',binary:this.exe,binarySha256:sha(fs.readFileSync(this.exe)),rows:this.rows,stderr:this.stderr,exit:result},null,2)+'\n');}
    fs.rmSync(this.directory,{recursive:true,force:true});assert.equal(result.code,0,'H4_PF6_NATIVE_NORMAL_EXIT '+result.signal);
  }
}
async function seed(b){
  await b.ok('reset');await b.ok('identity-epoch '+randomBytes(16).toString('hex'));
  await b.ok('line surface 1 origin 0 0 0 u +x v +y outline 0,0 300,0 300,300 0,300');
  await b.ok('line surface 2 origin 1000 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000');
  await b.ok('line grid-system 0 name-hex 523134 main-along none u repeat-panel 100 gap 3 from 0 v repeat 0 100');
  const engineering=await b.packet('engineering-preview',{schema:'engineering-transaction/1',expectedRevision:(await b.ok('engineering-read')).revision,operations:[
    {op:'publish-material',value:{id:'pf-board',version:1,kind:'panel',name:'H4 PF6 板',width:100,length:100,thickness:'9'}},
    {op:'publish-material',value:{id:'r03-board',version:1,kind:'panel',name:'H4 R03 板',width:915,length:1830,thickness:'6'}},
    {op:'put-parameter',value:{id:90,name:'H4 門檻',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}
  ]});assert.ok(engineering.ok&&engineering.preview.valid,'H4_PF6_NATIVE_ENGINEERING_FIXTURE');await b.ok('engineering-confirm '+engineering.preview.token);
  const ops=[{op:'put-finish-surface',value:{id:1,name:'H4 PF6 完成面',boundaryId:1,frame:{origin:[0,0,0],U:'+X',V:'+Y',N:'+Z'},structureSide:1,obstacles:[]}},
    {op:'put-panel-fill',value:{id:1,finishSurfaceId:1,panel:{id:'pf-board',version:1},lengthAlong:'v',origin:[0,0],gap:3,pattern:'straight',threshold:{parameterId:90,fieldId:1}}}];
  for(const op of ops){const candidate=await b.packet('panel-fill-preview',{schema:'panel-fill-transaction/1',expectedRevision:(await b.ok('panel-fill-read')).revision,operations:[op]});assert.ok(candidate.ok&&candidate.preview.valid,'H4_PF6_NATIVE_FORMAL_FILL_FIXTURE');await b.ok('panel-fill-confirm '+candidate.preview.token);}
  await b.ok('line identity-ledger activate');
  const read=await b.ok('panel-fill-read');assert.ok(read.uiContract?.completeForScope,'H4_PF6_NATIVE_EXACT_READ_REQUIRED');return read;
}
const input=()=>({fillId:1,A:{kind:'literal',value:27},B:{kind:'literal',value:30},roles:{u:'secondary',v:'primary'}});
async function page(b,read){
  const control={drop:null,receipt:null},wire=[];let p;
  p=await workspaceFixture({revision:read.uiContract.revision,snapshot:read.uiContract.state,
    fixtureOptions:{api:command=>b.ask(command)},
    post:async(route,body,request)=>{
      assert.equal(p.transportCalls.at(-1).owner,p.s.lease,'H4_PF6_NATIVE_DISPATCH_EXACT_OWNER');
      p.w.assertTimberPreview(p.s.lease);assert.equal(p.s.current(),true,'H4_PF6_NATIVE_DISPATCH_CURRENT_SESSION_SOURCE');
      assert.equal(request.headers['X-Geometry-Session'],p.s.owner.session,'H4_PF6_NATIVE_DISPATCH_ORIGIN_SESSION');
      assert.equal(body.expectedRevision,read.uiContract.revision,'H4_PF6_NATIVE_DISPATCH_EXACT_REVISION');
      const mode=route.endsWith('/suggest')?'suggest':route.endsWith('/select')?'select':null;assert.ok(mode,'H4_PF6_NATIVE_ROUTE');
      const result=await b.packet('pf6-'+mode,body);wire.push({mode,body:clone(body),headers:clone(request.headers),result:clone(result)});
      if(control.drop===mode){control.receipt=clone(result);throw Error('H4_PF6_REAL_NATIVE_REPLY_LOST_AFTER_PROCESSING');}return result;
    },command:async command=>{const result=await b.ask(command);if(control.drop==='cancel'&&command.startsWith('pf6-cancel ')){control.receipt=clone(result);return {ok:false,transport:true,command,error:'H4 exact native cancellation reply unavailable'};}return result;}});
  p.control=control;p.wire=wire;return p;
}
async function allSelected(p){const result=await p.s.suggest(input());assert.ok(result.valid&&result.appView?.completeForScope,'H4_PF6_NATIVE_SUGGESTION_COMPLETE');const keys=result.entries.filter(e=>e.valid&&e.selectable).map(e=>e.key);assert.ok(keys.length>0,'H4_PF6_NATIVE_NONEMPTY_SUGGESTION');await p.s.select(keys);return keys;}
async function r14(b,p,gate){const command='grid-system 0 name-hex 523134 main-along none u repeat-panel 100 gap 3 from 5 v repeat 0 100',result=await b.ok('line preview '+command);assert.ok(result.preview?.valid,'H4_PF6_NATIVE_R14_CANDIDATE');return r14Provider(p,{owns:true,gate,cancel:command=>b.ask(command),command});}
async function foreignR03(b){
  const read=await b.packet('framing-template-read',{schema:'framing-template-read/1',boundaryId:2});assert.ok(read.ok,'H4_PF6_FOREIGN_R03_READ');
  const recipe=F.create('h4-foreign','H4 外部 R03'),result=await b.packet('framing-template-preview',{schema:'framing-template-generate/1',expectedRevision:read.revision,contextKey:read.contextKey,definitionFingerprint:read.definitionFingerprint,boundaryId:2,on:2,template:recipe.template,parameters:recipe.defaults,layout:recipe.preference,material:{boundary:'rc',timber:'literal'},sources:{panel:{id:'r03-board',version:1},threshold:{parameterId:90,fieldId:1}}});
  assert.ok(result.ok&&result.preview?.valid,'H4_PF6_FOREIGN_R03_REAL_CANDIDATE '+JSON.stringify(result));return result;
}
module.exports={Bridge,seed,page,input,allSelected,r14,foreignR03};
