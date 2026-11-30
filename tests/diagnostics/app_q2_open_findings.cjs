'use strict';
/* #118 app.js 第二段審查（2026-11-30）尚未修正的三項：只交測試（T），等修法取捨定案。
 * 執行 app.js 裡實際的函式本文（從原始碼取出、在 vm 裡跑）；DOM、原生回覆是有限替身，不跑瀏覽器或原生幾何。
 * 在現行 main 上預期失敗（結束碼 1），失敗訊息帶具名 marker：
 *   APP_Q2_SLOT_NAVIGATION_REJECT_ZERO_STATE   空槽「＋放置」導航被拒後仍留下 pendingSlot／成功狀態，或已清空 stack、切矩形工具
 *   APP_Q2_FACE_GUIDES_READ_FAILURE_VISIBLE    feLoadGuides 讀取失敗時先清空已發布的角材／網格快照，且沒有任何可見錯誤
 *   APP_Q2_SPACE_PROJECTION_REPLY_FAILURE_VISIBLE  三視圖讀取回覆 ok:false 時先清空舊投影，錯誤被吞掉
 * 不在 CI suite 內；修法定案後再移入既有 suite。
 * node tests/diagnostics/app_q2_open_findings.cjs [app.js 路徑] */
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2]||path.join(__dirname,'../../geometry-web/app.js'),'utf8');
function between(text,start,end){const i=text.indexOf(start),j=text.indexOf(end,i);assert.ok(i>=0&&j>i,'production boundary exists: '+start);return text.slice(i,j);}

/* ---- 第 3 項：空槽導航 ---- */
const navigationSource=between(source,'async function enterFocus(t, id, options = {}) {','/* Shared normal navigation lifecycle');
const slotStart='b.addEventListener("click", async () => {\n      const presetName';
const slotSource=between(source,slotStart,'\n    });\n  }\n}\n\n/* 三視圖全開').slice('b.addEventListener("click", '.length)+'\n}';
function slotHarness({draftGate=true,panelClose=true,freeFace=true}={}){
  const status=[],tools=[];
  const prior={t:'space',id:1},outer={t:'space',id:7};
  const oc={focus:prior,stack:[outer],navigationSequence:0,drawTool:null,bmap:{},faces:freeFace?[{kind:'boundary',placed:false,id:5}]:[]};
  // A previous face workspace may still have its placement form in the shared inspector.
  const placeU={value:'old-u'},placeV={value:'old-v'};
  const elements={faceInspectorContent:{querySelector:selector=>selector==='#placeU'?placeU:selector==='#placeV'?placeV:null},
    canvasModeHint:{hidden:true,querySelector:()=>({textContent:''})}};
  const sandbox={oc,fe:{},innerWidth:1200,sp:{id:1},b:{dataset:{slotPreset:'floor',slotLabel:'地板'}},
    window:{DraftGate:{ask:()=>draftGate},PanelFillWorkspace:{close:()=>panelClose?undefined:false},FramingWorkspace:{close:()=>undefined}},
    $:id=>elements[id],setStatus:message=>status.push(message),toast(){},setOcTool:tool=>{tools.push(tool);oc.drawTool=tool;},
    PLACE_PRESETS:{floor:{u:'+y',v:'+x'}},updatePlaceValid(){},openPanel(){},
    ReferenceWorkspace:{context:()=>({id:'context'})},clearCanvasSelections(){},closePanels(){},syncCompositionLayout(){},renderCanvasModeHint(){},
    api:async()=>({ok:true,loops:[]}),openFaceWorkspace:async()=>{},openSpaceWorkspace:async()=>{},drawObjects(){},
    finishFocusExit:next=>{oc.focus=next;},finishObjectCanvasExit(){},objectCanvasHelp:()=>'help'};
  vm.runInNewContext(`let pendingSlot=null;\n${navigationSource}\nvar click=${slotSource};\nvar pending=()=>pendingSlot;`,sandbox,{filename:'space-slot.production.js'});
  return {click:sandbox.click,pending:sandbox.pending,oc,prior,outer,status,tools,placeU,placeV};
}
function assertSlotUnchanged(h,label){
  const actual={pendingSlot:h.pending(),focus:h.oc.focus===h.prior?'unchanged':h.oc.focus,stack:h.oc.stack,tools:h.tools,status:h.status,u:h.placeU.value,v:h.placeV.value};
  assert.deepEqual(actual,{pendingSlot:null,focus:'unchanged',stack:[h.outer],tools:[],status:[],u:'old-u',v:'old-v'},
    `APP_Q2_SLOT_NAVIGATION_REJECT_ZERO_STATE: ${label} 後暫態已改變 ${JSON.stringify(actual)}`);
}
test('APP_Q2_SLOT_NAVIGATION_REJECT_ZERO_STATE DraftGate.ask() false',async()=>{const h=slotHarness({draftGate:false});await h.click();assertSlotUnchanged(h,'DraftGate 拒絕');});
test('APP_Q2_SLOT_NAVIGATION_REJECT_ZERO_STATE PanelFillWorkspace.close() false',async()=>{const h=slotHarness({panelClose:false});await h.click();assertSlotUnchanged(h,'PanelFill close() 拒絕');});
test('APP_Q2_SLOT_NAVIGATION_REJECT_ZERO_STATE leaveFocus() null without a free face',async()=>{const h=slotHarness({panelClose:false,freeFace:false});await h.click();assertSlotUnchanged(h,'leaveFocus() 拒絕');});
test('control: accepted slot navigation selects the free face and its preset',async()=>{
  const h=slotHarness();await h.click();
  assert.equal(h.pending().bid,5);assert.equal(h.oc.focus.id,5);assert.deepEqual([h.placeU.value,h.placeV.value],['+y','+x']);
  assert.deepEqual(h.status,['槽位「地板」：已選游離面 5，已帶入「地板」預設 u/v']);
});

/* ---- 第 6 項：feLoadGuides ---- */
const loadSource=between(source,'async function feLoadGuides() {','/* GEO-191:角材 A0');
function referencesReply(){return {ok:true,sourceFingerprint:'fp',guides:[],specs:[],engineeringSources:[],
  timbers:[{id:31,role:'primary',definition:{},geometry:{surface:2,length:900}}],grids:[{id:4,surface:2,indexSpace:'line'}]};}
function loadHarness(replies){
  const notices=[];
  const previous={timbers:[{id:31,surface:2,L:900}],grids:[{id:4,surface:2,references:[{timber:31,axis:'u',index:2}]}]};
  const fe={guidesLoadSeq:0,guides:[],specs:[],timbers:previous.timbers,grids:previous.grids,timberReferenceData:{},timberSelection:new Set(),sel:null};
  const reply=command=>replies[command]?.()??{ok:true};
  const sandbox={fe,oc:{edit:{bid:1},focus:{t:'face',id:1}},connection:{session:'s'},feSid:()=>2,
    ReferenceWorkspace:{context:()=>'context',history:{frame:'frame'}},GridRuleLines:{clear(){}},ReferenceVisibility:{prune(){}},
    toast:message=>notices.push(message),setStatus:message=>notices.push(message),
    api:async command=>reply(command),apiRequest:async command=>reply(command)};
  vm.runInNewContext(loadSource,sandbox,{filename:'fe-load-guides.production.js'});
  return {load:sandbox.feLoadGuides,fe,previous,notices};
}
const loadFailures={
  'references ok:false':{references:()=>({ok:false,error:'references 讀取失敗'})},
  'source-inspect ok:false':{references:referencesReply,dump:()=>({ok:true,text:'place 31 on 2 at-line grid 4 u 2\n'}),'source-inspect':()=>({ok:false,error:'來源索引讀取失敗'})},
  'source fingerprint mismatch':{references:referencesReply,dump:()=>({ok:true,text:'place 31 on 2 at-line grid 4 u 2\n'}),'source-inspect':()=>({ok:true,revision:3,sourceFingerprint:'other'})},
  'dump ok:false':{references:referencesReply,dump:()=>({ok:false,error:'dump 讀取失敗'}),'source-inspect':()=>({ok:true,revision:3,sourceFingerprint:'fp'})},
};
for(const [label,replies] of Object.entries(loadFailures))test(`APP_Q2_FACE_GUIDES_READ_FAILURE_VISIBLE ${label}`,async()=>{
  const h=loadHarness(replies);await h.load();
  const keptSnapshot=h.fe.timbers===h.previous.timbers&&h.fe.grids===h.previous.grids;
  const gridReferences=h.fe.grids.map(g=>g.references);
  assert.ok(keptSnapshot||h.notices.length,
    `APP_Q2_FACE_GUIDES_READ_FAILURE_VISIBLE: ${label} 後角材 ${h.fe.timbers.length} 支、網格引用 ${JSON.stringify(gridReferences)}，且沒有任何可見錯誤`);
});
test('control: a complete read publishes timbers and grid references',async()=>{
  const h=loadHarness({references:referencesReply,dump:()=>({ok:true,text:'place 31 on 2 at-line grid 4 u 2\n'}),'source-inspect':()=>({ok:true,revision:3,sourceFingerprint:'fp'})});
  await h.load();
  assert.deepEqual(h.fe.timbers.map(t=>t.id),[31]);assert.deepEqual(JSON.parse(JSON.stringify(h.fe.grids[0].references)),[{timber:31,axis:'u',index:2}]);
});

/* ---- 第 7 項：三視圖 ---- */
const projectionSource=between(source,'async function renderSpaceProjection() {','/* ---- 對話框：backdrop + 關閉 ---- */');
function projectionHarness(read){
  const notices=[],svg={textContent:'previous projection'};
  const sandbox={oc:{focus:{t:'space',id:3},navigationSequence:1},ReferenceWorkspace:{context:()=>'context'},hoverPickScheduler:{cancel(){}},
    $:id=>id==='spaceProjSvg'?svg:null,toast:message=>notices.push(message),setStatus:message=>notices.push(message),
    WorkspaceView:{read}};
  sandbox.window=sandbox;
  vm.runInNewContext(projectionSource,sandbox,{filename:'space-projection.production.js'});
  return {render:sandbox.renderSpaceProjection,svg,notices};
}
for(const error of ['三視圖內容超過服務容量','模型已變更，請重新整理三視圖','三視圖回覆格式無效'])
  test(`APP_Q2_SPACE_PROJECTION_REPLY_FAILURE_VISIBLE ${error}`,async()=>{
    const h=projectionHarness(async()=>({ok:false,error}));await h.render();
    assert.ok(h.svg.textContent==='previous projection'||h.notices.some(message=>String(message).includes(error)),
      `APP_Q2_SPACE_PROJECTION_REPLY_FAILURE_VISIBLE: 回覆 ok:false（${error}）後投影已清空為 ${JSON.stringify(h.svg.textContent)}，錯誤未顯示 ${JSON.stringify(h.notices)}`);
  });
test('control: a thrown projection read is already visible',async()=>{
  const h=projectionHarness(async()=>{throw new Error('連線中斷');});await h.render();assert.deepEqual(h.notices,['連線中斷']);
});
