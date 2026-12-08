/* R01/R54 小修的函式層回歸。公理行號均先 CRLF→LF。
 * 執行：node --test tests/diagnostics/r01_new_binding_reopen_vm.cjs
 * 真正執行 shipped saveBoundary/reopenSameDraft/reopen/open/saveBinding，
 * 以及正式草稿 validator、來源指紋與預覽前 pins 守門。
 * DOM、原生 query 回覆、render 與 commit 結果是明示 double；不是瀏覽器、
 * 原生交易或正式 Canvas 成本證據。沒有構造操作收據。
 * D56 :1089–1090、R54 :2737–2738：只鎖住同一份新建草稿續編；
 * 不替使用者選新草稿，不把 source=null 自動改綁或重新 pin。
 */
'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..');
const P=require(path.join(root,'geometry-web/project-store.js'));
const product=fs.readFileSync(process.env.GEOMETRY_GRID_WORKSPACE_SOURCE||path.join(root,'geometry-web/grid-system-workspace.js'),'utf8');
const marker='  window.InfiniteGridWorkspace={';
assert.equal(product.split(marker).length,2,'R01_VM_SINGLE_EXPORT');
const executable=product.replace(marker,marker+`__reopenTest:{open,reopenSameDraft,saveBoundary,saveBinding,catalogPins,boundaryPin,bindingEditorKey,
  getState:()=>state,ports:p=>{render=p.render;commit=p.commit;}},`);
const clone=value=>JSON.parse(JSON.stringify(value));

async function fixture({commitResult=true}={}){
  const source={id:17,name:'使用者已選來源',mode:'infinite',mainAlong:'none',
    uDefinition:{source:'repeat',step:600,phase:0},vDefinition:{source:'repeat',step:400,phase:0}};
  const boundary={ok:true,id:42,kind:'unspecified',geometryFingerprint:'b'.repeat(64),
    loops:[{verts:[[0,0],[1200,0],[1200,800],[0,800]],fixity:[false,false,false,false],
      vertices:[{index:0,key:1},{index:1,key:2},{index:2,key:3},{index:3,key:4}]}]};
  const objects={ok:true,gridSystems:[source],gridBindings:[],parameters:[],faces:[{id:42,kind:'boundary'}]};
  const context={},contextToken='r01-new-binding-context',calls=[],commits=[],elements=new Map();
  let collection={drafts:[],orphans:[]},renders=0,seam;
  const element=id=>{
    if(elements.has(id))return elements.get(id);
    const node={id,value:'',dataset:{},open:false,textContent:'',disabled:false,
      classList:{add(){},remove(){},toggle(){}},style:{},setAttribute(){},addEventListener(){},
      append(){},focus(){},querySelector:()=>null,querySelectorAll:()=>[],showModal(){this.open=true;}};
    elements.set(id,node);return node;
  };
  const env={GeometryProject:P,console,crypto,TextEncoder,Map,Set,JSON,structuredClone,
    window:{GridTrial:{mount(){}},addEventListener(){}},
    document:{body:{append(){}},createElement:element,getElementById:element},
    ReferenceWorkspace:{escape:String,busy:false,context:()=>context,getProjectState:()=>({contextToken}),
      history:{frame:0},getEvidenceState:()=>({}),readGridDrafts:()=>clone(collection)},
    oc:{gridBindings:[],parameters:[],focus:null},view3:false,setOcTool(){},closePanels(){},
    renderObjects:async()=>{renders++;},toast:message=>calls.push(['toast',message]),
    apiRequest:async command=>{
      calls.push(['query',command]);
      if(command==='objects')return clone(objects);
      if(command==='surfaces')return {ok:true,surfaces:[]};
      if(command==='references'||command==='source-inspect')return {ok:true,sourceFingerprint:'fixture-only',grids:[]};
      if(command==='boundary 42')return clone(boundary);
      throw Error('R01_VM_UNEXPECTED_NATIVE_COMMAND: '+command);
    }};
  vm.runInNewContext(executable,env,{filename:'grid-system-workspace.production.js'});
  seam=env.window.InfiniteGridWorkspace.__reopenTest;
  const pins=await seam.catalogPins(objects,P.Features.GRID_SCHEMA),boundaryRef=await seam.boundaryPin(42,boundary);
  const draft={schema:P.Features.GRID_SCHEMA,draftId:'user-selected-new-binding',kind:'binding',intent:'create',baseRef:null,
    inputRefs:[clone(pins.get('grid-system:17')),clone(boundaryRef)],rawForm:{igSystem:'17',igBoundary:'42',igVertex:'outer:0',
      igCellI:' 001 ',igCellJ:' -2 ',igAnchorUN:'0',igAnchorUD:'1',igAnchorVN:'0',igAnchorVD:'1'}};
  P.Features.validateGridDraft(draft);
  const other=clone(draft);other.draftId='another-independent-create';other.rawForm.igCellI='7';
  collection={drafts:[draft,other],orphans:[]};
  seam.ports({commit:async(_s,line)=>{commits.push(line);return commitResult;},render:async s=>{
    // Only rendering is doubled. The state/source/draft choice is produced by
    // the complete original open() above, not reconstructed in this fixture.
    const form=s.restored?.rawForm||{...draft.rawForm,igCellI:'0',igCellJ:'0'};
    for(const [id,value]of Object.entries(form))element(id).value=value;
    for(const side of ['Left','Right','Top','Bottom'])element('igGrow'+side).value='0';
    element('igSurface').value='';
    s.boundaryId=42;s.boundary=clone(boundary);s.boundaryPin=clone(boundaryRef);
    s.vertices=boundary.loops[0].verts.map(([u,v],i)=>({key:i+1,index:i,loop:-1,u,v}));
    for(const v of s.vertices){element('igKey'+v.key+'U').value=String(v.u);element('igKey'+v.key+'V').value=String(v.v);}
    s.vertex=s.vertices[0];s.initialBindingKey=seam.bindingEditorKey(s);s.bindingReady=true;s.initializing=false;
  }});
  await seam.open({system:17,mode:'binding',draft:clone(draft)},true);
  return {seam,element,commits,calls,draft,other,source,boundary,get state(){return seam.getState();},
    get collection(){return clone(collection);},get renders(){return renders;},
    async saveBoundary(){element('igKey1U').value='-120';return seam.saveBoundary(seam.getState());}};
}

test('R01_NEW_BINDING_SAME_DRAFT: 邊界確認後仍續編使用者選定的同一份新建草稿',async()=>{
  const h=await fixture(),before=JSON.stringify(h.collection),raw=JSON.stringify(h.draft.rawForm),pins=JSON.stringify(h.draft.inputRefs);
  await h.saveBoundary();
  assert.equal(h.state.draftId,h.draft.draftId,'R01_NEW_BINDING_SAME_DRAFT');
  assert.equal(h.state.restored?.intent,'create','R01_NEW_BINDING_CREATE_INTENT');
  assert.equal(h.state.baseRef,null,'R01_NEW_BINDING_NO_FORMAL_BASE');
  assert.equal(JSON.stringify(h.state.restored?.rawForm),raw,'R01_NEW_BINDING_RAW_EXACT');
  assert.equal(JSON.stringify([...h.state.inputPins.values()]),pins,'R01_NEW_BINDING_NO_REPIN');
  assert.equal(JSON.stringify(h.collection),before,'R01_NEW_BINDING_OTHER_DRAFTS_UNCHANGED');
  assert.equal(h.renders,1,'R01_NEW_BINDING_WORLD_REDRAW');
  assert.equal(h.commits.length,1,'R01_NEW_BINDING_ONE_BOUNDARY_ATTEMPT');
  assert.match(h.commits[0],/^boundary-keyed 42 geometry-hash b{64} outline 1:-120,0 /,'R01_NEW_BINDING_BOUNDARY_COMMAND');
});

test('R01_NEW_BINDING_CANCEL_KEEPS_EDITOR: 邊界未確認時不重開、不另選草稿',async()=>{
  const h=await fixture({commitResult:false}),state=h.state,before=JSON.stringify(h.collection);
  await h.saveBoundary();
  assert.equal(h.state,state,'R01_NEW_BINDING_CANCEL_KEEPS_EDITOR');
  assert.equal(h.renders,0,'R01_NEW_BINDING_CANCEL_NO_REDRAW');
  assert.equal(JSON.stringify(h.collection),before,'R01_NEW_BINDING_CANCEL_RAW_EXACT');
});

test('R01_NEW_BINDING_SOURCE_REASON: 缺來源時要求明選來源，不錯稱只有邊界或頂點缺失',async()=>{
  const h=await fixture();await h.saveBoundary();
  // 原路由沒有攜帶 system；此修只更正拒絕原因，不補 system 或改 pins。
  const inputBefore=JSON.stringify(h.collection),calls=h.calls.length;
  await assert.rejects(h.seam.saveBinding(h.state),error=>error.message==='請重新明選網格來源。','R01_NEW_BINDING_SOURCE_REASON');
  assert.equal(JSON.stringify(h.collection),inputBefore,'R01_NEW_BINDING_SOURCE_REFUSAL_RAW_EXACT');
  assert.equal(h.calls.length,calls,'R01_NEW_BINDING_SOURCE_REFUSAL_NO_NATIVE');
  assert.equal(h.commits.length,1,'R01_NEW_BINDING_SOURCE_REFUSAL_NO_COMMIT');
});

test('R01_BINDING_BOUNDARY_REASON: 有來源而缺邊界或頂點時沿用原拒絕',async()=>{
  for(const missing of ['boundary','vertex']){
    const h=await fixture();h.state[missing]=null;
    await assert.rejects(h.seam.saveBinding(h.state),error=>error.message==='請選擇邊界，並點選一個實際頂點。','R01_BINDING_BOUNDARY_REASON_'+missing);
    assert.equal(h.commits.length,0,'R01_BINDING_INVALID_NO_COMMIT_'+missing);
  }
});

test('R01_BINDING_STALE_PIN: 明確恢復畫面來源也不能繞過原來源指紋守門',async()=>{
  const h=await fixture();await h.saveBoundary();
  // 僅在 double 中模擬已重新明選畫面來源；保留舊 boundary pin，讓真守門拒絕。
  h.state.source=h.source;h.boundary.geometryFingerprint='c'.repeat(64);
  await assert.rejects(h.seam.saveBinding(h.state),/草稿的來源、參數或頂點身分已變更／遺失/,'R01_BINDING_STALE_PIN');
  assert.equal(h.commits.length,1,'R01_BINDING_STALE_PIN_NO_COMMIT');
});
