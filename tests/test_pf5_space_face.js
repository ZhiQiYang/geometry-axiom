'use strict';
/* D41a / I52a / R41a (decision package item 10, H4-9 redone with 562-2).
 *
 * The saved-model face list carries its original per-face entry again, but only
 * once the operation capability saved-space-finish-copy/1 is declared. The
 * entry reads the face from the server (which rebuilds the saved model), asks
 * for every explicit choice including the required retreat d, previews one
 * native candidate and confirms it as one history entry. No model frame ever
 * reaches a finish draft: the created D41 holds its own frame in World (562-2).
 * Local Node checks; the Chromium walkthrough is separate evidence.
 */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),test=require('node:test');
const web=path.join(__dirname,'../geometry-web'),file=path.join(web,'panel-fill-space-face.js');
const product=require(file),clone=value=>JSON.parse(JSON.stringify(value));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const CAPABILITY='saved-space-finish-copy/1';
const SOURCE_FRAME={origin:[0,0,2800],U:'+X',V:'+Y',N:'+Z'};
const REGION={outline:[[17,-23],[137,-23],[137,77],[17,77]],holes:[[[37,-3],[37,17],[57,17],[57,-3]]]};
function record(){
  return {id:'opaque-saved-model',name:'真實頂面與貫通孔',source:{boundary_id:1},input:{mode:'plan'},
    result:{space:{schema:'native-verified-fixture'},summary:{generated_faces:[{placement_id:902,purpose:'boundary',label:'頂面',orientation:1},{placement_id:903,purpose:'calculation-cap',label:'計算封口',orientation:1}]}}};
}
function readReply(placementId=902){
  return {ok:true,source:{schema:'saved-space-finish-copy-read/1',modelId:'opaque-saved-model',modelName:'真實頂面與貫通孔',
    faceKey:{kind:'generated-face',placementId},purpose:'boundary',orientation:1,label:'頂面',frame:clone(SOURCE_FRAME),region:clone(REGION),
    sourceSha256:'a'.repeat(64),inputSha256:'b'.repeat(64),resultSha256:'c'.repeat(64)},
    native:{capability:CAPABILITY,declared:true,revision:8,capacity:{}}};
}
// Independent of the product: D41a O_t=O_s-d*n, n=s*N with N=+Z.
const expectedTarget=(side,retreat)=>({origin:[0,0,2800-retreat*side],U:'+X',V:'+Y',N:'+Z'});
function previewReply(target,token=41,change=null){
  const frame=expectedTarget(target.structureSide,target.retreat),created={
    boundary:{id:2,kind:target.kind,outline:{vertices:clone(REGION.outline),fixity:clone(target.fixity.outline)},
      holes:REGION.holes.map((hole,i)=>({vertices:clone(hole),fixity:clone(target.fixity.holes[i])}))},
    placement:{id:2,boundaryId:2,frame:clone(frame)},
    finishSurface:{id:5,boundaryId:2,name:target.name,frame:clone(frame),structureSide:target.structureSide,obstacles:clone(target.obstacles)}};
  const reply={ok:true,preview:{token,valid:true,revision:8,schema:'saved-space-finish-copy-preview/1',capability:CAPABILITY,
    retreat:{distance:target.retreat,structureSide:target.structureSide,n:target.structureSide===1?'+Z':'-Z',direction:target.retreat?'-n':'coplanar'},
    sourceFrame:clone(SOURCE_FRAME),targetFrame:clone(frame),created,
    provenance:{schema:'saved-space-finish-provenance/1',modelId:'opaque-saved-model',inputSha256:'b'.repeat(64),resultSha256:'c'.repeat(64),
      faceKey:{kind:'generated-face',placementId:902},sourceSha256:'a'.repeat(64),sourceFrame:clone(SOURCE_FRAME),structureSide:target.structureSide,
      retreat:target.retreat,targetFrame:clone(frame),targets:[{type:'boundary',id:2,definitionSha256:'d'.repeat(64)},
        {type:'placement',id:2,definitionSha256:'e'.repeat(64)},{type:'finish-surface',id:5,definitionSha256:'f'.repeat(64)}]},violations:[]}};
  if(change)change(reply.preview);
  return reply;
}
function environment(options={}){
  const state={context:{},session:'service',phase:'ready',frame:{},view:3,navigation:5,undo:{},redo:null,group:null,
    projectId:'project',contextToken:'context',projectRevision:1,nativeRevision:8};
  const calls=[],e={record:record(),state,calls,leases:0,held:null,snapshots:[]};
  // Mirrors ReferenceWorkspace: an open candidate lease blocks ordinary edits
  // (assertAssemblyIdle); the native confirm takes the lease over.
  e.host={getRecord:()=>e.record,getState:()=>({...state}),assertEditable(){if(state.phase!=='ready')throw new Error('not ready');if(e.held)throw new Error('角材候選尚未結束，請先確認或取消。');},
    read:async body=>{calls.push(['read',clone(body)]);return options.read?options.read(body):readReply(body.faceKey.placementId);},
    obstacles:async()=>[{ref:'c3',name:'柱 3'}],
    beginLease:()=>{if(e.held)throw new Error('lease already held');const lease={id:++e.leases};e.held=lease;calls.push(['lease',lease.id]);return lease;},
    releaseLease:lease=>{if(e.held===lease)e.held=null;calls.push(['release',lease.id]);},
    preview:async body=>{calls.push(['preview',clone(body)]);return options.preview?options.preview(body):previewReply(body.target);},
    prepareConfirmation:(lease,preview)=>calls.push(['prepare',lease.id,preview.token]),
    confirm:async token=>{calls.push(['confirm',token]);e.held=null;return options.confirm?options.confirm(token):{ok:true,history_changed:true,transaction_id:String(token)};},
    cancel:async token=>{calls.push(['cancel',token]);return options.cancel?options.cancel(token):{ok:true,cancelled:true};},
    openCreated:async created=>{calls.push(['open',clone(created)]);return options.openCreated?options.openCreated(created):true;},
    onChange:snapshot=>e.snapshots.push(snapshot)};
  e.of=kind=>calls.filter(call=>call[0]===kind);
  return e;
}
async function choose(entry,values={}){
  const v={name:'頂面完成面',kind:'room_plan',side:'1',retreat:'30',...values};
  for(const field of ['name','kind','side','retreat'])if(v[field]!==undefined)await entry.update(field,v[field]);
  const snap=entry.snapshot();
  for(let edge=0;edge<snap.choices.fixity.outline.length;edge++)await entry.update('fixity',{loop:0,edge,value:edge===1?'FREE':'FIXED'});
  for(let h=0;h<snap.choices.fixity.holes.length;h++)for(let edge=0;edge<snap.choices.fixity.holes[h].length;edge++)await entry.update('fixity',{loop:h+1,edge,value:'FIXED'});
}
async function confirmable(options={},values={}){
  const e=environment(options),entry=product.create(e.host);
  await entry.prepare(902);await choose(entry,values);assert.equal(await entry.preview(),true,'D41A_FIXTURE_CONFIRMABLE');
  return {e,entry};
}

// ---- Entry, handler and 562-2 guards (rewritten from the H4-9 "no entry" guards) ----
function renderFaces(declared){
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const start=source.indexOf('  function renderResult('),end=source.indexOf('  function drawResult(',start);
  assert.ok(start>=0&&end>start,'D41A_REAL_RENDERER_EXTRACTED');
  const nodes=new Map();const node=id=>{if(!nodes.has(id))nodes.set(id,{options:[],dataset:{},after(){},replaceChildren(){}});return nodes.get(id);};
  const r=record(),state={input:{mode:'plan'},createdId:r.id,readonly:false,editing:null,spaceFinishCopyDeclared:declared};
  const context={state,$:node,metric:()=>'',esc,drawResult(){},wallRequirementMissing:()=>false,
    dialog:{querySelector:()=>({append(){}})},PanelFillSpaceFace:product,window:{PanelFillSpaceFace:product}};
  vm.runInNewContext(source.slice(start,end)+'\nrenderResult(result);',{...context,result:{summary:{...r.result.summary,closed:true,face_count:2,bottom:0,top:2800},space:{}}});
  return node('smGeneratedFaces').innerHTML;
}
test('D41A_SPACE_FACE_ENTRY_ORIGINAL_POSITION_ONLY_WHEN_DECLARED: the face list shows the per-face entry only for boundary faces once the capability is declared',()=>{
  const hidden=renderFaces(false);
  assert.match(hidden,/#902/,'D41A_RENDERER_STILL_LISTS_REAL_CEILING');
  assert.match(hidden,/#903/,'D41A_RENDERER_STILL_LISTS_CALCULATION_CAP');
  assert.doesNotMatch(hidden,/data-sm-finish-face|<button/,'D41A_NO_ENTRY_BEFORE_DECLARATION');
  const shown=renderFaces(true),items=shown.split('</li>').filter(Boolean);
  assert.equal(items.length,2,'D41A_ONE_ROW_PER_FACE');
  assert.match(items[0],/#902[\s\S]*<button type="button" class="sm-button" data-sm-finish-face="902">完成面與鋪排…<\/button>$/,'D41A_ENTRY_IN_ORIGINAL_ROW_POSITION');
  assert.doesNotMatch(items[1],/data-sm-finish-face/,'D41A_CALCULATION_CAP_HAS_NO_ENTRY');
  assert.equal((shown.match(/<button/g)||[]).length,1,'D41A_NO_OTHER_NEW_ENTRY');
});
test('D41A_ENTRY_CLICK_GATED_BY_DECLARATION: a forced click reaches the controller only when the capability is declared',()=>{
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  assert.equal(/SPACE_FACE_COPY_ENABLED/.test(source),false,'D41A_OLD_DISABLED_GATE_REMOVED');
  const start=source.indexOf("  $('smGeneratedFaces').addEventListener('click'"),end=source.indexOf("  dialog.addEventListener('close'",start);
  assert.ok(start>=0&&end>start,'D41A_REAL_HANDLERS_EXTRACTED');
  for(const declared of [false,true]){
    const listeners=[],calls=[];const pane={addEventListener:(type,fn)=>listeners.push(['pane',type,fn])};
    const forced={disabled:false,dataset:{smFinishFace:'902'},closest:selector=>selector==='[data-sm-finish-face]'?forced:null};
    const controller={prepare:async id=>{calls.push(['prepare',id]);}};
    vm.runInNewContext(source.slice(start,end),{finishFacePane:pane,finishFaceEntry:null,$:()=>({addEventListener:(type,fn)=>listeners.push(['faces',type,fn])}),
      finishFaceController:()=>{calls.push(['controller']);return controller;},spaceFinishCopyAvailable:()=>declared,message(){},Number});
    const faces=listeners.filter(([owner,type])=>owner==='faces'&&type==='click');
    assert.equal(faces.length,1,'D41A_ONE_FACE_LIST_LISTENER');
    faces[0][2]({target:forced});
    assert.deepEqual(calls,declared?[['controller'],['prepare',902]]:[],'D41A_FORCED_CLICK_'+(declared?'DECLARED_PREPARES':'UNDECLARED_ZERO_CALLS'));
    for(const [owner,type,fn] of listeners.filter(([owner])=>owner==='pane'))
      fn({target:{dataset:{},closest:()=>({})}});
    assert.equal(calls.filter(c=>c[0]!=='controller'&&c[0]!=='prepare').length,0,'D41A_PANE_WITHOUT_ENTRY_ZERO_CALLS');
  }
});
// 562-2 (decision package item 10): the earlier closure kept one gated model
// frame producer (s.spaceFace). D41a removes it: the created D41 stores its own
// retreated frame in World and the finish form reads only that record.
test('D41A_562_2_NO_MODEL_FRAME_PREFILL_PATH: no product carries a model frame into a finish draft',()=>{
  const files=fs.readdirSync(web).filter(name=>name.endsWith('.js')&&!/test|^cdp_/.test(name));
  assert.deepEqual(files.filter(name=>/\bspaceFace\b/.test(fs.readFileSync(path.join(web,name),'utf8'))),[],'562_2_NO_SPACE_FACE_CARRIER');
  const form=fs.readFileSync(path.join(web,'panel-fill-workspace.js'),'utf8'),start=form.indexOf('  function selectFinish('),end=form.indexOf('  function selectFill(',start);
  assert.ok(start>=0&&end>start,'562_2_REAL_SELECT_FINISH');
  for(const [label,records] of [['NEW_FACE',[]],['WORLD_D41',[{id:5,boundaryId:2,name:'頂面完成面',frame:expectedTarget(1,30),structureSide:1,obstacles:[]}]]]){
    const s={snapshot:{finishSurfaces:records},ids:{finishSurface:7},spaceFace:{frame:SOURCE_FRAME}};
    vm.runInNewContext(form.slice(start,end)+'\nselectFinish(s,'+JSON.stringify(records.length?'5':'new')+');',{s,list:v=>Array.isArray(v)?v:[],A:{definition:r=>r},clone,finishRecords:s=>s.snapshot.finishSurfaces,fillRecords:()=>[],selectFill(){}});
    assert.deepEqual(clone(s.draft.origin),records.length?['0','0','2770']:['','',''],'562_2_DRAFT_FRAME_ONLY_FROM_WORLD_'+label);
    assert.equal(s.draft.side,records.length?'1':'','562_2_SIDE_ONLY_FROM_WORLD_'+label);
  }
  for(const name of files.filter(name=>name!=='panel-fill-workspace.js'))
    for(const call of fs.readFileSync(path.join(web,name),'utf8').match(/PanelFillWorkspace\.open\([^)]*\)/g)||[])
      assert.doesNotMatch(call,/frame|origin|spaceFace|source/,'562_2_NO_OPEN_WITH_MODEL_VALUE '+name+': '+call);
  const space=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  assert.deepEqual(space.match(/PanelFillWorkspace\.open\([^)]*\)/g),['PanelFillWorkspace.open(id,null,null,{isCurrent:current})'],'562_2_CREATED_FACE_NAVIGATION_ONLY');
  assert.doesNotMatch(fs.readFileSync(file,'utf8'),/PanelFillWorkspace|draft/,'562_2_CONTROLLER_NEVER_TOUCHES_THE_FORM');
});
test('D41A_PANE_DISCLOSES_VERSION_RETREAT_AND_INDEPENDENCE: the preview names the model version, retreat direction and distance, and that the face does not follow the model',async()=>{
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8'),start=source.indexOf('  const frameText='),end=source.indexOf('  async function spaceFinishPost(',start);
  assert.ok(start>=0&&end>start,'D41A_REAL_PANE_RENDERER');
  const render=snapshot=>{
    const pane={hidden:true,innerHTML:'',contains:()=>false,querySelectorAll:()=>[]},faces={querySelectorAll:()=>[]};
    vm.runInNewContext(source.slice(start,end)+'\nrenderFinishFaceSource(value);',{value:snapshot,$:id=>id==='smGeneratedFaces'?faces:pane,esc,
      PanelFillSpaceFace:product,document:{activeElement:null},state:{createdId:'opaque-saved-model',editing:null}});
    return pane;
  };
  const {entry}=await confirmable(),pane=render(entry.snapshot()),html=pane.innerHTML;
  assert.equal(pane.hidden,false);
  assert.match(html,/保存模型 opaque-saved-model 的此版（輸入 bbbbbbbbbbbb…、結果 cccccccccccc…）/,'D41A_DISCLOSES_MODEL_VERSION');
  assert.match(html,/沿 \+Z 的反方向退縮 30 mm（s＝\+1）/,'D41A_DISCLOSES_RETREAT_DIRECTION_AND_DISTANCE');
  assert.match(html,/新面框架：原點 0、0、2770 mm/,'D41A_DISCLOSES_TARGET_FRAME');
  assert.match(html,/不隨此模型變動/,'D41A_DISCLOSES_INDEPENDENCE');
  assert.match(html,/之後不隨模型變動/,'D41A_PREVIEW_REPEATS_INDEPENDENCE');
  assert.match(html,/placeholder="必填，可填 0" value="30"/,'D41A_RETREAT_FIELD_HAS_NO_DEFAULT');
  assert.equal((html.match(/class="sm-help"/g)||[]).length,1,'UI_SLIM_ONE_RESIDENT_HELP_BLOCK');
  const zero=await confirmable({},{retreat:'0'});
  assert.match(render(zero.entry.snapshot()).innerHTML,/d＝0，新面與來源面共面/,'D41A_DISCLOSES_EXPLICIT_ZERO');
  const fresh=environment(),idle=product.create(fresh.host);await idle.prepare(902);
  assert.match(render(idle.snapshot()).innerHTML,/data-sm-sfc="retreat" inputmode="numeric" autocomplete="off" placeholder="必填，可填 0" value=""/,'D41A_RETREAT_STARTS_EMPTY');
});
test('D41A_OPEN_CREATED_NAVIGATION_OWNS_EVERY_AWAIT: late render, focus or form reads cannot navigate a different session',async()=>{
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8'),start=code.indexOf('  async function openCreatedFinishFace('),end=code.indexOf('  async function settleSpaceFinishCopy(',start);
  assert.ok(start>=0&&end>start,'D41A_REAL_NAVIGATION_EXTRACTED');
  for(const changeAt of ['none','render','focus','form']){
    const r=record(),oc={navigationSequence:5,focus:null,edit:null},state={sequence:3},calls=[];
    const pin={context:{},session:'service',phase:'ready',frame:{},view:3,navigation:5,undo:{},redo:null,group:null,projectId:'p',contextToken:'c',projectRevision:4,nativeRevision:8};
    const context={state,oc,finishFaceOperationState:()=>({...pin,navigation:oc.navigationSequence}),finishFaceRecord:()=>r,ReferenceWorkspace:{getSpaceModels:()=>[r]},
      renderObjects:async options=>{calls.push('render');assert.equal(options.persistPositions,false);assert.ok(options.current());if(changeAt==='render')pin.session='changed';},
      close:()=>calls.push('close'),enterFocus:async(type,id)=>{calls.push(['focus',type,id]);oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};if(changeAt==='focus')oc.navigationSequence++;},
      fiShowTab:()=>calls.push('tab'),PanelFillWorkspace:{open:async(...args)=>{calls.push('form');assert.equal(args.length,4);assert.deepEqual(args.slice(0,3),[2,null,null]);
        assert.deepEqual(Object.keys(args[3]),['isCurrent'],'D41A_OPEN_CARRIES_NO_MODEL_VALUE');assert.ok(args[3].isCurrent());if(changeAt==='form')pin.session='changed';return true;}},
      innerWidth:390,openPanel:()=>calls.push('drawer'),$:()=>null};
    vm.runInNewContext(code.slice(start,end)+'\nglobalThis.run=openCreatedFinishFace;',context);
    const result=await context.run({boundaryId:2,placementId:2,finishId:5,name:'頂面完成面'});
    assert.equal(result,changeAt==='none','D41A_STALE_NAVIGATION_REJECTED_'+changeAt);
    if(changeAt==='none')assert.deepEqual(calls,['render','close',['focus','face',2],'tab','form','drawer'],'D41A_OPENS_CREATED_FACE');
    if(changeAt==='render')assert.deepEqual(calls,['render'],'D41A_LATE_RENDER_ZERO_NAVIGATION');
    if(changeAt==='focus')assert.deepEqual(calls,['render','close',['focus','face',2]],'D41A_LATE_FOCUS_ZERO_FORM');
    if(changeAt==='form')assert.ok(!calls.includes('drawer'),'D41A_LATE_FORM_ZERO_PRESENTATION');
  }
});

// ---- Controller (the value take itself) ----
test('D41A_SOURCE_ONLY_FROM_SERVER_READ: the read must be the selected boundary face of this model version with a declared native capability',()=>{
  const r=record(),source=product.checkedSource(readReply(),r,902);
  assert.deepEqual(source.frame,SOURCE_FRAME,'D41A_EXACT_SOURCE_FRAME');
  assert.deepEqual(source.region,REGION,'D41A_ALL_LOOPS');
  assert.equal(source.revision,8,'D41A_NATIVE_REVISION_PINNED');
  assert.equal(product.checkedSource(readReply(0),r,0).faceKey.placementId,0,'D41A_ZERO_PLACEMENT_ID_LEGAL');
  for(const [label,change] of [
    ['CAP',x=>x.source.purpose='calculation-cap'],['MODEL',x=>x.source.modelId='other'],['FACE',x=>x.source.faceKey.placementId=903],
    ['HASH',x=>x.source.sourceSha256='A'.repeat(64)],['UNDECLARED',x=>x.native.declared=false],['CAPABILITY',x=>x.native.capability=null],
    ['LEFT_HANDED',x=>x.source.frame.N='-Z'],['FRACTION',x=>x.source.frame.origin[2]=2800.5],['HOLES',x=>x.source.region.holes=null],
    ['REFUSED',x=>{x.ok=false;x.message='SOURCE_ROLE';}]]){
    const reply=readReply();change(reply);
    assert.throws(()=>product.checkedSource(reply,r,902),Error,'D41A_SOURCE_REFUSED_'+label);
  }
});
test('D41A_RETREAT_REQUIRED_NO_DEFAULT: an empty, negative or fractional d never yields a candidate; an explicit 0 does',async()=>{
  const e=environment(),entry=product.create(e.host);
  await entry.prepare(902);
  assert.deepEqual(e.of('read'),[['read',{record:record(),faceKey:{kind:'generated-face',placementId:902}}]],'D41A_READ_SENDS_RECORD_AND_TYPED_FACE_KEY_ONLY');
  assert.equal(entry.snapshot().choices.retreat,'','D41A_RETREAT_STARTS_EMPTY');
  assert.equal(entry.snapshot().choices.side,'','D41A_SIDE_STARTS_EMPTY');
  await choose(entry,{retreat:undefined});
  assert.equal(await entry.preview(),false,'D41A_EMPTY_RETREAT_NO_CANDIDATE');
  assert.ok(entry.snapshot().missing.includes('請明填退縮距離 d（mm，可明填 0）；未填不會預設為 0。'),'D41A_RETREAT_REQUIRED_MESSAGE');
  for(const bad of ['-1','12.5','01','3e1',' ','30mm']){
    await entry.update('retreat',bad);assert.equal(await entry.preview(),false,'D41A_RETREAT_REFUSED_'+bad);
  }
  assert.equal(e.of('preview').length+e.of('lease').length,0,'D41A_NO_CANDIDATE_WITHOUT_EXPLICIT_D');
  await entry.update('retreat','0');assert.equal(await entry.preview(),true);
  assert.equal(e.of('preview')[0][1].target.retreat,0,'D41A_EXPLICIT_ZERO_SENT_AS_INTEGER_ZERO');
  assert.deepEqual(e.of('preview')[0][1].expected,{inputSha256:'b'.repeat(64),resultSha256:'c'.repeat(64),sourceSha256:'a'.repeat(64)},'D41A_PREVIEW_PINS_READ_FINGERPRINTS');
  assert.equal(e.of('preview')[0][1].expectedRevision,8,'D41A_PREVIEW_PINS_NATIVE_REVISION');
  assert.equal(Object.hasOwn(e.of('preview')[0][1],'source'),false,'D41A_CLIENT_NEVER_SENDS_SOURCE_VALUES');
});
test('D41A_EVERY_TARGET_CHOICE_IS_EXPLICIT: name, kind, side, each edge fixity are required; obstacles start empty',async()=>{
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);
  assert.deepEqual(entry.snapshot().choices,{name:'',kind:'',side:'',retreat:'',obstacles:[],fixity:{outline:['','','',''],holes:[['','','','']]}},'D41A_NOTHING_DEFAULTED');
  await entry.update('retreat','30');assert.equal(await entry.preview(),false);
  assert.deepEqual(entry.snapshot().missing,['請填新面名稱。','請明選邊界分類。','請明選結構側 s。','請逐邊明選固定或自由（外環與每個孔環）。'],'D41A_ALL_MISSING_NAMED');
  await choose(entry);await entry.update('fixity',{loop:1,edge:3,value:''});assert.equal(await entry.preview(),false,'D41A_ONE_HOLE_EDGE_MISSING');
  await entry.update('fixity',{loop:1,edge:3,value:'FIXED'});await entry.update('obstacle',{ref:'c3',checked:true});assert.equal(await entry.preview(),true);
  assert.deepEqual(e.of('preview')[0][1].target,{name:'頂面完成面',kind:'room_plan',structureSide:1,retreat:30,
    fixity:{outline:['FIXED','FREE','FIXED','FIXED'],holes:[['FIXED','FIXED','FIXED','FIXED']]},obstacles:['c3']},'D41A_EXACT_TARGET_SENT');
});
test('D41A_PREVIEW_CHECKED_AGAINST_SOURCE_AND_CHOICES: a candidate that differs from the read source or the formula is cancelled, never confirmable',async()=>{
  for(const [label,change] of [
    ['WRONG_DIRECTION',p=>{p.targetFrame.origin[2]=2830;p.provenance.targetFrame.origin[2]=2830;p.created.placement.frame.origin[2]=2830;p.created.finishSurface.frame.origin[2]=2830;}],
    ['AXES_FLIPPED',p=>{p.targetFrame.N='-Z';}],['MODEL',p=>{p.provenance.modelId='other';}],['DROPPED_HOLE',p=>{p.created.boundary.holes=[];}],
    ['FIXITY',p=>{p.created.boundary.outline.fixity=['FIXED','FIXED','FIXED','FIXED'];}],['NAME',p=>{p.created.finishSurface.name='別名';}],
    ['UNDECLARED',p=>{p.capability=null;}],['FOREIGN_BOUNDARY',p=>{p.created.finishSurface.boundaryId=1;}]]){
    const e=environment({preview:body=>previewReply(body.target,41,change)}),entry=product.create(e.host);await entry.prepare(902);await choose(entry);
    const outcome=await entry.preview().then(()=>'accepted',error=>error.message);
    assert.match(outcome,/不符|不完整/,'D41A_CANDIDATE_MISMATCH_REFUSED_'+label);
    assert.deepEqual(e.of('cancel'),[['cancel',41]],'D41A_MISMATCH_CANCELS_NATIVE_CANDIDATE_'+label);
    assert.deepEqual(e.of('release'),[['release',1]],'D41A_MISMATCH_RELEASES_LEASE_'+label);
    assert.equal(e.of('prepare').length,0,'D41A_MISMATCH_NOT_BOUND_'+label);
    await assert.rejects(entry.confirm(),/沒有可確認的候選/);assert.equal(e.of('confirm').length,0,'D41A_MISMATCH_ZERO_CONFIRM_'+label);
  }
});
test('D41A_REFUSED_CANDIDATE_IS_CANCELLED: native refusal is shown and its token cancelled; nothing is confirmable',async()=>{
  const e=environment({preview:()=>({ok:true,preview:{token:44,valid:false,revision:8,schema:'saved-space-finish-copy-preview/1',capability:CAPABILITY,
    violations:[{status:'INVALID',code:'INVALID',clause:'D41',message:'障礙 c99 不存在'}]}})}),entry=product.create(e.host);
  await entry.prepare(902);await choose(entry);assert.equal(await entry.preview(),false);
  assert.equal(entry.snapshot().phase,'refused');assert.match(entry.snapshot().reason,/c99/);
  assert.deepEqual(e.of('cancel'),[['cancel',44]]);assert.equal(e.of('confirm').length,0);
});
test('I52A_CANCEL_ZERO_WRITE: cancelling a confirmable candidate cancels its token, releases the lease and never confirms',async()=>{
  const {e,entry}=await confirmable();
  assert.deepEqual(e.of('prepare'),[['prepare',1,41]],'I52A_CANDIDATE_BOUND_TO_LEASE');
  assert.equal(await entry.cancel(),true);
  assert.deepEqual(e.of('cancel'),[['cancel',41]],'I52A_CANCEL_NATIVE_TOKEN');
  assert.deepEqual(e.of('release'),[['release',1]],'I52A_CANCEL_RELEASES_LEASE');
  assert.equal(e.of('confirm').length,0,'I52A_CANCEL_ZERO_CONFIRM');
  assert.deepEqual(e.record,record(),'I52A_SAVED_MODEL_UNCHANGED');
  assert.equal(entry.snapshot().phase,'empty');
});
test('I52A_INPUT_CHANGE_EXPIRES_CANDIDATE: changing s, d or any other input cancels the candidate before the value changes',async()=>{
  for(const [field,value] of [['retreat','40'],['side','-1'],['name','新名'],['kind','unspecified'],['fixity',{loop:0,edge:0,value:'FREE'}],['obstacle',{ref:'c3',checked:true}]]){
    const {e,entry}=await confirmable();
    assert.equal(await entry.update(field,value),true);
    assert.equal(e.of('cancel').length,1,'I52A_CHANGED_'+field+'_CANCELS');
    assert.deepEqual(e.of('cancel'),[['cancel',41]]);
    assert.equal(entry.snapshot().phase,'choosing');assert.equal(entry.snapshot().preview,null);
    await assert.rejects(entry.confirm(),/沒有可確認的候選/,'I52A_CHANGED_'+field+'_NOT_CONFIRMABLE');
    assert.equal(e.of('confirm').length,0);
  }
});
test('I52A_STALE_CONTEXT_DURING_PREVIEW: a model or definition change while the candidate is built cancels it',async()=>{
  for(const change of ['model','nativeRevision','session']){
    let e;e=environment({preview:body=>{if(change==='model')e.record.name='其他內容';else e.state[change]=change==='nativeRevision'?9:'other';return previewReply(body.target);}});
    const entry=product.create(e.host);await entry.prepare(902);await choose(entry);
    await assert.rejects(entry.preview(),/已改變/,'I52A_STALE_'+change);
    assert.deepEqual(e.of('cancel'),[['cancel',41]],'I52A_STALE_CANCELS_'+change);assert.equal(e.of('prepare').length,0);
  }
});
test('I52A_SOURCE_CHANGE_BEFORE_CONFIRM_EXPIRES_CANDIDATE: a changed record, project or World between preview and confirm cancels the token and never confirms',async()=>{
  for(const change of ['model','projectRevision','nativeRevision','session']){
    const {e,entry}=await confirmable();
    if(change==='model')e.record={...e.record,result:{...e.record.result,changed:true}};else e.state[change]=change==='session'?'other':e.state[change]+1;
    await assert.rejects(entry.confirm(),/已改變/,'I52A_CONFIRM_EXPIRED_'+change);
    assert.equal(e.of('confirm').length,0,'I52A_EXPIRED_NEVER_CONFIRMS_'+change);
    assert.deepEqual(e.of('cancel'),[['cancel',41]],'I52A_EXPIRED_TOKEN_CANCELLED_'+change);
    assert.equal(e.held,null,'I52A_EXPIRED_LEASE_RELEASED_'+change);
    const snap=entry.snapshot();
    assert.equal(snap.source,null,'I52A_EXPIRED_REQUIRES_NEW_READ_'+change);assert.equal(snap.preview,null);
    await assert.rejects(entry.confirm(),/沒有可確認的候選/,'I52A_EXPIRED_NO_LATE_CONFIRM_'+change);assert.equal(e.of('confirm').length,0);
  }
});
test('I52A_CONFIRM_ONE_COMMIT_AND_OPEN: one confirm of the same token, then the created D41 is opened',async()=>{
  const {e,entry}=await confirmable();
  assert.equal(await entry.confirm(),true);
  assert.deepEqual(e.of('confirm'),[['confirm',41]],'I52A_ONE_CONFIRM_SAME_TOKEN');
  assert.deepEqual(e.of('open'),[['open',{boundaryId:2,placementId:2,finishId:5,name:'頂面完成面'}]],'I52A_OPENS_CREATED_TARGETS');
  assert.equal(e.of('cancel').length,0);assert.equal(e.of('release').length,0,'I52A_CONFIRM_LEASE_TRANSFERRED');
  assert.equal(entry.snapshot().phase,'opened');
  await assert.rejects(entry.confirm(),/沒有可確認的候選/,'I52A_NO_SECOND_COMMIT');assert.equal(e.of('confirm').length,1);
});
test('I52A_LOST_CONFIRM_REPLY_SETTLED_BY_SAME_OPERATION_ID: no resend, no rollback claim; the recovered receipt decides once',async()=>{
  const {e,entry}=await confirmable({confirm:()=>({ok:false,transport:true,sent:true,error:'回覆遺失'})});
  assert.equal(await entry.confirm(),false);
  const unknown=entry.snapshot();assert.equal(unknown.phase,'unknown');assert.equal(unknown.uncertain,true);
  assert.match(unknown.reason,/不重送、不宣稱已回滾/,'I52A_UNKNOWN_DOES_NOT_CLAIM_ROLLBACK');
  const again=await entry.confirm().then(()=>'resent',()=>'refused');
  assert.equal(again,'refused','I52A_UNKNOWN_NO_RESEND');
  assert.equal(e.of('confirm').length,1,'I52A_UNKNOWN_SENT_ONCE');
  await assert.rejects(entry.preview(),/尚未結束/,'I52A_UNKNOWN_NO_NEW_CANDIDATE');
  assert.equal(await entry.cancel(),false,'I52A_UNKNOWN_CANNOT_ABANDON');
  assert.equal(await entry.settle('space-finish-copy-confirm 99',{ok:true,history_changed:true}),false,'I52A_FOREIGN_RECEIPT_NOT_ADOPTED');
  const fresh=await confirmable({confirm:()=>({ok:false,transport:true})});await fresh.entry.confirm();
  assert.equal(await fresh.entry.settle('space-finish-copy-confirm 41',{ok:true,history_changed:true,transaction_id:'41'}),true);
  assert.equal(fresh.entry.snapshot().phase,'opened');
  assert.deepEqual(fresh.e.of('confirm'),[['confirm',41]],'I52A_RECOVERED_COMMIT_SENT_ONCE');
  assert.deepEqual(fresh.e.of('open'),[['open',{boundaryId:2,placementId:2,finishId:5,name:'頂面完成面'}]],'I52A_RECOVERED_COMMIT_OPENS_ONCE');
  assert.equal(fresh.e.of('cancel').length,0,'I52A_RECOVERED_COMMIT_NOT_CANCELLED');
});
test('I52A_LOST_CONFIRM_NOT_COMMITTED: a recovered refusal ends the candidate without writing or opening',async()=>{
  const {e,entry}=await confirmable({confirm:()=>({ok:false,transport:true})});await entry.confirm();
  assert.equal(await entry.settle('space-finish-copy-confirm 41',{ok:false,error:'候選已過期'}),false);
  assert.equal(entry.snapshot().phase,'refused');assert.match(entry.snapshot().reason,/場景保持原狀/);
  assert.equal(e.of('open').length,0);assert.deepEqual(e.of('confirm'),[['confirm',41]]);
});
test('I52A_LOST_PREVIEW_REPLY_RECOVERED_AND_CANCELLED: a recovered preview is never resumed; its token is cancelled and inputs kept',async()=>{
  const e=environment({preview:()=>{throw Object.assign(new Error('預覽結果尚未取得。'),{uncertain:true});}}),entry=product.create(e.host);
  await entry.prepare(902);await choose(entry);
  await assert.rejects(entry.preview(),/尚未取得/);
  assert.equal(entry.snapshot().phase,'unknown');assert.equal(entry.snapshot().uncertain,true);
  assert.equal(await entry.cancel(),false,'I52A_LOST_PREVIEW_CANNOT_ABANDON_LEASE');
  assert.equal(await entry.settle('space-finish-copy-preview 7c9e6679-7425-40de-944b-e07fc1f90ae7',previewReply(product.target(entry.snapshot().choices,entry.snapshot().source).target,57)),false);
  assert.deepEqual(e.of('cancel'),[['cancel',57]],'I52A_RECOVERED_PREVIEW_CANCELLED');
  assert.deepEqual(e.of('release'),[['release',1]],'I52A_RECOVERED_PREVIEW_RELEASES_LEASE');
  assert.equal(entry.snapshot().phase,'choosing');assert.equal(entry.snapshot().choices.retreat,'30','I52A_INPUTS_KEPT');
  assert.equal(e.of('confirm').length,0);
});

// ---- The finish form after creation (rewritten SPACE11 cases: navigation only, no copied frame) ----
{
const frame=expectedTarget(1,30);
const placement={id:2,boundary:2,origin:frame.origin,u:[1,0,0],v:[0,1,0],normal:[0,0,1]};
const finish={id:5,boundaryId:2,name:'頂面完成面',frame,structureSide:1,obstacles:[]};
function fixture({placements=[],finishes=[finish]}={}) {
  const r=record(),state={sequence:3},oc={focus:null,edit:null,navigationSequence:5};
  const pin={context:{},projectId:'project',contextToken:'context',session:'bridge',phase:'ready',frame:{},view:state.sequence,undo:{},redo:null,group:null,projectRevision:4,nativeRevision:8};
  const sessions=[],requests=[],drawer=[],hooks={afterRead:null},incarnations=new Map([[2,{id:'first'}]]);
  let modelVisible=true,returned;
  const api={context:()=>pin.context,getProjectState:()=>({id:pin.projectId,contextToken:pin.contextToken}),getSpaceModels:()=>[r],history:{frame:{ids:incarnations}}};
  class Session {
    constructor(boundaryId){this.boundaryId=boundaryId;this.owner={...pin,incarnation:incarnations.get(boundaryId)};this.phase='loading';
      this.ids={finishSurface:6,panelFill:2,placement:3};this.snapshot={finishSurfaces:clone(finishes),panelFills:[],derivedPlacements:[]};
      this.placements=clone(placements);this.sources={parameters:[]};this.objects={};this.contract={};sessions.push(this);}
    async read(){if(hooks.afterRead)await hooks.afterRead();this.phase='editing';}
    close(){this.retired=true;return true;}
    invalidate(reason){this.retired=true;this.phase='invalid';this.reason=reason;}
    assertCurrent(){assert.equal(this.owner.context,pin.context);}
    changed(){this.dirty=true;this.phase='editing';}
  }
  const window={addEventListener(){},PanelFillAdapter:{clone,Session,canonical:JSON.stringify,definition:r=>r||null,isCurrent:owner=>owner.context===pin.context&&owner.session===pin.session},
    EngineeringWorkspace:{open:async options=>{returned=options.onReturn;return true;}}};
  const common={window,oc,ReferenceWorkspace:api,document:{querySelector:()=>null,getElementById:()=>null},connection:pin,innerWidth:390,fiShowTab(){},openPanel:name=>drawer.push(name),
    async apiRequest(cmd){requests.push(cmd);return {ok:false,error:'unexpected '+cmd};}};
  const formCode=fs.readFileSync(path.join(web,'panel-fill-workspace.js'),'utf8'),anchor='  return {open,render,close,';
  assert.equal(formCode.split(anchor).length,2,'SPACE11_ORIGINAL_PANEL_PUBLIC_API');
  assert.match(formCode,/if\(action==='sources'\)\{[\s\S]*?onReturn:\(\)=>resumeFromSource\(bookmark\)/,'SPACE11_EXISTING_MATERIAL_RETURN_CALLBACK');
  vm.runInNewContext(formCode.replace(anchor,'globalThis.window.materialAction = () => act(active, "sources");\n  '+anchor),common);
  const panel=window.PanelFillWorkspace,spaceCode=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const start=spaceCode.indexOf('  async function openCreatedFinishFace('),end=spaceCode.indexOf('  async function settleSpaceFinishCopy(',start);
  assert.ok(start>=0&&end>start,'SPACE11_REAL_CREATED_FACE_CALLER');
  const space={...common,state,PanelFillWorkspace:panel,$:()=>null,finishFaceRecord:()=>modelVisible?r:null,finishFaceOperationState:()=>({...pin,navigation:oc.navigationSequence}),
    renderObjects:async options=>{assert.ok(options.current());},close:()=>{modelVisible=false;},
    enterFocus:async(type,id)=>{oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};}};
  vm.runInNewContext(spaceCode.slice(start,end)+'\nglobalThis.openCreated=openCreatedFinishFace;',space);
  return {oc,pin,window,panel,sessions,requests,drawer,hooks,returned:()=>returned(),open:()=>space.openCreated({boundaryId:2,placementId:2,finishId:5,name:finish.name})};
}
test('SPACE11_CREATED_FACE_REACHES_REAL_FORM_WITH_WORLD_FRAME',async()=>{
  const f=fixture();
  assert.equal(await f.open(),true);assert.equal(f.panel.activeFor(2),true);
  assert.deepEqual(f.requests,[],'SPACE11_NO_EXTRA_FRAME_READ');
  const s=f.sessions.at(-1);assert.equal(s.spaceFace,undefined,'SPACE11_NO_MODEL_FRAME_CARRIER');
  assert.equal(s.selection.finish,5,'SPACE11_CREATED_D41_SELECTED');
  assert.deepEqual(clone(s.draft.origin),['0','0','2770'],'SPACE11_DRAFT_IS_RETREATED_WORLD_FRAME');
  assert.deepEqual([s.draft.U,s.draft.V,s.draft.N,s.draft.side],['+X','+Y','+Z','1']);
  assert.deepEqual(f.drawer,['right']);
});
test('SPACE11_CREATED_FACE_SURVIVES_MATERIAL_RETURN',async()=>{
  const f=fixture();assert.equal(await f.open(),true);
  const before=f.sessions.at(-1);before.draft.name='未提交的鋪排草稿';await f.window.materialAction();
  assert.equal(f.panel.isOpen,false);
  const resumed=await f.returned();assert.ok(resumed,'SPACE11_RETURN_REOPENED');
  assert.equal(resumed.draft.name,'未提交的鋪排草稿');assert.deepEqual(clone(resumed.draft.origin),['0','0','2770'],'SPACE11_RETURN_KEEPS_WORLD_FRAME');
  assert.equal(resumed.spaceFace,undefined);assert.deepEqual(f.requests,[]);
});
test('SPACE11_NO_ORDINARY_PLACEMENT_PREFILL',async()=>{
  function observe(f){let reads=0;f.hooks.afterRead=()=>{const session=f.sessions.at(-1),placements=session.placements;Object.defineProperty(session,'placements',{get(){reads++;return placements;}});};return ()=>reads;}
  const created=fixture({placements:[placement]}),createdReads=observe(created);
  assert.equal(await created.open(),true);assert.equal(createdReads(),0,'SPACE11_CREATED_FACE_READS_NO_PLACEMENT');
  const ordinary=fixture({placements:[placement],finishes:[]}),ordinaryReads=observe(ordinary);ordinary.oc.focus={t:'face',id:2,placementId:2};
  assert.equal(await ordinary.panel.open(2,null),true);
  // 決策包第 6 題第 2 項（D41 公理層.md:853「沒有高度預設」）：普通面不讀放置、不預填框架。
  assert.equal(ordinaryReads(),0,'SPACE11_ORDINARY_FACE_HAS_NO_PLACEMENT_PREFILL');
  const draft=s=>[s.draft.origin,s.draft.U,s.draft.V,s.draft.N,s.draft.side];
  assert.deepEqual(clone(draft(ordinary.sessions.at(-1))),[['','',''],'','','',''],'SPACE11_ORDINARY_FACE_FRAME_STAYS_EXPLICIT');
});
test('SPACE11_B183_GENUINE_BOOKMARK_SURVIVES_FOREIGN_CONTINUATION',async()=>{
  const f=fixture({placements:[placement],finishes:[]});f.oc.focus={t:'face',id:2,placementId:2};
  assert.equal(await f.panel.open(2,null),true);
  const draft=f.sessions.at(-1).draft;
  assert.deepEqual(clone(draft.origin),['','',''],'SPACE11_B183_ORDINARY_FACE_NO_FRAME_PREFILL');
  f.sessions.at(-1).draft.name='未提交的原草稿';await f.window.materialAction();
  assert.equal(f.panel.isOpen,false);assert.equal(f.sessions.length,1);
  const impostor={boundaryId:2,isCurrent:()=>true};
  assert.equal(await f.panel.open(2,null,impostor),false,'SPACE11_FOREIGN_BOOKMARK_REJECTED');
  assert.equal(f.sessions.length,1,'SPACE11_FOREIGN_BOOKMARK_CANNOT_START_SESSION');
  const resumed=await f.returned();assert.equal(resumed,f.sessions.at(-1));assert.equal(f.sessions.length,2);
  assert.equal(resumed.draft.name,'未提交的原草稿','SPACE11_AUTHENTIC_RETURN_PRESERVES_DRAFT');
  assert.equal(f.panel.activeFor(2),true);assert.equal(resumed.phase,'editing');
  assert.equal(await f.returned(),null,'SPACE11_USED_BOOKMARK_CANNOT_REPLAY');
});
test('SPACE11_B183_STALE_SOURCE_RETURN_CANNOT_OPEN_ANOTHER_SESSION',async()=>{
  const f=fixture();f.oc.focus={t:'face',id:2};
  assert.equal(await f.panel.open(2,null),true);await f.window.materialAction();
  f.pin.session='different-bridge';await assert.rejects(f.returned(),/原專案或來源面已變更/);
  assert.equal(f.panel.isOpen,false);assert.equal(f.sessions.length,1);
});
test('SPACE11_EXPIRED_WHILE_READING_CANNOT_ENTER_OR_OPEN_DRAWER',async()=>{
  const f=fixture();let observed=false;f.hooks.afterRead=()=>{observed=true;f.pin.session='different-bridge';};
  assert.equal(await f.open(),false);assert.ok(observed,'SPACE11_REACHED_REAL_READ');
  assert.equal(f.panel.isOpen,false,'SPACE11_EXPIRED_FORM_RETIRED');assert.deepEqual(f.drawer,[]);assert.deepEqual(f.requests,[]);
});
}
