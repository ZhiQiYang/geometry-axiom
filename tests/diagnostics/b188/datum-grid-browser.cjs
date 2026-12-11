'use strict';
// Author diagnostic, not an adopted canvas-cost receipt. Requires an isolated
// serve.py/bridge and a disposable Chrome started with remote debugging.
// GEOMETRY_TEST_URL=http://127.0.0.1:8799/ GEOMETRY_CDP_URL=http://127.0.0.1:9222 node tests/diagnostics/b188/datum-grid-browser.cjs
const assert=require('node:assert/strict'),cdp=require('../../../geometry-web/cdp_helpers.js');
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function scenarios({send,read,wait,click,exceptions}){
  let ctl;
  ctl=cdp.makeCtl({eval_:read,sleep,click},{scroll:'center',attempts:8,pollMs:80,settleMs:100,hitElement:true,
    before:async selector=>{if(selector==='#btnQuickGrid')await cdp.openCreateObjectMenu(read,ctl)(selector);}});
  const key=cdp.makeKey({send,sleep},{afterMs:80}),fill=cdp.makeFill({ctl,key,send,sleep},{afterMs:80});
  const choose=async(selector,value)=>{
    const index=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});return [...e.options].findIndex(o=>o.value===${JSON.stringify(String(value))}&&!o.disabled);})()`);
    assert.ok(index>=0,'B188_BROWSER_SELECT_OPTION '+selector);await ctl(selector);await key('Escape','Escape',27);await key('Home','Home',36);
    for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Tab','Tab',9);
    assert.equal(await read(`document.querySelector(${JSON.stringify(selector)}).value`),String(value),'B188_BROWSER_SELECT_VALUE');
  };
  const idle=()=>wait(`!oc.busy && !document.querySelector('#datum-manager')?.dataset.busy && !document.querySelector('#infiniteGridWorkspace')?.classList.contains('ig-busy')`);
  const dump=()=>read(`apiRequest('dump').then(r=>{if(!r.ok)throw Error(r.error);return r.text;})`);
  const history=cdp.makeHistoryOracle(read,'b188-datum-grid');
  const check=(name,ok)=>{assert.equal(ok,true,name);console.log(JSON.stringify({check:name,ok:true}));};
  for(const width of [1400,390]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});
    await read(`(async()=>{resetSceneFocus();await setView3(false);closePanels();const r=await api('reset');if(!r.ok)throw Error(JSON.stringify(r));for(const line of ${JSON.stringify(['surface 1 origin 0 0 0 u +x v +z outline 0,0 4000,0 4000,3000 0,3000','surface 2 origin 0 0 0 u +y v +z outline 0,0 3000,0 3000,3000 0,3000'])}){const r=await api('line '+line);if(!r.ok)throw Error(JSON.stringify(r));}await renderObjects();})()`);
    await idle();await ctl('#fileMenuBtn');await ctl('#btnDatums');await wait(`!!document.querySelector('#datum-manager[open]') && !!document.querySelector('#datum-surface option')`);
    await fill('#datum-spec-name','B188Height');await fill('#datum-spec-value',1000);await ctl('#datum-spec-form button');await idle();
    await fill('#datum-id',0);await choose('#datum-axis','Z');await fill('#datum-expression','spec:B188Height');await ctl('#datum-form button');await idle();
    await choose('#datum-select',0);await choose('#datum-surface',1);await ctl('#datum-attach-form button');await idle();
    // _ZERO_WRITE and _ONE_GUIDE are withdrawn: 公理層 D6/D6c/I7a do not forbid a
    // repeated reference on one face, so the repeat reaches the core and is only hinted.
    const before=await dump(),stamp=await history.capture();
    await ctl('#datum-attach-form button');await idle();
    check(`B188_D12_BROWSER_${width}_REPEAT_WRITES`,await dump()!==before&&await history.single(stamp));await history.release(stamp);
    check(`B188_D12_BROWSER_${width}_TWO_GUIDES`,await read(`apiRequest('references').then(r=>r.ok&&r.guides.filter(g=>g.source==='datum'&&g.datum===0&&g.surface===1).length===2)`));
    check(`B188_D12_BROWSER_${width}_FEEDBACK`,await read(`/原已引用基準 0（參考線 \\d+），已另加參考線 \\d+/.test($('datum-feedback').textContent)`));
    await choose('#datum-surface',2);await ctl('#datum-attach-form button');await idle();
    check(`B188_D12_BROWSER_${width}_OTHER_FACE`,await read(`apiRequest('references').then(r=>r.ok&&r.guides.filter(g=>g.source==='datum'&&g.datum===0&&g.surface===2).length===1)`)&&!(await read(`/原已引用/.test($('datum-feedback').textContent)`)));await ctl('#datum-close');
    // _OPEN_i_ZERO_DRAFT and _ZERO_WRITE are withdrawn (決策包第 6 題第 5 項): D56（公理層.md:1089）
    // allows an empty raw draft and R54（:2737）has no first-input rule for a new target, so main
    // 16f64b652 keeps the new form as a raw draft. The untouched default still publishes (#559 regression).
    const gridBefore=await dump(),draftCount=await read(`ReferenceWorkspace.readGridDrafts().drafts.length`);
    await ctl(width===390?'#btnQuickGrid':'#btnNewGridSystem');
    await wait(`!!$('infiniteGridWorkspace')?.open && !$('infiniteGridWorkspace').classList.contains('ig-busy') && !$('igClose').disabled`);
    check(`B188_D14_BROWSER_${width}_OPEN_WRITES_RAW_DRAFT`,await read(`ReferenceWorkspace.readGridDrafts().drafts.length===${draftCount}+1&&ReferenceWorkspace.readGridDrafts().drafts.some(d=>d.rawForm.igName===$('igName').value)`)&&await dump()===gridBefore);
    const systems=await read(`apiRequest('objects').then(r=>r.gridSystems.length)`);
    await ctl('#igSaveSource');await wait(`!!document.querySelector('.reference-impact[open]')`);
    check(`B188_D14_BROWSER_${width}_UNTOUCHED_PREVIEW_ZERO_WORLD`,await dump()===gridBefore);
    await ctl('#impact-confirm');await wait(`!document.querySelector('.reference-impact[open]')`);await idle();
    check(`B188_D14_BROWSER_${width}_UNTOUCHED_PUBLISH`,await read(`apiRequest('objects').then(r=>r.gridSystems.length===${systems}+1)`));
    await ctl('#igClose');await wait(`!$('infiniteGridWorkspace')?.open`);
    await ctl(width===390?'#btnQuickGrid':'#btnNewGridSystem');await wait(`!!$('infiniteGridWorkspace')?.open && !$('infiniteGridWorkspace').classList.contains('ig-busy')`);
    await fill('#igName','B188 incomplete');await ctl('#igClose');await idle();
    check(`B188_D14_BROWSER_${width}_INPUT_RETAINED`,await read(`ReferenceWorkspace.readGridDrafts().drafts.some(d=>d.rawForm.igName==='B188 incomplete')`));
    // Use the existing chooser and explicit discard confirmation, preserving the
    // following width's clean start without deleting a real user's project.
    await ctl(width===390?'#btnQuickGrid':'#btnNewGridSystem');await wait(`!!$('gridDraftChooser')?.open`);
    const draftId=await read(`ReferenceWorkspace.readGridDrafts().drafts.find(d=>d.rawForm.igName==='B188 incomplete').draftId`);
    await ctl(`#gridDraftChooser [data-draft-id="${draftId}"]`);await wait(`!!$('infiniteGridWorkspace')?.open && !$('infiniteGridWorkspace').classList.contains('ig-busy')`);
    await ctl('#igDiscardDraft');await ctl('#igDiscardConfirm');await wait(`!$('infiniteGridWorkspace')?.open`);
    check(`B188_BROWSER_${width}_NO_EXCEPTION`,exceptions()===0);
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
    await scenarios({send,read,wait,click,exceptions:()=>pageErrors});console.log(JSON.stringify({browserExecuted:true,ok:true,widths:[1400,390]}));
  }finally{if(contextId)await send('Target.disposeBrowserContext',{browserContextId:contextId},true).catch(()=>{});ws.close();}
}
module.exports={scenarios};
if(require.main===module)main().catch(error=>{console.error(error.stack);process.exitCode=1;});
