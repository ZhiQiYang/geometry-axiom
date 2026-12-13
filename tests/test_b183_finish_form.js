/* 18-3: existing product handlers; these test doubles do not prove browser behavior. */
'use strict';
const {assert,fs,path,vm,test,ROOT,copy,tick,settle,environment,officialFinish,frame,engineeringEnvironment}=require('./helpers/b183_finish_form_harness.cjs');
// S5_FINISH_FRAME_FROM_FACE_PLACEMENT and S5_FRAME_EXPLICIT_PLACEMENT are withdrawn:
// 公理層 D41（:853）「位置及方向由框架明示，沒有高度預設」; no clause allows copying a
// placement frame (O.z included) into a new finish draft (決策包 2026-12-05 第 6 題第 2 項).
test('S5_FINISH_FRAME_NO_DEFAULT: a new finish form leaves O/U/V/N and side blank even with one face placement',async()=>{
  const e=environment(),before=copy(e.state),call=e.c.apiRequest;e.c.apiRequest=async command=>command==='surfaces'?{ok:false,error:'不該讀取'}:call(command);
  await e.open();
  assert.deepEqual(frame(e.current.draft),{origin:['','',''],U:'',V:'',N:'',side:''},'S5_FINISH_FRAME_NO_DEFAULT');
  assert.equal(e.current.dirty,false);assert.equal(e.current.candidate,null);assert.deepEqual(e.state,before);
  assert.ok(e.calls.every(c=>['panel-fill-read','engineering-read','objects','newid'].includes(c)),'S5_FRAME_READ_ONLY');
  assert.match(e.html,/<legend>明設完成面框架（值快照，不會改寫投影定義）<\/legend>/,'S5_FINISH_FRAME_NO_DEFAULT_LEGEND');
  Object.assign(e.current.draft,{name:'草稿',origin:['0','0','3000'],U:'+X',V:'+Y',N:'+Z'});assert.throws(()=>e.W._test.operations(e.current),/結構側/,'S5_FRAME_SIDE_REQUIRES_CHOICE');
});
test('S5_FRAME_NO_PLACEMENT: missing, ambiguous, derived and old bridge frames remain blank',async()=>{
  for(const adjust of [e=>e.placements.splice(0),e=>e.placements.push({...copy(e.placements[0]),id:14}),e=>e.placements[0].derived=true,e=>delete e.placements[0].normal]){
    const e=environment();adjust(e);await e.open();assert.deepEqual(frame(e.current.draft),{origin:['','',''],U:'',V:'',N:'',side:''},'S5_FRAME_NO_PLACEMENT');
  }
});
test('S5_FRAME_FOCUSED_PLACEMENT_NO_DEFAULT: an explicitly focused placement, including id zero, does not prefill either',async()=>{
  const e=environment();e.placements.push({id:0,boundary:4,origin:[11,-22,333],u:[0,1,0],v:[0,0,-1],normal:[-1,0,0]});e.c.oc.focus.placementId=0;
  await e.open();assert.deepEqual(frame(e.current.draft),{origin:['','',''],U:'',V:'',N:'',side:''},'S5_FRAME_FOCUSED_PLACEMENT_NO_DEFAULT');
});
test('S5_FRAME_EXISTING_DEFINITION: committed frame and side are not replaced by placement',async()=>{
  const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();
  assert.deepEqual(frame(e.current.draft),{origin:['10','20','2490'],U:'+Y',V:'-X',N:'+Z',side:'-1'},'S5_FRAME_EXISTING_DEFINITION');
});
test('S5_FRAME_READ_REVISION: a source revision change during the source read cannot publish a mixed draft',async()=>{
  const e=environment(),call=e.c.apiRequest;let revision=0;e.c.apiRequest=async command=>{const r=await call(command);if(command==='objects')revision=1;if(command==='panel-fill-read'){r.revision=revision;r.uiContract.revision=String(revision);}return r;};
  assert.equal(await e.W.open(4),false,'S5_FRAME_READ_REVISION');assert.equal(e.current.phase,'invalid');assert.equal(e.current.candidate,null);
});
test('S5_MATERIAL_RETURNS_TO_FINISH_FORM: source dialog returns to the same complete raw draft',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('sources');
  e.sources.materials.push({id:'new-panel',version:1,kind:'panel',name:'新面材',width:600,length:1200,thickness:9});
  await e.c.EngineeringWorkspace.close();await settle();
  assert.equal(e.W.isOpen,true,'S5_MATERIAL_RETURNS_TO_FINISH_FORM');assert.deepEqual(copy(e.current.draft),expected,'S5_MATERIAL_RETURNS_TO_FINISH_FORM');
  assert.equal(e.current.sources.materials[0].id,'new-panel');assert.equal(e.current.phase,'editing');assert.equal(e.current.candidate,null);assert.equal(e.current.dirty,true);
});
test('S5_MATERIAL_RETURN_NAVIGATION: closing a material modal does not push the same face again',async()=>{
  const e=environment();await e.open();const focus=e.c.oc.focus,navigation=e.c.oc.navigationSequence;
  for(let i=0;i<3;i++){e.edit();await e.action('sources');await e.c.EngineeringWorkspace.close();await settle();}
  assert.equal(e.c.oc.stack.length,0,'S5_MATERIAL_RETURN_NAVIGATION');assert.equal(e.c.oc.focus,focus);assert.equal(e.c.oc.navigationSequence,navigation);
});
test('S5_SOURCE_MISSING_OPTION_VISIBLE: missing references remain visibly selected instead of appearing blank',async()=>{
  const e=environment();await e.open();e.edit();Object.assign(e.current.draft,{gap:{kind:'parameter',value:'90:2'},h:{kind:'spec',value:'已刪&厚度'}});
  const expected=copy(e.current.draft);await e.action('sources');await e.c.EngineeringWorkspace.close();await settle();
  assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_MISSING_OPTION_VISIBLE');
  const escape=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  for(const [key,value] of [['panel',expected.panel],['threshold',expected.threshold],['gap.value',expected.gap.value],['h.value',expected.h.value]]){
    const start=e.html.indexOf(`<select data-pf-field="${key}">`),end=e.html.indexOf('</select>',start);
    assert.ok(start>=0&&e.html.slice(start,end).includes(`<option value="${escape(value)}" selected>目前無此選項：`),'S5_SOURCE_MISSING_OPTION_VISIBLE: '+key);
  }
});
test('S5_THRESHOLD_RETURN_KEEPS_DRAFT: confirmed parameter only updates its exact threshold reference',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');
  const card={id:91,name:'鋪排承接門檻',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
  e.sources.parameters.push(card);e.project.revision++;e.history.undo.push({kind:'independent-parameter'});
  e.c.ParameterUI.options.onConfirmed(card);await e.c.ParameterUI.options.onReturn();
  assert.deepEqual(copy(e.current.draft),{...expected,threshold:'91:1'},'S5_THRESHOLD_RETURN_KEEPS_DRAFT');
  assert.equal(e.current.phase,'editing');assert.equal(e.current.candidate,null);assert.equal(e.history.undo.length,1);assert.match(e.current.reason,/已建立來源：鋪排承接門檻／X（91:1）/);
  assert.equal(e.c.oc.stack.length,0,'S5_THRESHOLD_RETURN_NAVIGATION');assert.equal(e.c.oc.focus.t,'face');assert.equal(e.c.oc.focus.id,4);assert.equal(e.c.oc.navigationSequence,2);
});
test('S5_SOURCE_CANCEL_KEEPS_DRAFT: unconfirmed parameter return neither replaces the draft nor writes',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');await e.c.ParameterUI.options.onReturn();
  assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_CANCEL_KEEPS_DRAFT');assert.deepEqual(e.history.undo,[]);assert.equal(e.current.candidate,null);
});
test('S5_SOURCE_REKEY: source work may allocate ids; resumed new definitions use fresh native ids',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');Object.assign(e.ids,{finishSurface:9,panelFill:10,placement:11});
  await e.c.ParameterUI.options.onReturn();assert.deepEqual(copy(e.current.draft),{...expected,finishId:9,fillId:10,hostId:11},'S5_SOURCE_REKEY');
});
// 具名撤回 S5_SOURCE_CHANGED_DEFINITION 的「保留舊草稿、退役表單」：決策包第 6 題第 3 項，
// I8a（公理層.md:1313-1326）推不出「禁止套回」。改驗 main 16f64b652 的返回：依目前定義重讀，舊草稿不帶回。
test('S5_SOURCE_CHANGED_DEFINITION_REREAD: a separately modified selected finish is reread, never overwritten by an old draft',async()=>{
  const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();const expected=e.edit();await e.action('propose-threshold');e.state.finishSurfaces[0].name='另一個操作已改名';
  await e.c.ParameterUI.options.onReturn();assert.equal(e.current.retired,false,'S5_SOURCE_CHANGED_DEFINITION_REREAD');
  assert.equal(e.current.draft.name,'另一個操作已改名','S5_SOURCE_CHANGED_DEFINITION_REREAD');assert.notEqual(e.current.draft.name,expected.name);
  assert.equal(e.current.selection.finish,7);assert.equal(e.current.candidate,null);assert.deepEqual(e.history.undo,[]);
});
test('S5_SOURCE_PROJECT_REPLACED: reset/reload or delete/recreate invalidates the return ticket',async()=>{
  for(const change of [e=>e.replaceContext(),e=>e.history.frame.ids.set(4,{})]){
    const e=environment();await e.open();e.edit();await e.action('propose-threshold');change(e);
    await assert.rejects(()=>e.c.ParameterUI.options.onReturn(),/原專案|來源面/,'S5_SOURCE_PROJECT_REPLACED');assert.equal(e.W.isOpen,false);
  }
});
test('S5_SOURCE_RETURN_SUPERSEDED: late source callback cannot replace a later form',async()=>{
  const e=environment();await e.open();e.edit();await e.action('propose-threshold');const old=e.c.ParameterUI.options;
  await e.open();e.current.draft.name='新開的表單';const current=e.current;await old.onReturn();
  assert.equal(e.current===current,true,'S5_SOURCE_RETURN_SUPERSEDED');assert.equal(e.current.draft.name,'新開的表單');
});
test('S5_SOURCE_OPEN_FAILURE: rejected or failed source opening restores the reachable original draft',async()=>{
  for(const action of ['sources','propose-threshold'])for(const fails of [false,true]){
    const e=environment();await e.open();const expected=e.edit(),start=async()=>{if(fails)throw new Error('來源啟動中斷');};
    if(action==='sources')e.c.EngineeringWorkspace.open=start;else e.c.ParameterUI.create=start;
    await e.action(action);assert.equal(e.W.isOpen,true,'S5_SOURCE_OPEN_FAILURE: '+action);
    assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_OPEN_FAILURE: '+action);assert.equal(e.current.candidate,null);assert.equal(e.current.phase,'editing');
    assert.match(e.current.reason,/保留|恢復/);assert.equal(e.c.oc.stack.length,0,'S5_SOURCE_OPEN_FAILURE_NO_DUP_NAVIGATION');
  }
});
test('S5_SOURCE_OPEN_SUPERSEDED: a failed start cannot pull focus back from a newer navigation or project',async()=>{
  for(const replace of [e=>{e.c.oc.focus={t:'face',id:99};++e.c.oc.navigationSequence;},e=>e.replaceContext()]){
    const e=environment();await e.open();e.edit();e.c.ParameterUI.create=async()=>{replace(e);throw new Error('晚到的啟動失敗');};await e.action('propose-threshold');
    assert.equal(e.W.isOpen,false,'S5_SOURCE_OPEN_SUPERSEDED');
  }
});
test('S5_SOURCE_READ_FAILURE: failed reread keeps the old raw draft visible and blocks confirmation',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');const call=e.c.apiRequest;
  e.c.apiRequest=async command=>command==='engineering-read'?{ok:false,error:'讀取中斷'}:call(command);
  await e.c.ParameterUI.options.onReturn();assert.ok(e.current.draft,'S5_SOURCE_READ_FAILURE');assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_READ_FAILURE');assert.equal(e.current.retired,true);assert.equal(e.current.phase,'invalid');
  assert.match(e.html,/data-pf-action="preview">重新讀取來源<\/button>/,'S5_SOURCE_READ_RETRY_CONTROL');
  e.c.apiRequest=call;await e.action('preview');assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_READ_RETRY');assert.equal(e.current.phase,'editing');assert.equal(e.current.candidate,null);
});
test('S5_SOURCE_UNKNOWN_CONFIRM: a pending confirmation cannot be abandoned for source preparation',async()=>{
  const e=environment();await e.open();e.current.phase='unknown';e.current.candidate={token:71,uiContract:{errors:[]}};await e.action('sources');
  assert.equal(e.c.EngineeringWorkspace.isOpen,false,'S5_SOURCE_UNKNOWN_CONFIRM');assert.equal(e.W.isOpen,true);assert.equal(e.current.candidate.token,71);
});
test('S5_MATERIAL_RETURN_HANDLER: actual engineering close returns once and plain reopen removes the old return',async()=>{
  const e=engineeringEnvironment();let count=0;await e.W.open({section:'materials',returnLabel:'返回原面鋪排',onReturn:()=>++count});
  e.W.close();await settle();assert.equal(count,1,'S5_MATERIAL_RETURN_HANDLER');e.W.close();await settle();assert.equal(count,1);
  await e.W.open({section:'materials',onReturn:()=>++count});await e.W.open({section:'materials'});e.W.close();await settle();assert.equal(count,1,'S5_MATERIAL_RETURN_SUPERSEDED');
});
test('S5_MATERIAL_RETURN_CONTEXT: engineering close never returns into a replaced project',async()=>{
  const e=engineeringEnvironment();let count=0;await e.W.open({section:'materials',onReturn:()=>++count});e.project.contextToken='other';e.notify();e.W.close();await settle();
  assert.equal(count,0,'S5_MATERIAL_RETURN_CONTEXT');assert.deepEqual(e.errors,[]);
});
test('S5_PARAMETER_START_RESULT: actual parameter create reports when its source form was opened',async()=>{
  const source=fs.readFileSync(path.join(ROOT,'geometry-web/parameters.js'),'utf8'),start=source.indexOf('  async function create(options = {}) {'),end=source.indexOf('\n  async function jump(',start);
  assert.ok(start>=0&&end>start,'18_3_SETUP_PARAMETER_CREATE');
  const context={},noop=()=>{},c={ReferenceWorkspace:{context:()=>context},oc:{focus:null,navigationSequence:0},createRequest:0,sourcePreparation:null,state:null,
    mayLeave:()=>true,apiRequest:async command=>command==='engineering-read'?{ok:true,state:{capabilities:['parameters/1']}}:{ok:true,parameter:91},
    view3:false,closePanels:noop,ocSetSelection:noop,drawObjects:noop,innerWidth:1400,$:()=>({focus:noop}),paramField:()=>({focus:noop})};
  vm.createContext(c);const create=vm.runInContext('('+source.slice(start,end)+')',c);
  assert.equal(await create({proposal:'panel-fill-threshold',isCurrent:()=>true}),true,'S5_PARAMETER_START_RESULT');assert.equal(c.state.card.id,91);
});
