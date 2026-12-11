/* DQ-550-01 選項 A（決策佇列 2026-12-10 委託表第 4 項）的函式層回歸。
 * 執行：node --test tests/diagnostics/dq550_01_apply_wording_vm.cjs
 * 「預覽套用」只送出 `grid … from-binding <已提交配置>`（D10、D30、D56），
 * 不含畫面上尚未提交的配置輸入。A 只改既有文案：按鈕、既有套用說明 #igApplyNote
 * 與本次預覽題名；不新增入口、按鈕或常駐說明。
 * 真正執行 shipped applicationState／applyBinding；DOM、原生 query 回覆與
 * commit 是明示 double，不是瀏覽器或原生交易證據。
 */
'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..');
const product=fs.readFileSync(process.env.GEOMETRY_GRID_WORKSPACE_SOURCE||path.join(root,'geometry-web/grid-system-workspace.js'),'utf8');
const marker='  window.InfiniteGridWorkspace={';
assert.equal(product.split(marker).length,2,'DQ550_01_VM_SINGLE_EXPORT');
const executable=product.replace(marker,marker+`__dq550Test:{applicationState,applyBinding,
  setState:x=>{state=x;},ports:p=>{commit=p.commit;reopenSameDraft=p.reopenSameDraft;}},`);
const UNCOMMITTED='本次不含尚未提交的配置輸入';

function fixture({existing=null}={}){
  const elements=new Map(),queries=[],commits=[],context={},contextToken='dq550-01-context';
  const element=id=>{
    if(elements.has(id))return elements.get(id);
    const node={id,value:'',dataset:{},open:false,textContent:'',disabled:false,hidden:false,
      classList:{add(){},remove(){},toggle(){}},style:{},setAttribute(){},addEventListener(){},
      append(){},focus(){},querySelector:()=>null,querySelectorAll:()=>[],showModal(){this.open=true;}};
    elements.set(id,node);return node;
  };
  const binding={id:3,system:17,boundary:42,vertexKey:1,cell:[0,0],anchor:[[0,1],[0,1]]};
  const env={GeometryProject:require(path.join(root,'geometry-web/project-store.js')),console,crypto,TextEncoder,Map,Set,JSON,structuredClone,
    window:{GridTrial:{mount(){}},addEventListener(){}},
    document:{body:{append(){}},createElement:element,getElementById:element,querySelector:()=>null},
    ReferenceWorkspace:{escape:String,busy:false,context:()=>context,getProjectState:()=>({contextToken}),
      history:{frame:0},getEvidenceState:()=>({}),readGridDrafts:()=>({drafts:[],orphans:[]})},
    oc:{gridBindings:[],parameters:[],focus:null},view3:false,setOcTool(){},closePanels(){},
    renderObjects:async()=>{},toast(){},
    apiRequest:async command=>{
      queries.push(command);
      if(command==='objects')return {ok:true,gridSystems:[],gridBindings:[structuredClone(binding)],parameters:[],faces:[]};
      if(command==='references')return {ok:true,grids:existing?[existing]:[]};
      if(command==='newid')return {ok:true,grid:5};
      throw Error('DQ550_01_VM_UNEXPECTED_NATIVE_COMMAND: '+command);
    }};
  vm.runInNewContext(executable,env,{filename:'grid-system-workspace.production.js'});
  const seam=env.window.InfiniteGridWorkspace.__dq550Test;
  // The dialog is the module's own first createElement('dialog') double.
  element('dialog').open=true;
  // mode is neither 'source' nor 'binding', so draftState() reports no other
  // draft kind; this test only covers the wording, not the draft guards.
  const s={mode:'apply-wording',binding,references:{grids:existing?[existing]:[]},context,contextToken,
    source:null,nativeChanged:false,bindingReady:true,inputPins:new Map(),pins:new Map()};
  seam.setState(s);
  seam.ports({commit:async(_s,line,title)=>{commits.push({line,title});return false;},reopenSameDraft:async()=>{}});
  return {seam,s,element,queries,commits};
}

test('DQ550_01_BUTTON_NAMES_COMMITTED: 套用按鈕寫明使用已提交配置',()=>{
  const button=product.match(/<button id="igApplyBinding"[^>]*>([^<]*)<\/button>/);
  assert.ok(button,'DQ550_01_BUTTON_PRESENT');
  assert.equal(button[1],'預覽套用已提交配置','DQ550_01_BUTTON_NAMES_COMMITTED');
  assert.equal((product.match(/id="igApplyBinding"/g)||[]).length,1,'DQ550_01_NO_NEW_BUTTON');
});

test('DQ550_01_APPLY_NOTE_EXCLUDES_UNCOMMITTED: 既有套用說明交代不含未提交輸入',()=>{
  const h=fixture();h.element('igSurface').value='2';
  // Not the current editor: applicationState still writes the note, while the
  // trailing syncDraftState() returns at its own current(s) check (no shell double).
  h.seam.setState(null);
  h.seam.applicationState(h.s);
  assert.equal(h.element('igApplyBinding').disabled,false,'DQ550_01_APPLY_ENABLED');
  assert.ok(h.element('igApplyNote').textContent.includes(UNCOMMITTED),'DQ550_01_APPLY_NOTE_EXCLUDES_UNCOMMITTED');
});

test('DQ550_01_PREVIEW_TITLE_EXCLUDES_UNCOMMITTED: 預覽題名交代已提交配置、不含未提交輸入',async()=>{
  const h=fixture();h.element('igSurface').value='2';
  await h.seam.applyBinding(h.s,null);
  assert.equal(h.commits.length,1,'DQ550_01_ONE_PREVIEW');
  assert.equal(h.commits[0].line,'grid 5 on 2 from-binding 3','DQ550_01_COMMAND_UNCHANGED');
  assert.ok(h.commits[0].title.includes('已提交的配置 3'),'DQ550_01_PREVIEW_TITLE_NAMES_COMMITTED');
  assert.ok(h.commits[0].title.includes(UNCOMMITTED),'DQ550_01_PREVIEW_TITLE_EXCLUDES_UNCOMMITTED');
});
