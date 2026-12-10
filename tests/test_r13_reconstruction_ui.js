'use strict';
// Node DOM seams exercise the actual adapter; this is not a Chrome receipt.
const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path');
const ROOT=path.resolve(__dirname,'..'), file=process.env.GEOMETRY_R13_UI_SOURCE||path.join(ROOT,'geometry-web/reconstruction-workspace.js');
const contract=require('./oracles/r13_e1_contract.json'),uiRow=id=>contract.uiRows.find(row=>row.id===id);
const clone=value=>JSON.parse(JSON.stringify(value));
function fixture(options={}){
  assert.ok(fs.existsSync(file),'R13_REAL_UNDERLAY_EDITOR_REGISTERED');
  const R=require('../geometry-web/reconstruction-data.js');
  let context={},value=null,token='context-a',operationBlocked=false,historySerial=0;
  const listeners=new Map(),elements=new Map(),calls=[];
  const element=id=>{
    if(elements.has(id))return elements.get(id);
    const handlers=new Map(),e={id,value:'',checked:false,disabled:false,hidden:false,open:true,isConnected:true,dataset:{},textContent:'',
      addEventListener(name,fn){handlers.set(name,fn);},
      dispatch(name,event={}){return handlers.get(name)?.({target:e,...event});},
      querySelector(selector){return elements.get(selector.replace(/^#/,''))||null;},
      querySelectorAll(){return [];},contains(){return true;},
      closest(selector){return selector==='button'&&id.startsWith('rd')?e:null;},focus(){},scrollIntoView(){},
      set innerHTML(text){this.html=text;this.renders=(this.renders||0)+1;for(const match of text.matchAll(/id="([^"]+)"/g))element(match[1]);},
      get innerHTML(){return this.html||'';}};
    elements.set(id,e);return e;
  };
  const pane=element('pane');pane.innerHTML='<details id="rdPanel"></details>';
  const host={context:()=>context,getProjectState:()=>({contextToken:token}),getModelOperationState:()=>({blocked:operationBlocked}),
    readFeatureAttachment:()=>clone(value),
    reconstructionEdit(action,expected){assert.equal(expected,token);calls.push(clone(action));value=R.edit(value||R.empty(),action);if(options.syncNotification)listeners.get('project-info-changed')?.();return clone(value);}};
  const w={GeometryReconstructionData:R,GeometryReconstructionValues:require('../geometry-core/reconstruction-values.js'),ReferenceWorkspace:host,addEventListener:(name,fn)=>listeners.set(name,fn),
    SpaceModelWorkspace:{openReconstruction:async(...args)=>calls.push(['open',...args])}};
  const UI=new Function('window','ReferenceWorkspace','GeometryReconstructionData','document','feSurf',
    fs.readFileSync(file,'utf8')+'\nreturn window.ReconstructionWorkspace;')(w,host,R,{getElementById:id=>elements.get(id)},()=>({id:11}));
  UI.bindPane(pane,7);
  const click=id=>element('rdPanel').dispatch('click',{target:element(id)});
  const input=(id,text)=>{element(id).value=text;return element('rdPanel').dispatch('input',{target:element(id)});};
  const change=(id,text)=>{element(id).value=text;return element('rdPanel').dispatch('change',{target:element(id)});};
  return {UI,R,host,w,e:element,click,input,change,calls,listeners,
    get value(){return clone(value);},set value(v){value=clone(v);},
    newContext(){context={};value=null;token='context-b';},block(){operationBlocked=true;},
    history(next,previous=token){value=clone(next);token='context-a-history-'+(++historySerial);
      listeners.get('project-local-history')?.({detail:{previousContextToken:previous,contextToken:token}});
      listeners.get('project-info-changed')?.();}};
}
test('R13 UI starts with empty values and records each raw input as manual, without 3000/100',()=>{
  const f=fixture();f.click('rdAdd');
  const record=f.value.records[0];
  assert.deepEqual(Object.values(record.fields).map(x=>x.raw),['','','',''],'R13_NO_NUMERIC_DEFAULTS');
  assert.deepEqual(Object.values(record.fields).map(x=>x.unit),[null,null,null,null],'R13_UNIT_REQUIRES_EXPLICIT_SELECTION');
  assert.equal(f.e('rdHeightUnit').value,'','R13_UNIT_UNKNOWN_VISIBLE');
  assert.match(f.e('rdPanel').innerHTML,/<option value="">尚未選單位<\/option>/,'R13_UNIT_UNKNOWN_OPTION');
  assert.equal(f.e('rdBottomBasis').value,'unknown');
  f.input('rdHeightRaw','250.1');f.change('rdHeightUnit','cm');f.click('rdConfirmHeight');
  assert.equal(f.value.records[0].fields.height.confirmation.value,2501,'R13_CONFIRMED_EXACT_INPUT');
  assert.deepEqual(f.value.records[0].fields.height.source,{kind:'manual'});
  f.input('rdTopRaw','尚待量測');f.UI.flush();
  assert.equal(f.value.records[0].fields.top.raw,'尚待量測','R13_UNFINISHED_RAW_SURVIVES_FLUSH');
  assert.equal(f.value.records[0].fields.top.confirmation,null);
});
test('R13 focused DOM text without a final input event is flushed; invalid capacity blocks save',()=>{
  const f=fixture();f.click('rdAdd');f.e('rdHeightRaw').value=' 250.01 ';f.UI.flush();
  assert.equal(f.value.records[0].fields.height.raw,' 250.01 ','R13_FOCUSED_RAW_FLUSH');
  f.e('rdHeightRaw').value='x'.repeat(65);
  assert.throws(()=>f.UI.flush(),undefined,'R13_UNSAVED_RAW_MUST_BLOCK_SAVE');
  assert.equal(f.value.records[0].fields.height.raw,' 250.01 ');
  f.e('rdHeightRaw').value='待量';f.UI.flush();assert.equal(f.value.records[0].fields.height.raw,'待量');
});
test('R13 IME may save unfinished raw but cannot confirm or adopt during composition',async()=>{
  const f=fixture();f.click('rdAdd');
  f.change('rdHeightUnit','mm');
  f.e('rdPanel').dispatch('compositionstart',{target:f.e('rdHeightRaw')});
  const row=uiRow('composing-save');f.input('rdHeightRaw',row.raw);const before=f.calls.length,renders=f.e('rdPanel').renders;f.UI.flush();
  f.click('rdConfirmHeight');await f.click('rdAdopt');
  assert.equal(f.value.records[0].fields.height.raw,'2500','R13_COMPOSITION_RAW_CAPTURE');
  assert.equal(f.value.records[0].fields.height.confirmation,null,'R13_COMPOSITION_NOT_CONFIRMATION');
  assert.equal(f.calls.some(x=>Array.isArray(x)&&x[0]==='open'),false);
  assert.deepEqual({confirmation:f.value.records[0].fields.height.confirmation,adoptionOpened:f.calls.some(x=>Array.isArray(x)&&x[0]==='open'),saveAddsHistory:f.calls.length!==before,controlReplaced:f.e('rdPanel').renders!==renders},row.expected,'R13_ORACLE_COMPOSING_SAVE');
  f.e('rdPanel').dispatch('compositionend',{target:f.e('rdHeightRaw')});f.click('rdConfirmHeight');
  assert.equal(f.value.records[0].fields.height.confirmation.value,2500);
});
test('R13 explicit basis, separate derived confirmation and explicit record-to-face adoption',async()=>{
  const f=fixture();f.click('rdAdd');f.change('rdBottomUnit','mm');f.change('rdHeightUnit','mm');f.change('rdTopUnit','mm');f.input('rdBottomRaw','-20');f.click('rdConfirmBottom');
  assert.equal(f.value.records[0].fields.bottom.confirmation?.value,-20,'R13_UNKNOWN_DATUM_OBSERVATION_CAN_CONFIRM');
  assert.equal(f.e('rdAdopt').disabled,true,'R13_UNKNOWN_DATUM_CANNOT_ADOPT');
  f.change('rdBottomBasis','world-z');f.input('rdBottomNote','本工程世界 Z 零點');f.click('rdConfirmBottom');
  f.input('rdHeightRaw','2501');f.click('rdConfirmHeight');
  f.change('rdTopBasis','world-z');f.input('rdTopNote','同一世界 Z 零點');
  assert.equal(f.value.records[0].fields.top.confirmation,null,'R13_DERIVATION_IS_NOT_AUTO_CONFIRM');
  f.click('rdConfirmDerived');assert.equal(f.value.records[0].fields.top.confirmation.value,2481);
  await f.click('rdAdopt');assert.deepEqual(f.calls.at(-1),['open','rd-1',11],'R13_EXPLICIT_ENTRY');
  assert.equal(f.value.reviews.length,0,'R13_ENTRY_PREVIEW_NOT_MODEL_WRITE');
});
test('R13 context switch and external history cannot write obsolete UI back over current data',()=>{
  const f=fixture();f.click('rdAdd');const original=f.value;
  f.value=f.R.edit(original,{type:'edit',id:'rd-1',fields:{height:{raw:'2600',unit:'mm',basis:{kind:'distance',note:''}}}});
  f.e('rdHeightRaw').value='2700';
  assert.throws(()=>f.UI.flush(),undefined,'R13_HISTORY_OWNER_REJECTS_STALE_RAW');
  assert.equal(f.value.records[0].fields.height.raw,'2600');
  f.newContext();f.e('rdHeightRaw').value='2800';assert.throws(()=>f.UI.flush(),undefined,'R13_CONTEXT_OWNER_REJECTS_STALE_RAW');
  assert.equal(f.value,null,'R13_NO_CROSS_CONTEXT_WRITES');
});
test('R13 old project pane is read only until an explicit add, and existing R10 stays in the common group',()=>{
  const f=fixture();const html=f.UI.paneHTML(7);assert.equal(f.value,null);assert.equal(f.calls.length,0);
  assert.match(html,/房間高度/);assert.match(html,/人工輸入/);
  const app=fs.readFileSync(path.join(ROOT,'geometry-web/app.js'),'utf8');
  assert.match(app,/ReconstructionWorkspace\?\.paneHTML\(bid\)/,'R13_COMMON_LEGACY_AND_SHARED_ROOM_PANE');
  assert.match(app,/ReconstructionWorkspace\?\.bindPane\(pane, bid\)/,'R13_REAL_PANE_EVENT_BINDING');
  const htmlIndex=fs.readFileSync(path.join(ROOT,'geometry-web/index.html'),'utf8');
  for(const file of ['kernel/reconstruction-values.js','reconstruction-data.js','reconstruction-workspace.js'])
    assert.match(htmlIndex,new RegExp('<script src="'+file.replaceAll('.','\\.')+'"></script>'),'R13_REAL_MODULE_LOAD_'+file);
});
test('R13 typing keeps the original controls through synchronous or scheduled project notifications',()=>{
  const f=fixture({syncNotification:true});f.click('rdAdd');
  const before=f.e('rdPanel').renders;
  f.input('rdHeightRaw','27');
  assert.equal(f.e('rdPanel').renders,before,'R13_INPUT_DOM_NOT_REPLACED_DURING_WRITE');
  f.listeners.get('project-info-changed')();
  assert.equal(f.e('rdPanel').renders,before,'R13_INPUT_DOM_NOT_REPLACED_AFTER_WRITE');
  f.input('rdHeightRaw','270');assert.equal(f.value.records[0].fields.height.raw,'270');
});
test('R13 three provided heights visibly list their conflict, sources, relation and exact difference',()=>{
  const f=fixture();f.click('rdAdd');
  for(const stem of ['Bottom','Height','Top'])f.change('rd'+stem+'Unit','mm');
  f.input('rdBottomRaw','0');f.change('rdBottomBasis','world-z');f.input('rdBottomNote','世界 Z 零點');f.click('rdConfirmBottom');
  f.input('rdHeightRaw','2700');f.click('rdConfirmHeight');
  f.input('rdTopRaw','2800');f.change('rdTopBasis','world-z');f.input('rdTopNote','同一世界 Z');
  const text=f.e('rdPlanStatus').textContent;
  assert.match(text,/底高[^\n]*0[^\n]*高度[^\n]*2700[^\n]*頂高[^\n]*2800/s,'R13_CONFLICT_VISIBLE_VALUES');
  assert.match(text,/人工/,'R13_CONFLICT_VISIBLE_SOURCES');
  assert.match(text,/底高\s*[+＋]\s*高度\s*[=＝]\s*頂高/,'R13_CONFLICT_VISIBLE_RELATION');
  assert.match(text,/差/,'R13_CONFLICT_VISIBLE_DIFFERENCE_LABEL');
  assert.match(text,/100\s*mm/,'R13_CONFLICT_EXACT_DIFFERENCE_100_MM');
  // I63a（公理層.md:1937）不自行選擇優先真值；要解衝突須明示修改或撤回輸入。句尾提示逐字釘住（驗證 fu549s 撤回 X7）。
  assert.equal(text,'關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2700 mm（人工輸入）＝2700 mm，與頂高 2800 mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 100 mm。請核對三欄原件；不自動選擇或覆蓋任何一欄。','R13_CONFLICT_EDITOR_TEXT_EXACT');
  assert.equal(f.e('rdAdopt').disabled,true,'R13_CONFLICT_ADOPTION_REMAINS_BLOCKED');
  assert.equal(f.value.records[0].fields.top.raw,'2800','R13_CONFLICT_ALL_ORIGINALS_RETAINED');
  assert.equal(f.value.records[0].fields.top.confirmation,null,'R13_UNCONFIRMED_THIRD_STILL_PARTICIPATES');
  // B570-01。D51c（公理層.md:1016）以精確十進位值換算、cm 為精確十倍 mm；D51c（:1020）列出矛盾並阻擋；
  // I63a（:1931）不自定容差、（:1937）列出預期關係與實際差異。字面合法但不可確認的頂高照樣列矛盾，
  // 頂高與差值以精確十進位 mm 寫出，不捨入成 0、不截斷；句型沿用上面那一句。
  for(const [raw,unit,shown,difference] of [['2700.1','mm','2700.1','0.1'],['270.05','cm','2700.5','0.5'],['100000001','mm','100000001','99997301'],
      ['-0.5','mm','-0.5','-2700.5'],['2699.999','mm','2699.999','-0.001'],['2701.0','mm','2701','1'],
      ['2700.00000000000000001','mm','2700.00000000000000001','0.00000000000000001']]){
    f.input('rdTopRaw',raw);f.change('rdTopUnit',unit);
    assert.equal(f.e('rdPlanStatus').textContent,`關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2700 mm（人工輸入）＝2700 mm，與頂高 ${shown} mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 ${difference} mm。請核對三欄原件；不自動選擇或覆蓋任何一欄。`,'R13_B570_01_EDITOR_EXACT_CONFLICT_TEXT '+raw+' '+unit);
    assert.equal(f.e('rdAdopt').disabled,true,'R13_B570_01_EDITOR_CONFLICT_ADOPTION_BLOCKED '+raw+' '+unit);
    assert.deepEqual([f.value.records[0].fields.top.raw,f.value.records[0].fields.top.unit],[raw,unit],'R13_B570_01_EDITOR_ORIGINAL_RETAINED');
  }
  // 精確相等（2700.0 mm、270.0 cm）不是矛盾：維持可帶入的已定子集提示。解析不出值的字串與未選單位也維持不擋。
  for(const [raw,unit] of [['2700.0','mm'],['270.0','cm'],['2,700','mm'],['abc','mm'],['2700.1','']]){
    f.input('rdTopRaw',raw);f.change('rdTopUnit',unit);
    assert.equal(f.e('rdPlanStatus').textContent,'本筆仍有待補或待核對欄位；在建模頁明選「只建立已定資料」後，才能建立條件結果。','R13_B570_01_EDITOR_NO_CONFLICT_TEXT '+raw+' '+unit);
    assert.equal(f.e('rdAdopt').disabled,false,'R13_B570_01_EDITOR_NO_CONFLICT_ADOPTABLE '+raw+' '+unit);
  }
});
test('R13 blocked raw flush preserves the exact editor text when the pane is rebound',()=>{
  const f=fixture();f.click('rdAdd');f.input('rdHeightRaw','2500');
  f.e('rdHeightRaw').value='尚未失焦原字';f.block();
  assert.throws(()=>f.UI.flush(),undefined,'R13_BLOCKED_RAW_SAVE_REJECTED');
  assert.equal(f.value.records[0].fields.height.raw,'2500','R13_BLOCKED_RAW_ZERO_WRITE');
  f.UI.bindPane(f.e('pane'),7);
  assert.equal(f.e('rdHeightRaw').value,'尚未失焦原字','R13_BLOCKED_RAW_REBIND_PRESERVES_TEXT');
  assert.equal(f.value.records[0].fields.height.raw,'2500','R13_REBIND_DOES_NOT_COMMIT_REJECTED_RAW');
});
test('R13 IME after external history retains rejected composition text through the next notification',()=>{
  const f=fixture();f.click('rdAdd');const original=f.value;
  f.e('rdPanel').dispatch('compositionstart',{target:f.e('rdHeightRaw')});f.input('rdHeightRaw','二');
  f.value=original;f.listeners.get('project-info-changed')();
  f.e('rdHeightRaw').value='二七';f.e('rdPanel').dispatch('compositionend',{target:f.e('rdHeightRaw')});
  assert.equal(f.value.records[0].fields.height.raw,'','R13_HISTORY_NOT_OVERWRITTEN_BY_COMPOSITION');
  f.listeners.get('project-info-changed')();
  assert.equal(f.e('rdHeightRaw').value,'二七','R13_IME_HISTORY_FAILURE_PRESERVES_TEXT');
  assert.equal(f.e('rdAdopt').disabled,true,'R13_REJECTED_COMPOSITION_NOT_ADOPTABLE');
});
test('R13 owned local undo renews only its exact editor token and allows the next ordinary input',()=>{
  const f=fixture();f.click('rdAdd');const original=f.value;f.input('rdHeightRaw','2500');
  f.history(original);
  assert.equal(f.e('rdHeightRaw').value,'','R13_UI_RENDERED_UNDO_CONTENT');
  f.input('rdHeightRaw','2700');
  assert.equal(f.value.records[0].fields.height.raw,'2700','R13_UI_CONTINUES_AFTER_OWNED_HISTORY');
  assert.doesNotThrow(()=>f.UI.flush(),'R13_UI_SAVE_AFTER_OWNED_HISTORY');
  const g=fixture();g.click('rdAdd');const untouched=g.value;g.input('rdHeightRaw','2500');
  g.history(untouched,'wrong-prior-owner');g.input('rdHeightRaw','2800');
  assert.equal(g.value.records[0].fields.height.raw,'','R13_UNRELATED_HISTORY_EVENT_CANNOT_RENEW_OWNER');
  const before=g.host.getProjectState().contextToken;g.newContext();
  g.listeners.get('project-local-history')?.({detail:{previousContextToken:before,contextToken:g.host.getProjectState().contextToken}});
  assert.throws(()=>g.UI.flush(),undefined,'R13_HISTORY_EVENT_CANNOT_CROSS_CONTEXT');
  assert.equal(g.value,null,'R13_HISTORY_EVENT_ZERO_CROSS_CONTEXT_WRITE');
});
test('R13 busy save accepts an exact unchanged editor without writing and still rejects pending raw',()=>{
  const f=fixture();f.click('rdAdd');f.input('rdHeightRaw','2500');
  const before=clone(f.value),calls=f.calls.length;f.block();
  assert.doesNotThrow(()=>f.UI.flush(),'R13_BUSY_UNCHANGED_FLUSH_IS_READ_ONLY');
  assert.equal(f.calls.length,calls,'R13_BUSY_UNCHANGED_FLUSH_DOES_NOT_WRITE');
  assert.deepEqual(f.value,before,'R13_BUSY_UNCHANGED_FLUSH_PRESERVES_PROJECT');
  f.e('rdHeightRaw').value='2700';
  assert.throws(()=>f.UI.flush(),undefined,'R13_BUSY_PENDING_RAW_REMAINS_REJECTED');
  assert.equal(f.calls.length,calls,'R13_BUSY_PENDING_RAW_ZERO_WRITE');
  assert.equal(f.value.records[0].fields.height.raw,'2500','R13_BUSY_PENDING_RAW_KEEPS_SAVED_ORIGINAL');
});

test('R13 raw edit commits once per changed input and composing save adds no duplicate operation',()=>{
  const f=fixture();f.click('rdAdd');const count=f.calls.length,version=f.value.nextRevision;
  const row=uiRow('raw-input-history');for(const raw of row.inputs)f.input('rdHeightRaw',raw);
  assert.equal(f.calls.length,count+2,'R13_RAW_ONE_OPERATION_PER_CHANGED_INPUT');
  assert.ok(f.value.nextRevision>version,'R13_RAW_REVISION_TRACKED');
  const before=clone(f.value),saved=f.calls.length;
  f.UI.flush();assert.deepEqual({successfulChanges:saved-count,raw:f.value.records[0].fields.height.raw,confirmation:f.value.records[0].fields.height.confirmation,saveAddsHistory:f.calls.length!==saved},row.expected,'R13_ORACLE_RAW_INPUT_HISTORY');
  f.e('rdPanel').dispatch('compositionstart',{target:f.e('rdHeightRaw')});
  f.input('rdHeightRaw','二七');const composition=clone(f.value),composingCount=f.calls.length;
  f.UI.flush();
  assert.equal(f.calls.length,composingCount,'R13_COMPOSING_SAVE_NO_DUPLICATE_HISTORY');
  assert.deepEqual(f.value,composition,'R13_COMPOSING_SAVE_EXACT_CURRENT_RAW');
  assert.equal(f.e('rdHeightRaw').value,'二七','R13_COMPOSING_SAVE_RETAINS_INPUT_ELEMENT');
  f.e('rdPanel').dispatch('compositionend',{target:f.e('rdHeightRaw')});
  f.input('rdHeightRaw','二七');
  assert.equal(f.calls.length,composingCount,'R13_UNCHANGED_INPUT_IS_NOOP');
  assert.equal(saved,count+2);assert.equal(before.records[0].fields.height.raw,'27');
});

test('R13 actual underlay dispatcher mounts and binds the same editor in ordinary and D13 branches',()=>{
  const source=fs.readFileSync(process.env.GEOMETRY_R13_APP_SOURCE||path.join(ROOT,'geometry-web/app.js'),'utf8');
  const functionText=name=>{const start=source.indexOf('function '+name+'(');assert.ok(start>=0,'R13_REAL_UNDERLAY_FUNCTION_'+name);const end=source.indexOf('\nfunction ',start+1);return source.slice(start,end<0?undefined:end);};
  for(const shared of [false,true]){
    let mounted=0,bound=0,legacy=0,rooms=0;
    const reconstruction={paneHTML(){mounted++;return '<details id="rdPanel"></details>';},bindPane(){bound++;}};
    const room={roomForBoundary:()=>shared?{id:'room'}:null,paneHTML(){rooms++;return shared?'<details id="refRecordDetails">原頁歷史紀錄與核對</details>':'';},bindPane(){}};
    const reference={active:()=>null,reconstructionState:()=> 'unreviewed',paneHTML(){legacy++;return '<details id="refRecordDetails">來源紀錄與待補資訊</details>';},bindPane(){}};
    const outline={paneHTML:()=>'',bindPane(){}},env={window:{RoomCollectionWorkspace:room,ReconstructionWorkspace:reconstruction},RoomCollectionWorkspace:room,ReferenceWorkspace:reference,RoomOutlineWorkspace:outline,oc:{underlays:{}},fe:{fiTab:'underlay'},feSyncUnderlayReadonlyControls(){}};
    const api=new Function(...Object.keys(env),functionText('feUnderlayPaneHTML')+'\n'+functionText('feBindUnderlayPane')+'\nreturn {html:feUnderlayPaneHTML,bind:feBindUnderlayPane};')(...Object.values(env));
    const html=api.html(7);api.bind({querySelector:()=>null},7);
    assert.equal(mounted,1,'R13_ONE_EDITOR_PER_ROUTE_'+shared);assert.equal(bound,1,'R13_LIVE_BIND_PER_ROUTE_'+shared);
    assert.equal(legacy,shared?0:1,'R13_LEGACY_BRANCH_RETAINED_'+shared);assert.equal(rooms,1,'R13_ROOM_BRANCH_RETAINED_'+shared);
    assert.equal((html.match(/id="rdPanel"/g)||[]).length,1,'R13_NO_DUPLICATE_EDITOR_'+shared);
    assert.match(html,shared?/原頁歷史紀錄與核對/:/來源紀錄與待補資訊/,'R13_SOURCE_HISTORY_RETAINED_'+shared);
  }
});

test('R13 project record list survives a face switch without inventing a persistent association',()=>{
  const f=fixture();f.click('rdAdd');f.input('rdName','一號房');f.click('rdAdd');f.input('rdName','二號房');
  const before=JSON.stringify(f.value.records);f.UI.bindPane(f.e('pane'),8);
  const records=f.value.records;
  assert.deepEqual({storedAssociation:records.some(record=>record.association!=null),recordCountAfterFaceSwitch:records.length,recordBytesChangedByFaceSwitch:JSON.stringify(records)!==before},uiRow('unassociated-project-records').expected,'R13_ORACLE_PROJECT_RECORD_SCOPE');
  assert.match(f.e('rdPanel').innerHTML,/一號房/,'R13_BOTH_RECORDS_VISIBLE_AFTER_FACE_SWITCH');
  assert.match(f.e('rdPanel').innerHTML,/二號房/,'R13_BOTH_RECORDS_VISIBLE_AFTER_FACE_SWITCH');
});

test('R13 saved-model status keeps conditional scope and human-only top checks visible',async()=>{
  const f=fixture();f.click('rdAdd');const R=f.R,id=f.value.records[0].id;
  let value=R.edit(f.value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'world-z',note:''}},height:{raw:'2531',unit:'mm'}}});
  for(const field of ['bottom','height'])value=R.edit(value,{type:'confirm',id,field});
  // These are bounded owner records for the display seam, not geometric native evidence.
  const model=wall=>({id:'display-model',source:{},input:{mode:'plan',base_scene:'',settings:{bottom:0,height:2531,wall_thickness:wall}},result:{}});
  value.reviews.push(await R.makeReview(value,id,model(null)));f.value=value;
  const partial=f.UI.reviewSummary('display-model');
  assert.match(partial,/僅依本次已定資料的條件結果/,'R13_PARTIAL_MODEL_IS_NOT_FULLY_REVIEWED');
  assert.match(partial,/頂高：缺值/,'R13_PARTIAL_TOP_REASON_VISIBLE');assert.match(partial,/牆厚（選用）：缺值/,'R13_PARTIAL_WALL_REASON_VISIBLE');
  for(const [top,wall,topReason,wallReason] of [['?','100','非法值','需複核'],['','?','缺值','非法值']]){
    const pending=clone(value);pending.reviews=[];
    const edited=R.edit(pending,{type:'edit',id,fields:{top:{raw:top,unit:'mm',basis:{kind:'world-z',note:''}},wallThickness:{raw:wall,unit:'mm'}}});
    edited.reviews.push(await R.makeReview(edited,id,model(null)));f.value=edited;
    const summary=f.UI.reviewSummary('display-model');
    assert.match(summary,new RegExp('頂高：'+topReason),'R13_549_15_INVALID_TOP_REASON_VISIBLE');
    assert.match(summary,new RegExp('牆厚（選用）：'+wallReason),'R13_549_16_PENDING_WALL_REASON_VISIBLE');
    assert.match(summary,/僅依本次已定資料的條件結果/,'R13_549_PENDING_SUMMARY_STAYS_CONDITIONAL');
    assert.equal(edited.records[0].fields.top.raw,top);assert.equal(edited.records[0].fields.wallThickness.raw,wall);
  }
  value.reviews=[];value=R.edit(value,{type:'edit',id,fields:{top:{raw:'2531',unit:'mm',basis:{kind:'world-z',note:''}},wallThickness:{raw:'137',unit:'mm'}}});
  for(const field of ['top','wallThickness'])value=R.edit(value,{type:'confirm',id,field});
  value.reviews.push(await R.makeReview(value,id,model(137)));f.value=value;
  assert.match(f.UI.reviewSummary('display-model'),/明選 1 筆房間高度已核對/,'R13_FULLY_REVIEWED_EXPLICIT_SCOPE_VISIBLE');
  assert.match(f.UI.reviewSummary('display-model'),/頂高：僅人工核對（2531 mm），未直接供值/,'R13_TOP_HUMAN_CHECK_NOT_MODEL_SUPPLY_VISIBLE');
});

test('R13 canvas shared-image fixture preserves real source history with its actual owner selector',async()=>{
  // Execute the fixture's actual source-room construction; no browser or layout claim.
  const section=fs.readFileSync(path.join(ROOT,'geometry-web/canvas_sections/P4313.js'),'utf8');
  const start=section.indexOf('const plane=GeometrySourcePlane.fromPage(page'),end=section.indexOf("ReferenceWorkspace.setFeatureAttachment('source-rooms'",start);
  assert.ok(start>=0&&end>start,'R13_CANVAS_SHARED_FIXTURE_AVAILABLE');
  const S=require('../geometry-web/source-plane.js'),Rooms=require('../geometry-web/room-collection.js');
  const hash='1'.repeat(64),page={sourceId:hash,page:1,imgW:400,imgH:300,mmPerPx:10,x:0,y:0,rot:0,
    calibration:{points:[[0,0],[400,0]],distanceMm:4000,inputValue:4000,inputUnit:'mm'}};
  const boundary={kind:'unspecified',loops:[{verts:[[0,0],[4000,0],[4000,3000],[0,3000]],fixity:[1,1,1,1]}],geometryFingerprint:'2'.repeat(64)};
  const data=await new Function('GeometrySourcePlane','GeometryRoomCollection','page','api','return (async()=>{'+section.slice(start,end)+'return data;})();')(S,Rooms,page,async command=>{assert.equal(command,'boundary 4313');return boundary;});
  assert.doesNotThrow(()=>S.validate(data,new Map([[hash,{meta:{id:hash,hash,type:'image/png'}}]])),'R13_CANVAS_SHARED_FIXTURE_IS_VALID');
  assert.equal(data.legacyHistory?.length,1,'R13_CANVAS_SHARED_HISTORY_FIXTURE');
  assert.equal(data.legacyHistory[0].records[0].value,null,'R13_CANVAS_HISTORY_STAYS_MISSING');
  const roomSource=fs.readFileSync(path.join(ROOT,'geometry-web/room-collection-workspace.js'),'utf8');
  const hs=roomSource.indexOf('  function historyHTML('),he=roomSource.indexOf('  function bindHistory(',hs);
  assert.ok(hs>=0&&he>hs,'R13_REAL_SHARED_HISTORY_RENDERER');
  const history=new Function(roomSource.slice(hs,he)+'return historyHTML;')()(data,'p4313-plane',false);
  assert.match(history,/data-room-source-history="p4313-plane"/,'R13_SHARED_IMAGE_HISTORY_SELECTOR');
  assert.doesNotMatch(history,/id="refRecordDetails"/,'R13_IMAGE_HISTORY_HAS_NO_PDF_EVIDENCE_ID');
  assert.ok(section.includes("[data-room-source-history=\"p4313-plane\"]"),'R13_CANVAS_USES_ACTUAL_HISTORY_SELECTOR');
  const openPurposes=section.indexOf("ctl('#smBoundaryAdvanced > summary')"),choosePurpose=section.indexOf("select('#smFloor','boundary')");
  assert.ok(openPurposes>=0&&choosePurpose>openPurposes,'R13_CANVAS_EXPANDS_REAL_END_PURPOSE_CONTROLS');
  assert.ok(section.includes('await expectNativeDialog(')&&section.includes('message:newProjectMessage,accept:true'), 'R13_CANVAS_EXPECTS_ONLY_ITS_EXACT_NEW_PROJECT_DIALOG');
  assert.ok(section.includes('ReferenceWorkspace.context().dirty===true'),'R13_CANVAS_NEW_PROJECT_DIALOG_PINS_DIRTY_STATE');
  const messageLine=section.match(/    const newProjectMessage=([^\n]+);/);
  assert.ok(messageLine,'R13_CANVAS_EXACT_NEW_PROJECT_MESSAGE_AVAILABLE');
  const expectedMessage=new Function('dirty','return '+messageLine[1]+';');
  const ownerSource=fs.readFileSync(path.join(ROOT,'geometry-web/reference-workspace.js'),'utf8');
  const ownerStart=ownerSource.indexOf('  async function replaceWithEmpty('),ownerEnd=ownerSource.indexOf('    const previous=context()',ownerStart);
  assert.ok(ownerStart>=0&&ownerEnd>ownerStart,'R13_CANVAS_REAL_NEW_PROJECT_CONFIRM_OWNER');
  for(const dirty of [false,true]){
    let actual=null;
    await new Function('window','context','assertWritableLease','assertRoomDraftIdle','busy','oc','history','pendingLoad',
      ownerSource.slice(ownerStart,ownerEnd)+'}\nreturn replaceWithEmpty(false);')({confirm(message){actual=message;return false;}},()=>({dirty}),()=>{},()=>{},false,{busy:false},{group:null},false);
    assert.equal(expectedMessage(dirty),actual,'R13_CANVAS_EXACT_DIALOG_MATCHES_OWNER_'+dirty);
  }
});

// The browser driver must await the end of the actual App history operation,
// not only the earlier attachment swap. Keep repaint pending deterministically
// and execute the original handler, owner state and save guard without a browser.
function historyCompletionHarness(verb){
  const vm=require('node:vm');
  const app=fs.readFileSync(path.join(ROOT,'geometry-web/app.js'),'utf8').replace(/\r\n/g,'\n');
  const owner=fs.readFileSync(path.join(ROOT,'geometry-web/reference-workspace.js'),'utf8').replace(/\r\n/g,'\n');
  const section=fs.readFileSync(process.env.GEOMETRY_R13_CANVAS_SOURCE||path.join(ROOT,'geometry-web/canvas_sections/P4313.js'),'utf8');
  function between(source,startText,endText){
    const start=source.indexOf(startText),end=source.indexOf(endText,start);
    assert.ok(start>=0&&end>start,'R13_HISTORY_ACTUAL_SOURCE '+startText);
    assert.equal(source.indexOf(startText,start+1),-1,'R13_HISTORY_UNIQUE_SOURCE '+startText);
    return source.slice(start,end);
  }
  const marker=verb==='undo'?'Undo':'Redo';
  const pattern=new RegExp("await ctl\\('#face"+marker+"Button'\\);await waitForUI\\((`[^`]+`)\\);");
  const match=section.match(pattern);
  assert.ok(match,'R13_CANVAS_EXISTING_HISTORY_WAIT '+verb);
  const expression=new Function('feature','return '+match[1]+';')("ReferenceWorkspace.readFeatureAttachment('reconstruction-data')");
  const deferred=()=>{let resolve;const promise=new Promise(r=>{resolve=r;});return {promise,resolve};};
  const painting=deferred(),paintStarted=deferred(),faceRefresh=deferred(),faceStarted=deferred();
  const model={id:'model-r13',height:2700},review={modelId:model.id,scope:['room-r13']};
  const state={id:'project-r13',models:verb==='undo'?[model]:[],reviews:verb==='undo'?[review]:[]};
  const classes=new Set(),history={undo:[],redo:[],group:null,frame:{}},statuses=[];
  let serial=0;
  const context={oc:{busy:false,on:true,focus:{t:'face',id:4313},faces:[{kind:'boundary',id:4313}],spaces:[]},
    document:{body:{classList:{add:key=>classes.add(key),remove:key=>classes.delete(key)}}},
    window:{},fe:{},history,busy:false,sceneTransaction:null,preparingSceneLoad:false,pendingLoad:null,
    nativePending:0,nativeRevision:1,nativeSession:'session-r13',
    // reference-workspace.js observeNativeRevision keeps the exact decimal text of the
    // latest observed native revision beside the numeric copy (same session, same value).
    nativeDefinitionRevision:'1',connection:{phase:'ready',session:'session-r13'},
    modelOperationIdentities:new WeakMap(),uuid:()=>String(++serial),context:()=>state,
    getProjectState:()=>({id:state.id,contextToken:'context-r13',revision:1}),assertModelReady(){},assertEditable(){},
    ReferenceWorkspace:{context:()=>state,historyActionLabel:()=>null,getSpaceModels:()=>state.models,
      readFeatureAttachment:()=>({reviews:state.reviews})},
    api:async command=>{assert.equal(command,'line '+verb);state.models=verb==='redo'?[model]:[];state.reviews=verb==='redo'?[review]:[];return {ok:true};},
    clearCanvasSelections(){},renderObjects:()=>{paintStarted.resolve();return painting.promise;},
    feAfterChange:()=>{faceStarted.resolve();return faceRefresh.promise;},
    setStatus:message=>statuses.push(message),toast(){throw Error('R13_UNEXPECTED_BUSY_HISTORY_REENTRY');}};
  vm.createContext(context);
  vm.runInContext(between(app,'async function doUndoRedo(verb) {','\n$("btnUndo").addEventListener')+
    between(owner,'  function getModelOperationState() {','  function dirty(')+
    between(owner,'  function getEvidenceState() {','  const recoveryPeer=')+
    between(owner,'  function assertSaveReady(transactionOwner=null) {','  function unchanged('),context);
  context.ReferenceWorkspace.getEvidenceState=context.getEvidenceState;
  return {state,context,classes,statuses,painting,paintStarted,faceRefresh,faceStarted,
    start:()=>context.doUndoRedo(verb),ready:()=>vm.runInContext(expression,context),saveReady:()=>context.assertSaveReady()};
}
for(const verb of ['undo','redo'])test('R13 canvas '+verb+' waits for both App repaint stages before saving',async()=>{
  const h=historyCompletionHarness(verb),label='R13_CANVAS_'+verb.toUpperCase()+'_WAITS_FOR_HISTORY_IDLE';
  assert.equal(h.ready(),false,'R13_HISTORY_TARGET_NOT_REACHED '+verb);
  const operation=h.start();
  try{
    await h.paintStarted.promise;
    for(const stage of ['objects','face']){
      if(stage==='face'){h.painting.resolve();await h.faceStarted.promise;}
      assert.equal(h.state.models.length,verb==='redo'?1:0,'R13_HISTORY_MODEL_ALREADY_SWAPPED');
      assert.equal(h.state.reviews.length,verb==='redo'?1:0,'R13_HISTORY_REVIEW_ALREADY_SWAPPED');
      assert.equal(h.context.oc.busy,true,'R13_HISTORY_REPAINT_STILL_OWNED');
      assert.throws(h.saveReady,/請先完成目前的操作再保存/,'R13_REAL_SAVE_GUARD_REJECTS_REPAINT');
      console.log('R13_HISTORY_WAIT '+JSON.stringify({verb,stage,ocBusy:h.context.oc.busy,ownerBlocked:h.context.getEvidenceState().blocked,predicate:h.ready()}));
      assert.equal(h.ready(),false,label+' '+stage);
    }
  }finally{h.painting.resolve();h.faceRefresh.resolve();await operation;}
  assert.equal(h.context.oc.busy,false,'R13_HISTORY_FINALLY_RELEASED');
  assert.equal(h.classes.has('oc-busy'),false,'R13_HISTORY_PRESENTATION_RELEASED');
  assert.equal(h.ready(),true,'R13_HISTORY_WAIT_ACCEPTS_COMPLETION '+verb);
  assert.doesNotThrow(h.saveReady,'R13_SAVE_ALLOWED_AFTER_HISTORY_COMPLETION');
  // An idle owner is not sufficient: preserve each original data predicate.
  const originalModels=h.state.models,originalReviews=h.state.reviews;
  h.state.models=verb==='redo'?[]:[{}];assert.equal(h.ready(),false,'R13_HISTORY_MODEL_PREDICATE_RETAINED');
  h.state.models=originalModels;h.state.reviews=verb==='redo'?[]:[{}];assert.equal(h.ready(),false,'R13_HISTORY_REVIEW_PREDICATE_RETAINED');
  h.state.reviews=originalReviews;h.context.connection.phase='error';assert.equal(h.ready(),false,'R13_HISTORY_CONNECTION_MUST_BE_READY');
});

test('R13_I63C_SCOPE saved-model status counts every selected record and names omitted rows',async()=>{
  // I63c（公理層.md:1951）範圍 1 至 256 筆；D51b（:1004）未納入原因五類；D51b（:1008）呈現有效、過期或缺失。決策包第 13 題 549-25。
  const f=fixture();f.click('rdAdd');const R=f.R,id=f.value.records[0].id;
  let value=R.edit(f.value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'world-z',note:''}},height:{raw:'2531',unit:'mm'}}});
  for(const field of ['bottom','height'])value=R.edit(value,{type:'confirm',id,field});
  const model={id:'display-model',source:{},input:{mode:'plan',base_scene:'',settings:{bottom:0,height:2531,wall_thickness:null}},result:{}};
  value.reviews.push(await R.makeReview(value,id,model));value=R.edit(value,{type:'create',kind:'rc-column',name:'未量柱'});
  const rc=value.records[1];value.reviews[0].scope.unshift({recordId:rc.id,revision:rc.revision,reason:'not-selected',missing:false,disposition:'omitted'});
  f.value=value;let text='';assert.doesNotThrow(()=>{text=f.UI.reviewSummary('display-model');},'R13_I63C_SCOPE_SUMMARY_OPENS');
  assert.match(text,/明選 2 筆/,'R13_I63C_SCOPE_COUNT_VISIBLE');
  assert.match(text,/未量柱：本次明選不納入/,'R13_I63C_OMITTED_RECORD_REASON_VISIBLE');
  assert.match(text,/頂高：缺值/,'R13_I63C_ADOPTED_FIELD_REASON_STILL_VISIBLE');
});

test('R13_I63C_ADOPTED_ROWS saved-model status names source-only rows apart from supplied fields',async()=>{
  // D51b（公理層.md:1006）已採用列記實際用途；僅核對來源的列不證明其數值已用於幾何。R58b（:2829）呈現可展開其範圍。決策包第 13 題 549-25。
  const f=fixture();f.click('rdAdd');const R=f.R,id=f.value.records[0].id;
  let value=R.edit(f.value,{type:'edit',id,fields:{bottom:{raw:'0',unit:'mm',basis:{kind:'world-z',note:''}},height:{raw:'2531',unit:'mm'}}});
  for(const field of ['bottom','height'])value=R.edit(value,{type:'confirm',id,field});
  const model={id:'display-model',source:{},input:{mode:'plan',base_scene:'',settings:{bottom:0,height:2531,wall_thickness:null}},result:{}};
  value.reviews.push(await R.makeReview(value,id,model));value=R.edit(value,{type:'create',kind:'rc-column',name:'核對柱'});
  const rc=value.records[1];
  value.reviews[0].scope.push({recordId:rc.id,revision:rc.revision,snapshot:structuredClone(rc),uses:[],checks:[],
    omitted:['x','y','width','depth','bottom','top','height'].map(field=>({field,reason:'missing-value',detail:'empty'})),missing:false,disposition:'adopted'});
  f.value=value;let text='';assert.doesNotThrow(()=>{text=f.UI.reviewSummary('display-model');},'R13_I63C_ADOPTED_ROWS_SUMMARY_OPENS');
  assert.match(text,/明選 2 筆/,'R13_I63C_ADOPTED_ROWS_COUNT');
  assert.match(text,/核對柱：僅供人工核對來源，未供值/,'R13_I63C_SOURCE_ONLY_VISIBLE');
  assert.doesNotMatch(text,/核對柱：.*已核對/,'R13_I63C_SOURCE_ONLY_NOT_CLAIMED_REVIEWED');
});

test('R13_I63C_ROW_RELATIONS saved-model status lists each row\'s pending and contradicted fields',async()=>{
  // R58b（公理層.md:2819）逐列顯示待補、矛盾、需複核；不能把範圍內的困難資料移出換取全部已核對。R58b（:2829）可展開其範圍。
  // D51c（:1012）同一附件有房間高度、RC 柱、RC 樑三種紀錄，範圍含 RC 列時不能寫成「房間高度已核對」。D51c（:1020）列出矛盾。決策包第 13 題 549-25。
  const f=fixture(),R=f.R,sha=v=>require('node:crypto').createHash('sha256').update(R.canonical(v)).digest('hex');
  const basis=key=>({kind:key==='x'?'world-x':key==='y'?'world-y':['bottom','top'].includes(key)?'world-z':'distance',note:''});
  const fill=(value,id,raw)=>{value=R.edit(value,{type:'edit',id,fields:Object.fromEntries(Object.entries(raw).map(([key,text])=>[key,{raw:String(text),unit:'mm',basis:basis(key)}]))});
    for(const field of Object.keys(raw))value=R.edit(value,{type:'confirm',id,field});return value;};
  const SET={bottom:'bottom',height:'height',wallThickness:'wall_thickness'};
  const row=(value,id,uses,checks,omitted)=>{
    const snapshot=structuredClone(value.records.find(item=>item.id===id)),entry=key=>({field:key,revision:snapshot.fields[key].revision,value:snapshot.fields[key].confirmation.value,confirmationSha256:sha(snapshot.fields[key].confirmation)});
    return {recordId:id,revision:snapshot.revision,snapshot,uses:uses.map(key=>({...entry(key),setting:SET[key]})),checks:checks.map(key=>({...entry(key),purpose:'human-review'})),
      omitted:omitted.map(([field,kind])=>kind==='clash'?{field,reason:'needs-review',detail:'contradiction'}:{field,reason:'missing-value',detail:'empty'}),missing:false,disposition:'adopted'};
  };
  const model=wall=>({id:'display-model',source:{},input:{mode:'plan',base_scene:'',settings:{bottom:0,height:2531,wall_thickness:wall}},result:{}});
  let room=fill(R.edit(R.empty(),{type:'create',name:'客廳'}),'rd-1',{bottom:0,height:2531,top:2531,wallThickness:137});
  room.reviews.push(await R.makeReview(room,'rd-1',model(137)));
  // 範圍含 RC 柱、全部已核對：計數照實，但不寫成「房間高度」。
  let even=fill(R.edit(structuredClone(room),{type:'create',kind:'rc-column',name:'核對柱'}),'rd-2',{x:0,y:0,width:400,depth:400,bottom:0,height:2531,top:2531});
  even.reviews[0].scope.push(row(even,'rd-2',[],['x','y','width','depth','bottom','top','height'],[]));f.value=even;
  assert.equal(f.UI.reviewSummary('display-model'),'明選 2 筆補資料已核對；不代表整張圖完整。頂高：僅人工核對（2531 mm），未直接供值。核對柱：僅供人工核對來源，未供值','R13_I63C_RC_SCOPE_NOT_CALLED_ROOM_HEIGHT');
  // 僅核對來源的 RC 柱：底高＋高度≠頂高，逐列列出缺值與矛盾；整份只是已定子集。
  let odd=fill(R.edit(structuredClone(room),{type:'create',kind:'rc-column',name:'核對柱'}),'rd-2',{bottom:0,height:2531,top:9999});
  odd.reviews[0].scope.push(row(odd,'rd-2',[],[],[['x'],['y'],['width'],['depth'],['bottom','clash'],['top','clash'],['height','clash']]));
  odd.reviews[0].completeness='defined-subset';f.value=odd;
  assert.equal(f.UI.reviewSummary('display-model'),'僅依本次已定資料的條件結果；明選 2 筆仍有待補／待核對欄位。頂高：僅人工核對（2531 mm），未直接供值。'+
    '核對柱：僅供人工核對來源，未供值（X 起點：缺值、Y 起點：缺值、寬：缺值、深：缺值、底高：矛盾、頂高：矛盾、高度：矛盾）。'+
    // I63a（公理層.md:1937）衝突必列出涉及欄位、各自來源、預期關係與實際差異；用詞沿用編輯區（R13_CONFLICT_VISIBLE_*）。
    '核對柱矛盾，關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2531 mm（人工輸入）＝2531 mm，與頂高 9999 mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 7468 mm','R13_I63C_SOURCE_ONLY_ROW_FIELDS_VISIBLE');
  // 紀錄仍在時照舊用現行名稱，空名稱退回紀錄 id（同編輯區清單 item.name||item.id）；快照名稱只在紀錄已刪時用（I63c :1955 限失聯或改版）。
  // I63b（:1941）改名不推進修訂，狀態仍是目前有效。驗證 fu549t 阻擋項與撤回 D。
  for(const [title,shown] of [['丙','丙'],['','rd-2']]){
    const renamed=R.edit(structuredClone(odd),{type:'edit',id:'rd-2',name:title});f.value=renamed;
    assert.equal(f.R.reviewStatus(renamed,renamed.reviews[0]),'current');
    assert.match(f.UI.reviewSummary('display-model'),new RegExp(`。${shown}：僅供人工核對來源，未供值（[^）]*）。${shown}矛盾，關係：底高＋高度＝頂高。[^。]*實際差值為 7468 mm$`),'R13_I63C_PRESENT_RECORD_USES_CURRENT_NAME');
    assert.doesNotMatch(f.UI.reviewSummary('display-model'),/核對柱/,'R13_I63C_PRESENT_RECORD_IGNORES_SNAPSHOT_NAME');}
  f.value=odd;
  // 分列供值：未納入與人工核對逐欄標出紀錄名稱。
  let split=fill(R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'}),'rd-1',{bottom:0,height:2531,top:2531});split=fill(split,'rd-2',{wallThickness:137});
  split.reviews.push({...structuredClone(room.reviews[0]),completeness:'defined-subset',scope:[row(split,'rd-1',['bottom','height'],['top'],[['wallThickness']]),
    row(split,'rd-2',['wallThickness'],[],[['bottom'],['top'],['height']])]});f.value=split;
  assert.equal(f.UI.reviewSummary('display-model'),'僅依本次已定資料的條件結果；明選 2 筆仍有待補／待核對欄位。未納入：甲 牆厚（選用）：缺值；乙 底高：缺值；乙 頂高：缺值；乙 高度：缺值。'+
    '甲 頂高：僅人工核對（2531 mm），未直接供值','R13_I63C_SPLIT_SUPPLY_ROWS_NAMED');
  // 只供牆厚的列：底高＋高度≠頂高時，未納入欄位寫「矛盾」，不寫成需複核或缺值（D51c :1020；R58b :2819）。驗證 549c 撤回 W5。
  let wallClash=fill(R.edit(R.edit(R.empty(),{type:'create',name:'甲'}),{type:'create',name:'乙'}),'rd-1',{bottom:0,height:2531,top:2531});
  wallClash=fill(wallClash,'rd-2',{bottom:0,height:2531,top:9999,wallThickness:137});
  wallClash.reviews.push({...structuredClone(room.reviews[0]),completeness:'defined-subset',scope:[row(wallClash,'rd-1',['bottom','height'],['top'],[['wallThickness']]),
    row(wallClash,'rd-2',['wallThickness'],[],[['bottom','clash'],['top','clash'],['height','clash']])]});f.value=wallClash;
  assert.equal(f.UI.reviewSummary('display-model'),'僅依本次已定資料的條件結果；明選 2 筆仍有待補／待核對欄位。未納入：甲 牆厚（選用）：缺值；乙 底高：矛盾；乙 頂高：矛盾；乙 高度：矛盾。'+
    '甲 頂高：僅人工核對（2531 mm），未直接供值。乙矛盾，關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2531 mm（人工輸入）＝2531 mm，與頂高 9999 mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 7468 mm','R13_I63C_SUPPLIED_ROW_CONTRADICTION_VISIBLE');
  // I63a（公理層.md:1937）摘要列的是核對當時快照的差值：來源紀錄後改（過期）或刪除（缺失）後，編輯區已看不到這個衝突，摘要仍照列。
  // D51b（:1008）當時已核對與現在仍有效不可合成同一標記；I63c（:1955）保留原資料並顯示過期／缺失：非目前有效時矛盾句標明「核對當時」，名稱取快照。
  {const clash=/。乙核對當時矛盾，關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2531 mm（人工輸入）＝2531 mm，與頂高 9999 mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 7468 mm$/;
    const fixed=R.edit(structuredClone(wallClash),{type:'edit',id:'rd-2',fields:{top:{raw:'2531',unit:'mm',basis:basis('top')}}});f.value=fixed;
    assert.equal(f.R.reviewStatus(fixed,fixed.reviews[0]),'stale');
    assert.match(f.UI.reviewSummary('display-model'),clash,'R13_I63A_STALE_SUMMARY_KEEPS_SNAPSHOT_DIFFERENCE');
    const gone=R.edit(structuredClone(wallClash),{type:'delete',id:'rd-2'});f.value=gone;
    assert.equal(f.R.reviewStatus(gone,gone.reviews[0]),'missing');
    assert.match(f.UI.reviewSummary('display-model'),clash,'R13_I63A_MISSING_SUMMARY_KEEPS_SNAPSHOT_DIFFERENCE');
    assert.doesNotMatch(f.UI.reviewSummary('display-model'),/rd-2/,'R13_I63A_MISSING_SUMMARY_NAMES_FROM_SNAPSHOT');}
  // B570-01：頂高是字面合法的小數（不可確認、未確認）時同樣是矛盾列；摘要照精確十進位 mm 寫出頂高與差值（D51c :1016；I63a :1931、:1937）。
  {let fraction=fill(R.edit(structuredClone(room),{type:'create',kind:'rc-column',name:'小數柱'}),'rd-2',{bottom:0,height:2531});
    fraction=R.edit(fraction,{type:'edit',id:'rd-2',fields:{top:{raw:'253.15',unit:'cm',basis:basis('top')}}});
    const scope=row(fraction,'rd-2',[],[],[['x'],['y'],['width'],['depth'],['bottom','clash'],['top','clash'],['height','clash']]);
    fraction.reviews[0].scope.push(scope);fraction.reviews[0].completeness='defined-subset';f.value=fraction;
    assert.doesNotThrow(()=>f.R.validate(fraction),'R13_B570_01_FRACTION_CLASH_FIXTURE_VALID');
    assert.match(f.UI.reviewSummary('display-model'),/。小數柱矛盾，關係：底高＋高度＝頂高。底高 0 mm（人工輸入）＋高度 2531 mm（人工輸入）＝2531 mm，與頂高 2531\.5 mm（人工輸入）不符；頂高－（底高＋高度）的實際差值為 0\.5 mm$/,'R13_B570_01_SUMMARY_EXACT_FRACTION_DIFFERENCE');}
  // RC 樑沿用樑的關係名稱（D51c :1020「樑頂＝樑底＋樑深」），差值可為負。
  {let beam=fill(R.edit(structuredClone(room),{type:'create',kind:'rc-beam',name:'核對樑'}),'rd-2',{depth:600,bottom:2000,top:2500});
    beam.reviews[0].scope.push(row(beam,'rd-2',[],[],[['start'],['end'],['center'],['width'],['depth','clash'],['bottom','clash'],['top','clash']]));
    beam.reviews[0].completeness='defined-subset';f.value=beam;
    assert.doesNotThrow(()=>f.R.validate(beam),'R13_I63A_BEAM_FIXTURE_VALID');
    assert.match(f.UI.reviewSummary('display-model'),/核對樑矛盾，關係：樑底＋樑深＝樑頂。樑底 2000 mm（人工輸入）＋樑深 600 mm（人工輸入）＝2600 mm，與樑頂 2500 mm（人工輸入）不符；樑頂－（樑底＋樑深）的實際差值為 -100 mm$/,'R13_I63A_BEAM_SUMMARY_RELATION_AND_DIFFERENCE');}
  // 兩列矛盾各成一句，以句號分隔（驗證 fu549s 撤回 X5）。
  {let two=fill(R.edit(structuredClone(room),{type:'create',kind:'rc-column',name:'核對柱'}),'rd-2',{bottom:0,height:2531,top:9999});
    two=fill(R.edit(two,{type:'create',kind:'rc-beam',name:'核對樑'}),'rd-3',{depth:600,bottom:2000,top:2500});
    two.reviews[0].scope.push(row(two,'rd-2',[],[],[['x'],['y'],['width'],['depth'],['bottom','clash'],['top','clash'],['height','clash']]),
      row(two,'rd-3',[],[],[['start'],['end'],['center'],['width'],['depth','clash'],['bottom','clash'],['top','clash']]));
    two.reviews[0].completeness='defined-subset';f.value=two;
    assert.doesNotThrow(()=>f.R.validate(two),'R13_I63A_TWO_CLASH_FIXTURE_VALID');
    assert.match(f.UI.reviewSummary('display-model'),/。核對柱矛盾，關係：[^。]*。底高 0 mm[^。]*實際差值為 7468 mm。核對樑矛盾，關係：[^。]*。樑底 2000 mm[^。]*實際差值為 -100 mm$/,'R13_I63A_CLASH_ROWS_SENTENCE_SEPARATED');}
  // 範圍含「本次明選不納入」的 RC 列：名詞依未納入列的紀錄種類取，過期句也寫「補資料」（D51c :1012）。驗證 549c 撤回 W6、V6、V7。
  let excluded=R.edit(structuredClone(room),{type:'create',kind:'rc-column',name:'未量柱'});
  excluded.reviews[0].completeness='defined-subset';
  excluded.reviews[0].scope.push({recordId:'rd-2',revision:excluded.records[1].revision,reason:'not-selected',missing:false,disposition:'omitted'});
  f.value=excluded;assert.equal(f.R.reviewStatus(excluded,excluded.reviews[0]),'current');
  excluded=R.edit(excluded,{type:'edit',id:'rd-2',fields:{width:{raw:'400',unit:'mm',basis:basis('width')}}});f.value=excluded;
  assert.equal(f.R.reviewStatus(excluded,excluded.reviews[0]),'stale');
  assert.equal(f.UI.reviewSummary('display-model'),'補資料核對已過期；模型保留原確認版本。未納入紀錄：未量柱：本次明選不納入。頂高：僅人工核對（2531 mm），未直接供值','R13_I63C_STALE_NOUN_COUNTS_OMITTED_RC_ROW');
  // 對照：範圍只有房間高度時仍寫「房間高度」，過期與缺失兩句都是。
  {let only=structuredClone(room);only=R.edit(only,{type:'edit',id:'rd-1',fields:{top:{raw:'2530',unit:'mm',basis:basis('top')}}});f.value=only;
    assert.equal(f.UI.reviewSummary('display-model'),'房間高度核對已過期；模型保留原確認版本。頂高：僅人工核對（2531 mm），未直接供值','R13_I63C_STALE_NOUN_ROOM_ONLY');
    const gone=R.edit(structuredClone(room),{type:'delete',id:'rd-1'});f.value=gone;
    assert.equal(f.UI.reviewSummary('display-model'),'房間高度來源資料缺失；模型保留原確認版本。頂高：僅人工核對（2531 mm），未直接供值','R13_I63C_MISSING_NOUN_ROOM_ONLY');}
  // 範圍含 RC 列時，缺失句也寫「補資料」。
  {const gone=R.edit(structuredClone(even),{type:'delete',id:'rd-2'});f.value=gone;
    assert.match(f.UI.reviewSummary('display-model'),/^補資料來源資料缺失；模型保留原確認版本。/,'R13_I63C_MISSING_NOUN_COUNTS_RC_ROW');}
  // 範圍只有房間高度、含「本次明選不納入」的房間列：未納入列依現存紀錄種類算，仍寫「房間高度」（D51c :1012）。驗證 549d 撤回 M5。
  {let rooms=R.edit(structuredClone(room),{type:'create',name:'未量房'});
    rooms.reviews[0].completeness='defined-subset';
    rooms.reviews[0].scope.push({recordId:'rd-2',revision:rooms.records[1].revision,reason:'not-selected',missing:false,disposition:'omitted'});
    // 前置核對：手改的測資是合法、目前有效的核對（與上方 excluded 段同寫法），不是釘在不可能出現的狀態。
    assert.doesNotThrow(()=>f.R.validate(rooms),'R13_I63C_OMITTED_ROOM_ROW_FIXTURE_VALID');
    f.value=rooms;assert.equal(f.R.reviewStatus(rooms,rooms.reviews[0]),'current','R13_I63C_OMITTED_ROOM_ROW_FIXTURE_CURRENT');
    rooms=R.edit(rooms,{type:'edit',id:'rd-2',fields:{height:{raw:'2400',unit:'mm',basis:basis('height')}}});f.value=rooms;
    assert.equal(f.R.reviewStatus(rooms,rooms.reviews[0]),'stale');
    assert.equal(f.UI.reviewSummary('display-model'),'房間高度核對已過期；模型保留原確認版本。未納入紀錄：未量房：本次明選不納入。頂高：僅人工核對（2531 mm），未直接供值','R13_I63C_STALE_NOUN_OMITTED_ROOM_ROW');
    const gone=R.edit(structuredClone(rooms),{type:'delete',id:'rd-1'});f.value=gone;
    assert.equal(f.R.reviewStatus(gone,gone.reviews[0]),'missing');
    assert.match(f.UI.reviewSummary('display-model'),/^房間高度來源資料缺失；模型保留原確認版本。/,'R13_I63C_MISSING_NOUN_OMITTED_ROOM_ROW');}
});
