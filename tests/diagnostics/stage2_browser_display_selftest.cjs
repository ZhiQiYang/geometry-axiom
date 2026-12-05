'use strict';

// 執行真 driver 的 SPACE callback／metadata 方法／採購指紋讀取式。
// 受控 VM 僅替代瀏覽器與資料輸入；不以 selector 字串存在與否判通過。
// 此檔是 Node 測具自測，不是 Chromium 操作或產品 acceptance。
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createRequire} = require('node:module');
const {createHash,webcrypto} = require('node:crypto');
const target = path.join(__dirname,'stage2_browser.cjs');
const present = fs.existsSync(target);
const code = present ? fs.readFileSync(target,'utf8') : '';
const localRequire = createRequire(target);
const plain = value => JSON.parse(JSON.stringify(value));
const opt = {skip:!present && '真 UI driver 未交付，前一條具名紅'};
test('H7_DISPLAY_DRIVER_PRESENT',()=>assert.ok(present,'H7_DISPLAY_DRIVER_PRESENT：尚未交付真 UI driver'));

function driverScope(globals={},meshVerifier) {
  const context=vm.createContext({module:{exports:{}},exports:{},__filename:target,__dirname,
    Buffer,URL,console,process,setTimeout,clearTimeout,
    require:name=>name==='./stage2_mesh_contract.cjs'&&meshVerifier?{verifyTimberMeshes:meshVerifier}:localRequire(name),...globals});
  vm.runInContext(code,context,{filename:target});
  return context;
}
function callbackBody(start,end) {
  const a=code.indexOf(start),b=a<0?-1:code.indexOf(end,a+start.length);
  assert.ok(a>=0&&b>a,'H7_DISPLAY_TEST_ENTRY：真 driver 的可執行片段已改動，需重核測具入口');
  return code.slice(a+start.length,b);
}
const spaceBody=()=>callbackBody("for(const r of spec.rooms)await step('SPACE_'+r.key,async check=>{","\n  });\n  const scheduleUnion=[];");

// 執行真 CALIBRATION callback；收合內容不能靠點擊座標或直接改 open 放行。
async function calibrationRun({open=false,negativeControl=null}={}) {
  const trace=[],checks=[],state={open,distance:null,unit:null,points:[]};
  const spec={page:{mmPerUnit:20},calibration:{points:[[30,30],[230,30]],distanceMm:4000}};
  const source={sourceId:'same-pdf',page:1,x:0,y:0,rot:0,mmPerPx:1,calibration:null};
  const outline={};
  Object.defineProperty(outline,'open',{get:()=>state.open,set:()=>{throw Error('H7_CALIBRATION_TEST_DOM_WRITE：須真點 summary，不能直接改 open');}});
  const pageScope=vm.createContext({oc:{focus:{id:7}},ReferenceWorkspace:{active:()=>source},
    document:{querySelector:s=>s==='#refOutlineDetails'?outline:null}});
  const evaluate=async(fn,arg)=>{pageScope.argument=arg;return vm.runInContext('('+fn.toString()+')(argument)',pageScope);};
  const ui={page:{evaluate},
    tab:async name=>trace.push(['tab',name]),right:async()=>trace.push(['right']),
    drawPoint:async p=>{trace.push(['point',plain(p)]);state.points.push(plain(p));},
    fill:async(sel,value)=>{trace.push(['fill',sel,value]);assert.equal(sel,'#ulCalibDist');state.distance=value;},
    pick:async(sel,value)=>{trace.push(['pick',sel,value]);assert.equal(sel,'#ulCalibUnit');state.unit=value;},
    click:async sel=>{
      trace.push(['click',sel]);
      if(sel==='#refOutlineDetails > summary'){state.open=!state.open;return;}
      if(sel==='#refFit'&&!state.open)throw Error('H7_CALIBRATION_TEST_COLLAPSED_CONTROL');
      if(sel==='#ulCalibApply'){
        assert.equal(state.unit,'mm');assert.deepEqual(state.points,spec.calibration.points);
        source.mmPerPx=state.distance/200;
        source.calibration={distanceMm:state.distance,points:plain(state.points)};
      }
    },
    wait:async(fn,arg)=>assert.equal(await evaluate(fn,arg),true,'H7_CALIBRATION_TEST_WAIT')};
  const scope=driverScope({ui,spec,negativeControl,sourcePage:null,pdfHash:source.sourceId,observations:{}});
  const prototype=vm.runInContext('UI.prototype',scope);
  ui.read=prototype.read.bind(ui);
  if(typeof prototype.fitReference==='function')ui.fitReference=prototype.fitReference.bind(ui);
  const body=callbackBody("await step('CALIBRATION',async check=>{","\n  });\n  for(const r of spec.rooms)await step('ROOM_'");
  const execute=vm.runInContext('(async check=>{'+body+'\n})',scope);
  let error=null;
  try {await execute((name,passed,detail)=>{
    checks.push({name,passed,detail:plain(detail)});
    if(!passed)throw Object.assign(Error('H7_CALIBRATION_'+name),{marker:'H7_CALIBRATION_'+name});
  });} catch(e){error=e;}
  return {trace,checks,error,state,source,ui};
}

test('H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK',opt,async()=>{
  const marker='H7_BROWSER_CALIBRATION_EXPANDS_OUTLINE_WITH_REAL_SUMMARY_CLICK';
  for(const open of [false,true]){
    const result=await calibrationRun({open});
    assert.equal(result.error,null,marker+'：收合祖先不能誤報成產品遮擋');
    const summary=result.trace.findIndex(e=>e[0]==='click'&&e[1]==='#refOutlineDetails > summary');
    const fit=result.trace.findIndex(e=>e[0]==='click'&&e[1]==='#refFit');
    assert.ok(fit>=0,marker+'：保留真實取景操作');
    assert.equal(result.trace.filter(e=>e[0]==='click'&&e[1]==='#refOutlineDetails > summary').length,open?0:1,
      marker+'：收合才點開，已開啟不能點成收合');
    if(!open)assert.ok(summary>=0&&summary<fit,marker+'：先真點 summary，再點內部按鈕');
    assert.equal(result.state.open,true,marker);
    assert.deepEqual(result.checks.map(c=>[c.name,c.passed]),[['20MM_PER_UNIT',true],['SAME_SOURCE',true]],marker);
  }
});

test('H7_BROWSER_CALIBRATION_NEGATIVE_REACHES_RATIO_ASSERTION',opt,async()=>{
  const marker='H7_BROWSER_CALIBRATION_NEGATIVE_REACHES_RATIO_ASSERTION';
  const result=await calibrationRun({negativeControl:'calibration'});
  assert.equal(result.error?.marker,'H7_CALIBRATION_20MM_PER_UNIT',marker+'：不能先死在收合控制');
  assert.equal(result.source.calibration?.distanceMm,4001,marker+'：只改實際操作的輸入');
  assert.deepEqual(result.checks.map(c=>[c.name,c.passed]),[['20MM_PER_UNIT',false]],marker+'：期待仍是 4000 mm／20 mm 每圖面單位');
});

test('H7_BROWSER_REFERENCE_FIT_REOPENS_AFTER_INSPECTOR_REBUILD',opt,async()=>{
  const marker='H7_BROWSER_REFERENCE_FIT_REOPENS_AFTER_INSPECTOR_REBUILD';
  const result=await calibrationRun();
  assert.equal(result.error,null,marker);
  assert.equal(typeof result.ui.fitReference,'function',marker+'：缺少可重入的實際取景操作');
  result.state.open=false; // 受控新 DOM；不改產品頁的 details。
  await assert.doesNotReject(()=>result.ui.fitReference(),marker+'：重新繪製的檢查器須重新讀取 disclosure 狀態');
  assert.equal(result.trace.filter(e=>e[0]==='click'&&e[1]==='#refOutlineDetails > summary').length,2,marker);
  assert.equal(result.trace.filter(e=>e[0]==='click'&&e[1]==='#refFit').length,2,marker);
});

test('H7_BROWSER_REFERENCE_FIT_ON_A_SHARED_ROOM',opt,async()=>{
  const trace=[];
  let method='manual',open=false;
  const ui={
    tab:async name=>trace.push(name),
    read:async(selector,key)=>{
      if(selector==='#roomNewMethod'&&key==='value')return method;
      if(selector==='#refOutlineDetails'&&key==='open')return method==='candidates'?open:null;
      throw Error('未識別的讀取 '+selector);
    },
    pick:async(selector,value)=>{
      assert.equal(selector,'#roomNewMethod');
      method=value;open=false;trace.push(value);
    },
    click:async selector=>{
      if(selector==='#refOutlineDetails > summary'&&method==='candidates')open=!open;
      else if(selector!=='#refFit'||method!=='candidates'||!open)throw Error('共享房間目前無法操作 '+selector);
      trace.push(selector);
    },
  };
  const fit=vm.runInContext('UI.prototype.fitReference',driverScope());
  await assert.doesNotReject(()=>fit.call(ui),'H7_BROWSER_REFERENCE_FIT_ON_A_SHARED_ROOM：須經可見操作取景');
  assert.deepEqual(trace,['underlay','candidates','#refOutlineDetails > summary','#refFit','manual'],
    'H7_BROWSER_REFERENCE_FIT_ON_A_SHARED_ROOM：取景後保留人工描繪模式，不啟動候選分析');
});

test('H7_BROWSER_FITS_THE_OBJECT_CANVAS_BEFORE_SELECTING_A_ROOM_CARD',opt,async()=>{
  const selectFace=vm.runInContext('UI.prototype.face',driverScope());
  for(const listShown of [false,true]){
    const trace=[];
    let cardInView=false,focused=false;
    const row='.object-row[data-kind="boundary"][data-id="4"]',card='.ocard[data-kind="boundary"][data-id="4"]';
    const ui={
      page:{evaluate:async()=>focused},general:async()=>{},lessons:async()=>{},
      visible:async selector=>selector===row?listShown:selector==='#inspEnter',
      key:async key=>{trace.push(key);assert.equal(key,'f');cardInView=true;},
      click:async(selector,count=1)=>{
        trace.push([selector,count]);
        if(selector===card&&!cardInView)throw Error('面卡位於視窗以外');
        if(selector===row||selector==='#inspEnter')focused=true;
      },
      right:async()=>{},wait:async()=>assert.equal(focused,true),
    };
    await assert.doesNotReject(()=>selectFace.call(ui,4),'H7_BROWSER_FITS_THE_OBJECT_CANVAS_BEFORE_SELECTING_A_ROOM_CARD');
    assert.deepEqual(trace,listShown?[[row,2]]:['f',[card,1],['#inspEnter',1]]);
  }
});

test('H7_BROWSER_RECHECKS_A_VISIBLE_LESSON_AFTER_A_BODY_HIT',opt,async()=>{
  const {target,interactionFailure}=vm.runInContext('UI.prototype',driverScope());
  const obscured={hit:false,disabled:false,scroll:null,hitElement:'BODY'};
  const ready={hit:true,disabled:false,x:337,y:358};
  let reads=0;
  const ui={page:{evaluate:async()=>++reads===1?obscured:ready},pause:async()=>{},
    marker:'H7_FEATURES_UI',transportGuard:()=>{},interactionFailure};
  await assert.doesNotReject(async()=>assert.equal(await target.call(ui,'.guidance-dismiss'),ready),
    'H7_BROWSER_RECHECKS_A_VISIBLE_LESSON_AFTER_A_BODY_HIT');
  assert.equal(reads,2);
  reads=0;
  const sameObstruction=error=>{
    assert.equal(error.marker,'H7_UI_INTERACTION_UNVERIFIED');
    assert.deepEqual(error.detail.state,obscured);
    return true;
  };
  await assert.rejects(()=>target.call(ui,'#someOtherControl'),sameObstruction);
  assert.equal(reads,1);
  reads=0;ui.page.evaluate=async()=>{reads++;return obscured;};
  await assert.rejects(()=>target.call(ui,'.guidance-dismiss'),sameObstruction);
  assert.ok(reads>1&&reads<=60,'教學一直被擋仍應在原嘗試次數內具名失敗');
});

test('H7_BROWSER_COMPARES_NATIVE_JSON_FIELDS_INDEPENDENTLY_OF_KEY_ORDER',opt,()=>{
  const equal=vm.runInContext('equal',driverScope());
  const expected={parameterId:1,fieldId:2};
  assert.equal(equal({fieldId:2,parameterId:1},expected),true,
    'H7_BROWSER_COMPARES_NATIVE_JSON_FIELDS_INDEPENDENTLY_OF_KEY_ORDER');
  for(const wrong of [{fieldId:1,parameterId:2},{fieldId:2,parameterId:'1'},{parameterId:1},{...expected,extra:0}]){
    assert.equal(equal(wrong,expected),false);
  }
  assert.equal(equal([1,2],[2,1]),false,'陣列順序仍屬內容');
});

test('H7_BROWSER_SCROLLS_A_CLIPPED_FACE_TOOLBAR_WITH_A_REAL_HORIZONTAL_WHEEL',opt,async()=>{
  let offset=0;
  const toolbar={scrollWidth:550,clientWidth:230,scrollHeight:44,clientHeight:44,
    getBoundingClientRect:()=>({left:8,right:238,top:48,bottom:92,width:230,height:44})};
  const button={parentElement:toolbar,contains:()=>false,
    getBoundingClientRect:()=>({left:300-offset,right:365-offset,top:48,bottom:92,width:65,height:44})};
  const overlay={id:'faceGridToggle'};
  const doc={querySelectorAll:()=>[button],elementFromPoint:x=>x<238?button:overlay};
  const browser=vm.createContext({document:doc,innerWidth:390,innerHeight:844,
    getComputedStyle:e=>({overflowX:e===toolbar?'auto':'visible',overflowY:'visible',visibility:'visible'})});
  const target=vm.runInContext('UI.prototype.target',driverScope());
  const ui={page:{evaluate:async(fn,arg)=>{browser.arg=arg;return vm.runInContext('('+fn.toString()+')(arg)',browser);}},
    mouse:async(type,x,y,delta)=>{
      assert.equal(type,'mouseWheel');assert.ok(x>=8&&x<238&&y>=48&&y<92);
      assert.ok(delta.deltaX>0);assert.equal(delta.deltaY,0);offset+=delta.deltaX;
    },pause:async()=>{},gap:detail=>{throw Error(detail.reason);}};
  await assert.doesNotReject(async()=>assert.equal((await target.call(ui,'[data-face-tool="hole"]')).hit,true),
    'H7_BROWSER_SCROLLS_A_CLIPPED_FACE_TOOLBAR_WITH_A_REAL_HORIZONTAL_WHEEL');
  assert.ok(offset>0);
});

test('H7_BROWSER_USES_THE_OBJECT_LIST_WHEN_A_SELECTION_SHEET_COVERS_CARDS',opt,async()=>{
  const row='.object-row[data-kind="boundary"][data-id="5"]',trace=[];
  let drawer=false,entered=false;
  const pageScope=vm.createContext({oc:{focus:null},document:{body:{classList:{contains:name=>
    name==='canvas-has-inspector'||(name==='drawer-left-open'&&drawer)}}}});
  const select=vm.runInContext('UI.prototype.face',driverScope());
  const ui={page:{evaluate:async(fn,arg)=>{pageScope.arg=arg;return vm.runInContext('('+fn.toString()+')(arg)',pageScope);}},
    general:async()=>{},lessons:async()=>{},key:async()=>{},visible:async s=>s==='#toggleLeft'||(s===row&&drawer),
    click:async(s,n=1)=>{
      trace.push([s,n]);if(s==='#toggleLeft'){drawer=true;return;}
      assert.ok(s===row&&drawer&&n===2,'選取資訊擋住卡片，須經物件清單進入');
      entered=true;drawer=false;
    },wait:async()=>assert.equal(entered,true)};
  await assert.doesNotReject(()=>select.call(ui,5),'H7_BROWSER_USES_THE_OBJECT_LIST_WHEN_A_SELECTION_SHEET_COVERS_CARDS');
  assert.deepEqual(trace,[['#toggleLeft',1],[row,2]]);
});

test('H7_BROWSER_REACHES_CONFIRM_BELOW_A_LONG_NATIVE_COMPARISON',opt,async()=>{
  let offset=0,actions=0;
  const pane={scrollWidth:300,clientWidth:300,scrollHeight:52000,clientHeight:800,
    getBoundingClientRect:()=>({left:1090,right:1390,top:60,bottom:860,width:300,height:800})};
  const button={parentElement:pane,contains:()=>false,
    getBoundingClientRect:()=>({left:1120,right:1220,top:50000-offset,bottom:50040-offset,width:100,height:40})};
  const doc={querySelectorAll:()=>[button],elementFromPoint:(x,y)=>y>=60&&y<860?button:null};
  const browser=vm.createContext({document:doc,innerWidth:1400,innerHeight:900,
    getComputedStyle:e=>({overflowX:'visible',overflowY:e===pane?'auto':'visible',visibility:'visible'})});
  const target=vm.runInContext('UI.prototype.target',driverScope());
  const ui={page:{evaluate:async(fn,arg)=>{browser.arg=arg;return vm.runInContext('('+fn.toString()+')(arg)',browser);}},
    mouse:async(type,x,y,delta)=>{assert.equal(type,'mouseWheel');assert.ok(x>=1090&&x<1390&&y>=60&&y<860);
      assert.ok(delta.deltaY>0);offset+=delta.deltaY;actions++;},pause:async()=>{},gap:d=>{throw Error(d.reason);}};
  await assert.doesNotReject(async()=>assert.equal((await target.call(ui,'[data-pf-action="confirm"]')).hit,true),
    'H7_BROWSER_REACHES_CONFIRM_BELOW_A_LONG_NATIVE_COMPARISON');
  assert.ok(actions>0&&actions<60);
});

test('H7_BROWSER_DISMISSES_THE_PARAMETER_GRID_LESSON_BEFORE_PREVIEW',opt,async()=>{
  const lessons=vm.runInContext('UI.prototype.lessons',driverScope());
  const close='#paramGridLessonClose',general='.guidance-dismiss';
  const open=new Set([close,general]),clicks=[];
  const ui={visible:async s=>open.has(s),click:async s=>{
    assert.ok(open.has(s),'只准點頁面上尚未關閉的教學');clicks.push(s);open.delete(s);
  }};
  await lessons.call(ui);
  assert.deepEqual(clicks,[close,general],'H7_BROWSER_DISMISSES_THE_PARAMETER_GRID_LESSON_BEFORE_PREVIEW');
  await lessons.call(ui);
  assert.equal(clicks.length,2,'已讀提示不再點');
});

async function spaceRun({open=false,phase='preview',stopAtPreview=false,meshVerdict=true}={}) {
  const trace=[],checks=[],member={id:17,surface:99,L:100,A:27,B:33},room={bid:7,chain:{hostId:99}};
  const reference={id:17,geometry:{surface:99,origin:[0,0,0],axes:[[1,0,0],[0,1,0],[0,0,1]],length:100,A:27,B:33}};
  // 這裡刻意不是八點箱；mesh 本體由另一套獨立裁判自測，這條只測真 flow 是否接到該裁判。
  const objects=[{root:{kind:'timber',id:17},vertices_mm:[[0,0,0],[100,0,0],[0,27,0],[100,27,0],[0,0,33],[100,0,33],[0,27,33],[100,27,33],[50,0,0]]}];
  const model={id:'model-1',input:{timbers:[{id:17}]},result:{timbers:{derived:{objects}}}};
  const state={open,phase:'ready',metaReads:0},boundary={};
  Object.defineProperty(boundary,'open',{get:()=>state.open,set:()=>{throw Error('H7_DISPLAY_TEST_DOM_WRITE：必須真點 summary');}});
  const status={textContent:'原生拒絕：本次明選角材未完整產生。'};
  const pageScope=vm.createContext({SpaceModelWorkspace:{snapshot:()=>({phase:state.phase,timberCandidates:[{id:17}]})},
    document:{querySelector:s=>s==='#smBoundaryAdvanced'?boundary:s==='#smStatus'?status:null,
      getElementById:id=>id==='smBoundaryAdvanced'?boundary:id==='smStatus'?status:null,
      querySelectorAll:s=>s==='[data-sm-edge]'?[{getAttribute:()=> '0'},{getAttribute:()=> '1'}]:[]}});
  const evaluate=async(fn,arg)=>{pageScope.argument=arg;return vm.runInContext('('+fn.toString()+')(argument)',pageScope);};
  const stop=Object.assign(Error('H7_DISPLAY_TEST_STOP'),{stop:true});
  const ui={page:{evaluate},metadata:async()=>({models:state.metaReads++?[model]:[]}),
    face:async id=>trace.push(['face',id]),tab:async name=>trace.push(['tab',name]),pause:async()=>{},visible:async()=>false,
    read:async(sel,key='textContent')=>evaluate(([s,k])=>document.querySelector(s)?.[k]??null,[sel,key]),
    fill:async(sel,value)=>trace.push(['fill',sel,value]),
    pick:async(sel,value)=>{trace.push(['pick',sel,value]);if(['#smFloor','#smCeiling'].includes(sel)&&!state.open)throw Error('H7_DISPLAY_TEST_COLLAPSED_CONTROL');},
    check:async(sel,on=true)=>{trace.push(['check',sel,on]);if(sel.startsWith('[data-sm-edge=')&&!state.open)throw Error('H7_DISPLAY_TEST_COLLAPSED_EDGE');},
    click:async sel=>{trace.push(['click',sel]);if(sel==='#smBoundaryAdvanced > summary'){state.open=!state.open;return;}
      if(sel==='#smPreview'){if(stopAtPreview)throw stop;state.phase=phase;}
      if(sel==='#smCreate')state.phase='created';},
    wait:async(fn,arg)=>assert.equal(await evaluate(fn,arg),true,'H7_DISPLAY_TEST_WAIT'),
    gap:detail=>{throw Object.assign(Error('H7_DISPLAY_TEST_PRODUCT_GAP'),{detail});}};
  const verifierCalls=[];
  const meshVerifier=(mesh,refs)=>{verifierCalls.push({mesh:plain(mesh),refs:plain(refs)});return {ok:meshVerdict,errors:meshVerdict?[]:['H7_DISPLAY_TEST_MESH_REJECT'],corners:[[0,0,0],[100,27,33]],meshes:[]};};
  const scope=driverScope({ui,r:{key:'bedroom1',label:'房一',holes:[]},roomState:()=>room,nativeMembers:[member],
    observations:{native:{references:{timbers:[reference]}}},spec:{roomBottomZMm:0,roomTopZMm:3000},artifacts:{json:async()=>{}}},meshVerifier);
  const execute=vm.runInContext('(async check=>{'+spaceBody()+'\n})',scope);
  let error=null;
  try {await execute((name,passed,detail)=>{checks.push({name,passed,detail:plain(detail)});if(name==='NATIVE_GEOMETRY')throw stop;});}
  catch(e){if(!e.stop)error=e;}
  return {trace,checks,error,open:state.open,verifierCalls,objects,reference,message:status.textContent};
}

test('H7_BROWSER_SPACE_EXPANDS_BOUNDARY_WITH_REAL_SUMMARY_CLICK',opt,async()=>{
  const closed=await spaceRun({stopAtPreview:true});
  assert.equal(closed.error,null,'H7_BROWSER_SPACE_EXPANDS_BOUNDARY_WITH_REAL_SUMMARY_CLICK：收合控制不能誤紅');
  const summary=closed.trace.findIndex(e=>e[0]==='click'&&e[1]==='#smBoundaryAdvanced > summary');
  const floor=closed.trace.findIndex(e=>e[0]==='pick'&&e[1]==='#smFloor');
  assert.ok(summary>=0&&summary<floor,'H7_BROWSER_SPACE_EXPANDS_BOUNDARY_WITH_REAL_SUMMARY_CLICK：先真點展開，再明選用途');
  assert.equal(closed.open,true);
  const opened=await spaceRun({open:true,stopAtPreview:true});
  assert.equal(opened.error,null);
  assert.equal(opened.trace.filter(e=>e[0]==='click'&&e[1]==='#smBoundaryAdvanced > summary').length,0,'已開啟時不可點成收合');
});

test('H7_BROWSER_SPACE_REJECTION_PRESERVES_ACTUAL_STATUS_TEXT',opt,async()=>{
  const result=await spaceRun({open:true,phase:'error'});
  assert.ok(result.error?.detail,'H7_BROWSER_SPACE_REJECTION_PRESERVES_ACTUAL_STATUS_TEXT：應保留產品拒絕');
  assert.equal(result.error.detail.message,result.message,'H7_BROWSER_SPACE_REJECTION_PRESERVES_ACTUAL_STATUS_TEXT：讀實際狀態節點');
});

test('H7_BROWSER_PURCHASE_FINGERPRINT_USES_PRODUCT_GLOBAL',opt,async()=>{
  const application=localRequire('../../geometry-app/application.js'),reads=[];
  const settings={kerf:3,allowance:2,minRemnant:500,stockTypes:[{key:1,name:'試驗料',section:[27,33],material:null,length:6000,endTrim:10}],remnants:[],nextStockKey:2,nextRemnantKey:1};
  const pageScope=vm.createContext({GeometryApplication:application,crypto:webcrypto,TextEncoder,
    ReferenceWorkspace:{readFeatureAttachment:kind=>{reads.push(kind);return plain(settings);}}});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../../geometry-web/cutting-settings.js'),'utf8'),pageScope,{filename:'cutting-settings.js'});
  const page={evaluate:async fn=>vm.runInContext('('+fn.toString()+')()',pageScope)};
  const scope=driverScope({ui:{page}});
  const line=code.split('\n').find(s=>s.trimStart().startsWith('const settingsFingerprint='));
  assert.ok(line,'H7_DISPLAY_TEST_ENTRY：採購指紋讀取式不存在');
  let value,error=null;
  try{value=await vm.runInContext('(async()=>{'+line+'\nreturn settingsFingerprint;})()',scope);}catch(e){error=e;}
  assert.equal(error,null,'H7_BROWSER_PURCHASE_FINGERPRINT_USES_PRODUCT_GLOBAL：必須呼叫產品實際公開模組');
  const expected=createHash('sha256').update(vm.runInContext('CuttingSettings.canonical',pageScope)(settings)).digest('hex');
  assert.equal(value,expected,'H7_BROWSER_PURCHASE_FINGERPRINT_USES_PRODUCT_GLOBAL');
  assert.deepEqual(reads,['cutting-settings']);
});

function metadataFixture() {
  const page={id:'page-1',sourceId:'pdf-1',page:1,imgW:600,imgH:800,crop:[0,0,600,800],mmPerPx:20,x:0,y:0,rot:0,opacity:.7,locked:false,
    calibration:{points:[[30,30],[230,30]],distanceMm:4000},reviewRequired:false,records:[],src:'blob:old-runtime'};
  const projection={placement_id:11,projection:{kind:'space-boundary-plan',view:'top',region:'interior',wallSide:'outside'}};
  const context={sources:new Map([['pdf-1',{meta:{id:'pdf-1',name:'house.pdf'},bytes:new Uint8Array([1,2])}]]),
    groups:new Map([['internal-key-1',{activePageId:page.id,pages:[page]}]]),faceProjections:new Map([['internal-key-1',[projection]],['internal-key-2',[{...plain(projection),placement_id:12}]]])};
  const history={frame:{ids:new Map([[7,'internal-key-1'],[9,'internal-key-2']])}};
  const workspace={context:()=>context,history,getProjectState:()=>({id:'project-1',dirty:true,contextToken:'runtime-token'}),
    getFaceProjections:bid=>plain(context.faceProjections.get(history.frame.ids.get(bid))||[]),
    readFeatureAttachment:()=>null,getSpaceModels:()=>[]};
  return {page,projection,context,history,workspace};
}
async function metadata(workspace) {
  const pageScope=vm.createContext({ReferenceWorkspace:workspace});
  const page={evaluate:async fn=>vm.runInContext('('+fn.toString()+')()',pageScope)};
  const scope=driverScope();
  return plain(await vm.runInContext('UI.prototype.metadata',scope).call({page}));
}

test('H7_BROWSER_METADATA_PRESERVES_PAGE_CALIBRATION_AND_LIVE_PROJECTIONS',opt,async()=>{
  const f=metadataFixture(),before=await metadata(f.workspace),page=plain(f.page);delete page.src;
  assert.deepEqual(before.faces,[{bid:7,activePageId:'page-1',pages:[page]}],'H7_BROWSER_METADATA_PRESERVES_PAGE_CALIBRATION_AND_LIVE_PROJECTIONS：保存欄位須包含底圖與校準');
  assert.deepEqual(before.faceProjections,[{bid:7,...plain(f.projection)},{bid:9,...plain(f.projection),placement_id:12}],'H7_BROWSER_METADATA_PRESERVES_PAGE_CALIBRATION_AND_LIVE_PROJECTIONS：含沒有底圖的面投影');
  f.page.calibration.distanceMm=4001;
  assert.notDeepEqual(await metadata(f.workspace),before,'校準差一毫米必須可見');
  f.page.calibration.distanceMm=4000;f.page.mmPerPx=21;
  assert.notDeepEqual(await metadata(f.workspace),before,'比例不同必須可見');
  f.page.mmPerPx=20;f.projection.projection.view='bottom';
  assert.notDeepEqual(await metadata(f.workspace),before,'live 投影用途不同必須可見');
});

test('H7_BROWSER_METADATA_IGNORES_REGENERATED_INTERNAL_KEYS_ONLY',opt,async()=>{
  const f=metadataFixture(),before=await metadata(f.workspace);
  f.context.groups=new Map([['new-key-1',f.context.groups.get('internal-key-1')]]);
  f.context.faceProjections=new Map([['new-key-2',f.context.faceProjections.get('internal-key-2')],['new-key-1',f.context.faceProjections.get('internal-key-1')]]);
  f.history.frame.ids=new Map([[9,'new-key-2'],[7,'new-key-1']]);f.page.src='blob:new-runtime';
  f.workspace.getProjectState=()=>({id:'project-1',dirty:false,contextToken:'new-runtime-token'});
  assert.deepEqual(await metadata(f.workspace),before,'H7_BROWSER_METADATA_IGNORES_REGENERATED_INTERNAL_KEYS_ONLY：冷開 key 與 blob 位址不是保存內容');
});

test('H7_BROWSER_SPACE_FLOW_CALLS_COMPLETE_MESH_VERIFIER',opt,async()=>{
  const result=await spaceRun({open:true});
  assert.equal(result.error,null);
  assert.equal(result.verifierCalls.length,1,'H7_BROWSER_SPACE_FLOW_CALLS_COMPLETE_MESH_VERIFIER：必須由真 SPACE callback 呼叫新裁判');
  assert.deepEqual(result.verifierCalls[0],{mesh:result.objects,refs:[result.reference]});
  assert.equal(result.checks.find(c=>c.name==='NATIVE_GEOMETRY')?.passed,true,'H7_BROWSER_SPACE_FLOW_CALLS_COMPLETE_MESH_VERIFIER');
});

test('H7_BROWSER_SPACE_FLOW_KEEPS_MESH_REJECTION',opt,async()=>{
  const result=await spaceRun({open:true,meshVerdict:false});
  assert.equal(result.error,null);
  assert.equal(result.verifierCalls.length,1,'H7_BROWSER_SPACE_FLOW_KEEPS_MESH_REJECTION：必須採用同一裁判');
  const check=result.checks.find(c=>c.name==='NATIVE_GEOMETRY');
  assert.equal(check?.passed,false,'H7_BROWSER_SPACE_FLOW_KEEPS_MESH_REJECTION：不能把裁判拒絕改為通過');
  assert.deepEqual(check.detail.comparison.errors,['H7_DISPLAY_TEST_MESH_REJECT']);
});
