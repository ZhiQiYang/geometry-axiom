'use strict';
// Execute the shipped workspace closure with finite DOM/project ports. The seam
// only selects the current editor and observes its normal flush/close path.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const P=require('../geometry-web/project-store.js'),F=P.Features;
const source=fs.readFileSync(path.join(__dirname,'../geometry-web/grid-system-workspace.js'),'utf8');
const boundary='window.InfiniteGridWorkspace={';assert.equal(source.split(boundary).length,2);
const executable=source.replace(boundary,boundary+'__pristine:{rawForm,capture,sourceEditorKey,validateDraftPins,setState:s=>{state=s;}},');
function harness(initial=[]){
  const nodes=new Map(),writes=[],events=new Map();let drafts=structuredClone(initial),context={},contextToken='pristine-project';
  function node(tag){return {tagName:tag.toUpperCase(),value:'',children:[],dataset:{},open:false,
    setAttribute(){},addEventListener(type,fn){events.set(type,fn);},querySelectorAll(){return [];},
    append(...children){for(const c of children)nodes.set(c.id,c);this.children.push(...children);},close(){this.open=false;},
    classList:{add(){},remove(){},toggle(){}}};}
  const document={body:node('body'),createElement:node,getElementById:id=>nodes.get(id)||null};
  const sandbox={document,window:{addEventListener(){},ParamGridLesson:{place(){}},confirm:()=>{throw Error('pristine source must not need confirmation');}},
    GeometryProject:P,ReferenceWorkspace:{escape:x=>x,context:()=>context,getProjectState:()=>({contextToken}),
      readGridDrafts:()=>({drafts:structuredClone(drafts),orphans:[]}),setGridDraft:(id,value,token)=>{writes.push({id,value:structuredClone(value),token});drafts=drafts.filter(d=>d.draftId!==id);if(value)drafts.push(structuredClone(value));}},
    WorkspaceShell:{detach(){}},oc:{gridBindings:[]},TextEncoder,
    // The draft check is the subject; the next native read is a fixed sentinel.
    apiRequest:async()=>({ok:false,error:'sentinel'})};
  vm.runInNewContext(executable,sandbox,{filename:'grid-system-workspace.production.js'});
  const ui=sandbox.window.InfiniteGridWorkspace,seam=ui.__pristine,dialog=nodes.get('infiniteGridWorkspace');
  for(const id of new Set([...F.sourceFields,...F.bindingFields,'igSurface','igCard','igCardU','igCardV','igStatus','igDraftNote'])){const n=node('input');n.id=id;nodes.set(id,n);}
  for(const a of ['U','V']){nodes.get('ig'+a+'Source').value='repeat';nodes.get('ig'+a+'Step').value='600';nodes.get('ig'+a+'Phase').value='0';}
  nodes.get('igMainAlong').value='u';
  function mount(id='fresh',extras={}){
    dialog.open=true;
    const s={context,contextToken,draftId:id,draftSchema:F.GRID_SCHEMA,mode:'source',source:null,binding:null,busy:false,initializing:false,baseRef:null,inputPins:new Map(),rawOverrides:new Map(),ruleDraft:null,vertices:[],references:{grids:[]},...extras};
    seam.setState(s);s.initialRaw=JSON.stringify(seam.rawForm(s));s.initialSourceKey=seam.sourceEditorKey();return s;
  }
  const state=mount();
  return {ui,seam,dialog,nodes,writes,state,mount,drafts:()=>structuredClone(drafts),resetProject:()=>{context={};contextToken='replacement';},
    seed:value=>{drafts=structuredClone(value);},cancel:()=>events.get('cancel')({preventDefault(){}})};
}
// 具名撤回（決策包第 6 題第 5 項）：OPEN_ZERO_WRITE、RETURN_ZERO_WRITE、CANCEL_ZERO_WRITE、FULL_EMPTY
// 驗的是「未改動的新網格不寫草稿」，條文推不出：D56（公理層.md:1089）原始輸入「可為空」，
// R54（:2737）對新建沒有「首次輸入才建立」。改驗 main 16f64b652：新建表單開啟即保存原始草稿。
// 同時守住 #559 稽核的回歸：未改欄位的新來源仍可直接預覽建立（草稿檢查通過）。
test('B188_D14_OPEN_WRITES_RAW_DRAFT: capturing a new untouched form saves its raw input as a draft',()=>{
  const h=harness();h.seam.capture(h.state);
  assert.equal(h.writes.length,1,'B188_D14_OPEN_WRITES_RAW_DRAFT');assert.equal(h.drafts().length,1,'B188_D14_OPEN_WRITES_RAW_DRAFT');
  assert.deepEqual(h.drafts()[0].rawForm,JSON.parse(h.state.initialRaw),'B188_D14_OPEN_WRITES_RAW_DRAFT');
});
test('B188_D14_UNTOUCHED_NEW_PUBLISHABLE: an untouched new source passes the draft check before its first preview',async()=>{
  const h=harness();h.seam.capture(h.state);
  await assert.rejects(h.seam.validateDraftPins(h.state),error=>/無法核對目前草稿來源/.test(error.message)&&!/草稿已變更/.test(error.message),
    'B188_D14_UNTOUCHED_NEW_PUBLISHABLE');
});
test('B188_D14_CANCEL_KEEPS_RAW_DRAFT: native dialog cancel keeps the new form as a raw draft',()=>{
  const h=harness();h.cancel();assert.equal(h.dialog.open,false,'B188_D14_CANCEL_KEEPS_RAW_DRAFT');
  assert.equal(h.drafts().length,1,'B188_D14_CANCEL_KEEPS_RAW_DRAFT');
});
test('B188_D14_FIRST_INPUT: the first incomplete raw edit is kept unchanged on return',()=>{
  const h=harness();h.nodes.get('igName').value='  未完成  ';h.nodes.get('igUStep').value='-';h.ui.close();
  assert.equal(h.drafts().length,1,'B188_D14_FIRST_INPUT');const saved=h.drafts()[0];
  assert.equal(saved.rawForm.igName,'  未完成  ','B188_D14_FIRST_INPUT');assert.equal(saved.rawForm.igUStep,'-','B188_D14_FIRST_INPUT');
});
test('B188_D14_OWNED_RETAINS: a previously saved draft is retained even if its form equals the initial form',()=>{
  const h=harness();const saved={draftId:'fresh',inputRefs:[],rawForm:JSON.parse(h.state.initialRaw)};h.seed([saved]);h.ui.close();
  assert.equal(h.drafts().length,1,'B188_D14_OWNED_RETAINS');assert.equal(h.drafts()[0].draftId,'fresh','B188_D14_OWNED_RETAINS');
});
test('B188_D14_EXISTING_PRISTINE: untouched editing of an existing source still does not create a draft',()=>{
  const h=harness();h.state.source={id:7};h.ui.close();assert.equal(h.writes.length,0,'B188_D14_EXISTING_PRISTINE');
});
test('B188_D14_FULL_NEW_OBEYS_LIMIT: a new form at the sixteen-draft limit reports overflow and writes nothing',()=>{
  const prior=Array.from({length:16},(_,i)=>({draftId:'old-'+i,inputRefs:[]})),h=harness(prior);
  assert.throws(()=>h.ui.flush(),/16 份（上限）/,'B188_D14_FULL_NEW_OBEYS_LIMIT');
  assert.equal(h.writes.length,0,'B188_D14_FULL_NEW_OBEYS_LIMIT');assert.deepEqual(h.drafts(),prior,'B188_D14_FULL_NEW_OBEYS_LIMIT');
});
test('B188_D14_FULL_EDIT: actual new input still obeys the existing sixteen-draft limit',()=>{
  const prior=Array.from({length:16},(_,i)=>({draftId:'old-'+i,inputRefs:[]})),h=harness(prior);h.nodes.get('igName').value='changed';
  assert.throws(()=>h.ui.flush(),/16 份（上限）/,'B188_D14_FULL_EDIT');assert.equal(h.writes.length,0,'B188_D14_FULL_EDIT');assert.deepEqual(h.drafts(),prior,'B188_D14_FULL_EDIT');
});
test('B188_D14_OWNER: an old editor cannot capture into a replacement project',()=>{
  const h=harness();h.nodes.get('igName').value='old edit';h.resetProject();h.seam.capture(h.state);
  assert.equal(h.writes.length,0,'B188_D14_OWNER');
});
test('B188_D14_RULE_INPUT: an explicitly started rule draft is not mistaken for an untouched form',()=>{
  const h=harness();h.state.draftSchema=F.GRID_RULE_SCHEMA;h.state.ruleDraft={intent:'create',ruleKey:null};h.ui.flush();
  assert.equal(h.writes.length,1,'B188_D14_RULE_INPUT');assert.equal(h.drafts()[0].ruleDraft.intent,'create','B188_D14_RULE_INPUT');
});
// 驗證報告撤回 W5：上面只測 source 模式。新的「套用」（binding）表單同樣照 main 16f64b652 開啟即存原始草稿
// （D56 公理層.md:1089「可為空」；R54 :2737 對新建沒有首次輸入規則）。
test('B188_D14_BINDING_OPEN_WRITES_RAW_DRAFT: a new untouched binding form also saves its raw input as a draft',()=>{
  const h=harness(),s=h.mount('fresh-binding',{mode:'binding',systemRaw:''});h.seam.capture(s);
  assert.equal(h.writes.length,1,'B188_D14_BINDING_OPEN_WRITES_RAW_DRAFT');const saved=h.drafts().find(d=>d.draftId==='fresh-binding');
  assert.equal(saved?.kind,'binding','B188_D14_BINDING_OPEN_WRITES_RAW_DRAFT');assert.equal(saved.intent,'create','B188_D14_BINDING_OPEN_WRITES_RAW_DRAFT');
  assert.deepEqual(saved.rawForm,JSON.parse(s.initialRaw),'B188_D14_BINDING_OPEN_WRITES_RAW_DRAFT');
});
