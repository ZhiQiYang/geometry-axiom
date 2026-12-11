'use strict';
// Run the complete shipped manager closure. DOM and transport are finite ports;
// duplicate decisions, locking, command construction and feedback stay in product.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../geometry-web/reference-ui.js'),'utf8');
const start=source.indexOf('async function openDatumManager() {'),end=source.indexOf("document.getElementById('btnDatums')",start);
assert.ok(start>=0&&end>start,'one shipped datum manager closure');
function deferred(){let resolve;const promise=new Promise(r=>resolve=r);return {promise,resolve};}
function harness(guides=[]){
  const nodes=new Map(),calls=[],writes=[];let context={},token='project-a',refs={ok:true,specs:[],datums:[{id:0,axis:'X',position:10,expression:'spec:x',guides:[]},{id:1,axis:'X',position:10,expression:'spec:y',guides:[]}],guides:structuredClone(guides)};
  let pause=null,referenceFailure=false,idFailure=false;
  function element(tag){
    const n={tagName:tag.toUpperCase(),children:[],dataset:{},disabled:false,open:false,isConnected:false,_value:'',textContent:'',
      setAttribute(){},addEventListener(){},append(...children){this.children.push(...children);for(const c of children)c.isConnected=this.isConnected;},
      replaceChildren(...children){this.children=[];this.append(...children);if(this.tagName==='SELECT')this._value=String(children[0]?.value??'');},
      querySelector(selector){return nodes.get(selector.slice(1))||null;},querySelectorAll(selector){return selector==='button'?[...nodes.values()].filter(v=>v.tagName==='BUTTON'):[];},
      showModal(){this.open=true;},close(){this.open=false;},remove(){this.isConnected=false;nodes.delete(this.id);}};
    Object.defineProperty(n,'value',{get:()=>String(n._value),set:v=>{n._value=String(v);}});
    Object.defineProperty(n,'innerHTML',{set:html=>{for(const match of html.matchAll(/<([a-z]+)\b[^>]*\bid="([^"]+)"/g)){const child=element(match[1]);child.id=match[2];nodes.set(child.id,child);n.children.push(child);}}});
    return n;
  }
  const body=element('body');body.isConnected=true;body.append=function(...children){for(const n of children){n.isConnected=true;nodes.set(n.id,n);}this.children.push(...children);};
  const document={body,createElement:element,getElementById:id=>nodes.get(id)||null};
  const sandbox={document,window:{},ReferenceWorkspace:{escape:x=>x,context:()=>context,getProjectState:()=>({contextToken:token})},oc:{edit:false},
    surfNormalLabel:()=>'+Z',appendParameterSourceLinks(){},refreshActive:async()=>{},feAfterChange:async()=>{},
    apiRequest:async command=>{calls.push(command);if(pause&&command===pause.command){const saved=pause;pause=null;saved.reached.resolve();await saved.gate.promise;}
      if(command==='references'){if(referenceFailure==='throw')throw Error('read failed');return referenceFailure?{ok:false,error:'read failed'}:structuredClone(refs);}
      if(command==='surfaces')return {ok:true,surfaces:[{id:1},{id:2}]};
      if(command==='newid')return idFailure?{ok:false,error:'id unavailable'}:{ok:true,datum:2,guide:100+refs.guides.length};
      throw Error('unexpected read: '+command);},
    api:async command=>{writes.push(command);const m=command.match(/^line guide (\d+) (\d+) datum (\d+)$/);assert.ok(m,'only the requested native guide command');
      refs.guides.push({id:+m[1],surface:+m[2],datum:+m[3],source:'datum',segments:[]});return {ok:true};}};
  vm.runInNewContext(source.slice(start,end)+'\nthis.openManager=openDatumManager;',sandbox,{filename:'reference-ui.production.js'});
  return {nodes,calls,writes,open:()=>sandbox.openManager(),select:(surface,datum)=>{nodes.get('datum-surface').value=surface;nodes.get('datum-select').value=datum;},
    submit:()=>nodes.get('datum-attach-form').onsubmit({preventDefault(){}}),
    snapshot:()=>JSON.stringify(refs.guides),feedback:()=>nodes.get('datum-feedback').textContent,
    add:g=>refs.guides.push(structuredClone(g)),failReferences:(mode=true)=>{referenceFailure=mode;},failIds:()=>{idFailure=true;},
    replaceProject:()=>{context={};token='project-b';},hold:command=>{const gate=deferred(),reached=deferred();pause={command,gate,reached};return {...gate,reached:reached.promise};}};
}
const datum=(id,surface=1,value=0)=>({id,surface,datum:value,source:'datum',segments:[]});
const settle=()=>new Promise(resolve=>setImmediate(resolve));
// B188_D12_EXISTING_ZERO_WRITE is withdrawn: 公理層 D6/D6c/I7a do not forbid one
// face referencing one datum twice and the core accepts it, so a zero-write
// block cannot be derived. A repeat is sent to the core and only hinted.
test('B188_D12_EXISTING_HINT: repeating the same face and datum is sent to the core with a hint',async()=>{
  const h=harness([datum(7)]);await h.open();h.select(1,0);h.calls.length=0;await h.submit();await settle();
  assert.deepEqual(h.writes,['line guide 101 1 datum 0'],'B188_D12_EXISTING_HINT');
  assert.equal(h.calls.includes('references'),true,'B188_D12_EXISTING_HINT');assert.equal(h.calls.includes('newid'),true,'B188_D12_EXISTING_HINT');
  assert.equal(JSON.parse(h.snapshot()).filter(g=>g.surface===1&&g.datum===0).length,2,'B188_D12_EXISTING_HINT');
  assert.match(h.feedback(),/^已儲存。/,'B188_D12_EXISTING_HINT');assert.match(h.feedback(),/原已引用基準 0（參考線 7），已另加參考線 101/,'B188_D12_EXISTING_HINT');
});
test('B188_D12_DOUBLE_SUBMIT: concurrent clicks create one guide; a later click adds another with a hint',async()=>{
  const h=harness();await h.open();h.select(1,0);const gate=h.hold('newid'),first=h.submit();await gate.reached;const second=h.submit();gate.resolve();await Promise.all([first,second]);await settle();
  assert.equal(h.writes.length,1,'B188_D12_DOUBLE_SUBMIT');assert.equal(JSON.parse(h.snapshot()).length,1,'B188_D12_DOUBLE_SUBMIT');
  assert.doesNotMatch(h.feedback(),/原已引用/,'B188_D12_DOUBLE_SUBMIT');
  await h.submit();await settle();
  assert.equal(h.writes.length,2,'B188_D12_DOUBLE_SUBMIT');assert.equal(JSON.parse(h.snapshot()).length,2,'B188_D12_DOUBLE_SUBMIT');
  assert.match(h.feedback(),/原已引用基準 0（參考線 100）/,'B188_D12_DOUBLE_SUBMIT');
});
test('B188_D12_LIVE_READ: a guide added after opening is named in the hint of the write',async()=>{
  const h=harness();await h.open();h.select(1,0);h.add(datum(9));h.calls.length=0;await h.submit();await settle();
  assert.equal(h.calls.indexOf('references')>=0&&h.calls.indexOf('references')<h.calls.indexOf('newid'),true,'B188_D12_LIVE_READ');
  assert.equal(h.writes.length,1,'B188_D12_LIVE_READ');assert.match(h.feedback(),/原已引用基準 0（參考線 9）/,'B188_D12_LIVE_READ');
});
test('B188_D12_TYPED_PAIR: another face, another datum and a local line remain independent',async()=>{
  const h=harness([datum(7),{id:8,surface:2,source:'local',axis:'v',off:10,segments:[]}]);await h.open();
  h.select(2,0);await h.submit();await settle();h.select(1,1);await h.submit();await settle();
  assert.equal(h.writes.length,2,'B188_D12_TYPED_PAIR');assert.match(h.writes[0],/ 2 datum 0$/,'B188_D12_TYPED_PAIR');assert.match(h.writes[1],/ 1 datum 1$/,'B188_D12_TYPED_PAIR');
  assert.doesNotMatch(h.feedback(),/原已引用/,'B188_D12_TYPED_PAIR');
});
// The former zero-write on a failed references read existed only for the
// withdrawn de-duplication. The read now only computes the hint, so a failed
// read (ok:false or thrown) still writes once, without a hint.
test('B188_D12_READ_FAILURE: a failed hint read still writes once and shows no hint',async()=>{
  for(const mode of [true,'throw']){
    const h=harness([datum(7)]);await h.open();h.select(1,0);h.failReferences(mode);await h.submit();await settle();
    assert.deepEqual(h.writes,['line guide 101 1 datum 0'],'B188_D12_READ_FAILURE '+mode);
    assert.equal(h.calls.includes('newid'),true,'B188_D12_READ_FAILURE '+mode);
    assert.doesNotMatch(h.feedback(),/原已引用/,'B188_D12_READ_FAILURE '+mode);
  }
});
test('B188_D12_FROZEN_SELECTION: changing selectors during a read cannot retarget the original click',async()=>{
  const h=harness();await h.open();h.select(1,0);const gate=h.hold('newid'),task=h.submit();await gate.reached;h.select(2,1);gate.resolve();await task;await settle();
  assert.equal(h.writes.length,1,'B188_D12_FROZEN_SELECTION');assert.match(h.writes[0],/ 1 datum 0$/,'B188_D12_FROZEN_SELECTION');
});
test('B188_D12_PROJECT_OWNER: a delayed attachment cannot write into a replacement project',async()=>{
  const h=harness();await h.open();h.select(1,0);const gate=h.hold('newid'),task=h.submit();await gate.reached;h.replaceProject();gate.resolve();await task;await settle();
  assert.equal(h.writes.length,0,'B188_D12_PROJECT_OWNER');
});
test('B188_D12_ID_FAILURE: unavailable native allocation leaves the guide set unchanged',async()=>{
  const h=harness();await h.open();h.select(1,0);const before=h.snapshot();h.failIds();await h.submit();await settle();
  assert.equal(h.writes.length,0,'B188_D12_ID_FAILURE');assert.equal(h.snapshot(),before,'B188_D12_ID_FAILURE');
});
