'use strict';
/* R07（決策包第 7 題）房間候選的關閉前提醒守門，逐條件隔離。
 * 在 Node VM 載入 room-collection-workspace.js 與真的房間控制器（room-collection.js）；
 * 原生回覆與 DOM 由測試控制，不是瀏覽器。瀏覽器端到端見 r07_close_prompt_browser.cjs。
 * 產品碼不改；只在載入時於回傳物件前插入唯讀的測試入口 __r07（取得候選工作階段、直接呼叫判斷函式），
 * 用來隔離 App 內與其他守門重疊、從關閉事件看不出差別的守門（!s、committing、ownsSession）。
 *   node --test tests/integration/r07_close_guard_vm.cjs
 * 獨立腳本，不是 CI suite；不在 tests/ 頂層，不影響 run_all 未登記檢查與 oracle_hash。
 * 判準（I65，公理層.md:1977）：寫入專案只發生於明選暫停、保存前同步、捨棄、接受。候選沒有編輯中的列、
 * 本分頁沒有其他記憶體草稿、且與專案草稿逐值相同時，內容已在專案裡，存沒存由專案 dirty 的提醒決定，這裡不另攔。
 * 其餘情況（編輯中的列、寫入後又改、其他記憶體草稿）都只在本分頁，要提醒。
 */
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {webcrypto}=require('node:crypto');
const root=process.env.GEOMETRY_REVIEW_ROOT||path.resolve(__dirname,'..','..');
const D=require(path.join(root,'geometry-web/room-candidate-draft.js'));
const S=require(path.join(root,'geometry-web/source-plane.js'));
const R=require(path.join(root,'geometry-web/room-collection.js'));
const P=require(path.join(root,'geometry-web/project-store.js'));
const product=fs.readFileSync(path.join(root,'geometry-web/room-collection-workspace.js'),'utf8');
const hookAt='  return {configure, ';
assert.equal(product.split(hookAt).length,2,'測試入口的插入點必須唯一');
const source=product.replace(hookAt,'  return {__r07:{session:()=>candidateSession,written:()=>candidatesWrittenToProject()}, configure, ');
const app=fs.readFileSync(path.join(root,'geometry-web/app.js'),'utf8');
const apiSource=app.slice(app.indexOf('async function apiRequest('),app.indexOf('\nfunction setStatus(',app.indexOf('async function apiRequest(')));
const rect=[[0,0],[1000,0],[1000,1000],[0,1000]],other=[[2000,0],[3000,0],[3000,1000],[2000,1000]],sourceId='ab'.repeat(32);
const page={id:'page-a',sourceId,page:1,imgW:100,imgH:80,x:0,y:0,rot:0,mmPerPx:10,crop:[0,0,100,80],opacity:0.5,locked:false,
 calibration:{points:[[0,0],[10,0]],distanceMm:100,inputValue:100,inputUnit:'mm'}};

// 與 tests/test_room_candidate_native_pins.js 相同的受控邊界（真 API 函式、真工作區、真 ContextHistory）。
function fixture(){
 const context=()=>({id:'project-a',sources:new Map(),groups:new Map(),models:[],faceProjections:new Map(),reconstructionReviews:new Map(),featureAttachments:[]});
 const history=new P.ContextHistory(context),tokens=new WeakMap();let sequence=0,revision=1;
 const scope=()=>{if(!tokens.has(history.frame))tokens.set(history.frame,'frame-'+(++sequence));return tokens.get(history.frame);};
 const plane=S.fromPage(page,'image/png','plane-a'),room={id:'room-a',name:'Room A',boundaryRef:{kind:'boundary',id:1,associationPin:'aa'.repeat(32)},acceptedBasisRevision:1,reviewState:'needs-review'};
 const collection={id:'collection-a',planeId:plane.id,roomIds:[room.id]},data={...S.empty(),planes:[plane],collections:[collection],rooms:[room]};S.validate(data);
 history.frame.context.featureAttachments=[P.Features.record('source-rooms',data)];history.frame.ids.set(1,'incarnation-1');
 const connection={phase:'ready',session:'session-a'},window=new EventTarget();
 const oc={edit:{bid:1},bmap:{1:[{verts:rect}]}},nativeRows={1:{ok:true,id:1,geometryFingerprint:'bb'.repeat(32),loops:[{verts:rect}],revision:1}};
 let workspace,steps=0;
 // 與 reference-workspace.js setFeatureAttachment 相同：前後整份逐值相同（sameModelData）就不新增復原步驟。只計數，不改寫入。
 const ordered=v=>Array.isArray(v)?v.map(ordered):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,ordered(v[k])])):v;
 const W={history,getProjectState:()=>({id:history.frame.context.id,contextToken:scope(),revision}),
  getModelOperationState:()=>({context:history.frame.context.id,frame:scope(),contextToken:scope()+':'+connection.session,revision,blocked:false,group:!!history.group}),
  active:()=>page,assertEditable(){},assertAssemblyIdle(){},hasFeatureConfirmation:()=>false,escape:String,sync(){},
  readFeatureAttachment(kind,token){if(token!==undefined)assert.equal(token,scope());return structuredClone(history.frame.context.featureAttachments.find(r=>r.kind===kind)?.value||null);},
  setFeatureAttachment(kind,value,token){assert.equal(token,scope());if(value&&kind===D.KIND)D.validate(value);if(JSON.stringify(ordered(W.readFeatureAttachment(kind)))!==JSON.stringify(ordered(value)))steps++;history.frame.context.featureAttachments=history.frame.context.featureAttachments.filter(r=>r.kind!==kind);if(value)history.frame.context.featureAttachments.push(P.Features.record(kind,value));revision++;},
  observe(command,result){history.observe(command,result,connection.session);workspace?.observeNativeResult(command,result);}
 };
 const fe={draft:{pts:[]}},outline={hasWork:false,reset(){},paneHTML:()=>'',collect:async()=>{},loadCandidate(){}};
 const sandbox={GeometryRoomCandidateDraft:D,GeometrySourcePlane:S,GeometryRoomCollection:R,ReferenceWorkspace:W,structuredClone,crypto:webcrypto,window,oc,connection,
  performance,AbortSignal,CustomEvent,document:{getElementById:()=>null},fe,RoomOutlineWorkspace:outline,
  pendingApiResults:new Map(),pendingApiSessions:new Map(),pendingApiSnapshotRequests:new Set(),pendingAssemblyConfirmations:new Map(),acknowledgedApiResults:new Set(),pageRuntimeVersion:'test',checkApiSession(){},
  connectionFailed(){},renderFaceInspector(){},PolyDraft:{createState:()=>({pts:[]})},feSyncDraftMirror(){},feLenShow(){},drawFaceEditor(){},feSetTool(){},fiShowTab(){},setStatus(){},innerWidth:1000,toast(){},confirm:()=>true,
  feUlImgToMm:(_,x,y)=>[x,y],RoomOutline:{integerProposal:points=>({points,deviation:0}),canonicalLoop:JSON.stringify},
  fetch:async(_,options)=>{
   const command=JSON.parse(options.body).cmd;
   const result=/^boundary (\d+)$/.test(command)?structuredClone(nativeRows[Number(command.slice(9))]||{ok:false,error:'BOUNDARY_NOT_FOUND'}):command==='objects'?{ok:true,faces:[{id:1,kind:'boundary'}],spaces:[]}:{ok:true};
   return {ok:true,headers:{get:()=>null},json:async()=>result};
  }};
 vm.runInNewContext(apiSource+'\n'+source,sandbox,{filename:'real-app-api-and-room-workspace.js'});workspace=window.RoomCollectionWorkspace;
 workspace.configure({readSource:()=>({meta:{type:'image/png'}}),readIncarnation:(id,t)=>{assert.equal(t,scope());return history.frame.ids.get(id)||null;},beginTransaction:t=>({contextToken:t}),assertTransaction(){},endTransaction(){},preflightAttachment(){},groupOpen(){},labelTransaction(){},adoptLegacySource(){}});
 const receive=()=>workspace.receiveCandidates(1,{candidates:[{key:'row-1',points:other,method:'image-lines',warnings:[]}],total:1,complete:true,ignoredNested:0},{mode:'image',minWidth:1,minLength:8,barriers:[]},workspace.captureCandidateStamp(1));
 // 關閉時是否攔下：與瀏覽器相同，由 beforeunload 監聽器 preventDefault 決定。
 const prompts=()=>{const event=new Event('beforeunload',{cancelable:true});window.dispatchEvent(event);return event.defaultPrevented;};
 const stored=()=>W.readFeatureAttachment(D.KIND,scope());
 return {workspace,W,fe,outline,collection,scope,receive,prompts,stored,steps:()=>steps,request:(...args)=>sandbox.apiRequest(...args),snapshot:()=>workspace.candidateSnapshot()};
}
async function ready(){const f=fixture();await f.request('boundary 1');f.receive();return f;}

test('R07-V1 沒有候選：不攔',()=>{
 assert.equal(fixture().prompts(),false);
});
test('R07-V2 未暫停、未寫入專案的候選：攔',async()=>{
 const f=await ready();
 assert.equal(f.stored(),null);assert.equal(f.snapshot().parked,false);assert.equal(f.prompts(),true);
});
test('R07-V3 未暫停候選經保存前同步寫入專案（I65）、沒有編輯中的列：不攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 const s=f.snapshot();
 assert.equal(s.parked,false);assert.equal(s.active,null);assert.notEqual(f.stored(),null);
 assert.equal(f.prompts(),false);
});
test('R07-V4 明選暫停後與專案草稿相同：不攔',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 assert.equal(f.snapshot().parked,true);assert.equal(f.prompts(),false);
});
test('R07-V5 暫停後恢復核對（編輯器在用）：攔（驗證回報場景 V）',async()=>{
 const f=await ready();await f.workspace.parkCandidates();await f.workspace.selectCandidate(0);
 assert.equal(f.snapshot().active,0);assert.equal(f.workspace.hasWork,true);assert.equal(f.prompts(),true);
});
// App 內編輯中的列必有控制器意圖，兩道守門重疊；這裡拿掉意圖，只留「有編輯中的列」一個訊號，
// 確認單靠 active 守門也會攔（拿掉 active 守門的突變在此變紅）。
test('R07-V6 只剩編輯中的列這一個訊號（隔離 active 守門）：攔',async()=>{
 const f=await ready();await f.workspace.parkCandidates();await f.workspace.selectCandidate(0);
 f.workspace.controller.intent=null;
 assert.equal(f.workspace.hasWork,false);assert.equal(f.snapshot().active,0);
 assert.equal(f.prompts(),true);
});
// 驗證回報場景 M 與同類：候選與專案相同，但本分頁另有只在記憶體的草稿。逐一隔離每個訊號。
for(const [name,set] of [
 ['人工房間草稿（控制器意圖）',f=>f.workspace.controller.beginNew(f.collection.id)],
 ['輪廓草稿',f=>{f.outline.hasWork=true;}],
 ['外環草稿',f=>{f.fe.draft.pts.push([0,0]);}],
 ['校準草稿',f=>{f.fe.ulCalib={pts:[[0,0]]};}],
])for(const parked of [true,false])test('R07-V7 '+(parked?'暫停':'保存前同步')+'且與專案相同，加'+name+'：攔',async()=>{
 const f=await ready();
 if(parked)await f.workspace.parkCandidates();else f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 set(f);assert.equal(f.prompts(),true);
});
test('R07-V8 專案草稿與本分頁候選不再逐值相同（例如保存前同步未寫入，檔內是上一次的草稿）：攔',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const changed=f.stored();changed.rows[0].rawInputs.refRoomLength='1';
 f.W.setFeatureAttachment(D.KIND,changed,f.scope());
 assert.equal(f.prompts(),true);
});
// 冗餘守門：App 內與其他守門重疊，以下各自只留一個訊號，拿掉該守門就會紅。
test('R07-V9 沒有候選工作階段時直接判斷「已寫入專案」：否（!s 守門）',()=>{
 const f=fixture();assert.equal(f.workspace.__r07.session(),null);
 assert.equal(f.workspace.__r07.written(),false);
});
test('R07-V10 與專案相同但正在提交（committing）：攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 const s=f.workspace.__r07.session();s.committing=true;
 assert.equal(s.active,null);assert.equal(f.workspace.hasWork,false);
 assert.equal(f.prompts(),true);
});
test('R07-V11 工作階段屬於先前的專案或復原前的狀態：不算已寫入目前專案（ownsSession 守門）',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.workspace.__r07.written(),true,'前提：本專案的候選已寫入');
 f.workspace.__r07.session().ownerToken='frame-earlier';
 assert.equal(f.workspace.__r07.written(),false);
});
test('R07-V12 只剩交易租約（lease）這一個訊號：攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 await f.workspace.controller.a.previewBoundary('1 0 0 1 0 1 1 0 1');
 assert.equal(f.workspace.controller.intent,null);assert.ok(f.workspace.transactionLease);
 assert.equal(f.prompts(),true);
});
test('R07-V13 判斷其他草稿時發生例外：當作有草稿，攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 f.fe.draft=null;
 assert.equal(f.prompts(),true);
});
// 切換專案的 mayLeave 讀這個屬性；它必須與關閉提醒同一判斷。
test('R07-V14 candidateWorkOnlyInTab 與關閉提醒一致',async()=>{
 const f=await ready();
 assert.equal(f.workspace.candidateWorkOnlyInTab,true);assert.equal(f.prompts(),true);
 f.workspace.flushCandidates();
 assert.equal(f.workspace.candidateWorkOnlyInTab,false);assert.equal(f.prompts(),false);
 f.fe.draft.pts.push([0,0]);
 assert.equal(f.workspace.candidateWorkOnlyInTab,true);assert.equal(f.prompts(),true);
});
// 保存前同步不通過（I65，公理層.md:1979–1980：本次不寫草稿，檔內是上一次的草稿）。
// 本分頁的值無法通過容量驗證，逐值比對時拋例外；例外必須當作「未寫入專案」，照樣攔。
test('R07-V15 保存前同步因容量不通過、檔內仍是上一次的草稿：攔（逐值比對拋例外不算已寫入）',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 const before=f.stored();
 f.workspace.__r07.session().candidates[0].rawInputs.refRoomLength='1'.repeat(D.MAX_RAW+1);
 assert.throws(()=>f.workspace.flushCandidates());
 assert.deepEqual(f.stored(),before,'前提：同步不通過，專案草稿不變');
 assert.equal(f.workspace.__r07.written(),false);
 assert.equal(f.prompts(),true);
});
// R52（公理層.md:2720–2722）：接受交易的結果不能證明時，剩餘列的候選工作過期，
// 記憶中的分析結果與修正不再可用、須重新分析；過期的工作也不再寫入專案（flushCandidates）。沒有可保住的工作，不攔。
test('R07-V16 候選工作經回執恢復而過期（R52）：不攔',async()=>{
 const f=await ready();
 assert.equal(f.stored(),null);assert.equal(f.prompts(),true,'前提：未寫入專案的候選要攔');
 const s=f.workspace.__r07.session();s.pendingAcceptance={index:0};
 f.workspace.recoveredTransaction();
 assert.equal(s.expired,true,'前提：未確認的接受寫入使候選工作過期');
 assert.equal(f.workspace.candidateWorkOnlyInTab,false);
 assert.equal(f.prompts(),false);
});

// D53（公理層.md:1057–1058）：草稿每列保存的欄位沒有修訂號；I65（公理層.md:1978）：值未變時不新增步驟。
// 恢復核對後改了值、又改回專案草稿裡的值，列值與專案草稿逐值相同：暫停不得改寫專案草稿；修訂號跟著回到專案草稿那一版。
// 編輯器的快照由測試給：內容與原列相同、修訂號因中途兩次修正已加二（真編輯器 room-outline-workspace.js:240 的行為）。
// 快照在選取當下取一次固定值。暫停會先後兩次讀快照（parkCandidates，再來 releaseCandidateEditor），
// 第二次回存會蓋過第一次的結果，只看最後寫入的值會漏掉第一次回存的錯（例如比較時漏看 rawInputs）。
// 所以每次讀快照時記下列當下的狀態（reads）：第二次讀到的就是第一次回存的結果，逐次檢查。
const editorSnapshot=(f,change)=>{const row=f.workspace.__r07.session().candidates[0];
 const value=change({candidateId:row.id,points:structuredClone(row.points),dimensions:structuredClone(row.dimensions),rawInputs:structuredClone(row.rawInputs),revision:(row.revision||0)+2});
 const reads=[];
 f.outline.snapshot=()=>{reads.push({revision:row.revision,rawInputs:structuredClone(row.rawInputs)});return structuredClone(value);};
 return reads;};
// 第一次之後的每一次讀快照，看到的都是前一次回存的結果。
const resaved=reads=>{assert.ok(reads.length>=2,'前提：暫停先後兩次讀快照');return reads.slice(1);};
test('R07-V17 恢復核對、改值又改回原值、再暫停：專案草稿逐值不變、不攔',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const before=f.stored();
 await f.workspace.selectCandidate(0);const reads=editorSnapshot(f,v=>v);
 await f.workspace.parkCandidates();
 for(const r of resaved(reads))assert.deepEqual(r,{revision:before.rows[0].draftRevision,rawInputs:before.rows[0].rawInputs},'每次回存都回到專案草稿那一版');
 assert.equal(f.snapshot().active,null);
 assert.deepEqual(f.stored(),before);
 assert.equal(f.prompts(),false);
});
test('R07-V18 對照：恢復核對、改了值、再暫停：寫入新值，修訂號加一',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const before=f.stored();
 await f.workspace.selectCandidate(0);const reads=editorSnapshot(f,v=>({...v,rawInputs:{...v.rawInputs,refRoomLength:'1234'},revision:v.revision-1}));
 await f.workspace.parkCandidates();
 for(const r of resaved(reads))assert.deepEqual({revision:r.revision,length:r.rawInputs.refRoomLength},{revision:before.rows[0].draftRevision+1,length:'1234'},'每次回存都用編輯器的修訂號');
 const after=f.stored();
 assert.equal(after.rows[0].rawInputs.refRoomLength,'1234');
 assert.equal(after.rows[0].draftRevision,before.rows[0].draftRevision+1);
 assert.equal(f.prompts(),false,'已寫入專案');
});
// 決策包第 7 題、I65（公理層.md:1977）：只有證明已寫入專案的候選才免提醒。判斷時發生例外，無法證明，
// 與 equalsStoredDraft、tabHoldsOtherDraft 同一方向：當作有只在本分頁的工作，攔。
test('R07-V19 判斷有無未接受候選時發生例外：當作有，攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 Object.defineProperty(f.workspace.__r07.session(),'candidates',{configurable:true,get(){throw Error('broken');}});
 assert.equal(f.workspace.candidateWorkOnlyInTab,true);
 assert.equal(f.prompts(),true);
});
test('R07-V20 讀不到目前專案（token 例外）：不拋出、當作有，攔',async()=>{
 const f=await ready();f.workspace.flushCandidates();
 assert.equal(f.prompts(),false,'前提：只有候選時不攔');
 f.W.getProjectState=()=>{throw Error('no project');};
 assert.equal(f.workspace.candidateWorkOnlyInTab,true);
 assert.equal(f.prompts(),true);
});
// D53（公理層.md:1057–1058）＋I65（公理層.md:1978）：比較對象是專案草稿，不是選取前的列。
// 改了值、在本分頁回存（重選同一列，不寫入專案；列與專案不同，修訂號加一），再改回專案草稿裡的值、暫停：
// 列值與專案草稿逐值相同，專案草稿不變、不攔。若改成比選取前的列（此時是改過的值），修訂號不會回到專案那一版，這裡會紅。
test('R07-V21 改值→本分頁回存→改回專案草稿的值→暫停：比的是專案草稿，專案草稿不變、不攔',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const before=f.stored();
 await f.workspace.selectCandidate(0);
 let row=f.workspace.__r07.session().candidates[0];
 const changed={candidateId:row.id,points:structuredClone(row.points),dimensions:structuredClone(row.dimensions),rawInputs:{...structuredClone(row.rawInputs),refRoomLength:'1234'},revision:(row.revision||0)+1};
 f.outline.snapshot=()=>structuredClone(changed);
 await f.workspace.selectCandidate(0);
 row=f.workspace.__r07.session().candidates[0];
 assert.deepEqual({length:row.rawInputs.refRoomLength,revision:row.revision},{length:'1234',revision:before.rows[0].draftRevision+1},'本分頁回存：值不同，修訂號加一');
 assert.deepEqual(f.stored(),before,'前提：本分頁回存不寫入專案');
 const back={candidateId:row.id,points:structuredClone(row.points),dimensions:structuredClone(row.dimensions),rawInputs:{...structuredClone(row.rawInputs),refRoomLength:before.rows[0].rawInputs.refRoomLength},revision:(row.revision||0)+1};
 f.outline.snapshot=()=>structuredClone(back);
 await f.workspace.parkCandidates();
 assert.deepEqual(f.stored(),before);
 assert.equal(f.prompts(),false);
});
// 保存前同步（I65，公理層.md:1977）只讀一次快照，沒有第二次回存可以蓋過：改了值就寫入新值、修訂號加一。
test('R07-V22 對照（只讀一次快照）：恢復核對、改了值、保存前同步：寫入新值，修訂號加一',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const before=f.stored();
 await f.workspace.selectCandidate(0);const reads=editorSnapshot(f,v=>({...v,rawInputs:{...v.rawInputs,refRoomLength:'1234'},revision:v.revision-1}));
 f.workspace.flushCandidates();
 assert.equal(reads.length,1,'前提：保存前同步只讀一次快照');
 const after=f.stored();
 assert.equal(after.rows[0].rawInputs.refRoomLength,'1234');
 assert.equal(after.rows[0].draftRevision,before.rows[0].draftRevision+1);
 assert.equal(f.prompts(),true,'編輯器仍在用');
});

// I65（公理層.md:1977–1978）：寫入只發生於明選暫停、保存前同步等時機；值未變時不新增步驟。
// V17、V21 只改原字串 refRoomLength。真 App 的幾何修正同時改 points、dimensions 與原字串 refRoomVertices
// （room-outline-workspace.js:163），比較時漏看 dimensions 或 points，只改原字串的測試抓不到（驗證者突變 m9／m10）。
// 改幾何 → 本分頁回存（重選同一列，不寫入專案）→ 改回專案草稿的值 → 取消（只讀一次快照，沒有第二次回存可蓋過）：
// 列值與專案草稿逐值相同，不攔；再暫停不新增步驟（步驟照 reference-workspace.js sameModelData 計）。
// 只看提醒與步驟數，不看修訂號數值（修訂號是否屬於草稿值待決，BACKLOG R07 後續第四輪）。
const userValues=row=>structuredClone({points:row.pointsMm??row.points,dimensions:row.dimensions,rawInputs:row.rawInputs});
async function geometryRevert(f,change){
 await f.workspace.parkCandidates();
 const before=f.stored(),steps=f.steps();
 assert.ok(steps>0,'前提：第一次暫停寫入專案，測具有計步');
 await f.workspace.selectCandidate(0);
 let row=f.workspace.__r07.session().candidates[0];
 const original=userValues(row),edited=change(userValues(row));
 assert.notDeepEqual(edited,original,'前提：改了值');
 f.outline.snapshot=()=>structuredClone({candidateId:row.id,...edited,revision:(row.revision||0)+1});
 await f.workspace.selectCandidate(0);
 row=f.workspace.__r07.session().candidates[0];
 assert.deepEqual(userValues(row),edited,'前提：本分頁回存改過的值');
 assert.equal(f.steps(),steps,'前提：本分頁回存不寫入專案');
 f.outline.snapshot=()=>structuredClone({candidateId:row.id,...original,revision:(row.revision||0)+1});
 await f.workspace.cancel();
 assert.equal(f.snapshot().active,null,'前提：取消後編輯器已釋放');
 assert.deepEqual(userValues(f.workspace.__r07.session().candidates[0]),userValues(before.rows[0]),'前提：列值與專案草稿逐值相同');
 assert.equal(f.workspace.candidateWorkOnlyInTab,false,'切換專案不問候選');
 assert.equal(f.prompts(),false,'關閉不攔');
 await f.workspace.parkCandidates();
 assert.equal(f.steps(),steps,'再暫停不新增步驟');
 assert.equal(f.prompts(),false);
}
test('R07-V23 只改尺寸（頂點、原字串不變）→本分頁回存→改回專案草稿的值→取消：不攔、再暫停不新增步驟',async()=>{
 const f=await ready();
 await geometryRevert(f,v=>({...v,dimensions:[{edge:0,length:1000,kind:'user-confirmed-mm'}]}));
});
test('R07-V24 只改頂點（連同原字串，尺寸不變）→本分頁回存→改回專案草稿的值→取消：不攔、再暫停不新增步驟',async()=>{
 const f=await ready();
 await geometryRevert(f,v=>{const points=v.points.map(([x,y])=>[x+100,y]);
  return {...v,points,rawInputs:{...v.rawInputs,refRoomVertices:points.map(p=>p.join(',')).join('\n')}};});
});
// I65（公理層.md:1977–1978）同上；D53（公理層.md:1057）每列保存表單原字串，含「核對邊」選取 refRoomEdge。
// 真 App 中 refRoomEdge 只在使用者改「進階：指定單邊尺寸」的核對邊選單時變（room-outline-workspace.js:240 輸入事件），
// 回存時讀畫面上的選單值（room-collection-workspace.js snapshotActive）。只改它、本分頁回存、再改回：列值與專案草稿逐值相同，不攔、再暫停不新增步驟。
// 比較時沿用列上舊的 refRoomEdge（驗證者突變 m14）在此會紅。只看提醒與步驟數，不看修訂號數值。
test('R07-V25 只改核對邊選取（原字串 refRoomEdge，頂點、尺寸、其他原字串不變）→本分頁回存→改回專案草稿的值→取消：不攔、再暫停不新增步驟',async()=>{
 const f=await ready();
 await geometryRevert(f,v=>{assert.equal(v.rawInputs.refRoomEdge,'0','前提：專案草稿的核對邊是第一邊');return {...v,rawInputs:{...v.rawInputs,refRoomEdge:'2'}};});
});
// 對照（不可少問）：只改核對邊選取、不改回就取消，值與專案草稿不同，只在本分頁：攔；再暫停寫入一步。
// 限制（第七輪）：在現行碼，本項的兩個「攔」斷言（candidateWorkOnlyInTab 為是＝切換專案問候選、prompts() 為是＝關閉提醒）只靠修訂號參與整份比較才會紅。改值時修訂號也加一，
// 所以 equalsStoredDraft 兩邊都不看 refRoomEdge（驗證者突變 x1）仍判「不同」，本項照樣綠；
// 比較同時不看修訂號與 refRoomEdge 才紅（第七輪 xrb）。draftRevision 題（BACKLOG R07 後續第四輪；決策佇列條目在分支 claude/dq-draftrev-1796514626，未合流）定案後要重審本項。
test('R07-V26 對照：只改核對邊選取、不改回、取消：攔，再暫停寫入新值',async()=>{
 const f=await ready();await f.workspace.parkCandidates();
 const steps=f.steps();
 await f.workspace.selectCandidate(0);
 const row=f.workspace.__r07.session().candidates[0],edited={...userValues(row),rawInputs:{...structuredClone(row.rawInputs),refRoomEdge:'2'}};
 f.outline.snapshot=()=>structuredClone({candidateId:row.id,...edited,revision:(row.revision||0)+1});
 await f.workspace.cancel();
 assert.equal(f.snapshot().active,null,'前提：取消後編輯器已釋放');
 assert.equal(f.workspace.candidateWorkOnlyInTab,true,'切換專案問候選');
 assert.equal(f.prompts(),true,'關閉提醒');
 await f.workspace.parkCandidates();
 assert.equal(f.steps(),steps+1,'再暫停寫入一步');
 assert.equal(f.stored().rows[0].rawInputs.refRoomEdge,'2');
 assert.equal(f.prompts(),false);
});
