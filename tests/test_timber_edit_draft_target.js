'use strict';
// 角材編修表單的未套用輸入屬於哪一支角材（公理層 D56：草稿記的是「某個目標」的原始輸入，
// 目標含基底的固定身分與內容；只有經該目標的預覽與確認才改 World）。
// 這裡跑 app.js 的原始碼片段：表單 HTML（feTbSelectedHTML）、重畫前後的草稿保存與還原
// （inspectorState／restoreInspectorState）、套用入口（feTimberEditApply）。
// DOM 是受控的替身：只把產品產出的表單 HTML 解析成欄位，不模擬任何產品判斷。
// 真 Chromium 的同一串操作在 tests/diagnostics/timber_edit_selection_draft_browser.cjs。
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=process.env.GEOMETRY_TIMBER_DRAFT_ROOT || path.resolve(__dirname,'..');
const source=fs.readFileSync(path.join(root,'geometry-web/app.js'),'utf8');
function slice(from,to){
  const start=source.indexOf(from),end=source.indexOf(to,start);
  assert.ok(start>=0&&end>start,'app.js 片段界標不見了：'+from+' … '+to);
  return source.slice(start,end);
}
const STATE=slice('function inspectorState(pane, bid) {','/* Some fields, including the advanced guide expression');
const FORM=slice('function timberInspectorHeadingHTML(','/* GEO-191:刪角材共用路徑');
const APPLY=slice('async function feTimberEditApply(id) {','/* ---- 右欄「形狀」頁');
const FIELDS=['A','B','Dir','Side','Role','Pri','Anchor','Selector'];
const escape=s=>String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const unescape=s=>s.replace(/&(amp|lt|gt|quot|#39);/g,(_,name)=>({amp:'&',lt:'<',gt:'>',quot:'"','#39':"'"}[name]));
function control(id,tagName,value,options=null){
  let current=value;
  const node={id,tagName,dataset:{},defaultValue:value,options,matches:selector=>selector==='input,select',focus(){},
    add(option){options.push(option);},
    get selectedOptions(){return options?options.filter(option=>option.value===current):undefined;}};
  // 與瀏覽器相同：select 設成不存在的選項值時不會變成那個值。
  Object.defineProperty(node,'value',{get:()=>current,set(next){current=options&&!options.some(option=>option.value===String(next))?'':String(next);}});
  return node;
}
/* 把產品產出的 HTML 讀成欄位。只認表單會用到的三種標籤，其餘原樣略過。 */
function parse(html){
  const fields=new Map(),details=new Map();let form=null;
  const formTag=/<form id="tbEditForm"([^>]*)>/.exec(html);
  if(formTag){const target=/ data-timber-edit-target="([^"]*)"/.exec(formTag[1]);form={dataset:target?{timberEditTarget:unescape(target[1])}:{}};}
  for(const [,id,rest] of html.matchAll(/<input id="([^"]+)"([^>]*)>/g))
    fields.set(id,control(id,'INPUT',unescape((/ value="([^"]*)"/.exec(rest)||[,''])[1])));
  for(const [,id,body] of html.matchAll(/<select id="([^"]+)">(.*?)<\/select>/gs)){
    const options=[...body.matchAll(/<option value="([^"]*)"( selected)?>([^<]*)<\/option>/g)].map(([,value,selected,text])=>({value:unescape(value),selected:!!selected,textContent:text}));
    fields.set(id,control(id,'SELECT',(options.find(option=>option.selected)||options[0]).value,options));
  }
  for(const [,id] of html.matchAll(/<details id="([^"]+)"/g))details.set(id,{id,open:false});
  return {form,fields,details};
}
function setup(){
  const timbers=[
    {id:90,A:20,B:20,dir:'+u',side:'+n',role:'boundary',L:4000,definition:{anchor:'at-face e0',selector:'',priority:1}},
    {id:91,A:27,B:33,dir:'-v',side:'+n',role:'custom',L:2960,definition:{anchor:'at-face e2',selector:'through 600',priority:7}}];
  const fe={timbers,sel:null,timberSelection:new Set()},oc={busy:false,edit:{bid:1}};
  const notices=[],adapter=[],legacy=[],redraws=[];
  let content={form:null,fields:new Map(),details:new Map()};
  const pane={id:'faceInspectorContent',dataset:{bid:'1',placement:'[1]',referencePage:'',gridIdentity:'new'},scrollTop:0,parentElement:{scrollTop:0},
    contains:()=>false,
    querySelector(selector){
      if(selector==='#tbEditForm')return content.form;
      const id=/^#([\w-]+)$/.exec(selector)?.[1];
      return id?content.fields.get(id)||content.details.get(id)||null:null;
    },
    querySelectorAll(selector){
      if(selector==='input[id],select[id]')return [...content.fields.values()];
      if(selector==='details[id]')return [...content.details.values()];
      throw Error('未預期的選擇器：'+selector);
    }};
  const sandbox={console,JSON,Number,String,Set,Map,Option:function(text,value){this.textContent=text;this.value=value;},
    document:{activeElement:null,body:{classList:{add(){},remove(){}}}},window:{},fe,oc,
    ReferenceWorkspace:{escape},GridRuleLines:{parseAnchor:()=>null,parseExpression:()=>null},
    TB_ROLE_OPTS:[['boundary','邊框材'],['primary','主支'],['secondary','副支'],['custom','自訂']],
    timberRoleName:role=>role,timberDirectionName:direction=>direction,timberSideOptions:()=>[['+n','朝內'],['-n','朝外']],
    feSurf:()=>({id:1}),feTimberAnchorLabel:()=>'',engineeringSourceSummary:()=>'',
    referenceAnchorOptions:()=>['at-face e0','at-face e2','at-line guide 1'].map(value=>`<option value="${value}">${value}</option>`).join(''),
    $:id=>id==='faceInspectorContent'?pane:null,feReadonly:()=>false,feSid:()=>1,feMarkInvalid(){},
    toast:message=>notices.push(message),
    TimberEdit:{applyLegacyFields:async(id,release)=>{adapter.push(id);release();return true;}},
    mutate:async lines=>{legacy.push(lines);return true;},
    feLoadGuides:async()=>{},feSyncOverlays(){},renderFaceLayers(){},drawFaceEditor(){}};
  sandbox.renderFaceInspector=()=>{redraws.push(fe.sel?.id ?? null);render();};
  vm.createContext(sandbox);
  vm.runInContext(STATE+FORM+APPLY+'\nthis.ported={inspectorState,restoreInspectorState,feTbSelectedHTML,feTimberEditApply};',sandbox,{filename:'app.js'});
  const {inspectorState,restoreInspectorState,feTbSelectedHTML,feTimberEditApply}=sandbox.ported;
  /* 新角材放置表單與參考線欄位同在這個窗格、id 同樣以 tb／ref 開頭；它們的目標不是被選的角材。 */
  const others=()=>[control('tbA','INPUT','30'),control('tbAnchor','SELECT','',[{value:'',textContent:''},{value:'at-face e0',textContent:'e0'}]),control('refGuideRatio','INPUT','1')];
  const build=()=>{const next=parse(feTbSelectedHTML(1));for(const node of others())next.fields.set(node.id,node);return next;};
  // 與 renderFaceInspector 相同的次序：先存、換掉內容、再還原。
  function render(){const saved=inspectorState(pane,1);content=build();restoreInspectorState(pane,saved);}
  const select=id=>{fe.sel=id==null?null:{kind:'timber',id};fe.timberSelection=new Set(id==null?[]:[id]);render();};
  const values=(from=content)=>Object.fromEntries(FIELDS.map(key=>[key,from.fields.get('tbEdit'+key)?.value ?? null]));
  const fresh=()=>values(build());
  const type=input=>{for(const [key,value] of Object.entries(input)){
    const node=content.fields.get(key.startsWith('tb')||key.startsWith('ref')?key:'tbEdit'+key);node.value=value;assert.equal(node.value,value,'測試輸入必須是該欄位能接受的值：'+key);}};
  return {fe,oc,pane,notices,adapter,legacy,redraws,select,render,values,fresh,type,feTimberEditApply,other:id=>content.fields.get(id).value,
    replaceForm:id=>{const sel=fe.sel;fe.sel={kind:'timber',id};const form=parse(feTbSelectedHTML(1));fe.sel=sel;content.form=form.form;for(const [key,node] of form.fields)content.fields.set(key,node);}};
}
const TYPED_ON_90={A:'98',B:'45',Dir:'-u',Side:'-n',Role:'primary',Pri:'9',Anchor:'at-line guide 1',Selector:'between t1 t2'};

test('D56-TARGET-SWITCH: 換選另一支角材後，表單每一欄都等於那支角材的全新表單',()=>{
  const s=setup();s.select(90);
  assert.deepEqual(s.values(),s.fresh(),'選取後的表單就是該角材的定義');
  s.type(TYPED_ON_90);assert.deepEqual(s.values(),TYPED_ON_90);
  s.select(91);
  assert.deepEqual(s.values(),s.fresh(),'TBEDIT_SWITCH_SHOWS_NEW_TIMBER_ONLY');
  for(const key of FIELDS)assert.notEqual(s.values()[key],TYPED_ON_90[key],'TBEDIT_SWITCH_NO_FIELD_FROM_PREVIOUS_'+key);
  assert.equal(s.values().A,'27','表單取自 91 的定義');
});
test('D56-TARGET-SWITCH: 什麼都沒打，換選後也不沿用上一支的畫面值',()=>{
  const s=setup();s.select(91);s.select(90);
  assert.deepEqual(s.values(),s.fresh(),'TBEDIT_SWITCH_UNTYPED_SHOWS_NEW_TIMBER_ONLY');
  assert.equal(s.values().A,'20');assert.equal(s.values().Role,'boundary');
});
test('D56-TARGET-SAME: 同一支、同一版定義的重畫保留未套用輸入',()=>{
  const s=setup();s.select(90);s.type(TYPED_ON_90);
  s.render();s.render();
  assert.deepEqual(s.values(),TYPED_ON_90,'TBEDIT_SAME_TARGET_REDRAW_KEEPS_INPUT');
  // 定義內容相同的重新載入（新的物件、相同的值）仍是同一個目標。
  s.fe.timbers=s.fe.timbers.map(timber=>({...timber,definition:{...timber.definition}}));s.render();
  assert.deepEqual(s.values(),TYPED_ON_90,'TBEDIT_SAME_CONTENT_RELOAD_KEEPS_INPUT');
});
test('D56-TARGET-BASE: 同一支角材的定義變了，表單顯示現況，不留舊畫面值',()=>{
  for(const [name,change] of [['A',t=>{t.A=40;}],['B',t=>{t.B=60;}],['dir',t=>{t.dir='-u';}],['side',t=>{t.side='-n';}],['role',t=>{t.role='primary';}],
    ['anchor',t=>{t.definition={...t.definition,anchor:'at-face e2'};}],['selector',t=>{t.definition={...t.definition,selector:'through 600'};}],
    ['priority',t=>{t.definition={...t.definition,priority:4};}],['definition',t=>{delete t.definition;}]]){
    const s=setup();s.select(90);s.type({A:'98'});
    change(s.fe.timbers[0]);s.render();
    assert.deepEqual(s.values(),s.fresh(),'TBEDIT_CHANGED_BASE_SHOWS_CURRENT_'+name);
  }
});
test('D56-TARGET-RETURN: 回到原角材顯示它的定義；先前沒套用的輸入不會跟著任何一支',()=>{
  const s=setup();s.select(90);s.type(TYPED_ON_90);s.select(91);s.select(90);
  assert.deepEqual(s.values(),s.fresh(),'TBEDIT_RETURN_SHOWS_DEFINITION');
  s.type({A:'98'});s.select(null);s.select(90);
  assert.deepEqual(s.values(),s.fresh(),'TBEDIT_RESELECT_AFTER_CLEAR_SHOWS_DEFINITION');
});
test('D56-TARGET-SCOPE: 新角材放置表單與參考線欄位不因換選角材而被清掉',()=>{
  const s=setup();s.select(90);s.type({tbA:'45',tbAnchor:'at-face e0',refGuideRatio:'3'});
  s.select(91);s.select(null);s.select(90);
  assert.deepEqual([s.other('tbA'),s.other('tbAnchor'),s.other('refGuideRatio')],['45','at-face e0','3'],'TBEDIT_OTHER_DRAFTS_UNAFFECTED');
});
test('D56-APPLY-GUARD: 畫面上的表單不是這支角材目前的定義時，拒絕並說明，不送任何指令',async()=>{
  // 選取已換成 91，但畫面仍是為 90 開的表單（漏重畫的過期畫面）。
  const stale=setup();stale.select(90);stale.type({A:'98'});
  stale.fe.sel={kind:'timber',id:91};stale.fe.timberSelection=new Set([91]);
  assert.equal(await stale.feTimberEditApply(91),false,'TBEDIT_APPLY_STALE_FORM_REFUSED');
  assert.deepEqual([stale.adapter,stale.legacy],[[],[]],'TBEDIT_APPLY_STALE_FORM_NO_COMMAND');
  assert.equal(stale.notices.length,1);assert.match(stale.notices[0],/角材 91.*沒有送出/,'TBEDIT_APPLY_STALE_FORM_REASON');
  assert.equal(stale.oc.busy,false,'TBEDIT_APPLY_STALE_FORM_LOCK_FREE');
  assert.deepEqual(stale.redraws,[91],'TBEDIT_APPLY_STALE_FORM_REREAD');
  assert.deepEqual(stale.values(),stale.fresh(),'TBEDIT_APPLY_STALE_FORM_SHOWS_CURRENT');
  // 同一支，但表單開啟後定義已變。
  const moved=setup();moved.select(90);moved.type({A:'98'});moved.fe.timbers[0].definition={...moved.fe.timbers[0].definition,anchor:'at-face e2'};
  assert.equal(await moved.feTimberEditApply(90),false,'TBEDIT_APPLY_CHANGED_BASE_REFUSED');
  assert.deepEqual([moved.adapter,moved.legacy],[[],[]],'TBEDIT_APPLY_CHANGED_BASE_NO_COMMAND');
  // 角材已不存在。
  const gone=setup();gone.select(90);gone.fe.timbers=gone.fe.timbers.filter(timber=>timber.id!==90);
  assert.equal(await gone.feTimberEditApply(90),false,'TBEDIT_APPLY_MISSING_TIMBER_REFUSED');
  assert.deepEqual([gone.adapter,gone.legacy],[[],[]],'TBEDIT_APPLY_MISSING_TIMBER_NO_COMMAND');
});
test('D56-APPLY-CURRENT: 表單就是這支角材目前的定義時，照常交給既有的預覽流程',async()=>{
  const s=setup();s.select(90);s.type({A:'98'});
  assert.equal(await s.feTimberEditApply(90),true,'TBEDIT_APPLY_CURRENT_FORM_PROCEEDS');
  assert.deepEqual(s.adapter,[90],'TBEDIT_APPLY_CURRENT_FORM_ONE_HANDOFF');
  assert.deepEqual([s.notices,s.redraws,s.oc.busy],[[],[],false],'TBEDIT_APPLY_CURRENT_FORM_NO_REFUSAL');
  // 換選之後在新角材上輸入，送出的是新角材。
  s.select(91);s.type({A:'55'});
  assert.equal(await s.feTimberEditApply(91),true);assert.deepEqual(s.adapter,[90,91],'TBEDIT_APPLY_AFTER_SWITCH_TARGETS_NEW_TIMBER');
});
