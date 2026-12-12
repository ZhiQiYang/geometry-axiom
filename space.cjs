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
  if (group !== 'space11') {
    if (!await page.$eval('#smTimberSettings',el=>el.open)) await L.click(S,'#smTimberSettings > summary');
    await L.reveal(S,'#smTimberCount');
    await snap('12-space-source-timbers');
    const candidates=await page.evaluate(()=>({
      count: Number(document.querySelector('#smTimberCount').textContent),
      disabled: document.querySelector('#smIncludeTimbers').disabled,
      empty: !document.querySelector('#smTimberEmpty').hidden,
      rows: [...document.querySelectorAll('#smTimberCandidates [data-sm-timber]')].map(el=>[el.dataset.smTimber,el.textContent])
    }));
    check('V533_12_DERIVED_TIMBER_CANDIDATES',mode==='before'
      ? candidates.count===0 && candidates.disabled && candidates.empty
      : candidates.count===15 && new Set(candidates.rows.map(x=>x[0])).size===15 && candidates.rows.every(x=>x[1].includes('放置面 #2')) && !candidates.disabled && !candidates.empty,candidates);
    const savedAfter=await page.evaluate(()=>JSON.stringify(ReferenceWorkspace.getSpaceModels()));
    const saved=JSON.parse(savedAfter);
    check('V533_12_SAVED_MODEL_UNCHANGED',savedBefore===savedAfter && saved.length===1 && !(saved[0].input?.timbers?.length),{modelId:saved[0]?.id,savedTimbers:saved[0]?.input?.timbers?.length || 0});
    if (candidates.count===15) {
      const row=page.locator('#smTimberCandidates li').first().locator('span');
      await row.hover({timeout:10000});
      const hit=await row.evaluate(el=>{const r=el.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('[data-sm-timber]')?.textContent;});
      check('V533_12_REAL_HOST_ROW_IN_VIEW',typeof hit==='string' && hit.includes('放置面 #2'),{hit});
      await snap('12-real-host-first-row');
    }
  }
  if (group === 'space12') return;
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
  const before=await L.checkpoint(S);
  const record=await page.evaluate(()=>JSON.stringify(ReferenceWorkspace.getSpaceModels()));
  const id=await control.getAttribute('data-sm-finish-face');
  await L.click(S,'#smGeneratedFaces [data-sm-finish-face="'+id+'"]');
  const copy='[data-sm-finish-copy]:not(:disabled)';
  await page.waitForSelector(copy);
  check('V533_11_SELECT_ZERO_WRITE',L.same(before,await L.checkpoint(S)),{id});
  await L.click(S,copy);
  await page.waitForSelector('[data-pf-status="editing"]');
  const after=await L.checkpoint(S);
  const state=await page.evaluate(()=>({id:oc.focus?.id,kind:oc.focus?.t,model:JSON.stringify(ReferenceWorkspace.getSpaceModels())}));
  check('V533_11_COPY_ENTERS_FINISH',state.kind==='face' && Number.isInteger(state.id) && state.id!==1 && state.id!==2 &&
    state.model===record && after.undo===before.undo+1 && after.sceneSha!==before.sceneSha,{id:state.id,undo:[before.undo,after.undo]});
  await snap('11-finish-on-independent-copy');
};
