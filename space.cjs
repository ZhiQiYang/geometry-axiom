'use strict';
module.exports = async function ({L,S,mode,group,check,snap,enterSourceFace}) {
  await enterSourceFace();
  const page=S.p;
  const savedBefore=await page.evaluate(()=>JSON.stringify(ReferenceWorkspace.getSpaceModels()));
  async function clickToolbar(selector) {
    const move = await S.p.evaluate(sel => {
      const button = document.querySelector(sel), strip = button?.closest('.object-workspace-actions');
      if (!strip || strip.scrollWidth <= strip.clientWidth) return null;
      const view = strip.getBoundingClientRect(), r = button.getBoundingClientRect();
      const deltaX = r.right > view.right ? Math.ceil(r.right - view.right) + 4 :
        r.left < view.left ? Math.floor(r.left - view.left) - 4 : 0;
      return deltaX ? {x:view.left + 12,y:view.top + view.height / 2,deltaX} : null;
    }, selector);
    if (move) {
      await S.cdp.send('Input.dispatchMouseEvent',{type:'mouseWheel',...move,deltaY:0});
      await L.sleep(400);
    }
    const r = await L.reveal(S,selector);
    const hit = r && await S.p.evaluate(([sel,x,y])=>document.querySelector(sel).contains(document.elementFromPoint(x,y)),[selector,r.x,r.y]);
    if (!hit) throw Error('工具列按鈕未命中 ' + selector);
    await L.clickAt(S,r.x,r.y);
    await L.sleep(800);
  }
  if (!await L.visible(S,'[data-fi-tab="prop"]')) await clickToolbar('#workspaceToggleRight');
  await L.click(S,'[data-fi-tab="prop"]');
  await L.click(S,'[data-fp-build]');
  await page.waitForFunction(()=>document.querySelector('#smLibrary')?.closest('dialog')?.open);
  if (await L.visible(S,'#smConfirmProjection') && await page.locator('#smConfirmProjection').isEnabled())
    await L.click(S,'#smConfirmProjection');
  if (await L.visible(S,'#smTabSetup')) await L.click(S,'#smTabSetup');
  await L.click(S,'#smLibrary');
  await L.click(S,'#smLibraryList [data-sm-open-model]');
  if (await L.visible(S,'#smTabSetup')) await L.click(S,'#smTabSetup');
  if (!await page.$eval('#smReviewFaces',el=>el.open)) await L.click(S,'#smReviewFaces > summary');
  const top=page.locator('#smGeneratedFaces li').filter({hasText:'頂面'});
  if (await top.count()!==1) throw Error('保存模型的頂面無法唯一定位');
  const row=await top.textContent();
  const control=top.locator('[data-sm-finish-face]');
  const hasControl=await control.count()===1;
  const label=top.locator('strong');
  await label.hover({timeout:10000});
  const visibleRow=await label.evaluate(el=>{
    const r=el.getBoundingClientRect();
    return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('#smGeneratedFaces li')?.textContent;
  });
  check('V533_11_SAVED_CEILING_ROW_IN_VIEW',typeof visibleRow==='string' && visibleRow.includes('頂面'),{visibleRow});
  await snap('11-saved-ceiling-list');
  check('V533_11_SAVED_CEILING_ENTRY',mode==='before' ? !hasControl : hasControl,{row});
  if (mode==='before' || !hasControl) return;
  const assert = require('node:assert/strict');
  const eq = require('node:util').isDeepStrictEqual;
  const hash = s => require('node:crypto').createHash('sha256').update(s).digest('hex');
  const must = (name,ok,observation) => {check('D41A_'+name,!!ok,observation);assert.ok(ok,name);};
  const text = sel => page.locator(sel).innerText({timeout:6000});
  const click = async sel => {await page.locator(sel).click({timeout:13000});await L.sleep(350);};
  const current = () => page.evaluate(() => {
    const R=ReferenceWorkspace;
    return {project:R.getProjectState().id,models:JSON.stringify(R.getSpaceModels()),
      attachment:R.readFeatureAttachment(GeometrySpaceFinishProvenance.KIND)};
  });
  const before=await L.checkpoint(S), first=await current();
  const original=JSON.parse(first.models)[0];
  const id=Number(await control.getAttribute('data-sm-finish-face'));
  const pane='#smFinishFaceSource', field=k=>'[data-sm-sfc="'+k+'"]';
  const preview='[data-sm-finish-preview]', confirm='[data-sm-finish-confirm]', cancel='[data-sm-finish-cancel]';
  const getReply = path => page.waitForResponse(r=>new URL(r.url()).pathname===path && r.request().method()==='POST',{timeout:30000});
  const ready = async selector=>page.locator(selector).waitFor({state:'visible',timeout:24000});
  const zero = async key=>{
    const cp=await L.checkpoint(S);
    must(key,L.same(cp,before)&&eq(await current(),first),{before:L.strip(before),now:L.strip(cp),models:hash(first.models)});
  };
  must('SAVED_VERSION',first.models===savedBefore && original?.input?.mode==='plan' && !!first.project &&
    id>0 && row.includes('實際邊界') && row.includes('完成面與鋪排') && await control.isEnabled(),
    {id,model:original?.id,project:first.project,modelHash:hash(first.models),row});
  const read = async ()=>{
    const [rsp]=await Promise.all([getReply('/space-finish-copy/read'),control.click({timeout:12000})]);
    const r=await rsp.json();
    if(!r.ok)throw Error('讀取拒絕 '+JSON.stringify(r.diagnostics||r.error));
    await ready(field('name'));
    return r;
  };
  const loaded=await read(), src=loaded.source, frame=src.frame;
  const summary=await text(pane+' .sm-source-summary');
  const loops=[src.region.outline,...src.region.holes];
  const fmt=f=>'原點 '+f.origin.join('、')+' mm；U '+f.U+'、V '+f.V+'、N '+f.N;
  const digests=[src.inputSha256,src.resultSha256,src.sourceSha256];
  const sourceView=await page.locator('[data-sm-sfc-fixity]').evaluateAll(es=>es.map(e=>[e.dataset.smSfcFixity,e.value,e.closest('label').querySelector('small').textContent]));
  const expectedEdges=loops.flatMap((l,i)=>l.map((v,j)=>[i+':'+j,'',v.join(',')+'→'+l[(j+1)%l.length].join(',')]));
  const blanks=await page.locator('[data-sm-sfc]').evaluateAll(es=>es.map(e=>[e.dataset.smSfc,e.value]));
  const obstacleView=await page.locator('[data-sm-sfc-obstacle]').evaluateAll(es=>es.map(e=>[e.dataset.smSfcObstacle,e.checked]));
  await page.locator(pane+' .sm-source-summary').scrollIntoViewIfNeeded();
  await snap('11-d41a-rebuilt-source');
  must('REBUILT_SOURCE',loaded.native?.capability==='saved-space-finish-copy/1' && loaded.native.declared &&
    src.modelId===original.id && src.faceKey.kind==='generated-face' && src.faceKey.placementId===id &&
    src.purpose==='boundary' && summary.includes('頂面') && summary.includes(fmt(frame)) &&
    digests.every(x=>/^[a-f0-9]{64}$/.test(x)) && digests.slice(0,2).every(x=>summary.includes(x.slice(0,12))) &&
    summary.includes('使用朝向 '+(src.orientation===-1?'−1':'+1')) && summary.includes('實際邊界') &&
    expectedEdges.length>=3 && eq(sourceView,expectedEdges),{summary,src,sourceView});
  must('EMPTY_CHOICES',eq(blanks,[['name',''],['kind',''],['side',''],['retreat','']]) &&
    obstacleView.every(x=>!x[1]) && await page.locator(confirm).isDisabled(),{blanks,obstacleView});
  await zero('SELECT_ZERO_WRITE');
  const name='頂面取值V533', side=1,d=30;
  const target={...frame,origin:frame.origin.map((n,i)=>n-(frame.N.endsWith('XYZ'[i])?(frame.N[0]==='+'?1:-1)*d:0))};
  const setup = async (negative)=>{
    await L.fill(S,field('name'),name);
    await L.pick(S,field('kind'),'room_plan');
    await L.pick(S,field('side'),String(side));
    for(const [edge] of expectedEdges)await L.pick(S,'[data-sm-sfc-fixity="'+edge+'"]','FIXED');
    if(negative){
      await click(preview);
      const why=await text(pane+' .sm-missing');
      must('NO_RETREAT_NO_CONFIRM',why.includes('退縮距離') && await page.locator(confirm).isDisabled() &&
        await page.locator('[data-sm-sfc-preview]').count()===0,{why});
      await snap('11-d41a-missing-distance');
      await zero('REFUSAL_ZERO_WRITE');
    }
    await L.fill(S,field('retreat'),String(d));
    const [rsp]=await Promise.all([getReply('/space-finish-copy/preview'),click(preview)]);
    const result=await rsp.json();
    if(!result.ok || !result.preview?.valid)throw Error('預覽拒絕 '+JSON.stringify(result.diagnostics||result.preview?.violations||result.error));
    await ready('[data-sm-sfc-preview]');
    const p=result.preview, c=p.created, v=p.provenance;
    const actual=await text('[data-sm-sfc-preview]');
    const boundary=c.boundary,placement=c.placement,finish=c.finishSurface;
    const entered=rsp.request().postDataJSON(), choice=entered.target;
    const unique=String(negative?'CANCEL':'COMMIT');
    await page.locator('[data-sm-sfc-preview]').scrollIntoViewIfNeeded();
    await snap('11-d41a-preview-'+unique.toLowerCase());
    must('PREVIEW_'+unique,p.valid && p.capability==='saved-space-finish-copy/1' && Number.isInteger(p.token) &&
      p.token>0 && eq(entered.faceKey,src.faceKey) && entered.record.id===original.id && entered.expectedRevision===loaded.native.revision &&
      eq(entered.record,original) && choice.structureSide===side && choice.retreat===d && choice.name===name &&
      choice.kind==='room_plan' && eq(choice.obstacles,[]) && eq(p.targetFrame,target) && eq(p.sourceFrame,frame) &&
      eq(placement.frame,target) && eq(finish.frame,target) && placement.boundaryId===boundary.id &&
      finish.boundaryId===boundary.id && boundary.kind===choice.kind && finish.name===name && finish.structureSide===side &&
      eq(finish.obstacles,[]) && eq([boundary.outline,...boundary.holes],loops.map(vertices=>({vertices,fixity:vertices.map(()=>'FIXED')}))) &&
      v.modelId===src.modelId && eq(v.faceKey,src.faceKey) && v.retreat===d && v.structureSide===side &&
      eq(v.sourceFrame,frame) && eq(v.targetFrame,target) &&
      eq([v.inputSha256,v.resultSha256,v.sourceSha256],digests) && v.targets.length===3 &&
      v.targets.every((t,i)=>t.type===['boundary','placement','finish-surface'][i] && t.id===[boundary.id,placement.id,finish.id][i] &&
        /^[a-f0-9]{64}$/.test(t.definitionSha256)) &&
      actual.includes(fmt(frame)) && actual.includes(fmt(target)) && actual.includes('退縮 30 mm') &&
      actual.includes('不隨模型變動') && await page.locator(confirm).isEnabled(),
      {actual,choice,created:c,provenance:v,revision:entered.expectedRevision});
    await zero('PREVIEW_ZERO_WRITE_'+unique);
    return p;
  };
  const abandoned=await setup(true);
  await click(cancel);
  await page.locator(field('name')).waitFor({state:'detached',timeout:10000});
  await zero('CANCEL_ZERO_WRITE');
  const fresh=await read();
  must('RESELECT_VERSION',eq(fresh.source,src) && fresh.native.revision===loaded.native.revision,{id,revision:fresh.native.revision});
  const chosen=await setup(false);
  const {boundary,placement,finishSurface:finish}=chosen.created;
  const receiptPromise=page.waitForResponse(r=>r.request().method()==='POST' &&
    (r.request().postData()||'').includes('space-finish-copy-confirm'),{timeout:30000});
  const [confirmation]=await Promise.all([receiptPromise,click(confirm)]);
  const result=await confirmation.json();
  must('CONFIRM_SAME_CANDIDATE',chosen.token!==abandoned.token && result.ok && result.history_changed===true &&
    String(result.transaction_id)===String(chosen.token) && eq(result.provenance,chosen.provenance),
    {ok:result.ok,changed:result.history_changed,same:String(result.transaction_id)===String(chosen.token),provenance:result.provenance});
  await ready('[data-pf-status="editing"]');
  const after=await L.checkpoint(S),done=await current();
  const v=chosen.provenance, records=done.attachment?.records||[], rec=records.at(-1);
  const changes=after.scene.split(/\r?\n/).filter(s=>s && !before.scene.split(/\r?\n/).includes(s));
  const shape=await L.q(S,'boundary '+boundary.id);
  const finishRead=await L.q(S,'panel-fill-read');
  const nativeFinish=finishRead.state.finishSurfaces.find(f=>f.id===finish.id);
  must('ONE_STEP_DEFINITIONS',after.undo===before.undo+1 && after.redo===0 && after.sceneSha!==before.sceneSha &&
    done.models===first.models && done.project===first.project && records.length===(first.attachment?.records?.length||0)+1 &&
    rec?.projectScope===first.project && Object.keys(v).every(k=>eq(v[k],rec[k])) &&
    eq(shape.loops.map(l=>l.verts),loops) && eq(nativeFinish.frame,target) && nativeFinish.boundaryId===boundary.id &&
    nativeFinish.name===name && nativeFinish.structureSide===side &&
    changes.length===3 && after.lines===before.lines+3 && before.scene.split(/\r?\n/).every(l=>after.scene.split(/\r?\n/).includes(l)) &&
    changes.some(l=>l.startsWith('boundary '+boundary.id+' ')) &&
    changes.some(l=>l.startsWith('placement '+placement.id+' on boundary '+boundary.id+' origin '+target.origin.join(' ')+' ')) &&
    changes.some(l=>l.startsWith('finish-surface '+finish.id+' on boundary '+boundary.id+' origin '+target.origin.join(' ')+' ')),
    {before:L.strip(before),after:L.strip(after),changes,model:hash(done.models),record:rec,nativeFinish});
  const form=async()=>page.evaluate(()=>{
    const fields=Object.fromEntries([...document.querySelectorAll('[data-pf-field]')].map(x=>[x.dataset.pfField,x.value]));
    const history=document.querySelector('[data-pf-sfc-provenance]');
    return {id:oc.focus?.id,kind:oc.focus?.t,fields,history:history?.textContent,editable:!!history?.querySelector('input,button,select,textarea,a')};
  });
  const f=await form();
  must('OPEN_FINISH',f.id===boundary.id && f.kind==='face' && f.fields.selectFinish===String(finish.id) &&
    f.fields.name===name && f.fields.side===String(side) && ['U','V','N'].every(k=>f.fields[k]===target[k]) &&
    target.origin.every((x,i)=>String(x)===f.fields['origin.'+i]),f);
  await snap('11-d41a-finish-editor');
  const history='[data-pf-sfc-provenance]';
  await page.locator(history).scrollIntoViewIfNeeded();
  const disclosure=page.locator(history+' summary');
  if(await disclosure.count() && !await disclosure.first().evaluate(e=>e.closest('details').open))await disclosure.first().click();
  await snap('11-d41a-readonly-history');
  const visible=await text(history);
  must('READONLY_EXPLANATION',!f.editable && ['取值說明（歷史，唯讀）',fmt(frame),fmt(target),'退縮 30 mm','不隨模型變動',
    '生成面 #'+id,src.inputSha256.slice(0,12),src.resultSha256.slice(0,12)].every(x=>visible.includes(x)),{visible});
  if(!await page.locator('.pf-source-preparation').evaluate(e=>e.open))await click('.pf-source-preparation > summary');
  await click('[data-pf-action="sources"]');
  await ready('#ewClose');
  await L.lesson(S);
  await snap('11-d41a-materials');
  await click('#ewClose');
  await ready('[data-pf-status="editing"]');
  const back=await form();
  const returned=await L.checkpoint(S);
  must('RETURN_SAME_FINISH',back.id===f.id && back.kind===f.kind && back.fields.selectFinish===f.fields.selectFinish &&
    back.fields.name===name && back.history===f.history && L.same(after,returned) && eq(done,await current()),{back,returned:L.strip(returned)});
  await snap('11-d41a-return');
};
