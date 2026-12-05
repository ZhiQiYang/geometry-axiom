/* 18-3: shipped form handlers with a small DOM/transport double. Chromium is separate. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),test=require('node:test');
const ROOT=path.resolve(__dirname,'../..'),copy=v=>JSON.parse(JSON.stringify(v));
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function settle(){for(let i=0;i<4;i++)await tick();}
function environment(){
  let context={id:'context'},html='',region;
  const project={id:'project',contextToken:'context-token',revision:0},history={frame:{ids:new Map([[4,{}]])},undo:[],redo:[]};
  const state={finishSurfaces:[],panelFills:[],derivedPlacements:[]},sources={materials:[],parameters:[],specs:[]},calls=[],sessions=[];
  const placements=[{id:12,boundary:4,origin:[0,0,3000],u:[1,0,0],v:[0,1,0],normal:[0,0,1]}];
  const ids={finishSurface:1,panelFill:2,placement:13};
  const noop=()=>{},control=()=>({dataset:{},disabled:false,focus:noop,addEventListener:noop,closest:()=>null});
  const pane={id:'test-pane',querySelector:()=>region||null,set innerHTML(value){html=value;region={handlers:{},contains:()=>false,addEventListener(type,fn){this.handlers[type]=fn;},querySelector:()=>control(),querySelectorAll:()=>[]};}};
  const c={console,AbortSignal,Set,Map,Number,JSON,Error,Promise,BigInt,innerWidth:1400};c.window=c;c.globalThis=c;
  const events=new Map();c.addEventListener=(name,fn)=>events.set(name,fn);
  c.document={activeElement:null,querySelector:selector=>selector==='#faceInspectorContent [data-fi-pane="prop"]'?pane:null,getElementById:()=>null};
  c.connection={session:'session',phase:'ready'};c.oc={focus:{t:'face',id:4},stack:[],navigationSequence:0};
  c.ReferenceWorkspace={context:()=>context,getProjectState:()=>project,history,assertEditable:noop,assertAssemblyIdle:noop,present:noop,sync:noop};
  c.renderFaceInspector=noop;c.fiShowTab=noop;c.openPanel=noop;c.toast=noop;
  c.enterFocus=async(t,id,options={})=>{c.PanelFillWorkspace.close();if(c.oc.focus)c.oc.stack.push(c.oc.focus);++c.oc.navigationSequence;c.oc.focus={t,id,...options};};
  c.reply=()=>({ok:true,revision:0,complete:false,uiContract:{schema:'panel-fill-workspace/1',supportedActions:['read','edit-definitions','read-layout','read-support'],
    scope:{finishSurfaceIds:state.finishSurfaces.map(r=>r.id),fillIds:state.panelFills.map(r=>r.definition.id)},revision:'0',completeForScope:true,errors:[],state:copy(state)}});
  c.apiRequest=async command=>{calls.push(command);if(command==='panel-fill-read')return c.reply();
    if(command==='engineering-read')return {ok:true,state:copy(sources)};
    if(command==='objects')return {ok:true,columns:[],beams:[]};
    if(command==='surfaces')return {ok:true,surfaces:copy(placements)};
    if(command==='newid')return {ok:true,...ids};return {ok:true,history_changed:true};};
  c.checkApiSession=noop;c.renderObjects=async({current})=>current();
  c.EngineeringWorkspace={isOpen:false,async open(options={}){this.options=options;this.isOpen=true;},async close(){this.isOpen=false;await this.options?.onReturn?.();}};
  c.ParameterUI={async create(options){this.options=options;if(c.oc.focus){c.oc.stack=[];c.oc.focus=null;++c.oc.navigationSequence;}return true;},pending:false};
  vm.createContext(c);
  vm.runInContext(fs.readFileSync(path.join(ROOT,'geometry-web/panel-fill-adapter.js'),'utf8'),c,{filename:'panel-fill-adapter.js'});
  const Session=c.PanelFillAdapter.Session;c.PanelFillAdapter.Session=class extends Session{constructor(...args){super(...args);sessions.push(this);}};
  vm.runInContext(fs.readFileSync(path.join(ROOT,'geometry-web/panel-fill-workspace.js'),'utf8'),c,{filename:'panel-fill-workspace.js'});
  const W=c.PanelFillWorkspace;
  return {c,W,state,sources,placements,ids,project,history,calls,sessions,events,get current(){return sessions.at(-1);},get html(){return html;},
    replaceContext(){context={id:'replacement'};project.contextToken='replacement-token';},
    async open(){assert.equal(await W.open(4),true,'18_3_SETUP_OPEN: compatible source fixture must open');},
    async action(action){region.handlers.click({target:{closest:()=>({dataset:{pfAction:action},disabled:false})},preventDefault:noop});await settle();},
    edit(){const s=sessions.at(-1);Object.assign(s.draft,{name:'保留完整草稿',origin:['-11','22','3100'],U:'+X',V:'+Y',N:'+Z',side:'-1',fill:true,panel:'["existing-panel",2]',lengthAlong:'u',fillOrigin:['-7','8'],gap:{kind:'literal',value:'3'},pattern:'straight',threshold:'90:1',host:true,h:{kind:'literal',value:'30'},obstacles:['b2']});s.changed();return copy(s.draft);}};
}
function officialFinish(){return {id:7,name:'既有完成面',boundaryId:4,frame:{origin:['10','20','2490'],U:'+Y',V:'-X',N:'+Z'},structureSide:-1,obstacles:[],derived:{n:'-Z',region:{outline:[['0','0'],['100','0'],['100','100'],['0','100']],holes:[]},obstacles:[]}};}
function frame(d){return {origin:copy(d.origin),U:d.U,V:d.V,N:d.N,side:d.side};}
function engineeringEnvironment(){
  const nodes=new Map(),noop=()=>{},project={id:'engineering',contextToken:'context'},errors=[];let listener;
  function element(){return {dataset:{},open:false,isConnected:true,textContent:'',innerHTML:'',addEventListener:noop,setAttribute:noop,removeAttribute:noop,
    focus:noop,querySelector(selector){if(!selector.startsWith('#')&&selector!=='.ew-nav')return null;if(!nodes.has(selector))nodes.set(selector,element());return nodes.get(selector);},
    querySelectorAll:()=>[],showModal(){this.open=true;},close(){this.open=false;}};}
  const c={console,Map,Set,Promise,JSON,Number,Error};c.window=c;c.globalThis=c;
  c.document={activeElement:element(),body:{append:noop},createElement:element};
  c.GeometryApplication={woodworking:{engineeringRoles:[['boundary','邊材'],['primary','主支'],['secondary','副支']]}};
  c.WorkspaceShell={attach:noop,detach:noop,refresh:noop};c.placeStudioLesson=noop;c.toast=e=>errors.push(e);
  c.DraftGate={ask:()=>true};vm.createContext(c);
  vm.runInContext(fs.readFileSync(path.join(ROOT,'geometry-web/engineering-workspace.js'),'utf8'),c,{filename:'engineering-workspace.js'});
  c.EngineeringWorkspace.configure({getProjectState:()=>project,subscribe:fn=>(listener=fn,noop),
    read:async()=>({capability:'engineering-spec/1',materials:[],methods:[],placements:[],applications:[]})});
  return {W:c.EngineeringWorkspace,project,errors,nodes,notify:()=>listener()};
}
module.exports={assert,fs,path,vm,test,ROOT,copy,tick,settle,environment,officialFinish,frame,engineeringEnvironment};
