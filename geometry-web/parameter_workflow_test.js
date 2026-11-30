/* Real browser controls, native candidate read-back, and portable project bytes. */
const cdp=require('./cdp_helpers.js');
module.exports=async({send,eval_,sleep,click,waitForUI,exceptionCount})=>{
  const fs=require('fs'),path=require('path'),os=require('os'),errors=exceptionCount();
  // Each canvas shard starts on a clean runner; P76 owns its screenshot output.
  fs.mkdirSync(path.join(os.tmpdir(),'geometry-tests'),{recursive:true});
  const check=cdp.makeCheck({prefix:'P76 ',throwOnFail:true,detail:'none',failMessage:name=>'P76 '+name});
  const read=eval_,wait=cdp.makeWait(waitForUI,15000);
  const editorTop=async()=>{await read(`(()=>{let n=$('parameterEditor');while(n){n.scrollTop=0;n=n.parentElement;}})()`);};
  const key=cdp.makeKey({send,sleep});
  const ctl=cdp.makeCtl({eval_,sleep,click},{scroll:'center',attempts:1,pollMs:130,settleMs:120,missing:'missing ',
    unreachable:(selector,p)=>'P76 unreachable '+selector+' '+JSON.stringify(p),
    before:cdp.openCreateObjectMenu(read,selector=>ctl(selector))});
  const fill=cdp.makeFill({ctl,key,send,sleep});
  // Creating fetches capabilities and a new ID before replacing the old editor.
  // Its existing name input alone does not prove the new form is ready.
  const createCard=async()=>{await ctl('#btnNewParameter');await wait(`!!$('paramQuick') && $('paramName')?.value==='參數'`);};
  const choose=async(selector,v)=>{const i=await read(`Array.from(document.querySelector(${JSON.stringify(selector)}).options).findIndex(o=>o.value===${JSON.stringify(String(v))})`);if(i<0)throw Error('P76 option missing '+v);await ctl(selector);await key('Home','Home',36);for(let n=0;n<i;n++)await key('ArrowDown','ArrowDown',40);await key('Enter','Enter',13);await sleep(160);};
  const confirm=async()=>{await ctl('#paramPreview');await wait(`!ParameterUI.previewing&&!!document.querySelector('#paramConfirm')&&!document.querySelector('#paramConfirm').disabled`);await ctl('#paramConfirm');await wait(`!ParameterUI.pending`);};
  console.log('=== P76 畫布參數卡 ===');
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:1000,deviceScaleFactor:1,mobile:false});
  await read(`(async()=>{ParameterUI.discard();InfiniteGridWorkspace.close(true);resetSceneFocus();await api('reset');await setView3(false);await renderObjects();})()`);
  // Full-suite users may already have dismissed this lesson before a reload.
  // Preserve that preference and first-visit auto-open, then use the real Open
  // button to establish the same visible lesson for the content checks below.
  const lessonSeen=await read(`(()=>{const token=ParamGridLesson.token();try{return localStorage.getItem(ParamGridLesson.storageKey)===token||(localStorage.getItem('geometry-param-grid-lesson-v1')==='1'&&token==='["param-grid","參數","寬","長","915","1830","1220","引用來源","select","u→","v↓","間距","4/3"]');}catch(_){return false;}})()`);
  await createCard();
  const lessonEntry=await read(`(()=>{const n=$('paramGridLesson');return {parent:n?.parentElement?.id,open:n?.classList.contains('is-open'),collapsed:n?.classList.contains('is-collapsed'),stageHidden:$('paramGridLessonStage')?.hidden,openHidden:$('paramGridLessonOpen')?.hidden,openDisabled:$('paramGridLessonOpen')?.disabled};})()`);
  check('首次圖解自動展開，已看過的使用者保持收合',lessonEntry.parent==='canvasViewport'&&lessonEntry.open===!lessonSeen&&lessonEntry.collapsed===lessonSeen&&lessonEntry.stageHidden===lessonSeen&&lessonEntry.openHidden===!lessonSeen&&lessonEntry.openDisabled===false,{seen:lessonSeen,...lessonEntry});
  if(lessonSeen)await ctl('#paramGridLessonOpen');
  const lessonShown=await read(`(()=>{const n=$('paramGridLesson'),name=$('paramName'),facts=ParamGridLesson.facts(),nr=name.getBoundingClientRect(),hit=document.elementFromPoint(nr.left+nr.width/2,nr.top+nr.height/2);const buttons=[...n.querySelectorAll('button')].filter(b=>!b.hidden&&b.getClientRects().length);const lessons=FeatureLessons.check();return {parent:n?.parentElement?.id||'',open:!!n?.classList.contains('is-open'),canvas:!!n?.classList.contains('is-canvas'),text:n?.textContent||'',width:facts.width,length:facts.length,source:facts.sourceLabel,next:facts.nextWidth,nameHit:hit===name||!!name.contains(hit),small:buttons.filter(b=>b.getBoundingClientRect().height<44).map(b=>b.id),wide:document.documentElement.scrollWidth>innerWidth,lessons};})()`);
  check('第一次建立參數時畫布有圖解，名稱仍點得到',lessonShown.parent==='canvasViewport'&&lessonShown.open&&lessonShown.canvas&&lessonShown.lessons.some(item=>item.id==='param-grid'&&item.ok)&&lessonShown.lessons.every(item=>item.ok)&&lessonShown.text.includes(lessonShown.width)&&lessonShown.text.includes(lessonShown.length)&&lessonShown.text.includes(lessonShown.source)&&lessonShown.nameHit&&lessonShown.small.length===0&&!lessonShown.wide,lessonShown);
  await ctl('#paramGridLessonFrame2');
  const lessonNext=await read(`(()=>{const n=$('paramGridLesson'),g=n.querySelector('.pgl-f2'),facts=ParamGridLesson.facts();return {frame:n.dataset.frame,shown:getComputedStyle(g).display!=='none',text:g.textContent,still:n.textContent.includes(facts.length),next:facts.nextWidth,ok:FeatureLessons.check().some(item=>item.id==='param-grid'&&item.ok)};})()`);
  check('圖解第二張改的是下一個寬，直向長度留著',lessonNext.frame==='2'&&lessonNext.shown&&lessonNext.text.includes(lessonNext.next)&&lessonNext.still&&lessonNext.ok,lessonNext);
  await ctl('#paramGridLessonClose');
  check('知道了之後只留圖解按鈕',await read(`localStorage.getItem(ParamGridLesson.storageKey)===ParamGridLesson.token()&&$('paramGridLesson').classList.contains('is-collapsed')&&!$('paramGridLessonOpen').hidden&&$('paramGridLessonStage').hidden`));
  await fill('#paramName','板材尺寸');await fill('#paramQuick','(915,1830)');await ctl('#paramParse');
  check('尺寸組先顯示欄位及單位',await read(`document.querySelectorAll('[data-param-field]').length===2&&[...document.querySelectorAll('[data-type]')].every(e=>e.value==='dimension')`));
  check('未提交草稿阻擋保存',await read(`ReferenceWorkspace.exportBytes().then(()=>false,e=>/參數草稿/.test(e.message))`));
  await confirm();
  const panel=await read(`oc.parameters.find(p=>p.name==='板材尺寸').card`),width=panel.fields.find(f=>f.name==='寬').id,length=panel.fields.find(f=>f.name==='長').id;
  check('建立真正參數卡',panel.fields.map(f=>f.value.num).join(',')==='915,1830',panel);
  await createCard();await fill('#paramName','排格設定');
  await fill('[data-name]','u 格距');await fill('[data-input]',`=@${panel.id}:${width}+2 mm`);await confirm();
  const settings=await read(`oc.parameters.find(p=>p.name==='排格設定').card`);
  check('跨卡算式由核心試算',settings.fields[0].value.num==='917');
  await ctl('#btnQuickGrid');await wait(`document.querySelector('#infiniteGridWorkspace')?.open`);
  const lessonGrid=await read(`(()=>{const n=$('paramGridLesson'),plot=$('igGridView').querySelector('[data-ig-plot]').getBoundingClientRect(),box=n.getBoundingClientRect();const overlap=!(box.right<plot.left||box.left>plot.right||box.bottom<plot.top||box.top>plot.bottom);return {slot:n.parentElement?.id==='paramGridLessonSlot',grid:n.classList.contains('is-grid'),collapsed:n.classList.contains('is-collapsed'),overlap,wide:document.documentElement.scrollWidth>innerWidth};})()`);
  check('圖解收在網格來源表單，不蓋住格線',lessonGrid.slot&&lessonGrid.grid&&lessonGrid.collapsed&&!lessonGrid.overlap&&!lessonGrid.wide,lessonGrid);
  await ctl('#paramGridLessonOpen');
  check('網格裡重開仍是同一張圖',await read(`(()=>{const facts=ParamGridLesson.facts(),n=$('paramGridLesson');return n.classList.contains('is-open')&&$('paramGridLessonSlot').contains(n)&&FeatureLessons.check().some(item=>item.id==='param-grid'&&item.ok)&&n.textContent.includes(facts.width)&&n.textContent.includes(facts.length)&&n.textContent.includes(facts.sourceLabel);})()`));
  await ctl('#paramGridLessonClose');
  await choose('#igUStepSource',settings.id+':'+settings.fields[0].id);await choose('#igVStepSource',panel.id+':'+length);
  check('網格來源顯示有效值',await read(`$('igUStep').readOnly&&$('igUStep').value==='917'&&$('igVStep').value==='1830'`));
  await ctl('#igSaveSource');await wait(`!!document.querySelector('#impact-confirm')`);await ctl('#impact-confirm');await wait(`document.querySelector('#igNewBinding')!=null`);
  await ctl('#igClose');
  const g=await read(`oc.gridSystems[0]`);check('網格保存固定欄位身分',g.uDefinition.parameterRefs.step.parameterId===settings.id,g);
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`document.querySelector('#paramName')?.value==='板材尺寸'`);
  await fill(`[data-param-field="${width}"] [data-input]`,'920');await ctl('#paramPreview');await wait(`!$('paramConfirm').disabled`);
  check('預覽列出間接受影響網格',await read(`$('paramResult').textContent.includes('網格來源 ${g.id}')&&$('paramResult').textContent.includes('922')`));
  check('尚未确认原世界不變',await read(`apiRequest('objects').then(r=>r.gridSystems[0].uDefinition.step===917)`));
  await ctl('#paramConfirm');await wait(`!ParameterUI.pending`);
  check('確認整筆連動',await read(`apiRequest('objects').then(r=>r.gridSystems[0].uDefinition.step===922)`));
  await read(`api('line undo')`);await read(`renderObjects()`);
  check('一次復原含所有引用',await read(`oc.gridSystems[0].uDefinition.step===917`));
  await read(`api('line redo')`);await read(`renderObjects()`);
  await read(`ParameterUI.discard();void 0`);
  const portable=await read(`(async()=>{const b=await ReferenceWorkspace.exportBytes();window.__parameterSaved=b;const p=await GeometryProject.unpack(b,fflate);return {format:p.manifest.format,scene:p.scene,caps:p.manifest.requiredCapabilities};})()`);
  check('專案第 6 版保留參數關係',portable.format==='geometry-canvas/6'&&portable.scene.includes('param:')&&portable.caps.includes('parameters/1'),portable);
  await read(`ReferenceWorkspace.importBytes(window.__parameterSaved,'參數驗收.gcanvas')`);await read(`renderObjects()`);
  check('保存重開仍連動',await read(`oc.parameters.length===2&&oc.gridSystems[0].uDefinition.step===922`));
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await createCard();await fill('#paramName','角材截面');await fill('#paramQuick','W27H33');await ctl('#paramParse');await confirm();
  check('390px 建立 W/H 尺寸卡',await read(`oc.parameters.some(p=>p.name==='角材截面'&&p.card.fields.map(f=>f.value.num).join(',')==='27,33')`));
  check('手機欄位與確認觸控目標',await read(`['paramName','paramPreview','paramConfirm'].every(id=>$(id).getBoundingClientRect().height>=44)`));
  check('手機無水平溢出',await read(`document.documentElement.scrollWidth<=innerWidth`));
  if(await read(`!!document.querySelector('#ocSelectionSummary.guidance-open [data-guidance-dismiss]:not([hidden])')`))await ctl('#ocSelectionSummary [data-guidance-dismiss]');
  await editorTop();await sleep(4500);
  const out=path.join(os.tmpdir(),'geometry-tests','parameter-mobile.png');fs.writeFileSync(out,Buffer.from((await send('Page.captureScreenshot',{format:'png'})).result.data,'base64'));
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:1000,deviceScaleFactor:1,mobile:false});
  await read(`closePanels();ParameterUI.discard();drawObjects();void 0`);
  await read(`ParameterUI.jump('parameter',${settings.id})`);await wait(`$('paramName')?.value==='排格設定'`);
  await read(`window.__originalParameterPreview=EngineeringAdapter.preview;EngineeringAdapter.preview=async request=>{const result=await window.__originalParameterPreview(request);if(window.__holdParameterPreview){window.__holdParameterPreview=false;return new Promise(resolve=>{window.__releaseParameterPreview=()=>resolve(result);});}return result;};window.__holdParameterPreview=true;void 0`);
  await fill('[data-input]',`=@${panel.id}:${width}+3 mm`);await ctl('#paramPreview');await wait(`!!window.__releaseParameterPreview`);
  await fill('[data-input]',`=@${panel.id}:${width}+4 mm`);await ctl('#paramPreview');await wait(`$('paramResult').textContent.includes('924')&&!$('paramConfirm').disabled`);
  await read(`window.__releaseParameterPreview();EngineeringAdapter.preview=window.__originalParameterPreview;void 0`);await sleep(150);
  check('過期試算不覆蓋新草稿',await read(`$('paramResult').textContent.includes('924')&&!$('paramResult').textContent.includes('923')&&$('paramConfirm').disabled===false`));
  await read(`EngineeringAdapter.preview=async request=>{const result=await window.__originalParameterPreview(request);return new Promise(resolve=>{window.__releaseDefinitionPreview=()=>resolve(result);});};void 0`);
  await ctl('#paramPreview');await wait(`!!window.__releaseDefinitionPreview`);
  await read(`api('line spec PreviewRevisionMarker 3')`);
  await read(`window.__releaseDefinitionPreview();EngineeringAdapter.preview=window.__originalParameterPreview;void 0`);await sleep(150);
  check('物件定義變更使待回覆候選失效',await read(`$('paramConfirm').disabled&&$('paramStatus').textContent.includes('重新試算')`));
  await ctl('#paramDiscard');
  const downloadDirectory=fs.mkdtempSync(path.join(os.tmpdir(),'parameter-export-'));
  await send('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:downloadDirectory});
  await ctl('#paramUsage > summary');await ctl('#paramExport');
  let packagePath;
  for(let i=0;i<100&&!packagePath;i++){const name=fs.readdirSync(downloadDirectory).find(n=>n.endsWith('.json'));if(name)packagePath=path.join(downloadDirectory,name);else await sleep(100);}
  if(!packagePath)throw Error('Parameter package download missing');
  const downloaded=JSON.parse(fs.readFileSync(packagePath,'utf8'));
  check('匯出所選卡及完整引用卡，沒有幾何與有效值快取',downloaded.schema==='geometry-parameters/1'&&downloaded.cards.length===2&&downloaded.cards.every(c=>c.fields.every(f=>!Object.hasOwn(f,'value')))&&Object.keys(downloaded).length===2,downloaded);
  await ctl('#paramExchange > summary');
  const doc=await send('DOM.getDocument'),node=await send('DOM.querySelector',{nodeId:doc.result.root.nodeId,selector:'#paramFile'});
  await send('DOM.setFileInputFiles',{nodeId:node.result.nodeId,files:[packagePath]});await wait(`!$('paramConfirm').disabled`);
  check('匯入先預覽新增卡片',await read(`oc.parameters.length===3&&$('paramResult').textContent.includes('排格設定')`));
  await ctl('#paramConfirm');await wait('!ParameterUI.pending');
  check('同名參數包匯入為獨立副本',await read(`oc.parameters.length===5&&oc.parameters.filter(p=>p.name==='板材尺寸').length===2&&oc.parameters.filter(p=>p.name==='排格設定').length===2`));
  await read(`ParameterUI.jump('parameter',${panel.id})`);
  await read(`(()=>{
    window.__manualPreviewOriginal=EngineeringAdapter.preview;
    window.__manualPreviewCalls=0;
    window.__manualPreviewReleases=[];
    window.__manualPreviewSetTimeout=window.setTimeout;
    window.__manualPreviewClearTimeout=window.clearTimeout;
    window.__manualPreviewTimer={scheduled:0,cleared:0,ids:new Set(),next:0};
    window.setTimeout=function(callback,delay,...args){
      if(delay===450&&String(callback).split(' ').join('').includes('preview(s,true)')){
        const id={p76AutoPreview:++window.__manualPreviewTimer.next};
        window.__manualPreviewTimer.ids.add(id);window.__manualPreviewTimer.scheduled++;return id;
      }
      return window.__manualPreviewSetTimeout.call(this,callback,delay,...args);
    };
    window.clearTimeout=function(id){
      if(window.__manualPreviewTimer.ids.delete(id)){window.__manualPreviewTimer.cleared++;return;}
      return window.__manualPreviewClearTimeout.call(this,id);
    };
    EngineeringAdapter.preview=request=>{
      window.__manualPreviewCalls++;
      return new Promise((resolve,reject)=>window.__manualPreviewReleases.push(async()=>{
        try{resolve(await window.__manualPreviewOriginal(request));}catch(error){reject(error);}
      }));
    };
  })()`);
  await fill(`[data-param-field="${width}"] [data-input]`,'930');await ctl('#paramPreview');
  await wait(`window.__manualPreviewReleases.length===1&&window.__manualPreviewCalls===1&&window.__manualPreviewTimer.scheduled>0&&window.__manualPreviewTimer.cleared===window.__manualPreviewTimer.scheduled&&window.__manualPreviewTimer.ids.size===0`);
  check('手動試算取消待執行的自動試算，回覆前不能確認',await read(`window.__manualPreviewCalls===1&&$('paramConfirm').disabled`));
  await read(`(()=>{window.setTimeout=window.__manualPreviewSetTimeout;window.clearTimeout=window.__manualPreviewClearTimeout;EngineeringAdapter.preview=window.__manualPreviewOriginal;const releases=window.__manualPreviewReleases.splice(0);for(const release of releases)release();})()`);
  await wait(`!$('paramConfirm').disabled`);await ctl('#paramConfirm');await wait(`!ParameterUI.pending`);
  check('修改原卡不影響匯入副本',await read(`oc.parameters.filter(p=>p.name==='排格設定').map(p=>p.card.fields[0].value.num).sort().join(',')==='922,932'`));
  await read(`ParameterUI.jump('parameter',${panel.id});void 0`);await wait(`$('paramName')?.value==='板材尺寸'`);await editorTop();await sleep(4500);
  fs.writeFileSync(path.join(os.tmpdir(),'geometry-tests','parameter-desktop.png'),Buffer.from((await send('Page.captureScreenshot',{format:'png'})).result.data,'base64'));
  const section=await read(`oc.parameters.find(p=>p.name==='角材截面').card`);
  await read(`(async()=>{for(const line of ['surface 1 origin 0 0 2500 u +x v +y outline 0,0 4000,0 4000,3000 0,3000','timber 1 20 20 role boundary','place 1 on 1 at-face e0 +u +n','grid 1 on 1 u panel 900 gap 2 from 0 v panel 1800 gap 2 from 0']){const r=await api('line '+line);if(!r.ok)throw Error(JSON.stringify(r));}await renderObjects();await EngineeringWorkspace.open({placementId:1});})()`);
  await wait(`!!document.querySelector('[data-ew-source-mode]')`);
  const expandSources=async()=>{const open=await read(`document.querySelector('[data-ew-source-details]').open`);if(!open)await ctl('[data-ew-source-details] > summary');};
  await expandSources();
  const sourceSelector=async(target,key)=>{await read(`(()=>{const target=${JSON.stringify(target)},e=[...document.querySelectorAll('[data-ew-source-${key}][data-ew-source-level="source"]')].find(e=>{const t=JSON.parse(e.dataset.ewSourceTarget);return Object.keys(target).every(k=>t[k]===target[k]);});if(!e)throw Error('missing parameter source control');document.querySelector('[data-parameter-test-control]')?.removeAttribute('data-parameter-test-control');e.dataset.parameterTestControl='';})()`);return '[data-parameter-test-control]';};
  for(const [target,ref] of [[{kind:'timber',id:1,field:'A'},section.id+':'+section.fields.find(f=>f.name==='W').id],[{kind:'timber',id:1,field:'B'},section.id+':'+section.fields.find(f=>f.name==='H').id],[{kind:'grid',id:1,axis:'u',field:'panel'},panel.id+':'+width]]){
    await choose(await sourceSelector(target,'mode'),'parameter');await expandSources();await choose(await sourceSelector(target,'value'),ref);await expandSources();
  }
  await ctl('[data-ew-source-preview="1"]');await wait(`!$('ewReview').hidden&&!!$('ewReviewed')`);await ctl('#ewReviewed');await ctl('#ewConfirm');await wait(`$('ewReview').hidden&&!$('ewContent').inert`);
  const bound=await read(`apiRequest('engineering-read').then(r=>r.state.sources)`);
  check('角材 A/B 明選 W/H、有限面材網格真實綁定',bound.some(b=>b.target.kind==='timber'&&b.target.field==='A'&&b.source.parameterId===section.id&&b.effective===27)&&bound.some(b=>b.target.kind==='timber'&&b.target.field==='B'&&b.effective===33)&&bound.some(b=>b.target.kind==='grid'&&b.target.field==='panel'&&b.effective===930),bound);
  await expandSources();await ctl(`[data-ew-parameter="${section.id}"]`);await wait(`!EngineeringWorkspace.isOpen&&$('paramName')?.value==='角材截面'`);
  check('使用物件可跳回參數來源卡',await read(`oc.sel?.kind==='parameter'&&oc.sel.id===${section.id}`));
  await read(`ParameterUI.discard();void 0`);
  await read(`(async()=>{window.__parameterFinalBytes=await ReferenceWorkspace.exportBytes();return true;})()`);
  await read(`ReferenceWorkspace.importBytes(window.__parameterFinalBytes,'參數與構件.gcanvas')`);
  check('構件來源保存重開保持 W/H 身分',await read(`apiRequest('engineering-read').then(r=>r.state.sources.filter(b=>b.target.kind==='timber'&&b.source.kind==='parameter'&&b.source.parameterId===${section.id}).length===2)`));
  const unusedCopy=await read(`oc.parameters.find(p=>p.name==='排格設定'&&p.id!==${settings.id}).id`);
  await read(`ParameterUI.jump('parameter',${unusedCopy})`);await wait(`$('paramName')?.value==='排格設定'`);
  await ctl('#paramUsage > summary');await ctl('#paramDelete');await wait(`!$('paramConfirm').disabled`);
  check('刪除預覽明列原值且尚未動世界',await read(`$('paramResult').textContent.includes('刪除')&&$('paramResult').textContent.includes('922')&&oc.parameters.some(p=>p.id===${unusedCopy})`));
  await ctl('#paramDiscard');
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`$('paramName')?.value==='板材尺寸'`);await fill('#paramName','板⟦材⟧尺寸');await confirm();
  await read(`ParameterUI.jump('parameter',${settings.id})`);await wait(`$('paramName')?.value==='排格設定'`);await ctl('#paramPreview');await wait(`!$('paramConfirm').disabled`);
  check('改名含引用符號仍以固定身分試算',await read(`document.querySelector('[data-input]').value.includes('板[材]尺寸')&&apiRequest('engineering-read').then(r=>r.state.parameters.find(c=>c.id===${settings.id}).fields[0].value.num==='932')`));
  await ctl('#paramDiscard');
  await read('openDatumManager()');await wait(`!!$('datum-parameter')`);
  await choose('#datum-parameter',`param:${panel.id}:${length}`);
  const datumId=await read(`Number($('datum-id').value)`);
  await ctl('#datum-form button[type="submit"]');await wait(`!!$('impact-confirm')`);
  check('無下游構件的基準引用仍先預覽',await read(`!!document.querySelector('[data-impact-datum="${datumId}"]')&&apiRequest('references').then(r=>!r.datums.some(d=>d.id===${datumId}))`));
  await ctl('.reference-impact .impact-actions button:first-child');await wait(`!document.querySelector('.reference-impact')&&$('datum-manager').dataset.busy!=='true'`);
  check('取消基準參數綁定保持原狀',await read(`apiRequest('references').then(r=>!r.datums.some(d=>d.id===${datumId}))`));
  await ctl('#datum-form button[type="submit"]');await wait(`!!$('impact-confirm')`);await ctl('#impact-confirm');await wait(`!document.querySelector('.reference-impact')&&$('datum-manager').dataset.busy!=='true'`);
  check('基準確認後保留參數來源與座標',await read(`apiRequest('references').then(r=>r.datums.some(d=>d.id===${datumId}&&d.position===1830&&d.expression==='param:${panel.id}:${length}'))`));
  await ctl(`#datum-list [data-reference-parameter="${panel.id}"]`);await wait(`!$('datum-manager')&&oc.sel?.kind==='parameter'&&oc.sel.id===${panel.id}`);
  check('共用基準可跳回參數卡',await read(`$('paramName').value==='板⟦材⟧尺寸'`));
  /* 參考線走「建立表單」入口（#refGuideSource → #refGuideCreate → emitLine），因為它是使用者真正建立參數引用線的路徑，
     而且 #refGuideParameterLinks 的跳回連結只掛在這裡；編輯器入口（#guide-editor-source）只能改既有線，另行覆蓋。
     此時場上沒有任何角材引用參考線，核心預覽仍須攔下：預覽 JSON 對參考線只保證 command 字串，故斷言看 command 與世界狀態，不假設 DOM 列。 */
  await read(`ParameterUI.discard();(async()=>{await enterFocus('face',1);})()`);await wait(`oc.focus?.t==='face'&&oc.focus.id===1`);
  await ctl('[data-fi-tab="components"]');await wait(`!!$('refGuideSource')`);
  const guideSource=`param:${panel.id}:${length}`,guideId=await read(`apiRequest('newid').then(r=>r.guide)`);
  const guideBound=`apiRequest('references').then(r=>r.guides.some(g=>g.expression===${JSON.stringify(guideSource)}))`;
  await choose('#refGuideAxis','u');await choose('#refGuideSource',guideSource);
  /* 等待改成「不拋例外」：若參考線建立繞過了確認預覽（直接套用），要由下面這個斷言連同世界狀態一起報「沒經過預覽」，而不是只丟一個 UI 逾時。 */
  await ctl('#refGuideCreate');const previewShown=await wait(`!!$('impact-confirm')`).then(()=>true,()=>false);
  const guideState=await read(`(async()=>{const d=document.querySelector('.reference-impact'),code=d?.querySelector('code')?.textContent||'';return {dialog:!!d,commandOk:code.includes('guide ${guideId} ')&&code.includes(${JSON.stringify(guideSource)}),confirmEnabled:!!$('impact-confirm')&&!$('impact-confirm').disabled,alreadyApplied:await ${guideBound}};})()`);
  check('無下游構件的參考線引用仍先預覽',previewShown&&guideState.dialog&&guideState.commandOk&&guideState.confirmEnabled&&!guideState.alreadyApplied,{why:guideState.alreadyApplied?'參考線在確認預覽出現前已被套用（沒經過預覽）':'沒有出現含 guide 指令的確認預覽',previewShown,...guideState});
  await ctl('.reference-impact .impact-actions button:first-child');await wait(`!document.querySelector('.reference-impact')&&!oc.busy`);
  check('取消參考線參數綁定保持原狀',await read(`apiRequest('references').then(r=>!r.guides.some(g=>g.id===${guideId}||g.expression===${JSON.stringify(guideSource)}))`));
  await ctl('#refGuideCreate');await wait(`!!$('impact-confirm')`);await ctl('#impact-confirm');await wait(`!document.querySelector('.reference-impact')&&!oc.busy`);
  check('參考線確認後保留參數來源與座標',await read(`apiRequest('references').then(r=>r.guides.some(g=>g.id===${guideId}&&g.axis==='u'&&g.off===1830&&g.expression===${JSON.stringify(guideSource)}))`));
  await ctl('[data-fi-tab="components"]');await choose('#refGuideAxis','u');await choose('#refGuideSource',guideSource);
  await ctl(`#refGuideParameterLinks [data-reference-parameter="${panel.id}"]`);await wait(`oc.sel?.kind==='parameter'&&oc.sel.id===${panel.id}&&!!$('paramName')`);
  check('參考線可跳回參數卡',await read(`$('paramName').value==='板⟦材⟧尺寸'`));
  /* ===== GEO-224 參數編輯面板重做：範本鈕、快速輸入、逐欄試算與錯誤、引用晶片、右側固定欄、手機尺寸 ===== */
  console.log('=== P76 GEO-224 參數編輯面板 ===');
  /* 不丟例外的等待：失敗時由 check 帶出當下 DOM 細節，而不是死在逾時。 */
  const softWait=async(expr,ms=6000)=>{try{await waitForUI(expr,ms);return true;}catch(e){return false;}};
  const chipsOf=id=>`[...document.querySelectorAll('[data-param-field="${id}"] [data-insert-ref]')].map(b=>b.dataset.insertRef)`;
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:1000,deviceScaleFactor:1,mobile:false});
  await read(`closePanels();ParameterUI.discard();drawObjects();void 0`);
  await createCard();
  const templateKinds=await read(`[...document.querySelectorAll('[data-param-template]')].map(b=>b.dataset.paramTemplate).join(',')`);
  await ctl('[data-param-template="panel"]');
  check('範本改三顆按鈕，選寬 × 長得 2 欄且 aria-pressed 正確',templateKinds==='single,panel,section'&&await read(`!$('paramTemplate')&&document.querySelectorAll('[data-param-field]').length===2&&[...document.querySelectorAll('[data-param-template]')].every(b=>b.getAttribute('aria-pressed')===String(b.dataset.paramTemplate==='panel'))&&[...document.querySelectorAll('[data-param-field] [data-name]')].map(e=>e.value).join()==='寬,長'`),templateKinds);
  await fill('#paramQuick','W27H33');
  const quickHint=await read(`$('paramQuickHint').textContent`);
  const quickAria=await read(`({live:$('paramQuickHint').getAttribute('aria-live'),describedBy:$('paramParse').getAttribute('aria-describedby')})`);
  /* R8：輸入法組字中的 Enter（isComposing／keyCode 229）不能建立欄位、也不能被 preventDefault。 */
  const composing=await read(`(()=>{const q=$('paramQuick'),notPrevented=q.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',keyCode:229,isComposing:true,bubbles:true,cancelable:true}));return {notPrevented,names:[...document.querySelectorAll('[data-param-field] [data-name]')].map(e=>e.value).join(),quick:q.value};})()`);
  check('輸入法組字中的 Enter 不建立欄位也不被攔截',composing.notPrevented&&composing.names==='寬,長'&&composing.quick==='W27H33',composing);
  await key('Enter','Enter',13);await sleep(150);
  check('快速輸入 W27H33 即時預告，Enter 建立 2 欄',/建立 2 欄/.test(quickHint)&&quickHint.includes('W 27')&&quickHint.includes('H 33')&&await read(`[...document.querySelectorAll('[data-param-field] [data-name]')].map(e=>e.value).join()==='W,H'&&[...document.querySelectorAll('[data-param-field] [data-input]')].map(e=>e.value).join()==='27,33'`),quickHint);
  await wait(`!$('paramConfirm').disabled`);
  const fieldResults=await read(`[...document.querySelectorAll('[data-param-field] [data-result]')].map(e=>e.dataset.state+':'+e.textContent.trim()).join('|')`);
  check('成功試算後每一欄顯示核心值',fieldResults==='ok:= 27 mm|ok:= 33 mm',fieldResults);
  await fill('[data-param-field] [data-input]','=1/0');
  const errorShown=await softWait(`!!document.querySelector('[data-error]')`);
  const divZero=await read(`({errorRows:[...document.querySelectorAll('[data-param-field]')].filter(r=>r.querySelector('[data-error]')).map(r=>r.querySelector('[data-name]').value),text:document.querySelector('[data-error]')?.textContent||'',alert:document.querySelector('[data-error]')?.getAttribute('role')||'',disabled:$('paramConfirm').disabled,others:[...document.querySelectorAll('[data-param-field]:not(.is-error) [data-result]')].map(e=>e.textContent.trim()).join('|'),result:$('paramResult').textContent.slice(0,240),status:$('paramStatus').textContent})`);
  const groups=await read(`[...document.querySelectorAll('[data-param-field]')].map(r=>({role:r.getAttribute('role'),label:r.getAttribute('aria-label'),name:r.querySelector('[data-name]').value}))`);
  await fill('[data-param-field] [data-input]','27');
  const recovered=await softWait(`!document.querySelector('[data-error]')&&!$('paramConfirm').disabled`);
  check('=1/0 只標出錯欄、顯示除以零、不可套用，改回後恢復',errorShown&&recovered&&divZero.errorRows.join()==='W'&&divZero.text.includes('除以零')&&divZero.disabled===true&&divZero.others==='待試算',{errorShown,recovered,...divZero});
  await fill('[data-param-field] [data-name]','W2');
  const renamed=await read(`(()=>{const r=document.querySelector('[data-param-field]');return {label:r.getAttribute('aria-label'),remove:r.querySelector('[data-remove]')?.getAttribute('aria-label')||'',up:r.querySelector('[data-up]')?.getAttribute('aria-label')||''};})()`);
  check('欄位列為 group、可及名稱含欄位名且隨改名更新；錯誤有 alert、預告有 live region',groups.length===2&&groups.every(g=>g.role==='group'&&g.label==='欄位 '+g.name)&&groups[0].label!==groups[1].label&&divZero.alert==='alert'&&renamed.label==='欄位 W2'&&renamed.remove.includes('W2')&&renamed.up.includes('W2')&&quickAria.live==='polite'&&quickAria.describedBy==='paramQuickHint',{groups,renamed,quickAria,alert:divZero.alert});
  const panelNow=await read(`oc.parameters.find(p=>p.id===${panel.id}).card.fields.find(f=>f.id===${width}).value.num`);
  await ctl('[data-param-field] [data-input]');
  await ctl(`[data-param-field] [data-insert-ref="${panel.id}:${width}"]`);
  await wait(`!$('paramConfirm').disabled&&document.querySelector('[data-param-field] [data-result]').textContent.includes(${JSON.stringify(panelNow+' mm')})`);
  check('點晶片在游標處插入引用 token 且試算成功',await read(`document.querySelector('[data-param-field] [data-input]').value.includes('#${panel.id}:${width}⟧')&&!document.querySelector('[data-error]')`));
  await ctl('#paramDiscard');
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`$('paramName')?.value==='板⟦材⟧尺寸'`);
  const sectionW=section.fields.find(f=>f.name==='W').id,dependent=settings.id+':'+settings.fields[0].id;
  await ctl(`[data-param-field="${width}"] [data-input]`);
  const widthChips=await read(chipsOf(width));
  await ctl(`[data-param-field="${length}"] [data-input]`);
  const lengthChips=await read(chipsOf(length));
  check('循環來源與自己不出現在晶片，其他來源仍在',!widthChips.includes(dependent)&&!widthChips.includes(panel.id+':'+width)&&widthChips.includes(panel.id+':'+length)&&widthChips.includes(section.id+':'+sectionW)&&lengthChips.includes(dependent)&&lengthChips.includes(panel.id+':'+width)&&!lengthChips.includes(panel.id+':'+length)&&await read(`document.querySelectorAll('[data-param-field] [data-insert-ref]').length===${lengthChips.length}`),{widthChips,lengthChips,dependent});
  await ctl('#paramDiscard');
  /* R6a：三層鏈 A→B→C。編輯 C 時 A 與 B 都是（間接）依賴 C 的來源，只看直接引用會漏掉 A。 */
  const makeCard=async(name,text)=>{await createCard();await fill('#paramName',name);await fill('[data-input]',text);await confirm();return read(`oc.parameters.find(p=>p.name===${JSON.stringify(name)}).card`);};
  const chainC=await makeCard('鏈C','5'),chainCKey=chainC.id+':'+chainC.fields[0].id;
  const chainB=await makeCard('鏈B',`=@${chainCKey}+1 mm`),chainBKey=chainB.id+':'+chainB.fields[0].id;
  const chainA=await makeCard('鏈A',`=@${chainBKey}+1 mm`),chainAKey=chainA.id+':'+chainA.fields[0].id;
  await read(`ParameterUI.jump('parameter',${chainC.id})`);await wait(`$('paramName')?.value==='鏈C'`);
  await ctl(`[data-param-field="${chainC.fields[0].id}"] [data-input]`);
  const chainChips=await read(chipsOf(chainC.fields[0].id));
  await ctl('#paramDiscard');
  check('三層依賴鏈（A→B→C）編輯 C 時晶片排除 A、B 與自己，無關來源仍在',!chainChips.includes(chainAKey)&&!chainChips.includes(chainBKey)&&!chainChips.includes(chainCKey)&&chainChips.includes(panel.id+':'+width),{chainChips,chainAKey,chainBKey,chainCKey});
  /* R6a：草稿裡尚未送出的引用（只存在輸入文字的 token）也要建邊。 */
  await createCard();await ctl('[data-param-template="panel"]');
  const draftIds=await read(`({card:ParameterUI.editingId,fields:[...document.querySelectorAll('[data-param-field]')].map(r=>Number(r.dataset.paramField))})`);
  const [draftF1,draftF2]=draftIds.fields,draftKey1=draftIds.card+':'+draftF1,draftKey2=draftIds.card+':'+draftF2;
  await ctl(`[data-param-field="${draftF1}"] [data-input]`);
  const beforeEdge=await read(chipsOf(draftF1));
  await ctl(`[data-param-field="${draftF2}"] [data-input]`);
  await ctl(`[data-param-field="${draftF2}"] [data-insert-ref="${draftKey1}"]`);
  await ctl(`[data-param-field="${draftF1}"] [data-input]`);
  const afterEdge=await read(chipsOf(draftF1));
  check('草稿內尚未送出的引用也建邊：欄 2 引用欄 1 後，欄 1 的晶片不再含欄 2',beforeEdge.includes(draftKey2)&&!afterEdge.includes(draftKey2)&&!afterEdge.includes(draftKey1),{beforeEdge,afterEdge,draftKey1,draftKey2});
  await ctl('#paramDiscard');
  /* 1280px：參數編輯時面板在畫布右側，頁尾確認鈕固定在面板可視範圍內；離開後其他檢視器仍在畫布下方。 */
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await createCard();
  for(let i=0;i<9;i++)await ctl('#paramAdd');
  const sideLayout=await read(`(()=>{const canvas=$('canvasViewport').getBoundingClientRect(),editor=$('parameterEditor').getBoundingClientRect(),side=document.querySelector('.sidebar-right'),footer=()=>{const s=side.getBoundingClientRect(),b=$('paramConfirm').getBoundingClientRect();return b.top>=s.top-0.5&&b.bottom<=s.bottom+0.5&&b.height>0&&$('paramConfirm').contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2));};side.scrollTop=0;const atTop=footer();side.scrollTop=side.scrollHeight;const atBottom=footer();side.scrollTop=0;return {editing:document.body.classList.contains('parameter-editing'),rightOfCanvas:editor.left>=canvas.right-1,editorLeft:editor.left,canvasRight:canvas.right,scrollable:side.scrollHeight>side.clientHeight+60,atTop,atBottom,fields:document.querySelectorAll('[data-param-field]').length};})()`);
  await ctl('#paramDiscard');await wait(`!document.body.classList.contains('parameter-editing')`);
  await read(`selectObject('grid-system',oc.gridSystems[0].id);void 0`);await wait(`!!document.querySelector('#inspectorContent')&&!$('inspectorContent').hidden`);
  const otherViewer=await read(`(()=>{const canvas=$('canvasViewport').getBoundingClientRect(),side=document.querySelector('.sidebar-right').getBoundingClientRect();return {editing:document.body.classList.contains('parameter-editing'),below:side.top>=canvas.bottom-1,width:side.width,canvasWidth:canvas.width};})()`);
  check('1280px 參數編輯面板在畫布右側、確認鈕固定在可視範圍；離開後其他檢視器仍在畫布下方',sideLayout.editing&&sideLayout.rightOfCanvas&&sideLayout.scrollable&&sideLayout.atTop&&sideLayout.atBottom&&sideLayout.fields===10&&!otherViewer.editing&&otherViewer.below,{sideLayout,otherViewer});
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  /* R6d：各種離開路徑都要清掉 body.parameter-editing，且其他檢視器回到畫布下方。 */
  const editorState=`({cls:document.body.classList.contains('parameter-editing'),dom:!!document.querySelector('#inspectorContent #parameterEditor[data-editor="card"]')&&!$('inspectorContent').hidden})`;
  const belowCanvas=`(()=>{const canvas=$('canvasViewport').getBoundingClientRect(),side=document.querySelector('.sidebar-right').getBoundingClientRect();return side.top>=canvas.bottom-1;})()`;
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`$('paramName')?.value==='板⟦材⟧尺寸'&&document.body.classList.contains('parameter-editing')`);
  await read(`selectObject('grid-system',oc.gridSystems[0].id);void 0`);await softWait(`!document.body.classList.contains('parameter-editing')`);
  const leaveSelect={state:await read(editorState),below:await read(belowCanvas)};
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`$('paramName')?.value==='板⟦材⟧尺寸'&&document.body.classList.contains('parameter-editing')`);
  await read(`setView3(true).then(()=>void 0)`);await sleep(400);
  const inView3=await read(editorState);
  await read(`setView3(false).then(()=>void 0)`);await sleep(500);
  const backFromView3=await read(editorState);
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  await createCard();await fill('#paramName','離開確認');
  await read(`window.__origConfirm=window.confirm;window.confirm=()=>true;void 0`);
  const left=await read(`ParameterUI.mayLeave()`);
  await read(`window.confirm=window.__origConfirm;void 0`);
  await softWait(`!document.body.classList.contains('parameter-editing')`);
  await read(`selectObject('grid-system',oc.gridSystems[0].id);void 0`);await sleep(300);
  const leaveConfirm={left,state:await read(editorState),below:await read(belowCanvas)};
  check('離開參數編輯（選別的物件、切三視圖再回來、確認離開草稿）都清掉 parameter-editing 且其他檢視器在畫布下方',!leaveSelect.state.cls&&!leaveSelect.state.dom&&leaveSelect.below&&!inView3.cls&&backFromView3.cls===backFromView3.dom&&leaveConfirm.left===true&&!leaveConfirm.state.cls&&leaveConfirm.below,{leaveSelect,inView3,backFromView3,leaveConfirm});
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  /* 390px：沿用畫布下方面板，無水平溢出，面板內所有可點控制至少 44px。 */
  await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  const controlAudit=`(()=>{const visible=e=>e.getClientRects().length>0&&!e.hidden&&e.type!=='hidden'&&getComputedStyle(e).visibility!=='hidden';const small=[...document.querySelectorAll('#parameterEditor button,#parameterEditor input,#parameterEditor select,#parameterEditor summary')].filter(visible).map(e=>({html:e.outerHTML.slice(0,70),h:Math.round(e.getBoundingClientRect().height)})).filter(x=>x.h<44);const editor=$('parameterEditor'),side=document.querySelector('.sidebar-right');return {small,pageOverflow:document.documentElement.scrollWidth>innerWidth,editorOverflow:editor.scrollWidth>editor.clientWidth+1,sideOverflow:side.scrollWidth>side.clientWidth+1,count:document.querySelectorAll('#parameterEditor button,#parameterEditor input,#parameterEditor select,#parameterEditor summary').length};})()`;
  await createCard();
  await fill('[data-input]','=1/0');await wait(`!!document.querySelector('[data-error]')&&document.querySelectorAll('[data-insert-ref]').length>0`);
  const draftAudit=await read(controlAudit);
  await ctl('#paramDiscard');
  await read(`ParameterUI.jump('parameter',${panel.id})`);await wait(`$('paramName')?.value==='板⟦材⟧尺寸'`);
  await ctl('#paramUsage > summary');await ctl('#paramExchange > summary');await ctl(`[data-param-field="${width}"] [data-input]`);
  const cardAudit=await read(controlAudit);
  check('390px 參數編輯無水平溢出、面板內可點控制皆 ≥44px',draftAudit.small.length===0&&cardAudit.small.length===0&&!draftAudit.pageOverflow&&!cardAudit.pageOverflow&&!draftAudit.editorOverflow&&!cardAudit.editorOverflow&&!draftAudit.sideOverflow&&!cardAudit.sideOverflow&&draftAudit.count>12&&cardAudit.count>12,{draftAudit,cardAudit});
  /* R7：窄畫面參數編輯時底部面板放寬，欄位區至少約 240px 可視，確認鈕在可視區；其他檢視器高度不變。 */
  await ctl('#paramUsage > summary');await ctl('#paramExchange > summary');await editorTop();
  const sheet=await read(`(()=>{const side=document.querySelector('.sidebar-right'),s=side.getBoundingClientRect(),f=$('paramFields').getBoundingClientRect(),foot=document.querySelector('.param-footer').getBoundingClientRect(),c=$('paramConfirm').getBoundingClientRect(),canvas=$('canvasViewport').getBoundingClientRect();side.scrollTop=0;const top=Math.max(f.top,s.top),bottom=Math.min(f.bottom,foot.top,s.bottom);return {fieldsVisible:Math.round(bottom-top),confirmVisible:c.top>=s.top&&c.bottom<=s.bottom&&c.bottom<=innerHeight,sheetHeight:Math.round(s.height),canvasHeight:Math.round(s.top-canvas.top),maxHeight:getComputedStyle(side).maxHeight};})()`);
  await read(`ParameterUI.discard();selectObject('grid-system',oc.gridSystems[0].id);void 0`);await sleep(400);
  const otherSheet=await read(`(()=>{const side=document.querySelector('.sidebar-right');return {maxHeight:getComputedStyle(side).maxHeight,height:Math.round(side.getBoundingClientRect().height)};})()`);
  check('390px 參數編輯的底部面板放寬：欄位區可視 ≥240px、確認鈕在可視區、畫布仍可見；其他檢視器高度不變',sheet.fieldsVisible>=240&&sheet.confirmVisible&&sheet.canvasHeight>=150&&!cardAudit.pageOverflow&&otherSheet.maxHeight==='310px'&&otherSheet.height<=311,{sheet,otherSheet});
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  await send('Emulation.setDeviceMetricsOverride',{width:1400,height:1000,deviceScaleFactor:1,mobile:false});
  /* ===== GEO-224 畫布草稿卡：建立新卡期間虛線草稿、跟著欄位更新、不可選取；草稿還在畫布上時保存內容（scene dump）不變 ===== */
  const dumpOf=`api('dump').then(r=>r.text)`;
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  const dumpBefore=await read(dumpOf),cardsBefore=await read(`oc.parameters.length`);
  await createCard();
  await fill('#paramName','草稿示意');await ctl('[data-param-template="panel"]');
  await wait(`!$('paramConfirm').disabled&&[...document.querySelectorAll('.parameter-card.is-draft .draft-value')].map(e=>e.textContent).join()==='915 mm,1830 mm'`);
  const draftInfo=await read(`(()=>{const d=document.querySelector('.parameter-card.is-draft'),r=d.getBoundingClientRect(),v=$('canvasViewport').getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {count:document.querySelectorAll('.parameter-card.is-draft').length,text:d.textContent,dashed:getComputedStyle(d.querySelector('rect')).strokeDasharray!=='none',passThrough:getComputedStyle(d).pointerEvents==='none'&&!d.contains(hit),visible:r.right>v.left&&r.left<v.right&&r.bottom>v.top&&r.top<v.bottom,cards:oc.parameters.length,selection:oc.selection.length};})()`);
  const dumpDuring=await read(dumpOf);
  await fill('#paramName','草稿改名');await wait(`document.querySelector('.parameter-card.is-draft').textContent.includes('草稿改名')`);
  await ctl('#paramDiscard');await wait(`!document.body.classList.contains('parameter-editing')`);
  const afterDraft=await read(`({drafts:document.querySelectorAll('.parameter-card.is-draft').length,cards:oc.parameters.length})`);
  const dumpAfter=await read(dumpOf);
  check('建立新卡時畫布有虛線草稿卡、跟著欄位更新；草稿在畫布上時保存內容不變，捨棄後消失',draftInfo.count===1&&draftInfo.text.includes('草稿示意')&&draftInfo.text.includes('草稿')&&draftInfo.text.includes('寬')&&draftInfo.dashed&&draftInfo.passThrough&&draftInfo.visible&&draftInfo.cards===cardsBefore&&draftInfo.selection===0&&dumpDuring===dumpBefore&&afterDraft.drafts===0&&afterDraft.cards===cardsBefore&&dumpAfter===dumpBefore,{draftInfo,afterDraft,cardsBefore,sceneChangedDuring:dumpDuring!==dumpBefore,sceneChangedAfter:dumpAfter!==dumpBefore});
  /* R1：草稿卡位置＝確認後真卡位置，且完整落在未被右欄遮住的畫布可視區內（畫布上已有多張卡）。 */
  await send('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await read(`ocSetSelection([]);oc.zoom=1;oc.panX=0;oc.panY=0;ocApply();void 0`);
  const cardsOnCanvas=await read(`oc.parameters.length`);
  await createCard();
  await fill('#paramName','位置一致');await fill('[data-input]','11');
  await wait(`!!document.querySelector('.parameter-card.is-draft')`);
  const draftAt=await read(`(()=>{const d=document.querySelector('.parameter-card.is-draft'),m=d.transform.baseVal.consolidate().matrix,r=d.getBoundingClientRect(),v=$('canvasViewport').getBoundingClientRect();return {cx:m.e,cy:m.f,left:r.left,right:r.right,top:r.top,bottom:r.bottom,canvasLeft:v.left,canvasRight:v.right,canvasTop:v.top,canvasBottom:v.bottom,editing:document.body.classList.contains('parameter-editing')};})()`);
  await confirm();await wait(`oc.sel?.kind==='parameter'&&oc.parameters.find(p=>p.id===oc.sel.id)?.name==='位置一致'`);
  const realAt=await read(`(()=>{const p=oc.parameters.find(p=>p.name==='位置一致');return {id:p.id,cx:p.cx,cy:p.cy};})()`);
  check('草稿卡位置等於確認後真卡位置，且完整落在未被右欄遮住的畫布內',cardsOnCanvas>=1&&draftAt.editing&&Math.abs(draftAt.cx-realAt.cx)<=1&&Math.abs(draftAt.cy-realAt.cy)<=1&&draftAt.left>=draftAt.canvasLeft-1&&draftAt.right<=draftAt.canvasRight+1&&draftAt.top>=draftAt.canvasTop-1&&draftAt.bottom<=draftAt.canvasBottom+1,{draftAt,realAt,cardsOnCanvas});
  /* R2：卡片放在畫布右緣，選取進入參數編輯（畫布變窄）後，選中的卡不能被右側欄蓋住。 */
  await read(`(async()=>{ParameterUI.discard();ocSetSelection([]);oc.zoom=1;oc.panX=0;oc.panY=0;ocApply();await api('line canvas-pos parameter ${realAt.id} '+(Math.round($('canvasViewport').clientWidth)-330)+' 200');await renderObjects();})()`);
  const cardRight=`(()=>{const c=document.querySelector('.parameter-card[data-id="${realAt.id}"]');return c?c.getBoundingClientRect().right:-1;})()`;
  const rightBefore=await read(cardRight);
  await read(`selectObject('parameter',${realAt.id});void 0`);await softWait(`document.body.classList.contains('parameter-editing')`);await sleep(300);
  const rightAfter=await read(cardRight),sideLeft=await read(`document.querySelector('.sidebar-right').getBoundingClientRect().left`);
  check('選取畫布右緣的參數卡進入編輯後，卡片不被右側欄遮住',rightBefore>sideLeft&&rightAfter>0&&rightAfter<=sideLeft,{rightBefore,rightAfter,sideLeft});
  await read(`ParameterUI.discard();ocSetSelection([]);void 0`);
  /* R6d：特殊字元（HTML、引號、括號、 -> ）只當文字顯示，且錯誤歸屬不標錯欄。 */
  const nasty='<img src=x onerror=window.__xss=1>"]';
  await createCard();await fill('#paramName',nasty);
  await fill('[data-name]','x -> [5:1 y');await fill('[data-input]','=1/0');
  await ctl('#paramAdd');
  const nastyErr=await softWait(`!!document.querySelector('[data-error]')||$('paramResult').textContent.includes('除以零')`);
  const nastyInfo=await read(`({imgs:document.querySelectorAll('#parameterEditor img,#oroot img,#inspectorContent img').length,xss:window.__xss===undefined,name:$('paramName').value,draft:document.querySelector('.parameter-card.is-draft')?.textContent||'',errorRows:[...document.querySelectorAll('[data-param-field]')].filter(r=>r.querySelector('[data-error]')).map(r=>r.querySelector('[data-name]').value),result:$('paramResult').textContent})`);
  await fill('[data-input]','3');
  const nastyOk=await softWait(`!$('paramConfirm').disabled`);
  const nastyStatus=await read(`$('paramStatus').textContent`);
  if(nastyOk)await confirm();
  await createCard();await ctl('[data-param-field] [data-input]');
  const nastyChips=await read(`({imgs:document.querySelectorAll('#parameterEditor img').length,texts:[...document.querySelectorAll('[data-param-field] [data-insert-ref]')].map(b=>b.textContent)})`);
  await ctl('#paramDiscard');
  check('特殊字元只當文字：面板、草稿卡、晶片與錯誤行沒有多出元素或執行程式，且不標錯欄',nastyErr&&nastyInfo.imgs===0&&nastyInfo.xss&&nastyInfo.name===nasty&&nastyInfo.draft.includes('<img src=x')&&!nastyInfo.errorRows.includes('欄位 3')&&(nastyInfo.errorRows.length>0||nastyInfo.result.includes('除以零'))&&nastyOk&&nastyChips.imgs===0&&nastyChips.texts.some(t=>t.includes(nasty)),{nastyInfo,nastyOk,nastyStatus,nastyChips});
  /* R6d：過期回應回來後不覆寫逐欄結果。 */
  await createCard();
  await read(`window.__origPreview2=EngineeringAdapter.preview;window.__hold2=true;window.__release2=null;EngineeringAdapter.preview=async request=>{const result=await window.__origPreview2(request);if(window.__hold2){window.__hold2=false;return new Promise(resolve=>{window.__release2=()=>resolve(result);});}return result;};void 0`);
  await fill('[data-input]','7');await wait(`!!window.__release2`);
  await fill('[data-input]','8');await wait(`document.querySelector('[data-param-field] [data-result]').textContent.includes('8 mm')`);
  await read(`window.__release2();EngineeringAdapter.preview=window.__origPreview2;void 0`);await sleep(250);
  const staleResult=await read(`({result:document.querySelector('[data-param-field] [data-result]').textContent.trim(),draft:document.querySelector('.parameter-card.is-draft .draft-value')?.textContent||'',enabled:!$('paramConfirm').disabled})`);
  check('過期回應回來後逐欄結果與草稿卡仍是新值',staleResult.result==='= 8 mm'&&staleResult.draft==='8 mm'&&staleResult.enabled,staleResult);
  await ctl('#paramDiscard');
  /* R4／R5：核心訊息解析（純函式）。 */
  const card5={id:5,fields:[{id:1},{id:2},{id:3}]};
  const explain=msgs=>read(`(()=>{const f=ParameterUI.explainFailure(${JSON.stringify(msgs.map(m=>({message:m})))},${JSON.stringify(card5)}),d=document.createElement('div');d.innerHTML=ParameterUI.failureMarkup(f);return {fieldId:f.fieldId,short:f.short,rest:f.rest.length,markup:d.textContent};})()`);
  const twoViolations=await explain(['[5:2 板.寬] -> I38 DIV_ZERO: division by zero','網格 3 拒絕：cell 超出邊界']);
  const twoReversed=await explain(['網格 3 拒絕：cell 超出邊界','[5:2 板.寬] -> I38 DIV_ZERO: division by zero']);
  check('多筆違規：歸屬本卡欄位的那筆在該欄，其餘每一筆仍逐筆列在 #paramResult',twoViolations.fieldId===2&&twoViolations.short==='除以零'&&twoViolations.rest===1&&twoViolations.markup.includes('網格 3 拒絕')&&twoReversed.fieldId===2&&twoReversed.rest===1&&twoReversed.markup.includes('網格 3 拒絕'),{twoViolations,twoReversed});
  const nested=await explain(['[7:1 x[5:2 y.z] -> I38 DIV_ZERO: division by zero']);
  const trap=await explain(['[5:2 板.寬] -> [7:1 名含 I38 CYCLE 字樣.z] -> I38 DIV_ZERO: division by zero']);
  const elided=await explain(['[5:1 a.b] -> ... -> [5:3 a.d] -> I38 UNIT: unit mismatch']);
  const arrowName=await explain(['[7:1 甲 -> [5:2 乙.z] -> I38 DIV_ZERO: division by zero']);
  check('欄位歸屬只認分節開頭、錯誤碼只取根因段；名稱含 ` -> ` 寧可不歸屬',nested.fieldId===null&&trap.fieldId===2&&trap.short==='除以零'&&elided.fieldId===3&&elided.short==='單位不合'&&arrowName.fieldId===null,{nested,trap,elided,arrowName});
  /* 2026-11-15 實機核對發現 1～3：下游物件轉述、刪除仍被引用、只有總結的那一筆。 */
  const GOT='must resolve to integer mm in D1 range (got 1220/3)',SUMMARY='candidate rejected';
  const relayedOwn=await explain(['grid-system 3 u: I38 GEOMETRY: [5:2 板.寬] '+GOT,SUMMARY]);
  const relayedOther=await explain(['grid-system 3 u: I38 GEOMETRY: [7:1 骨.距] '+GOT,SUMMARY]);
  const wholeCard=await explain(['I74 grid-system 2 v parameter 5 field 3: [5:3 板.長] -> I38 DIV_ZERO: division by zero']);
  const guide=await explain(['guide 4: I38 UNIT: unit mismatch']),datum=await explain(['datum 6: I38 UNIT: unit mismatch']);
  const outOfRange=await explain(['grid-system 3 v: I38 GEOMETRY: [7:1 骨.距] must resolve to integer mm in D1 range (got 5000000000/1)']);
  check('下游物件轉述的參數錯誤：拆掉轉述者再認欄位與錯誤碼，寫出是誰拒絕、算出多少',
    relayedOwn.fieldId===2&&relayedOwn.short==='網格來源 3 的 u 軸：板.寬 算出 1220/3 mm，不是整數 mm，幾何會拒絕'&&relayedOwn.rest===0&&
    relayedOther.fieldId===null&&relayedOther.rest===1&&relayedOther.markup.includes('網格來源 3 的 u 軸：骨.距 算出 1220/3 mm，不是整數 mm，幾何會拒絕')&&
    wholeCard.fieldId===3&&wholeCard.short==='網格來源 2 的 v 軸：除以零'&&guide.markup.includes('參考線 4：單位不合')&&datum.markup.includes('基準面 6：單位不合')&&
    outOfRange.markup.includes('網格來源 3 的 v 軸：骨.距 算出 5000000000 mm，超出可用範圍，幾何會拒絕'),{relayedOwn,relayedOther,wholeCard,guide,datum,outOfRange});
  const stillUsed=await explain(['I38 MISSING: parameter 5 is still referenced by parameter 7 field 1; grid-system 3 u step; unbind or repoint them in the same complete candidate',SUMMARY]);
  const missing=await explain(['[5:2 板.寬] -> I38 MISSING: parameter 9 field 1 does not exist']);
  const summaryOnly=await explain([SUMMARY]);
  check('刪除仍被引用寫「還有地方引用」不寫「找不到引用」；已有具體原因時不另列 candidate rejected，只有它時寫核心拒絕',
    stillUsed.fieldId===null&&stillUsed.rest===1&&stillUsed.markup.includes('還有地方引用，不能刪除；請先改綁或解除引用')&&!stillUsed.markup.includes('找不到引用')&&!stillUsed.markup.includes(SUMMARY)&&
    missing.fieldId===2&&missing.short==='找不到引用'&&summaryOnly.rest===1&&summaryOnly.markup.startsWith('核心拒絕這次變更'),{stillUsed,missing,summaryOnly});
  await require('./parameter_confirmation_test.js')({send,eval_,sleep,click,waitForUI,check});
  await require('./parameter_preview_ownership_test.js')({send,eval_,sleep,click,waitForUI,check});
  check('無未捕捉瀏覽器例外',exceptionCount()===errors);
};
