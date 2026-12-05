'use strict';

module.exports = async function ({ L, S, width, check, snap, enterSourceFace }) {
  const page = S.p;
  async function drawer(side) {
    if (width !== 390 || await page.evaluate(side => document.body.classList.contains('drawer-' + side + '-open'), side)) return;
    const selector = side === 'right' ? '#workspaceToggleRight' : '#workspaceToggleLeft';
    const move = await page.$eval(selector, button => {
      const strip = button.closest('.object-workspace-actions');
      if (!strip || strip.scrollWidth <= strip.clientWidth) return null;
      const outer=strip.getBoundingClientRect(), r=button.getBoundingClientRect();
      const dx=r.right>outer.right?Math.ceil(r.right-outer.right)+4:r.left<outer.left?Math.floor(r.left-outer.left)-4:0;
      return dx ? {x:outer.left+12,y:outer.top+outer.height/2,deltaX:dx} : null;
    });
    if (move) {
      await S.cdp.send('Input.dispatchMouseEvent', {type:'mouseWheel',...move,deltaY:0});
      await L.sleep(400);
    }
    await L.click(S, selector);
    await page.waitForFunction(side=>document.body.classList.contains('drawer-'+side+'-open'),side);
  }
  function schedule() {
    return page.evaluate(()=>({
      scope:document.querySelector('#timberScheduleScope').value,
      status:document.querySelector('#timberScheduleStatus').textContent,
      rows:[...document.querySelectorAll('#faceTimberSchedule .timber-schedule-row')].map(row=>({
        id:row.dataset.timberId, surface:row.dataset.scheduleSurface, label:row.querySelector('.timber-schedule-pick strong').textContent
      }))
    }));
  }
  const directOnly=s=>s.scope==='surface' && s.rows.length===0 && s.status.includes('承載面 1 · 0 支正式角材');
  const derived=r=>r.surface==='2' && r.label.includes('面 1 的鋪排（承載面 2）');
  await enterSourceFace();
  await drawer('right');
  await L.click(S,'[data-fi-tab="components"]');
  await L.click(S,'[data-component-tab="timber"]');
  const before=await L.checkpoint(S), initial=await schedule(), ids=initial.rows.map(r=>r.id);
  check('V533_09_SOURCE_HAS_15_DERIVED_ROWS', initial.scope==='source' && new Set(ids).size===15 && initial.rows.every(derived),initial);
  await L.pick(S,'#timberScheduleScope','surface');
  const direct=await schedule();
  check('V533_09_EXPLICIT_DIRECT_SCOPE_STAYS_EMPTY',directOnly(direct),direct);
  await snap('01-explicit-direct-scope');
  await drawer('left');
  const link=await L.byText(S,'#faceLayerList .fl-empty',/面 1 的鋪排承載面上有 15 支角材 · 前往角材/);
  if (!link) throw Error('V533_09_MISSING_DERIVED_LINK');
  const point=await L.reveal(S,link.sel,link.nth);
  if (!point) throw Error('V533_09_DERIVED_LINK_OBSCURED');
  const label=await page.evaluate(({x,y})=>document.elementFromPoint(x,y)?.closest('#faceLayerList .fl-empty')?.textContent,point);
  check('V533_09_15_LINK_IS_REACHABLE',/15 支角材 · 前往角材/.test(label),{label});
  await snap('02-visible-derived-link');
  await L.clickAt(S,point.x,point.y);
  if(width===390)await page.waitForFunction(()=>document.body.classList.contains('drawer-right-open'));
  const reached=await schedule();
  check('V533_09_DIRECT_SCOPE_DERIVED_LINK_REACHES_15',reached.scope==='source' && reached.status.includes('15 支正式角材') &&
    JSON.stringify(reached.rows.map(r=>r.id))===JSON.stringify(ids) && reached.rows.every(derived),reached);
  await L.reveal(S,'#timberScheduleScope');
  await snap('03-after-derived-link');
  if(reached.scope!=='surface')await L.pick(S,'#timberScheduleScope','surface');
  const restored=await schedule(), after=await L.checkpoint(S);
  check('V533_09_DIRECT_SCOPE_REMAINS_AVAILABLE',directOnly(restored),restored);
  check('V533_09_FILTER_NAVIGATION_PRESERVES_SCENE_HISTORY',L.same(before,after),{before:L.strip(before),after:L.strip(after)});
};
