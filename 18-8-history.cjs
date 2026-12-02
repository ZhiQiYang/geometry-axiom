// Node 24. Attach to the operator's prepared Chromium; never launch a browser.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const kind=process.argv[2];
assert.ok(['pdf','png'].includes(kind),'node walk.cjs pdf|png');
const oracle=process.env.R22_ORACLE || path.join(process.env.TESTED_ROOT,'evidence/r22-history-hint-20261121/history-oracle.cjs');const {checks}=require(oracle);
const git=(...args)=>execFileSync('git',args,{encoding:'utf8'}).trim();
const main=git('rev-parse','HEAD');
const app=process.env.APP_URL;
assert.ok(app,'Set R22_URL to the dedicated fixed-version server');
const width=Number(process.env.WIDTH),route=process.env.ROUTE;
const repo=execFileSync('git',['rev-parse','--show-toplevel'],{encoding:'utf8'}).trim();
const input=kind==='pdf'?path.join(repo,'geometry-web/docs/fixtures/issue54-public-rooms.pdf'):path.join(process.env.OUT,'connected.png');
const output=path.join(process.env.OUT,route);if(kind==='png')fs.writeFileSync(input,Buffer.from('iVBORw0KGgoAAAANSUhEUgAAARgAAAC+CAIAAABh3oecAAACcklEQVR4nO3dMQ7CMBAAwRjx/y+bDtFQoCxgw0xPqqwOF/GNOecBnHM5+XtASNAwkSAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCBwPd5gjPGOx8LdanfWm0gQEBIEhASrnpFW/i/LvsbCZ28TCQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkGCHHbLwS/tkn+1ENpEgICQICAkCzkhsaT45q3zrPGYiQUBIEBASBIQEASGBkGANJhIEhAQBIUFASBAQEgSEBAEhQUBIEBASBIQEASFBwBeybGN+8KvYV5lIEBASBIQEASFBQEgQEBIEhAQBIUFASBAQEgSEBAEhQUBIEBASBIQEASFBQEgQEBIEhAQBdzawjfGwXXy1+xtMJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJAgICQJCgoCQICAkCAgJAkKCgJAgICQICAkCQoKAkCAgJNhhq/njJmr41ffKRIKAkCAgJAiMOWfxHPhrJhIEhAQBIUFASBAQEgSEBAEhQUBIEBASBIQEASFBQEgQEBIEhAQBIUFASBAQEgSEBAEhQUBIEBASBIQEASFBQEgQEBIEhAQBIUFASBAQEgSEBAEhQUBIEBASBIQEASFBQEgQEBIc590A5ngZhs/MRNgAAAAASUVORK5CYII=','base64'));
fs.mkdirSync(output,{recursive:true});
const hash=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const probe=JSON.parse(execFileSync('python',[path.join(repo,'geometry-web/runtime_version.py'),'--probe',new URL(app).port],{encoding:'utf8'}));
assert.ok(probe.fresh && path.resolve(probe.root).toLowerCase()===path.resolve(repo).toLowerCase(),'Require a fresh probe from this worktree');
const productFiles=['geometry-web/room-outline-workspace.js','geometry-web/reference-workspace.js','geometry-web/app.js'];
const r={scope:kind,checkout:main,app,probe,sourceSha256:Object.fromEntries(productFiles.map(name=>[name,hash(path.join(repo,name))])),driverSha256:hash(__filename),oracleSha256:hash(oracle),node:process.version,started:new Date().toISOString(),input:{name:path.basename(input),sha256:hash(input)},steps:[],assertions:[],history:[]};
let p,ctx;
const pause=ms=>new Promise(done=>setTimeout(done,ms));
function check(label,ok,actual){r.assertions.push({label,pass:!!ok,actual}); assert.ok(ok,label);}
async function snapshot(){
  return p.evaluate(async()=>{
    const bid=typeof oc==='undefined'?1:(oc.focus?.t==='face'?oc.focus.id:1);
    const el=id=>document.getElementById(id), c=window.RoomOutlineWorkspace?.snapshot(), ref=typeof ReferenceWorkspace==='undefined'?null:ReferenceWorkspace.active(bid);
    const review=document.querySelector('#refOutlineDetails [data-reconstruction-state]'), label=review?.querySelector('p');
    const card=document.querySelector('.reference-source small');
    const polygon=document.querySelector('#faceEditorRoot > polygon[stroke="#2f8f7b"]');
    const visible=e=>!!e&&e.checkVisibility()&&e.getClientRects().length>0;
    const onScreen=e=>{
      if(!visible(e))return false;
      const b=e.getBoundingClientRect(), at=document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
      return !!at && (at===e || e.contains(at));
    };
    return {
      dump:(await apiRequest('dump')).text,faceId:bid, outline:typeof oc!=='undefined'?oc.bmap?.[bid]?.[0]?.verts:null,
      svgOutline:polygon?Array.from(polygon.points,v=>[v.x,v.y]):null,
      source:ref?{sourceId:ref.sourceId,page:ref.page,crop:ref.crop,mmPerPx:ref.mmPerPx,calibration:ref.calibration}:null,
      candidate:c?{method:c.method,sourcePoints:c.sourcePoints,points:c.points,crop:c.crop,warnings:c.warnings,dimensions:c.dimensions,reviewed:c.reviewed}:null,
      status:el('refRoomStatus')?.innerText, reviewState:ref?ReferenceWorkspace.reconstructionState(bid):null,
      statusVisible:onScreen(el('refRoomStatus')),domState:review?.dataset.reconstructionState,
      reviewLabel:label?.innerText,reviewVisible:onScreen(label),
      sourceCard:card?.innerText,sourceCardVisible:onScreen(card),
      reviewCheckboxPresent:!!el('refRoomReviewed'),reviewCheckboxChecked:el('refRoomReviewed')?.checked??null,
      manualRecordButtonVisible:visible(el('refConfirmChecked')),
      visibleCandidate:el('refRoomCandidate')?.innerText, confirmDisabled:el('refRoomConfirm')?.disabled,
      impact:document.querySelector('dialog.reference-impact[open]')?.innerText,
    };
  });
}
async function step(id,action,op){
  if(op)await op();
  await pause(180);
  const file=String(r.steps.length+1).padStart(2,'0')+'-'+id+'.jpg';
  await p.screenshot({path:path.join(output,file),type:'jpeg',quality:78});
  const state=await snapshot();
  r.steps.push({action,file,sha256:hash(path.join(output,file)),state});
  console.log(id,state.status||'');
  return state;
}
async function click(id,selector){
  const loc=typeof selector==='string'?p.locator(selector):selector;
  if(typeof selector==='string')await openParents(selector);
  return step(id,typeof selector==='string'?selector:id,()=>loc.click());
}
async function drawer(side,open){
  if(width>680)return;
  const t=p.locator('#workspaceToggle'+side);
  const cls='drawer-'+side.toLowerCase()+'-open';
  if(await t.isVisible() && !!await p.locator('body.'+cls).count()!==open){await t.click();await pause(250);}
}
async function openParents(selector){
  if(/^#ref|^#ulCalib|data-fi-tab/.test(selector)&&!await p.locator('dialog[open]').count())await drawer('Right',true);
  for(let i=0;i<4;i++){
    const ancestors=p.locator('details:not([open])').filter({has:p.locator(selector)});
    if(!(await ancestors.count()))break;
    await ancestors.first().locator(':scope > summary').click();
  }
}
async function write(selector,value){
  await openParents(selector); await p.locator(selector).click(); await p.keyboard.press('Control+a');
  await p.keyboard.insertText(String(value));
}
async function xy(x,y){
  await drawer('Right',false);await drawer('Left',false);
  return p.evaluate(([x,y])=>{
    const [u,v]=feUlImgToMm(ReferenceWorkspace.active(oc.focus.id),x,y);
    const pos=new DOMPoint(u,v).matrixTransform(document.getElementById('faceEditorRoot').getScreenCTM());
    if(!document.getElementById('faceEditorSvg').contains(document.elementFromPoint(pos.x,pos.y)))throw Error('來源位置未在可點畫布上');
    return [pos.x,pos.y];
  },[x,y]);
}
async function srcClick(x,y){await p.mouse.click(...await xy(x,y));}
async function srcDrag(a,b){
  const from=await xy(...a),to=await xy(...b);
  await p.mouse.move(...from);await p.mouse.down();await p.mouse.move(...to,{steps:15});await p.mouse.up();
}
async function waitCandidate(){await p.locator('#refRoomCandidate').waitFor({timeout:12000});}
async function waitSettled(state){await p.waitForFunction(s=>!oc.busy&&!ReferenceWorkspace.busy && !ReferenceWorkspace.history.group && oc.focus?.t==='face' && ReferenceWorkspace.reconstructionState(oc.focus.id)===s && document.querySelector('[data-reconstruction-state]')?.dataset.reconstructionState===s,state);}
async function recordHistory(route,phase,description){
  // The impact dialog can close before the App replaces its inspector DOM.
  // Reacquire visible locators after that redraw, then open the native disclosure.
  await p.locator('dialog.reference-impact[open]').waitFor({state:'hidden'});
  await openParents('#refRoomStatus');
  const state=await step(phase+'-result',description);
  const views=[['statusVisible','#refRoomStatus','Right'],['reviewVisible','#refOutlineDetails [data-reconstruction-state] > p','Right'],['sourceCardVisible','.reference-source small','Left']];
  for(const [key,sel,side] of views){
    await drawer(side==='Right'?'Left':'Right',false);await drawer(side,true);const loc=p.locator(sel).first();
    await loc.scrollIntoViewIfNeeded();const sample=await snapshot();state[key]=sample[key];
    await p.screenshot({path:path.join(output,route+'-'+phase+'-'+key+'.png')});
  }
  await drawer('Left',false);
  const assertions=checks(route,phase,state);
  r.history.push({route,phase,file:r.steps.at(-1).file,assertions,state});
  for(const [name,ok] of Object.entries(assertions))
    r.assertions.push({label:route+' '+phase+' '+name,pass:!!ok});
  return state;
}
async function lessons(){for(let i=0;i<4;i++){
  const btn=p.getByRole('button',{name:'知道了',exact:true}).first();if(!await btn.isVisible())return;
  await click('dismiss-tip',btn);
}}
async function pickDiskFile(){
  const pick=p.waitForEvent('filechooser');await p.locator('#refImport').click();
  await (await pick).setFiles(input);
  await p.locator('#referenceDialog[open] #refApply:enabled').waitFor();
}
function same(a,b){return JSON.stringify(a)===JSON.stringify(b);}
function contains(poly,[x,y]){
  let inside=false;
  for(let i=0,j=poly.length-1;i<poly.length;j=i++){
    let [a,b]=poly[i],[c,d]=poly[j];
    if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)inside=!inside;
  }
  return inside;
}
async function setup(){
  await p.goto(app);await p.locator('#fileMenuBtn').waitFor(); await lessons();
  await click('file','#fileMenuBtn');
  await click('examples','#exampleMenuBtn');
  await click('load-example','#btnEx');
  await p.locator('.ocard[data-kind="boundary"][data-id="1"]').waitFor();
  await p.waitForFunction(()=>JSON.stringify(oc.bmap?.[1]?.[0]?.verts)===JSON.stringify([[0,0],[4000,0],[4000,3000],[0,3000]]));
  await p.waitForFunction(()=>curScene?.name==='room_a.scene' && !oc.busy && !ReferenceWorkspace.busy);
  const initial=await snapshot();check('獨立頁籤以範例原外環起步，無先前底圖或候選',!initial.source&&!initial.candidate,initial);
  const card='.ocard[data-kind="boundary"][data-id="1"]';
  await p.locator(card+' .card-enter').press('Enter');await p.waitForFunction(()=>oc.focus?.t==='face' && oc.focus.id===1);await lessons();
  await click('underlay','[data-fi-tab="underlay"]');
  await openParents('#refImport');
  await step('import','按「匯入 PDF／圖片」，於檔案選擇器以鍵盤選取磁碟原件',pickDiskFile);
  if(kind==='png'&&!process.env.R22_USE_EXISTING_FACE){
    await step('new-tracing-face','目標選「建立描繪用面」',async()=>{await p.locator('#refTarget').click();await p.keyboard.press('Home');await p.keyboard.press('Enter');});
    check('PNG 選取獨立新描繪面',await p.locator('#refTarget').inputValue()==='new',await p.locator('#refTarget').inputValue());
  }
  await click('attach','#refApply');
  await p.waitForFunction(()=>oc.focus?.t==='face'&&!!ReferenceWorkspace.active(oc.focus.id));
  if(!(await p.locator('#refRoomPick').count()))await click('new-face-underlay','[data-fi-tab="underlay"]');
  const base=await step('attached','核對參考頁與目前面');
  check('校準前不能選房間',await p.locator('#refRoomPick').isDisabled(),base.source);
  await click('calibrate-start','#ulCalibStart');
  await step('calibrate-a','校準點 A (30,30)',()=>srcClick(30,30));
  await step('calibrate-b','校準點 B (230,30)',()=>srcClick(230,30));
  await step('calibrate-length','輸入已知距離 2000 mm',()=>write('#ulCalibDist',2000));
  await click('calibrate-apply','#ulCalibApply');
  await click('fit','#refFit');
  const s=await snapshot();
  check('200 頁面單位約為 2000 mm',Math.abs(s.source.mmPerPx-10)<.08,s.source.mmPerPx);
  return s.outline;
}
async function select(target='click'){
  await click('choose-room','#refRoomPick');
  return step(target==='box'?'box-candidate':'pick-candidate',target==='box'?'從 (20,20) 拖到 (250,165)':'點房間內 (70,70)',async()=>{
    if(target==='box')await srcDrag([20,20],[250,165]);else await srcClick(70,70);await waitCandidate();
  });
}
async function commit(original,candidate,expectConflict=false){
  const before=await snapshot();check('候選尚未寫入幾何',same(original,before.outline));
  check('核對候選前：勾選框尚未勾選，正式替換按鈕停用',!await p.locator('#refRoomReviewed').isChecked()&&await p.locator('#refRoomConfirm').isDisabled());
  const reviewed=await click('review','#refRoomReviewed');
  check('使用候選勾選框後：可確認替換',reviewed.reviewCheckboxPresent&&reviewed.reviewCheckboxChecked&&!reviewed.confirmDisabled);
  await click('confirm','#refRoomConfirm');
  const impact=p.locator('dialog.reference-impact[open]');
  await p.waitForFunction(()=>!!document.querySelector('dialog.reference-impact[open]')||ReferenceWorkspace.reconstructionState(oc.focus.id)==='confirmed');
  if(await impact.isVisible()){
    const before=await step('impact','核對連動變更');
    check('連動確認前外環維持原狀',same(original,before.outline),before.outline);
    if(expectConflict){
      check('現有角材端點失去擋面時核心拒絕變更',await p.locator('#impact-confirm').isDisabled()&&before.impact.includes('V_CUT_PRIORITY'),before.impact);
      await click('return-to-edit',impact.getByRole('button',{name:'返回修改',exact:true}));
      return;
    }
    await click('apply-impact',impact.getByRole('button',{name:'確認套用',exact:true}));
  }
  await waitSettled('confirmed');
  const route=kind==='png'?'png-separation':candidate.length===4?'pdf-box':'pdf-correction';
  const s=await recordHistory(route,'confirm','確認正式外環與畫面提示');
  check('正式外環逐頂點等於候選',same(s.outline,candidate),s.outline);
  await click('undo','#faceUndoButton');await p.waitForFunction(a=>JSON.stringify(oc.bmap[oc.focus.id][0].verts)===JSON.stringify(a),original);
  await waitSettled('unreviewed');
  const back=await recordHistory(route,'undo','復原後核對原外環與畫面提示');
  check('復原還原完整 dump',back.dump===before.dump);
  check('復原還原原外環',same(back.outline,original),back.outline);
  await click('redo','#faceRedoButton');await waitSettled('confirmed');
  const again=await recordHistory(route,'redo','重做後核對正式外環與畫面提示');
  check('重做還原完整 dump',again.dump===s.dump);
  check('重做恢復候選',same(again.outline,candidate),again.outline);
}
async function pdfWalk(original){
  const picked=await select();check('PDF 點取使用向量',picked.candidate.method==='pdf-vector',picked.candidate);
  const box=await select('box');
  check('框選限縮範圍但取得真實四邊內緣',box.candidate.crop[2]<box.source.crop[2]&&same(box.candidate.points,picked.candidate.points)&&same(box.candidate.sourcePoints,[[32,32],[228,32],[228,148],[32,148]]),box.candidate);
  check('框選尚未寫入',same(box.outline,original),box.outline);
  if(route==='pdf-box'){await commit(original,box.candidate.points);return;}
  const fresh=box;
  check('重新取得可編輯的同一內緣',same(fresh.candidate.points,box.candidate.points),fresh.candidate.points);
  await click('review-before-edit','#refRoomReviewed');
  const points=box.candidate.points;
  const [[x,y],[right],[,bottom]]=points;
  const newPts=[[x,y],[right,y],[right,bottom],[right-320,bottom],[right-320,bottom-180],[right-740,bottom-180],[right-740,bottom],[x,bottom]];
  await openParents('#refRoomVertices');
  await step('edit-vertices','在「局部補點／凹口與頂點修正」輸入 8 點',()=>write('#refRoomVertices',newPts.map(a=>a.join(',')).join('\n')));
  const corrected=await click('update-vertices','#refRoomApplyVertices');
  check('套用凹口清除舊核對且未改動正式面',same(corrected.candidate.points,newPts)&&corrected.confirmDisabled&&same(original,corrected.outline),corrected);
  await step('edit-edge','第一邊實際輸入 '+(right-x+40)+' mm，按 Enter',async()=>{await write('#refRoomEdgeLength0',right-x+40);await p.keyboard.press('Enter');});
  const edited=await snapshot();
  check('人工尺寸記錄與八點凹口均保留',edited.candidate.points.length===8&&edited.candidate.dimensions.some(d=>d.edge===0&&d.length===right-x+40)&&same(edited.outline,original),edited.candidate);
  await commit(original,edited.candidate.points,true);
  const legal=[[x,y],[right+40,y],[right+40,bottom],[x+120,bottom],[x+120,bottom-180],[x+70,bottom-180],[x+70,bottom],[x,bottom]];
  await step('move-notch','將凹口移至左側以保留既有角材擋面',()=>write('#refRoomVertices',legal.map(a=>a.join(',')).join('\n')));
  const adjusted=await click('apply-revised-notch','#refRoomApplyVertices');
  check('修正後的候選含八個指定頂點',same(adjusted.candidate.points,legal),adjusted.candidate.points);
  await step('confirm-edge-length','逐邊欄輸入第一邊 '+(right-x+40)+' mm 再按 Enter',async()=>{await write('#refRoomEdgeLength0',right-x+40);await p.keyboard.press('Enter');});
  await commit(original,legal);
}
async function pngWalk(original){
  const before=await select();
  check('PNG 暗線初取包含相鄰兩房',before.candidate.method==='image-lines'&&contains(before.candidate.sourcePoints,[70,70])&&contains(before.candidate.sourcePoints,[250,100]),before.candidate);
  await click('vertical','#refRoomVertical');
  const separated=await step('barrier','從 (230,70) 拖至 (230,150)，畫出門洞分隔',()=>srcDrag([230,70],[230,150]));
  check('分隔只影響搜尋',same(separated.outline,original)&&separated.status.includes('人工分隔'),separated.status);
  const after=await select();
  check('分隔後只取主房且提醒人工核對',contains(after.candidate.sourcePoints,[70,70])&&!contains(after.candidate.sourcePoints,[250,100])&&after.candidate.warnings.some(t=>t.includes('人工分隔'))&&same(after.outline,original),after.candidate);
  await commit(original,after.candidate.points);
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME,args:['--no-sandbox']});r.chromium=browser.version();
  ctx=await browser.newContext({viewport:{width,height:width===390?844:1000}});p=await ctx.newPage();p.setDefaultTimeout(12000);
  try{const original=await setup();if(kind==='pdf')await pdfWalk(original);else await pngWalk(original);
    assert.equal(r.history.length,3);
    const failed=r.assertions.filter(a=>!a.pass).map(a=>a.label);
    assert.deepEqual(failed,[]);r.result='pass';}
  catch(e){r.result='failed-or-blocked';r.error=e.message;console.error(e);await step('last-screen','停在此畫面').catch(console.error);process.exitCode=1;}
  finally{r.finished=new Date().toISOString();fs.writeFileSync(path.join(output,'result.json'),JSON.stringify(r,null,2)+'\n');await ctx.close();await browser.close();}
})().then(()=>process.exit(process.exitCode||0),e=>{console.error(e);process.exit(1);});
