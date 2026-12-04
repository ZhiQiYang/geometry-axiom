'use strict';
// Execute the shipping capture handler -> feDeleteTimber -> emitLine -> api.
// DOM and transport are controlled boundaries; this is not Chromium or native evidence.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../geometry-web/app.js'), 'utf8');
function region(start, end) {
  const at = source.indexOf(start), until = source.indexOf(end, at + start.length);
  assert.ok(at >= 0 && until > at, 'B188_SHIPPING_REGION ' + start);
  return source.slice(at, until);
}
const readOnly = region('function feReadonly()', '\nfunction faceDerivedEdgeKey(');
const handler = region('/* Capture only selection shortcuts;', '\ndocument.addEventListener("click", event => {');
const deletion = region('async function feDeleteTimber(id)', '\n/* GEO-194:');
const line = region('async function emitLine(text, options = {})', '\n/* 在選定平面上建新');
const api = region('async function api(cmd)', '\nfunction setStatus(');
const turn = () => new Promise(resolve => setImmediate(resolve));
function fixture({reply = {ok:true}, group = false, groupError = false} = {}) {
  const calls = [], handlers = [];
  const oc = {on:true, focus:{t:'face',id:1}, busy:false, selection:[], tool:'select'};
  const fe = {tool:'select', op:null, ulCalib:null, sel:{kind:'timber',id:7}, timberSelection:new Set([7])};
  const dialogs = new Map();
  const scope = {oc,fe,ocCardClick:null,canvasMarquee:null,rectStart:null,selected:null,
    window:{addEventListener:(type,fn,capture)=>{assert.equal(type,'keydown');assert.equal(capture,true);handlers.push(fn);}},
    document:{querySelector:selector=>selector==='dialog[open]'&&dialogs.get('native')||null},
    $:id=>({hidden:!dialogs.get(id)}),
    toast:message=>calls.push(['toast',message]),setStatus:message=>calls.push(['status',message]),
    presentationCurrent:()=>()=>true,previewClear:()=>calls.push(['preview-clear']),
    renderObjects:async()=>calls.push(['objects']),render:async()=>calls.push(['render']),refreshSurfaces:async()=>calls.push(['surfaces']),
    apiRequest:async command=>{calls.push(['request',command]);return typeof reply==='function'?reply(command):reply;},
    confirmReferenceImpact:async candidate=>{calls.push(['confirmation',candidate]);return scope.confirmationResult;},
    confirmationResult:{ok:false,error:'cancelled'},
    feLoadGuides:async()=>calls.push(['load-guides']),feSyncOverlays:()=>calls.push(['overlays']),
    renderFaceLayers:()=>calls.push(['layers']),drawFaceEditor:()=>calls.push(['face']),renderFaceInspector:()=>calls.push(['inspector']),
    cancelCanvasMarquee:()=>calls.push(['cancel-marquee']),cancelSelectionPointer:()=>calls.push(['cancel-pointer']),
    feSetTimberSelection:ids=>calls.push(['set-selection',ids]),ocSetSelection:ids=>calls.push(['object-selection',ids])};
  const pair = {groupFor:id=>group?{id}:null,openGroup:async(id,action)=>{calls.push(['pair',id,action]);if(groupError)throw Error('pair rejected');return group;}};
  scope.BoundaryPairWorkspace=pair;scope.window.BoundaryPairWorkspace=pair;
  vm.runInNewContext(readOnly+'\n'+api+'\n'+line+'\n'+deletion+'\n'+handler,scope,{filename:'app.js:shipping-selection-delete'});
  assert.equal(handlers.length,1,'B188_ONE_CAPTURE_HANDLER');
  async function key(name='Delete', target={isContentEditable:false,closest:()=>null}) {
    const e={key:name,target,ctrlKey:false,metaKey:false,altKey:false,prevented:0,stopped:0,
      preventDefault(){this.prevented++;},stopImmediatePropagation(){this.stopped++;}};
    handlers[0](e);await turn();return e;
  }
  return {scope,oc,fe,calls,dialogs,key};
}
const requests=f=>f.calls.filter(c=>c[0]==='request');
for(const key of ['Delete','Backspace'])test(`B188_D04_${key.toUpperCase()}_SINGLE: ordinary selection uses the shared native command`,async()=>{
  const f=fixture(),e=await f.key(key);
  assert.deepEqual(requests(f),[['request','line delete timber 7']],`B188_D04_${key.toUpperCase()}_SINGLE`);
  assert.equal(e.prevented,1,'B188_D04_KEY_CONSUMED');assert.equal(e.stopped,1,'B188_D04_NO_SECOND_HANDLER');
  assert.equal(f.fe.sel,null,'B188_D04_CLEAR_SUCCESSFUL_SELECTION');assert.equal(f.fe.timberSelection.size,0,'B188_D04_CLEAR_SUCCESSFUL_SET');
  assert.equal(f.calls.filter(c=>c[0]==='load-guides').length,1,'B188_D04_REFRESH_ONCE');
});
test('B188_D04_NO_PAIR_MODULE: ordinary delete does not depend on the pair extension',async()=>{
  const f=fixture();delete f.scope.window.BoundaryPairWorkspace;await f.key();
  assert.deepEqual(requests(f),[['request','line delete timber 7']],'B188_D04_NO_PAIR_MODULE');
});
test('B188_D04_PREVIEW_CANCEL: cancellation keeps the same selection and sends no direct confirm',async()=>{
  const preview={id:81,impact:[{id:9}]},f=fixture({reply:{ok:false,preview}});await f.key();
  assert.equal(f.calls.filter(c=>c[0]==='confirmation').length,1,'B188_D04_PREVIEW_SAME_GATE');
  assert.equal(f.calls.find(c=>c[0]==='confirmation')[1],preview,'B188_D04_SAME_CANDIDATE');
  assert.deepEqual(requests(f),[['request','line delete timber 7']],'B188_D04_NO_DIRECT_CONFIRM');
  assert.equal(f.fe.sel.id,7,'B188_D04_CANCEL_SELECTION');assert.equal(f.fe.timberSelection.has(7),true,'B188_D04_CANCEL_SET');
  assert.equal(f.calls.some(c=>c[0]==='load-guides'),false,'B188_D04_CANCEL_NO_SUCCESS_REFRESH');
});
test('B188_D04_CORE_REJECTION: rejected transaction retains selection and diagnostic',async()=>{
  const f=fixture({reply:{ok:false,error:'I8: dependent timber invalid'}});await f.key();
  assert.deepEqual(requests(f),[['request','line delete timber 7']],'B188_D04_CORE_REJECTION_REACHED');
  assert.equal(f.fe.sel.id,7,'B188_D04_REJECT_SELECTION');assert.equal(f.fe.timberSelection.has(7),true,'B188_D04_REJECT_SET');
  assert.equal(f.calls.some(c=>c[0]==='toast'&&c[1]==='I8: dependent timber invalid'),true,'B188_D04_REJECT_DIAGNOSTIC');
});
test('B188_D04_BUSY: shared deletion preserves the current owner',async()=>{
  const f=fixture();f.oc.busy=true;await f.key();
  assert.deepEqual(requests(f),[],'B188_D04_BUSY_ZERO_COMMAND');assert.equal(f.fe.sel.id,7,'B188_D04_BUSY_SELECTION');
});
test('B188_D04_PAIR: a grouped timber still opens the complete group transaction',async()=>{
  const f=fixture({group:true});await f.key();
  assert.deepEqual(f.calls.filter(c=>c[0]==='pair'),[['pair',7,'delete']],'B188_D04_PAIR_SHARED_PATH');
  assert.deepEqual(requests(f),[],'B188_D04_PAIR_NO_SINGLE_DELETE');assert.equal(f.fe.sel.id,7,'B188_D04_PAIR_KEEPS_SELECTION');
});
test('B188_D04_PAIR_REJECTION: group failures cannot fall through to single deletion',async()=>{
  const f=fixture({group:true,groupError:true});await f.key();
  assert.deepEqual(requests(f),[],'B188_D04_PAIR_FAILURE_ZERO_COMMAND');assert.equal(f.fe.sel.id,7,'B188_D04_PAIR_FAILURE_SELECTION');
  assert.equal(f.calls.some(c=>c[0]==='toast'&&c[1]==='pair rejected'),true,'B188_D04_PAIR_FAILURE_DIAGNOSTIC');
});
test('B188_D04_MULTI: multiple selections remain an explicit refusal',async()=>{
  const f=fixture();f.fe.timberSelection.add(8);const e=await f.key();
  assert.deepEqual(requests(f),[],'B188_D04_MULTI_ZERO_COMMAND');assert.equal(e.prevented,1,'B188_D04_MULTI_HANDLED');
  assert.equal(f.calls.some(c=>c[0]==='toast'&&c[1].includes('不提供批次刪除')),true,'B188_D04_MULTI_REASON');
});
test('B188_D04_EDITORS: text fields and editable descendants own Delete and Backspace',async()=>{
  for(const target of [{isContentEditable:true,closest:()=>null},{isContentEditable:false,closest:()=>({})}])for(const key of ['Delete','Backspace']){
    const f=fixture(),e=await f.key(key,target);assert.deepEqual(requests(f),[],'B188_D04_EDITOR_ZERO_COMMAND');assert.equal(e.prevented,0,'B188_D04_EDITOR_NATIVE_KEY');
  }
});
test('B188_D04_MODAL: native and legacy dialogs retain their own keyboard input',async()=>{
  for(const name of ['native','box6Dialog','memberDialog','shapeDialog','rcDialog']){
    const f=fixture();f.dialogs.set(name,true);const e=await f.key();
    assert.deepEqual(requests(f),[],'B188_D04_MODAL_ZERO_COMMAND');assert.equal(e.prevented,0,'B188_D04_MODAL_NATIVE_KEY');
  }
});
test('B188_D04_SCOPE: other tools, unfinished operations, calibration and non-timber selection do not delete',async()=>{
  assert.equal(typeof fixture().scope.feReadonly, 'function', 'B188_D04_SHIPPING_READONLY_GUARD');
  const changes=[f=>f.oc.on=false,f=>f.oc.focus={t:'space'},f=>f.fe.tool='timber',f=>f.fe.op={kind:'guide'},f=>f.fe.ulCalib={},f=>f.fe.sel=null,f=>f.fe.sel={kind:'guide',id:7}];
  for(const change of changes){const f=fixture();change(f);await f.key();assert.deepEqual(requests(f),[],'B188_D04_SCOPE_ZERO_COMMAND');}

  // H3 protects read-only faces and derived skeletons at both entry points.
  for (const mode of ['readonly-face', 'skeleton']) {
    for (const key of ['Delete', 'Backspace']) {
      const f = fixture();
      if (mode === 'readonly-face') f.oc.edit = {readonly: true};
      else f.fe.sel = {kind: 'skeleton', id: 7};
      const selection = f.fe.sel;
      const event = await f.key(key);
      assert.equal(event.prevented, 1, 'B188_D04_PROTECTED_KEY_CONSUMED');
      assert.equal(event.stopped, 1, 'B188_D04_PROTECTED_KEY_STOPPED');
      await f.scope.feDeleteTimber(7);
      assert.deepEqual(f.calls, [], 'B188_D04_PROTECTED_ZERO_EFFECTS');
      assert.equal(f.fe.sel, selection, 'B188_D04_PROTECTED_SELECTION_RETAINED');
      assert.equal(f.fe.timberSelection.has(7), true, 'B188_D04_PROTECTED_SET_RETAINED');
    }
  }
});
