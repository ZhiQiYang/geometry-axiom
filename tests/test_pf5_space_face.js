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
  const calls=[],e={record:record(),state,calls,leases:0,held:null,snapshots:[],worlds:[]};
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
    openCreated:async (created,world)=>{calls.push(['open',clone(created)]);e.worlds.push(world);return options.openCreated?options.openCreated(created):true;},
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
function renderFaces(declared,mode='plan'){
  const source=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const start=source.indexOf('  function renderResult('),end=source.indexOf('  function drawResult(',start);
  assert.ok(start>=0&&end>start,'D41A_REAL_RENDERER_EXTRACTED');
  const nodes=new Map();const node=id=>{if(!nodes.has(id))nodes.set(id,{options:[],dataset:{},after(){},replaceChildren(){}});return nodes.get(id);};
  const r=record(),state={input:{mode},createdId:r.id,readonly:false,editing:null,spaceFinishCopyDeclared:declared};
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
test('D41A_PLAN_MODEL_ONLY: the per-face entry is offered only for a D63 plan model (公理層.md:867); a faces model lists its faces without the entry',()=>{
  const faces=renderFaces(true,'faces');
  assert.match(faces,/#902/,'D41A_FACES_MODEL_STILL_LISTS_FACES');
  assert.doesNotMatch(faces,/data-sm-finish-face|<button/,'D41A_FACES_MODEL_HAS_NO_ENTRY');
  assert.match(renderFaces(true,'plan'),/data-sm-finish-face="902"/,'D41A_PLAN_MODEL_HAS_ENTRY');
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
  assert.match(html,/之後不隨模型變動/,'D41A_PREVIEW_DISCLOSES_INDEPENDENCE');
  assert.match(html,/placeholder="必填，可填 0" value="30"/,'D41A_RETREAT_FIELD_HAS_NO_DEFAULT');
  // 🔒 UI 減重 2026-09-29: the pane adds no resident help block to the dialog; the
  // formula sits in the collapsed 「操作說明與幾何定義」 and the receipt states independence.
  assert.equal((html.match(/class="sm-help"/g)||[]).length,0,'UI_SLIM_PANE_ADDS_NO_RESIDENT_HELP');
  assert.doesNotMatch(html,/新面是獨立定義/,'UI_SLIM_INDEPENDENCE_PARAGRAPH_MERGED_INTO_RECEIPT');
  const none=clone(entry.snapshot());none.obstacles=[];
  const empty=render(none).innerHTML;
  assert.match(empty,/<legend class="sm-field-label">RC 障礙：目前場景沒有柱或樑（空集合）<\/legend>/,'UI_SLIM_RC_STATE_MERGED_INTO_LEGEND');
  assert.equal((empty.match(/class="sm-help"/g)||[]).length,0,'UI_SLIM_NO_RC_HELP_LINE');
  assert.match(html,/<legend class="sm-field-label">明選目前場景的 RC 障礙（未勾即空集合）<\/legend>/,'UI_SLIM_RC_CHOICES_KEEP_LEGEND');
  const zero=await confirmable({},{retreat:'0'});
  assert.match(render(zero.entry.snapshot()).innerHTML,/d＝0，新面與來源面共面/,'D41A_DISCLOSES_EXPLICIT_ZERO');
  const fresh=environment(),idle=product.create(fresh.host);await idle.prepare(902);
  assert.match(render(idle.snapshot()).innerHTML,/data-sm-sfc="retreat" inputmode="numeric" autocomplete="off" placeholder="必填，可填 0" value=""/,'D41A_RETREAT_STARTS_EMPTY');
  // Which actions the pane offers follows the phase. Once the outcome of the created
  // face is settled or unproven there is nothing left to preview or confirm.
  const offered=phase=>{const snap=clone(entry.snapshot());snap.phase=phase;const out=render(snap).innerHTML;
    return ['data-sm-finish-preview','data-sm-finish-confirm','data-sm-finish-open','data-sm-finish-cancel'].filter(name=>out.includes(name)).join(' ');};
  assert.equal(offered('confirmable'),'data-sm-finish-preview data-sm-finish-confirm data-sm-finish-cancel','D41A_CONFIRMABLE_OFFERS_PREVIEW_AND_CONFIRM');
  assert.equal(offered('created'),'data-sm-finish-open data-sm-finish-cancel','D41A_CREATED_OFFERS_ONLY_OPEN');
  for(const phase of ['opening','opened','unverified'])
    assert.equal(offered(phase),'data-sm-finish-cancel','D41A_NO_PREVIEW_OR_CONFIRM_WHEN_'+phase.toUpperCase());
});
test('I52A_NATIVE_REFUSAL_IN_USER_LANGUAGE: a native refusal is stated in Chinese first and keeps the engine\'s own sentence and code',async()=>{
  const refused=async violation=>{
    const e=environment({preview:()=>({ok:true,preview:{token:45,valid:false,revision:8,schema:'saved-space-finish-copy-preview/1',capability:CAPABILITY,violations:[violation]}})}),entry=product.create(e.host);
    await entry.prepare(902);await choose(entry);assert.equal(await entry.preview(),false);
    assert.equal(entry.snapshot().phase,'refused');assert.deepEqual(e.of('cancel'),[['cancel',45]]);
    return entry.snapshot().reason;
  };
  const original='I52a/D1: the target origin O_t is outside D1';
  const range=await refused({status:'INVALID',code:'RANGE',clause:'D1',message:original});
  assert.match(range,/^新面的原點、頂點或退縮距離超出可表示範圍（D1：±100,000,000 mm）/,'I52A_RANGE_REASON_IN_CHINESE_FIRST');
  assert.ok(range.includes('RANGE：'+original),'I52A_RANGE_KEEPS_ORIGINAL_SENTENCE_AND_CODE');
  for(const code of ['CAPACITY','INVALID','SCHEMA','SOURCE_INCOMPLETE','SOURCE_ROLE','SOURCE_FINGERPRINT','FIXITY_REQUIRED','RETREAT_REQUIRED','RETREAT_NOT_INTEGER','RETREAT_NEGATIVE','SIDE_REQUIRED','KIND_REQUIRED','NAME_REQUIRED']){
    const said=await refused({status:'INVALID',code,clause:'D41a',message:'engine sentence for '+code});
    assert.match(said,/^[\u3400-\u9fff]/,'I52A_NATIVE_CODE_HAS_CHINESE_REASON_'+code);
    assert.ok(said.includes(code+'：engine sentence for '+code),'I52A_NATIVE_CODE_KEEPS_ORIGINAL_'+code);
  }
  // Every code the native operation can return is covered (the list above is read from the engine source).
  const native=fs.readFileSync(path.join(web,'space_finish_copy_bridge.inc'),'utf8');
  const codes=[...new Set([...native.matchAll(/sfc_fail(?:_kept)?\((?:[^"()]*\?)?"([A-Z_]+)"(?::"([A-Z_]+)")?/g)].flatMap(m=>[m[1],m[2]]).filter(Boolean))].sort();
  assert.deepEqual(codes,['CAPACITY','FIXITY_REQUIRED','INVALID','KIND_REQUIRED','NAME_REQUIRED','RANGE','RETREAT_NEGATIVE','RETREAT_NOT_INTEGER','RETREAT_REQUIRED','SCHEMA','SIDE_REQUIRED','SOURCE_FINGERPRINT','SOURCE_INCOMPLETE','SOURCE_ROLE'],'I52A_NATIVE_CODES_ALL_TRANSLATED');
  // A sentence that is already Chinese, or a code nobody translated, is shown unchanged.
  assert.equal(await refused({status:'INVALID',code:'INVALID',clause:'D41',message:'障礙 c99 不存在'}),'障礙 c99 不存在','I52A_CHINESE_NATIVE_SENTENCE_UNCHANGED');
  assert.equal(await refused({status:'INVALID',code:'SOMETHING_NEW',clause:'D41a',message:'a new engine sentence'}),'a new engine sentence','I52A_UNKNOWN_CODE_SHOWN_AS_IS');
});
test('SPACE_RESIDENT_HELP_COLLAPSED: definitions live in the collapsed 「操作說明與幾何定義」 and readings carry no explanation sentence (🔒 UI 減重 2026-09-29: at most 3 resident explanation blocks)',()=>{
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  const start=code.indexOf('  function organizeSetup() {'),end=code.indexOf('\n  organizeSetup();',start);
  assert.ok(start>=0&&end>start,'SPACE_RESIDENT_HELP_REAL_SETUP');
  const setup=code.slice(start,end);
  assert.match(setup,/const guide=dialog\.querySelector\('\.sm-guide'\);guide\.open=false;/,'SPACE_RESIDENT_HELP_GUIDE_STARTS_COLLAPSED');
  assert.match(setup,/const notes=document\.createElement\('div'\);notes\.id='smGuideNotes';/,'SPACE_RESIDENT_HELP_NOTES_BLOCK');
  assert.match(setup,/\n    guide\.append\(notes\);\n/,'SPACE_RESIDENT_HELP_NOTES_INSIDE_GUIDE');
  assert.doesNotMatch(code.replace(setup,''),/\.sm-guide'\)\.open\s*=\s*true|guide\.open\s*=\s*true|smGuideNotes'\)\.(?:before|after|replaceWith)/,'SPACE_RESIDENT_HELP_NOTHING_REOPENS_OR_MOVES_GUIDE');
  // Everything handed to notes.append(...): the original nodes (ids and aria-describedby stay valid) and the derived lines.
  const moved=[...setup.matchAll(/\n    notes\.append\(([\s\S]*?)\);\n/g)].map(m=>m[1]).join(',');
  for(const [label,piece] of [['BOTTOM',"$('smBottomHelp')"],['HEIGHT',"$('smHeightHelp')"],['WALL_THICKNESS',"$('smWallThicknessHelp')"],['TIMBER','timberHelp'],['REOPEN','reopenNote'],['ROOF','roofNote'],
    ['IDENTITY',"$('smIdentityNote')"],['GESTURE',"noteLine('smGestureHelp','3D 預覽：'+gesture.textContent+'。切換視角只改視角，不改幾何。')"],
    ['METRICS',"noteLine('smMetricHelp','讀數定義——'+metrics.join('；')+'。空間體積、扣除後淨空與材料量分別呈現。')"],['TIMBER_REVIEW',"noteLine('smTimberReviewHelp',"],['HOLES',"$('smHolesHelp')"]])
    assert.ok(moved.includes(piece),'SPACE_RESIDENT_HELP_IN_COLLAPSED_GUIDE_'+label);
  // The resident originals of the derived lines are taken out of the stage, not copied.
  assert.match(setup,/const gesture=dialog\.querySelector\('\.sm-gesture'\);gesture\.remove\(\);/,'SPACE_RESIDENT_HELP_GESTURE_LEAVES_TOOLBAR');
  assert.match(setup,/const note=tile\.querySelector\('small'\);tile\.title=note\.textContent;note\.remove\(\);/,'SPACE_RESIDENT_HELP_METRIC_CAPTIONS_LEAVE_TILES');
  assert.match(code,/<div id="smTimberEmpty" class="sm-help" hidden>/,'SPACE_RESIDENT_HELP_NO_TIMBER_HINT_BEFORE_A_SOURCE');
  // Readings, run from the real statements.
  const statement=anchor=>{const at=code.indexOf(anchor),stop=code.indexOf(';\n',at);assert.ok(at>=0&&stop>at,'SPACE_RESIDENT_HELP_REAL_STATEMENT '+anchor);return code.slice(at,stop+1);};
  const projection=(def,state={})=>{const box={};
    vm.runInNewContext(statement('    $("smProjectionSummary").innerHTML='),{$:()=>box,def,state:{readonly:false,editing:null,createdId:null,...state},horizontal:true,
      validProjection:d=>!!d&&d.kind==='space-boundary-plan'&&['top','bottom'].includes(d.view)&&d.region==='interior'&&d.wallSide==='outside'});return box.innerHTML;};
  for(const [view,word] of [['top','俯視（沿 −Z）'],['bottom','仰視（沿 +Z）']]){
    const html=projection({kind:'space-boundary-plan',view,region:'interior',wallSide:'outside'});
    assert.equal(html,`<strong>空間邊界平面投影 · ${word} · 輪廓內淨空 · 牆朝外側</strong>`,'SPACE_RESIDENT_HELP_DEFINED_PROJECTION_IS_ONE_READING_'+view.toUpperCase());
  }
  assert.equal(projection(null),'<strong>先確認：這個面代表空間邊界的平面投影</strong>','SPACE_RESIDENT_HELP_MISSING_PROJECTION_IS_ONE_LINE');
  const review=(count,mode)=>{const box={};vm.runInNewContext(statement('    $("smTimberReview").textContent='),{$:()=>box,count,state:{input:{mode}}});return box.textContent;};
  assert.equal(review(3,'plan'),'本次納入 3 支角材。','SPACE_RESIDENT_HELP_TIMBER_REVIEW_IS_A_READING');
  assert.equal(review(0,'plan'),'本次未納入角材。','SPACE_RESIDENT_HELP_NO_TIMBER_REVIEW_IS_A_READING');
  assert.equal(review(0,'faces'),'本次組合已有面，未納入角材。','SPACE_RESIDENT_HELP_FACES_REVIEW_IS_A_READING');
});
// ---- 🔒 UI 減重 2026-09-29: every state keeps at most 3 resident explanation blocks -------------------------
// A finite document for the shipped dialog template: structure, hidden/open flags and text. No layout, no CSS:
// "rendered" means no hidden ancestor and no closed <details> between the node and the dialog. The real-Chromium
// count (both widths, with CSS) is tests/diagnostics/h49_space_resident_help_browser.cjs.
function spaceDialogDocument(){
  const decode=v=>String(v).replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&amp;/g,'&');
  const VOID=new Set(['input','br','img','hr','path','circle']),FLAGS=['hidden','open','disabled','checked'];
  const compound=token=>{const c={tag:null,id:null,classes:[],attrs:[]};let rest=token;
    for(const m of token.matchAll(/^[a-zA-Z][\w-]*|^\*|#[\w-]+|\.[\w-]+|\[([\w-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]/g)){const t=m[0];rest=rest.replace(t,'');
      if(t[0]==='#')c.id=t.slice(1);else if(t[0]==='.')c.classes.push(t.slice(1));else if(t[0]==='[')c.attrs.push([m[1],m[2]??m[3]??m[4]]);else if(t!=='*')c.tag=t.toLowerCase();}
    assert.equal(rest,'','SPACE_DIALOG_DOCUMENT_SELECTOR_SUPPORTED '+token);return c;};
  const parse=selector=>selector.split(',').map(one=>{const parts=[];let comb=' ';
    for(const token of one.trim().match(/\s*>\s*|\s+|[^\s>]+/g)){if(token.trim()==='>')comb='>';else if(!token.trim())comb=' ';else{parts.push({comb,...compound(token)});comb=' ';}}return parts;});
  const one=(e,c)=>(!c.tag||e.tag===c.tag)&&(!c.id||e.id===c.id)&&c.classes.every(x=>e.classes.includes(x))&&c.attrs.every(([n,v])=>e.attributes[n]!==undefined&&(v===undefined||e.attributes[n]===v));
  const chain=(e,parts,i=parts.length-1)=>{if(!e||!one(e,parts[i]))return false;if(i===0)return true;
    if(parts[i].comb==='>')return chain(e.parentElement,parts,i-1);
    for(let a=e.parentElement;a;a=a.parentElement)if(chain(a,parts,i-1))return true;return false;};
  class Element{
    constructor(tag){this.tag=tag.toLowerCase();this.tagName=tag.toUpperCase();this.nodes=[];this.parentElement=null;this.attributes={};this.dataset={};this.title='';this.type='';this.style={};
      for(const flag of FLAGS)this[flag]=false;
      this.classList={add:(...names)=>{this.className=[...new Set([...this.classes,...names])].join(' ');},remove:(...names)=>{this.className=this.classes.filter(x=>!names.includes(x)).join(' ');},
        contains:name=>this.classes.includes(name),toggle:(name,on=!this.classes.includes(name))=>{this.classList[on?'add':'remove'](name);return on;}};}
    get id(){return this.attributes.id||'';} set id(v){this.attributes.id=String(v);}
    get className(){return this.attributes.class||'';} set className(v){this.attributes.class=String(v);}
    get classes(){return this.className.split(/\s+/).filter(Boolean);}
    get children(){return this.nodes.filter(n=>n instanceof Element);}
    get firstElementChild(){return this.children[0]||null;}
    get nextElementSibling(){const all=this.parentElement.children;return all[all.indexOf(this)+1]||null;}
    get options(){return this.querySelectorAll('option');}
    get value(){if(this.current!==undefined)return this.current;if(this.tag==='select'){const first=this.querySelector('option');return first?first.attributes.value??first.textContent:'';}return this.attributes.value??'';}
    set value(v){this.current=String(v);}
    setAttribute(name,value=''){this.attributes[name]=String(value);if(name.startsWith('data-'))this.dataset[name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=decode(value);
      if(FLAGS.includes(name))this[name]=true;if(name==='title'||name==='type')this[name]=decode(value);}
    getAttribute(name){return this.attributes[name]??null;} hasAttribute(name){return this.attributes[name]!==undefined;} removeAttribute(name){delete this.attributes[name];if(FLAGS.includes(name))this[name]=false;}
    get textContent(){return this.nodes.map(n=>typeof n==='string'?n:n.textContent).join('');}
    set textContent(v){for(const child of this.children)child.parentElement=null;this.nodes=[String(v)];}
    get ownText(){return this.nodes.filter(n=>typeof n==='string').join('').trim();}
    get innerHTML(){return this.html||'';}
    set innerHTML(html){this.textContent='';this.nodes=[];this.html=String(html);const stack=[this];
      for(const [token] of this.html.matchAll(/<!--[\s\S]*?-->|<[^>]+>|[^<]+/g)){
        if(token.startsWith('<!--'))continue;
        if(token.startsWith('</')){assert.equal(stack.at(-1).tag,token.slice(2,-1).trim().toLowerCase(),'SPACE_DIALOG_DOCUMENT_WELL_NESTED '+token);stack.pop();continue;}
        if(!token.startsWith('<')){stack.at(-1).nodes.push(decode(token));continue;}
        const m=/^<([\w-]+)\s*([\s\S]*?)\/?\s*>$/.exec(token),element=new Element(m[1]);
        for(const a of m[2].matchAll(/([^\s=]+)(?:\s*=\s*"([^"]*)"|\s*=\s*'([^']*)'|\s*=\s*([^\s]+))?/g))element.setAttribute(a[1],a[2]??a[3]??a[4]??'');
        stack.at(-1).append(element);if(!VOID.has(element.tag)&&!token.endsWith('/>'))stack.push(element);}
      assert.equal(stack.length,1,'SPACE_DIALOG_DOCUMENT_EVERY_TAG_CLOSED');}
    detach(){const p=this.parentElement;if(p)p.nodes.splice(p.nodes.indexOf(this),1);this.parentElement=null;return this;}
    insert(index,items){for(const item of items)if(item instanceof Element)item.detach();this.nodes.splice(index<0?this.nodes.length:index,0,...items);for(const item of items)if(item instanceof Element)item.parentElement=this;}
    append(...items){this.insert(-1,items);} prepend(...items){this.insert(0,items);}
    before(...items){const p=this.parentElement;for(const item of items)if(item instanceof Element)item.detach();p.insert(p.nodes.indexOf(this),items);}
    after(...items){const p=this.parentElement;for(const item of items)if(item instanceof Element)item.detach();p.insert(p.nodes.indexOf(this)+1,items);}
    insertBefore(node,ref){if(ref)ref.before(node);else this.append(node);return node;}
    remove(){this.detach();} replaceChildren(...items){this.textContent='';this.nodes=[];this.append(...items);}
    contains(node){for(let n=node;n;n=n.parentElement)if(n===this)return true;return false;}
    matches(selector){return parse(selector).some(parts=>chain(this,parts));}
    closest(selector){for(let n=this;n;n=n.parentElement)if(n.matches(selector))return n;return null;}
    get descendants(){return this.children.flatMap(child=>[child,...child.descendants]);}
    querySelectorAll(selector){return this.descendants.filter(e=>e.matches(selector));}
    querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
    addEventListener(){} scrollIntoView(){} focus(){}
  }
  const body=new Element('body');
  return {body,createElement:tag=>new Element(tag),getElementById:id=>body.descendants.find(e=>e.id===id)||null};
}
// The shipped template, the shipped organizeSetup() and the shipped render functions, run against that document.
function spaceDialog(code){
  const piece=(pattern,label)=>{const m=pattern.exec(code);assert.ok(m,'SPACE_DIALOG_REAL_SOURCE '+label);return m;};
  const shipped=name=>{const rest=code.slice(piece(new RegExp('^  (?:async )?function '+name+'\\(','m'),name).index);return rest.slice(0,/\n  (?:async )?function \w+\(/.exec(rest.slice(1)).index+1);};
  const document=spaceDialogDocument(),dialog=document.createElement('dialog');document.body.append(dialog);
  dialog.innerHTML=piece(/\n  dialog\.innerHTML = `([\s\S]*?)`;\n  document\.body\.append\(dialog\);/,'template')[1];
  const state={source:null,reconstruction:null,result:null,input:null,revision:0,previewRevision:-1,sequence:0,phase:'empty',createdId:null,viewer:{setObjects(){}},controller:null,readonly:false,editing:null,
    recordSignature:null,projectionPending:false,viewerLoading:false,spaceFinishCopyDeclared:false};
  const sandbox={document,dialog,$:id=>document.getElementById(id),state,esc,DEFAULT_WALL_HEIGHT:3000,AbortController,Intl,flipped:false,savedContext:null,
    oc:{surfs:[{id:313,boundary:313}],columns:[],beams:[]},window:{dispatchEvent(){}},Event:class{},WorkspaceShell:{refresh(){}},ReferenceWorkspace:{context:()=>({saved:false,dirty:true})},
    GeometryModelViewer:{drawingAlignment:()=>({changed:sandbox.flipped}),projectPlanPoint:p=>p},
    syncLibraryActions(){},drawResult(){},message(){},clearSnapshotNavigation(){},rememberDraft(){},cancelProjectionConfirmation(){}};
  const setup=code.slice(code.indexOf('  function organizeSetup() {'),code.indexOf('\n  organizeSetup();'));
  // isFree and timberRole are the two constants declared right after startSource(); they come along with it.
  vm.runInNewContext([setup,
    ...['validProjection','needsProjection','needsDrawingAlignment','renderProjection','renderBoundarySummary','buildView','updateActions','syncReconstructionControls','startSource','renderTimberCandidates',
      'renderProfileCandidates','renderOutline','renderSource','toggleMode','metric','wallRequirementMissing','renderResult','viewChanged'].map(shipped),'organizeSetup();'].join('\n'),sandbox,{filename:'space-workspace.shipped-dialog.js'});
  return sandbox;
}
const SPACE_NAMES='button,summary,label,select,option,h1,h2,h3,legend,.sm-eyebrow,.sm-steps,.sm-field-label,.sm-mobile-tabs,.sm-mark,.sm-wire-cube';
const SPACE_STATUS='[role=status],[role=alert],.sm-missing';
// A reading does not count. A reading followed by a fixed explanation sentence does: each one lists every form it may take.
const SPACE_READINGS=[
  ['#smSourceSummary > strong,#smSourceSummary > span,#smProjectionSummary > strong,#smBoundarySummary,#smCommitSummary,#smResultBadge,#smSaveNotice,#smReconstructionSummary'],
  ['.sm-metrics > div > span,.sm-metrics > div > strong,#smTimberCandidates,#smProfileCandidates,#smGeneratedFaces,#smTimberReviewList,#smProfileReviewList,#smPlanOutline'],
  ['#smViewDirection',/^(立體檢視。|俯視：沿 −Z 看，來源 U 軸朝右。|仰視：沿 \+Z 看，來源 U 軸朝右。|正視：沿 \+Y 看，\+Z 朝上。)$/],
  ['#smProfileUnavailable',/^已定位拉伸件 \d+ 條；未定位 \d+ 條。$/],
  ['#smTimberReview',/^(本次納入 \d+ 支角材。|本次未納入角材。|本次組合已有面，未納入角材。)$/],
  ['#smProfileReview',/^本次納入 \d+ 條拉伸件，共 \d+ 個構件；材料量 \d+ mm³（未扣拉伸件間重疊）。$/],
  ['#smPreviewDescription',/^(僅依本次已定資料的條件結果；仍有未納入的待補／待核對欄位。)?共 \d+ 個面(，牆底 -?\d+ mm、牆頂 -?\d+ mm)?。(邊界已封閉。|可建立部分空間；尚未封閉，因此沒有確定的內部體積。)$/],
];
// Rendered without the user expanding anything: #smTimberSettings is open by default, every other <details> is closed.
function spaceRendered(e,dialog){
  for(let n=e;n&&n!==dialog;n=n.parentElement){if(n.hidden)return false;
    if(n.tag==='details'&&!n.open&&n!==e&&!(e.closest('summary')&&e.closest('summary').parentElement===n))return false;}
  return !dialog.hidden;
}
// Every rendered text that is not a name, a status line or a clean reading is a resident explanation block.
function residentExplanations(dialog){
  const blocks=new Map();
  for(const e of dialog.descendants){
    if(!e.ownText||!spaceRendered(e,dialog)||e.closest(SPACE_NAMES)||e.closest(SPACE_STATUS))continue;
    const reading=SPACE_READINGS.map(([selector,forms])=>[e.closest(selector),forms]).find(([box])=>box);
    if(reading&&(!reading[1]||reading[1].test(reading[0].textContent.trim())))continue;
    let block=reading?reading[0]:e;while(!reading&&['span','strong','b','small','em','i','a'].includes(block.tag))block=block.parentElement;
    let label=block.tag+(block.className?'.'+block.classes.join('.'):'');for(let n=block;n&&n!==dialog;n=n.parentElement)if(n.id){label=n===block?'#'+n.id:'#'+n.id+' '+label;break;}
    blocks.set(block,label);
  }
  return [...blocks.values()];
}
const spaceSource=({hole=false,runs=0,unavailable=0,timbers=0,projection='defined'}={})=>({kind:'scene',name:'放置面 #313',placement_id:313,boundary_id:313,source_z:2500,context_id:'project',
  frame:{origin:[0,0,2500],u:[1,0,0],v:[0,1,0]},projection:projection==='missing'?null:{kind:'space-boundary-plan',view:'top',region:'interior',wallSide:'outside'},
  loops:[{verts:[[0,0],[4000,0],[4000,3000],[0,3000]]},...(hole?[{verts:[[3000,1000],[3500,1000],[3500,1500],[3000,1500]]}]:[])],
  timbers:Array.from({length:timbers},(_,id)=>({id,role:'boundary',placement_id:313,A:27,B:33,length:4000,z_min:2500,z_max:2533})),
  profileRuns:Array.from({length:runs},(_,id)=>({id,profileName:'L 形斷面',length:2400,memberCount:2,placement:'進階世界框架'})),profileUnavailable:unavailable});
const spaceResult=({runs=0,timbers=0,closed=true}={})=>({space:{},walls:{},timbers:timbers?{derived:{objects:[]}}:null,profile_runs:{derived:{objects:[]}},
  summary:{volume_mm3:'36000000000',clearance_mm3:'36000000000',wall_volume_mm3:'4200000000',timber_volume_mm3:'7128000',timber_count:timbers,profile_run_count:runs,profile_member_count:2*runs,
    profile_material_volume_mm3:'6415200',face_count:10,bottom:0,top:3000,closed,generated_faces:[{placement_id:901,purpose:'boundary',label:'頂面',orientation:1}],missing:[],wall_diagnostics:[]}});
// One state of the dialog, reached through the shipped functions only.
function spaceState(code,{hole=false,runs=0,unavailable=0,timbers=0,projection='defined',reconstruction=false,previewed=false,view='iso'}={}){
  const d=spaceDialog(code);d.flipped=projection==='flipped';
  d.startSource();
  if(reconstruction)d.state.reconstruction={plan:{completeness:'defined-subset',omitted:[{field:'top',reason:'missing-value'},{field:'wallThickness',reason:'missing-value'}]}};
  d.renderSource(spaceSource({hole,runs,unavailable,timbers,projection}),reconstruction?{bottom:-37,height:2531,wall_thickness:null}:{bottom:0});
  if(previewed){const result=spaceResult({runs,timbers,closed:!reconstruction});
    Object.assign(d.state,{input:{mode:'plan',settings:{wall_thickness:reconstruction?null:100}},result,previewRevision:d.state.revision,phase:'preview'});
    d.renderResult(result);d.viewChanged({view});d.updateActions();}
  return d;
}
test('SPACE_RESIDENT_HELP_AT_MOST_3_PER_STATE: no combination of a hole, profile runs, 房間重建, timbers, projection and preview shows more than 3 resident explanation blocks; readings carry no fixed sentence (🔒 UI 減重 2026-09-29)',()=>{
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  // Independent of the product: the only resident explanations a plan source may show.
  const expected=s=>[...(s.reconstruction?['#smReconstructionEntry']:[]),...(s.projection!=='defined'?['#smProjectionHelp']:[]),...(s.timbers?[]:['#smTimberEmpty'])];
  // Before any source: the welcome text and the empty source box, and no timber hint or 「返回面內放置角材」.
  const empty=spaceDialog(code);empty.updateActions();
  assert.deepEqual(residentExplanations(empty.dialog),['#smWelcome p','#smWelcome','#smSourceSummary'],'SPACE_RESIDENT_HELP_NO_SOURCE_IS_3_BLOCKS');
  for(const id of ['smTimberEmpty','smBackToTimbers','smProfileUnavailable','smHolesWrap','smReconstructionEntry'])
    assert.equal(spaceRendered(empty.$(id),empty.dialog)&&!!empty.$(id).textContent.trim(),false,'SPACE_RESIDENT_HELP_NOT_SHOWN_BEFORE_A_SOURCE_'+id);
  // The three combinations the fourth review measured at 4, 4 and 5 blocks.
  for(const [name,s] of [['HOLE_AND_RECONSTRUCTION',{hole:true,reconstruction:true,projection:'missing'}],['HOLE_AND_PROFILE_RUNS',{hole:true,runs:1,projection:'missing'}],
    ['HOLE_PROFILE_RUNS_AND_RECONSTRUCTION',{hole:true,runs:1,reconstruction:true,projection:'missing'}]]){
    const d=spaceState(code,s),shown=residentExplanations(d.dialog);
    assert.equal(spaceRendered(d.$('smHoles'),d.dialog),true,'SPACE_RESIDENT_HELP_'+name+'_HOLE_PURPOSE_FIELD_SHOWN');
    assert.equal(spaceRendered(d.$('smProfileUnavailable'),d.dialog),!!s.runs,'SPACE_RESIDENT_HELP_'+name+'_RUN_COUNT_SHOWN');
    assert.ok(shown.length<=3,'SPACE_RESIDENT_HELP_'+name+'_AT_MOST_3: '+shown.join('；'));
    assert.deepEqual(shown,expected({timbers:0,...s}),'SPACE_RESIDENT_HELP_'+name+'_BLOCKS');
  }
  // The whole matrix, previewed states included.
  let states=0;
  for(const hole of [false,true])for(const runs of [0,1])for(const reconstruction of [false,true])for(const timbers of [0,2])for(const projection of ['missing','defined','flipped'])for(const previewed of projection==='missing'?[false]:[false,true]){
    const s={hole,runs,unavailable:runs,reconstruction,timbers,projection,previewed},d=spaceState(code,s),shown=residentExplanations(d.dialog);states++;
    assert.ok(shown.length<=3,'SPACE_RESIDENT_HELP_STATE_AT_MOST_3 '+JSON.stringify(s)+': '+shown.join('；'));
    assert.deepEqual(shown,expected(s),'SPACE_RESIDENT_HELP_STATE_BLOCKS '+JSON.stringify(s));
    assert.equal(d.dialog.querySelectorAll('details').filter(x=>x.open).map(x=>x.id||x.className).join(),'smTimberSettings','SPACE_RESIDENT_HELP_ONLY_TIMBER_SETTINGS_OPEN_BY_DEFAULT '+JSON.stringify(s));
  }
  assert.equal(states,80,'SPACE_RESIDENT_HELP_STATE_MATRIX_SIZE');
  // Readings, in the forms the shipped statements produce.
  const d=spaceState(code,{hole:true,runs:1,unavailable:2,previewed:true});
  assert.equal(d.$('smProfileUnavailable').textContent,'已定位拉伸件 1 條；未定位 2 條。','SPACE_RESIDENT_HELP_RUN_COUNT_IS_A_READING');
  assert.equal(d.$('smProfileReview').textContent,'本次納入 1 條拉伸件，共 2 個構件；材料量 6415200 mm³（未扣拉伸件間重疊）。','SPACE_RESIDENT_HELP_RUN_REVIEW_KEEPS_ONLY_THE_R59_LABEL');
  assert.equal(d.$('smPreviewDescription').textContent,'共 10 個面，牆底 0 mm、牆頂 3000 mm。邊界已封閉。','SPACE_RESIDENT_HELP_PREVIEW_DESCRIPTION_IS_A_READING');
  for(const [view,text] of [['iso','立體檢視。'],['top','俯視：沿 −Z 看，來源 U 軸朝右。'],['bottom','仰視：沿 +Z 看，來源 U 軸朝右。'],['front','正視：沿 +Y 看，+Z 朝上。']]){
    d.viewChanged({view});assert.equal(d.$('smViewDirection').textContent,text,'SPACE_RESIDENT_HELP_VIEW_READING_'+view.toUpperCase());
    assert.equal(spaceRendered(d.$('smViewDirection'),d.dialog),true,'SPACE_RESIDENT_HELP_VIEW_READING_SHOWN_'+view.toUpperCase());}
  // Nothing was dropped: each sentence that left a resident place is in the collapsed guide, and the control it explains points at it.
  const guide=d.dialog.querySelector('.sm-guide'),notes=d.$('smGuideNotes');
  assert.equal(guide.open,false,'SPACE_RESIDENT_HELP_GUIDE_COLLAPSED_IN_STATE');assert.equal(guide.contains(notes),true,'SPACE_RESIDENT_HELP_NOTES_IN_GUIDE');
  for(const [label,note,sentence,describes] of [
    ['HOLES','smHolesHelp','孔洞不自動當成門窗或柱。選擇貫通孔會明確生成孔邊內壁。',['smHoles']],
    ['RUN_RULES','smTimberHelp','已定位拉伸件均需逐條明選；未定位的沒有世界位置，不能納入。',['smIncludeTimbers','smProfileCandidates']],
    ['VIEW','smGestureHelp','切換視角只改視角，不改幾何。',['smCanvas']],
    ['METRICS','smMetricHelp','空間體積、扣除後淨空與材料量分別呈現。',['smPreviewDescription']],
    ['RUN_REVIEW','smTimberReviewHelp','納入的拉伸件材料量不含角材與牆；參考包絡不計材料，原位置不隨牆高改變。未檢查碰撞、貼合或包含。',['smProfileReview','smTimberReview']],
    ['BOTTOM','smBottomHelp','牆底需另外指定',['smBottom']],['HEIGHT','smHeightHelp','牆頂＝牆底＋牆高。',['smHeight']],['IDENTITY','smIdentityNote','',['smActivateIdentity']]]){
    const p=d.$(note);assert.ok(p&&p.parentElement===notes,'SPACE_RESIDENT_HELP_MOVED_INTO_GUIDE_'+label);
    assert.ok(p.textContent.includes(sentence),'SPACE_RESIDENT_HELP_SENTENCE_KEPT_'+label+': '+p.textContent);
    for(const id of describes)assert.ok((d.$(id).getAttribute('aria-describedby')||'').split(/\s+/).includes(note),'SPACE_RESIDENT_HELP_STILL_DESCRIBES_'+label+'_'+id);
  }
  assert.ok(d.dialog.querySelector('.sm-view-segment').getAttribute('aria-describedby')==='smGestureHelp','SPACE_RESIDENT_HELP_STILL_DESCRIBES_VIEW_BUTTONS');
  for(const e of d.dialog.querySelectorAll('[aria-describedby]'))for(const id of e.getAttribute('aria-describedby').split(/\s+/))assert.ok(d.$(id),'SPACE_RESIDENT_HELP_DESCRIPTION_EXISTS '+id);
  assert.ok(notes.textContent.includes('頂面僅在檢視中隱藏，幾何仍保留。'),'SPACE_RESIDENT_HELP_SENTENCE_KEPT_ROOF');
});
test('SPACE_GUIDE_NOTES_AT_LEAST_11PX: whatever tag a sentence had, inside the collapsed guide it is 12px (P20 minimum 11px); the run count reading is 11px',()=>{
  const css=fs.readFileSync(path.join(web,'space-workspace.css'),'utf8').replace(/\/\*[\s\S]*?\*\//g,'');
  const rule=/#smGuideNotes>\*\{([^}]*)\}/.exec(css);
  assert.ok(rule&&/(^|;)font-size:12px(;|$)/.test(rule[1]),'SPACE_GUIDE_NOTES_FONT_SIZE');
  assert.doesNotMatch(css,/#smGuideNotes[^{}]*\{[^}]*font-size:(?:[0-9]|10)(?:\.\d+)?px/,'SPACE_GUIDE_NOTES_NOTHING_BELOW_11PX');
  const count=/\.sm-profile-count\{([^}]*)\}/.exec(css);
  assert.ok(count&&/(^|;)font-size:1[1-9]px(;|$)/.test(count[1]),'SPACE_RUN_COUNT_READING_FONT_SIZE');
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8');
  assert.match(code,/<p id="smProfileUnavailable" class="sm-profile-count"><\/p>/,'SPACE_RUN_COUNT_READING_CLASS');
});
test('N9_NARROW_HOST_STARTS_BELOW_NOTICE: at 900px and below the modal that hosts the notice starts under it, so its own close control is not covered (source pin; the measured layout is the Chromium diagnostic)',()=>{
  const css=fs.readFileSync(path.join(web,'app.css'),'utf8').replace(/\/\*[\s\S]*?\*\//g,''),blocks=[];
  for(const m of css.matchAll(/@media\s*\(max-width:\s*900px\)\s*\{/g)){let depth=1,i=m.index+m[0].length;for(;i<css.length&&depth;i++)depth+=css[i]==='{'?1:css[i]==='}'?-1:0;blocks.push(css.slice(m.index+m[0].length,i-1));}
  const rule=blocks.map(block=>/dialog\.connection-notice-host\s*\{([^}]*)\}/.exec(block)).find(Boolean);
  assert.ok(rule,'N9_NARROW_HOST_RULE_INSIDE_900PX_MEDIA');
  assert.match(rule[1],/top:\s*var\(--connection-notice-band,\s*0px\)\s*!important/,'N9_NARROW_HOST_TOP_IS_THE_NOTICE_BAND');
  assert.match(rule[1],/max-height:\s*calc\(100dvh - var\(--connection-notice-band,\s*0px\)\)\s*!important/,'N9_NARROW_HOST_HEIGHT_LEAVES_THE_BAND');
  const js=fs.readFileSync(path.join(web,'app.js'),'utf8');
  assert.match(js,/connectionNoticeHost\.classList\.add\("connection-notice-host"\)/,'N9_NARROW_HOST_CLASS_SET_BY_PLACEMENT');
  assert.match(js,/connectionNoticeHost\.style\.setProperty\("--connection-notice-band", band\)/,'N9_NARROW_HOST_BAND_SET_BY_PLACEMENT');
});
test('D41A_OPEN_CREATED_NAVIGATION_OWNS_EVERY_AWAIT: late render, focus or form reads cannot navigate a different session',async()=>{
  const code=fs.readFileSync(path.join(web,'space-workspace.js'),'utf8'),start=code.indexOf('  async function openCreatedFinishFace('),end=code.indexOf('  async function settleSpaceFinishCopy(',start);
  assert.ok(start>=0&&end>start,'D41A_REAL_NAVIGATION_EXTRACTED');
  for(const changeAt of ['none','world','render','focus','form']){
    const r=record(),oc={navigationSequence:5,focus:null,edit:null},state={sequence:3},calls=[];
    const pin={context:{},session:'service',phase:'ready',frame:{},view:3,navigation:5,undo:{},redo:null,group:null,projectId:'p',contextToken:'c',projectRevision:4,nativeRevision:8};
    const context={state,oc,finishFaceOperationState:()=>({...pin,navigation:oc.navigationSequence}),finishFaceRecord:()=>r,ReferenceWorkspace:{getSpaceModels:()=>[r]},
      renderObjects:async options=>{calls.push('render');assert.equal(options.persistPositions,false);assert.ok(options.current());if(changeAt==='render')pin.session='changed';},
      close:()=>calls.push('close'),enterFocus:async(type,id)=>{calls.push(['focus',type,id]);oc.navigationSequence++;oc.focus={t:type,id};oc.edit={bid:id};if(changeAt==='focus')oc.navigationSequence++;},
      fiShowTab:()=>calls.push('tab'),PanelFillWorkspace:{open:async(...args)=>{calls.push('form');assert.equal(args.length,4);assert.deepEqual(args.slice(0,3),[2,null,null]);
        assert.deepEqual(Object.keys(args[3]),['isCurrent'],'D41A_OPEN_CARRIES_NO_MODEL_VALUE');assert.ok(args[3].isCurrent());if(changeAt==='form')pin.session='changed';return true;}},
      innerWidth:390,openPanel:()=>calls.push('drawer'),$:()=>null};
    vm.runInNewContext(code.slice(start,end)+'\nglobalThis.run=openCreatedFinishFace;',context);
    // D41a (公理層.md:877): the historical target id locates nothing unless the World
    // is still the one the confirm produced (the pin taken when the receipt settled).
    const world={...pin};if(changeAt==='world')world.nativeRevision=7;
    const result=await context.run({boundaryId:2,placementId:2,finishId:5,name:'頂面完成面'},world);
    assert.equal(result,changeAt==='none','D41A_STALE_NAVIGATION_REJECTED_'+changeAt);
    if(changeAt==='world')assert.deepEqual(calls,[],'D41A_CHANGED_WORLD_ZERO_NAVIGATION');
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

// ---- Review follow-ups (wh49rev2) ----
test('D1_RETREAT_BOUND_IS_D1: d=100000000 is accepted; 100000001 and 200000000 are refused before any request (公理層.md:94-96)',async()=>{
  const source=product.checkedSource(readReply(),record(),902);
  const choices=retreat=>({name:'頂面完成面',kind:'room_plan',side:'1',retreat,obstacles:[],
    fixity:{outline:source.region.outline.map(()=>'FIXED'),holes:source.region.holes.map(hole=>hole.map(()=>'FIXED'))}});
  assert.equal(product.target(choices('100000000'),source).target?.retreat,100000000,'D1_RETREAT_LIMIT_ACCEPTED');
  for(const d of ['100000001','200000000']){
    const chosen=product.target(choices(d),source);
    assert.equal(chosen.target,null,'D1_RETREAT_ABOVE_LIMIT_NO_TARGET_'+d);
    assert.match(chosen.missing.join(''),/D1/,'D1_RETREAT_ABOVE_LIMIT_NAMES_D1_'+d);
  }
  const e=environment(),entry=product.create(e.host);await entry.prepare(902);await choose(entry,{retreat:'150000000'});
  assert.equal(await entry.preview(),false);
  assert.equal(e.of('preview').length,0,'D1_RETREAT_ABOVE_LIMIT_NEVER_SENT');assert.equal(e.held,null);
});
test('I52A_TRANSPORT_REFUSAL_SHOWS_REASON: a refused read or preview shows its diagnostic message and clause, not only the generic text',async()=>{
  const diagnostic={root:null,path:[],code:'RANGE',clause:'D1',message:'退縮距離 d 是輸入尺寸，須在 D1 範圍內（不超過 100,000,000 mm）。'};
  for(const [label,reply] of [['DIAGNOSTICS_ONLY',{ok:false,status:'INVALID',diagnostics:[diagnostic]}],
    ['WITH_MESSAGE',{ok:false,status:'INVALID',diagnostics:[diagnostic],code:'RANGE',message:diagnostic.message+'（D1 RANGE）'}]]){
    const e=environment({preview:()=>clone(reply)}),entry=product.create(e.host);await entry.prepare(902);await choose(entry);
    assert.equal(await entry.preview(),false);
    const snap=entry.snapshot();
    assert.equal(snap.phase,'refused','I52A_REFUSED_'+label);
    assert.match(snap.reason,/須在 D1 範圍內（不超過 100,000,000 mm）/,'I52A_REFUSAL_MESSAGE_SHOWN_'+label);
    assert.match(snap.reason,/D1/,'I52A_REFUSAL_CLAUSE_SHOWN_'+label);
    assert.equal(e.held,null,'I52A_REFUSAL_RELEASES_LEASE_'+label);
  }
  const read=environment({read:()=>({ok:false,status:'UNSUPPORTED',diagnostics:[{code:'SOURCE_ROLE',clause:'D41a',message:'本能力首版只接受 plan 空間模型的生成面。'}]})});
  await assert.rejects(product.create(read.host).prepare(902),/只接受 plan 空間模型/,'I52A_READ_REFUSAL_MESSAGE_SHOWN');
});
test('D41A_REOPEN_REVERIFIES_WORLD: after a failed auto-open the created face opens only while the World is the one the confirm produced (公理層.md:877)',async()=>{
  const once=()=>{let first=true;return {openCreated:()=>{if(first){first=false;return false;}return true;}};};
  const same=await confirmable(once());
  assert.equal(await same.entry.confirm(),false);assert.equal(same.entry.snapshot().phase,'created');
  assert.deepEqual(same.e.worlds[0],same.e.host.getState(),'D41A_WORLD_PINNED_WHEN_RECEIPT_SETTLED');
  assert.equal(await same.entry.open(),true,'D41A_REOPEN_SAME_WORLD');
  assert.equal(same.e.of('open').length,2);assert.deepEqual(same.e.worlds[1],same.e.worlds[0],'D41A_REOPEN_CARRIES_CONFIRM_PIN');
  for(const change of ['nativeRevision','undo','redo','projectId','contextToken','session']){
    const {e,entry}=await confirmable(once());
    await entry.confirm();
    if(change==='nativeRevision')e.state.nativeRevision++;else if(change==='undo')e.state.undo={};else if(change==='redo')e.state.redo={};else e.state[change]+='-changed';
    assert.equal(await entry.open(),false,'D41A_CHANGED_WORLD_NOT_OPENED_'+change);
    assert.equal(e.of('open').length,1,'D41A_CHANGED_WORLD_ZERO_NAVIGATION_'+change);
    const snap=entry.snapshot();
    assert.equal(snap.phase,'unverified','D41A_CHANGED_WORLD_UNVERIFIED_'+change);
    assert.match(snap.reason,/未證明/,'D41A_CHANGED_WORLD_SAYS_UNPROVEN_'+change);
    assert.equal(snap.created.boundaryId,2,'D41A_HISTORY_STILL_SHOWN_'+change);
  }
});
// The connection notice against a small document model. It keeps what the real
// document guarantees and the fix depends on: an element removed with its host
// is no longer found by id, a mutation observer only hears what it observes,
// and its records (like `close` events) arrive after the current task.
function connectionDocument(){
  const records=[],closing=[],heard={},doc={activeElement:null,addEventListener:(type,fn)=>(heard[type]||=[]).push(fn)};
  let watch=null,options=null;
  class Element{
    constructor(localName,id=''){Object.assign(this,{localName,id,children:[],parentNode:null,hidden:false,disabled:false,isOpen:false,isModal:false,offsetHeight:40,focused:0});
      const names=new Set(),values=new Map();
      this.classList={add:n=>names.add(n),remove:n=>names.delete(n),contains:n=>names.has(n),toggle:(n,on)=>on?names.add(n):names.delete(n)};
      this.style={getPropertyValue:n=>values.get(n)||'',setProperty:(n,v)=>values.set(n,v),removeProperty:n=>values.delete(n)};}
    get parentElement(){return this.parentNode;}
    get isConnected(){for(let n=this;n;n=n.parentNode)if(n===doc.body)return true;return false;}
    get open(){return this.isOpen;}
    contains(n){for(;n;n=n.parentNode)if(n===this)return true;return false;}
    matches(selector){return selector===':modal'&&this.isOpen&&this.isModal;}
    detach(){const parent=this.parentNode;if(!parent)return;const connected=this.isConnected;
      parent.children.splice(parent.children.indexOf(this),1);this.parentNode=null;
      if(connected&&this.contains(doc.activeElement))doc.activeElement=doc.body;
      if(connected&&options?.childList)records.push({type:'childList',target:parent});}
    insert(n,first){n.detach();n.parentNode=this;first?this.children.unshift(n):this.children.push(n);if(this.isConnected&&options?.childList)records.push({type:'childList',target:this});return n;}
    append(n){return this.insert(n,false);}
    prepend(n){return this.insert(n,true);}
    remove(){this.detach();}
    setOpen(open,modal){this.isOpen=open;this.isModal=modal;if(this.isConnected&&options?.attributes&&options.attributeFilter.includes('open'))records.push({type:'attributes',target:this,attributeName:'open'});}
    showModal(){this.setOpen(true,true);}
    close(){if(!this.isOpen)return;if(this.contains(doc.activeElement))doc.activeElement=doc.body;this.setOpen(false,false);closing.push(this);}
    focus(){this.focused++;doc.activeElement=this;for(const fn of heard.focusin||[])fn({target:this});}
  }
  doc.body=new Element('body');doc.activeElement=doc.body;
  const all=function*(node=doc.body){yield node;for(const child of node.children)yield*all(child);};
  doc.querySelectorAll=selector=>{assert.equal(selector,'dialog[open]');return [...all()].filter(n=>n.localName==='dialog'&&n.isOpen);};
  const $=id=>[...all()].find(n=>n.id===id)||null;
  for(const id of ['connectionNotice','app','objectWorkspace','emptyState'])doc.body.append(new Element(id==='connectionNotice'?'section':'div',id));
  const notice=$('connectionNotice');for(const id of ['connectionTitle','connectionMessage','connectionRetry'])notice.append(new Element('p',id));
  class MutationObserver{constructor(fn){assert.equal(watch,null,'N9_ONE_OBSERVER');watch=fn;}
    observe(target,next){assert.equal(target,doc);assert.equal(next.subtree,true);options=next;}}
  // Everything the page would deliver once the current task ends.
  const settle=()=>{for(let turn=0;closing.length||records.length;turn++){assert.ok(turn<8,'N9_PLACEMENT_SETTLES');
    for(const dialog of closing.splice(0))if(dialog.isConnected)for(const fn of heard.close||[])fn({target:dialog});
    const batch=records.splice(0);if(batch.length&&watch)watch(batch);}};
  const connection={phase:'ready',known:true,recovering:false,error:'無法連線'};
  const context={$,document:doc,window:{addEventListener(){}},MutationObserver,getComputedStyle:()=>({top:'0px'}),connection,syncConnectionCanvasView(){},updateStatusSummary(){}};
  const code=fs.readFileSync(path.join(web,'app.js'),'utf8'),start=code.indexOf('function showConnectionState('),end=code.indexOf('function connectionFailed(',start);
  assert.ok(start>=0&&end>start,'N9_REAL_CONNECTION_NOTICE_CODE');
  vm.runInNewContext(code.slice(start,end)+'\nglobalThis.show=showConnectionState;',context);
  const dialog=(id,parent=doc.body,first=false)=>parent.insert(new Element('dialog',id),first);
  const state=phase=>{connection.phase=phase;context.show();settle();};
  return {doc,$,notice,retry:$('connectionRetry'),dialog,state,settle,show:()=>context.show(),connection,Element};
}
const onPage=(d,label)=>{assert.equal(d.notice.isConnected,true,label+'_STILL_IN_DOCUMENT');assert.equal(d.notice.parentNode,d.doc.body,label+'_BACK_ON_PAGE');assert.equal(d.$('connectionRetry'),d.retry,label+'_RETRY_FOUND');};
test('N9_CONNECTION_RETRY_REACHABLE_OVER_MODAL: while a modal dialog is open the connection notice joins it (top layer) and returns to the page afterwards',()=>{
  const d=connectionDocument(),space=d.dialog('space');d.dialog('plain').setOpen(true,false);
  space.showModal();d.state('ready');
  assert.equal(d.notice.parentNode,d.doc.body,'N9_READY_NOTICE_STAYS_ON_PAGE');
  d.state('error');
  assert.equal(d.notice.parentNode,space,'N9_ERROR_NOTICE_JOINS_OPEN_MODAL');
  assert.equal(d.notice.hidden,false);assert.equal(d.retry.hidden,false);
  d.state('loading');
  assert.equal(d.notice.parentNode,space,'N9_RECOVERING_NOTICE_STAYS_VISIBLE');
  space.close();d.settle();
  onPage(d,'N9_NOTICE_RETURNS_WHEN_MODAL_CLOSES');
  space.showModal();d.settle();
  assert.equal(d.notice.parentNode,space,'N9_MODAL_OPENED_WHILE_BLOCKED_TAKES_NOTICE');
  d.state('ready');
  onPage(d,'N9_RECOVERED_NOTICE');assert.equal(d.notice.hidden,true);
});
test('N9_NOTICE_SURVIVES_ITS_HOST: however the hosting dialog goes away, the notice stays in the document and the next connection state still renders',()=>{
  const ways={
    CLOSE_THEN_REMOVE:host=>{host.close();host.remove();},
    REMOVE_WITHOUT_CLOSE:host=>host.remove(),
    ANCESTOR_REPLACED:host=>host.parentNode.remove(),
  };
  for(const [way,leave] of Object.entries(ways))for(const when of ['LATER','SAME_TASK']){
    const d=connectionDocument(),label=`N9_${way}_${when}`,wrap=d.doc.body.append(new d.Element('div','wrap')),host=d.dialog('host',wrap);
    host.showModal();d.state('error');
    assert.equal(d.notice.parentNode,host,label+'_HOSTED');
    leave(host);
    // SAME_TASK: the caller reports a connection state before the page has
    // delivered anything about the removal (e.g. a request failing in the
    // handler that closed the dialog).
    if(when==='SAME_TASK')assert.doesNotThrow(()=>d.show(),label+'_STATE_RENDERS');else d.settle();
    onPage(d,label);
    d.settle();assert.doesNotThrow(()=>d.state('loading'),label+'_RETRY_STATE_RENDERS');
    assert.doesNotThrow(()=>d.state('ready'),label+'_RECOVERY_RENDERS');
    onPage(d,label+'_AFTER_RECOVERY');assert.equal(d.notice.hidden,true,label+'_HIDDEN_WHEN_READY');
    assert.equal(d.$('app').inert,false,label+'_PAGE_USABLE_AGAIN');
  }
});
test('N9_NOTICE_FOLLOWS_TOP_LAYER: with stacked modals the notice sits in the one opened last and falls to the next when it goes',()=>{
  const d=connectionDocument(),lower=d.dialog('lower'),upper=d.dialog('upper',d.doc.body,true);
  // `upper` precedes `lower` in the document but was shown later: top-layer
  // order is showModal() order.
  lower.showModal();d.settle();upper.showModal();d.settle();
  d.state('error');
  assert.equal(d.notice.parentNode,upper,'N9_STACK_NOTICE_IN_LAST_SHOWN');
  assert.equal(upper.classList.contains('connection-notice-host'),true,'N9_STACK_HOST_MARKED');
  assert.equal(upper.style.getPropertyValue('--connection-notice-band'),'48px','N9_STACK_HOST_LEAVES_ROOM_FOR_NOTICE');
  d.retry.focus();const before=d.retry.focused;
  upper.close();upper.remove();d.settle();
  assert.equal(d.notice.parentNode,lower,'N9_STACK_NOTICE_FALLS_TO_NEXT_MODAL');
  assert.equal(d.notice.isConnected,true);
  assert.equal(upper.classList.contains('connection-notice-host'),false,'N9_STACK_OLD_HOST_UNMARKED');
  assert.equal(upper.style.getPropertyValue('--connection-notice-band'),'','N9_STACK_OLD_HOST_ROOM_RELEASED');
  assert.equal(lower.classList.contains('connection-notice-host'),true,'N9_STACK_NEXT_HOST_MARKED');
  assert.ok(d.retry.focused>before&&d.doc.activeElement===d.retry,'N9_STACK_KEYBOARD_FOCUS_FOLLOWS_NOTICE');
  const third=d.dialog('third',d.doc.body,true);third.showModal();d.settle();
  assert.equal(d.notice.parentNode,third,'N9_STACK_NEWER_MODAL_TAKES_NOTICE');
  third.remove();d.settle();
  assert.equal(d.notice.parentNode,lower,'N9_STACK_BARE_REMOVE_FALLS_BACK');
  lower.close();d.settle();
  onPage(d,'N9_STACK_LAST_MODAL_CLOSED');
  assert.equal(lower.classList.contains('connection-notice-host'),false,'N9_STACK_LAST_HOST_UNMARKED');
});

// ---- The finish form after creation (rewritten SPACE11 cases: navigation only, no copied frame) ----
{
const frame=expectedTarget(1,30);
const placement={id:2,boundary:2,origin:frame.origin,u:[1,0,0],v:[0,1,0],normal:[0,0,1]};
const finish={id:5,boundaryId:2,name:'頂面完成面',frame,structureSide:1,obstacles:[]};
function fixture({placements=[],finishes=[finish],attachment=null,models=null}={}) {
  const r=record(),state={sequence:3},oc={focus:null,edit:null,navigationSequence:5};
  const pin={context:{},projectId:'project',contextToken:'context',session:'bridge',phase:'ready',frame:{},view:state.sequence,undo:{},redo:null,group:null,projectRevision:4,nativeRevision:8};
  const sessions=[],requests=[],drawer=[],hooks={afterRead:null},incarnations=new Map([[2,{id:'first'}]]);
  let modelVisible=true,returned;
  const api={context:()=>pin.context,getProjectState:()=>({id:pin.projectId,contextToken:pin.contextToken}),getSpaceModels:()=>models||[r],history:{frame:{ids:incarnations}},
    readFeatureAttachment:kind=>{assert.equal(kind,'space-finish-provenance');return attachment===null?null:clone(attachment);}};
  class Session {
    constructor(boundaryId){this.boundaryId=boundaryId;this.owner={...pin,incarnation:incarnations.get(boundaryId)};this.phase='loading';
      this.ids={finishSurface:6,panelFill:2,placement:3};this.snapshot={finishSurfaces:clone(finishes),panelFills:[],derivedPlacements:[]};
      this.placements=clone(placements);this.sources={parameters:[]};this.objects={};this.contract={supportedActions:[]};sessions.push(this);}
    async read(){if(hooks.afterRead)await hooks.afterRead();this.phase='editing';}
    close(){this.retired=true;return true;}
    invalidate(reason){this.retired=true;this.phase='invalid';this.reason=reason;}
    assertCurrent(){assert.equal(this.owner.context,pin.context);}
    changed(){this.dirty=true;this.phase='editing';}
  }
  const window={addEventListener(){},GeometrySpaceFinishProvenance:require('../geometry-web/space-finish-provenance.js'),PanelFillAdapter:{clone,Session,canonical:JSON.stringify,definition:r=>r||null,isCurrent:owner=>owner.context===pin.context&&owner.session===pin.session},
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
  const render=()=>{let html='';const region={addEventListener(){},querySelector:s=>s==='[data-face-product-mode]'?{addEventListener(){}}:null,querySelectorAll:()=>[]};
    const pane={id:'test-pane',querySelector:()=>html?region:null,set innerHTML(value){html=value;},get innerHTML(){return html;}};
    assert.equal(panel.render(pane,2,true),true,'SPACE11_REAL_INSPECTOR_RENDERED');return html;};
  return {oc,pin,window,panel,sessions,requests,drawer,hooks,render,setModels:value=>{models=value;},returned:()=>returned(),open:()=>space.openCreated({boundaryId:2,placementId:2,finishId:5,name:finish.name},{...pin})};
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
test('D41A_SAVED_EXPLANATION_IN_FINISH_INSPECTOR: the created face inspector shows the saved 取值說明 read-only, as history, also after the model changed or was deleted (公理層.md:877)',async()=>{
  const S=require('../geometry-web/space-finish-provenance.js');
  const saved=S.append(null,S.fromNative(previewReply({name:finish.name,kind:'room_plan',structureSide:1,retreat:30,obstacles:[],
    fixity:{outline:REGION.outline.map(()=>'FIXED'),holes:REGION.holes.map(h=>h.map(()=>'FIXED'))}}).preview.provenance,'project'));
  // The face opens at confirm while the model is current; the model changes or is deleted later.
  const shown=async later=>{const f=fixture({attachment:saved});assert.equal(await f.open(),true);if(later)f.setModels(later);return f.render();};
  const current=await shown(null),section=current.match(/<section[^>]*data-pf-sfc-provenance[\s\S]*?<\/section>/)?.[0]||'';
  assert.ok(section,'D41A_INSPECTOR_HAS_SAVED_EXPLANATION');
  assert.match(section,/取值說明（歷史，唯讀）/,'D41A_EXPLANATION_IS_HISTORY');
  assert.match(section,/保存模型 opaque-saved-model 的一版（輸入 bbbbbbbbbbbb…、結果 cccccccccccc…）/,'D41A_EXPLANATION_NAMES_MODEL_VERSION');
  assert.match(section,/沿 \+Z 的反方向退縮 30 mm（s＝\+1）/,'D41A_EXPLANATION_NAMES_RETREAT');
  assert.match(section,/不隨模型變動，也不表示目前與來源同步/,'D41A_EXPLANATION_NOT_IN_SYNC');
  assert.match(section,/身分未證明/,'D41A_EXPLANATION_IDENTITY_UNPROVEN');
  assert.doesNotMatch(section,/<button|<input|<select|<textarea|data-pf-action/,'D41A_EXPLANATION_READ_ONLY_NO_ENTRY');
  const changed=await shown([{...record(),input:{mode:'plan',settings:{height:3100}}}]);
  assert.match(changed,/不隨模型變動，也不表示目前與來源同步/,'D41A_MODEL_CHANGED_STILL_HISTORY');
  assert.match(changed,/沿 \+Z 的反方向退縮 30 mm/,'D41A_MODEL_CHANGED_SAME_VALUES');
  const deleted=await shown([]);
  assert.match(deleted,/目前專案已沒有此保存模型/,'D41A_MODEL_DELETED_SAID');
  assert.match(deleted,/沿 \+Z 的反方向退縮 30 mm/,'D41A_MODEL_DELETED_STILL_SHOWN');
  const other=fixture({attachment:saved,finishes:[{...finish,id:6}]});assert.equal(await other.open(),true);
  assert.doesNotMatch(other.render(),/data-pf-sfc-provenance/,'D41A_OTHER_FINISH_NUMBER_HAS_NO_EXPLANATION');
  const none=fixture();assert.equal(await none.open(),true);
  assert.doesNotMatch(none.render(),/data-pf-sfc-provenance/,'D41A_NO_EXPLANATION_NO_SECTION');
  // A saved explanation that cannot be presented is said so, as an alert, in the same place; the form itself still renders.
  const broken=fixture({attachment:{...clone(saved),schema:'saved-space-finish-provenance-set/0'}});assert.equal(await broken.open(),true);
  const failed=broken.render(),alert=failed.match(/<section[^>]*data-pf-sfc-provenance[\s\S]*?<\/section>/)?.[0]||'';
  assert.match(alert,/^<section class="pf-sfc-provenance" data-pf-sfc-provenance role="alert"><p>取值說明無法顯示：.+<\/p><\/section>$/,'D41A_UNREADABLE_EXPLANATION_IS_SAID');
  assert.doesNotMatch(alert,/取值說明（歷史，唯讀）/,'D41A_UNREADABLE_EXPLANATION_NOT_SHOWN_AS_HISTORY');
  assert.ok(failed.length>alert.length+200&&failed.replace(alert,'')===none.render(),'D41A_FORM_STILL_RENDERS_AROUND_THE_ALERT');
});
test('SPACE11_EXPIRED_WHILE_READING_CANNOT_ENTER_OR_OPEN_DRAWER',async()=>{
  const f=fixture();let observed=false;f.hooks.afterRead=()=>{observed=true;f.pin.session='different-bridge';};
  assert.equal(await f.open(),false);assert.ok(observed,'SPACE11_REACHED_REAL_READ');
  assert.equal(f.panel.isOpen,false,'SPACE11_EXPIRED_FORM_RETIRED');assert.deepEqual(f.drawer,[]);assert.deepEqual(f.requests,[]);
});
}
