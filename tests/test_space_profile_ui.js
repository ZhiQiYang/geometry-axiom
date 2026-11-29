'use strict';
// Execute the shipped workspace functions with a finite DOM/native transport.
// Layout, pointer and keyboard behavior remain the independent Q38J_B CDP gate.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const production = fs.readFileSync(process.env.GEOMETRY_SPACE_WORKSPACE_SOURCE ||
  path.join(__dirname, '../geometry-web/space-workspace.js'), 'utf8');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/q38j-b-native-model.json'), 'utf8'));
const GeometryProject=require('../geometry-web/project-store.js');
const IdentityLedger=require('../geometry-web/identity-ledger.js');
const SourceInspector=require('../geometry-web/source-inspector.js');
const plain = value => value === undefined ? undefined : JSON.parse(JSON.stringify(value));
const check = (name, fn) => {
  if (!process.env.GEOMETRY_Q38J_UI_CASE || process.env.GEOMETRY_Q38J_UI_CASE === name) test(name, {timeout:5000}, fn);
};
function shipped(name) {
  const match = new RegExp('^  (?:async )?function '+name+'\\(', 'm').exec(production);
  assert.ok(match, 'production function exists: '+name);
  const rest = production.slice(match.index), next = /\n  (?:async )?function \w+\(/.exec(rest);
  assert.ok(next, 'production function boundary exists: '+name);
  return rest.slice(0, next.index);
}
function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
}
function nativeRead() {
  return {ok:true, revision:11, state:{profiles:[{value:{id:1,name:'來源 <斷面>'}}], runs:[
    ...[4,0,1].map(id=>({value:{id,profileId:1,placement:{kind:'advanced'}},coordinateSpace:'world',length:id===4?1000:2400,members:[{memberId:1},{memberId:2},{memberId:3}]})),
    {value:{id:2,profileId:1,placement:null},coordinateSpace:'local',length:2400,members:[{memberId:1}]},
  ]}};
}
function harness({schemas=['geometry-space-preview/1','geometry-space-preview/2','geometry-space-preview/3']}={}) {
  const elements=new Map(),selected=[],requests=[],saved=[],records=[],messages=[],calls=[],pending=[];
  const sourceRead=nativeRead(), history={frame:{ids:new Map([[1,'face-1']])},undo:[],redo:[],group:null};
  let context={id:'source-project'}, scene=fixture.scene, rendered=0;
  class Element {
    constructor(){this.value='';this.checked=false;this.disabled=false;this.hidden=false;this.dataset={};this.textContent='';this.html='';this.options=[];}
    set innerHTML(value){this.html=value;}
    get innerHTML(){return this.html;}
    scrollIntoView(){} focus(){} after(){} replaceChildren(){this.html='';}
    closest(){return this;}
  }
  const $=id=>{if(!elements.has(id))elements.set(id,new Element());return elements.get(id);};
  for(const [id,value] of Object.entries({smMode:'plan',smBottom:'0',smHeight:'2700',smThickness:'100',smFloor:'boundary',smCeiling:'boundary',smHoles:'none',smModelName:'明選保存',smEditHeight:'3000'}))$(id).value=value;
  $('smWallsEnabled').checked=true;$('smCreate').disabled=false;$('smIncludeTimbers').checked=true;
  const dialog={open:true,querySelectorAll(selector){
    if(selector==='[data-sm-profile-run]:checked')return selected;
    if(selector==='[data-sm-edge]:checked')return [0,1,2,3].map(i=>({dataset:{smEdge:String(i)}}));
    if(selector==='[data-sm-obstacle]:checked')return [];
    if(selector==='[data-sm-face]:checked')return [{dataset:{smFace:'1'}}];
    return [];
  },querySelector(selector){if(selector.startsWith('[data-sm-orientation'))return {value:'1'};if(selector.startsWith('[data-sm-purpose'))return {value:'boundary'};return {scrollTop:0};}};
  const projection={kind:'space-boundary-plan',view:'top',region:'interior',wallSide:'outside'};
  const source={kind:'scene',base_scene:scene,context_id:context.id,placement_id:1,boundary_id:1,face_key:'face-1',projection,
    profileRevision:11,profileRuns:[],profileUnavailable:1,timbers:plain(fixture.model.input.timbers),loops:[{verts:[[0,0],[4000,0],[4000,5000],[0,5000]]}]};
  const state={source,sequence:1,revision:1,previewRevision:1,phase:'ready',input:null,result:null,editing:null,readonly:false,createdId:null,controller:new AbortController()};
  const ReferenceWorkspace={history,context:()=>context,getSpaceModels:()=>records,getFaceProjection:()=>projection,addSpaceModel:record=>saved.push(plain(record)),updateSpaceModel:(id,record)=>saved.push(plain(record)),
    getModelOperationState:()=>({context,frame:history.frame,revision:1,contextToken:'fixture',undo:history.undo.at(-1),redo:history.redo.at(-1),group:history.group,blocked:false}),
    getEvidenceState:()=>({contextToken:'fixture',revision:1,session:'fixture',nativeRevision:sourceRead.revision,undo:history.undo.at(-1),redo:history.redo.at(-1),blocked:false})};
  // Cross the finite VM seam as JSON; the real strict reader still validates
  // every field. Browser production objects share one JavaScript realm.
  async function admitted(command) {
    calls.push(command);const hold=pending.find(item=>item.command===command&&!item.used);
    if(hold){hold.used=true;hold.entered.resolve();await hold.release.promise;}
  }
  const sandbox={$,state,dialog,ReferenceWorkspace,GeometryProject:{...GeometryProject,validateSpaceModel:record=>GeometryProject.validateSpaceModel(plain(record)),
    validateSpaceModelHashes:async record=>{await admitted('validate-space-model-hashes');return GeometryProject.validateSpaceModelHashes(plain(record));}},IdentityLedger,SourceInspector,copy:plain,console,crypto:{randomUUID:()=> 'new-space'},Date,Intl,
    esc:value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
    capabilitiesPromise:null,supportsTimbers:null,supportsProfileRuns:null,supportsEngineering:false,draft:null,
    document:{querySelectorAll:()=>[]},window:{},connection:{phase:'ready'},
    oc:{edit:{bid:1},surfs:[{id:1,boundary:1,origin:[0,0,0],u:[1,0,0],v:[0,1,0]}]},
    feSurf:()=>sandbox.oc.surfs[0],show:()=>true,restoreDraft:()=>false,validProjection:()=>true,setTab(){},updateActions(){},
    assertPlanProjection(){},onlyProjectionChanged:()=>false,openRecord(){},refresh(){},drawResult(){},
    message:(text,kind)=>messages.push({text,kind}),
    renderSource:value=>{state.source=value;state.phase='ready';rendered++;},
    startSource:()=>{state.source=null;state.phase='loading';return ++state.sequence;},
    fetch:async()=>({ok:true,json:async()=>({space_preview_schemas:schemas,capabilities:['section-profile/1']})}),
  };
  async function deliver(command,body){
    await admitted(command);
    if(command==='section-profile-read')return plain(sourceRead);
    if(command==='dump-deidentified')return {ok:true,text:scene,revision:sourceRead.revision,definition_sha256:fixture.model.result.source_sha256};
    if(command==='identity-read')return {ok:true,active:false};
    if(command==='surfaces')return {ok:true,surfaces:plain(sandbox.oc.surfs)};
    if(command==='boundary 1')return {ok:true,loops:plain(source.loops)};
    if(command==='references')return {ok:true,timbers:[]};
    if(command==='/model/space-preview'){requests.push(plain(body));return plain(fixture.model.result);}
    throw Error('unexpected production command: '+command);
  }
  sandbox.api=command=>deliver(command);sandbox.request=(command,body)=>deliver(command,body);
  const functions=['contextId','sourceHistoryToken','sameSourceHistory','faceKey','assertSourceHistory','profileReadRevision','sourceProfileRuns','renderProfileCandidates','checkProfileSource',
    'sourceTimbers','openCurrentFace','readInteger','makeInput','metric','wallRequirementMissing','assertWallRequirement','renderResult','preview','creationOwner','assertCreationOwner','creationPin','attachSourceIdentity','create','assertEditableRecord','cancelSourceLoad','stale','invalidateLiveSource','probeCapabilities','requireTimberCapability','requireProfileRunCapability'];
  vm.createContext(sandbox);
  vm.runInContext(functions.map(shipped).join('\n'),sandbox,{filename:'space-workspace.production-functions.js'});
  source.history_token=sandbox.sourceHistoryToken();source.profileRuns=plain(sandbox.sourceProfileRuns(sourceRead).candidates);
  return {sandbox,state,$,sourceRead,history,source,selected,requests,saved,records,messages,calls,
    get rendered(){return rendered;},
    choose(...ids){selected.splice(0,selected.length,...ids.map(id=>({dataset:{smProfileRun:String(id)}})));},
    // Mirrors beginHeightEdit, including its owner pin (#118 review item 5).
    editSaved(){records.push(plain(fixture.model));state.editing={record:plain(fixture.model),context_id:context.id};sandbox.heightEditOwner={editing:state.editing,model:ReferenceWorkspace.getModelOperationState()};$('smEditHeight').value=String(fixture.model.input.settings.height);},
    changeSource(){sourceRead.revision++;},changeScene(){scene+='\n# changed';},replaceProject(){context={id:'other-project'};},
    hold(command){const item={command,used:false,entered:deferred(),release:deferred()};pending.push(item);return {entered:item.entered.promise,release:()=>item.release.resolve()};},
  };
}

check('Q38JB-UI01 all world runs, including zero, are candidates without inferred relation',()=>{
  const h=harness(),result=plain(h.sandbox.sourceProfileRuns(h.sourceRead));
  assert.deepEqual(result.candidates.map(run=>run.id),[0,1,4],'Q38JB-UI01 world candidates include 0 and unrelated 4');
  assert.equal(result.unavailable,1);
  h.sandbox.renderProfileCandidates(h.source);
  assert.deepEqual([...h.$('smProfileCandidates').innerHTML.matchAll(/data-sm-profile-run="(\d+)"/g)].map(m=>Number(m[1])),[0,1,4]);
  assert.doesNotMatch(h.$('smProfileCandidates').innerHTML,/\schecked(?:[\s=>])/,'Q38JB-UI01 no profile preselection');
  assert.match(h.$('smProfileCandidates').innerHTML,/來源 &lt;斷面&gt;/);
  assert.match(h.$('smProfileUnavailable').textContent,/未定位 1 條/);
});
check('Q38JB-UI02 explicit profile roots only, omitted when none, faces cannot silently discard',()=>{
  const h=harness();assert.equal(Object.hasOwn(h.sandbox.makeInput(),'profile_runs'),false);
  h.choose(4,0);assert.deepEqual(plain(h.sandbox.makeInput().profile_runs),[{kind:'profile-run',id:0},{kind:'profile-run',id:4}],'Q38JB-UI02 exact sorted explicit roots');
  h.$('smMode').value='faces';assert.throws(()=>h.sandbox.makeInput(),/拉伸件只支援/,'Q38JB-UI02 faces must reject selected runs');
  h.$('smMode').value='plan';h.choose(2);assert.throws(()=>h.sandbox.makeInput(),/選擇已失效/);
});
check('Q38JB-UI03 section profile capability alone never submits profile preview',async()=>{
  const h=harness({schemas:['geometry-space-preview/1','geometry-space-preview/2']});h.choose(1);await h.sandbox.preview();
  assert.equal(h.requests.length,0,'Q38JB-UI03 /3 capability required before POST');
  assert.equal(h.state.phase,'error');assert.match(h.messages.at(-1).text,/尚未啟用拉伸件併入空間/);
});
check('Q38JB-UI04 same revision reads admit complete snapshot with initially unselected runs',async()=>{
  const h=harness();await h.sandbox.openCurrentFace();
  assert.equal(h.rendered,1,'Q38JB-UI04 source accepted once');
  assert.deepEqual(plain(h.state.source.profileRuns.map(run=>run.id)),[0,1,4]);
  assert.equal(h.state.source.base_scene,fixture.scene);assert.equal(h.state.source.profileRevision,11);
  assert.deepEqual(h.calls,['section-profile-read','dump-deidentified','surfaces','boundary 1','references','dump-deidentified','section-profile-read']);
});
check('Q38JB-UI05 source read revision race refuses candidates even if dump is identical',async()=>{
  const h=harness(),hold=h.hold('references'),operation=h.sandbox.openCurrentFace();await hold.entered;h.changeSource();hold.release();await operation;
  assert.equal(h.rendered,0,'Q38JB-UI05 changed revision cannot populate candidates');assert.equal(h.state.phase,'error');
});
check('Q38JB-UI06 source read history race refuses candidates with identical scene',async()=>{
  const h=harness(),hold=h.hold('references'),operation=h.sandbox.openCurrentFace();await hold.entered;h.history.undo.push({});hold.release();await operation;
  assert.equal(h.rendered,0,'Q38JB-UI06 history changed cannot populate candidates');
});
check('Q38JB-UI07 source read context race refuses candidates',async()=>{
  const h=harness(),hold=h.hold('references'),operation=h.sandbox.openCurrentFace();await hold.entered;h.replaceProject();hold.release();await operation;
  assert.equal(h.rendered,0,'Q38JB-UI07 project changed cannot populate candidates');
});
check('Q38JB-UI08 close retires pending candidate read',async()=>{
  const h=harness(),hold=h.hold('references'),operation=h.sandbox.openCurrentFace();await hold.entered;h.sandbox.cancelSourceLoad();hold.release();await operation;
  assert.equal(h.rendered,0,'Q38JB-UI08 cancelled read cannot populate candidates');assert.equal(h.state.previewRevision,-1);
});
check('Q38JB-UI09 preview preserves exact selected package and warns of unchecked overlap',async()=>{
  const h=harness();h.choose(1);await h.sandbox.preview();
  assert.equal(h.state.phase,'preview');assert.deepEqual(h.requests[0].profile_runs,[{kind:'profile-run',id:1}]);
  assert.deepEqual(plain(h.state.result.profile_runs),fixture.model.result.profile_runs);
  assert.match(h.$('smProfileReview').innerHTML,/6415200/);assert.match(h.$('smProfileReview').innerHTML,/未扣拉伸件間重疊/);
  assert.equal((h.$('smProfileReviewList').innerHTML.match(/2138400/g)||[]).length,3,'Q38JB-UI09 all three member volumes are disclosed');
  assert.equal((h.$('smProfileReviewList').innerHTML.match(/<li>/g)||[]).length,3,'Q38JB-UI09 reference envelope is not a member row');
  assert.doesNotMatch(h.$('smProfileReviewList').innerHTML,/構件 #undefined/);
});
check('Q38JB-UI10 preview race rejects changed native revision after result',async()=>{
  const h=harness();h.choose(1);const hold=h.hold('/model/space-preview'),operation=h.sandbox.preview();await hold.entered;h.changeSource();hold.release();await operation;
  assert.equal(h.state.result,null,'Q38JB-UI10 changed revision never installs preview');assert.equal(h.state.phase,'error');
});
check('Q38JB-UI11 setting race invalidates late preview',async()=>{
  const h=harness();h.choose(1);const hold=h.hold('/model/space-preview'),operation=h.sandbox.preview();await hold.entered;h.$('smHeight').value='3000';h.sandbox.stale();hold.release();await operation;
  assert.equal(h.state.result,null,'Q38JB-UI11 late result cannot cover changed setting');
});
check('Q38JB-UI12 precommit revision check prevents model write',async()=>{
  const h=harness();h.choose(1);await h.sandbox.preview();h.changeSource();await h.sandbox.create();
  assert.equal(h.saved.length,0,'Q38JB-UI12 changed revision cannot write model');assert.equal(h.state.previewRevision,-1);
});
check('Q38JB-UI13 close while commit check is pending prevents model write',async()=>{
  const h=harness();h.choose(1);await h.sandbox.preview();const hold=h.hold('dump-deidentified'),operation=h.sandbox.create();await hold.entered;h.sandbox.cancelSourceLoad();hold.release();await operation;
  assert.equal(h.saved.length,0,'Q38JB-UI13 cancelled create cannot write model');
});
check('Q38JB-UI14 complete explicit input and native package are saved together',async()=>{
  const h=harness();h.source.timbers=plain(fixture.model.input.timbers);h.$('smIncludeTimbers').checked=true;
  h.choose(1);await h.sandbox.preview();await h.sandbox.create();
  assert.equal(h.saved.length,1,'Q38JB-UI14 successful model write: '+JSON.stringify(h.messages));assert.equal(h.saved[0].input.base_scene,fixture.scene);
  assert.deepEqual(h.saved[0].input.profile_runs,[{kind:'profile-run',id:1}]);assert.deepEqual(h.saved[0].result.profile_runs,fixture.model.result.profile_runs);
});
check('Q38JB-UI15 wall height editing uses saved source and selected list without live reread',async()=>{
  const h=harness();h.editSaved();h.changeSource();h.changeScene();h.$('smEditHeight').value='3100';
  await h.sandbox.preview();assert.equal(h.state.phase,'preview');
  assert.equal(h.requests[0].base_scene,fixture.model.input.base_scene,'Q38JB-UI15 saved source retained');
  assert.deepEqual(h.requests[0].profile_runs,fixture.model.input.profile_runs);assert.equal(h.requests[0].settings.height,3100);
  assert.equal(h.calls.filter(call=>call==='section-profile-read'||call==='dump-deidentified').length,0,'Q38JB-UI15 no current source mixed into height edit');
});
check('Q38JB-UI16 source change invalidates now and preserves saved-model views',()=>{
  const h=harness();h.history.undo.push({});h.sandbox.invalidateLiveSource();
  assert.equal(h.state.previewRevision,-1,'Q38JB-UI16 history change invalidates immediately');assert.equal(h.state.phase,'stale');
  const saved=harness();saved.state.readonly=true;saved.sandbox.invalidateLiveSource(true);
  assert.equal(saved.state.previewRevision,1,'Q38JB-UI16 live change cannot invalidate archival view');
});
check('Q38JB-UI17 check refuses scene change with matching revision',async()=>{
  const h=harness();h.changeScene();await assert.rejects(()=>h.sandbox.checkProfileSource(h.source,h.state.sequence),/來源面、角材或拉伸件已變更/,'Q38JB-UI17 same revision is insufficient without matching dump');
});
check('Q38JB-UI18 labels distinguish host references from saved wall values',()=>{
  const h=harness();h.sourceRead.state.runs[0].value.placement={kind:'simple',host:{kind:'placement',placementId:0}};
  h.sourceRead.state.runs[1].value.placement={kind:'simple',host:{kind:'space-wall-values',sourceDescription:'依舊空間頂面取值'}};
  const runs=plain(h.sandbox.sourceProfileRuns(h.sourceRead).candidates);
  assert.equal(runs.find(run=>run.id===4).placement,'簡易承載面 #0');assert.match(runs.find(run=>run.id===0).placement,/依舊空間頂面取值/);
  assert.deepEqual(runs.map(run=>run.id),[0,1,4],'Q38JB-UI18 display provenance does not filter candidates');
});
check('Q38JB-UI19 admitted source renders its selectable profile controls through the shipped source renderer',async()=>{
  const h=harness();
  // This case replaces the admission spy with the actual source renderer and
  // its actual candidate calls. Outline layout is outside this finite DOM gate.
  Object.assign(h.sandbox,{DEFAULT_WALL_HEIGHT:3000,isFree:()=>false,renderOutline(){}});
  h.sandbox.oc.columns=[];h.sandbox.oc.beams=[];
  vm.runInContext(['renderSource','renderTimberCandidates','toggleMode'].map(shipped).join('\n'),h.sandbox,
    {filename:'space-workspace.source-renderer.js'});
  await h.sandbox.openCurrentFace();
  assert.equal(h.state.phase,'ready','Q38JB-UI19 source admission completes through the actual renderer');
  assert.match(h.$('smSourceSummary').innerHTML,/目前專案/,'Q38JB-UI19 actual source renderer is active');
  const controls=h.$('smProfileCandidates').innerHTML;
  assert.deepEqual([...controls.matchAll(/data-sm-profile-run="(\d+)"/g)].map(match=>Number(match[1])),[0,1,4],
    'Q38JB-UI19 admitted source exposes all world profile controls');
  assert.doesNotMatch(controls,/\schecked(?:[\s=>])/,'Q38JB-UI19 newly admitted profile controls remain unselected');
  assert.match(h.$('smProfileUnavailable').textContent,/未定位 1 條/,'Q38JB-UI19 admitted source explains unavailable local run');
  assert.equal(h.requests.length,0,'Q38JB-UI19 source admission does not manufacture a preview');
});

check('R430-UI20 new model verifies raw source and receipt before writing history',async()=>{
  for(const [label,corrupt] of [
    ['raw source',h=>{h.state.input.base_scene+='\n# another raw source';}],
    ['input receipt',h=>{h.state.result.source_snapshot.input_sha256='0'.repeat(64);}],
    ['package receipt',h=>{h.state.result.profile_runs.manifest.geometry_sha256='0'.repeat(64);}],
  ]){
    const h=harness();h.choose(1);await h.sandbox.preview();corrupt(h);await h.sandbox.create();
    assert.equal(h.saved.length,0,'R430_CREATE_SOURCE_HASH_GUARD: '+label);
    assert.match(h.messages.at(-1).text,/來源快照|完整性/);assert.equal(h.state.previewRevision,-1);
  }
});
check('R430-UI21 height edit verifies raw source and receipt before replacing the saved model',async()=>{
  for(const [label,corrupt] of [
    ['raw source',h=>{h.state.input.base_scene+='\n# another raw source';}],
    ['input receipt',h=>{h.state.result.source_snapshot.input_sha256='0'.repeat(64);}],
    ['package receipt',h=>{h.state.result.profile_runs.manifest.geometry_sha256='0'.repeat(64);}],
  ]){
    const h=harness();h.editSaved();const before=JSON.stringify(h.records);await h.sandbox.preview();corrupt(h);await h.sandbox.create();
    assert.equal(h.saved.length,0,'R430_EDIT_SOURCE_HASH_GUARD: '+label);
    assert.equal(JSON.stringify(h.records),before,'R430_EDIT_ORIGINAL_RECORD_UNCHANGED');
    assert.match(h.messages.at(-1).text,/來源快照|完整性/);
  }
});
check('R430-UI22 new model rechecks every owner after the asynchronous source hash',async()=>{
  for(const [label,change] of [
    ['context',h=>h.replaceProject()],['history',h=>h.history.undo.push({})],['native revision',h=>h.changeSource()],
    ['settings',h=>h.sandbox.stale()],['cancel',h=>h.sandbox.cancelSourceLoad()],
    ['preview',h=>{h.state.previewRevision=-1;}],['source',h=>{h.state.source={...h.state.source};}],
  ]){
    const h=harness();h.choose(1);await h.sandbox.preview();const hold=h.hold('validate-space-model-hashes'),operation=h.sandbox.create();
    assert.equal(await Promise.race([hold.entered.then(()=>true),operation.then(()=>false)]),true,'R430_CREATE_HASH_CHECK_REQUIRED');
    change(h);hold.release();await operation;
    assert.equal(h.saved.length,0,'R430_CREATE_HASH_AWAIT_OWNER: '+label);
  }
});
check('R430-UI23 height edit rechecks owners and original record after the asynchronous source hash',async()=>{
  for(const [label,change] of [
    ['context',h=>h.replaceProject()],['history',h=>h.history.undo.push({})],['native revision',h=>h.changeSource()],
    ['settings',h=>h.sandbox.stale()],['cancel',h=>h.sandbox.cancelSourceLoad()],
    ['preview',h=>{h.state.previewRevision=-1;}],['source',h=>{h.state.source={...h.state.source};}],
    ['edit owner',h=>{h.state.editing={...h.state.editing};}],['saved record',h=>{h.records[0].name+=' changed';}],
  ]){
    const h=harness();h.editSaved();await h.sandbox.preview();const hold=h.hold('validate-space-model-hashes'),operation=h.sandbox.create();
    assert.equal(await Promise.race([hold.entered.then(()=>true),operation.then(()=>false)]),true,'R430_EDIT_HASH_CHECK_REQUIRED');
    change(h);hold.release();await operation;
    assert.equal(h.saved.length,0,'R430_EDIT_HASH_AWAIT_OWNER: '+label);
  }
});
check('R430-UI24 a verified saved-source height edit writes once without a live-source reread',async()=>{
  const h=harness();h.editSaved();h.changeSource();h.changeScene();await h.sandbox.preview();await h.sandbox.create();
  assert.equal(h.saved.length,1,'R430_EDIT_HASH_VALID_WRITE: '+JSON.stringify(h.messages));
  assert.equal(h.saved[0].id,fixture.model.id);assert.equal(h.saved[0].input.base_scene,fixture.model.input.base_scene);
  assert.equal(h.calls.filter(call=>call==='validate-space-model-hashes').length,1,'R430_EDIT_HASH_VERIFIED_ONCE');
  assert.equal(h.calls.filter(call=>call==='section-profile-read'||call==='dump-deidentified').length,0,'R430_EDIT_SAVED_SOURCE_NO_LIVE_READ');
});
check('R430-UI25 legacy models do not acquire the profile-only hash step',async()=>{
  const h=harness();await h.sandbox.preview();
  h.state.result.schema='geometry-space-preview/2';delete h.state.result.profile_runs;delete h.state.result.source_snapshot;
  for(const key of ['profile_run_count','profile_member_count','profile_material_volume_mm3','profile_overlap_checked'])delete h.state.result.summary[key];
  h.sandbox.GeometryProject.validateSpaceModelHashes=()=>assert.fail('R430_LEGACY_NO_PROFILE_HASH_STEP');
  await h.sandbox.create();assert.equal(h.saved.length,1,'R430_LEGACY_CREATE_UNCHANGED: '+JSON.stringify(h.messages));
});

// ---- issue #118 review of space-workspace.js: cancellation and controller
// lifetime, explicit selection retention, candidate history ownership and the
// faces confirmation list. The shipped workspace functions and the shipped
// app.js mutate() run against a finite native seam that owns World placement,
// native revision, ledger state, the history group and the undo stack. Each
// held reply is delivered after its native effect, as a late network reply.
const P118Viewer=require('../geometry-web/model-viewer.js');
const p118App=fs.readFileSync(process.env.GEOMETRY_SPACE_APP_SOURCE||path.join(__dirname,'../geometry-web/app.js'),'utf8');
function p118AppFunction(header) {
  const at=p118App.indexOf('\n'+header);assert.ok(at>=0,'app function exists: '+header);
  const end=p118App.indexOf('\n}\n',at);assert.ok(end>at,'app function boundary exists: '+header);
  return p118App.slice(at+1,end+3);
}
function p118({previewResult=()=>plain(fixture.model.result)}={}) {
  const h=harness(),{sandbox,state,history,source}=h,delegate=sandbox.api,holds=[],commands=[];
  const native={ledger:false,group:null,frame:{origin:[0,0,0],u:[1,0,0],v:[0,1,0]}};
  source.frame=plain(native.frame);source.loops=[{verts:[[0,0],[4000,0],[4000,5703],[0,5703]]}];
  Object.assign(state,{projectionSequence:0,projectionPending:false,activationSequence:0});
  h.$('smProjectionView').value='top';
  const dialog=sandbox.dialog;dialog.close=()=>{dialog.open=false;};
  Object.assign(sandbox.document,{body:{classList:{add(){},remove(){}}},activeElement:null});
  Object.assign(sandbox.oc,{busy:false});
  Object.assign(sandbox,{GeometryModelViewer:P118Viewer,AXIS_WORD:{'1,0,0':'+x','-1,0,0':'-x','0,1,0':'+y','0,-1,0':'-y','0,0,1':'+z','0,0,-1':'-z'},
    WorkspaceShell:{detach(){}},clearSnapshotNavigation(){},rememberDraft(){},libraryLease:null,viewerOpenSequence:0,
    renderObjects:async()=>{},renderOutline(){},toast(){},timberRole:role=>String(role||''),setTimeout,clearTimeout,AbortController});
  const axis={'+x':[1,0,0],'-x':[-1,0,0],'+y':[0,1,0],'-y':[0,-1,0]};
  function execute(line) {
    if(line==='history-begin'){if(native.group)return {ok:false,error:'group open'};native.group={dirty:false};return {ok:true};}
    if(line==='history-end'){const dirty=native.group?.dirty;native.group=null;return {ok:true,dirty};}
    if(line==='history-abort'){native.group=null;return {ok:true};}
    if(line==='identity-ledger activate'){const before=h.sourceRead.revision;native.ledger=true;h.sourceRead.revision++;
      return {ok:true,history_changed:true,before_revision:before,revision:before+1,step:true};}
    const m=/^placement 1 on boundary 1 origin (-?\d+) (-?\d+) (-?\d+) u ([+-][xy]) v ([+-][xy])$/.exec(line);
    if(m){native.frame={origin:m.slice(1,4).map(Number),u:axis[m[4]].slice(),v:axis[m[5]].slice()};
      sandbox.oc.surfs[0]={...sandbox.oc.surfs[0],...plain(native.frame)};h.sourceRead.revision++;h.changeScene();
      if(native.group)native.group.dirty=true;return {ok:true};}
    throw Error('unexpected native line: '+line);
  }
  // Mirrors apiRequest: ContextHistory.observe and geometry-definition-changed
  // happen when the reply reaches the page, not when the core executes it.
  function observe(line,reply) {
    if(line==='history-begin'&&reply.ok)history.group={dirty:false};
    else if(line==='history-abort')history.group=null;
    else if(line==='history-end'){if(reply.dirty)history.undo.push({kind:'core'});history.group=null;}
    else if(reply.step)history.undo.push({kind:'core',action:'identity'});
    else if(history.group)history.group.dirty=true;
    if(line!=='history-begin'&&line!=='history-end'&&line!=='history-abort')sandbox.invalidateLiveSource(true);
  }
  sandbox.api=async command=>{
    commands.push(command);
    let reply;
    if(command.startsWith('line ')) reply=execute(command.slice(5));
    else if(command==='identity-read') reply={ok:true,active:native.ledger};
    else reply=await delegate(command);
    const hold=holds.find(item=>item.command===command&&!item.used);
    if(hold){hold.used=true;hold.entered.resolve();await hold.release.promise;}
    if(command.startsWith('line ')){observe(command.slice(5),reply);const {dirty,step,...visible}=reply;return visible;}
    return reply;
  };
  sandbox.fetch=async(url,init={})=>{
    if(url==='/model/capabilities')return {ok:true,json:async()=>({space_preview_schemas:['geometry-space-preview/1','geometry-space-preview/2','geometry-space-preview/3'],capabilities:['section-profile/1']})};
    if(url!=='/model/space-preview')throw Error('unexpected fetch: '+url);
    if(init.signal?.aborted)throw new DOMException('This operation was aborted','AbortError');
    h.requests.push(JSON.parse(init.body));
    return {ok:true,json:async()=>previewResult()};
  };
  vm.runInContext([...['syncIdentityOffer','captureActivationPin','repinAfterActivation','activateIdentity','cancelProjectionConfirmation','close',
    'currentProjection','needsDrawingAlignment','confirmProjection','renderTimberCandidates','request','beginHeightEdit'].map(shipped),
    p118AppFunction('async function mutate(lines, opts) {')].join('\n'),sandbox,{filename:'space-workspace.p118-functions.js'});
  // Browser checkbox semantics: rendering new markup replaces the controls.
  let profileControls=[];
  Object.defineProperty(h.$('smProfileCandidates'),'innerHTML',{configurable:true,get(){return this.html;},set(value){this.html=value;
    profileControls=[...String(value).matchAll(/<input type="checkbox" data-sm-profile-run="(\d+)"([^>]*)>/g)].map(match=>({type:'checkbox',dataset:{smProfileRun:match[1]},checked:/\schecked(?:[\s=>]|$)/.test(match[2])}));}});
  const listAll=dialog.querySelectorAll,findOne=dialog.querySelector;
  dialog.querySelectorAll=selector=>selector==='[data-sm-profile-run]:checked'?profileControls.filter(control=>control.checked):
    selector==='[data-sm-profile-run]'?profileControls:listAll.call(dialog,selector);
  dialog.querySelector=selector=>{const match=/^\[data-sm-profile-run="(\d+)"\]$/.exec(selector);
    return match?profileControls.find(control=>control.dataset.smProfileRun===match[1])||null:findOne.call(dialog,selector);};
  return {...h,native,commands,
    writes:prefix=>commands.filter(command=>command.startsWith('line '+prefix)).length,
    nativeSnapshot:()=>plain({revision:h.sourceRead.revision,ledger:native.ledger,group:native.group,frame:native.frame,undo:history.undo.length,historyGroup:history.group}),
    selectProfile(id){h.sandbox.renderProfileCandidates(h.state.source);profileControls.find(control=>control.dataset.smProfileRun===String(id)).checked=true;},
    hold(command){const item={command,used:false,entered:deferred(),release:deferred()};holds.push(item);return {entered:item.entered.promise,release:()=>item.release.resolve()};}};
}
check('P118-UI26 closing before the activation command is dispatched writes nothing',async()=>{
  const control=p118();await control.sandbox.activateIdentity();
  assert.equal(control.writes('identity-ledger activate'),1,'P118_SPACE_ACTIVATION_POSITIVE_CONTROL');
  assert.equal(control.history.undo.length,1,'P118_SPACE_ACTIVATION_ONE_HISTORY_STEP');
  const h=p118(),before=h.nativeSnapshot(),hold=h.hold('identity-read'),operation=h.sandbox.activateIdentity();
  await hold.entered;h.sandbox.close();assert.equal(h.sandbox.dialog.open,false);hold.release();await operation;
  assert.equal(h.writes('identity-ledger activate'),0,'P118_SPACE_ACTIVATION_CLOSE_BEFORE_COMMAND_IS_ZERO_WRITE');
  assert.deepEqual(h.nativeSnapshot(),before,'P118_SPACE_ACTIVATION_CLOSE_NATIVE_AND_HISTORY_UNCHANGED');
});
check('P118-UI27 closing after history-begin and before the placement is sent leaves World and history unchanged',async()=>{
  const control=p118();await control.sandbox.confirmProjection();
  assert.equal(control.writes('placement'),1,'P118_SPACE_ALIGNMENT_POSITIVE_CONTROL: '+JSON.stringify(control.messages.at(-1)));
  assert.deepEqual(control.native.frame,{origin:[0,5703,0],u:[1,0,0],v:[0,-1,0]});assert.equal(control.history.undo.length,1);
  const h=p118(),before=h.nativeSnapshot(),hold=h.hold('line history-begin'),operation=h.sandbox.confirmProjection();
  await hold.entered;h.sandbox.close();hold.release();await operation;
  assert.equal(h.writes('placement'),0,'P118_SPACE_ALIGNMENT_CANCEL_BEFORE_MUTATION_DISPATCH');
  assert.deepEqual(h.nativeSnapshot(),before,'P118_SPACE_ALIGNMENT_CANCEL_NATIVE_AND_HISTORY_UNCHANGED');
});
check('P118-UI28 a re-pinned activation leaves the same source able to preview again',async()=>{
  const h=p118();await h.sandbox.preview();assert.equal(h.state.phase,'preview',JSON.stringify(h.messages.at(-1)));
  const sent=h.requests.length;await h.sandbox.activateIdentity();
  assert.equal(h.writes('identity-ledger activate'),1);
  assert.equal(h.sandbox.sameSourceHistory(h.state.source.history_token),true,'P118_SPACE_ACTIVATION_REPIN_BRANCH_REACHED');
  assert.equal(h.state.source.profileRevision,h.sourceRead.revision,'P118_SPACE_ACTIVATION_REPIN_BRANCH_REACHED');
  assert.equal(h.state.previewRevision,-1,'activation still expires the earlier preview');
  await h.sandbox.preview();
  assert.equal(h.state.phase,'preview','P118_SPACE_ACTIVATION_REPIN_CAN_PREVIEW_AGAIN: '+JSON.stringify(h.messages.at(-1)));
  assert.equal(h.requests.length,sent+1,'P118_SPACE_ACTIVATION_REPIN_PREVIEW_REQUEST_SENT');
});
// Pending decision (see the #118 report): either fix keeps this test green,
// restoring a still-verified explicit selection or refusing to drop it silently.
check('P118-UI29 drawing alignment keeps an explicit profile selection or refuses to drop it silently',async()=>{
  const h=p118();h.selectProfile(1);
  assert.deepEqual(plain(h.sandbox.makeInput().profile_runs),[{kind:'profile-run',id:1}],'P118 explicit selection before alignment');
  await h.sandbox.confirmProjection();
  assert.equal(h.writes('placement'),1,'alignment committed: '+JSON.stringify(h.messages.at(-1)));
  assert.ok(h.state.source.profileRuns.some(run=>run.id===1),'run #1 is still a candidate of the verified re-read');
  let input=null,error=null;try{input=h.sandbox.makeInput();}catch(e){error=e;}
  if(error)assert.match(error.message,/拉伸件/,'P118_SPACE_ALIGNMENT_RETAINS_EXPLICIT_PROFILE_SELECTION');
  else assert.deepEqual(plain(input.profile_runs),[{kind:'profile-run',id:1}],'P118_SPACE_ALIGNMENT_RETAINS_EXPLICIT_PROFILE_SELECTION');
});
check('P118-UI30 an undo/redo history frame retires a wall-height candidate even when the saved record is identical',async()=>{
  for(const [label,legacy,changeFrame] of [['profile record control',false,false],['legacy record control',true,false],['profile record',false,true],['legacy record',true,true]]){
    const h=p118(),record=plain(fixture.model);if(legacy)delete record.input.profile_runs;
    h.records.push(record);h.sandbox.beginHeightEdit(record.id);h.$('smEditHeight').value='3200';
    await h.sandbox.preview();assert.equal(h.state.phase,'preview',label+': '+JSON.stringify(h.messages.at(-1)));
    const before=JSON.stringify(h.records);
    // Undo then redo of an unrelated step: a new frame, the same model bytes.
    if(changeFrame)h.history.frame={ids:new Map(h.history.frame.ids)};
    await h.sandbox.create();
    if(!changeFrame){assert.equal(h.saved.length,1,'P118_SPACE_HEIGHT_EDIT_POSITIVE_CONTROL: '+label+' '+JSON.stringify(h.messages.at(-1)));continue;}
    assert.equal(h.saved.length,0,'P118_SPACE_HEIGHT_EDIT_HISTORY_FRAME_OWNER: '+label);
    assert.equal(JSON.stringify(h.records),before,'P118_SPACE_HEIGHT_EDIT_RECORD_UNCHANGED: '+label);
  }
});
check('P118-UI31 a faces preview lists every explicit face, orientation and purpose for confirmation',async()=>{
  const faces=()=>{const result=plain(fixture.model.result);Object.assign(result.summary,{source_placement:null,source_z:null,bottom:null,top:null,generated_faces:[],missing:[],face_count:2});return result;};
  const h=p118({previewResult:faces}),uses=[{id:'1',orientation:'1',purpose:'boundary'},{id:'2',orientation:'-1',purpose:'calculation-cap'}];
  const dialog=h.sandbox.dialog,listAll=dialog.querySelectorAll,findOne=dialog.querySelector;
  dialog.querySelectorAll=selector=>selector==='[data-sm-face]:checked'?uses.map(use=>({dataset:{smFace:use.id}})):listAll(selector);
  dialog.querySelector=selector=>{const match=/^\[data-sm-(orientation|purpose)="(\d+)"\]$/.exec(selector);
    return match?{value:uses.find(use=>use.id===match[2])[match[1]]}:findOne(selector);};
  h.$('smMode').value='faces';await h.sandbox.preview();
  assert.equal(h.state.phase,'preview',JSON.stringify(h.messages.at(-1)));
  assert.deepEqual(plain(h.requests.at(-1).uses),[{placement_id:1,orientation:1,purpose:'boundary'},{placement_id:2,orientation:-1,purpose:'calculation-cap'}]);
  const list=h.$('smGeneratedFaces').innerHTML;
  assert.equal((list.match(/<li>/g)||[]).length,2,'P118_SPACE_FACES_REVIEW_LISTS_EXPLICIT_USES');
  assert.match(list,/#1 · \+1 · 實際邊界/,'P118_SPACE_FACES_REVIEW_LISTS_EXPLICIT_USES');
  assert.match(list,/#2 · −1 · 僅作體積計算封口/,'P118_SPACE_FACES_REVIEW_LISTS_EXPLICIT_USES');
  assert.match(h.$('smCommitSummary').textContent,/1 面實際邊界、1 面計算封口/,'P118_SPACE_FACES_REVIEW_COUNTS_PURPOSES');
  const plan=p118();await plan.sandbox.preview();
  assert.equal((plan.$('smGeneratedFaces').innerHTML.match(/<li>/g)||[]).length,fixture.model.result.summary.generated_faces.length,'P118_SPACE_PLAN_REVIEW_UNCHANGED');
});
