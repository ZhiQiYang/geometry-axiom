/* 18-3: existing product handlers; these test doubles do not prove browser behavior. */
'use strict';
const {assert,fs,path,vm,test,ROOT,copy,tick,settle,environment,officialFinish,frame,engineeringEnvironment}=require('./helpers/b183_finish_form_harness.cjs');

// Continuation guards below extend the original 21 cases without changing them.
function sourceCallback(e,action){
  const options=action==='sources'?e.c.EngineeringWorkspace.options:e.c.ParameterUI.options;
  assert.equal(typeof options?.onReturn,'function','S5_SOURCE_RETURN_CALLBACK_EXISTS');
  return options.onReturn;
}
function rawInput(e,key,value){
  const region=e.c.document.querySelector('#faceInspectorContent [data-fi-pane="prop"]').querySelector('[data-pf-workspace]');
  const query=region.querySelector;
  region.querySelector=selector=>['.pf-results','.pf-diagnostics'].includes(selector)?null:query(selector);
  region.handlers.input({type:'input',target:{dataset:{pfField:key},tagName:'INPUT',type:'text',value,closest:()=>region}});
}
test('S5_SOURCE_RAW_HALF_INPUT: input handlers preserve unfinished minus, leading zeros and spaces across both sources',async()=>{
  for(const action of ['sources','propose-threshold']){
    const e=environment();await e.open();e.edit();
    for(const [key,value] of [['name','  尚未完成  '],['origin.0','-'],['origin.1','00022'],['origin.2','-0'],['fillOrigin.0','-'],['gap.value',' 03 '],['h.value','-']])rawInput(e,key,value);
    const expected=copy(e.current.draft);await e.action(action);await sourceCallback(e,action)();
    assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_RAW_HALF_INPUT: '+action);
    assert.equal(e.current.phase,'editing');assert.equal(e.current.candidate,null);assert.deepEqual(e.history.undo,[]);
    assert.throws(()=>e.W._test.operations(e.current),/整數/,'S5_SOURCE_RAW_HALF_INPUT_VALIDATION');
  }
});
test('S5_SOURCE_RETURN_NEW_NAVIGATION: a late source return cannot pull focus from newer face work',async()=>{
  for(const action of ['sources','propose-threshold']){
    const e=environment();await e.open();e.edit();await e.action(action);const callback=sourceCallback(e,action),count=e.sessions.length;
    const focus=e.c.oc.focus={t:'face',id:99};const navigation=++e.c.oc.navigationSequence;
    await callback();assert.equal(e.W.isOpen,false,'S5_SOURCE_RETURN_NEW_NAVIGATION: '+action);
    assert.equal(e.c.oc.focus,focus);assert.equal(e.c.oc.navigationSequence,navigation);assert.equal(e.sessions.length,count);
  }
});
test('S5_SOURCE_RETURN_CHANGED_PLACEMENT: changing the focused placement invalidates a delayed return',async()=>{
  const e=environment();e.c.oc.focus.placementId=12;await e.open();e.edit();await e.action('sources');
  const focus=e.c.oc.focus;focus.placementId=99;await sourceCallback(e,'sources')();
  assert.equal(e.W.isOpen,false,'S5_SOURCE_RETURN_CHANGED_PLACEMENT');assert.equal(e.c.oc.focus,focus);assert.equal(e.c.oc.focus.placementId,99);
});
test('S5_SOURCE_PENDING_READ_NEW_WORK: a delayed reread cannot replace or close a newer form',async()=>{
  const e=environment();await e.open();e.edit();await e.action('propose-threshold');const callback=sourceCallback(e,'propose-threshold'),call=e.c.apiRequest;let release;
  e.c.apiRequest=command=>command==='engineering-read'?new Promise(resolve=>{release=()=>resolve({ok:true,state:copy(e.sources)});}):call(command);
  const returning=callback();await settle();assert.equal(typeof release,'function','S5_SOURCE_PENDING_READ_SETUP');
  e.c.apiRequest=call;await e.open();rawInput(e,'name','新的工作不可被覆蓋');const current=e.current;
  release();await returning;assert.equal(e.current,current,'S5_SOURCE_PENDING_READ_NEW_WORK');assert.equal(e.W.isOpen,true);assert.equal(e.current.draft.name,'新的工作不可被覆蓋');
});
// 具名撤回 S5_SOURCE_DELETED_TARGET（決策包第 6 題第 3 項）：外部變更後「保留舊輸入、禁止套回」
// 條文推不出（I8a 公理層.md:1313-1326 只要求重新預覽）。改回 main 16f64b652 的返回行為：
// 依目前定義重讀，原完成面仍在就重選；舊輸入不帶回，表單不退役，可照常預覽。
test('S5_SOURCE_CHANGED_TARGET_REREAD: an externally changed or removed target rereads current definitions like main',async()=>{
  for(const [label,change] of [['removed',e=>{e.state.finishSurfaces=[];}],['renamed',e=>{e.state.finishSurfaces[0].name='外部改名';}]]){
    for(const action of ['sources','propose-threshold']){
      const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();const edited=e.edit();await e.action(action);change(e);
      await sourceCallback(e,action)();const tag='S5_SOURCE_CHANGED_TARGET_REREAD '+label+' '+action,s=e.current;
      assert.equal(e.W.isOpen,true,tag);assert.equal(s.retired,false,tag+' not retired');assert.equal(s.phase,'editing',tag);assert.equal(s.candidate,null,tag);
      assert.notDeepEqual(copy(s.draft),edited,tag+' old input not reapplied');
      if(label==='removed')assert.deepEqual(copy([s.selection.finish,s.draft.name,s.draft.origin]),[null,'',['','','']],tag+' fresh new finish');
      else assert.deepEqual(copy([s.selection.finish,s.draft.name,s.draft.origin]),[7,'外部改名',['10','20','2490']],tag+' current definition');
      assert.match(s.reason,/先前輸入未帶回/,tag+' reason');assert.doesNotMatch(s.reason,/決策包/,tag+' no internal ticket in visible text');
      assert.deepEqual(e.history.undo,[],tag+' zero write');
      assert.match(e.html,/data-pf-action="preview">預覽</,tag+' preview enabled');
    }
  }
});
test('S5_SOURCE_EXACT_CONFIRMED_OWNER: changed card, field kind or generation cannot auto-select the threshold',async()=>{
  for(const change of [e=>{e.sources.parameters[0].fields[0].value.num='9';},e=>{e.sources.parameters[0].fields[0].type='count';},e=>{e.project.revision++;}]){
    const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');
    const card={id:91,name:'這一次的 X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
    e.sources.parameters.push(copy(card));e.c.ParameterUI.options.onConfirmed(card);change(e);await sourceCallback(e,'propose-threshold')();
    assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_EXACT_CONFIRMED_OWNER');assert.equal(e.current.candidate,null);
  }
});
test('S5_SOURCE_READ_RETRY_CONFIRMED: retrying a failed read still applies only the exact confirmed threshold',async()=>{
  const e=environment();await e.open();const expected=e.edit();await e.action('propose-threshold');
  const card={id:91,name:'可重讀的 X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
  e.sources.parameters.push(copy(card));e.c.ParameterUI.options.onConfirmed(card);const call=e.c.apiRequest;
  e.c.apiRequest=async command=>command==='engineering-read'?{ok:false,error:'來源暫時不可讀'}:call(command);
  await sourceCallback(e,'propose-threshold')();assert.deepEqual(copy(e.current.draft),expected,'S5_SOURCE_READ_RETRY_CONFIRMED_RAW');
  e.c.apiRequest=call;await e.action('preview');assert.deepEqual(copy(e.current.draft),{...expected,threshold:'91:1'},'S5_SOURCE_READ_RETRY_CONFIRMED');assert.equal(e.current.candidate,null);
});
test('S5_MATERIAL_QUEUED_RETURN_OWNER: a new source opening supersedes a close callback queued in the same turn',async()=>{
  const e=engineeringEnvironment();let count=0;await e.W.open({section:'materials',onReturn:()=>++count});e.W.close();
  const opening=e.W.open({section:'materials'});await opening;await settle();
  assert.equal(count,0,'S5_MATERIAL_QUEUED_RETURN_OWNER');assert.equal(e.W.isOpen,true);assert.deepEqual(e.errors,[]);
});
test('S5_MATERIAL_QUEUED_RETURN_CONTEXT: a project replacement before the queued callback prevents return',async()=>{
  const e=engineeringEnvironment();let count=0;await e.W.open({section:'materials',onReturn:()=>++count});e.W.close();e.project.contextToken='replacement-before-microtask';
  await settle();assert.equal(count,0,'S5_MATERIAL_QUEUED_RETURN_CONTEXT');assert.deepEqual(e.errors,[]);
});
test('S5_SOURCE_CANCEL_RETRY_TICKET: cancelling a failed reread invalidates the old source continuation',async()=>{
  const e=environment();await e.open();e.edit();await e.action('propose-threshold');const callback=sourceCallback(e,'propose-threshold'),call=e.c.apiRequest;
  e.c.apiRequest=async command=>command==='engineering-read'?{ok:false,error:'來源暫時不可讀'}:call(command);
  await callback();assert.equal(e.current.retired,true,'S5_SOURCE_CANCEL_RETRY_SETUP');e.c.apiRequest=call;await e.action('cancel');const count=e.sessions.length;
  await callback();assert.equal(e.W.isOpen,false,'S5_SOURCE_CANCEL_RETRY_TICKET');assert.equal(e.sessions.length,count);assert.deepEqual(e.history.undo,[]);
});
// 決策包第 6 題第 6 項（回歸）：表單已退役或讀取失敗時，main 16f64b652 仍會關表單並開工程規格。
// #560 的 suspendForSource 拒絕保存書籤後直接 return，按鈕沒有停用、按了也沒反應。
test('S5_SOURCE_BUTTON_UNRESUMABLE_OPENS_ENGINEERING: retired or unread forms still open the engineering spec like main',async()=>{
  for(const label of ['read-failed','retired']){
    const e=environment(),call=e.c.apiRequest;
    if(label==='read-failed'){e.c.apiRequest=async command=>command==='panel-fill-read'?{ok:false,error:'暫時不可讀'}:call(command);assert.equal(await e.W.open(4),false);}
    else{await e.open();e.edit();e.W.invalidate('外部變更');assert.equal(e.current.retired,true);}
    await e.action('sources');const tag='S5_SOURCE_BUTTON_UNRESUMABLE_OPENS_ENGINEERING '+label;
    assert.equal(e.c.EngineeringWorkspace.isOpen,true,tag);assert.equal(e.W.isOpen,false,tag+' form closed');
    assert.equal(typeof e.c.EngineeringWorkspace.options?.onReturn,'undefined',tag+' no resume ticket');assert.deepEqual(e.history.undo,[],tag+' zero write');
  }
});
// 決策包第 6 題第 3 項的後續（驗證 nonblocking 2、3）：來源沒開啟時，只有真的保留了原輸入才可說
// 「已保留原輸入」；外部變更走 main 的重讀，舊輸入已丟，狀態句要和表單一致。
test('S5_SOURCE_START_FAILED_REASON_MATCHES_FORM: a failed source start only claims kept input when the input was kept',async()=>{
  for(const action of ['sources','propose-threshold']){
    for(const label of ['changed','unchanged']){
      const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();const edited=e.edit();
      const fail=()=>{if(label==='changed')e.state.finishSurfaces[0].name='外部改名';};
      if(action==='sources')e.c.EngineeringWorkspace.open=async function(){fail();throw new Error('模擬開啟失敗');};
      else e.c.ParameterUI.create=async function(options){this.options=options;fail();return false;};
      await e.action(action);const s=e.current,tag='S5_SOURCE_START_FAILED_REASON_MATCHES_FORM '+action+' '+label;
      assert.equal(e.W.isOpen,true,tag);assert.equal(s.retired,false,tag+' not retired');assert.deepEqual(e.history.undo,[],tag+' zero write');
      assert.ok(s.reason.startsWith(action==='sources'?'來源未開啟：模擬開啟失敗。':'來源未開啟。'),tag+' failure reported');
      if(label==='changed'){
        assert.equal(s.draft.name,'外部改名',tag+' current definition');assert.notDeepEqual(copy(s.draft),edited,tag+' old input dropped');
        assert.doesNotMatch(s.reason,/已保留/,tag+' no kept claim');assert.match(s.reason,/先前輸入未帶回/,tag+' dropped stated');
      }else{assert.deepEqual(copy(s.draft),edited,tag+' input kept');assert.match(s.reason,/已保留原輸入/,tag+' kept stated');}
    }
  }
});
test('S5_SOURCE_CHANGED_THRESHOLD_REASON_ONCE: the external-change threshold return says it reread only once',async()=>{
  const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();e.edit();await e.action('propose-threshold');
  e.state.finishSurfaces[0].name='外部改名';await e.c.ParameterUI.options.onReturn();const reason=e.current.reason;
  assert.equal(reason.split('重新讀取').length-1,1,'S5_SOURCE_CHANGED_THRESHOLD_REASON_ONCE: '+reason);
  assert.match(reason,/先前輸入未帶回/);assert.match(reason,/未帶入未確認或已變更的來源。請明選有效尺寸欄位。$/);
});
// 驗證報告撤回 W1：變更時不重選原完成面。兩個完成面時 open() 不會自己選回第二個。
test('S5_SOURCE_CHANGED_RESELECTS_ORIGINAL_FINISH: after an external change the originally selected finish is reselected like main',async()=>{
  for(const action of ['sources','propose-threshold']){
    const e=environment();e.state.finishSurfaces.push(officialFinish(),{...officialFinish(),id:8,name:'第二完成面'});await e.open();
    const region=e.c.document.querySelector('#faceInspectorContent [data-fi-pane="prop"]').querySelector('[data-pf-workspace]');
    region.handlers.change({type:'change',target:{dataset:{pfField:'selectFinish'},tagName:'SELECT',value:'8',closest:()=>region}});
    const tag='S5_SOURCE_CHANGED_RESELECTS_ORIGINAL_FINISH '+action;assert.equal(e.current.selection.finish,8,tag+' setup');
    e.edit();await e.action(action);e.state.finishSurfaces[1].name='外部改名';await sourceCallback(e,action)();
    assert.equal(e.current.retired,false,tag);assert.equal(e.current.selection.finish,8,tag);assert.equal(e.current.draft.name,'外部改名',tag+' current definition');
    assert.deepEqual(e.history.undo,[],tag+' zero write');
  }
});
// 驗證報告撤回 W3：變更時仍帶入本次已確認且未變的門檻（main 16f64b652 的門檻返回同樣如此）。
test('S5_SOURCE_CHANGED_KEEPS_CONFIRMED_THRESHOLD: an external change still applies the exact confirmed threshold',async()=>{
  const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();e.edit();await e.action('propose-threshold');
  const card={id:91,name:'這一次的 X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
  e.sources.parameters.push(copy(card));e.c.ParameterUI.options.onConfirmed(card);e.state.finishSurfaces[0].name='外部改名';
  await e.c.ParameterUI.options.onReturn();const s=e.current,tag='S5_SOURCE_CHANGED_KEEPS_CONFIRMED_THRESHOLD';
  assert.equal(s.retired,false,tag);assert.equal(s.draft.name,'外部改名',tag+' current definition');
  assert.deepEqual([s.draft.fill,s.draft.threshold],[true,'91:1'],tag);assert.match(s.reason,/已建立來源：這一次的 X／X（91:1）/,tag+' reason');
  assert.equal(s.candidate,null);assert.deepEqual(e.history.undo,[],tag+' zero write');
});
// 驗證報告 verify-560c 條文鏡頭 nonblocking 1（決策包第 6 題第 3 項）：門檻提議的常駐句不可說返回一律保留輸入。
// 未變更時保留；原完成面、鋪排或宿主定義在外部變更時依目前定義重讀、不帶回（I8a，公理層.md:1313-1314、:1326）。
test('S5_SOURCE_PROPOSAL_TEXT_MATCHES_RETURN: the threshold proposal text states both return outcomes the form actually takes',async()=>{
  const proposalText=e=>{e.current.emit();const m=/<section data-pf-threshold-proposal><p>([^<]*)<\/p>/.exec(e.html);assert.ok(m,'S5_SOURCE_PROPOSAL_TEXT_MATCHES_RETURN proposal shown');return m[1];};
  for(const label of ['unchanged','changed']){
    const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();const edited=e.edit();const text=proposalText(e);
    const tag='S5_SOURCE_PROPOSAL_TEXT_MATCHES_RETURN '+label;
    assert.match(text,/8 mm/,tag+' 8 mm kept');assert.match(text,/取消鋪排不撤銷/,tag+' UI03 wording kept');assert.match(text,/舊候選不可確認/,tag);
    await e.action('propose-threshold');if(label==='changed')e.state.finishSurfaces[0].name='外部改名';
    await e.c.ParameterUI.options.onReturn();const s=e.current;
    if(label==='unchanged'){assert.deepEqual(copy(s.draft),edited,tag+' behavior kept');assert.match(text,/保留本次輸入/,tag+' text says kept');}
    else{assert.notDeepEqual(copy(s.draft),edited,tag+' behavior dropped');assert.match(text,/外部變更[^。]*不帶回/,tag+' text says dropped on external change');}
  }
});
// 驗證報告 verify-560c 程式鏡頭 nonblocking 1：ParameterUI.create 回 false，但本次門檻卡已確認。
// 表單已帶入該門檻，狀態句不可再說「來源未開啟」；變更與未變更兩種都要和表單一致。
test('S5_SOURCE_START_FAILED_CONFIRMED_THRESHOLD: a confirmed threshold after a falsy create is reported as applied, not as unopened',async()=>{
  for(const label of ['changed','unchanged']){
    const e=environment();e.state.finishSurfaces.push(officialFinish());await e.open();const edited=e.edit();
    const card={id:91,name:'這一次的 X',fields:[{id:1,name:'X',type:'dimension',value:{num:'8',den:'1',unit:'mm'}}]};
    e.c.ParameterUI.create=async function(options){this.options=options;e.sources.parameters.push(copy(card));options.onConfirmed(copy(card));
      if(label==='changed')e.state.finishSurfaces[0].name='外部改名';return false;};
    await e.action('propose-threshold');const s=e.current,tag='S5_SOURCE_START_FAILED_CONFIRMED_THRESHOLD '+label;
    assert.equal(e.W.isOpen,true,tag);assert.equal(s.retired,false,tag+' not retired');assert.deepEqual(e.history.undo,[],tag+' zero write');
    assert.deepEqual([s.draft.fill,s.draft.threshold],[true,'91:1'],tag+' threshold applied');
    assert.doesNotMatch(s.reason,/來源未開啟/,tag+' no unopened claim: '+s.reason);
    assert.match(s.reason,/已建立來源：這一次的 X／X（91:1）/,tag+' applied stated: '+s.reason);
    if(label==='changed'){assert.equal(s.draft.name,'外部改名',tag+' current definition');assert.match(s.reason,/先前輸入未帶回/,tag+' dropped stated');}
    else{assert.deepEqual(copy({...s.draft,threshold:edited.threshold}),edited,tag+' other input kept');assert.doesNotMatch(s.reason,/先前輸入未帶回/,tag);}
  }
});
