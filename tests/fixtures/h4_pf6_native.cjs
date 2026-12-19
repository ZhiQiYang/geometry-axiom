'use strict';
const {assert,fs,path,vm,ROOT}=require('./h4_pf6_vm.cjs');
const os=require('node:os'),{spawn}=require('node:child_process'),{createHash}=require('node:crypto');
const EXE=process.env.GEOMETRY_TEST_BRIDGE,sha=data=>createHash('sha256').update(data).digest('hex');
class Bridge{
  constructor(){
    assert.ok(EXE&&fs.existsSync(EXE),'H4_NATIVE_BINARY_REQUIRED');
    this.dir=fs.mkdtempSync(path.join(os.tmpdir(),'h4-page-native-'));this.rows=[];this.buffer='';this.pending=null;this.stderr='';
    this.process=spawn(EXE,[],{cwd:ROOT,stdio:['pipe','pipe','pipe']});
    this.process.stdout.setEncoding('utf8');this.process.stderr.setEncoding('utf8');
    this.process.stderr.on('data',text=>{this.stderr+=text;});
    this.process.stdout.on('data',text=>{this.buffer+=text;for(;;){const n=this.buffer.indexOf('\n');if(n<0)break;const raw=this.buffer.slice(0,n+1);this.buffer=this.buffer.slice(n+1);const pending=this.pending;this.pending=null;if(!pending)throw Error('H4_UNSOLICITED_NATIVE_REPLY');clearTimeout(pending.timer);this.rows.push({command:pending.command,raw});try{pending.resolve(JSON.parse(raw));}catch(error){pending.reject(error);}}});
    this.exit=new Promise(resolve=>this.process.once('close',(code,signal)=>{this.closed={code,signal};if(this.pending){clearTimeout(this.pending.timer);this.pending.reject(Error('H4_NATIVE_EXIT '+JSON.stringify(this.closed)+' '+this.stderr));this.pending=null;}resolve(this.closed);}));
    this.process.on('error',error=>{if(this.pending){clearTimeout(this.pending.timer);this.pending.reject(error);this.pending=null;}});
  }
  ask(command){assert.equal(this.pending,null,'H4_SERIAL_NATIVE_COMMANDS');return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.process.kill('SIGKILL');reject(Error('H4_NATIVE_RESPONSE_TIMEOUT '+command));},10000);this.pending={command,resolve,reject,timer};this.process.stdin.write(command+'\n');});}
  async ok(command){const result=await this.ask(command);assert.equal(result.ok,true,'H4_NATIVE_ENTRY '+command+' '+JSON.stringify(result));return result;}
  packet(name,value){const file=path.join(this.dir,'request.json');fs.writeFileSync(file,JSON.stringify(value));return this.ask(name+' '+file);}
  async formal(){const state={};for(const command of ['dump','identity-read','newid','engineering-read']){await this.ok(command);state[command]=this.rows.at(-1).raw;}return state;}
  async stop(label){
    if(!this.closed)this.process.stdin.end();const timeout=setTimeout(()=>this.process.kill('SIGKILL'),3000);const result=await this.exit;clearTimeout(timeout);
    if(process.env.GEOMETRY_H4_RECEIPTS){fs.mkdirSync(process.env.GEOMETRY_H4_RECEIPTS,{recursive:true});fs.writeFileSync(path.join(process.env.GEOMETRY_H4_RECEIPTS,label+'.json'),JSON.stringify({schema:'h4-page-vm-native/1',binary:EXE,binarySha256:sha(fs.readFileSync(EXE)),rows:this.rows,stderr:this.stderr,exit:result},null,2));}
    fs.rmSync(this.dir,{recursive:true,force:true});assert.equal(result.code,0,'H4_NATIVE_NORMAL_EXIT '+result.signal);
  }
}

function scheduleEntry(b,p,references){
  // The DOM is a presentation port. Both the production App entry functions
  // and the complete production CuttingWorkspace module execute unchanged.
  // All references are read from the same real native bridge, never substituted.
  const elements=new Map(),dialogs=[],messages=[],commands=[];
  const element=tag=>({tagName:tag,dataset:{},children:[],attributes:{},value:'',textContent:'',
    append(...children){this.children.push(...children);},replaceChildren(...children){this.children=[...children];},
    setAttribute(key,value){this.attributes[key]=value;},addEventListener(){},remove(){},
    showModal(){this.open=true;},close(){this.open=false;},
    querySelector(selector){if(!elements.has(selector)){const child=element('div');child.value=selector==='#cuttingUnit'?'mm':selector==='#cuttingOrder'?'id':'';elements.set(selector,child);}return elements.get(selector);}});
  const document={body:{append(node){dialogs.push(node);}},createElement:element,createTextNode:text=>({textContent:text})};
  const appFile=process.env.GEOMETRY_TEST_APP_SOURCE||path.join(ROOT,'geometry-web/app.js'),appSource=fs.readFileSync(appFile,'utf8');
  const start=appSource.indexOf('function feTimberScheduleSnapshot()'),end=appSource.indexOf('async function feLocateScheduleTimber(',start);
  assert.ok(start>=0&&end>start,'H4_PRODUCTION_SCHEDULE_ENTRY_BOUNDARY');
  const cuttingFile=path.join(ROOT,'geometry-web/cutting-workspace.js'),cuttingSource=fs.readFileSync(cuttingFile,'utf8');
  const Settings=require(path.join(ROOT,'geometry-web/cutting-settings.js'));
  const env={document,ReferenceWorkspace:p.w,connection:p.env.connection,oc:{edit:{bid:2}},
    fe:{timberReferenceData:references,scheduleView:null},feSid:id=>id,
    TimberSchedule:require(path.join(ROOT,'geometry-web/timber-schedule.js')),CuttingSettings:Settings,
    CuttingPlan:require(path.join(ROOT,'geometry-web/cutting-plan.js')),toast:text=>messages.push(text),
    apiRequest:async command=>{commands.push(command);return b.ask(command);}};
  vm.runInNewContext(cuttingSource+'\n'+appSource.slice(start,end)+'\nglobalThis.entry={open:feOpenScheduleCutting,snapshot:feTimberScheduleSnapshot};',env,{filename:appFile+' + cutting-workspace.js'});
  return {Settings,elements,dialogs,messages,commands,open:()=>env.entry.open(),snapshot:()=>env.entry.snapshot(),
    sourceHashes:{app:sha(appSource),cuttingWorkspace:sha(cuttingSource),timberSchedule:sha(fs.readFileSync(path.join(ROOT,'geometry-web/timber-schedule.js')))}};
}

module.exports={Bridge,scheduleEntry};
