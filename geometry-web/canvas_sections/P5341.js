/* G2 / #534: source-face cutting scopes refresh after real UI delete/create.
 * Fixture setup uses a real R03 confirmation and native direct-member commands.
 * Once the first schedule is opened, mutations use ordinary CDP user input.
 * No session replacement API, rewritten response or synthetic schedule is used.
 */
'use strict';
const {openSourceInspector}=require('../../tests/diagnostics/source_face_inspector.cjs');
const {isDeepStrictEqual:same}=require('node:util');

module.exports=async helpers=>{
  const {send,eval_,sleep,click,dblclick,waitForUI,makeCheck,exceptionCount,expectNativeDialog}=helpers;
  console.log('=== P5341. G2 來源面刪除與新增後重新求裁切 ===');
  const check=makeCheck({prefix:'P5341 ',throwOnFail:true}),initialExceptions=exceptionCount();
  const read=async code=>{const value=await eval_(code);if(value?.__err)throw Error(value.__err);return value;};
  const wait=code=>waitForUI(code,15000);
  const frame=()=>read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  const visible=selector=>read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)}),r=e?.getBoundingClientRect();return !!r&&r.width>0&&r.height>0&&r.right>0&&r.bottom>0&&r.left<innerWidth&&r.top<innerHeight&&!e.hidden&&getComputedStyle(e).visibility==='visible';})()`);
  async function point(selector,block='nearest'){
    await wait('!!document.querySelector('+JSON.stringify(selector)+')');let result;
    for(let attempt=0;attempt<16;attempt++){
      result=await read(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:${JSON.stringify(block)},inline:'nearest'});const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;return {x,y,w:r.width,h:r.height,disabled:e.disabled===true,hit:r.width>0&&r.height>0&&x>=0&&y>=0&&x<innerWidth&&y<innerHeight&&e.contains(document.elementFromPoint(x,y))};})()`);
      if(result.hit&&!result.disabled)return result;await sleep(70);
    }
    throw Error('P5341 無法觸及控制項 '+selector+' '+JSON.stringify(result));
  }
  async function ctl(selector,block='nearest'){
    if(await read(`document.querySelector(${JSON.stringify(selector)})?.closest('#fileMenuPop')?.hidden===true`))await ctl('#fileMenuBtn');
    const p=await point(selector,block);await click(p.x,p.y);await sleep(80);await frame();
  }
  const key=async(name,code,vk,modifiers=0)=>{
    for(const type of ['keyDown','keyUp'])await send('Input.dispatchKeyEvent',{type,key:name,code,windowsVirtualKeyCode:vk,modifiers});
  };
  async function fill(selector,text){await ctl(selector);await key('a','KeyA',65,2);await send('Input.insertText',{text});await sleep(30);}
  async function choose(selector,value,opens=null){
    const index=await read(`[...document.querySelector(${JSON.stringify(selector)}).options].findIndex(o=>o.value===${JSON.stringify(String(value))})`);
    if(index<0)throw Error('P5341 缺少選項 '+selector+' '+value);
    await ctl(selector);await key('Home','Home',36);for(let i=0;i<index;i++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(80);await frame();
    if(opens){await wait(`document.querySelector(${JSON.stringify(opens)})?.open===true`);return;}
    if(!await read(`document.querySelector(${JSON.stringify(selector)}).value===${JSON.stringify(String(value))}`))throw Error('P5341 鍵盤未選中指定值 '+selector);
  }
  async function rightPanel(){
    await wait("!document.getElementById('objectWorkspace').hidden&&!document.getElementById('faceWorkspaceLayout').hidden");
    await openSourceInspector({read,wait,send,click,sleep,frame});
    await wait("document.querySelector('#faceInspectorTabs').getBoundingClientRect().width>0");
  }
  async function sourceFace(){
    if(await read('view3'))await ctl('#btnCanvasView');
    await wait('!view3&&!oc.focus');
    const selector='.object-row[data-kind="boundary"][data-id="1"]';
    if(!await visible(selector))await ctl('#toggleLeft');
    const p=await point(selector);await dblclick(p.x,p.y);await wait("oc.focus?.t==='face'&&oc.focus.id===1");await rightPanel();
  }
  async function schedule(){await rightPanel();await ctl('[data-fi-tab="components"]');await ctl('[data-component-tab="timber"]');await frame();}
  const scheduleIds=()=>read(`[...document.querySelectorAll('.timber-schedule-row')].map(r=>Number(r.dataset.timberId)).sort((a,b)=>a-b)`);
  const state=()=>read(`(async()=>({world:(await apiRequest('dump')).text,settings:ReferenceWorkspace.readFeatureAttachment('cutting-settings'),recipes:ReferenceWorkspace.readFeatureAttachment('framing-template-recipes'),revision:ReferenceWorkspace.getProjectState().revision,dirty:ReferenceWorkspace.context().dirty,undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length}))()`);
  const native=()=>read("apiRequest('references')");
  const ids=rows=>rows.map(t=>t.id).sort((a,b)=>a-b);
  const values=rows=>rows.map(t=>({id:t.id,role:t.role,geometry:t.geometry})).sort((a,b)=>a.id-b.id);
  const field=name=>'[data-ft-field='+JSON.stringify(name)+']',action=name=>'[data-ft-action='+JSON.stringify(name)+']';
  async function freshFixture(width){
    await send('Emulation.setDeviceMetricsOverride',{width,height:width===390?844:900,deviceScaleFactor:1,mobile:width===390});await frame();
    const warning=await read(`ReferenceWorkspace.context().dirty?'目前尚未保存的變更不會自動寫入檔案。':''`);
    await expectNativeDialog(()=>ctl('#btnNewProject'),{message:'建立一份空白新專案，切換為新的專案識別及「未命名專案」。'+warning+'本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？',accept:true});
    await wait('!ReferenceWorkspace.busy&&!oc.busy&&!oc.focus');
    await read(`(async()=>{
      resetSceneFocus();await setView3(false);closePanels();
      const r=await apiRequest('line surface 1 origin 0 0 2500 u +x v +y outline 320,320 2280,320 2280,1480 320,1480');
      if(!r.ok||r.preview)throw Error('P5341 來源面治具 '+JSON.stringify(r));
      const revision=(await apiRequest('engineering-read')).revision;
      const p=await(await fetch('/engineering/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema:'engineering-transaction/1',expectedRevision:revision,operations:[
        {op:'publish-material',value:{id:'g2-board',version:1,name:'G2 板材',kind:'panel',width:915,length:1830,thickness:'6'}},
        {op:'put-parameter',value:{id:90,name:'G2 承接',fields:[{id:1,name:'X',type:'dimension',input:'8'}]}}]})})).json();
      if(!p.ok||!p.preview.valid)throw Error('P5341 工程來源治具 '+JSON.stringify(p));
      const c=await apiRequest('engineering-confirm '+p.preview.token);if(!c.ok)throw Error('P5341 工程確認 '+JSON.stringify(c));
      if(await renderObjects()!==true)throw Error('P5341 治具重畫失敗');
    })()`);
    // R03 itself still enters through the shipped inspector and confirms a
    // real native preview. The direct member is fixture setup AFTER R03:
    // existing R03 intentionally rejects an already occupied source face.
    await sourceFace();await ctl('[data-fi-tab="prop"]');await ctl('[data-face-settings="1"]');await ctl('[data-panel-fill-open="1"]');
    await wait("!!document.querySelector('[data-face-product-mode]:not(:disabled)')");
    await choose('[data-face-product-mode]','framing-fixed');await wait(`!!document.querySelector('[data-ft-status="ready"]')`);
    await fill(field('name'),'G2 範圍刷新 '+width);await ctl(action('save'));
    await wait("ReferenceWorkspace.readFeatureAttachment('framing-template-recipes')?.recipes.length===1");
    await choose(field('on'),'1');await choose(field('panel'),'["g2-board",1]');await choose(field('threshold'),'90:1');await ctl(field('materials'));
    await ctl(action('preview'));await wait(`!!document.querySelector('[data-ft-status="confirmable"]')`);
    await ctl(action('confirm'));await wait(`!!document.querySelector('[data-ft-status="committed"]')`);
    const generated=await native();
    check('G2_F1_REAL_R03_FIXTURE '+width,generated.ok&&generated.timbers.length===15&&generated.timbers.every(t=>t.geometry.surface!==1),{ids:ids(generated.timbers)});
    await ctl(action('close'));await ctl('#workspaceBackButton');await wait('!oc.focus');
    await read(`(async()=>{
      for(const cmd of ['line timber 1000 27 33 role boundary','line place 1000 on 1 at-face e0 +u +n']){
        const r=await apiRequest(cmd);if(!r.ok||r.preview)throw Error('P5341 直接角材治具 '+JSON.stringify(r));
      }
      if(await renderObjects()!==true)throw Error('P5341 直接角材重畫失敗');
    })()`);
    return generated.timbers;
  }
  async function sourceScheduleControls(width, timbers) {
    const label = await read("document.querySelector('#timberScheduleCSV').textContent.trim()");
    check('V533_BOM_CSV_NAME '+width, label === '匯出角材料單（精確 mm CSV）', label);
    const rows = await read(`[...document.querySelectorAll('#faceTimberSchedule .timber-schedule-row')].map(row => ({
      id:Number(row.dataset.timberId), text:row.querySelector('.timber-schedule-pick strong')?.textContent,
    }))`);
    check('V533_DERIVED_SOURCE_ROWS '+width, rows.length===15 && same(rows.map(r=>r.id).sort((a,b)=>a-b),ids(timbers)) &&
      rows.every(row => {
        const host=timbers.find(t=>t.id===row.id)?.geometry.surface;
        return host!==1 && row.text===`角材 ${row.id} · 面 1 的鋪排（承載面 ${host}）`;
      }), rows);
    const action = await read(`(() => {
      const list=document.querySelector('#faceLayerList');
      const group=[...list.children].find(node=>node.classList.contains('fl-group') && node.textContent==='角材');
      const button=group?.nextElementSibling;
      return button?.matches('button.fl-empty') ? {
        text:button.textContent, selector:'#faceLayerList > :nth-child('+([...list.children].indexOf(button)+1)+')',
      } : null;
    })()`);
    check('V533_DERIVED_ACTION_NATIVE_COUNT '+width,
      action?.text===`面 1 的鋪排承載面上有 ${timbers.length} 支角材 · 前往角材`, action);
    await choose('#timberScheduleScope','surface');
    check('V533_DIRECT_SCOPE_EXCLUDES_DERIVED '+width, (await scheduleIds()).length===0);
    if (width===390) {
      const wheel=await read(`(() => {
        const node=document.querySelector('#workspaceToggleLeft'), strip=node.closest('.object-workspace-actions');
        const r=node.getBoundingClientRect(), b=strip.getBoundingClientRect();
        const left=Math.max(0,b.left), right=Math.min(innerWidth,b.right);
        return {x:left+12,y:b.top+b.height/2,deltaX:r.left<left ? Math.floor(r.left-left)-4 :
          r.right>right ? Math.ceil(r.right-right)+4 : 0};
      })()`);
      if(wheel.deltaX) {
        await send('Input.dispatchMouseEvent',{type:'mouseWheel',...wheel,deltaY:0});
        await frame();
      }
      await ctl('#workspaceToggleLeft');
    }
    await ctl(action.selector);
    const nav=await read("({scope:document.querySelector('#timberScheduleScope').value,ids:[...document.querySelectorAll('#faceTimberSchedule .timber-schedule-row')].map(r=>Number(r.dataset.timberId)).sort((a,b)=>a-b)})");
    check('V533_DERIVED_ACTION_OPENS_SOURCE_SCOPE '+width,nav.scope==='source' && same(nav.ids,ids(timbers)),nav);
    await choose('#timberScheduleScope','surface');
    check('V533_DIRECT_SCOPE_CAN_BE_RESELECTED '+width,(await scheduleIds()).length===0);
    await choose('#timberScheduleScope','source');
    const button=await read("document.querySelector('#timberScheduleCutting')?.textContent.trim()");
    check('V533_PURCHASE_BUTTON '+width,button==='裁切與採購…',button);
    await ctl('#timberScheduleCutting','center');
    const ready="!!document.querySelector('#cuttingDialog[open] #cuttingCalculate:enabled')";
    try { await wait(ready); } catch { /* The named assertion reports an inert button. */ }
    check('V533_PURCHASE_BUTTON_OPENS_DIALOG '+width,await read(ready));
    const purchase=await read("document.querySelector('#cuttingExport').textContent.trim()");
    check('V533_PURCHASE_CSV_NAME '+width,purchase==='匯出採購裁切表（精確 mm CSV）',purchase);
  }
  // 列車三 (b)：方案表「承載面」欄對衍生宿主寫「面 1 的鋪排（承載面 M）」（D4 :124、D42 :867、D41 :851）；
  // 直屬承載面 1 仍寫 1。CSV 的 surface_id 不變（R50 :2706），由 G2_F1 的 CSV 檢查守。
  async function calculateExact(width,phase,expected,before){
    const previous=await read("document.getElementById('cuttingStatus').textContent");await ctl('#cuttingCalculate');
    // Accept ANY changed terminal message for observation, then require
    // COMPLETE at a named assertion, rather than timing out waiting only for COMPLETE.
    await wait(`document.getElementById('cuttingStatus').textContent!==${JSON.stringify(previous)}`);
    const result=await read(`({status:document.getElementById('cuttingStatus').textContent,scopes:document.getElementById('cuttingScopes').innerText,rows:[...document.querySelectorAll('[data-cutting-timber]')].map(r=>[...r.cells].map(c=>c.textContent))})`);
    check('G2_F1_'+phase+'_COMPLETE '+width,result.status.startsWith('COMPLETE'),result);
    if (width===390 && phase==='REOPEN_AFTER_DELETE') {
      // Observe the first purchase heading before another test action can scroll it.
      const heading=await read(`(() => {
        const el=document.querySelector('#cuttingPlan h3'), r=el?.getBoundingClientRect();
        if(!r) return null;
        const x=r.left+r.width/2,y=r.top+r.height/2;
        return {text:el.textContent,x,y,inView:r.top>=0 && r.bottom<=innerHeight && el.contains(document.elementFromPoint(x,y))};
      })()`);
      check('V533_PURCHASE_RESULT_IN_VIEW_390',heading?.inView && /新料需購入 [1-9][0-9]* 支/.test(heading.text),heading);
    }
    check('G2_F1_'+phase+'_EXACT_NATIVE_IDS_HOSTS_LENGTHS '+width,
      same(result.rows.map(row=>Number(row.at(0))).sort((a,b)=>a-b),ids(expected))&&
      result.rows.every(row=>{const t=expected.find(item=>item.id===Number(row.at(0)));return t&&row.at(1)===(t.geometry.surface===1?'1':`面 1 的鋪排（承載面 ${t.geometry.surface}）`)&&Number(row.at(2))===t.geometry.length&&Number(row.at(3))===t.geometry.length;}),result);
    check('G2_F1_'+phase+'_ZERO_WRITE '+width,same(await state(),before));
    await ctl('#cuttingDialog [aria-label="關閉裁切與採購"]');
  }
  // 決策包第 6 題第 4 項：重開裁切沿用 main 的範圍累加。舊範圍仍列在「本次需求範圍」，
  // 過期 id 依 I59(b)（公理層.md:1870）回 SCOPE_STALE；使用者按「移除此範圍」明示重選。
  async function staleThenReselect(width,removed){
    const previous=await read("document.getElementById('cuttingStatus').textContent");await ctl('#cuttingCalculate');
    await wait(`document.getElementById('cuttingStatus').textContent!==${JSON.stringify(previous)}`);
    const listed=`[...document.querySelectorAll('#cuttingScopes li')].map(li=>li.firstChild.textContent)`;
    const names=new RegExp('(?:構件 |、)'+removed+'(?:、|$)');
    const stale=await read(`({status:document.getElementById('cuttingStatus').textContent,plan:document.getElementById('cuttingPlan').innerText,scopes:${listed}})`);
    check('G2_F1_REOPEN_AFTER_DELETE_SCOPE_STALE '+width,stale.status.startsWith('INVALID')&&/需求範圍已失效/.test(stale.plan)&&
      stale.scopes.some(text=>names.test(text)),stale);
    for(let guard=0;guard<4;guard++){
      const index=(await read(listed)).findIndex(text=>names.test(text));if(index<0)break;
      await ctl(`#cuttingScopes li:nth-child(${index+1}) button`);
    }
    const left=await read(listed);
    check('G2_F1_STALE_SCOPE_REMOVED_BY_USER '+width,left.length>0&&!left.some(text=>names.test(text)),left);
  }
  try{
    for(const width of [1400,390]){
      const derived=await freshFixture(width);await sourceFace();await schedule();
      const original=(await native()).timbers;
      check('G2_F1_SOURCE_SCHEDULE_EXACT '+width,same(await scheduleIds(),ids(original))&&original.length===16&&
        original.find(t=>t.id===1000)?.geometry.surface===1&&same(values(original.filter(t=>t.id!==1000)),values(derived))&&
        await read("document.getElementById('timberScheduleScope').value==='source'"));
      const opening=await state();await choose('#timberScheduleOrder','cutting','#cuttingDialog');
      check('G2_F1_OPEN_ZERO_WRITE '+width,same(await state(),opening));
      await ctl('#cuttingAddStock');
      for(const [label,text]of [['名稱','G2 角材'],['截面 A mm','27'],['截面 B mm','33'],['新料長度 mm','6000'],['原廠端修整 mm','0']])await fill('#cuttingStocks fieldset:first-child input[aria-label='+JSON.stringify(label)+']',text);
      await choose('#cuttingStocks fieldset:first-child select[aria-label="材料鍵"]','unset');
      for(const [name,text]of [['kerf','3'],['allowance','0'],['minRemnant','300']])await fill('#cuttingGlobals [data-setting='+JSON.stringify(name)+']',text);
      await ctl('#cuttingSave');await wait("document.getElementById('cuttingStatus').textContent==='裁切設定已保存。'");
      await calculateExact(width,'INITIAL',original,await state());

      // Real source-schedule delete button, including the native I8a preview.
      const deletionBefore=await state();await ctl('.timber-schedule-row[data-timber-id="1000"] .face-layer-del');
      await wait("!!document.querySelector('dialog.reference-impact[open]')");
      check('G2_F1_DELETE_PREVIEW_ZERO_WORLD '+width,(await state()).world===deletionBefore.world&&same(ids((await native()).timbers),ids(original)));
      await ctl('#impact-confirm');await wait("!oc.busy&&!ReferenceWorkspace.busy&&!document.querySelector('dialog.reference-impact[open]')");await schedule();
      const deleted=(await native()).timbers;
      check('G2_F1_UI_DELETE_REMOVES_ONLY_DIRECT_MEMBER '+width,same(values(deleted),values(derived))&&same(await scheduleIds(),ids(derived)));
      const deleteReadOnly=await state();await sourceScheduleControls(width,deleted);
      await staleThenReselect(width,1000);
      await calculateExact(width,'REOPEN_AFTER_DELETE',deleted,deleteReadOnly);

      // The normal source-face placement form creates a fresh direct member.
      // The new identity is observed before the click; no test mutator adds it.
      await schedule();await choose('#tbAnchor','at-face e0');await fill('#tbA','27');await fill('#tbB','33');
      await choose('#tbDir','+u');await choose('#tbSide','+n');await choose('#tbRole','boundary');
      const next=await read("apiRequest('newid')");
      check('G2_F1_CREATE_ID_IS_FRESH '+width,next.ok&&Number.isSafeInteger(next.timber)&&next.timber!==1000&&!deleted.some(t=>t.id===next.timber));
      await ctl('#tbPlace');await wait(`!oc.busy&&!ReferenceWorkspace.busy&&!!document.querySelector('.timber-schedule-row[data-timber-id="${next.timber}"]')`);await schedule();
      const created=(await native()).timbers,member=created.find(t=>t.id===next.timber);
      check('G2_F1_UI_CREATE_ADDS_EXACT_DIRECT_MEMBER '+width,created.length===16&&member?.geometry.surface===1&&member.geometry.A===27&&member.geometry.B===33&&member.geometry.length===1960&&
        same(values(created.filter(t=>t.id!==next.timber)),values(derived))&&same(await scheduleIds(),ids(created)));
      const createReadOnly=await state();await choose('#timberScheduleOrder','cutting','#cuttingDialog');
      await calculateExact(width,'REOPEN_AFTER_CREATE',created,createReadOnly);
      await ctl('#workspaceBackButton');await wait('!oc.focus');
    }
    check('G2_F1_NO_BROWSER_EXCEPTIONS',exceptionCount()===initialExceptions);
    console.log('P5341_RESULT '+JSON.stringify({status:'passed',widths:[1400,390],actions:['source schedule','cutting COMPLETE','UI delete with I8a confirm','reopen COMPLETE','UI create','reopen COMPLETE'],unrun:['independent service/browser cold open','physical touch','other-source/manual scope preservation']}));
  }finally{
    await send('Emulation.setDeviceMetricsOverride',{width:1400,height:900,deviceScaleFactor:1,mobile:false});
  }
};
