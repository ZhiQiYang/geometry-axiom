'use strict';
// Author diagnostic only: Chromium has NOT been run for this delivery.
// Requires complete H5 UI plus the R18 I24 formatter patch, an isolated
// serve.py/native bridge, and a disposable Chrome remote debugging endpoint.
// GEOMETRY_TEST_URL=http://127.0.0.1:8799/ GEOMETRY_CDP_URL=http://127.0.0.1:9222 node tests/diagnostics/b188/stagger-refusal-browser.cjs
const assert=require('node:assert/strict'),cdp=require('../../../geometry-web/cdp_helpers.js');
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function scenarios({send,read,wait,click,exceptions}){
  let ctl;
  ctl=cdp.makeCtl({eval_:read,sleep,click},{scroll:'center',attempts:8,pollMs:80,settleMs:100,hitElement:true,
    before:async selector=>{if(selector==='#btnQuickGrid')await cdp.openCreateObjectMenu(read,ctl)(selector);}});
  const key=cdp.makeKey({send,sleep},{afterMs:80}),fill=cdp.makeFill({ctl,key,send,sleep},{afterMs:80});
  const history=cdp.makeHistoryOracle(read,'b188-stagger-refusal');
  const query=command=>read(`apiRequest(${JSON.stringify(command)}).then(r=>{if(!r.ok)throw Error(JSON.stringify(r));return r;})`);
  const dump=async()=>(await query('dump')).text;
  const state=async()=>({scene:await dump(),objects:await query('objects'),references:await query('references'),
    drafts:await read(`ReferenceWorkspace.readGridDrafts()`),project:await read(`ReferenceWorkspace.getProjectState()`)});
  const idle=()=>wait(`!oc.busy && !ReferenceWorkspace.busy && !$('infiniteGridWorkspace')?.classList.contains('ig-busy') && !document.querySelector('.reference-impact[open]')`);
  const impact=()=>wait(`!!document.querySelector('.reference-impact[open]') && !!$('impact-confirm') && !!$('impact-cancel')`);
  const report=(name,actual)=>{console.log(JSON.stringify({check:name,ok:true,...(actual===undefined?{}:{actual})}));};
  const zero=async(name,before,pin)=>{assert.deepEqual(await state(),before,name);assert.equal(await history.unchanged(pin),true,name+'_HISTORY_IDENTITIES');report(name);};
  for(const width of [1400,390]){
    const tag='B188_R18_BROWSER_'+width;
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
    // Only reset is a fixture operation. All definitions, previews, recovery,
    // confirmation and Undo/Redo below are real pointer/key operations.
    await read(`(async()=>{resetSceneFocus();await setView3(false);closePanels();const r=await api('reset');if(!r.ok)throw Error(JSON.stringify(r));if(!await renderObjects())throw Error('fixture render failed');})()`);
    await idle();assert.equal((await read(`ReferenceWorkspace.readGridDrafts()`)).drafts.length,0,tag+'_ISOLATED_START');
    await ctl(width===390?'#btnQuickGrid':'#btnNewGridSystem');
    await wait(`!!$('infiniteGridWorkspace')?.open && !$('infiniteGridWorkspace').classList.contains('ig-busy') && !$('igName').disabled`);
    await fill('#igName','R18 雙軸相位差 '+width);await fill('#igUStep',600);await fill('#igVStep',600);
    await ctl('[data-ig-add-stagger="u"]');await fill('#igUStagger',400);
    await ctl('[data-ig-add-stagger="v"]');await fill('#igVStagger',300);await key('Tab','Tab',9);
    assert.deepEqual(await read(`({u:$('igUStagger').value,v:$('igVStagger').value})`),{u:'400',v:'300'},tag+'_REAL_INPUT');
    const rejectedBefore=await state(),rejectedHistory=await history.capture();
    await ctl('#igSaveSource');await impact();
    const refusal=await read(`(()=>{const d=document.querySelector('.reference-impact[open]'),p=d.querySelector('.impact-violation[data-refusal-code="STAGGER_TWO_AXES"]'),details=d.querySelector('.impact-diagnostic');return {disabled:$('impact-confirm').disabled,cancel:$('impact-cancel').textContent,primary:p?.textContent||'',code:p?.dataset.refusalCode||'',summary:details?.querySelector('summary')?.textContent||'',raw:details?.querySelector('code')?.textContent||'',detailsClosed:!!details&&!details.open,width:d.clientWidth,scrollWidth:d.scrollWidth,bodyWidth:document.documentElement.clientWidth,bodyScroll:document.documentElement.scrollWidth};})()`);
    assert.equal(refusal.disabled,true,tag+'_CONFIRM_DISABLED');assert.equal(refusal.cancel,'返回修改',tag+'_RETURN_ACTION');
    const located=refusal.primary.match(/^位置：網格系統 (0|[1-9]\d*)／u、v 軸相位差\n/);assert.ok(located,tag+'_READABLE_LOCATION');
    assert.equal(refusal.primary,`位置：網格系統 ${located[1]}／u、v 軸相位差\n原因：這次編輯讓 u、v 兩軸同時設了相位差；新提交只能有一軸錯開。\n修改：返回網格設定，只保留一軸的相位差，移除另一軸的相位差後再重新預覽。`,tag+'_READABLE_REASON_FIX');
    assert.equal(refusal.code,'STAGGER_TWO_AXES',tag+'_KNOWN_CODE');assert.equal(refusal.detailsClosed,true,tag+'_RAW_ON_DEMAND');
    assert.ok(refusal.raw.includes('實際：'),tag+'_RAW_PRESENT');
    const raw=refusal.raw.slice(refusal.raw.lastIndexOf('實際：')+3),native=raw.replace(/^line [0-9]+: /,'');
    assert.equal(native,`I24: 網格系統 ${located[1]} 的 u、v 兩軸都設了相位差。同一份網格只能有一軸錯開（D10b）；請只保留一軸的 stagger`,tag+'_NATIVE_RAW_EXACT');
    assert.ok(refusal.summary.includes('STAGGER_TWO_AXES')&&refusal.summary.includes('I24'),tag+'_DIAGNOSTIC_SUMMARY');
    assert.ok(refusal.scrollWidth<=refusal.width+1&&refusal.bodyScroll<=refusal.bodyWidth+1,tag+'_NO_HORIZONTAL_OVERFLOW');
    report(tag+'_READABLE_REFUSAL',refusal);await zero(tag+'_REJECT_ZERO_STATE',rejectedBefore,rejectedHistory);
    await ctl('.reference-impact .impact-diagnostic summary');
    assert.equal(await read(`document.querySelector('.reference-impact .impact-diagnostic').open`),true,tag+'_OPEN_RAW_DETAILS');
    assert.equal(await read(`document.querySelector('.reference-impact .impact-diagnostic code').textContent`),refusal.raw,tag+'_RAW_DETAILS_UNCHANGED');
    await ctl('#impact-cancel');await idle();await zero(tag+'_RETURN_ZERO_STATE',rejectedBefore,rejectedHistory);await history.release(rejectedHistory);
    assert.deepEqual(await read(`({u:$('igUStagger').value,v:$('igVStagger').value})`),{u:'400',v:'300'},tag+'_RETURN_RETAINS_INPUT');
    // Follow the displayed fix through the existing v card and remove action.
    await ctl('[data-ig-pick-axis="v"]');await ctl('[data-ig-remove-stagger="v"]');
    assert.deepEqual(await read(`({u:$('igUStagger').value,v:$('igVStagger').value})`),{u:'400',v:''},tag+'_EXPLICIT_REMOVE_V');
    const correctedBefore=await state(),correctedHistory=await history.capture();
    await ctl('#igSaveSource');await impact();assert.equal(await read(`$('impact-confirm').disabled`),false,tag+'_CORRECTED_CONFIRM_ENABLED');
    await zero(tag+'_CORRECTED_PREVIEW_ZERO_STATE',correctedBefore,correctedHistory);
    await ctl('#impact-cancel');await idle();await zero(tag+'_CORRECTED_CANCEL_ZERO_STATE',correctedBefore,correctedHistory);
    await ctl('#igSaveSource');await impact();assert.equal(await read(`$('impact-confirm').disabled`),false,tag+'_RETRY_CONFIRM_ENABLED');
    await ctl('#impact-confirm');await idle();await wait(`apiRequest('objects').then(r=>r.ok&&r.gridSystems.length===1)`);
    const committed=await state(),source=committed.objects.gridSystems[0];
    assert.equal(source.uDefinition.stagger,400,tag+'_COMMITTED_U_400');assert.equal(Object.hasOwn(source.vDefinition,'stagger'),false,tag+'_COMMITTED_V_OMITTED');
    assert.equal(committed.drafts.drafts.length,0,tag+'_COMMIT_CONSUMES_OWNED_DRAFT');assert.equal(await history.single(correctedHistory),true,tag+'_ONE_CONFIRM_HISTORY');
    await ctl('#igClose');await wait(`!$('infiniteGridWorkspace')?.open`);await idle();
    assert.equal(await history.single(correctedHistory),true,tag+'_RETURN_NO_EXTRA_HISTORY');
    await ctl('#btnUndo');await idle();const undone=await state();
    for(const field of ['scene','objects','references','drafts'])assert.deepEqual(undone[field],correctedBefore[field],tag+'_UNDO_'+field.toUpperCase());
    await ctl('#btnRedo');await idle();const redone=await state();
    for(const field of ['scene','objects','references','drafts'])assert.deepEqual(redone[field],committed[field],tag+'_REDO_'+field.toUpperCase());
    await history.release(correctedHistory);assert.equal(exceptions(),0,tag+'_NO_PAGE_EXCEPTION');report(tag+'_CONFIRM_UNDO_REDO',{gridId:source.id,u:400,vStaggerOmitted:true});
  }
}
async function main(){
  const url=process.env.GEOMETRY_TEST_URL,endpoint=process.env.GEOMETRY_CDP_URL;
  assert.ok(url&&endpoint,'GEOMETRY_TEST_URL and GEOMETRY_CDP_URL are required');
  const version=await (await fetch(endpoint+'/json/version')).json();assert.ok(version.webSocketDebuggerUrl,'browser CDP endpoint');
  const ws=new WebSocket(version.webSocketDebuggerUrl),pending=new Map();let serial=0,sessionId=null,contextId=null,pageErrors=0;
  await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
  ws.addEventListener('message',event=>{const m=JSON.parse(event.data);if(m.method==='Runtime.exceptionThrown'&&m.sessionId===sessionId)pageErrors++;
    if(m.id){const item=pending.get(m.id);if(item){pending.delete(m.id);clearTimeout(item.timer);if(m.error)item.reject(Error(JSON.stringify(m.error)));else item.resolve(m.result);}}});
  const send=(method,params={},browser=false)=>new Promise((resolve,reject)=>{const id=++serial,timer=setTimeout(()=>{pending.delete(id);reject(Error('CDP timeout '+method));},15000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params,...(!browser&&sessionId?{sessionId}:{})}));});
  const read=async expression=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;};
  const wait=async expression=>{const end=Date.now()+15000;while(Date.now()<end){if(await read(expression)===true)return;await sleep(50);}throw Error('UI timeout '+expression);};
  const click=async(x,y)=>{await send('Input.dispatchMouseEvent',{type:'mouseMoved',x,y});for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1});};
  try{
    contextId=(await send('Target.createBrowserContext',{},true)).browserContextId;
    const targetId=(await send('Target.createTarget',{url:'about:blank',browserContextId:contextId},true)).targetId;
    sessionId=(await send('Target.attachToTarget',{targetId,flatten:true},true)).sessionId;
    await send('Runtime.enable');await send('Page.enable');await send('Page.navigate',{url});
    await wait(`typeof ReferenceWorkspace!=='undefined' && typeof connection!=='undefined' && connection.phase==='ready' && !!$('btnNewGridSystem')`);
    await scenarios({send,read,wait,click,exceptions:()=>pageErrors});console.log(JSON.stringify({browserExecuted:true,ok:true,widths:[1400,390],scope:'R18 single-axis recovery'}));
  }finally{if(contextId)await send('Target.disposeBrowserContext',{browserContextId:contextId},true).catch(()=>{});ws.close();}
}
module.exports={scenarios};
if(require.main===module)main().catch(error=>{console.error(error.stack);process.exitCode=1;});
