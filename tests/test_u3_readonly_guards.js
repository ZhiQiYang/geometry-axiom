'use strict';
// Function-level UI guards. The U3 Chromium workflow separately covers real picking/navigation.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root = process.env.GEOMETRY_U3_UI_ROOT || path.resolve(__dirname, '..');
const source = file => fs.readFileSync(path.join(root, 'geometry-web', file), 'utf8');
const plain = value => JSON.parse(JSON.stringify(value));
const readonlyText = /唯讀|僅供查看/;

function node() {
  return {hidden:false, checked:false, style:{}, dataset:{}, innerHTML:'',
    classList:{add(){},remove(){},toggle(){}}, before(){},after(){},append(){},focus(){},
    setAttribute(){},addEventListener(){},getBoundingClientRect(){return {left:0,top:0,width:0,height:0};},
    querySelector(){return null;},querySelectorAll(){return [];}};
}
function menuFixture({readonly=false, selection={kind:'edge',loop:0,i:0}}={}) {
  const nodes = new Map(['feCtxMenu','feOpPanel','faceEditorViewport','feActionBar','faceGridToggle','faceSnapToggle','faceInspectorPane'].map(id=>[id,node()]));
  const mutations = [], calls = [], context = {}, frame = {}, loops = [{verts:[[0,0],[80,0],[80,50],[0,50]],fixity:[0,0,0,0]}];
  const oc = {edit:{bid:1,readonly},focus:{t:'face',id:1},bmap:{1:loops},busy:false};
  const fe = {sel:selection,timberSelection:new Set([7]),tool:'select',guides:[{id:9,axis:'u',offset:10}],timbers:[{id:7,A:20,B:30,L:80}],op:null};
  let config;
  const sandbox = {console,oc,fe,connection:{phase:'ready',session:'session'},innerWidth:1400,
    document:{getElementById:id=>nodes.get(id),createComment:node,createElementNS:node,body:{append(){}},activeElement:null,addEventListener(){}},
    $:id=>nodes.get(id),ReferenceWorkspace:{context:()=>context,history:{frame},assertEditable(){},assertAssemblyIdle(){},escape:String},
    feCurLoops:()=>loops,feSid:()=>0,feActionsFor:()=>[{act:'edit',label:'編輯',iconName:'edit'},{act:'delete',label:'刪除',iconName:'trash'},{act:'fixity',label:'固定',iconName:'edit'}],
    feEdges:()=>[{side:'bottom'}],feEdgeSideName:()=> '底邊',feTimberSuggestion:()=>({role:'boundary'}),
    feRunAction:async action=>mutations.push(action),feStartOp:()=>mutations.push('op'),feCancelOp(){},
    fiShowTab:name=>calls.push(name),openPanel(){},toast:message=>calls.push(message),
    feSnap:value=>value,fePoint:()=>({x:5,y:10}),cxFeSceneToVp:(x,y)=>({x,y}),
    CursorV2:{anchor:()=>''},icon:()=>'',FaceMenuIcons:{x:''},FE_OPS:{hole:{target:'point'}},
    ContextMenuShell:{create(value){config=value;return {hide(){},render(){},position(){},sync(){},open(){},state:null,isOpen:false};}}};
  const timber = {menuItems:()=>({copy:'',paste:'',repeat:'',batch:''}),prepareMenu:()=>calls.push('prepare-menu'),
    copy:async()=>mutations.push('copy'),openCreate:mode=>mutations.push(mode),openBatch:async()=>mutations.push('batch')};
  sandbox.TimberEdit = timber; sandbox.window = {TimberEdit:timber,addEventListener(){}};
  vm.runInNewContext(source('face-context-menu.js'),sandbox,{filename:'face-context-menu.js'});
  return {config,oc,fe,mutations,calls};
}
const menuActions = model => [...model.tiles,...model.groups.flat(),...Object.values(model.submenus).flat()];
function assertViewMenu(fixture,target={kind:'canvas',point:{x:5,y:10}}) {
  const model = fixture.config.model(target), actions = menuActions(model);
  assert.ok(actions.length > 0);
  assert.deepEqual([...new Set(actions.map(action=>action.act))].filter(act=>!['view','fit','z100','grid','snap','props'].includes(act)),[]);
  assert.equal(actions.find(action=>action.act==='props')?.label,'在右欄查看');
  assert.match(fixture.config.guards.world(),readonlyText);
  return model;
}

test('U3_READONLY_MENU_DERIVED: host context menu offers view and inspection only',()=>{
  for (const selection of [null,{kind:'edge',loop:0,i:0},{kind:'timber',id:7}]) {
    const fixture=menuFixture({readonly:true,selection});
    assertViewMenu(fixture);
    assertViewMenu(fixture,{kind:'guide',id:9,point:{x:5,y:10}});
  }
});

test('U3_READONLY_MENU_SOURCE_SKELETON: projected selection cannot borrow an ordinary timber editor',()=>{
  const fixture=menuFixture({selection:{kind:'skeleton',id:70,hostId:50}});
  assertViewMenu(fixture);
  fixture.config.begin(5,10,{kind:'canvas'});fixture.config.afterShow();
  assert.deepEqual(fixture.calls,[],'read-only context must not prepare editable-timber eligibility');
});

test('U3_READONLY_MENU_STALE_ACTION: a retained edit, paste or copy action cannot execute in a view-only scope',async()=>{
  for (const state of [{readonly:true},{selection:{kind:'skeleton',id:70}}]) {
    const fixture=menuFixture(state);
    for (const act of ['delete','edit','timber-paste','timber-repeat','timber-batch','timber-copy'])
      await fixture.config.execute({act},null,{target:{point:{x:5,y:10}}});
    assert.deepEqual(fixture.mutations,[]);
  }
});

function timberFixture({readonly=false,skeleton=false,delay=null}={}) {
  const context={}, frame={}, calls=[], messages=[], listeners={}, nodes=new Map();
  for (const [field,value] of Object.entries({A:'20',B:'30',Dir:'+u',Side:'+n',Role:'boundary',Pri:'1',Anchor:'at-face e0',Selector:''}))
    nodes.set('tbEdit'+field,{value,getAttribute:()=>value});
  const fe={timberSelection:new Set([7]),sel:skeleton?{kind:'skeleton',id:70}:{kind:'timber',id:7},tool:'select'};
  const oc={edit:{bid:1,readonly},focus:{t:'face',id:1},busy:false};
  const sandbox={console,structuredClone,AbortSignal,BigInt,oc,fe,connection:{phase:'ready',session:'session'},
    ReferenceWorkspace:{context:()=>context,history:{frame},getProjectState:()=>({revision:1}),assertEditable(){},escape:String},
    document:{getElementById:id=>nodes.get(id)||null,activeElement:null,addEventListener:(name,fn)=>(listeners[name]??=[]).push(fn)},
    feSid:()=>0,pageRuntimeVersion:'test',checkApiSession(){},toast:message=>messages.push(message),feMarkInvalid(){},
    fiShowTab(){},renderFaceInspector(){},innerWidth:1400,FaceContextMenu:{refreshEligibility(){}},
    apiRequest:async command=>{calls.push(command);return {ok:true,state:{materials:[],specs:[],applications:[]}};},
    fetch:async(url,options)=>{
      calls.push(url);if(delay)await delay();
      const body=JSON.parse(options.body);
      return {ok:true,status:200,json:async()=>({ok:true,schema:'timber-edit-read-result/1',revision:'1',contextKey:'a'.repeat(64),
        boundaryId:1,maxOperations:64,eligible:true,reason:null,recipeKey:'b'.repeat(64),
        timbers:body.timberIds.map(id=>({id,eligible:true,reason:null,owner:null,groups:[],groupsKnown:true,placed:true,placementOrder:'1',
          definition:{A:{mode:'direct',value:20},B:{mode:'direct',value:30},role:'boundary',priority:1,
            placement:{on:0,anchor:'at-face e0',selector:'',direction:'+u',side:'+n'}},effective:{A:20,B:30}}))})};
    }};
  sandbox.window={DraftGate:{register(){}},addEventListener:(name,fn)=>(listeners[name]??=[]).push(fn)};
  vm.runInNewContext(source('timber-edit.js'),sandbox,{filename:'timber-edit.js'});
  return {adapter:sandbox.window.TimberEdit,oc,fe,calls,messages,listeners};
}

test('U3_READONLY_TIMBER_DIRECT: derived host blocks copy, batch, create and legacy fallback before requests',async()=>{
  const fixture=timberFixture({readonly:true});
  assert.ok(Object.values(fixture.adapter.menuItems()).every(reason=>readonlyText.test(reason)));
  await fixture.adapter.prepareMenu();
  await assert.rejects(fixture.adapter.copy(),readonlyText);
  await assert.rejects(fixture.adapter.openBatch(),readonlyText);
  assert.throws(()=>fixture.adapter.openCreate('paste'),readonlyText);
  let handoffs=0;
  assert.equal(await fixture.adapter.applyLegacyFields(7,()=>handoffs++),true,'handled rejection must prevent legacy write fallback');
  assert.equal(handoffs,0);assert.deepEqual(fixture.calls,[]);
  assert.equal(fixture.adapter.renderInspector({}),false,'stale ordinary selection must not create a batch form');
});

test('U3_READONLY_TIMBER_SOURCE_SKELETON: stale ordinary selection never copies or edits the projected member',async()=>{
  const fixture=timberFixture({skeleton:true});
  assert.ok(Object.values(fixture.adapter.menuItems()).every(reason=>readonlyText.test(reason)));
  await fixture.adapter.prepareMenu();
  await assert.rejects(fixture.adapter.copy(),readonlyText);
  await assert.rejects(fixture.adapter.openBatch(),readonlyText);
  assert.throws(()=>fixture.adapter.openCreate('repeat'),readonlyText);
  assert.equal(await fixture.adapter.applyLegacyFields(7),true);
  assert.deepEqual(fixture.calls,[]);
});

test('U3_READONLY_TIMBER_SHORTCUTS: captured Ctrl/Cmd C V D never read or submit editable timber actions',async()=>{
  for (const mode of [{readonly:true},{skeleton:true}]) for (const key of ['c','v','d']) for(const modifier of ['ctrlKey','metaKey']) {
    const fixture=timberFixture(mode);let prevented=0,stopped=0;
    fixture.listeners.keydown[0]({key,[modifier]:true,altKey:false,isComposing:false,keyCode:key.charCodeAt(0),
      target:{isContentEditable:false,closest:selector=>selector==='#faceEditorViewport'?{}:null},
      preventDefault:()=>prevented++,stopImmediatePropagation:()=>stopped++});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(prevented,1);assert.equal(stopped,1);assert.deepEqual(fixture.calls,[]);
    assert.ok(fixture.messages.some(message=>readonlyText.test(message)));
  }
});

test('U3_READONLY_TIMBER_LATE_READ: switching the same editor to read-only invalidates a pending copy',async()=>{
  for (const mode of ['readonly','skeleton']) {
    let release;const pending=new Promise(resolve=>{release=resolve;});
    const fixture=timberFixture({delay:()=>pending});
    const copy=fixture.adapter.copy();
    if(mode==='readonly')fixture.oc.edit.readonly=true;
    else fixture.fe.sel={kind:'skeleton',id:70};
    release();await assert.rejects(copy,/變更|唯讀|僅供查看/);
    assert.deepEqual(fixture.calls,['/timber-edit/read']);
    assert.ok(Object.values(fixture.adapter.menuItems()).every(reason=>readonlyText.test(reason)));
  }
});

test('U3_READONLY_ORDINARY_CONTROL: editable same-face timber retains its existing menu and recipe flow',async()=>{
  const menu=menuFixture({selection:{kind:'timber',id:7}}),model=menu.config.model({kind:'canvas',point:{x:5,y:10}});
  assert.ok(menuActions(model).some(action=>action.act==='edit'));
  assert.ok(menuActions(model).some(action=>action.act==='timber-paste'));
  assert.equal(menu.config.guards.world(),'');
  const fixture=timberFixture();await fixture.adapter.copy();
  assert.equal(fixture.adapter.menuItems().paste,'');
  assert.deepEqual(plain(fixture.calls),['/timber-edit/read','engineering-read','/timber-edit/read']);
});

// Decision package item 10, H3-3: the read-only derived host is a scope limit of
// this version, not an axiom rule. R41 2597 places ordinary D7 on a derived host
// and D45 921 makes confirmed members ordinary D7, so refusals must say "not yet
// open in this version" and never claim the member cannot be edited or reused.
const scopeText = /^這一版還沒開放/;
const ruleText = /不能作為普通角材|為唯讀；|請(?:返)?回來源面(?:修改|編輯)/;
test('U3_SCOPE_TEXT_NOT_RULE: derived-host and skeleton refusals state this version\'s scope only',async()=>{
  for (const options of [{readonly:true},{skeleton:true}]) {
    const timber=timberFixture(options);
    const reasons=Object.values(timber.adapter.menuItems());
    assert.ok(reasons.length>0);
    for (const reason of reasons) { assert.match(reason,scopeText); assert.doesNotMatch(reason,ruleText); }
    const error=await timber.adapter.copy().then(()=>null,value=>value);
    assert.match(String(error?.message),scopeText); assert.doesNotMatch(String(error?.message),ruleText);
    const menu=menuFixture(options.readonly?{readonly:true}:{selection:{kind:'skeleton',id:70,hostId:50}});
    const reason=menu.config.guards.world();
    assert.match(reason,scopeText); assert.doesNotMatch(reason,ruleText);
  }
  const reference=source('reference-workspace.js').match(/if \(oc\.edit\?\.readonly\) throw new Error\("([^"]+)"\)/);
  assert.ok(reference,'reference guard must remain');
  assert.match(reference[1],scopeText); assert.doesNotMatch(reference[1],ruleText);
  const app=source('app.js');
  const guards=[...app.matchAll(/if \((?:oc\.edit\?\.readonly|feReadonly\(\))\) \{ (?:e\.preventDefault\(\); )?toast\("([^"]+)"\)/g,),
    ...app.matchAll(/if \(!\["select","pan"\]\.includes\(t\)\) \{ toast\("([^"]+)"\)/g)].map(match=>match[1]);
  assert.equal(guards.length,5,'emitLine, command line, feSetTool, feUnderlayEditable and mutate keep their guard');
  for (const text of guards) { assert.match(text,scopeText); assert.doesNotMatch(text,ruleText); }
});

// Same item, follow-up: the derived page's status tag hangs over the whole page,
// so its tooltip must not tell users to fix members on the source face (the source
// face's skeleton overlay is view-only too). The outline part keeps its D4 basis
// (公理層.md 127: frame and range are derived, never edited directly); the member
// part is this version's scope (D45 921, R41 2597), worded like the other scope texts.
// The heading function is parsed out of app.js and executed, so a reworded clause or a
// later statement that overwrites tag.title is judged by the title the page really gets.
function appFunction(name) {
  const text=source('app.js'), acorn={};
  vm.runInNewContext(process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'],{exports:acorn,module:{exports:acorn}});
  const found=acorn.parse(text,{ecmaVersion:'latest',sourceType:'script'}).body
    .filter(node=>node.type==='FunctionDeclaration'&&node.id?.name===name);
  assert.equal(found.length,1,'app.js declares '+name+' exactly once at top level');
  return text.slice(found[0].start,found[0].end);
}
// Minimal element: attribute writes land on the same fields the properties use, so a
// tag.setAttribute("title",…) overwrite is judged by content, not by a missing method.
function headingNode() {
  const props={class:'className'};
  return {hidden:true,className:'',textContent:'',title:'',
    setAttribute(name,value){ if (name==='hidden') this.hidden=true; else this[props[name]??name]=String(value); },
    getAttribute(name){ return name==='hidden'?(this.hidden?'':null):(this[props[name]??name]??null); },
    removeAttribute(name){ if (name==='hidden') this.hidden=false; else this[props[name]??name]=''; }};
}
function derivedHeading() {
  const nodes=new Map(['workspaceTitle','workspaceEyebrow','workspacePlaceTag'].map(id=>[id,headingNode()]));
  const sandbox={$:id=>nodes.get(id)??null,feReadonly:()=>true,
    oc:{edit:{bid:12,readonly:true,derivedHost:51},spaces:[]},
    feSurf:()=>{throw new Error('derived heading must not read ordinary placement');},
    FaceProjection:{get(){throw new Error('derived heading must not read projections');}}};
  vm.runInNewContext(appFunction('updateFaceWorkspaceHeading')+'\nupdateFaceWorkspaceHeading(12);',sandbox,{filename:'app.js:updateFaceWorkspaceHeading'});
  return nodes.get('workspacePlaceTag');
}
// Wider than ruleText: any wording that sends the user to the source face to change
// something, or states read-only as a rule ("為唯讀"). Kept as a second net: the exact
// title below is the real lock, so a rule clause inserted anywhere fails even when it
// avoids these words.
const tagRuleText=new RegExp(ruleText.source+'|為唯讀|(?:返|回|至|到|去)(?:到)?來源面|來源面(?:上)?(?:修改|編輯|改)');
const derivedOutlineClause='輪廓由來源推得，不可直接編輯；';
const derivedScopeSentence='這一版還沒開放在派生承載面上編輯角材或參考資料；此頁僅供查看。';
test('U3_DERIVED_TAG_SCOPE_NOT_RULE: derived page tag tooltip states scope, not a source-face rule',()=>{
  const tag=derivedHeading();
  assert.equal(tag.hidden,false);
  assert.equal(tag.textContent,'唯讀 · 原生輪廓與尺寸');
  assert.doesNotMatch(tag.title,tagRuleText);
  assert.equal(tag.title,derivedOutlineClause+derivedScopeSentence,
    'tooltip is exactly the D4 outline clause plus the shared scope sentence, nothing in between or after');
  assert.ok(source('app.js').split(derivedScopeSentence).length>2,
    'the scope sentence is the same text app.js uses for its other derived-host refusals');
});
