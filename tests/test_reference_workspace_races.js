/* Node VM scheduling contract; DOM, picker and PDF rendering are fakes, not E2E.
   Packing/source hashes and the workspace implementation are real. */
const {test:nodeTest, before} = require('node:test');
const test = (name, fn, options = {}) => nodeTest(name, {timeout:5000,...options}, fn);
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const P = require('../geometry-web/project-store.js');
const nativeCapabilities = require('./fixtures/native_available_capabilities.json');
const zip = require('../geometry-web/vendor/fflate/umd/index.js');
const deferred = () => { let resolve, reject; const promise = new Promise((a,b) => {resolve=a;reject=b;}); return {promise,resolve,reject}; };
const turn = () => new Promise(resolve => setImmediate(resolve));
const rawGridDraft=()=>({schema:P.Features.GRID_SCHEMA,draftId:'raw-grid',kind:'binding',intent:'create',baseRef:null,
  inputRefs:[{kind:'grid-system',id:0,fingerprint:'a'.repeat(64)}],
  rawForm:{igSystem:'0',igBoundary:'',igVertex:'',igCellI:'-',igCellJ:' 001 ',igAnchorUN:'1',igAnchorUD:'0',igAnchorVN:'',igAnchorVD:''}});

const {fixture}=require('./fixtures/reference_workspace_vm.cjs');

const legacyPage=()=>({src:'data:image/png;base64,legacy',imgW:100,imgH:80,mmPerPx:10,x:0,y:0,rot:0,opacity:.5,locked:false});
const legacyResponse=bytes=>({blob:async()=>new Blob([bytes],{type:'image/png'})});

const k2aDraft=(id,edit=false)=>({schema:P.Features.GRID_SCHEMA,draftId:id,kind:'source',intent:edit?'edit':'create',baseRef:edit?{kind:'grid-system',id:1,fingerprint:'a'.repeat(64)}:null,inputRefs:[],rawForm:Object.fromEntries(P.Features.sourceFields.map(f=>[f,' 1e ']))});
nodeTest('K2a P064 confirmation preflight rejects an over-budget manifest before history changes',{timeout:15000},async()=>{
  const C=require('./test_grid_drafts_lifecycle_capacity.js');
  for(const size of [130956]){
    const {w}=await fixture(),token=w.getProjectState().contextToken,d=C.largeDraft();d.inputRefs=[];C.pad(d,size);
    const other=k2aDraft('other',true);other.baseRef.id=2;
    w.context().featureAttachments=[P.Features.record(P.Features.GRID_KIND,{schema:P.Features.GRID_DRAFTS_SCHEMA,drafts:[d,other],orphans:[]},true)];
    w.context().engineeringDrafts=Array.from({length:34},(_,i)=>({id:'budget-'+i,kind:'material',base_ref:null,data:{raw:'x'.repeat(250000)},updated_at:'2026-10-12T00:00:00Z'}));
    const before=JSON.stringify(w.history.snapshot()),count=w.history.undo.length;
    assert.throws(()=>w.setGridDraft(other.draftId,null,token),/容量|上限|8 MB/,'ordinary removal still validates the complete manifest');
    assert.equal(JSON.stringify(w.history.snapshot()),before);assert.equal(w.history.undo.length,count);
    assert.throws(()=>w.prepareFeatureConfirmation(991,'grid-draft',other,token),/容量|上限|8 MB/,'prepare must reject an unrepresentable remaining singleton');
    assert.equal(w.hasFeatureConfirmation(991),false);assert.equal(JSON.stringify(w.history.snapshot()),before);assert.equal(w.history.undo.length,count);
  }
  for(const confirm of [false,true]){
    const {w,source}=await fixture(),token=w.getProjectState().contextToken,d=C.largeDraft();d.inputRefs=[];C.pad(d,130955);
    const other=k2aDraft('other',true);other.baseRef.id=2;
    w.setGridDraft(other.draftId,other,token);w.setGridDraft(d.draftId,d,token);
    const before=w.readGridDrafts();
    if(confirm){w.prepareFeatureConfirmation(992,'grid-draft',other,token);w.beginFeatureConfirmation(992);w.observe('line confirm 992',{ok:true});}
    else w.setGridDraft(other.draftId,null,token);
    const opened=await P.unpack(await P.pack('',await w.manifest(),new Map([[source.meta.id,source.bytes]]),zip),zip);
    assert.equal(opened.manifest.format,P.GRID_RULE_FORMAT);assert.deepEqual(P.Features.gridDrafts(opened.manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value),w.readGridDrafts());
    if(!confirm){w.tryLocalHistory('line undo');assert.deepEqual(w.readGridDrafts(),before);w.tryLocalHistory('line redo');assert.equal(w.readGridDrafts().drafts.length,1);}
  }
  const {w}=await fixture(),token=w.getProjectState().contextToken,other=k2aDraft('other',true),d=C.largeDraft();other.baseRef.id=2;d.inputRefs=[];C.pad(d,130955);
  w.setGridDraft(other.draftId,other,token);w.setGridDraft(d.draftId,d,token);w.prepareFeatureConfirmation(993,'grid-draft',other,token);
  // Adversarial change without a revision bump: begin must repeat the candidate check.
  const current=w.context().featureAttachments.find(r=>r.kind===P.Features.GRID_KIND).value.drafts.find(row=>row.draftId===d.draftId);
  w.context().engineeringDrafts=Array.from({length:34},(_,i)=>({id:'budget-'+i,kind:'material',base_ref:null,data:{raw:'x'.repeat(250000)},updated_at:'2026-10-12T00:00:00Z'}));
  const before=JSON.stringify(w.history.snapshot());assert.throws(()=>w.beginFeatureConfirmation(993),/容量|上限|8 MB/);assert.equal(JSON.stringify(w.history.snapshot()),before);
});
test('K2a review B1 legacy live-ref capacity survives ordinary discard, UndoRedo and cold ZIP',async()=>{
  const C=require('./test_grid_drafts_lifecycle_capacity.js');
  // Frozen ZIP was written by the unmodified 9e136db writer before lost reserves.
  const bytes=fs.readFileSync(require('node:path').join(__dirname,'fixtures/k2a-legacy-live-ref-9e136db.gcanvas'));
  const old=await P.unpack(new Uint8Array(bytes),zip),f=await fixture(),w=f.w;
  w.context().featureAttachments=structuredClone(old.manifest.featureAttachments.records);
  // sync() refreshes oc.underlays; native geometry and API calls must stay unchanged.
  const geometry=()=>JSON.stringify([f.env.oc.faces,f.env.oc.bmap]);
  const token=w.getProjectState().contextToken,before=w.readGridDrafts(),world=geometry(),history=w.history.undo.length;
  const capacity=before.drafts.find(d=>d.draftId==='capacity');
  assert.equal(C.bytes(capacity),131072);assert.equal(capacity.baseRef.id,1);
  assert.deepEqual(capacity.inputRefs.map(r=>[r.kind,r.id,r.lost]),[['grid-system',2,undefined]]);
  assert.match(old.scene,/grid-system 1 /);assert.match(old.scene,/grid-system 2 /);
  assert.doesNotThrow(()=>w.setGridDraft('other',null,token),'B1: discard must preserve unchanged 131072-byte legacy draft with live inputRef');
  const remaining={drafts:[capacity],orphans:[]};assert.deepEqual(w.readGridDrafts(),remaining);
  assert.equal(w.history.undo.length,history+1);assert.equal(geometry(),world);assert.equal(f.calls.length,0);
  assert.equal(w.tryLocalHistory('line undo').ok,true);assert.deepEqual(w.readGridDrafts(),before);
  assert.equal(w.tryLocalHistory('line redo').ok,true);assert.deepEqual(w.readGridDrafts(),remaining);
  const sourceMap=new Map([[f.source.meta.id,f.source.bytes]]),saved=await P.pack(old.scene,await w.manifest(),sourceMap,zip),cold=await P.unpack(saved,zip);
  assert.equal(cold.scene,old.scene);assert.equal(cold.manifest.format,P.GRID_DRAFTS_FORMAT);
  assert.deepEqual(P.Features.gridDrafts(cold.manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value),remaining);
  const state=w.getProjectState(),count=w.history.undo.length,changed=structuredClone(capacity),fresh=structuredClone(capacity);
  const form=changed.ruleDraft.rawForm;form[Object.keys(form).find(k=>form[k].length<4096)]+='x';fresh.draftId='new';
  assert.throws(()=>w.setGridDraft(capacity.draftId,changed,state.contextToken),/容量|上限/,'B1: real content changes still require admission reserves');
  assert.throws(()=>w.setGridDraft(fresh.draftId,fresh,state.contextToken),/容量|上限/,'B1: new drafts still require admission reserves');
  assert.deepEqual(w.getProjectState(),state);assert.equal(w.history.undo.length,count);assert.deepEqual(w.readGridDrafts(),remaining);
  assert.equal(geometry(),world);assert.equal(f.calls.length,0);
});
// P-104: ceil(2.5 * observed WSL maximum / 1000) * 1000, including train9 and five isolated runs.
const NORMAL_COLLECTION_ZIP_TIMEOUT_MS = Object.freeze({130956:15000,131072:22000});
for(const size of [130956,131072])test(`K2a P064 ordinary discard preserves large normal singleton ZIP raw and local UndoRedo ${size}-byte boundary`,async()=>{
 const C=require('./test_grid_drafts_lifecycle_capacity.js');const {w,source}=await fixture(),token=w.getProjectState().contextToken,d=C.largeDraft();d.inputRefs=[];C.pad(d,size);const other=k2aDraft('other',true);other.baseRef.id=2;const empty=JSON.stringify(w.history.snapshot());assert.throws(()=>w.setGridDraft(d.draftId,d,token),/容量|上限/);assert.equal(JSON.stringify(w.history.snapshot()),empty);w.setGridDraft(other.draftId,other,token);w.setGridDraft(d.draftId,d,token);const before=w.readGridDrafts();assert.doesNotThrow(()=>w.setGridDraft(other.draftId,null,token),'P064 removal must keep the bounded collection');assert.deepEqual(w.readGridDrafts(),{drafts:[d],orphans:[]});const opened=await P.unpack(await P.pack('',await w.manifest(),new Map([[source.meta.id,source.bytes]]),zip),zip);assert.equal(opened.manifest.format,P.GRID_DRAFTS_FORMAT);assert.deepEqual(opened.manifest.featureAttachments.records[0].value.drafts[0],d);w.tryLocalHistory('line undo');assert.deepEqual(w.readGridDrafts(),before);w.tryLocalHistory('line redo');assert.deepEqual(w.readGridDrafts(),{drafts:[d],orphans:[]});
}, {timeout:NORMAL_COLLECTION_ZIP_TIMEOUT_MS[size]});
// Three complete 131 KiB ZIP roundtrips retain all plain-JSON validation and cold reads.
// P-104: the same 2.5x WSL rule; the faster isolated samples do not replace loaded train9 timings.
const ORPHAN_COLLECTION_ZIP_TIMEOUT_MS = Object.freeze({130955:31000,130956:21000});
for(const size of [130955,130956])test(`K2a B1 collection two drafts orphan remove other manifest ZIP cold read preserves ${size}-byte boundary`,async()=>{
  const C=require('./test_grid_drafts_lifecycle_capacity.js');
    const f=await fixture(),w=f.w,token=w.getProjectState().contextToken,d=C.largeDraft();d.inputRefs=[];C.pad(d,size);
    const other=k2aDraft('other',true);other.baseRef.id=2;
    // This exercises an already saved collection, not new large-draft admission.
    w.context().featureAttachments=[P.Features.record(P.Features.GRID_KIND,{schema:P.Features.GRID_DRAFTS_SCHEMA,drafts:[d,other],orphans:[]},true)];
    const sourceMap=new Map([[f.source.meta.id,f.source.bytes]]),initial=w.readGridDrafts();
    const save=async()=>P.unpack(await P.pack('',await w.manifest(),sourceMap,zip),zip);
    assert.deepEqual(P.Features.gridDrafts((await save()).manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value),initial);
    w.observe('line delete grid-system 1',{ok:true,deletedObjects:[d.baseRef]});
    const both=w.readGridDrafts();assert.deepEqual(Array.from(both.orphans),[d.draftId]);
    assert.deepEqual(P.Features.gridDrafts((await save()).manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value),both);
    assert.doesNotThrow(()=>w.setGridDraft('other',null,token));const remaining=w.readGridDrafts();
    let opened;await assert.doesNotReject(async()=>{opened=await save();},/容量|上限/,'remaining orphan collection must save at its declared quota');
    const value=opened.manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value;
    assert.deepEqual(P.Features.gridDrafts(value),remaining,'real pack/unpack preserves raw/id/baseRef/refs/orphan');
    assert.deepEqual(remaining.drafts[0],both.drafts.find(row=>row.draftId===d.draftId));
    assert.equal(opened.manifest.format,P.GRID_DRAFTS_FORMAT);assert.ok(opened.manifest.requiredCapabilities.includes(P.Features.GRID_DRAFTS_SCHEMA));
    assert.equal(C.bytes(remaining.drafts[0]),size);assert.equal(f.calls.length,0,'metadata-only save sequence sends no native API');
}, {timeout:ORPHAN_COLLECTION_ZIP_TIMEOUT_MS[size]});
test('K2a B1 previous collection ZIP original import and save preserves raw refs orphan and full draft size',async()=>{
  const pdf=countedPDF(),f=await openFixture({withPDF:true,pdfLibrary:pdf.library});
  const fetch=f.env.fetch;f.env.fetch=async(url,request)=>{const response=await fetch(url,request);if(url!=='/upload/prepare')return response;const candidate=await response.json();return {...response,json:async()=>({...candidate,final_scene:request.body})};};
  const bytes=fs.readFileSync(require('node:path').join(__dirname,'evidence/k2a-collection-capacity-20261012/legacy6a-with-scene.gcanvas'));
  const original=JSON.parse(new TextDecoder().decode(zip.unzipSync(bytes)['manifest.json'])).featureAttachments;
  await assert.doesNotReject(()=>f.w.importBytes(new Uint8Array(bytes),'legacy6a.gcanvas'),/容量|上限/);
  const expected=P.Features.gridDrafts(original.records.find(r=>r.kind===P.Features.GRID_KIND).value);
  assert.deepEqual(f.w.readGridDrafts(),expected);assert.equal(require('./test_grid_drafts_lifecycle_capacity.js').bytes(expected.drafts[0]),131072);
  const sources=new Map([...f.w.context().sources].map(([id,source])=>[id,source.bytes])),manifest=await f.w.manifest();
  const opened=await P.unpack(await P.pack('',manifest,sources,zip),zip);
  assert.deepEqual(opened.manifest.featureAttachments,original);assert.equal(opened.manifest.format,P.GRID_DRAFTS_FORMAT);
  assert.ok(f.requests.some(request=>request.url==='/upload/prepare'),'original import proceeds to native verifier seam after reading');
});
test('K2a B1 legacy missing-source scan preserves raw and unchanged flush; one byte edits still need admission',async()=>{
  const {w}=await fixture(),old=new Uint8Array(fs.readFileSync(require('node:path').join(__dirname,'evidence/k2a-boundary-review-20261012/legacy/base49-capacity.gcanvas'))),opened=await P.unpack(old,zip);
  w.context().featureAttachments=structuredClone(opened.manifest.featureAttachments.records);
  const original=w.readGridDrafts().drafts[0];
  assert.doesNotThrow(()=>w.observe('line delete grid-system 1',{ok:true,deletedObjects:[original.baseRef,...original.inputRefs]}),/容量|上限/);
  const marked=w.readGridDrafts(),state=w.getProjectState(),history=w.history.undo.length;
  assert.deepEqual(Array.from(marked.orphans),[original.draftId]);assert.equal(marked.drafts[0].inputRefs.filter(ref=>ref.lost).length,20);assert.deepEqual(marked.drafts[0].rawForm,original.rawForm);
  assert.doesNotThrow(()=>w.setGridDraft(original.draftId,structuredClone(marked.drafts[0]),state.contextToken));
  const changed=structuredClone(marked.drafts[0]),form=changed.ruleDraft.rawForm;form[Object.keys(form).find(key=>form[key].length<4096)]+='x';
  assert.throws(()=>w.setGridDraft(original.draftId,changed,state.contextToken),/容量|上限/);
  assert.deepEqual(w.getProjectState(),state);assert.equal(w.history.undo.length,history);assert.deepEqual(w.readGridDrafts(),marked);
  const saved=await P.pack('',await w.manifest(),new Map([[...w.context().sources][0]].map(([id,source])=>[id,source.bytes])),zip),again=await P.unpack(saved,zip);
  assert.deepEqual(P.Features.gridDrafts(again.manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value),marked);
});
test('K2a review M1 original handler replaces lost P1 with already-used P2 without permitting pure removal',async()=>{
  const f=await fixture(),w=f.w,token=w.getProjectState().contextToken,d=k2aDraft('shared-pin');
  d.rawForm=Object.fromEntries(P.Features.sourceFields.map(k=>[k,'']));d.rawForm.igUStepSource='1:1';d.rawForm.igVStepSource='2:1';
  const p1={kind:'parameter-field',parameterId:1,fieldId:1,fingerprint:'a'.repeat(64),lost:true},p2={kind:'parameter-field',parameterId:2,fieldId:1,fingerprint:'b'.repeat(64)};
  d.inputRefs=[p1,p2];w.setGridDraft(d.draftId,d,token);
  const removed=structuredClone(d);removed.inputRefs=[p2];const before=JSON.stringify(w.readGridDrafts()),count=w.history.undo.length;
  assert.throws(()=>w.setGridDraft(d.draftId,removed,token),/不得純移除/,'unchanged raw cannot borrow existing P2');
  assert.equal(JSON.stringify(w.readGridDrafts()),before);assert.equal(w.history.undo.length,count);
  f.env.ReferenceWorkspace=w;f.env.document.body={append(){}};f.env.oc.gridBindings=[];
  const source=fs.readFileSync(process.env.GEOMETRY_GRID_WORKSPACE_SOURCE||require.resolve('../geometry-web/grid-system-workspace.js'),'utf8').replace('window.InfiniteGridWorkspace={','window.InfiniteGridWorkspace={__replacementTest:{selectParameterPin,flush,setState:s=>{state=s;dialog.open=true;}},');
  vm.runInNewContext(source,f.env);const seam=f.env.window.InfiniteGridWorkspace.__replacementTest;
  for(const [key,value]of Object.entries(d.rawForm))f.element(key).value=value;
  const key=r=>`parameter-field:${r.parameterId}:${r.fieldId}`,s={context:w.context(),contextToken:token,mode:'source',draftId:d.draftId,draftSchema:d.schema,baseRef:null,restored:d,rawOverrides:new Map(),inputPins:new Map([[key(p1),p1],[key(p2),p2]]),pins:new Map([[key(p2),p2]]),referenceSelections:new Map([['igUStepSource',key(p1)],['igVStepSource',key(p2)]])};
  seam.setState(s);const node=f.element('igUStepSource');node.id='igUStepSource';node.value='2:1';f.env.window.confirm=()=>false;
  assert.equal(seam.selectParameterPin(s,node),false);assert.equal(node.value,'1:1');assert.equal(JSON.stringify(w.readGridDrafts()),before);
  node.value='2:1';f.env.window.confirm=()=>true;seam.selectParameterPin(s,node);
  assert.doesNotThrow(()=>seam.flush(s),'confirmed field replacement may share V already-used P2');
  const after=JSON.stringify(w.readGridDrafts());assert.equal(w.readGridDrafts().drafts.find(row=>row.draftId===d.draftId).inputRefs.length,1);assert.equal(w.readGridDrafts().drafts.find(row=>row.draftId===d.draftId).rawForm.igUStepSource,'2:1');
  assert.equal(w.tryLocalHistory('line undo').ok,true);assert.equal(JSON.stringify(w.readGridDrafts()),before);assert.equal(w.tryLocalHistory('line redo').ok,true);assert.equal(JSON.stringify(w.readGridDrafts()),after);
  const packed=await P.pack('',await w.manifest(),new Map([[f.source.meta.id,f.source.bytes]]),zip),opened=await P.unpack(packed,zip);
  assert.deepEqual(JSON.parse(JSON.stringify(P.Features.gridDrafts(opened.manifest.featureAttachments.records.find(r=>r.kind===P.Features.GRID_KIND).value))),JSON.parse(after));
});
test('K2a M2 near-limit draft admission rejects before native calls, history or dirty changes',async()=>{
  const {w,calls}=await fixture(),C=require('./test_grid_drafts_lifecycle_capacity.js'),draft=C.pad(C.largeDraft(),128*1024-240);
  const padding=C.nearManifest().engineeringDrafts.records; padding.at(-1).data.raw='';w.context().engineeringDrafts=padding;
  const base=await w.manifest(),candidate={...base,sceneHash:'0'.repeat(64),format:P.GRID_RULE_FORMAT,requiredCapabilities:[P.Features.GRID_RULE_SCHEMA],featureAttachments:{schema:P.Features.SCHEMA,records:[C.record(draft)]}};
  padding.at(-1).data.raw='x'.repeat(8*1024*1024-1-C.bytes(candidate));
  P.assertManifestCapacity(await w.manifest(),'');const before=w.getProjectState(),history=w.history.undo.length,http=calls.length;
  assert.throws(()=>w.setGridDraft(draft.draftId,draft,before.contextToken),/8 MB|容量/,'M2 rejected before draft can create an unsaveable deletion state');
  assert.deepEqual(w.getProjectState(),before);assert.equal(w.history.undo.length,history);assert.equal(calls.length,http);assert.equal(w.readGridDrafts().drafts.length,0);
});
test('K2a M01/M03/M12 per-draft writes coexist, legacy replacement and late context flush cannot alter them',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken;
  w.setGridDraft('a',k2aDraft('a'),token);w.setGridDraft('b',k2aDraft('b'),token);
  assert.deepEqual(Array.from(w.readGridDrafts().drafts,d=>d.draftId),['a','b']);
  const a=k2aDraft('a');a.rawForm.igName='續開';w.setGridDraft('a',a,token);
  assert.equal(w.readGridDrafts().drafts.find(d=>d.draftId==='a').rawForm.igName,'續開');
  const before=JSON.stringify(w.readGridDrafts()),history=w.history.undo.length;
  assert.throws(()=>w.setFeatureAttachment('grid-draft',a,token));assert.throws(()=>w.setGridDraft('a',a,'late-context'));
  assert.equal(JSON.stringify(w.readGridDrafts()),before);assert.equal(w.history.undo.length,history);
});
test('K2a M12/M14b lost flags cannot be erased or repinned with the same identity',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken,a=k2aDraft('a');
  a.inputRefs=[{kind:'grid-system',id:2,fingerprint:'b'.repeat(64),lost:true}];w.setGridDraft('a',a,token);
  const clear=structuredClone(a);delete clear.inputRefs[0].lost;assert.throws(()=>w.setGridDraft('a',clear,token));
  const removed=structuredClone(a);removed.inputRefs=[];const beforeRemove=JSON.stringify(w.readGridDrafts()),beforeHistory=w.history.undo.length;
  assert.throws(()=>w.setGridDraft('a',removed,token),/不得純移除/,'M1 pure removal cannot erase a lost reference');
  assert.equal(JSON.stringify(w.readGridDrafts()),beforeRemove);assert.equal(w.history.undo.length,beforeHistory);
  assert.throws(()=>w.setFeatureAttachment('grid-draft',null,token));
  assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,true);
  clear.inputRefs[0].id=3;w.setGridDraft('a',clear,token);assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,undefined);
  const parameter=structuredClone(clear);parameter.inputRefs=[{kind:'parameter-field',parameterId:2,fieldId:1,fingerprint:'b'.repeat(64),lost:true}];
  w.setGridDraft('a',parameter,token);const sameCard=structuredClone(parameter);sameCard.inputRefs[0].fieldId=2;delete sameCard.inputRefs[0].lost;
  assert.throws(()=>w.setGridDraft('a',sameCard,token),'a lost parameter card cannot be reacquired through another field');
});
test('K2a M04 removing one draft and local undo restores precisely that draft',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken;
  w.setGridDraft('a',k2aDraft('a'),token);w.setGridDraft('b',k2aDraft('b'),token);w.setGridDraft('a',null,token);
  assert.deepEqual(Array.from(w.readGridDrafts().drafts,d=>d.draftId),['b']);w.tryLocalHistory('line undo');
  assert.deepEqual(Array.from(w.readGridDrafts().drafts,d=>d.draftId),['a','b']);
});
test('K2a M04 native confirmation clears only its leased draft; failed confirmation preserves both',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken,a=k2aDraft('a');
  w.setGridDraft('a',a,token);w.setGridDraft('b',k2aDraft('b'),token);
  w.prepareFeatureConfirmation(99,'grid-draft',a,token);const failed=w.beginFeatureConfirmation(99);
  w.observe('line confirm 99',{ok:false});w.finishAssemblyConfirmation(failed);assert.equal(w.readGridDrafts().drafts.length,2);
  w.prepareFeatureConfirmation(100,'grid-draft',a,token);w.beginFeatureConfirmation(100);w.observe('line confirm 100',{ok:true});
  assert.deepEqual(Array.from(w.readGridDrafts().drafts,d=>d.draftId),['b']);
});
test('K2a M06/M14 deletion receipt marks orphans and lost even when identical ids still exist',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken,a=k2aDraft('a',true);
  a.inputRefs=[{kind:'grid-system',id:2,fingerprint:'b'.repeat(64)}];w.setGridDraft('a',a,token);
  w.observe('line delete grid-system 1',{ok:true,deletedObjects:[{kind:'grid-system',id:1},{kind:'grid-system',id:2}]});
  assert.deepEqual(Array.from(w.readGridDrafts().orphans),['a']);assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,true);
  w.observe('objects',{ok:true,gridSystems:[{id:1},{id:2}],gridBindings:[],parameters:[],faces:[]});
  assert.deepEqual(Array.from(w.readGridDrafts().orphans),['a']);assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,true);
});
test('K2a M14b identical native transaction gives deletion flags one reversible local history step',async()=>{
  const {w}=await fixture(),token=w.getProjectState().contextToken,a=k2aDraft('a');
  a.inputRefs=[{kind:'parameter-field',parameterId:1,fieldId:1,fingerprint:'b'.repeat(64)}];w.setGridDraft('a',a,token);
  const count=w.history.undo.length;
  w.observe('engineering-confirm 77',{ok:true,history_changed:false,deletedObjects:[{kind:'parameter-field',parameterId:1,fieldId:1}]});
  assert.equal(w.history.undo.length,count+1);assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,true);
  const undo=w.tryLocalHistory('line undo');assert.equal(undo.ok,true);assert.equal(undo.local,true);assert.equal(w.readGridDrafts().drafts.length,1);assert.equal(w.readGridDrafts().drafts[0].inputRefs[0].lost,undefined);
});
test('K2a M15 repin requires the reviewed current fingerprint and keeps raw and lost references intact',async()=>{
  const row={id:1,mode:'infinite',name:'current',mainAlong:null,uDefinition:{source:'repeat',step:915,phase:0},vDefinition:{source:'none'},nextRuleKey:1,rules:[]};
  const {w}=await fixture({api:async cmd=>{assert.equal(cmd,'objects');return {ok:true,gridSystems:[row]};}}),token=w.getProjectState().contextToken,a=k2aDraft('a',true);
  a.inputRefs=[{kind:'grid-system',id:2,fingerprint:'b'.repeat(64),lost:true}];w.setGridDraft('a',a,token);
  const hash=await P.sha(new TextEncoder().encode(JSON.stringify(P.Features.gridSourceKey(row,true))));
  await assert.rejects(()=>w.repinGridDraft('a','c'.repeat(64),token));assert.equal(w.readGridDrafts().drafts[0].baseRef.fingerprint,'a'.repeat(64));
  await w.repinGridDraft('a',hash,token);const actual=w.readGridDrafts().drafts[0];assert.equal(actual.baseRef.fingerprint,hash);
  assert.equal(actual.inputRefs[0].lost,true);assert.deepEqual(JSON.parse(JSON.stringify(actual.rawForm)),a.rawForm);
});

test('registered evidence setter uses original source metadata, one history and synchronous native busy guard',async()=>{
  const f=await fixture(),E=P.Features.Evidence,p=f.w.active(1),token=f.w.getProjectState().contextToken;
  const link={evidenceId:'evidence-0',document:E.documentFromReference(p,f.source),region:[10,20,30,40],target:{projectScope:f.w.context().id,kind:'parameter-field',parameterId:0,fieldId:0,definitionPin:'b'.repeat(64),incarnation:null},observations:{drawing:{rawText:'915/2',rawValue:'915/2',unit:'mm',note:''},measurement:null},humanConfirmation:null};
  const value={schema:E.SCHEMA,links:[link]},before=f.w.history.undo.length;
  const release=f.w.beginNativeOperation('engineering-confirm 1');assert.throws(()=>f.w.setFeatureAttachment(E.KIND,value,token),/目前操作/);release();
  f.w.setFeatureAttachment(E.KIND,value,token);assert.equal(f.w.history.undo.length,before+1);assert.match(f.w.history.actionLabel('undo'),/證據/);
  f.w.group(1).pages=[];const m=await f.w.manifest();assert.equal(m.sources.length,1);assert.equal(m.sources[0].id,f.source.meta.id);assert.equal(m.format,P.EVIDENCE_FORMAT);
  const wrong=structuredClone(value);wrong.links[0].document.sourceHash='c'.repeat(64);assert.throws(()=>f.w.setFeatureAttachment(E.KIND,wrong,token),/PDF/);
  assert.equal(f.w.history.undo.length,before+1);
  f.w.tryLocalHistory('line undo');assert.equal(f.w.readFeatureAttachment(E.KIND),null);f.w.tryLocalHistory('line redo');assert.equal(JSON.stringify(f.w.readFeatureAttachment(E.KIND)),JSON.stringify(value));
  assert.throws(()=>f.w.setFeatureAttachment(E.KIND,value,token),/上下文/);
});

test('production detached prepare cancellation during byte hash never warms or selects cold PDF page',async()=>{
  const gate=deferred(),entered=deferred(),f=await fixture({projectOverride:{sha:async bytes=>{entered.resolve();await gate.promise;return P.sha(bytes);}}});
  const E=P.Features.Evidence,p=f.w.group(1).pages[1],d=E.documentFromReference(p,f.source),before=f.w.getProjectState();let cancelled=false;
  const preparing=f.w.prepareReferencePage(d,[10,20,30,40],{assertCurrent(){if(cancelled)throw Error('cancelled');}}),rejected=assert.rejects(preparing,/cancelled/);
  await entered.promise;assert.equal(p.src,undefined);assert.equal(f.w.active(1).id,'page-1');cancelled=true;gate.resolve();await rejected;
  assert.equal(p.src,undefined);assert.equal(f.w.active(1).id,'page-1');assert.deepEqual(f.w.getProjectState(),before);
});

test('production synchronous reader commit rejects unleased or forged prepared pages before any mutation',async()=>{
  const f=await fixture(),p=f.w.active(1),d=P.Features.Evidence.documentFromReference(p,f.source),before=f.w.getProjectState();
  const prepared={document:d,sourceMeta:{...f.source.meta},verifiedBytes:f.source.bytes.slice(),pageRender:{width:p.imgW,height:p.imgH,src:'data:image/png;base64,forged'}};
  assert.throws(()=>f.w.commitPreparedReferencePage(prepared,d,[10,20,30,40]),/過期/);assert.deepEqual(f.w.getProjectState(),before);assert.equal(p.src,'data:image/png;base64,old');
});
function countedPDF({gate=null,fail=false,width=100}={}){
  const count={created:0,destroyed:0};
  return {count,library:{getDocument(){count.created++;let dead=false;
    const task={destroy:async()=>{dead=true;count.destroyed++;}};
    const doc={numPages:3,loadingTask:task,getPage:async()=>{assert.equal(dead,false,'retained reader is usable');return {getViewport:()=>({width,height:80}),render:()=>({promise:Promise.resolve()})};}};
    task.promise=(async()=>{if(gate)await gate.promise;if(fail)throw Error('authored load failure');return doc;})();return task;
  }}};
}
function evidenceEnvelope(f){const E=P.Features.Evidence;return {schema:P.Features.SCHEMA,records:[{kind:E.KIND,schema:E.SCHEMA,value:{schema:E.SCHEMA,links:[{evidenceId:'resource',document:E.documentFromReference(f.w.active(1),f.source),region:[10,20,30,40],target:{projectScope:f.w.context().id,kind:'parameter-field',parameterId:0,fieldId:0,definitionPin:'b'.repeat(64),incarnation:null},observations:{drawing:{rawText:'authored',rawValue:'915/2',unit:'mm',note:''},measurement:null},humanConfirmation:null}]}}]};}
test('repeated evidence exports release every detached PDF while keeping the live reader document',async()=>{
  const pdf=countedPDF(),f=await fixture({pdfLibrary:pdf.library}),live=f.source.doc,envelope=evidenceEnvelope(f);
  f.w.setFeatureAttachment(P.Features.Evidence.KIND,envelope.records[0].value,f.w.getProjectState().contextToken);
  for(let i=0;i<4;i++){await f.w.exportBytes();assert.deepEqual(pdf.count,{created:i+1,destroyed:i+1});assert.equal(f.source.doc,live);}
});
test('evidence page rejection releases detached validation handles without closing the live PDF',async()=>{
  const pdf=countedPDF({width:101}),f=await fixture({pdfLibrary:pdf.library}),live=f.source.doc;
  await assert.rejects(f.w.validateEvidenceClosure(f.w.context(),evidenceEnvelope(f),()=>{}),/尺寸/);
  assert.deepEqual(pdf.count,{created:1,destroyed:1});assert.equal(f.source.doc,live);
});
test('cancelled and failed PDF loads release temporary validation tasks exactly once',async()=>{
  for(const fail of [false,true]){const gate=deferred(),pdf=countedPDF({gate,fail}),f=await fixture({pdfLibrary:pdf.library}),live=f.source.doc;let cancelled=false;
    const pending=f.w.validateEvidenceClosure(f.w.context(),evidenceEnvelope(f),()=>{if(cancelled)throw Error('cancelled');}),rejection=assert.rejects(pending,fail?/無法讀取/:/cancelled/);
    while(!pdf.count.created)await new Promise(r=>setImmediate(r));cancelled=!fail;gate.resolve();await rejection;
    assert.deepEqual(pdf.count,{created:1,destroyed:1});assert.equal(f.source.doc,live);
  }
  const libraryGate=deferred(),late=countedPDF(),closed=await fixture({pdfLibrary:libraryGate.promise});closed.w.init();
  delete closed.source.doc;closed.w.context().sources.delete(closed.source.meta.id);
  const opening=closed.w.openSource(closed.source,1);await turn();closed.element('refClose').onclick();
  libraryGate.resolve(late.library);await opening;
  assert.deepEqual(late.count,{created:0,destroyed:0},'closing before the library arrives never starts an ownerless task');
  assert.equal(closed.source.doc,null);assert.equal(closed.element('referenceDialog').open,false);
  const pdf=countedPDF(),f=await fixture({pdfLibrary:pdf.library}),old=f.w.context(),requests=[];
  const page=P.reference(f.w.active(1)),bytes=await P.pack('boundary 1 outline 0,0 800,0 800,700 0,700\n',
    {projectId:'detached-import',name:'authored rejected PDF',sources:[f.source.meta],faces:[{bid:1,pages:[page],activePageId:page.id}]},new Map([[f.source.meta.id,f.source.bytes]]),zip);
  f.env.fetch=async url=>{requests.push(url);return {ok:true,json:async()=>(url==='/upload/prepare'?{ok:true,token:1,capabilities:nativeCapabilities,required_capabilities:[],final_objects:{boundaries:[],placements:[]}}:{ok:true,state:'cancelled'})};};
  for(let i=0;i<3;i++)await assert.rejects(f.w.importBytes(bytes),/來源關聯的面不存在/);
  assert.deepEqual(pdf.count,{created:3,destroyed:3},'every rejected detached candidate releases its PDF');
  assert.equal(f.w.context(),old);assert.equal(f.w.history.undo.length,0);
  assert.deepEqual(requests,['/upload/prepare','/upload/cancel','/upload/prepare','/upload/cancel','/upload/prepare','/upload/cancel']);
  for(const at of ['library','task']){
    const gate=deferred(),shared=countedPDF({gate:at==='task'?gate:null}),g=await fixture({pdfLibrary:at==='library'?gate.promise:shared.library});
    delete g.source.doc;let cancelled=false;
    const first=g.w.documentFor(g.source,()=>{if(cancelled)throw Error('own cancellation');}),rejected=assert.rejects(first,/own cancellation/);
    const sibling=g.w.documentFor(g.source);await turn();cancelled=true;gate.resolve(at==='library'?shared.library:undefined);
    await rejected;assert.equal(await sibling,g.source.doc);await g.source.doc.getPage(1);
    assert.deepEqual(shared.count,{created:1,destroyed:0},'a cancelled reader never destroys its valid sibling');
    const reopenGate=deferred(),reopen=countedPDF({gate:at==='task'?reopenGate:null}),h=await fixture({pdfLibrary:at==='library'?reopenGate.promise:reopen.library});
    h.w.init();delete h.source.doc;h.w.context().sources.delete(h.source.meta.id);
    const earlier=h.w.openSource(h.source,1);await turn();h.element('refClose').onclick();
    const newer=h.w.openSource(h.source,1);await turn();reopenGate.resolve(at==='library'?reopen.library:undefined);await Promise.all([earlier,newer]);
    assert.equal(h.element('referenceDialog').open,true);assert.equal(h.element('refApply').disabled,false);await h.source.doc.getPage(1);
    assert.deepEqual(reopen.count,at==='library'?{created:1,destroyed:0}:{created:2,destroyed:1});
    h.element('refClose').onclick();await turn();assert.equal(reopen.count.destroyed,reopen.count.created,'old completion cannot clear the reopened document or destroy twice');
  }
});

test('saving during PDF selection writes the selected page and its original bytes',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(2,gate);
  const token=f.w.getProjectState().contextToken,value=rawGridDraft(),count=f.w.history.undo.length;
  const saved=f.w.setFeatureAttachment('grid-draft',value,token);
  assert.equal(f.w.history.undo.length,count+1);value.rawForm.igCellI='changed caller';saved.rawForm.igCellI='changed result';
  assert.equal(f.w.readFeatureAttachment('grid-draft').rawForm.igCellI,'-');
  const info=f.w.getProjectState();f.w.setFeatureAttachment('grid-draft',rawGridDraft(),token);
  assert.equal(f.w.history.undo.length,count+1);assert.equal(f.w.getProjectState().revision,info.revision);
  assert.throws(()=>f.w.setFeatureAttachment('grid-draft',rawGridDraft()),/上下文/);
  assert.throws(()=>f.w.setFeatureAttachment('grid-draft',rawGridDraft(),'old-token'),/上下文/);
  assert.throws(()=>f.w.readFeatureAttachment('unknown'),/種類/);
  f.env.oc.busy=true;assert.throws(()=>f.w.setFeatureAttachment('grid-draft',null,token),/目前操作/);f.env.oc.busy=false;
  f.w.history.group={base:f.w.history.snapshot(),dirty:false};assert.throws(()=>f.w.setFeatureAttachment('grid-draft',null,token),/目前操作/);f.w.history.group=null;
  const invalid=rawGridDraft();invalid.rawForm.igCellI=NaN;assert.throws(()=>f.w.setFeatureAttachment('grid-draft',invalid,token));
  assert.equal(f.w.history.undo.length,count+1);assert.equal(f.w.readFeatureAttachment('grid-draft').rawForm.igCellI,'-');
  const events=[];f.env.CustomEvent=class {constructor(type,options){this.type=type;this.detail=options?.detail;}};
  f.env.window.dispatchEvent=event=>{if(event.type==='project-local-history')events.push(event);};
  const previousToken=f.w.getProjectState().contextToken;
  assert.equal(f.w.tryLocalHistory('line undo').ok,true);assert.equal(f.w.readFeatureAttachment('grid-draft'),null);
  assert.equal(events.length,1);assert.equal(events[0].type,'project-local-history');
  assert.equal(events[0].detail.previousContextToken,previousToken);assert.equal(events[0].detail.contextToken,f.w.getProjectState().contextToken);
  assert.notEqual(previousToken,events[0].detail.contextToken);
  assert.equal(f.w.tryLocalHistory('line redo').ok,true);assert.equal(f.w.readFeatureAttachment('grid-draft').rawForm.igCellI,'-');
  const selection=f.w.selectPage(1,'page-2'),saving=f.w.save();
  await turn();gate.resolve();await selection;await f.written.promise;f.writeGate.resolve();await saving;
  const loaded=await P.unpack(f.writes[0],zip);
  assert.equal(loaded.manifest.faces[0].activePageId,'page-2');
  assert.deepEqual(loaded.sources.get(f.source.meta.id),f.source.bytes);
  assert.equal(loaded.manifest.format,P.FEATURE_FORMAT);assert.deepEqual(loaded.manifest.featureAttachments.records[0].value,rawGridDraft());
  assert.equal(f.w.active(1).id,'page-2');assert.equal(f.w.context().dirty,false);
});

test('edits completed during file writing remain unsaved',async()=>{
  const f=await fixture(),saving=f.w.save();await f.written.promise;
  f.w.calibrated(1,[[0,0],[10,0]],100);
  f.writeGate.resolve();await saving;
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].pages[0].calibration,null);
  assert.equal(f.w.context().dirty,true);assert.match(f.statuses.at(-1),/未保存/);
});

test('save remains dirty until close finishes; edits during close remain unsaved',async()=>{
  for(const editDuringClose of [false,true]) {
    const closeGate=deferred(),f=await fixture({closeGate}),saving=f.w.save();
    await f.written.promise;f.writeGate.resolve();await f.closing.promise;
    assert.equal(f.w.context().dirty,true);assert.notEqual(f.w.context().saved,true);
    if(editDuringClose)f.w.calibrated(1,[[0,0],[10,0]],100);
    closeGate.resolve();await saving;
    assert.equal(f.closes,1);assert.equal(f.aborts,0);
    assert.equal(f.w.context().dirty,editDuringClose);
    assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].pages[0].calibration,null);
  }
});

test('writer close failure aborts and cannot report a saved project',async()=>{
  const closeGate=deferred(),f=await fixture({closeGate}),saving=f.w.save();
  const failed=assert.rejects(saving,/disk close failed/);
  await f.written.promise;f.writeGate.resolve();await f.closing.promise;
  closeGate.reject(new Error('disk close failed'));await failed;
  assert.equal(f.closes,1);assert.equal(f.aborts,1);assert.equal(f.w.context().dirty,true);
  assert.notEqual(f.w.context().saved,true);assert.equal(f.w.busy,false);
  assert.ok(f.statuses.every(status=>!status.includes('✓ 專案已保存')));
});

test('switching context while writing never marks the new project saved',async()=>{
  const f=await fixture(),old=f.w.context(),saving=f.w.save();await f.written.promise;
  f.w.observe('line reset',{ok:true});const next=f.w.context();assert.notEqual(next,old);
  f.writeGate.resolve();await saving;
  assert.equal(next.dirty,true);assert.notEqual(next.saved,true);
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.projectId,old.id);
});

test('switching context in the picker or scene dump refuses mixed-project export',async()=>{
  for(const stage of ['picker','dump']) {
    const gate=deferred(),f=await fixture(stage==='picker'?{pickerGate:gate}:{dumpGate:gate});
    const saving=f.w.save(),rejected=assert.rejects(saving,/專案.*變更|專案.*切換|重新保存/);
    await turn();f.w.observe('line reset',{ok:true});
    gate.resolve(stage==='picker'?f.handle:{ok:true,text:'boundary 1 outline 0,0 800,0 800,700 0,700\n'});
    f.writeGate.resolve();await rejected;assert.equal(f.writes.length,0);
  }
});

test('rapid selections retain the newest page even when an earlier PDF render resolves last',async()=>{
  const f=await fixture(),second=deferred(),third=deferred();f.pageGates.set(2,second);f.pageGates.set(3,third);
  const a=f.w.selectPage(1,'page-2'),b=f.w.selectPage(1,'page-3');
  third.resolve();await b;second.resolve();await a;
  const saving=f.w.save();await f.written.promise;f.writeGate.resolve();await saving;
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].activePageId,'page-3');assert.equal(f.w.active(1).id,'page-3');
});

test('failed PDF selection leaves the old page savable and releases pending work',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(2,gate);
  const selection=f.w.selectPage(1,'page-2'),rejected=assert.rejects(selection,/broken PDF/);
  gate.reject(new Error('broken PDF'));await rejected;
  const saving=f.w.save();await f.written.promise;f.writeGate.resolve();await saving;
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].activePageId,'page-1');assert.equal(f.w.busy,false);
});

test('a save waiting for a failed current selection reports the failure without writing an older page',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(2,gate);
  const selection=f.w.selectPage(1,'page-2'),selectionFailed=assert.rejects(selection,/broken PDF/);
  const saving=f.w.save(),saveFailed=assert.rejects(saving,/broken PDF/);
  await turn();gate.reject(new Error('broken PDF'));await Promise.all([selectionFailed,saveFailed]);
  assert.equal(f.writes.length,0);assert.equal(f.w.busy,false);assert.equal(f.w.active(1).id,'page-1');
});

test('a newer cached selection releases saving without waiting for a superseded PDF render',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(2,gate);
  const old=f.w.selectPage(1,'page-2'),saving=f.w.save();await turn();
  await f.w.selectPage(1,'page-1');await f.written.promise;
  f.writeGate.resolve();await saving;
  gate.resolve();await old;
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].activePageId,'page-1');
  assert.equal(f.w.active(1).id,'page-1');assert.equal(f.w.context().dirty,false);
});

test('switching projects cancels pending selection and export; restoring the old project cannot revive it',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(2,gate);
  const old=f.w.context(),selection=f.w.selectPage(1,'page-2');
  const saving=f.w.save(),failed=assert.rejects(saving,/專案.*切換/);await turn();
  f.w.observe('line reset',{ok:true});await failed;
  f.w.observe('line undo',{ok:true});assert.equal(f.w.context(),old);
  gate.resolve();await selection;
  assert.equal(f.w.active(1).id,'page-1');assert.equal(f.writes.length,0);
});

test('removing an active page cancels an earlier selection so it cannot later replace the fallback',async()=>{
  const f=await fixture(),gate=deferred();f.pageGates.set(3,gate);
  const selection=f.w.selectPage(1,'page-3');f.w.remove(1);
  assert.equal(f.w.active(1).id,'page-2');
  const saving=f.w.save();await f.written.promise;f.writeGate.resolve();await saving;
  gate.resolve();await selection;
  assert.equal((await P.unpack(f.writes[0],zip)).manifest.faces[0].activePageId,'page-2');assert.equal(f.w.active(1).id,'page-2');
});

test('legacy source conversion is included before the scene snapshot',async()=>{
  const gate=deferred(),f=await fixture({legacyGate:gate});
  const bytes=new TextEncoder().encode('legacy PNG original bytes'),sourceId=await P.sha(bytes);
  f.w.adoptLegacy(1,legacyPage());await f.fetchReached.promise;
  assert.equal(f.w.active(1).sourceId,'pending');
  // Observe public behaviour, not how the implementation stores pending work.
  const saving=f.w.save();saving.catch(()=>{});
  await turn();assert.equal(f.writes.length,0);assert.deepEqual(f.calls,[]);
  gate.resolve(legacyResponse(bytes));await f.written.promise;f.writeGate.resolve();await saving;
  const loaded=await P.unpack(f.writes[0],zip);
  assert.equal(loaded.manifest.faces[0].pages[0].sourceId,sourceId);
  assert.deepEqual(loaded.sources.get(sourceId),bytes);assert.deepEqual(f.calls,['dump']);
});

test('source file reading cannot open a modal after the project has changed',async()=>{
  const f=await fixture(),gate=deferred();f.w.init();
  const input=f.element('referenceFile');input.dataset.bid='1';
  input.files=[{name:'delayed.pdf',size:10,type:'application/pdf',arrayBuffer:()=>gate.promise}];
  const loading=input.onchange({target:input});f.w.observe('line reset',{ok:true});
  gate.resolve(new TextEncoder().encode('%PDF-source').buffer);await loading;
  assert.notEqual(f.element('referenceDialog').open,true);assert.equal(f.w.context().sources.size,0);
});

test('applying a source cannot attach it to another project after async face navigation',async()=>{
  const f=await fixture(),gate=deferred();f.w.init();f.source.doc.numPages=1;
  await f.w.openSource(f.source,1);f.env.enterFocus=async()=>{await gate.promise;f.env.oc.edit={bid:1};};
  const applying=f.element('refApply').onclick();await turn();f.w.observe('line reset',{ok:true});
  gate.resolve();await applying;
  assert.equal(f.w.context().groups.size,0);assert.equal(f.w.context().sources.size,0);
  assert.match(f.statuses.at(-1),/目標面已變更|專案已切換/);assert.equal(f.w.busy,false);
});

test('manifest refuses a context switch while legacy source conversion is pending',async()=>{
  const gate=deferred(),f=await fixture({legacyGate:gate});
  f.w.adoptLegacy(1,legacyPage());await f.fetchReached.promise;
  const manifest=f.w.manifest(),failed=assert.rejects(manifest,/專案已切換/);
  failed.catch(()=>{});
  await turn();f.w.observe('line reset',{ok:true});gate.resolve(legacyResponse('old image bytes'));await failed;
  await turn();
  assert.equal(f.w.context().sources.size,0);assert.equal(f.w.context().groups.size,0);
});

test('edits while obtaining the scene or packing prevent a mixed snapshot from reaching the writer',async()=>{
  for (const stage of ['dump','pack','feature-dump','feature-pack']) {
    const feature=stage.startsWith('feature-'),phase=stage.replace('feature-','');
    const gate=deferred(),f=await fixture(phase==='dump'?{dumpGate:gate}:{packGate:gate});
    const saving=f.w.save(),failed=feature?null:assert.rejects(saving,/專案.*變更/);
    await turn();
    if(feature){const before=f.w.getProjectState(),undo=f.w.history.undo.length;
      assert.throws(()=>f.w.setFeatureAttachment('grid-draft',rawGridDraft(),before.contextToken),/目前操作/);
      assert.equal(f.w.getProjectState().revision,before.revision);assert.equal(f.w.history.undo.length,undo);
      gate.resolve({ok:true,text:'boundary 1 outline 0,0 800,0 800,700 0,700\n'});
      f.writeGate.resolve();await saving;assert.equal(f.writes.length,1);continue;
    }
    f.w.calibrated(1,[[0,0],[10,0]],100);
    gate.resolve({ok:true,text:'boundary 1 outline 0,0 800,0 800,700 0,700\n'});
    await failed;assert.equal(f.writes.length,0);assert.equal(f.w.context().dirty,true);assert.equal(f.w.busy,false);
  }
});

async function openFixture(options={}) {
  const f=await fixture(options),requests=[],refreshed=deferred();
  const scene='boundary '+(options.withPDF?1:8)+' outline 0,0 800,0 800,700 0,700\n';
  const bytes=await P.pack(scene,{format:P.FORMAT,projectId:'opened',name:'試用工程',sources:options.withPDF?[f.source.meta]:[],
    faces:options.withPDF?[{bid:1,pages:[P.reference(f.w.active(1))],activePageId:'page-1'}]:[],
    ...(options.featureDraft?{featureAttachments:{schema:P.Features.SCHEMA,records:[P.Features.record('grid-draft',options.featureDraft)]}}:{})},new Map(options.withPDF?[[f.source.meta.id,f.source.bytes]]:[]),zip);
  f.env.curScene={};f.env.resetSceneFocus=()=>{};f.env.markSceneItem=()=>{};f.env.sceneMenuDisplay=name=>name;
  f.env.refreshActive=async()=>{
    if(options.autoLayout)f.w.observe('line canvas-pos boundary 8 60 60',{ok:true});
    refreshed.resolve();
    await options.refreshGate?.promise;
  };
  f.env.fetch=async(url,request)=>{
    requests.push({url,request});assert.ok(['/upload','/upload/prepare','/upload/confirm','/upload/cancel','/scenarios/verify-native'].includes(url));
    return {ok:true,json:async()=>(url==='/upload/prepare'?{ok:true,token:1,capabilities:nativeCapabilities,required_capabilities:[],final_objects:{boundaries:[options.withPDF?1:8],placements:[]}}:{ok:true,path:'opened.scene'})};
  };
  // Execute the formal disposable-verifier adapter. Only this VM transport's
  // native reply is fake; actual native/PDF/UI proof lives in the browser gates.
  f.env.GeometryScenarioSnapshots=require('../geometry-web/scenario-snapshots.js');
  vm.runInNewContext(fs.readFileSync(require.resolve('../geometry-web/scenario-integration.js'),'utf8')+'\nglobalThis.ScenarioIntegration=window.ScenarioIntegration;',f.env);
  return {...f,bytes,requests,refreshed};
}

test('R06_PF_PROFILE_LATE_CONTEXT_REJECT: a delayed native profile cannot confirm a stale project candidate',async()=>{
 for(const switchContext of [true,false]){
  const f=await openFixture(),gate=deferred(),entered=deferred(),old=f.w.context(),original=f.env.fetch;
  const scene='requires engineering-spec/1\nrequires parameters/1\nrequires panel-fill/1\nrequires assembly-timber-generation/1\nrequires assembly-bay-repeat/1\nfinish-surface 1 on boundary 8\n';
  const data={id:1,name:'raw derived repeat',bindingId:1,rule:{id:1,version:1,fingerprint:'a'.repeat(64)},surfaceId:null,layout:'bay-repeat',
   primaries:[1,2].map(key=>({key,at:null,ends:{start:{kind:'timber',id:null},finish:{kind:'timber',id:null}}})),secondaryLines:[{key:1,at:null}],omit:[]};
  const bytes=await P.pack(scene,{projectId:'derived-open',name:'derived',sources:[],faces:[],assemblyDrafts:{schema:P.ASSEMBLY_DRAFT_SCHEMA,records:[{id:'raw-derived',kind:'instance',base_ref:null,data,updated_at:'2026-11-02T00:00:00Z'}]}},new Map(),zip);
  f.env.apiRequest=async command=>{assert.equal(command,'panel-fill-read');entered.resolve();await gate.promise;return {ok:true,revision:0,schema:'panel-fill-native/1',capability:'panel-fill/1',complete:false,supportedRecords:['finish-surface','panel-fill','derived-placement']};};
  f.env.fetch=async(url,request)=>{
   if(url==='/upload/prepare'){f.requests.push({url,request});return {ok:true,json:async()=>({ok:true,token:1,capabilities:nativeCapabilities,native_capabilities:['panel-fill-native/1'],required_capabilities:P.sceneCapabilities(scene),final_scene:scene,final_objects:{boundaries:[8],placements:[]}})};}
   return original(url,request);
  };
  const opening=f.w.importBytes(bytes),rejected=assert.rejects(opening,/目前工程已有變更|原生來源.*變更/,'R06_PF_PROFILE_LATE_CONTEXT_REJECT');
  await entered.promise;
  if(switchContext)f.w.observe('line reset',{ok:true,revision:1});else f.w.observe('line spec changed 1',{ok:true,revision:1});
  const current=f.w.context(),count=f.w.history.undo.length;gate.resolve();await rejected;
  assert.equal(f.w.context(),current);assert.equal(f.w.history.undo.length,count);assert.deepEqual(f.requests.map(r=>r.url),['/upload/prepare','/upload/cancel']);
  if(!switchContext)assert.equal(current,old);
 }
});

// Cross-PR ownership: the scenario reader validates complete leaf projects,
// creating disposable PDF tasks even though it keeps only their saved bytes.
// Execute production archive/reader/transaction code; only native/PDF transports
// remain the explicitly fake VM seams used by this suite.
async function scenarioPDFFixture() {
  const pdf=countedPDF(),f=await openFixture({withPDF:true,pdfLibrary:pdf.library});
  const originalFetch=f.env.fetch,project=await P.unpack(f.bytes,zip);
  f.env.fetch=async(url,request)=>{
    if(url==='/scenarios/verify-native'){
      const candidate=JSON.parse(request.body);
      return {ok:true,json:async()=>({ok:true,capabilities:nativeCapabilities,
        final_objects:{boundaries:[1],placements:[]},objects:[],
        final_scene:candidate.scene,scene_sha256:candidate.manifest.sceneHash})};
    }
    if(url==='/upload/prepare'){
      const response=await originalFetch(url,request),value=await response.json();
      return {ok:response.ok,json:async()=>({...value,final_scene:request.body})};
    }
    return originalFetch(url,request);
  };
  return {...f,pdf,project};
}

test('scenario catalog validation releases disposable PDF leaves without releasing adopted history readers',async()=>{
  for(const rejected of [false,true]){
    const f=await scenarioPDFFixture(),old=f.w.context(),live=f.source.doc;
    const archive=f.env.ScenarioIntegration.create();
    await archive.capture(f.project,{scenarioId:'A',label:'A'});
    await archive.fork('A',{scenarioId:'B',label:'B'});
    const scenarioCatalog=f.env.ScenarioIntegration.exportCatalog(archive);
    const bytes=await P.pack(f.project.scene,{...f.project.manifest,scenarioCatalog},f.project.sources,zip);
    if(rejected){const fetch=f.env.fetch;f.env.fetch=async(url,request)=>{
      if(url==='/upload/prepare')return {ok:true,json:async()=>({ok:false,error:'authored catalog native rejection'})};
      return fetch(url,request);
    };}
    for(let i=1;i<=2;i++){
      if(rejected)await assert.rejects(f.w.importBytes(bytes),/authored catalog native rejection/);
      else await f.w.importBytes(bytes);
      assert.deepEqual(f.pdf.count,{created:3*i,destroyed:(rejected?3:2)*i},
        'each A/B validation task is released; only adopted outer project tasks remain history-owned');
      assert.equal(f.source.doc,live);await live.getPage(1);
    }
    if(rejected){assert.equal(f.w.context(),old);assert.equal(f.w.history.undo.length,0);}
    else{
      const adopted=f.w.context(),source=adopted.sources.get(f.source.meta.id);
      await source.doc.getPage(1);f.w.observe('line undo',{ok:true});
      await f.w.context().sources.get(f.source.meta.id).doc.getPage(1);
      f.w.observe('line redo',{ok:true});assert.equal(f.w.context(),adopted);await source.doc.getPage(1);
      assert.deepEqual(f.pdf.count,{created:6,destroyed:4});
    }
  }
});

test('scenario adoption releases rejected PDF candidates and preserves live and uncertain owners',async()=>{
  for(const outcome of ['late-cancel','rejected','success','cancelled-recovery','committed-recovery']){
    const f=await scenarioPDFFixture(),old=f.w.context(),live=f.source.doc,original=f.env.fetch;
    const extraBytes=new TextEncoder().encode('live A source that is absent from candidate'),extraHash=await P.sha(extraBytes),extraPDF=countedPDF();
    const task=extraPDF.library.getDocument(),extraDoc=await task.promise;
    const extra={meta:{id:extraHash,hash:extraHash,name:'only-A.pdf',type:'application/pdf',size:extraBytes.length,path:'sources/'+extraHash},bytes:extraBytes,doc:extraDoc,documentTask:task};
    old.sources.set(extraHash,extra);
    let verified=false,verifiedChecks=0,terminal=false;
    const verify=f.env.ScenarioIntegration.verifyProject;
    f.env.ScenarioIntegration.verifyProject=async(...args)=>{const result=await verify(...args);verified=true;return result;};
    f.env.fetch=async(url,request)=>{
      if(url==='/upload/confirm'){
        if(outcome==='rejected')return {ok:true,json:async()=>({ok:false,error:'authored adoption rejection'})};
        if(outcome.endsWith('-recovery'))throw Error('authored lost adoption reply');
      }
      if(url==='/upload/cancel'&&outcome.endsWith('-recovery')){
        if(!terminal)return {ok:false};
        return {ok:true,json:async()=>outcome==='cancelled-recovery'?{ok:true,state:'cancelled'}:
          {ok:true,state:'committed',revision:7,path:'adopted.scene',scene_sha256:f.project.manifest.sceneHash}};
      }
      return original(url,request);
    };
    f.env.connectionFailed=()=>{};
    const adopting=f.w.adoptScenario(f.project,()=>{
      // The first post-verifier check is still inside readProjectContext; the
      // second is the adoption caller after it received the detached context.
      if(outcome==='late-cancel'&&verified&&++verifiedChecks===2)throw Error('authored late adoption cancellation');
    });
    if(outcome==='success')await adopting;
    else await assert.rejects(adopting,/authored (?:late adoption cancellation|adoption rejection|lost adoption reply)/);
    if(outcome.endsWith('-recovery')){
      assert.deepEqual(f.pdf.count,{created:1,destroyed:0},'unknown native result retains detached candidate');
      await assert.rejects(f.w.recoverLoad(),/仍無法確認/);
      assert.deepEqual(f.pdf.count,{created:1,destroyed:0});terminal=true;
      if(outcome==='committed-recovery')f.env.api=async()=>({ok:true,text:f.project.scene,revision:7});
      await f.w.recoverLoad();
    }
    const adopted=outcome==='success'||outcome==='committed-recovery';
    assert.deepEqual(f.pdf.count,{created:1,destroyed:adopted?0:1},outcome);
    assert.equal(old.sources.get(extraHash),extra);assert.equal(extra.doc,extraDoc);await extraDoc.getPage(1);
    assert.deepEqual(extraPDF.count,{created:1,destroyed:0},'candidate cleanup cannot destroy the original A reader');
    assert.deepEqual(extra.bytes,extraBytes);assert.equal(f.source.doc,live);await live.getPage(1);
    if(adopted){assert.notEqual(f.w.context(),old);await f.w.context().sources.get(f.source.meta.id).doc.getPage(1);assert.equal(f.w.history.undo.length,1);}
    else{assert.equal(f.w.context(),old);assert.equal(f.w.history.undo.length,0);}
    assert.equal(f.w.busy,false);assert.doesNotThrow(()=>f.w.assertEditable());
  }
});

test('opening owns the busy state from first byte read through rendering and refuses reentry',async()=>{
  const readGate=deferred(),refreshGate=deferred(),afterGate=deferred(),f=await openFixture({refreshGate});
  const opening=f.w.openProject(()=>readGate.promise,'example',()=>afterGate.promise);
  assert.equal(f.w.busy,true);assert.equal(f.element('busyIndicator').hidden,false);
  assert.match(f.statuses.at(-1),/正在讀取/);
  await assert.rejects(()=>f.w.importBytes(f.bytes),/目前的操作/);
  await assert.rejects(()=>f.w.save(),/操作進行中/);
  readGate.resolve(f.bytes);await f.refreshed.promise;
  assert.equal(f.w.busy,true);assert.equal(f.requests.length,2);
  assert.match(f.statuses.at(-1),/整理畫布/);
  refreshGate.resolve();await turn();assert.equal(f.w.busy,true);
  assert.match(f.statuses.at(-1),/開啟工程規格/);
  afterGate.resolve();await opening;
  assert.equal(f.w.busy,false);assert.equal(f.element('busyIndicator').hidden,true);
  assert.equal(f.w.context().dirty,false);assert.equal(f.w.context().saved,true);
  assert.equal(f.w.historyActionLabel('undo'),'開啟專案「試用工程」');
  assert.match(f.statuses.at(-1),/✓ 已開啟/);
  const g=await openFixture({featureDraft:rawGridDraft()}),previous=g.w.context(),oldToken=g.w.getProjectState().contextToken;
  g.w.setFeatureAttachment('grid-draft',{...rawGridDraft(),draftId:'old-draft'},oldToken);
  await g.w.importBytes(g.bytes);
  assert.equal(JSON.stringify(g.w.readFeatureAttachment('grid-draft')),JSON.stringify(rawGridDraft()));
  assert.notEqual(g.w.getProjectState().contextToken,oldToken);assert.equal(g.w.context().dirty,false);
  assert.throws(()=>g.w.setFeatureAttachment('grid-draft',null,oldToken),/上下文/);
  g.w.observe('line undo',{ok:true});assert.equal(g.w.context(),previous);assert.equal(g.w.readFeatureAttachment('grid-draft').draftId,'old-draft');
  const returnedState=JSON.stringify(g.w.getProjectState()),returnedUndo=g.w.history.undo.length;
  assert.notEqual(g.w.getProjectState().contextToken,oldToken);
  assert.throws(()=>g.w.setFeatureAttachment('grid-draft',null,oldToken),/上下文/);
  assert.equal(JSON.stringify(g.w.getProjectState()),returnedState);assert.equal(g.w.history.undo.length,returnedUndo);
  g.w.observe('line redo',{ok:true});assert.equal(JSON.stringify(g.w.readFeatureAttachment('grid-draft')),JSON.stringify(rawGridDraft()));
  const pdf=countedPDF(),h=await openFixture({withPDF:true,pdfLibrary:pdf.library}),before=h.w.context();await h.w.importBytes(h.bytes);
  const adopted=h.w.context(),source=adopted.sources.get(h.source.meta.id);await source.doc.getPage(1);
  h.w.observe('line undo',{ok:true});assert.equal(h.w.context(),before);assert.equal(before.sources.get(h.source.meta.id),h.source);
  h.w.observe('line redo',{ok:true});assert.equal(h.w.context(),adopted);await source.doc.getPage(1);
  assert.deepEqual(pdf.count,{created:1,destroyed:0},'adopted and history-owned documents must survive import finally');
});

test('changes during project reading or its pre-upload dump prevent replacement without swallowing edits',async()=>{
  for(const stage of ['read','dump']) {
    const gate=deferred(),f=await openFixture(stage==='dump'?{dumpGate:gate}:{}),old=f.w.context();
    const opening=f.w.openProject(()=>stage==='read'?gate.promise:f.bytes);
    const rejected=assert.rejects(opening,/目前工程已有變更/);
    await turn();f.w.calibrated(1,[[0,0],[10,0]],100);
    gate.resolve(stage==='read'?f.bytes:{ok:true,text:'previous world'});await rejected;
    assert.equal(f.w.context(),old);assert.equal(old.dirty,true);
    assert.equal(f.requests.length,0);assert.equal(f.w.busy,false);
    assert.equal(f.w.historyActionLabel('undo'),null);
  }
});

test('late native candidate blocks local metadata edits and cancels after external context or revision change',async()=>{
  for(const switchContext of [false,true]) {
    let channel;const f=await openFixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}}}),gate=deferred(),reached=deferred(),old=f.w.context(),fetch=f.env.fetch;
    f.env.connection.session='service-one';
    f.env.fetch=async(url,request)=>{
      const response=await fetch(url,request);
      if(url==='/upload/prepare'){reached.resolve();await gate.promise;}
      return response;
    };
    const opening=f.w.importBytes(f.bytes),rejected=assert.rejects(opening,/目前工程已有變更/);
    await reached.promise;
    if(switchContext)f.w.observe('line reset',{ok:true});
    else {assert.throws(()=>f.w.calibrated(1,[[0,0],[10,0]],100),/載入結果尚未確認/);channel.onmessage({data:{peer:'external-editor',session:'service-one'}});}
    const current=f.w.context(),history=f.w.history.undo.length;
    gate.resolve();await rejected;
    assert.equal(f.w.context(),current);assert.equal(f.w.history.undo.length,history);
    assert.deepEqual(f.requests.map(r=>r.url),['/upload/prepare','/upload/cancel']);
    if(!switchContext){assert.equal(current,old);assert.equal(current.sources.size,1);assert.equal(f.w.active(1).calibration,null);}
    assert.equal(f.w.busy,false);
  }
});

test('missing final native targets cancel without losing source bytes, metadata or undo',async()=>{
  const f=await openFixture(),old=f.w.context(),fetch=f.env.fetch;
  f.env.fetch=async(url,request)=>{
    const response=await fetch(url,request);
    return url==='/upload/prepare'?{ok:true,json:async()=>({ok:true,token:1,capabilities:nativeCapabilities,required_capabilities:[],final_objects:{boundaries:[],placements:[]}})}:response;
  };
  // Keep the transport fixture independent from a scene-text parser.
  const originalUnpack=f.env.GeometryProject.unpack;
  f.env.GeometryProject.unpack=async(...args)=>{const value=await originalUnpack(...args);value.manifest.faceProjections=[{bid:8,placement_id:0,projection:{kind:'space-boundary-plan',view:'top',region:'interior',wallSide:'outside'}}];return value;};
  const undo=f.w.history.undo.length;
  await assert.rejects(()=>f.w.importBytes(f.bytes),/放置不存在/);
  assert.equal(f.w.context(),old);assert.equal(f.w.history.undo.length,undo);
  assert.deepEqual(old.sources.get(f.source.meta.id).bytes,f.source.bytes);
  assert.deepEqual(f.requests.map(r=>r.url),['/upload/prepare','/upload/cancel']);
});

test('scene-only identity requires advertised native support before project confirmation',async()=>{
  for(const supported of [false,true]){
    const f=await openFixture(),old=f.w.context(),project=await P.unpack(f.bytes,zip);
    const epoch=crypto.randomUUID().replaceAll('-','');
    const scene=project.scene+'requires identity-ledger/1\nidentity boundary 8 '+epoch+':1\n';
    const bytes=await P.pack(scene,project.manifest,project.sources,zip);
    const archive=await P.unpack(bytes,zip);
    assert.equal(archive.manifest.format,P.FORMAT);
    assert.equal(Object.hasOwn(archive.manifest,'requiredCapabilities'),false);
    assert.equal(archive.scene,scene);
    const undo=f.w.history.undo.length,state=f.w.getProjectState(),sourceBytes=f.source.bytes.slice(),fetch=f.env.fetch;
    f.env.fetch=async(url,request)=>{
      const response=await fetch(url,request);
      if(url!=='/upload/prepare')return response;
      assert.equal(request.body,scene,'the native reader receives the complete identity scene');
      const candidate=await response.json();
      const capabilities=nativeCapabilities.filter(value=>value!=='identity-ledger/1');
      if(supported)capabilities.push('identity-ledger/1');
      return {...response,json:async()=>({...candidate,capabilities,required_capabilities:['identity-ledger/1'],final_scene:scene})};
    };
    if(supported){
      await f.w.importBytes(bytes);
      assert.notEqual(f.w.context(),old);
      assert.deepEqual(f.requests.filter(r=>r.url.startsWith('/upload/')).map(r=>r.url),['/upload/prepare','/upload/confirm']);
    }else{
      await assert.rejects(()=>f.w.importBytes(bytes),/目前服務不支援此專案所需/);
      assert.equal(f.w.context(),old);
      assert.equal(f.w.history.undo.length,undo);
      const after=f.w.getProjectState();
      for(const key of ['dirty','dirtyReason','saved','downloaded'])assert.equal(after[key],state[key]);
      assert.deepEqual(old.sources.get(f.source.meta.id).bytes,sourceBytes);
      assert.deepEqual(f.requests.filter(r=>r.url.startsWith('/upload/')).map(r=>r.url),['/upload/prepare','/upload/cancel']);
      assert.equal(f.requests.filter(r=>r.url==='/upload/confirm').length,0);
    }
    assert.equal(f.w.busy,false);
  }
});

test('late confirm rejects local metadata edits and preserves externally invalidated context without import history',async()=>{
  let channel;const f=await openFixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}}}),gate=deferred(),entered=deferred(),fetch=f.env.fetch;
  f.env.connection.session='service-one';
  f.env.fetch=async(url,request)=>{
    const response=await fetch(url,request);
    if(url==='/upload/confirm'){entered.resolve();await gate.promise;}
    return response;
  };
  const opening=f.w.importBytes(f.bytes),rejected=assert.rejects(opening,/載入結果晚到/);
  await entered.promise;assert.throws(()=>f.w.calibrated(1,[[0,0],[10,0]],100),/載入結果尚未確認/);
  channel.onmessage({data:{peer:'external-editor',session:'service-one'}});
  const current=f.w.context(),count=f.w.history.undo.length;
  gate.resolve();await rejected;
  assert.equal(f.w.context(),current);assert.equal(f.w.history.undo.length,count);
  assert.equal(f.w.active(1).calibration,null);
});

test('native prepare blocks direct scene upload reentry until its commit finishes',async()=>{
  const f=await openFixture(),gate=deferred(),entered=deferred(),fetch=f.env.fetch;
  f.env.fetch=async(url,request)=>{
    const response=await fetch(url,request);
    if(url==='/upload/prepare'){entered.resolve();await gate.promise;}
    return response;
  };
  const opening=f.w.importBytes(f.bytes);await entered.promise;
  await assert.rejects(()=>f.w.uploadScene('reset\n'),/上一筆場景載入/);
  gate.resolve();await opening;
  assert.deepEqual(f.requests.map(r=>r.url),['/upload/prepare','/upload/confirm']);
});

test('retry cancels the token before a delayed confirm can mutate old or identical Worlds',async()=>{
  for(const identical of [false,true]){
    const f=await openFixture(),old=f.w.context(),before=JSON.stringify(f.w.history),original=f.env.fetch;
    let cancelled=false,committed=false,delivery;
    if(identical)f.env.api=async()=>({ok:true,text:'boundary 8 outline 0,0 800,0 800,700 0,700\n'});
    f.env.connectionFailed=()=>{f.env.connection.phase='error';};
    f.env.fetch=async(url,request)=>{
      if(url==='/upload/confirm'){
        delivery=()=>{if(!cancelled)committed=true;return {ok:!cancelled};};
        throw Error('delayed real delivery');
      }
      if(url==='/upload/cancel'){cancelled=true;return {ok:true,json:async()=>({ok:true,state:'cancelled'})};}
      return original(url,request);
    };
    await assert.rejects(()=>f.w.importBytes(f.bytes),/delayed real delivery/);
    await f.w.recoverLoad();assert.equal(delivery().ok,false);assert.equal(committed,false);
    assert.equal(f.w.context(),old);assert.equal(JSON.stringify(f.w.history),before);
    assert.equal(f.w.context().sources.get(f.source.meta.id),f.source);
  }
  const pdf=countedPDF(),f=await openFixture({withPDF:true,pdfLibrary:pdf.library}),old=f.w.context(),original=f.env.fetch;let unavailable=true;
  f.env.connectionFailed=()=>{};f.env.fetch=async(url,request)=>{
    if(url==='/upload/confirm')throw Error('lost PDF commit reply');
    if(url==='/upload/cancel')return unavailable?{ok:false}:{ok:true,json:async()=>({ok:true,state:'cancelled'})};
    return original(url,request);
  };
  await assert.rejects(f.w.importBytes(f.bytes),/lost PDF commit reply/);assert.deepEqual(pdf.count,{created:1,destroyed:0});
  await assert.rejects(f.w.recoverLoad(),/仍無法確認/);assert.deepEqual(pdf.count,{created:1,destroyed:0},'unknown native outcome retains its candidate');
  unavailable=false;await f.w.recoverLoad();assert.equal(f.w.context(),old);assert.deepEqual(pdf.count,{created:1,destroyed:1});await f.source.doc.getPage(1);
});

test('retry uses the committed receipt for lost replies and refuses a later different World',async()=>{
  for(const changed of [false,true,'ABA']){
    const f=await openFixture(),old=f.w.context(),original=f.env.fetch;
    const committed='boundary 8 outline 0,0 800,0 800,700 0,700\n',hash=await P.sha(new TextEncoder().encode(committed));
    f.env.connectionFailed=()=>{f.env.connection.phase='error';};
    f.env.fetch=async(url,request)=>{
      if(url==='/upload/confirm'){f.env.api=async()=>({ok:true,text:changed===true?'reset\n':committed,revision:changed==='ABA'?9:7});throw Error('lost committed reply');}
      if(url==='/upload/cancel')return {ok:true,json:async()=>({ok:true,state:'committed',revision:7,path:'committed.scene',scene_sha256:hash})};
      return original(url,request);
    };
    await assert.rejects(()=>f.w.importBytes(f.bytes),/lost committed reply/);
    if(changed){await assert.rejects(()=>f.w.recoverLoad(),/已有其他變更/);assert.equal(f.w.context(),old);}
    else{await f.w.recoverLoad();assert.equal(f.w.context().id,'opened');assert.equal(f.w.history.undo.length,1);}
  }
  const pdf=countedPDF(),f=await openFixture({withPDF:true,pdfLibrary:pdf.library}),original=f.env.fetch;
  const scene=(await P.unpack(f.bytes,zip)).scene,hash=await P.sha(new TextEncoder().encode(scene));f.env.connectionFailed=()=>{};
  f.env.fetch=async(url,request)=>{
    if(url==='/upload/confirm'){f.env.api=async()=>({ok:true,text:scene,revision:7});throw Error('lost committed PDF reply');}
    if(url==='/upload/cancel')return {ok:true,json:async()=>({ok:true,state:'committed',revision:7,path:'committed.scene',scene_sha256:hash})};
    return original(url,request);
  };
  await assert.rejects(f.w.importBytes(f.bytes),/lost committed PDF reply/);await f.w.recoverLoad();
  assert.equal(f.w.context().id,'opened');assert.equal(f.w.history.undo.length,1);await f.w.context().sources.get(f.source.meta.id).doc.getPage(1);
  assert.deepEqual(pdf.count,{created:1,destroyed:0},'committed recovery transfers PDF ownership before candidate cleanup');
});

nodeTest('real native HTTP committed ABA keeps the old project bytes references and undo',{
  timeout:20000,skip:!process.env.GEOMETRY_TEST_BRIDGE
},async()=>{
  const {spawn}=require('node:child_process'),net=require('node:net'),os=require('node:os'),path=require('node:path'),{once}=require('node:events');
  const listener=net.createServer();await new Promise(resolve=>listener.listen(0,'127.0.0.1',resolve));
  const port=listener.address().port;await new Promise(resolve=>listener.close(resolve));
  const directory=fs.mkdtempSync(path.join(os.tmpdir(),'geometry-import-http-')),root=path.resolve(__dirname,'..'),base='http://127.0.0.1:'+port;
  const child=spawn(process.env.PYTHON || 'python',[path.join(root,'geometry-web','serve.py'),String(port)],{
    cwd:root,env:{...process.env,GEOMETRY_BRIDGE:process.env.GEOMETRY_TEST_BRIDGE,GEOMETRY_FEEDBACK_DIR:directory},stdio:['ignore','pipe','pipe']
  });let failure='';child.stdout.on('data',()=>{});child.stderr.on('data',bytes=>{failure+=bytes;});
  const closed=once(child,'close'),ownedPaths=[];
  const post=async(route,body)=>{const response=await fetch(base+route,{method:'POST',body:typeof body==='string'?body:JSON.stringify(body)});assert.equal(response.status,200);return response.json();};
  try{
    let ready=false;
    for(let i=0;i<100&&!ready;i++){
      try{ready=(await fetch(base+'/runtime')).ok;}catch(_){}
      if(!ready){if(child.exitCode!==null)throw Error(failure||'Native HTTP service exited');await new Promise(resolve=>setTimeout(resolve,20));}
    }
    assert.equal(ready,true,failure||'Native HTTP service did not start');
    const initial=await post('/upload','boundary 1 outline 0,0 800,0 800,700 0,700\n');assert.equal(initial.ok,true);ownedPaths.push(initial.path);
    const f=await openFixture(),old=f.w.context(),oldHistory=JSON.stringify(f.w.history),oldGroups=JSON.stringify([...old.groups]);
    const bytes=f.source.bytes.slice();let committed;
    f.env.api=command=>post('/api',{cmd:command});f.env.connectionFailed=()=>{f.env.connection.phase='error';};
    f.env.fetch=async(url,request)=>{
      const response=await fetch(base+url,request);
      if(url==='/upload/confirm'){committed=await response.json();ownedPaths.push(committed.path);throw Error('Lost real committed HTTP reply');}
      return response;
    };
    await assert.rejects(()=>f.w.importBytes(f.bytes),/Lost real committed HTTP reply/);
    assert.equal(committed.ok,true);assert.equal(committed.state,'committed');
    const afterCommit=await post('/api',{cmd:'dump'});assert.equal(afterCommit.revision,committed.revision);
    assert.equal((await post('/api',{cmd:'line spec IMPORT_RECOVERY_ABA 27'})).ok,true);
    assert.equal((await post('/api',{cmd:'line undo'})).ok,true);
    const afterABA=await post('/api',{cmd:'dump'});
    assert.equal(afterABA.text,afterCommit.text);assert.notEqual(afterABA.revision,committed.revision);
    await assert.rejects(()=>f.w.recoverLoad(),/已有其他變更/);
    assert.equal(f.w.context(),old);assert.equal(JSON.stringify(f.w.history),oldHistory);assert.equal(JSON.stringify([...old.groups]),oldGroups);
    assert.equal(old.sources.get(f.source.meta.id),f.source);assert.deepEqual(f.source.bytes,bytes);
    assert.equal(f.env.connection.phase,'error');assert.equal((await post('/api',{cmd:'dump'})).text,afterABA.text);
  }finally{
    child.kill();await closed;
    for(const filename of ownedPaths)if(filename)fs.rmSync(filename,{force:true});
    fs.rmSync(directory,{recursive:true,force:true});
  }
});

test('failed reading or unpacking releases busy state and leaves the existing project untouched',async()=>{
  for(const failRead of [true,false]) {
    const f=await openFixture(),old=f.w.context();
    await assert.rejects(()=>f.w.openProject(()=>{
      if(failRead)throw new Error('read failed');return new Uint8Array([1,2,3]);
    }));
    assert.equal(f.w.context(),old);assert.equal(f.requests.length,0);
    assert.equal(f.w.busy,false);assert.equal(f.element('busyIndicator').hidden,true);
    assert.match(f.statuses.at(-1),/未能完成/);
  }
});

test('automatic layout during open explains the real unsaved change; later user changes clear that explanation',async()=>{
  const f=await openFixture({autoLayout:true});
  await f.w.importBytes(f.bytes);
  assert.equal(f.w.context().dirty,true);
  assert.match(f.w.context().dirtyReason,/畫布已自動排版/);
  assert.match(f.statuses.at(-1),/請保存以保留排列/);
  f.w.observe('line canvas-pos boundary 8 100 150',{ok:true});
  assert.equal(f.w.context().dirty,true);assert.equal(f.w.context().dirtyReason,'');
});

test('example provenance does not pretend a user file exists or mark unchanged data dirty',async()=>{
  const f=await openFixture();await f.w.openProject(()=>f.bytes,'example.gcanvas',null,{source:'example'});
  assert.equal(f.w.context().dirty,false);assert.equal(f.w.context().saved,false);
  const info=f.w.getProjectInfo();assert.equal(info.sourceKind,'example');assert.match(info.statusText,/範例已載入.*尚未另存/);
  assert.equal(info.lastSavedAt,null);assert.equal(info.lastDownloadAt,null);assert.ok(info.openedAt);
  assert.match(info.undoLabel,/開啟專案/);
});

test('file opening does not invent a save time and successful writer close records one',async()=>{
  const gate=deferred(),f=await openFixture({closeGate:gate});await f.w.importBytes(f.bytes,'mine.gcanvas');
  assert.equal(f.w.getProjectInfo().sourceKind,'file');assert.equal(f.w.getProjectInfo().lastSavedAt,null);
  const saving=f.w.save();await f.written.promise;f.writeGate.resolve();await f.closing.promise;
  assert.equal(f.w.getProjectInfo().lastSavedAt,null);gate.resolve();await saving;
  assert.ok(Number.isFinite(Date.parse(f.w.getProjectInfo().lastSavedAt)));assert.equal(f.w.getProjectInfo().lastDownloadAt,null);
});

test('download mode records generation separately from a confirmed disk write',async()=>{
  const f=await openFixture();await f.w.importBytes(f.bytes);
  f.env.window.showSaveFilePicker=null;f.env.URL={createObjectURL:()=> 'blob:test',revokeObjectURL(){}};f.env.setTimeout=()=>1;
  await f.w.save();const info=f.w.getProjectInfo();
  assert.equal(info.lastSavedAt,null);assert.ok(info.lastDownloadAt);assert.match(info.statusText,/已產生下載/);
});

test('new project and clear contents have distinct identities and undo restores full context',async()=>{
  for(const keep of [false,true]) {
    const f=await openFixture(),before=f.w.context();before.name='原工程';before.dirty=true;
    f.w.setFeatureAttachment('grid-draft',rawGridDraft(),f.w.getProjectState().contextToken);
    const prompts=[];f.env.window.confirm=text=>{prompts.push(text);return true;};
    assert.equal(await (keep?f.w.clearContents():f.w.newProject()),true);
    const next=f.w.context();assert.notEqual(next,before);assert.equal(next.sources.size,0);assert.equal(next.groups.size,0);assert.equal(next.models.length,0);
    assert.equal(f.w.readFeatureAttachment('grid-draft'),null);
    assert.equal(next.id===before.id,keep);assert.equal(next.name,keep?'原工程':'未命名專案');assert.equal(next.dirty,keep);
    assert.equal(f.requests[0].request.body,'reset\n');assert.match(prompts[0],keep?/保留專案名稱/:/新的專案識別/);
    assert.match(f.w.historyActionLabel('undo'),keep?/清空/:/新專案/);
    f.w.observe('line undo',{ok:true});assert.equal(f.w.context(),before);assert.equal(f.w.context().sources.size,1);
    assert.equal(JSON.stringify(f.w.readFeatureAttachment('grid-draft')),JSON.stringify(rawGridDraft()));
  }
});

test('cancelled empty-project action preserves context and sends no world mutation',async()=>{
  const f=await openFixture(),before=f.w.context();assert.equal(await f.w.newProject(),false);assert.equal(f.w.context(),before);assert.equal(f.requests.length,0);
});

test('undoing clear restores saved content and timestamps but expires the prior download status',async()=>{
  const f=await openFixture(),c=f.w.context();f.env.window.confirm=()=>true;
  c.saved=true;c.downloaded=true;c.dirty=true;
  c.provenance.lastSavedAt='2026-09-29T01:00:00.000Z';c.provenance.lastDownloadAt='2026-09-29T01:01:00.000Z';
  const before=await f.w.manifest(),provenance={...c.provenance},sourceBytes=[...c.sources].map(([id,s])=>[id,s.bytes.slice()]);
  await f.w.clearContents();f.w.observe('line undo',{ok:true});
  assert.equal(f.w.context(),c);assert.deepEqual(await f.w.manifest(),before);assert.deepEqual(JSON.parse(JSON.stringify(c.provenance)),provenance);
  for(const [id,bytes] of sourceBytes)assert.deepEqual(c.sources.get(id).bytes,bytes);
  assert.equal(c.downloaded,false);assert.equal(c.dirty,true);assert.equal(c.saved,true);
  assert.match(f.w.getProjectInfo().statusText,/有未保存的變更/);assert.equal(f.w.getProjectInfo().lastDownloadAt,provenance.lastDownloadAt);
});

function recoveryEnvironment(f,{records=new Map(),tab='tab-one',locked=true,writeError=false}={}) {
  const store={count:key=>({result:records.has(key)?1:0}),get:key=>{const request={result:records.get(key)};return request;},put:(value,key)=>{if(writeError)throw new Error('quota exceeded');records.set(key,structuredClone(value));return {};}};
  const db={transaction(){const tx={objectStore:()=>store};setImmediate(()=>tx.oncomplete?.());return tx;}};
  f.env.indexedDB={open(){const request={result:db};setImmediate(()=>request.onsuccess());return request;}};
  f.env.navigator={locks:{request:async(name,_options,callback)=>callback((typeof locked==='function'?locked(name):locked)?{}:null)}};
  f.env.window.sessionStorage={getItem:()=>tab,setItem(){}};
  f.env.setTimeout=()=>1;f.env.clearTimeout=()=>{};f.env.connection.session='service-one';
  return records;
}

async function recoveryRecord(f,scene) {
  return {version:1,session:'service-one',sceneHash:await P.sha(new TextEncoder().encode(scene)),bytes:f.bytes,
    project:{dirty:true,saved:false,downloaded:false,provenance:{kind:'example',label:'內建範例',openedAt:'2026-09-29T00:00:00Z',lastSavedAt:null,lastDownloadAt:null}}};
}

test('matching reload restores complete project context without uploading or inventing undo',async()=>{
  const f=await openFixture(),loaded=await P.unpack(f.bytes,zip),record=await recoveryRecord(f,loaded.scene);
  const commands=[],records=recoveryEnvironment(f,{records:new Map([['tab-one',record]])});f.env.api=async command=>{commands.push(command);return {ok:true,text:loaded.scene};};
  assert.equal((await f.w.restoreSession()).state,'restored');assert.deepEqual(f.requests.map(r=>r.url),['/scenarios/verify-native']);
  assert.deepEqual(commands,['dump-deidentified','dump-deidentified','dump']);
  assert.equal(f.w.context().id,'opened');assert.equal(f.w.context().name,'試用工程');assert.equal(f.w.context().dirty,true);
  assert.equal(f.w.getProjectInfo().sourceKind,'example');assert.equal(f.w.getProjectInfo().undoLabel,null);
  assert.match(f.w.getProjectInfo().historyNote,/較早/);
  await f.w.persistSession();assert.equal(records.get('tab-one').sceneHash,record.sceneHash);
  assert.equal((await P.unpack(records.get('tab-one').bytes,zip)).manifest.projectId,'opened');
  for(const invalidProvenance of [false,true]){
    const pdf=countedPDF(),g=await openFixture({withPDF:true,pdfLibrary:pdf.library}),old=g.w.context(),scene=(await P.unpack(g.bytes,zip)).scene;
    const record=await recoveryRecord(g,scene);if(invalidProvenance)record.project.provenance={kind:'unrecognized'};
    recoveryEnvironment(g,{records:new Map([['tab-one',record]])});g.env.api=async()=>({ok:true,text:scene});
    assert.equal((await g.w.restoreSession()).state,invalidProvenance?'unavailable':'restored');
    assert.deepEqual(pdf.count,{created:1,destroyed:invalidProvenance?1:0});
    if(invalidProvenance){assert.equal(g.w.context(),old);await g.source.doc.getPage(1);}
    else{assert.equal(g.w.context().id,'opened');await g.w.context().sources.get(g.source.meta.id).doc.getPage(1);assert.equal(g.w.history.undo.length,0);}
  }
});

test('reload refuses different server or geometry and preserves the original backup',async()=>{
  for(const mismatch of ['session','scene']) {
    const f=await openFixture(),loaded=await P.unpack(f.bytes,zip),record=await recoveryRecord(f,loaded.scene),before=f.w.context();
    if(mismatch==='session')record.session='other-service';
    const commands=[],records=recoveryEnvironment(f,{records:new Map([['tab-one',record]])});
    f.env.api=async command=>{commands.push(command);return {ok:true,text:mismatch==='scene'?'boundary 55 outline 0,0 1,0 1,1\n':loaded.scene};};
    assert.equal((await f.w.restoreSession()).state,'mismatch');assert.equal(f.w.context(),before);assert.equal(f.requests.length,0);
    assert.deepEqual(commands,mismatch==='scene'?['dump-deidentified']:[]);
    await f.w.persistSession();assert.equal(records.get('tab-one'),record);
  }
});

test('duplicate-tab lock, denied storage and write failure never report restored or saved',async()=>{
  for(const mode of ['lock','storage','quota']) {
    const f=await openFixture();recoveryEnvironment(f,{locked:mode!=='lock',writeError:mode==='quota'});
    if(mode==='storage')Object.defineProperty(f.env.window,'sessionStorage',{get(){throw new Error('storage denied');}});
    const state=await f.w.restoreSession();assert.equal(state.state,mode==='quota'?'empty':mode==='lock'?'readonly':'unavailable');
    if(mode==='quota'){await f.w.persistSession();assert.equal(f.w.getProjectInfo().recovery.state,'unavailable');}
    assert.equal(f.requests.length,0);assert.equal(f.w.getProjectInfo().lastSavedAt,null);
  }
});

test('another tab invalidates saving, metadata editing and local undo until explicit project replacement',async()=>{
  let channel;const f=await openFixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}}});f.env.connection.session='service-one';
  channel.onmessage({data:{peer:'other-tab',session:'service-one'}});
  assert.equal(f.w.getProjectInfo().editingBlocked,true);assert.equal(f.w.getProjectInfo().recovery.state,'external');
  assert.throws(()=>f.w.assertEditable(),/另一個分頁/);await assert.rejects(()=>f.w.exportBytes(),/另一個分頁/);
  await assert.rejects(()=>f.w.save(),/另一個分頁/);assert.throws(()=>f.w.tryLocalHistory('line undo'),/另一個分頁/);
  assert.throws(()=>f.w.setEngineeringDraft({}),/另一個分頁/);assert.equal(f.writes.length,0);
  assert.throws(()=>f.w.setFeatureAttachment('grid-draft',rawGridDraft(),f.w.getProjectState().contextToken),/另一個分頁/);
  await f.w.importBytes(f.bytes);assert.equal(f.w.getProjectInfo().editingBlocked,false);f.w.assertEditable();
  f.w.observe('line undo',{ok:true});assert.equal(f.w.context().sources.size,0);assert.equal(f.w.context().groups.size,0);
  assert.equal(f.w.getProjectInfo().sourceKind,'server');assert.equal(f.w.history.undo.length,0);
});

test('external mutation during final reload fingerprint cannot commit the earlier local context',async()=>{
  let channel,finalFingerprint=false;const reached=deferred(),gate=deferred();
  const f=await openFixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}},projectOverride:{sha:async bytes=>{
    if(finalFingerprint){reached.resolve();await gate.promise;}return P.sha(bytes);
  }}}),loaded=await P.unpack(f.bytes,zip),record=await recoveryRecord(f,loaded.scene),before=f.w.context();
  recoveryEnvironment(f,{records:new Map([['tab-one',record]])});f.env.api=async command=>{
    assert.ok(command==='dump'||command==='dump-deidentified','Unexpected API command: '+command);
    if(command==='dump')finalFingerprint=true;return {ok:true,text:loaded.scene};
  };
  const restoring=f.w.restoreSession();await reached.promise;
  channel.onmessage({data:{peer:'other-tab',session:'service-one'}});gate.resolve();
  assert.equal((await restoring).state,'external');assert.equal(f.w.context(),before);assert.deepEqual(f.requests.map(r=>r.url),['/scenarios/verify-native']);
  assert.equal(f.w.getProjectInfo().editingBlocked,true);
});

test('service editing lease rejects every replacement and can be acquired only by explicit retry',async()=>{
  const f=await openFixture();recoveryEnvironment(f,{locked:false});f.env.window.confirm=()=>true;
  assert.equal((await f.w.restoreSession()).state,'readonly');assert.equal(f.w.getProjectInfo().editingBlocked,true);
  assert.match(f.w.getProjectInfo().statusText,/唯讀/);
  for(const task of [()=>f.w.newProject(),()=>f.w.clearContents(),()=>f.w.importBytes(f.bytes),()=>f.w.uploadScene('reset\n'),()=>f.w.save()])await assert.rejects(task,/僅供查看/);
  assert.equal(f.requests.length,0);assert.equal(f.writes.length,0);
  f.env.navigator.locks.request=async(_name,_options,callback)=>callback({});
  assert.equal((await f.w.restoreSession()).state,'readonly');
  assert.equal((await f.w.retryRecovery()).state,'empty');assert.equal(f.w.getProjectInfo().editingBlocked,false);
  assert.equal(await f.w.newProject(),true);assert.equal(f.requests.length,1);
});

test('backup-key lock conflict never loads another tabs attachments despite owning the service lease',async()=>{
  const f=await openFixture(),before=f.w.context();
  recoveryEnvironment(f,{locked:name=>name.startsWith('geometry-canvas-service-editor-')});
  assert.equal((await f.w.restoreSession()).state,'unavailable');assert.equal(f.w.context(),before);assert.equal(f.requests.length,0);
  assert.match(f.w.getProjectInfo().recovery.message,/另一個分頁.*恢復資料/);
});

test('owner edits keep a reader retryable and takeover discards unproven metadata before editing',async()=>{
  let channel;const f=await openFixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}}});
  const stale=f.w.context();stale.name='不可沿用的舊專案';assert.equal(stale.sources.size,1);
  recoveryEnvironment(f,{locked:false});assert.equal((await f.w.restoreSession()).state,'readonly');
  for(let n=0;n<2;n++)channel.onmessage({data:{peer:'editing-tab',session:'service-one'}});
  assert.equal(f.w.getProjectInfo().recovery.state,'readonly');assert.equal(f.w.getProjectInfo().editingBlocked,true);
  assert.match(f.w.getProjectInfo().recovery.message,/重新連接此工作/);assert.throws(()=>f.w.assertEditable(),/僅供查看/);
  f.env.navigator.locks.request=async(_name,_options,callback)=>callback({});
  assert.equal((await f.w.retryRecovery()).state,'empty');assert.equal(f.w.getProjectInfo().editingBlocked,false);f.w.assertEditable();
  assert.notEqual(f.w.context(),stale);assert.equal(f.w.context().name,'未命名專案');assert.equal(f.w.getProjectInfo().sourceKind,'server');
  assert.equal(f.w.context().sources.size,0);assert.equal(f.w.context().groups.size,0);assert.equal(f.w.history.undo.length,0);assert.equal(f.requests.length,0);
});

test('readonly project rename is rejected before prompting or changing local identity',async()=>{
  const f=await openFixture();recoveryEnvironment(f,{locked:false});await f.w.restoreSession();
  let prompts=0;f.env.prompt=()=>{prompts++;return '不可改名';};f.w.init();
  const before=f.w.context().name;await f.element('btnProjectName').onclick();
  assert.equal(prompts,0);assert.equal(f.w.context().name,before);assert.match(f.statuses.at(-1),/僅供查看/);
});

test('readonly reference mutation APIs preserve all page metadata and do not open the file picker',async()=>{
  const f=await openFixture();recoveryEnvironment(f,{locked:false});await f.w.restoreSession();
  const before=JSON.stringify(await f.w.manifest()),page={...f.w.active(1),id:'page-extra'},legacy=legacyPage();let picked=0;
  f.element('referenceFile').click=()=>picked++;
  for(const task of [()=>f.w.chooseFile(1),()=>f.w.addPage(1,page),()=>f.w.adoptLegacy(1,legacy),()=>f.w.calibrated(1,[[0,0],[2,0]],200),()=>f.w.changed(1,true),()=>f.w.remove(1),()=>f.w.group(55,true)])assert.throws(task,/僅供查看/);
  await assert.rejects(()=>f.w.selectPage(1,'page-2'),/僅供查看/);
  assert.equal(JSON.stringify(await f.w.manifest()),before);assert.equal(legacy.id,undefined);assert.equal(picked,0);
});

test('reference records and review UI reject readonly writes while the owning page can edit them',async()=>{
  for(const writable of [false,true]) {
    const f=await openFixture(),p=f.w.active(1);p.reviewRequired=true;
    p.calibration={points:[[0,0],[10,0]],distanceMm:100,inputValue:100,inputUnit:'mm'};
    f.env.oc.bmap[1]=[{verts:[[0,0],[800,0],[800,700],[0,700]],fixity:[1,1,1,1]}];
    p.records=[{id:'old-note',label:'原紀錄',value:100,unit:'mm',location:'舊位置',datum:''}];
    recoveryEnvironment(f,{locked:writable});await f.w.restoreSession();
    const controls=new Map(),handlers=new Map();
    const control=selector=>{if(!controls.has(selector))controls.set(selector,{value:'',dataset:{refRemoveRecord:'old-note'},addEventListener:(_type,fn)=>handlers.set(selector,fn)});return controls.get(selector);};
    const pane={querySelector:control,querySelectorAll:()=>[control('remove-note')]};
    control('#refRecordLabel').value='新紀錄';control('#refRecordValue').value='250';control('#refRecordUnit').value='mm';
    f.w.bindPane(pane,1);const before=JSON.stringify(await f.w.manifest());
    await handlers.get('#refConfirmChecked')();await handlers.get('#refRecordAdd')();await handlers.get('remove-note')();
    if(!writable){assert.equal(JSON.stringify(await f.w.manifest()),before);assert.match(f.statuses.at(-1),/僅供查看/);}
    else {assert.equal(p.reviewRequired,false);assert.equal(p.records.length,1);assert.equal(p.records[0].label,'新紀錄');assert.equal(p.records[0].value,250);}
  }
});

test('source attachment rechecks edit ownership after navigation before writing an existing face',async()=>{
  let channel;const f=await fixture({BroadcastChannel:class{constructor(){channel=this;}postMessage(){}}}),gate=deferred();
  f.env.connection.session='service-one';f.w.init();f.source.doc.numPages=1;await f.w.openSource(f.source,1);
  const before=JSON.stringify(await f.w.manifest());
  f.env.enterFocus=async()=>{await gate.promise;f.env.oc.edit={bid:1};};
  const applying=f.element('refApply').onclick();await turn();channel.onmessage({data:{peer:'external-editor',session:'service-one'}});gate.resolve();await applying;
  assert.equal(JSON.stringify(await f.w.manifest()),before);assert.match(f.statuses.at(-1),/另一個分頁/);assert.equal(f.w.busy,false);assert.equal(f.element('refApply').disabled,true);
});

test('outline completion belongs to source page, calibration, transform and exact geometry; opacity is irrelevant',async()=>{
  const f=await fixture(),p=f.w.active(1),loops=[{verts:[[0,0],[800,0],[800,700],[0,700]],fixity:[1,1,1,1]}];
  f.env.oc.bmap[1]=loops;
  assert.equal(f.w.reconstructionState(1),'unreviewed');
  assert.throws(()=>f.w.markReconstructionReviewed(1),/校準/);
  f.w.calibrated(1,[[0,0],[10,0]],100);
  f.w.markReconstructionReviewed(1);assert.equal(f.w.reconstructionState(1),'confirmed');
  p.opacity=.2;p.locked=true;assert.equal(f.w.reconstructionState(1),'confirmed');
  p.x=1;assert.equal(f.w.reconstructionState(1),'recheck');p.x=0;
  loops[0].verts[1][0]=801;assert.equal(f.w.reconstructionState(1),'recheck');loops[0].verts[1][0]=800;
  await f.w.selectPage(1,'page-2');assert.equal(f.w.reconstructionState(1),'unreviewed');
  await f.w.selectPage(1,'page-1');assert.equal(f.w.reconstructionState(1),'confirmed');
  p.mmPerPx=20;f.w.calibrated(1,[[0,0],[10,0]],200);
  assert.equal(f.w.reconstructionState(1),'recheck');assert.equal(loops[0].verts[1][0],800);
});

test('review receipts undo with core changes and local review without inheriting reused face ids',async()=>{
  const f=await fixture();f.env.oc.bmap[1]=[{verts:[[0,0],[800,0],[800,700],[0,700]],fixity:[1,1,1,1]}];
  f.w.calibrated(1,[[0,0],[10,0]],100);f.w.markReconstructionReviewed(1);
  f.w.observe('line undo',{ok:true});assert.equal(f.w.reconstructionState(1),'unreviewed');
  f.w.observe('line redo',{ok:true});assert.equal(f.w.reconstructionState(1),'confirmed');
  f.w.observe('line boundary 1 outline 0,0 800,0 800,700 0,700',{ok:true});
  f.w.markReconstructionReviewed(1,{local:false,method:'pdf-vector'});
  f.w.observe('line undo',{ok:true});assert.equal(f.w.reconstructionState(1),'confirmed');
  assert.equal(f.w.context().reconstructionReviews.values().next().value.method,'manual');
  f.w.observe('line redo',{ok:true});assert.equal(f.w.context().reconstructionReviews.values().next().value.method,'pdf-vector');
  f.w.observe('line delete boundary 1',{ok:true});f.w.observe('line boundary 1 outline 0,0 800,0 800,700 0,700',{ok:true});
  assert.equal(f.w.reconstructionState(1),'unreviewed');
});

// Only HTTP timing is faked; these exercise the actual common metadata/history adapter.
// 2026-10-13 scope ruling: under ten CPU0 competitors these finite catalog /
// JSON/hash cases took up to 14.2s (instrumented); 25s includes >50% margin.
// The caller-mutation race below retains its original five-second budget.
const caseTest=(name,fn)=>nodeTest(name,{timeout:25000},fn);
const caseData=()=>({schema:P.Features.CASE_SCHEMA,definitions:JSON.parse(require('node:child_process').execFileSync('python',['-c',"import sys,json;sys.path.insert(0,'geometry-core');from rule_cases.catalog import cases;print(json.dumps(cases()))"],{cwd:require('node:path').resolve(__dirname,'..'),encoding:'utf8',timeout:20000})),receipts:[]});
const caseResponse=data=>({ok:true,json:async()=>({ok:true,data,trust:'historical-unverified'})});
caseTest('formal cases detached prepare commits one common metadata history and true Undo/Redo',async()=>{
  const data=caseData(),f=await fixture({casePrepare:()=>caseResponse(data)}),W=f.w,token=W.getProjectState().contextToken,before=W.history.undo.length;
  assert.throws(()=>W.setFeatureAttachment(P.Features.CASE_KIND,data,token),/隔離資料驗證/);
  const prepared=await W.prepareFeatureAttachment(P.Features.CASE_KIND,data,token);
  assert.equal(W.history.undo.length,before);assert.equal(W.readFeatureAttachment(P.Features.CASE_KIND),null);
  assert.equal(W.commitPreparedFeatureAttachment(prepared),true);assert.equal(W.history.undo.length,before+1);assert.equal(W.getProjectState().dirty,true);
  assert.match(W.history.actionLabel('undo'),/規則案例/);assert.equal(f.calls.length,0);
  W.tryLocalHistory('line undo');assert.equal(W.readFeatureAttachment(P.Features.CASE_KIND),null);
  W.tryLocalHistory('line redo');assert.equal(JSON.stringify(W.readFeatureAttachment(P.Features.CASE_KIND)),JSON.stringify(data));
  assert.throws(()=>W.commitPreparedFeatureAttachment(prepared),/取消或提交/);
});
caseTest('formal cases cancellation or native operation after detached response produces zero writes',async()=>{
  for(const change of ['cancel','native','metadata']){const data=caseData(),gate=deferred(),reached=deferred(),f=await fixture({casePrepare:async()=>{reached.resolve();await gate.promise;return caseResponse(data);}}),W=f.w;
    let cancelled=false;const guard=()=>{if(cancelled)throw Error('cancelled');},before=W.history.undo.length;
    const pending=W.prepareFeatureAttachment(P.Features.CASE_KIND,data,W.getProjectState().contextToken,guard),rejected=assert.rejects(pending);await reached.promise;
    let release;if(change==='cancel')cancelled=true;if(change==='native')release=W.beginNativeOperation('reset');if(change==='metadata')W.changed(1);
    gate.resolve();await rejected;release?.();assert.equal(W.history.undo.length,before);assert.equal(W.readFeatureAttachment(P.Features.CASE_KIND),null);
  }
});
caseTest('formal cases no-op has zero history; equal data after Undo/Redo cannot revive an old prepared lease',async()=>{
  const data=caseData(),f=await fixture({casePrepare:()=>caseResponse(data)}),W=f.w,kind=P.Features.CASE_KIND;
  W.commitPreparedFeatureAttachment(await W.prepareFeatureAttachment(kind,data,W.getProjectState().contextToken));
  const unchanged=await W.prepareFeatureAttachment(kind,data,W.getProjectState().contextToken),before=W.history.undo.length;
  assert.equal(W.commitPreparedFeatureAttachment(unchanged),false);assert.equal(W.history.undo.length,before);
  const stale=await W.prepareFeatureAttachment(kind,data,W.getProjectState().contextToken);
  W.tryLocalHistory('line undo');W.tryLocalHistory('line redo');assert.throws(()=>W.commitPreparedFeatureAttachment(stale),/晚到/);assert.equal(W.history.undo.length,before);
});
caseTest('case-only near-limit project rejects full manifest growth before HTTP, history or dirty changes',async()=>{
  const data=caseData(),definition=data.definitions.find(d=>d.caseId==='legal-rule');
  const digest=async value=>P.sha(new TextEncoder().encode(P.Features.Cases.canonical(value)));
  const receipt={caseId:definition.caseId,definitionHash:await digest(definition),sourceHash:await digest(definition.sourcePins),
    executor:{known:false,reason:'Synthetic nonpass capacity fixture'},context:{projectId:'capacity-fixture',generation:0},status:'not-run',
    authorExpected:structuredClone(definition.expect),actualOutcome:null,actualDiagnostics:[],assertionResults:[],detail:'x'.repeat(4096),
    conditions:{timeoutSeconds:5,maxOutputBytes:1048576,isolated:true,nativePid:null,privateDirectoryRemoved:true}};
  data.receipts=Array.from({length:24},()=>({definition:structuredClone(definition),receipt:structuredClone(receipt)}));
  P.Features.Cases.validate(data);await P.Features.Cases.verifyHashes(data);
  let http=0;const f=await fixture({casePrepare:()=>{http++;return caseResponse(data);}}),W=f.w;
  W.context().engineeringDrafts=Array.from({length:33},(_,i)=>({id:'capacity-'+i,kind:'material',base_ref:null,data:{raw:'x'.repeat(250000)},updated_at:'2026-10-05T00:00:00Z'}));
  const base=await W.manifest();P.assertManifestCapacity(base,'boundary 1 outline 0,0 800,0 800,700 0,700\n');
  const original=W.getProjectState(),before=W.history.undo.length;
  await assert.rejects(W.prepareFeatureAttachment(P.Features.CASE_KIND,data,original.contextToken),/8 MB|容量/);
  assert.equal(http,0);assert.deepEqual(W.getProjectState(),original);assert.equal(W.history.undo.length,before);assert.equal(W.readFeatureAttachment(P.Features.CASE_KIND),null);
});
let snapshotCaseFixture;
// Catalog loading and generation of a known passing native receipt are setup,
// not the caller-mutation race; keep the race itself on its original budget.
before(() => {
  const definition=caseData().definitions[0],receipt=JSON.parse(require('node:child_process').execFileSync('python',['-c',
    "import sys,json;sys.path[:0]=['geometry-web','geometry-core'];from rule_cases.catalog import cases;from rule_cases.request import run_case_request;from tests._bridge import find_bridge;print(json.dumps(run_case_request(json.dumps(cases()[0]).encode(),project_id='snapshot-original',generation=1,binary=find_bridge())))"],
    {cwd:require('node:path').resolve(__dirname,'..'),encoding:'utf8',timeout:180000}));
  assert.equal(receipt.status,'passed');const data=caseData();data.receipts=[{definition,receipt}];
  assert.deepEqual(prepareSnapshotCase(data),{ok:true,data,trust:'historical-unverified'},
    'the unmodified native pass evidence must be accepted with unchanged data and trust');
  for(const malformed of [
    {ok:true,error:'core rejected original native pass evidence'},
    {ok:true,data},
    {ok:true,data:[],trust:'historical-unverified'},
    {ok:true,data:{},trust:'historical-unverified'},
    {ok:true,data,trust:'historical-unverified',error:'core rejected original native pass evidence'},
    {ok:true,data,trust:'historical-unverified',rejectionType:'ReceiptValidationError'},
  ])assert.throws(()=>prepareSnapshotCase(data,()=>JSON.stringify(malformed)),
    /Native case preparation infrastructure failed/,'malformed success must not masquerade as semantic rejection');
  assert.throws(()=>prepareSnapshotCase(data,(file,args,options)=>
    require('node:child_process').execFileSync(file,[args[0],"import sys;sys.exit(3)\n"+args[1]],options)),
    error=>error.message==='Native case preparation infrastructure failed' && error.cause?.status===3 &&
      /core rejected/.test(error.cause.message),'command text must not turn an infrastructure exit into a semantic rejection');
  snapshotCaseFixture={definition,receipt,data};
}, {timeout:180000});
function prepareSnapshotCase(data,runPython=require('node:child_process').execFileSync){
  try {
  const result=JSON.parse(runPython('python',['-c',
    "import sys,json;sys.path.insert(0,'geometry-web');from rule_case_host import prepare_data;from rule_cases.executor import ReceiptValidationError\n"+
    "try:\n result=prepare_data(sys.stdin.buffer.read())\n"+
    "except ReceiptValidationError as error:\n"+
    " if str(error)!='Passed receipt contains an invalid assertion': raise\n"+
    " result={'ok':False,'error':'core rejected original native pass evidence','rejectionType':type(error).__name__}\n"+
    "print(json.dumps(result))"],
    {cwd:require('node:path').resolve(__dirname,'..'),input:typeof data==='string'?data:JSON.stringify(data),encoding:'utf8',stdio:['pipe','pipe','pipe'],timeout:180000}));
  if(result?.ok===true){
    const input=typeof data==='string'?JSON.parse(data):JSON.parse(JSON.stringify(data));
    assert.ok(result.data && typeof result.data==='object' && !Array.isArray(result.data));
    assert.deepEqual(result,{ok:true,data:input,trust:'historical-unverified'},
      'Successful native preparation must preserve the complete input and trust');
  } else if(!(result?.ok===false && result.rejectionType==='ReceiptValidationError' &&
    result.error==='core rejected original native pass evidence'))throw new Error('Invalid native case preparation result');
  return result;
  } catch(cause) {
    throw new Error('Native case preparation infrastructure failed',{cause});
  }
}
test('caller mutation during real hashes cannot replace the detached snapshot verified by the core',async()=>{
  const {definition,receipt,data}=structuredClone(snapshotCaseFixture);
  assert.strictEqual(P.Features.Cases.validate(data),data,'R06 native capacity facts remain part of the exact portable receipt');
  const legacy=structuredClone(data);for(const key of ['before','after'])delete legacy.receipts[0].receipt.observations[key].limits;
  assert.strictEqual(P.Features.Cases.validate(legacy),legacy,'Historical observations without capacity facts remain readable');
  for(const alter of [v=>v.instances=0,v=>v.ownedTimbers=true,v=>v.worldTimbers=4294967296,v=>v.unknown=1,v=>delete v.bayOmit]){
    const malformed=structuredClone(data);alter(malformed.receipts[0].receipt.observations.after.limits);
    assert.throws(()=>P.Features.Cases.validate(malformed),'Unknown, missing or malformed capacity facts must still reject');
  }
  assert.equal(receipt.status,'passed');
  receipt.observations.after.rules[0].value.members[0].slotId=13;P.Features.Cases.validate(data);
  const reached=deferred(),gate=deferred(),f=await fixture({projectOverride:{Features:{...P.Features,Cases:{...P.Features.Cases,
    verifyHashes:async value=>{reached.resolve();await gate.promise;return P.Features.Cases.verifyHashes(value);}}}},
    casePrepare:request=>{const result=prepareSnapshotCase(request.body);return {ok:result.ok,json:async()=>result};}});
  const before=f.w.getProjectState(),undo=f.w.history.undo.length,pending=f.w.prepareFeatureAttachment(P.Features.CASE_KIND,data,before.contextToken),rejected=assert.rejects(pending,/core rejected/);
  await reached.promise;receipt.observations.after.rules[0].value.members[0].slotId=7;gate.resolve();await rejected;
  assert.equal(f.w.readFeatureAttachment(P.Features.CASE_KIND),null);assert.equal(f.w.history.undo.length,undo);assert.deepEqual(f.w.getProjectState(),before);
});
// #118 7253538702 review follow-up (reference-workspace.js save chain).
// Replies below are copied from the real main bridge under a child-only
// RLIMIT_FSIZE (100 bytes / 0 bytes): dump said ok:true, returned a truncated
// or empty scene and, because the definition hash shares the failed tmpfile
// path, carried no definition_sha256.
const truncatedDumpReplies=[
  ['truncated',{ok:true,text:'boundary 1 outline 0,0 100,0 100,100 0,100\nboundary 2 outline 0,0 300,0 300,300 0,300\nplacement 1 on',revision:3}],
  ['empty',{ok:true,text:'',revision:3}]];
for(const [label,reply] of truncatedDumpReplies)test('RW_SAVE_REJECTS_DUMP_WITHOUT_DEFINITION_HASH '+label+' scene is not packed or written',async()=>{
  const f=await fixture({writeGate:{promise:Promise.resolve()},api:async command=>{assert.equal(command,'dump');f.calls.push(command);return structuredClone(reply);}});
  const before=f.w.getProjectState(),undo=f.w.history.undo.length;assert.equal(f.w.context().dirty,true);
  let outcome='rejected';
  try{await f.w.save();outcome='written';}catch(error){}
  assert.deepEqual({outcome,writes:f.writes.length},{outcome:'rejected',writes:0},
    'RW_SAVE_REJECTS_DUMP_WITHOUT_DEFINITION_HASH: a '+label+' scene without its definition hash was packed and written'+
    (f.writes.length?' (written scene: '+JSON.stringify((await P.unpack(f.writes[0],zip)).scene)+')':''));
  assert.equal(f.w.context().dirty,true);assert.equal(f.w.history.undo.length,undo);assert.deepEqual(f.w.getProjectState(),before);
  await assert.rejects(()=>f.w.exportBytes(),/場景|完整|核對/,'RW_SAVE_REJECTS_DUMP_WITHOUT_DEFINITION_HASH: exportBytes must not pack it either');
});

// RW-01: a token-less load (.scene open, new/clear project) whose native commit
// happened but whose reply was lost. The fake native keeps one World; /upload
// replaces it exactly like the bridge (a load is one undoable native step).
async function rawLoadFixture(sceneA,uploadText,lose=true) {
  const native={scene:sceneA,revision:5,uploads:[]};
  const f=await fixture({api:async command=>{assert.equal(command,'dump');return {ok:true,text:native.scene,revision:native.revision};}});
  f.env.connectionFailed=()=>{};f.env.toast=s=>f.statuses.push(s);f.env.markSceneItem=()=>{};f.env.sceneMenuDisplay=x=>x;f.env.curScene={};
  f.env.fetch=async(url,request)=>{
    assert.equal(url,'/upload','RW_RAW_LOAD: token-less recovery must not reach '+url);
    native.uploads.push(request.body);native.scene=request.body==='reset\n'?'':request.body;native.revision++;
    if(lose){lose=false;throw new TypeError('reply lost after native commit');}
    return {ok:true,json:async()=>({ok:true,path:'loaded',revision:native.revision})};
  };
  f.w.history.changeModels([]);
  const A=f.w.context(),pages=f.w.group(1).pages.map(p=>p.id),undo=f.w.history.undo.length;assert.ok(undo>0,'fixture: project A has an undo step');
  if(lose)await assert.rejects(()=>f.w.uploadScene(uploadText),/reply lost/);
  else assert.equal((await f.w.uploadScene(uploadText)).ok,true);
  assert.equal(native.uploads.length,1,'fixture: first load reached native');
  return {f,native,A,pages,undo};
}
test('RW_RAW_LOAD control: a delivered token-less load keeps project A as its single undo predecessor',async()=>{
  const {f,native,A,pages}=await rawLoadFixture('boundary 1 outline 0,0 800,0 800,700 0,700\n','boundary 1 outline 0,0 800,0 800,700 0,700\n',false);
  assert.equal(await f.w.recoverLoad(),true);assert.equal(native.uploads.length,1);
  assert.equal(f.w.history.undo.filter(frame=>frame.context===A&&[...frame.groups.values()].some(g=>g.pages?.length===pages.length)).length,2);
});
for(const [label,text] of [['identical .scene','boundary 1 outline 0,0 800,0 800,700 0,700\n'],['third World .scene','boundary 1 outline 0,0 900,0 900,700 0,700\n']])
  test('RW_RAW_LOAD_RECOVERY_SINGLE_COMMIT_PRESERVES_PREDECESSOR '+label,async()=>{
    const sceneA='boundary 1 outline 0,0 800,0 800,700 0,700\n';
    const {f,native,A,pages,undo}=await rawLoadFixture(sceneA,text);
    if(label.startsWith('third')){native.scene='boundary 1 outline 0,0 10,0 10,10 0,10\n';native.revision++;}
    let recovered;try{recovered=await f.w.recoverLoad();}catch(error){recovered=error.message;}
    const aFrames=f.w.history.undo.filter(frame=>frame.context===A&&[...frame.groups.values()].some(g=>g.pages?.length===pages.length));
    const kept=f.w.context()===A?aFrames.length>=1:aFrames.length>=2;
    assert.deepEqual({uploads:native.uploads.length,predecessorKept:kept},
      {uploads:1,predecessorKept:true},
      'RW_RAW_LOAD_RECOVERY_SINGLE_COMMIT_PRESERVES_PREDECESSOR: recovery re-sent the load or dropped project A as its predecessor '+
      JSON.stringify({recovered,uploads:native.uploads.length,undoBefore:undo,undoAfter:f.w.history.undo.length,framesOfA:aFrames.length,nativeScene:native.scene}));
  });

// RW-02: reference-page and source-record edits must be refused with the same
// limits the save contract enforces, before they reach the project.
const rwPage=(id,sourceId,n=1)=>({id,sourceId,page:n,imgW:100,imgH:80,crop:[0,0,100,80],mmPerPx:10,x:0,y:0,rot:0,opacity:.5,locked:false,calibration:null,reviewRequired:false,records:[]});
const referenceSnapshot=w=>JSON.stringify({groups:[...w.context().groups].map(([k,g])=>[k,g.activePageId,g.pages.map(p=>[p.id,p.sourceId,p.records.length])]),
  sources:[...w.context().sources.keys()],state:w.getProjectState(),undo:w.history.undo.length});
async function admissionCase(f,label,admit){
  const before=referenceSnapshot(f.w);let refused=null;
  try{await admit();}catch(error){refused=error.message;}
  const after=referenceSnapshot(f.w);let saved=null;
  try{await f.w.exportBytes();saved='ok';}catch(error){saved=error.message;}
  assert.deepEqual({refused:refused!==null,unchanged:after===before,saved},{refused:true,unchanged:true,saved:'ok'},
    'RW_REFERENCE_ADMISSION_LIMIT_PRESERVES_SAVEABLE_PROJECT '+label+': '+JSON.stringify({refused,saved}));
}
test('RW_REFERENCE_ADMISSION_LIMIT_PRESERVES_SAVEABLE_PROJECT 501st page on one face',async()=>{
  const f=await fixture(),hash=f.source.meta.id;
  for(let n=4;n<=500;n++)f.w.addPage(1,rwPage('page-'+n,hash));
  assert.equal(f.w.group(1).pages.length,500);await f.w.exportBytes();
  await admissionCase(f,'501st page',()=>f.w.addPage(1,rwPage('page-501',hash)));
});
test('RW_REFERENCE_ADMISSION_LIMIT_PRESERVES_SAVEABLE_PROJECT duplicate page id',async()=>{
  const f=await fixture();await f.w.exportBytes();
  await admissionCase(f,'duplicate page id',()=>f.w.addPage(1,rwPage('page-2',f.source.meta.id)));
});
test('RW_REFERENCE_ADMISSION_LIMIT_PRESERVES_SAVEABLE_PROJECT 257th source',async()=>{
  const f=await fixture(),c=f.w.context();
  for(let n=2;n<=256;n++){
    const bytes=new TextEncoder().encode('source '+n),hash=await P.sha(bytes);
    c.sources.set(hash,{meta:{id:hash,hash,name:'s'+n+'.png',type:'image/png',size:bytes.length,path:'sources/'+hash},bytes});
    f.w.addPage(1,rwPage('src-page-'+n,hash));
  }
  await f.w.exportBytes();
  const bytes=new TextEncoder().encode('source 257'),hash=await P.sha(bytes);
  await admissionCase(f,'257th source',()=>{c.sources.set(hash,{meta:{id:hash,hash,name:'s257.png',type:'image/png',size:bytes.length,path:'sources/'+hash},bytes});
    try{return f.w.addPage(1,rwPage('src-page-257',hash));}catch(error){c.sources.delete(hash);throw error;}});
});
test('RW_REFERENCE_ADMISSION_LIMIT_PRESERVES_SAVEABLE_PROJECT 1001st source record from the page form',async()=>{
  const f=await fixture(),p=f.w.active(1);
  p.records=Array.from({length:1000},(_,i)=>({id:'record-'+i,label:'項目'+i,value:i,unit:'mm',location:'',datum:''}));
  await f.w.exportBytes();
  const handlers={},fields={'#refRecordValue':'12','#refRecordLabel':'新項目','#refRecordUnit':'mm','#refRecordLocation':'','#refRecordDatum':''};
  const pane={querySelector:selector=>({value:fields[selector]??'',addEventListener:(type,fn)=>{handlers[selector]=fn;}}),querySelectorAll:()=>[]};
  f.w.bindPane(pane,1);assert.equal(typeof handlers['#refRecordAdd'],'function');
  const toasts=f.statuses.length;
  await admissionCase(f,'1001st record',async()=>{await handlers['#refRecordAdd']();if(f.statuses.length===toasts)return;throw new Error(f.statuses.at(-1));});
});

// RW-04: a prepared project candidate rejected by the browser after /upload/prepare
// whose cancellation never reached the service must stay an unresolved candidate.
test('RW_PREPARED_LOAD_REJECTION_CANCEL_UNKNOWN_STAYS_PENDING',async()=>{
  const f=await openFixture({withPDF:true,pdfLibrary:countedPDF().library}),bytes=f.bytes,wire=[];let cancelReachable=false;
  f.env.fetch=async(url,request)=>{wire.push([url,request.body]);
    if(url==='/upload/prepare')return {ok:true,json:async()=>({ok:true,token:7,capabilities:nativeCapabilities,required_capabilities:[],final_objects:{boundaries:[],placements:[]}})};
    if(url==='/upload/cancel'){if(!cancelReachable)throw new TypeError('cancel not delivered');return {ok:true,json:async()=>({ok:true,state:'cancelled'})};}
    throw new Error('unexpected '+url);};
  const before=f.w.getProjectState(),A=f.w.context();
  await assert.rejects(()=>f.w.importBytes(bytes),/面|來源|物件|不存在|引用/);
  assert.equal(f.w.context(),A);assert.deepEqual(f.w.getProjectState(),before,'fixture: rejection kept project A');
  assert.deepEqual(wire.map(([url])=>url),['/upload/prepare','/upload/cancel'],'fixture: one undelivered cancel');
  cancelReachable=true;const recovered=await f.w.recoverLoad();
  const cancels=wire.slice(2).filter(([url,body])=>url==='/upload/cancel'&&body==='7').length;
  assert.deepEqual({unresolvedOrRetried:cancels>0||f.w.getProjectInfo().editingBlocked},{unresolvedOrRetried:true},
    'RW_PREPARED_LOAD_REJECTION_CANCEL_UNKNOWN_STAYS_PENDING: token 7 was forgotten after an undelivered cancel '+JSON.stringify({recovered,wire:wire.map(([u,b])=>u+' '+(u==='/upload/cancel'?b:''))}));
});

// RW-05 (legacy/test helper adoptLegacy only, not the ordinary import UI):
// a rejected source fetch must settle its pending work and keep the project saveable.
test('RW_LEGACY_SOURCE_REJECTED_PENDING_SETTLES',async()=>{
  const gate=deferred(),f=await fixture({legacyGate:gate,writeGate:{promise:Promise.resolve()}});
  const pagesBefore=f.w.group(1).pages.map(p=>p.id);
  f.w.adoptLegacy(1,legacyPage());await f.fetchReached.promise;
  gate.reject(new TypeError('legacy image fetch failed'));await turn();await turn();
  const afterFailure={pages:f.w.group(1).pages.map(p=>p.sourceId==='pending'?'pending':p.id)};
  f.w.remove(1);
  let saved='ok';try{await f.w.exportBytes();}catch(error){saved=error.message;}
  assert.deepEqual({saved},{saved:'ok'},'RW_LEGACY_SOURCE_REJECTED_PENDING_SETTLES: the rejected legacy fetch still blocks every later save '+
    JSON.stringify({pagesBefore,afterFailure,afterRemove:f.w.group(1)?.pages.map(p=>p.id)??null}));
});
