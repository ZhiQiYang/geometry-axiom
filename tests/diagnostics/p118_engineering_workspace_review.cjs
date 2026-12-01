/* #118 review 7253016369, items left for a contract decision (not a registered
 * suite): node --test tests/diagnostics/p118_engineering_workspace_review.cjs
 * Runs the shipped geometry-web/engineering-workspace.js in Node VM with a
 * minimal host. The draft writer below follows ReferenceWorkspace.
 * setEngineeringDraft (context check, then the shipped project-store validator,
 * then an immediate write), so the 256 KB per-record rejection is the real one.
 * Expected on main c788e9cb: items 2 and 7 red at their named assertions; the
 * item 4 pin is green (D10a: an unspecified start takes the face's lo). */
'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(process.env.GEOMETRY_P118_WORKSPACE_SOURCE||path.join(__dirname,'../../geometry-web/engineering-workspace.js'),'utf8');
const boundary='return {configure,open,close,refresh:()=>load(false),get isOpen()';
assert.equal(source.split(boundary).length,2,'one actual EngineeringWorkspace export boundary');
const executable=source.replace(boundary,'return {__p118:{state,open,close,handleInput,newMaterial,selectTarget,renderTarget,buildOperations},configure,open,close,refresh:()=>load(false),get isOpen()');
const ProjectStore=require('../../geometry-web/project-store.js');
const plain=value=>JSON.parse(JSON.stringify(value));

function element(tag){
  const cache=new Map(),attributes={};
  return {tagName:String(tag).toUpperCase(),dataset:{},hidden:false,disabled:false,inert:false,checked:false,textContent:'',innerHTML:'',open:false,isConnected:true,
    setAttribute(k,v){attributes[k]=String(v);},getAttribute(k){return attributes[k]??null;},removeAttribute(k){delete attributes[k];},hasAttribute(k){return Object.hasOwn(attributes,k);},
    addEventListener(){},querySelectorAll(){return [];},insertAdjacentHTML(){},scrollIntoView(){},focus(){},append(){},closest(){return null;},
    showModal(){this.open=true;},close(){this.open=false;},
    querySelector(selector){if(!/^#[\w-]+$/.test(selector)&&selector!=='.ew-nav'&&selector!=='h2')return null;if(!cache.has(selector))cache.set(selector,element('div'));return cache.get(selector);}};
}
function harness(){
  const project={id:'A',token:'11',drafts:[]},created=[];
  const adapter={getProjectState:()=>({id:project.id,contextToken:project.token}),
    getEngineeringDrafts:()=>plain(project.drafts),
    setEngineeringDraft(record,token){
      if(token!==project.token)throw new Error('專案已切換，未將先前的工程草稿寫入目前專案。');
      record=plain(record);ProjectStore.validateEngineeringDraft(record);
      const index=project.drafts.findIndex(item=>item.id===record.id);if(index<0)project.drafts.push(record);else project.drafts[index]=record;
    },
    removeEngineeringDraft(id){project.drafts=project.drafts.filter(item=>item.id!==id);},
    async read(){return {capability:'engineering-spec/1',revision:1,placements:[{id:1,loops:[[[0,0],[1200,0],[1200,900],[0,900]]]}],
      materials:[],methods:[{id:'method',version:1,name:'做法',panel:null,roles:{}}],applications:[],grids:[],guides:[],timbers:[],sources:[],specs:[]};},
    async allocateGridIds(count){return Array.from({length:count},(_,i)=>100+i);},
    async preview(){throw new Error('not used');},saveProject(){},subscribe(){return ()=>{};}};
  const env={window:{confirm:()=>true},document:{createElement:tag=>{const e=element(tag);created.push(e);return e;},body:{append(){}},activeElement:null},
    GeometryApplication:require('../../geometry-app/application.js'),WorkspaceShell:{attach(){},detach(){},refresh(){}},
    placeStudioLesson(){},appendSectionProfileImpact(){},CSS:{escape:String},crypto:globalThis.crypto,TextEncoder,console,setTimeout};
  vm.runInNewContext(executable,env,{filename:'engineering-workspace.production.js'});
  const workspace=env.window.EngineeringWorkspace,seam=workspace.__p118;workspace.configure(adapter);
  const $=id=>created.find(e=>e.tagName==='DIALOG').querySelector('#'+id);
  const input=(fieldPath,value)=>seam.handleInput({target:{dataset:{ewField:fieldPath},tagName:'INPUT',type:'text',value,hasAttribute:()=>false}});
  return {seam,project,$,input};
}
// A syntactically valid package of about 300 KB: under the 1 MiB import limit,
// over the 256 KB limit of one portable draft record.
const pasted=JSON.stringify({schema:'engineering-package/1',materials:[],methods:[],padding:'x'.repeat(300*1024)});

test('P118 item 7: an oversized pasted package is reported instead of escaping the input handler',async()=>{
  const h=harness();await h.seam.open({section:'materials'});
  let escaped=null;
  try{h.input('importText',pasted);}catch(error){escaped=error.message;}
  assert.equal(h.seam.state.importText.length,pasted.length,'the pasted text is in workspace state');
  assert.equal(escaped,null,'P118_OVERSIZED_PASTE_DOES_NOT_ESCAPE_INPUT_HANDLER');
  assert.equal(h.$('ewStatus').dataset.kind,'error','P118_OVERSIZED_PASTE_REPORTED');
});

test('P118 item 2: a rejected portable draft batch leaves every engineering draft record unchanged',async()=>{
  const h=harness();await h.seam.open({section:'materials'});
  h.seam.newMaterial('panel');h.input('material.name','既有面材草稿');
  try{h.input('importText',pasted);}catch{}
  const before=JSON.stringify(h.project.drafts.map(({updated_at,...record})=>record));
  let rejected=null;
  try{h.input('material.name','被整批拒絕的修改');}catch(error){rejected=error.message;}
  assert.match(String(rejected??h.$('ewStatus').textContent),/256 KB/,'the batch is rejected by the shipped per-record limit');
  assert.equal(JSON.stringify(h.project.drafts.map(({updated_at,...record})=>record)),before,'P118_ENGINEERING_DRAFT_BATCH_REJECTION_IS_ZERO_WRITE');
});

test('P118 item 4 pin: a new main grid start is the visible face lower bound, as D10a defines for an unstated start',async()=>{
  const h=harness();await h.seam.open({placementId:1});
  const target=h.seam.state.application.targets[1];
  assert.deepEqual(plain(target.anchors),{u:{mode:'lower',value:''},v:{mode:'lower',value:''}});
  const html=h.seam.renderTarget({id:1},target);
  assert.match(html,/<option value="lower" selected>使用本次面下界<\/option>/,'the start choice is visible and editable, not hidden');
  h.seam.state.application.method={id:'method',version:1};
  const operations=plain(await h.seam.buildOperations({action:'apply',draft:plain(h.seam.state.application)},plain(h.seam.state.snapshot)));
  assert.deepEqual(operations[0].value.anchorOptions,{u:{kind:'edge',side:'min'},v:{kind:'edge',side:'min'}});
});
