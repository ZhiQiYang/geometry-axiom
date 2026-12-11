/* R205D A1: execute shipping presentation functions with minimal DOM/native
 * boundary doubles. This is not a browser, layout, pointer or L4 receipt. */
'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=process.env.R205D_UI_ROOT||path.join(__dirname,'..');
const source=file=>fs.readFileSync(path.join(root,'geometry-web',file),'utf8');
const app=source('app.js'),parameters=source('parameters.js');
const plain=value=>JSON.parse(JSON.stringify(value));
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function between(text,start,end){const a=text.indexOf(start),b=text.indexOf(end,a+start.length);assert(a>=0&&b>a,'fixture: existing source function '+start);return text.slice(a,b);}
class Element {
  constructor(tag='div'){this.tag=tag;this.attrs={};this.dataset={};this.children=[];this.listeners={};this.style={};this.hidden=false;this._text='';this._html='';this.classList={toggle(){},add(){},remove(){},contains(){return false;}};}
  set textContent(v){this._text=String(v);this.children=[];}
  get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
  set innerHTML(v){this._html=String(v);}
  get innerHTML(){return this._html;}
  get childNodes(){return this.children;}
  setAttribute(k,v){this.attrs[k]=String(v);if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=String(v);}
  getAttribute(k){return this.attrs[k]??null;}
  append(...nodes){for(const n of nodes){n.parentElement=this;this.children.push(n);}}
  appendChild(n){this.append(n);return n;}
  prepend(n){n.parentElement=this;this.children.unshift(n);}
  replaceChildren(...nodes){this.children=[];this.append(...nodes);}
  addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
  querySelector(){return null;}
  querySelectorAll(){return [];}
  focus(){}
}
const flatten=n=>[n,...n.children.flatMap(flatten)];
const el=(tag,attrs={},parent)=>{const n=new Element(tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);parent?.append(n);return n;};
const derived={kind:'placement',id:10,derived:true,fillId:6,componentCount:2,empty:false,bbox:[-40,-30,220,180],placed:true,cx:0,cy:0};
const ordinary={kind:'placement',id:11,bbox:[0,0,200,100],placed:true,cx:300,cy:0};
function environment(){
  const nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
  const ctx={},calls=[],env={console,structuredClone,TextEncoder,clearTimeout,setTimeout,innerWidth:1400,
    oc:{faces:[plain(derived),plain(ordinary)],parameters:[],parameterUses:[],gridSystems:[],spaces:[],bmap:{},selection:[],focus:null,stack:[],navigationSequence:1},
    ReferenceWorkspace:{escape:esc,context:()=>ctx},el,OC_W:260,OC_H:220,KIND_ZH:{placement:'承載面',boundary:'面',space:'空間'},
    FaceProjection:{get:()=>null,summary:()=>''},feSurf:()=>null,surfNormalLabel:()=>'+z',AXIS_WORD:{},
    document:{createElement:tag=>new Element(tag),getElementById:node,querySelector:()=>null,querySelectorAll:()=>[],addEventListener(){},body:new Element('body')},
    $:node,window:{addEventListener(){}},hydrateIcons(){},syncCompositionLayout(){},disarmEdgeInputs(){},captureDirtyInputs:()=>[],
    ocFind:(kind,id)=>env.oc.faces.find(f=>f.kind===kind&&f.id===id),ocSelected:()=>true,
    apiRequest:async command=>{calls.push(['api',command]);return {ok:true};},toast:message=>calls.push(['toast',message]),
    setStatus:message=>calls.push(['status',message]),drawObjects(){},ocObjectOpening:false,view3:false,
    leaveFocus:async()=>{env.oc.focus=null;},setView3:async(v,opts)=>{calls.push(['view',v,opts]);env.view3=v;},
    renderObjects:async opts=>{calls.push(['render',opts]);},selectObject:(kind,id)=>{calls.push(['select',kind,id]);env.oc.sel={kind,id};},centerOnNode:(kind,id)=>calls.push(['center',kind,id]),openPanel(){},
    EngineeringAdapter:{navigateObject:async target=>{calls.push(['navigate',plain(target)]);if(!['guide','timber','grid','placement'].includes(target.kind))throw Error('定位資料不完整');}},
    SectionProfileWorkspace:{openObject:async(kind,id)=>calls.push(['profile',kind,id])},
    cardCenter:(kind,id)=>kind==='parameter'?{x:id,y:0}:{x:id,y:100}};
  env.window.SectionProfileWorkspace=env.SectionProfileWorkspace;
  vm.createContext(env);
  // The optional helper is product code, not a fallback implementation of the
  // behavior under test. Base call sites have no dependency on this function.
  if(app.includes('function placementKindName('))vm.runInContext(between(app,'function placementKindName(','\n/* ---- ops 重放'),env);
  return {env,node,calls,ctx};
}
function face(f){const e=environment();vm.runInContext(between(app,'function faceCard(','/* 成員面法向'),e.env);const before=JSON.stringify(f),card=e.env.faceCard(f);assert.equal(JSON.stringify(f),before,'R205D_CARD_READ_ZERO_WRITE');return card;}
function inspector(f){const e=environment(),pane=new Element();vm.runInContext(between(app,'function renderInspectorBody(','/* #116: one definition'),e.env);e.env.renderInspectorBody({readonly:true,pane,selection:{kind:'placement',id:f.id},object:f,spaces:[]});return pane.innerHTML;}
function parameterEnvironment(){const e=environment();vm.runInContext(parameters.slice(0,parameters.indexOf('/* GEO-227')),e.env);return {...e,P:e.env.window.ParameterUI};}

test('R205D_NONRECTANGULAR_CARD_LABEL_AND_FOOTER',()=>{
  const card=face(plain(derived));assert.match(card.textContent,/派生宿主 · 鋪排 #6/,'R205D_VARIANT_LABEL');
  assert.match(card.textContent,/260×210 mm · 外框/,'R205D_UNION_SIZE');assert.doesNotMatch(card.textContent,/4 頂點|自帶矩形/,'R205D_NOT_FOUR_VERTICES');
  const outline=flatten(card).find(n=>n.tag==='rect'&&n.attrs.x==='-40');assert.equal(outline?.attrs.fill,'none','R205D_BBOX_NOT_REGION');assert.ok(outline.attrs['stroke-dasharray'],'R205D_BBOX_DASHED');
});
test('R205D_EMPTY_CARD_AND_INSPECTOR_HAVE_NO_FAKE_SIZE',()=>{
  const f={...derived,empty:true,componentCount:0,bbox:[0,0,0,0]},card=face(f),html=inspector(f);
  assert.match(card.textContent,/空有效範圍/,'R205D_EMPTY_CARD');assert.doesNotMatch(card.textContent,/1×1|0×0|4 頂點/,'R205D_EMPTY_NOT_DIMENSIONS');
  assert.match(html,/<span>外框尺寸<\/span><b>空有效範圍<\/b>/,'R205D_EMPTY_INSPECTOR');
  assert.equal(flatten(card).filter(n=>n.tag==='rect'&&n.attrs.stroke==='#2f8f7b').length,0,'R205D_EMPTY_NO_OUTLINE');
});
test('R205D_ORDINARY_RECTANGLE_AND_TYPED_ID_STAY_COMPATIBLE',()=>{
  const card=face(plain(ordinary));assert.match(card.textContent,/自帶矩形 · 無邊界/);assert.match(card.textContent,/200×100 mm · 4 頂點/);
  assert.equal(card.attrs['data-kind'],'placement');assert.equal(face(plain(derived)).attrs['data-kind'],'placement');assert.match(inspector(derived),/260 × 210 mm/);
});
function canvasModel(){const e=environment(),text=source('canvas-context-menu.js');
  vm.runInContext(between(text,'const KIND_NAMES','const KIND_ICONS'),e.env);
  Object.assign(e.env,{writable:()=>'',navigable:()=>'',deletable:()=>true,item:(act,label,iconName,reason='',extra={})=>({act,label,reason,...extra}),view:(act,label)=>({act,label}),KIND_ICONS:{}});
  vm.runInContext(between(text,'function model(target)','function selectTarget'),e.env);return e;
}
test('R205D_CANVAS_MENU_NAMES_DERIVED_AND_ORDINARY_SEPARATELY',()=>{
  const {env}=canvasModel(),a=env.model({kind:'placement',id:10}),b=env.model({kind:'placement',id:11});
  assert.equal(a.title,'派生宿主 10','R205D_CANVAS_MENU_DERIVED_NAME');assert.doesNotMatch(a.tiles.find(x=>x.act==='open').reason,/自帶矩形/,'R205D_CANVAS_REFUSAL_REASON');
  assert.equal(b.title,'自帶矩形面 11');assert.match(b.tiles.find(x=>x.act==='open').reason,/自帶矩形/);
});
test('R205D_CANVAS_MULTI_MENU_KEEPS_TYPED_VARIANT_NAMES',()=>{
  const {env}=canvasModel();env.oc.selection=[{kind:'placement',id:10},{kind:'placement',id:11}];
  assert.equal(env.model({multi:true}).meta,'派生宿主 10、自帶矩形面 11','R205D_MULTI_MENU_DERIVED_NAME');
});
test('R205D_VIEW_MENU_NAMES_DERIVED_HOST',()=>{
  const e=environment(),text=source('view-context-menu.js');vm.runInContext(between(text,'const NAMES','const host'),e.env);
  Object.assign(e.env,{navReason:()=>'',item:(act,label,iconName,extra={})=>({act,label,...extra}),alignment:()=>[]});
  vm.runInContext(between(text,'function model(t)','async function openFace'),e.env);
  const a=e.env.model({hit:{root:{kind:'placement',id:10},boundaryId:null}}),b=e.env.model({hit:{root:{kind:'placement',id:11},boundaryId:null}});
  assert.equal(a.title,'派生宿主 10','R205D_VIEW_MENU_DERIVED_NAME');assert.equal(b.title,'自帶矩形面 11');assert.ok(a.tiles[0].reason,'R205D_A1_NO_EDIT_DOOR');
});
test('R205D_HIDDEN_ROOT_NAMES_DERIVED_HOST',()=>{
  const e=environment();Object.assign(e.env,{settings:new Element(),activeScope:()=>({kind:'project'}),state:()=>({views:[0,1,2],layers:[],hidden:[{kind:'placement',id:10},{kind:'placement',id:11}]}),pin:()=>({}),current:()=>true});
  vm.runInContext(between(source('workspace-view.js'),'function syncControls()','async function controlsChanged'),e.env);e.env.syncControls();
  assert.equal(e.node('v3HiddenRoots').children[0].children[0].textContent,'派生宿主 10','R205D_HIDDEN_DERIVED_NAME');
  assert.equal(e.node('v3HiddenRoots').children[1].children[0].textContent,'自帶矩形面 11');
});
test('R205D_THREE_VIEW_PICK_AND_ARIA_KEEP_DERIVED_KIND',async()=>{
  const e=environment(),V={pin:()=>({}),pick:async()=>({ok:true,status:'HIT',target:{root:{kind:'placement',id:10}},hoverOps:[]}),rootOK:()=>true,rootKey:r=>r.kind+':'+r.id};e.env.WorkspaceView=V;e.env.window.WorkspaceView=V;
  vm.runInContext(between(app,'async function pickAt(','function createHoverPickScheduler('),e.env);
  const hit=await e.env.pickAt({scope:{kind:'project'},nativePoint:{}});assert.equal(hit.desc,'派生宿主 10','R205D_PICK_DERIVED_NAME');assert.equal(hit.target.root.kind,'placement');
  Object.assign(e.env,{STYLE:[{}],overlay:new Element()});vm.runInContext(between(app,'function replay(','/* ---- 重繪'),e.env);const canvas=new Element();
  e.env.replay([{op:'rect',s:0,owner:{kind:'placement',id:10},x0:0,y0:0,x1:10,y1:10}],canvas);
  assert.equal(canvas.children[0].attrs['aria-label'],'派生宿主 10','R205D_ARIA_DERIVED_NAME');
});
// U3（#527 預審必修 2）：派生宿主的「開啟」由拒絕改為唯讀進入來源面。
// 用真正的產品函式 openCanvasObject＋openDerivedHost 驗新契約；只替換讀取傳輸、
// 導航終點與過期守門這三個邊界，不補假的 openDerivedHost。
function openEnvironment({surfaces,current=true}={}){
  const e=environment(),focus=[];
  e.env.presentationCurrent=()=>()=>current;
  e.env.api=async command=>{e.calls.push(['read',command]);return command==='surfaces'?{ok:true,surfaces:surfaces??[
    {id:10,derived:true,sourceBoundaryId:3,fillId:6},{id:11,derived:false}]}:{ok:false};};
  e.env.enterFocus=async(...args)=>{focus.push(plain(args));};
  vm.runInContext(between(app,'async function openDerivedHost(','async function returnDerivedSource('),e.env);
  vm.runInContext(between(app,'async function openCanvasObject(','function canvasCardDoubleDown('),e.env);
  return {...e,focus};
}
const noRectangle=calls=>calls.filter(c=>c[0]==='status'||c[0]==='toast').every(c=>!/自帶矩形/.test(c[1]));
test('R205D_OPEN_DERIVED_IS_READONLY_ENTRY_NOT_RECTANGLE_AND_WRITES_NOTHING',async()=>{
  const e=openEnvironment();await e.env.openCanvasObject('placement',10);
  assert.deepEqual(e.focus,[['face',3,{derivedHost:10}]],'R205D_OPEN_DERIVED_ENTERS_READONLY_SOURCE_FACE');
  assert.deepEqual(e.calls,[['read','surfaces']],'R205D_OPEN_DERIVED_ONLY_READS');
  assert.ok(noRectangle(e.calls),'R205D_OPEN_DERIVED_NOT_RECTANGLE');
  assert.equal(e.env.ocObjectOpening,false,'R205D_OPEN_DERIVED_RELEASES_GUARD');
});
test('R205D_OPEN_DERIVED_GONE_OR_STALE_DOES_NOT_ENTER',async()=>{
  const gone=openEnvironment({surfaces:[{id:11,derived:false}]});await gone.env.openCanvasObject('placement',10);
  assert.deepEqual(gone.focus,[],'R205D_OPEN_DERIVED_GONE_REFUSES');
  assert.equal(gone.calls.filter(c=>c[0]==='toast').length,1,'R205D_OPEN_DERIVED_GONE_EXPLAINS');
  assert.ok(noRectangle(gone.calls),'R205D_OPEN_DERIVED_GONE_NOT_RECTANGLE');
  const stale=openEnvironment({current:false});await stale.env.openCanvasObject('placement',10);
  assert.deepEqual(stale.focus,[],'R205D_OPEN_DERIVED_STALE_DOES_NOT_ENTER');
});
test('R205D_OPEN_ORDINARY_PLACEMENT_STILL_REFUSES',async()=>{
  const e=openEnvironment();await e.env.openCanvasObject('placement',11);
  assert.deepEqual(e.focus,[],'R205D_OPEN_ORDINARY_NO_ENTRY');
  assert.deepEqual(e.calls.map(c=>c[0]),['status'],'R205D_OPEN_ORDINARY_ONE_STATUS_ZERO_WRITE');
  assert.ok(noRectangle(e.calls),'R205D_OPEN_ORDINARY_NOT_RECTANGLE');
});
const slotUses=()=>[
  {parameterId:90,fieldId:1,kind:'panel-fill',id:6,slot:'threshold',label:'鋪排 6 · 承接門檻 X',navigationTarget:{kind:'boundary',id:3},canvasTargets:[{kind:'boundary',id:3},{kind:'placement',id:10}]},
  {parameterId:90,fieldId:2,kind:'panel-fill',id:6,slot:'gap',label:'鋪排 6 · 縫寬',navigationTarget:{kind:'boundary',id:3},canvasTargets:[{kind:'boundary',id:3},{kind:'placement',id:10}]},
  {parameterId:90,fieldId:3,kind:'derived-placement',id:10,slot:'h',label:'派生宿主 10 · 角材截面高 h',navigationTarget:{kind:'placement',id:10},canvasTargets:[{kind:'placement',id:10}]}];
test('R205D_USAGE_NATIVE_SOURCE_NOT_RECOUNTED_BY_FRONTEND',()=>{
  const {env,P}=parameterEnvironment();env.oc.parameters=[{id:91,card:{id:91,name:'引用者',fields:[{id:2,name:'a',expression:{op:'ref',parameterId:90,fieldId:1}}]}}];
  env.oc.gridSystems=[{id:7,name:'主格',uDefinition:{parameterRefs:{step:{parameterId:90,fieldId:2}}}}];
  env.oc.parameterUses=[{kind:'parameter',id:91,parameterId:90,fieldId:1},{kind:'grid-system',id:7,parameterId:90,fieldId:2},...slotUses()];
  assert.deepEqual(plain(P.usage(90)),env.oc.parameterUses,'R205D_ONE_REFERENCE_INVENTORY');
});
test('R205D_THREE_REAL_SLOTS_AND_CARD_REFERENCE_UNIT',()=>{
  const {env,P}=parameterEnvironment(),o={id:90,name:'來源',card:{fields:[{id:1,name:'X',value:{num:'8',den:'1',unit:'mm'}}]}};env.oc.parameters=[o];env.oc.parameterUses=slotUses();
  assert.equal(P.usage(90).length,3,'R205D_THREE_SLOTS');assert.match(P.card(o).textContent,/3 處使用/,'R205D_CARD_THREE_SLOTS');
  env.oc.parameterUses.push({kind:'grid-card-reference',id:2,parameterId:90,paths:[{fieldId:1,axis:'u'},{fieldId:2,axis:'v'}]});assert.equal(P.usage(90).length,4,'R205D_D64_ONE_CARD_TWO_PATHS');
  env.oc.parameterUses=[];assert.match(P.card(o).textContent,/0 處使用/,'R205D_UNDO_UI_ZERO_USAGE');
});
test('R205D_RELATIONS_DEDUP_TARGETS_WITHOUT_DEDUP_SLOTS',()=>{
  const {env,P}=parameterEnvironment();env.oc.parameters=[{id:90,card:{fields:[]}}];env.oc.parameterUses=slotUses();const g=new Element();P.relations(g,new Set(['parameter:90','boundary:3','placement:10']));
  assert.equal(P.usage(90).length,3);assert.equal(g.children.length,2,'R205D_RELATION_ONE_LINE_PER_TARGET');assert.deepEqual(g.children.map(n=>n.attrs.x2),['3','10']);
});
test('R205D_USAGE_BUTTONS_USE_TYPED_NAVIGATION_TARGETS',()=>{
  const {env}=parameterEnvironment();env.oc.parameterUses=slotUses();
  // Execute the original HTML builder with the same read-only usage inventory.
  Object.assign(env,{usage:env.window.ParameterUI.usage,useLabel:env.window.ParameterUI.useLabel,esc,sourcePreparation:null});vm.runInContext(between(parameters,'function editorHtml(s)','/* 游標處插入'),env);
  const html=env.editorHtml({card:{id:90,name:'來源'},fresh:false});
  assert.equal((html.match(/data-param-use="boundary:3"/g)||[]).length,2,'R205D_FILL_BUTTON_TARGET');assert.equal((html.match(/data-param-use="placement:10"/g)||[]).length,1,'R205D_HEIGHT_BUTTON_TARGET');
});
test('R205D_USE_LABEL_FOLLOWS_CURRENT_OWNER_NAME',()=>{
  // Native rows carry typed identity only; renaming a grid system or a card must
  // not change the read model, so the visible label is composed from current names.
  const {env,P}=parameterEnvironment();
  env.oc.parameters=[{id:91,card:{id:91,name:'改名後卡',fields:[{id:2,name:'寬',expression:{op:'ref',parameterId:90,fieldId:1}}]}}];
  env.oc.gridSystems=[{id:7,name:'改名後網格'}];
  env.oc.parameterUses=[
    {parameterId:90,kind:'parameter',id:91,ownerFieldId:2,slot:'expression',label:'參數 91 · 欄位 2',paths:[{fieldId:1}],navigationTarget:{kind:'parameter',id:91},canvasTargets:[{kind:'parameter',id:91}]},
    {parameterId:90,fieldId:2,kind:'grid-system',id:7,axis:'u',slot:'stagger',label:'網格系統 7 · u stagger',navigationTarget:{kind:'grid-system',id:7},canvasTargets:[{kind:'grid-system',id:7}]},
    ...slotUses()];
  assert.deepEqual(P.usage(90).map(P.useLabel),['改名後卡.寬','改名後網格 · u stagger','鋪排 6 · 承接門檻 X','鋪排 6 · 縫寬','派生宿主 10 · 角材截面高 h'],'R205D_USE_LABEL_FOLLOWS_CURRENT_OWNER_NAME');
  Object.assign(env,{usage:P.usage,useLabel:P.useLabel,esc,sourcePreparation:null});vm.runInContext(between(parameters,'function editorHtml(s)','/* 游標處插入'),env);
  const html=env.editorHtml({card:{id:90,name:'來源'},fresh:false});
  assert.ok(html.includes('>改名後網格 · u stagger</button>')&&html.includes('>改名後卡.寬</button>'),'R205D_USE_BUTTON_LABEL_FOLLOWS_CURRENT_OWNER_NAME');
  env.oc.gridSystems=[];env.oc.parameters=[];
  assert.equal(P.useLabel(env.oc.parameterUses[1]),'網格系統 7 · u stagger','R205D_USE_LABEL_FALLS_BACK_TO_NATIVE_IDENTITY');
});
for(const kind of ['boundary','placement'])test('R205D_USAGE_NAVIGATION_'+kind.toUpperCase()+'_IS_INSPECTOR_ONLY',async()=>{
  const {P,env,calls}=parameterEnvironment();env.oc.focus={t:'face',id:3};env.view3=true;await P.jump(kind,kind==='boundary'?3:10);
  assert.deepEqual(calls.filter(c=>c[0]==='select'),[['select',kind,kind==='boundary'?3:10]],'R205D_USE_SELECT_TARGET');
  assert.equal(env.oc.focus,null);assert.equal(env.view3,false,'R205D_USE_LEAVES_THREE_VIEW');assert.equal(calls.some(c=>['navigate','toast','api'].includes(c[0])),false,'R205D_USE_NO_UNKNOWN_OWNER_OR_WRITE');
  assert.equal(calls.filter(c=>c[0]==='render').at(-1)[1]?.persistPositions,false,'R205D_USE_NO_CANVAS_POS_WRITE');
});
for(const kind of ['section-profile','profile-member','profile-run'])test('R205D_USAGE_NAVIGATION_'+kind.toUpperCase(),async()=>{
  const {P,calls}=parameterEnvironment();await P.jump(kind,21);assert.deepEqual(calls,[['profile',kind,21]],'R205D_PROFILE_USE_TYPED_TARGET');
});
// Execute the real DOM observation expressions in a minimal VM. This double
// has no layout engine and supplies no Chromium or physical-input evidence.
function panNavigationFixture(options={}){
  const rect=(left,top,width,height)=>({left,top,right:left+width,bottom:top+height,width,height,x:left,y:top});
  // The worker observed x=766.5,y=379,dx=-119,dy=266. These mock rectangles
  // reproduce those four observed values; their other values are not a dump.
  const viewport=options.worker?rect(450,246,514,532):rect(350,140,600,500);
  const cardRect=options.worker?rect(736,196,180,100):rect(660,260,180,100);
  if(options.centered){cardRect.left=viewport.left+viewport.width/2-cardRect.width/2;cardRect.top=viewport.top+viewport.height/2-cardRect.height/2;}
  const state={open:!!options.lesson&&!options.collapsed,panX:0,panY:0,pressed:null,frames:0,hits:0};
  const model=Object.freeze({world:'unchanged native dump',canvasPos:Object.freeze({x:19,y:31})});
  const events=[],actions=[],reads=[],hits=[],presses=[],observations=[];
  const classes=values=>({contains:name=>values().includes(name)});
  function node(tagName,id,parentElement=null,classNames=[]){
    const n={tagName,id,parentElement,hidden:false,classList:classes(()=>classNames),getBoundingClientRect:()=>rect(0,0,1,1)};
    n.contains=target=>{for(let p=target;p;p=p.parentElement)if(p===n)return true;return false;};
    n.closest=selector=>{for(let p=n;p;p=p.parentElement)for(const item of selector.split(',')){
      if(item[0]==='.'&&p.classList.contains(item.slice(1)))return p;
      if(item==='[role="button"]'&&p.role==='button')return p;
      if(item==='[contenteditable]'&&p.contenteditable)return p;
      if(!item.startsWith('.')&&!item.startsWith('[')&&p.tagName.toLowerCase()===item.toLowerCase())return p;
    }return null;};
    n.style=new Proxy({}, {set(){throw Error('fixture forbids DOM style writes');}});
    return n;
  }
  const owner=node('SECTION','canvasViewport'),ocv=node('svg','ocv',owner),card=node('g','parameterCard',ocv,['ocard']);
  ocv.getBoundingClientRect=()=>({...viewport});
  card.getBoundingClientRect=()=>rect(cardRect.left+state.panX,cardRect.top+state.panY,cardRect.width,cardRect.height);
  const lesson=node('DIV','paramGridLesson',owner),stage=node('BUTTON','paramGridLessonStage',lesson),picture=node('svg','',stage),lessonRect=node('rect','',picture);
  lesson.classList=classes(()=>state.open?['is-open','is-canvas']:['is-collapsed','is-canvas']);
  lesson.getBoundingClientRect=()=>state.open?rect(462,318,420,330):rect(462,318,100,44);
  Object.defineProperty(stage,'hidden',{get:()=>!state.open});
  const overlay=node('DIV','otherOverlay',owner),action=node('g','cardAction',card,['card-enter']),actionRect=node('rect','',action);action.role='button';
  const preferred=options.worker?{x:766.5,y:379}:{x:700,y:350};
  const atPreferred=(x,y)=>Math.abs(x-preferred.x)<1e-8&&Math.abs(y-preferred.y)<1e-8;
  const within=(r,x,y)=>x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom;
  function targetAt(x,y){
    if(options.covered)return overlay;
    if(options.race&&state.hits>=2)return overlay;
    if(state.open&&within(lesson.getBoundingClientRect(),x,y))return lessonRect;
    if(options.interactive&&atPreferred(x,y))return actionRect;
    if(options.obscuredCenter&&atPreferred(x,y))return overlay;
    if(!within(viewport,x,y))return null;
    return within(card.getBoundingClientRect(),x,y)?card:ocv;
  }
  const document={
    querySelector:selector=>selector==='#ocv'?ocv:selector==='#paramGridLesson'?(options.lesson?lesson:null):selector==='#paramGridLessonStage'?(options.lesson?stage:null):selector.startsWith('.ocard')?card:null,
    elementFromPoint:(x,y)=>{state.hits++;const hit=targetAt(x,y);hits.push({x,y,tag:hit?.tagName,id:hit?.id,inCanvas:!!hit&&ocv.contains(hit),interactive:!!hit?.closest('button,input,select,textarea,a,[role="button"],[contenteditable],.card-enter')});actions.push({kind:'hit',x,y,inCanvas:!!hit&&ocv.contains(hit)});return hit;},
  };
  const denied=new Proxy({}, {get(){throw Error('fixture forbids direct camera, World or storage access');},set(){throw Error('fixture forbids direct camera, World or storage access');}});
  const context=vm.createContext({document,innerWidth:1400,innerHeight:1000,oc:denied,localStorage:denied,requestAnimationFrame:cb=>{state.frames++;cb();}});
  const read=async expression=>{reads.push(expression);const value=await vm.runInContext(expression,context);observations.push({value,before:JSON.stringify(value)});return value;};
  const ctl=async selector=>{actions.push({kind:'ctl',selector});assert.equal(selector,'#paramGridLessonClose','fixture expected real lesson close control');if(!options.closeFails)state.open=false;};
  const send=async(method,params)=>{
    events.push({method,params});actions.push({kind:'input',type:params.type});
    if(params.type==='mousePressed'){
      const hit=targetAt(params.x,params.y);presses.push({x:params.x,y:params.y,lessonOpen:state.open,inCanvas:!!hit&&ocv.contains(hit),interactive:!!hit?.closest('button,input,select,textarea,a,[role="button"],[contenteditable],.card-enter')});
      state.pressed={x:params.x,y:params.y};
    }
    if(params.type==='mouseMoved'){
      if(options.moveError)throw options.moveError;
      if(!options.stuck&&state.pressed){state.panX+=params.x-state.pressed.x;state.panY+=params.y-state.pressed.y;}
    }
    if(params.type==='mouseReleased')state.pressed=null;
  };
  return {send,read,ctl,state,events,actions,reads,hits,presses,observations,model,preferred};
}
test('R205D_BROWSER_PAN_USES_TRUSTED_MIDDLE_INPUT_WITHOUT_MUTATING_OBSERVATIONS',async()=>{
  const {panCardIntoView}=require('../geometry-web/derived_host_workflow_test.js');
  const fixture=panNavigationFixture(),before=JSON.stringify(fixture.model);
  await assert.doesNotReject(()=>panCardIntoView(fixture,'.ocard[data-kind="parameter"][data-id="90"]'),'R205D_PAN_VM_NORMAL_PATH');
  assert.ok(fixture.observations.every(row=>JSON.stringify(row.value)===row.before),'R205D_PAN_READ_ONLY_INPUT');
  assert.equal(JSON.stringify(fixture.model),before,'R205D_PAN_VM_WORLD_UNCHANGED');
  assert.deepEqual(fixture.events,[
    {method:'Input.dispatchMouseEvent',params:{type:'mousePressed',x:700,y:350,button:'middle',buttons:4,clickCount:1}},
    {method:'Input.dispatchMouseEvent',params:{type:'mouseMoved',x:600,y:430,button:'middle',buttons:4}},
    {method:'Input.dispatchMouseEvent',params:{type:'mouseReleased',x:600,y:430,button:'middle',buttons:0,clickCount:1}},
  ],'R205D_PAN_TRUSTED_MIDDLE_BUTTON');
  assert.ok(fixture.reads.some(text=>text.startsWith('new Promise')&&text.includes('requestAnimationFrame'))&&fixture.state.frames===2,'R205D_PAN_FRAME_COMPLETION');
  assert.ok(fixture.reads.every(text=>!/(?:oc\.(?:panX|panY|zoom)|\.style\.|scrollIntoView|visible\s*=)/.test(text)),'R205D_PAN_NO_DIRECT_CAMERA_OR_DOM_WRITE');
  const collapsed=panNavigationFixture({lesson:true,collapsed:true});
  await assert.doesNotReject(()=>panCardIntoView(collapsed,'.ocard'),'R205D_PAN_ALREADY_COLLAPSED_CONTINUES');
  assert.equal(collapsed.actions.filter(row=>row.kind==='ctl').length,0,'R205D_PAN_ALREADY_COLLAPSED_NO_HIDDEN_CLOSE');
  for(const freshContext of ['first-visit','fresh-cold-profile']){
    const worker=panNavigationFixture({worker:true,lesson:true}),world=JSON.stringify(worker.model);let error=null;
    try{await panCardIntoView(worker,'.ocard[data-kind="parameter"][data-id="90"]');}catch(caught){error=String(caught);}
    assert.ok(error===null&&worker.actions.some(row=>row.kind==='ctl'&&row.selector==='#paramGridLessonClose')&&worker.presses.length===1&&!worker.presses[0].lessonOpen,'R205D_PAN_LESSON_CLOSED_BEFORE_PRESS');
    assert.deepEqual(worker.events.map(row=>[row.params.type,row.params.x,row.params.y]),[['mousePressed',766.5,379],['mouseMoved',647.5,645],['mouseReleased',647.5,645]],'R205D_PAN_WORKER_COORDINATES');
    assert.ok(worker.presses.every(row=>row.inCanvas&&!row.interactive),'R205D_PAN_PRESS_OWNED_BY_OCV');
    assert.ok(worker.observations.every(row=>JSON.stringify(row.value)===row.before),'R205D_PAN_WORKER_READ_ONLY_INPUT');
    assert.equal(JSON.stringify(worker.model),world,'R205D_PAN_FRESH_CONTEXT_WORLD_UNCHANGED');
    assert.equal(worker.actions.filter(row=>row.kind==='ctl').length,1,'R205D_PAN_FRESH_CONTEXT_CLOSES_ONCE');
    assert.ok(freshContext,'fixture fresh context label');
  }
  for(const options of [{interactive:true},{obscuredCenter:true}]){
    const alternate=panNavigationFixture(options);let error=null;
    try{await panCardIntoView(alternate,'.ocard');}catch(caught){error=String(caught);}
    assert.ok(error===null&&alternate.presses.length===1&&alternate.presses[0].inCanvas&&!alternate.presses[0].interactive&&
      (alternate.presses[0].x!==alternate.preferred.x||alternate.presses[0].y!==alternate.preferred.y),'R205D_PAN_SKIPS_INTERACTIVE_OR_OBSCURED_HIT');
  }
  const capped=panNavigationFixture({stuck:true});await panCardIntoView(capped,'.ocard');
  assert.equal(capped.presses.length,4,'R205D_PAN_FOUR_ATTEMPT_LIMIT');
  assert.equal(capped.state.frames,8,'R205D_PAN_TWO_FRAMES_PER_ATTEMPT');
});
test('R205D_BROWSER_PAN_REJECTS_OBSCURED_CONTROL_AND_ALWAYS_RELEASES_CAPTURE',async()=>{
  const {panCardIntoView}=require('../geometry-web/derived_host_workflow_test.js');
  const covered=panNavigationFixture({covered:true});
  await assert.rejects(()=>panCardIntoView(covered,'.ocard'),/R205D_PAN_CONTROL_UNREACHABLE/);
  assert.deepEqual(covered.events,[],'R205D_PAN_OBSCURED_CONTROL_NO_INPUT');
  const error=Error('simulated CDP transport failure'),failed=panNavigationFixture({moveError:error});
  await assert.rejects(()=>panCardIntoView(failed,'.ocard'),candidate=>candidate===error);
  assert.deepEqual(failed.events.map(row=>row.params.type),['mousePressed','mouseMoved','mouseReleased'],'R205D_PAN_RELEASE_FINALLY');
  const centered=panNavigationFixture({centered:true});await panCardIntoView(centered,'.ocard');
  assert.deepEqual(centered.events,[],'R205D_PAN_CENTERED_NO_INPUT');
  assert.ok(centered.hits.length>=2&&centered.hits.every(row=>row.inCanvas&&!row.interactive),'R205D_PAN_CENTERED_RECHECKS_HIT');
  const blockedCentered=panNavigationFixture({centered:true,covered:true});let blockedError=null;
  try{await panCardIntoView(blockedCentered,'.ocard');}catch(caught){blockedError=String(caught);}
  assert.ok(blockedError?.includes('R205D_PAN_CONTROL_UNREACHABLE')&&blockedCentered.events.length===0,'R205D_PAN_CENTERED_OBSTRUCTION_REJECTED');
  const race=panNavigationFixture({race:true});let raceError=null;
  try{await panCardIntoView(race,'.ocard');}catch(caught){raceError=String(caught);}
  assert.ok(raceError?.includes('R205D_PAN_CONTROL_UNREACHABLE')&&race.events.length===0,'R205D_PAN_RECHECK_BEFORE_PRESS');
  const closeFails=panNavigationFixture({worker:true,lesson:true,closeFails:true});let closeError=null;
  try{await panCardIntoView(closeFails,'.ocard');}catch(caught){closeError=String(caught);}
  assert.ok(closeError?.includes('R205D_PAN_CONTROL_UNREACHABLE')&&closeFails.events.length===0,'R205D_PAN_REJECTS_UNDISMISSED_LESSON');
});

// 列車四（段三）：全集 pin 原本放在下一項 R205D_HISTORY 的開頭。test_l4_canvas_history 會以
// 「加了無關新段」的結構 current 呼叫那一項（L4_CANVAS_UNRELATED_REGISTERED_ADDITIONS…），pin 必然不符，
// 列車二（#579）起 node:l4_canvas_history 3 紅（列車二 f16ccaea6、列車三 c3e269771 已各自同樣修正）。pin 移到獨立一項，只讀真實登錄；數值與斷言訊息不變。
test('R205D_R01_R54_CURRENT_FULL_UNION_PINNED',()=>{
  const registry=require('../geometry-web/canvas_registry.js'),current=registry.load(root,{allowCandidates:true});
  // Current union after train 2 (actual cdp_sections.d): main 9766e5a9 109/7347;
  // #579 P420 124->187 (+63), P5454 +19; #543 P5091 +57; #570 P4313 +40,
  // P4314 +44, P4635 +8 (its P5356 was withdrawn in #570 itself); #580 none.
  // Train 3: #560 P5341 +52, P5344 +23 (116/7653). Train 4 section 3: #561 (H5)
  // P1163 +97, P1236 +49, P2054 +15, P4541 +346, P4549 +84, P4924 +39,
  // P4956 +74, P5355 +0 (candidate, cost pending) -> 124/8357. #563 (H3): P5193 +59,
  // P5353 +0 (candidate); #562 (H4): P1285, P1286, P4923, P4953, P5073, P5354 +0
  // (candidates, cost pending) -> 132/8416. Sections 1, 2 and 4 (#587, #589, #591)
  // register no canvas section. Train 4 section 5-1 #566 (H2 02-04, via #590):
  // P2053 +51, P20531 +45, P20550 +120 -> 135/8632 (stack branch, recounted
  // from the merged cdp_sections.d). H2 06 replay: P2058 +0 (candidate, cost
  // pending) -> 136/8632; P4314 keeps its declared 44 until re-measured.
  // H2 05 (R-FT2 independent RC column): P2056 +0 (candidate, cost pending) -> 137/8632.
  assert.deepEqual({sections:Object.keys(current.golden.sections).length,total:current.golden.total,
    P420:current.golden.sections.P420,P5454:current.golden.sections.P5454},
    {sections:137,total:8632,P420:187,P5454:19},'R205D_R01_R54_CURRENT_FULL_UNION');
});
test('R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS',()=>{
  const registry=require('../geometry-web/canvas_registry.js'),current=registry.load(root,{allowCandidates:true});
  // Explicit structural fixture counts; no measured artifact or fragment is written.
  const own=current.drivers.find(row=>row.id==='P2055');current.golden.total+=53-own.assertions;own.assertions=53;current.golden.sections.P2055=53;
  const extra=structuredClone(current.extensions[0]);extra.id='P9998';extra.assertions=2;current.extensions.push(extra);current.golden.sections.P9998=2;current.golden.total+=2;
  current.plan.shards[1].sections.splice(-1,0,'P9998');
  const before=JSON.stringify(current),expected=structuredClone(current.baseline.golden);
  // Fixed historical scope: the archived legacy set plus the two sections
  // retained by the pre-touch oracle. These are its existing exact contracts,
  // not an exclusion list that grows whenever another PR registers a section.
  // Actual values still come from the complete current registry through the
  // ORIGINAL call sites below; never substitute the archive for actual input.
  for(const [id,count] of [['P2052',28],['P1162',504]]){
    assert.ok(!Object.hasOwn(expected.sections,id),'R205D_HISTORY_RETAINED_IDENTITY');
    expected.sections[id]=count;expected.total+=count;
  }
  for(const file of ['tests/test_canvas_shards.js','tests/test_boundary_pair_browser_scope.js']){
    const text=fs.readFileSync(path.join(root,file),'utf8'),line=text.split('\n').find(row=>/^\s*const touchInput\s*=/.test(row));
    assert.ok(line,'R205D_HISTORY_ORIGINAL_CALL_SITE');
    const context={registered:current,golden:current.golden,plan:current.plan,r16Extension:require('./diagnostics/r16_canvas_extension.cjs'),
      shards:{loadGolden:()=>current.golden,loadPlan:()=>current.plan},require:name=>{assert.equal(name,'../geometry-web/canvas_registry.js');return {load:()=>current};}};
    vm.runInNewContext(line+'\nresult=touchInput;',context);
    assert.deepEqual(plain(context.result.golden),expected,'R205D_HISTORY_EXACT_LEGACY_COUNTS');
    assert.equal(JSON.stringify(current),before,'R205D_HISTORY_SOURCE_ZERO_WRITE');
  }
});
test('R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION',()=>{
  const python=process.env.GEOMETRY_PYTHON||(process.platform==='win32'?'python':'python3');
  const run=require('node:child_process').spawnSync(python,['-B','tests/diagnostics/derived_host_registry_adversary.py'],{cwd:root,encoding:'utf8',timeout:60000});
  assert.equal(run.status,1,'R205D_FAKE_COST_REJECTED\n'+run.stdout+run.stderr);
  const target=run.stderr.split(/\r?\n/).filter(line=>line.startsWith('R205D_TARGET_NATIVE_RECEIPT: '));
  assert.equal(target.length,1,'R205D_FAKE_COST_ORIGINAL_RECEIPT_JUDGE\n'+run.stdout+run.stderr);
  assert.match(target[0],/^R205D_TARGET_NATIVE_RECEIPT: R386_NATIVE_EXACT_COST_COVERAGE: missing=\['node:derived_host_presentation'(?:, 'py:test_derived_host_read_model')?\] extra=\[\]$/);
});
test('R205D_PENDING_BROWSER_DECLARATION_REMAINS_OUTSIDE_FORMAL_ACCEPTANCE',()=>{
  const registry=require('../geometry-web/canvas_registry.js'),entry=JSON.parse(fs.readFileSync(path.join(root,'geometry-web/cdp_sections.d/P2055.json'),'utf8'));
  if(entry.provenance.kind==='candidate')assert.throws(()=>registry.load(root),/R386_CANVAS_COST_RECEIPT_REQUIRED: P2055/,'R205D_PENDING_STILL_BLOCKED');
  else assert.equal(registry.load(root).acceptance,true,'R205D_ADOPTED_REAL_RECEIPT_VALIDATED');
});
test('R205D_PARAM_USAGE_SURVIVES_SOURCE_INSPECTOR_MOUNT',()=>{
  // Shipping source-inspector.js mounted on the shipping #paramUsage shape (parameters.js
  // editorHtml): the use list must stay in the reused <details> so the user can navigate.
  const inspector=require(path.join(root,'geometry-web','source-inspector.js'));
  class Node {
    constructor(doc,tag){this.ownerDocument=doc;this.tagName=tag.toUpperCase();this.id='';this.dataset={};this.children=[];this.parent=null;this.attrs={};this.open=false;this._text='';this.listeners={};this.classList={add:()=>{}};}
    get isConnected(){let n=this;while(n.parent)n=n.parent;return n===this.ownerDocument.root;}
    set textContent(v){this._text=String(v);this.children=[];}
    get textContent(){return this._text+this.children.map(c=>c.textContent).join('');}
    set innerHTML(v){this._text=String(v);this.children=[];}
    get innerHTML(){return this._text;}
    setAttribute(k,v){this.attrs[k]=String(v);if(k==='id')this.id=String(v);if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=String(v);}
    append(...nodes){for(const n of nodes){n.remove();n.parent=this;this.children.push(n);}}
    remove(){if(this.parent){this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null;}}
    matches(sel){if(sel.startsWith('#'))return this.id===sel.slice(1);const m=sel.match(/^\[([a-z-]+)\]$/);if(m)return m[1] in this.attrs||(m[1].startsWith('data-')&&m[1].slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase()) in this.dataset);return this.tagName===sel.toUpperCase();}
    all(){return this.children.flatMap(c=>[c,...c.all()]);}
    querySelector(sel){if(sel.startsWith(':scope > '))return this.children.find(c=>c.matches(sel.slice(9)))||null;return this.all().find(n=>n.matches(sel))||null;}
    querySelectorAll(sel){return this.all().filter(n=>n.matches(sel));}
    addEventListener(name,fn){(this.listeners[name]??=[]).push(fn);}
    removeEventListener(){}
  }
  const doc={createElement:tag=>new Node(doc,tag)};doc.root=new Node(doc,'html');
  const mk=(tag,attrs={},parent)=>{const n=doc.createElement(tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);parent?.append(n);return n;};
  const host=mk('section',{id:'parameterEditor'},doc.root),usage=mk('details',{id:'paramUsage'},host);
  mk('summary',{},usage).textContent='使用關係與交換';
  const list=mk('ul',{},usage),targets=['boundary:1','placement:10'];
  for(const target of targets)mk('button',{'data-param-use':target},mk('li',{},list)).textContent='use '+target;
  mk('div',{'data-parameter-evidence-host':''},usage);
  inspector.mount(host,{selection:'parameter:90',context:()=>({}),stamp:()=>1,read:async()=>({}),readSnapshot:async()=>({}),navigate:async()=>{}});
  assert.equal(usage.dataset.sourceInspector,'parameter:90','R205D_PARAM_USAGE_INSPECTOR_REUSES_DETAILS');
  assert.deepEqual(usage.querySelectorAll('[data-param-use]').map(b=>b.dataset.paramUse),targets,'R205D_PARAM_USAGE_SURVIVES_SOURCE_INSPECTOR_MOUNT');
  assert.equal(usage.querySelectorAll('[data-source-body]').length,1,'R205D_PARAM_USAGE_SINGLE_SOURCE_BODY');
  assert.ok(usage.querySelector('[data-parameter-evidence-host]'),'R205D_PARAM_USAGE_EVIDENCE_HOST_KEPT');
});
