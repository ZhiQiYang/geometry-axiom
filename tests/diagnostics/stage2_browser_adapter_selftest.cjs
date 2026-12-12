'use strict';

// 純 Node／受控 page 事件自測；沒有 Chromium、DOM 點擊或 native bridge。
// 只驗走查 adapter 的導航、raw 來源與失敗分類，不是產品驗收收據。
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {EventEmitter}=require('node:events');
const target=path.join(__dirname,'stage2_browser.cjs');
let B=null,Judge=null,loadError=null;
try {
  if(fs.existsSync(target))B=require(target);
  const judge=path.join(__dirname,'stage2_judge.cjs');
  if(fs.existsSync(judge))Judge=require(judge);
} catch(error) {loadError=error;}

test('H7_ADAPTER_IMPLEMENTATION_REQUIRED',()=>{
  assert.ok(B&&!loadError,'H7_ADAPTER_IMPLEMENTATION_REQUIRED：走查 adapter 尚未交付，或模組無法載入：'+(loadError?.message||''));
});
const api=(name,marker)=>{
  assert.equal(typeof B?.[name],'function',marker+'：缺少 '+name+' 的可執行契約');
  return B[name];
};
const judge=marker=>{
  assert.ok(Judge&&typeof Judge.EnvironmentBlocked==='function'&&typeof Judge.ProductGap==='function',marker+'：缺少分類裁判');
  return Judge;
};

class ControlledPage extends EventEmitter {
  constructor(){
    super();this.phase='invalid';this.message='受控原生拒絕';this.timeouts=[];
    this.oc={focus:null,stack:[],busy:false,navigationSequence:0,edit:null};
    this.rooms={busy:false,hasWork:false,dialogOpen:false};
  }
  async evaluate(fn,arg){
    const page=this;
    const phaseElement={getAttribute:()=>page.phase,textContent:page.message};
    const document={querySelector:selector=>selector==='[data-pf-status]'?phaseElement:selector==='#workspaceBackButton'&&page.oc.focus?{hidden:false}:null};
    return vm.runInNewContext('('+fn.toString()+')(__arg)',{
      __arg:arg,oc:this.oc,document,connection:{phase:'ready',known:true},
      ReferenceWorkspace:{getModelOperationState:()=>({blocked:false})},
      RoomCollectionWorkspace:this.rooms,
    });
  }
  async waitForFunction(fn,arg,options){
    this.timeouts.push(options?.timeout);
    const result=await this.evaluate(fn,arg);
    if(!result)throw Object.assign(new Error('受控 page 條件未成立'),{name:'TimeoutError'});
    return result;
  }
  async waitForTimeout(){}
}

function makeUI(marker){
  const UI=api('UI',marker),page=new ControlledPage();
  const ui=new UI(page,{send:async()=>{throw new Error(marker+'：此單位自測不應送 CDP');}});
  assert.equal(typeof ui.beginStep,'function',marker+'：缺少每步網路觀測邊界');
  ui.beginStep(marker);
  return {ui,page};
}

function request(url='http://127.0.0.1:9999/panel-fill/preview',failure=null){
  return {method:()=> 'POST',url:()=>url,postData:()=>'{"schema":"controlled-unit/1"}',
    resourceType:()=> 'fetch',failure:()=>failure,headers:()=>({'content-type':'application/json'})};
}
function response(req,status=200,body={ok:false,error:'受控原生拒絕'}){
  return {request:()=>req,url:()=>req.url(),status:()=>status,ok:()=>status>=200&&status<300,
    headers:()=>({'content-type':'application/json'}),json:async()=>structuredClone(body),text:async()=>JSON.stringify(body),finished:async()=>null};
}
const settle=()=>new Promise(resolve=>setImmediate(resolve));
async function rejectedAs(ui,Type,marker){
  await assert.rejects(()=>ui.phase('data-pf-status',['confirmable']),error=>{
    assert.ok(error instanceof Type,marker+'：分類不符，收到 '+error?.constructor?.name);
    return true;
  },marker+'：失敗證據不可通過');
}

test('H7_ADAPTER_GENERAL_DRAINS_NESTED_FACE_STACK',async()=>{
  const marker='H7_ADAPTER_GENERAL_DRAINS_NESTED_FACE_STACK',UI=api('UI',marker);
  for(const count of [2,5]){
    const page=new ControlledPage();page.oc.focus={t:'face',id:count+1};
    page.oc.stack=Array.from({length:count},(_,i)=>({t:'face',id:i+1}));
    let backs=0,lessons=0;
    const ui=new UI(page,{send:async()=>{throw new Error(marker+'：只能走受控 Back');}});
    ui.visible=async selector=>selector==='#workspaceBackButton'&&!!page.oc.focus;
    ui.click=async selector=>{
      assert.equal(selector,'#workspaceBackButton',marker+'：必須操作真實返回入口');
      assert.ok(++backs<=count+2,marker+'：導航沒有收斂');
      page.oc.focus=page.oc.stack.pop()||null;page.oc.navigationSequence++;
      page.oc.edit=page.oc.focus?{bid:page.oc.focus.id}:null;
    };
    ui.lessons=async()=>{lessons++;};
    await ui.general();
    assert.equal(page.oc.focus,null,marker+'：一層返回不等於一般畫布');
    assert.equal(page.oc.stack.length,0,marker+'：必須退出全部原有層級');
    assert.equal(backs,count+1,marker+'：每層均須有真實返回操作');
    assert.ok(lessons>0,marker+'：保留既有教學關閉流程');
  }
});

test('H7_ADAPTER_PANEL_RAW_KIND_AND_DECIMAL_THICKNESS',()=>{
  const marker='H7_ADAPTER_PANEL_RAW_KIND_AND_DECIMAL_THICKNESS',find=api('findPanel',marker);
  const spec={width:915,length:1830,thickness:6};
  const raw={id:'h7-panel',version:1,name:'H7 同案面材',kind:'panel',width:915,length:1830,thickness:'6',fingerprint:'a'.repeat(64),archived:false};
  const others=[{...raw,id:'unrelated',name:'其他面材'},{...raw,id:'timber',kind:'timber',type:'panel'}];
  const frozen=JSON.stringify([raw,...others]);
  assert.deepEqual(find([raw,...others],spec),raw,marker+'：必須讀 raw kind，厚度是精確字串');
  assert.equal(JSON.stringify([raw,...others]),frozen,marker+'：唯讀核對不能正規化寫回來源');
  const wrongType={...raw,type:'panel'};delete wrongType.kind;
  assert.equal(find([wrongType],spec),null,marker+'：不能把 UI type 當 raw kind');
  for(const change of [{thickness:6},{thickness:'6.1'},{width:'915'},{length:1831}])
    assert.equal(find([{...raw,...change}],spec),null,marker+'：拒絕不符契約或尺寸的來源 '+JSON.stringify(change));
  assert.equal(find([raw,{...raw,id:'another'}],spec),null,marker+'：兩筆同值不代表唯一來源身分');
});

test('H7_ADAPTER_THRESHOLD_REOPENS_AND_CHECKS_FILL_BEFORE_PROPOSAL',async()=>{
  const marker='H7_ADAPTER_THRESHOLD_REOPENS_AND_CHECKS_FILL_BEFORE_PROPOSAL',prepare=api('prepareThreshold',marker);
  const events=[];let open=false,fill=true;
  const ui={
    async product(bid){events.push(['product',bid]);assert.equal(bid,17,marker);open=true;fill=false;},
    async check(selector,on=true){events.push(['check',selector,on]);assert.ok(open,marker+'：必須先回到來源面');assert.equal(selector,'[data-pf-field="fill"]',marker);assert.equal(on,true,marker);fill=true;},
    async click(selector){events.push(['click',selector]);assert.ok(open&&fill,marker+'：按鈕須在重新開啟後由真實勾選產生');assert.equal(selector,'[data-pf-action="propose-threshold"]',marker);},
  };
  await prepare(ui,17);
  assert.deepEqual(events,[['product',17],['check','[data-pf-field="fill"]',true],['click','[data-pf-action="propose-threshold"]']],marker+'：不得直接改 draft 或以 API 建來源');
});

test('H7_ADAPTER_NETWORK_FETCH_FAILURE_IS_ENVIRONMENT',async()=>{
  const marker='H7_ADAPTER_NETWORK_FETCH_FAILURE_IS_ENVIRONMENT',J=judge(marker),{ui,page}=makeUI(marker);
  const req=request(undefined,{errorText:'net::ERR_CONNECTION_REFUSED'});
  page.emit('request',req);page.emit('requestfailed',req);await settle();
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
});

test('H7_ADAPTER_NETWORK_ABORT_IS_ENVIRONMENT',async()=>{
  const marker='H7_ADAPTER_NETWORK_ABORT_IS_ENVIRONMENT',J=judge(marker),{ui,page}=makeUI(marker);
  // AbortSignal 在頁內被 catch 成 invalid；Node 端沒有可直接 catch 的 TimeoutError。
  const req=request(undefined,{errorText:'net::ERR_ABORTED'});
  page.emit('request',req);page.emit('requestfailed',req);await settle();
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
});

test('H7_ADAPTER_NETWORK_HTTP_FAILURE_IS_ENVIRONMENT',async()=>{
  const marker='H7_ADAPTER_NETWORK_HTTP_FAILURE_IS_ENVIRONMENT',J=judge(marker),{ui,page}=makeUI(marker);
  const req=request();page.emit('request',req);page.emit('response',response(req,503,{ok:false,error:'受控服務暫時無法回覆'}));page.emit('requestfinished',req);await settle();
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
});

test('H7_ADAPTER_NATIVE_INVALID_REMAINS_PRODUCT_GAP',async()=>{
  const marker='H7_ADAPTER_NATIVE_INVALID_REMAINS_PRODUCT_GAP',J=judge(marker),{ui,page}=makeUI(marker);
  page.message='有效產品拒絕裡含 timeout 字樣，不能靠文字猜環境分類';
  const req=request();page.emit('request',req);page.emit('response',response(req,200,{ok:false,error:page.message}));page.emit('requestfinished',req);await settle();
  await rejectedAs(ui,J.ProductGap,marker);
});

test('H7_ADAPTER_NETWORK_PREVIOUS_STEP_NOT_REUSED',async()=>{
  const marker='H7_ADAPTER_NETWORK_PREVIOUS_STEP_NOT_REUSED',J=judge(marker),{ui,page}=makeUI('H7_ADAPTER_OLD_UI');
  const old=request(undefined,{errorText:'net::ERR_CONNECTION_RESET'});
  page.emit('request',old);page.emit('requestfailed',old);await settle();
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
  ui.beginStep(marker);page.phase='confirmable';page.message='新一步有效候選';
  await assert.doesNotReject(()=>ui.phase('data-pf-status',['confirmable']),marker+'：前一步失敗不得污染新一步');
});

test('H7_ADAPTER_NETWORK_LATE_OLD_REQUEST_NOT_REUSED',async()=>{
  const marker='H7_ADAPTER_NETWORK_LATE_OLD_REQUEST_NOT_REUSED';judge(marker);
  const {ui,page}=makeUI('H7_ADAPTER_OLD_UI'),old=request(undefined,{errorText:'net::ERR_ABORTED'});
  page.emit('request',old);
  ui.beginStep(marker);page.phase='confirmable';page.message='新一步有效候選';
  page.emit('requestfailed',old);await settle();
  await assert.doesNotReject(()=>ui.phase('data-pf-status',['confirmable']),marker+'：晚到失敗須沿用 request 原擁有步驟');
});

test('H7_ADAPTER_NETWORK_FAILURE_CANNOT_REUSE_OLD_READY_PHASE',async()=>{
  const marker='H7_ADAPTER_NETWORK_FAILURE_CANNOT_REUSE_OLD_READY_PHASE',J=judge(marker),{ui,page}=makeUI(marker);
  page.phase='confirmable';
  const req=request(undefined,{errorText:'net::ERR_CONNECTION_CLOSED'});
  page.emit('request',req);page.emit('requestfailed',req);await settle();
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
});

test('H7_ADAPTER_NETWORK_FAILURE_DURING_PHASE_WAIT_IS_ENVIRONMENT',async()=>{
  const marker='H7_ADAPTER_NETWORK_FAILURE_DURING_PHASE_WAIT_IS_ENVIRONMENT',J=judge(marker),{ui,page}=makeUI(marker);
  const req=request(undefined,{errorText:'net::ERR_ABORTED'}),wait=page.waitForFunction.bind(page);
  // 保留舊 ready 階段，避免 invalid 出口的另一層守門掩蓋等待後漏核網路證據。
  page.phase='confirmable';
  page.emit('request',req);
  page.waitForFunction=async(...args)=>{page.emit('requestfailed',req);return wait(...args);};
  await rejectedAs(ui,J.EnvironmentBlocked,marker);
});

test('H7_ADAPTER_NETWORK_FAILURE_PRECEDES_MISSING_CONTROL',()=>{
  const marker='H7_ADAPTER_NETWORK_FAILURE_PRECEDES_MISSING_CONTROL',J=judge(marker),{ui,page}=makeUI(marker);
  const req=request(undefined,{errorText:'net::ERR_CONNECTION_RESET'});
  page.emit('request',req);page.emit('requestfailed',req);
  // SOURCES 等步驟沒有 phase()；網路失敗後的缺控制不得先被說成產品缺口。
  assert.throws(()=>ui.gap({reason:'受控資料讀取後找不到控制'}),error=>{
    assert.ok(error instanceof J.EnvironmentBlocked,marker+'：有明確本步 transport failure 時，缺控制不能先記產品缺口');
    return true;
  },marker);
});

test('H7_ADAPTER_BACK_WAITS_FOR_COMMIT_AND_THE_EXPECTED_PARENT',async()=>{
  const {ui,page}=makeUI('H7_ROOM_DINING_UI');
  page.oc.focus={t:'face',id:5};page.oc.stack=[{t:'face',id:3}];
  page.rooms.hasWork=true;page.rooms.busy=true;
  const clicks=[];let pending=false;
  ui.visible=async()=>true;ui.lessons=async()=>{};
  ui.click=async selector=>{
    assert.equal(selector,'#workspaceBackButton');
    assert.equal(page.rooms.busy,false,'H7_ADAPTER_BACK_WAITS_FOR_COMMIT_AND_THE_EXPECTED_PARENT');
    assert.equal(pending,false,'每層只點一次');
    clicks.push(page.oc.focus.id);pending=true;
  };
  page.waitForFunction=async(fn,arg)=>{
    if(await page.evaluate(fn,arg))return;
    if(page.rooms.busy){page.rooms.busy=false;page.rooms.hasWork=false;}
    else if(pending){page.oc.focus=page.oc.stack.pop()||null;pending=false;}
    assert.ok(await page.evaluate(fn,arg),'須等至可退出或進入預期上層');
  };
  await ui.general();
  assert.deepEqual(clicks,[5,3]);assert.equal(page.oc.focus,null);
});

test('H7_ADAPTER_STALLED_BACK_IS_HARNESS_FAILURE',async()=>{
  const marker='H7_FEATURES_UI',{ui,page}=makeUI(marker);
  page.oc.focus={t:'face',id:8};ui.visible=async()=>true;
  let clicks=0;ui.click=async()=>{clicks++;};
  await assert.rejects(()=>ui.general(),error=>
    error instanceof Judge.HarnessFailure && error.marker==='H7_NAVIGATION_NOT_CONVERGED' &&
    error.detail.step===marker && error.detail.before.focus.id===8 && error.detail.after.focus.id===8);
  assert.equal(clicks,1);
});

test('H7_ADAPTER_MISSING_GENERIC_SELECTOR_IS_HARNESS_FAILURE',async()=>{
  const marker='H7_ROOM_DINING_UI',{ui,page}=makeUI(marker);
  page.evaluate=async()=>null;
  await assert.rejects(()=>ui.target('#observation-hook'),error=>
    error instanceof Judge.HarnessFailure && error.marker==='H7_UI_INTERACTION_UNVERIFIED' &&
    error.detail.step===marker && error.detail.selector==='#observation-hook');
});

test('H7_ADAPTER_BATCH_GAP_REQUIRES_AUDITED_PRODUCT_AND_ABSENT_ENTRY',async()=>{
  const marker='H7_BATCH_UI',{ui}=makeUI(marker);
  const audited='8cba4770e03fb2fceec40680fbccf612136a1aef082e290bc4ad70cf79b4343b';
  assert.equal(typeof ui.openBatch,'function','H7_ADAPTER_BATCH_GAP_REQUIRES_AUDITED_PRODUCT_AND_ABSENT_ENTRY');
  ui.visible=async()=>false;ui.read=async()=>null;
  await assert.rejects(()=>ui.openBatch(audited),e=>e instanceof Judge.ProductGap && e.marker===marker);
  await assert.rejects(()=>ui.openBatch('a'.repeat(64)),e=>e instanceof Judge.HarnessFailure);
  ui.read=async()=>'BUTTON';
  await assert.rejects(()=>ui.openBatch(audited),e=>e instanceof Judge.HarnessFailure);
  ui.visible=async()=>true;
  let selected=null;ui.click=async selector=>{selected=selector;};
  await ui.openBatch('a'.repeat(64));assert.equal(selected,'[data-ft-batch-open]');
});

test('H7_MAIN_48C346DE_BATCH_CLASSIFICATION',async()=>{
  const marker='H7_BATCH_UI',{ui}=makeUI(marker);
  const verified='9d689cafdf5807acb9fd07cb59f6499368b6965e56a6698a756aa3347fa61a97';
  ui.visible=async()=>false;
  ui.read=async(sel,prop)=>{
    assert.equal(sel,'[data-ft-batch-open]');
    assert.equal(prop,'tagName');
    return null;
  };
  await assert.rejects(()=>ui.openBatch(verified),e=>e instanceof Judge.ProductGap && e.marker===marker,
    'H7_MAIN_48C346DE_AUDITED_BATCH_ABSENCE');
  await assert.rejects(()=>ui.openBatch(verified.slice(0,-1)+'0'),e=>e instanceof Judge.HarnessFailure);
  ui.read=async()=>'BUTTON';
  await assert.rejects(()=>ui.openBatch(verified),e=>e instanceof Judge.HarnessFailure);
  ui.visible=async()=>true;
  let clicked=null;ui.click=async s=>{clicked=s;};
  await ui.openBatch(verified);
  assert.equal(clicked,'[data-ft-batch-open]');
});
