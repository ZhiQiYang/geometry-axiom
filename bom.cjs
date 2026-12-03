// #550 第 4 線。用 #547 的 flow-B 冷開檔（已存原材與鋸縫）。
module.exports = async function ({ L, S, width, mode, check, snap, enterSourceFace }) {
  await enterSourceFace();
  const components = '[data-fi-tab="components"]';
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
  if (!await L.visible(S, components)) await clickToolbar('#workspaceToggleRight');
  await L.click(S, components);
  await L.click(S, '[data-component-tab="timber"]');
  const page = S.p;
  async function download(selector, name) {
    const [file] = await Promise.all([page.waitForEvent('download'), L.click(S,selector)]);
    const saved = require('node:path').join(process.env.OUT,name);
    await file.saveAs(saved);
    check('DOWNLOAD_' + name, !(await file.failure()), {name,suggested:file.suggestedFilename()});
  }
  const scene = await L.checkpoint(S);
  const title = '#timberScheduleCutting';
  const hit = selector => page.evaluate(sel => {
    const el = document.querySelector(sel);
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
  }, selector);
  const entry = await hit(title);
  await snap('07-timber-entry');
  check('V533_07_VISIBLE_PURCHASE_ACTION', mode === 'before' ? !entry : entry, { entry });
  const label = await L.text(S, '#timberScheduleCSV');
  const rows = await page.locator('#faceTimberSchedule .timber-schedule-pick strong').allTextContents();
  const layers = await L.text(S, '#faceLayerList');
  const sourceMessage = (layers || '').includes('面 1 的鋪排承載面上有 15 支角材');
  const lineage = rows.length === 15 && rows.every(row => row.includes('面 1 的鋪排（承載面 2）'));
  const firstRow = '#faceTimberSchedule .timber-schedule-pick strong';
  await L.reveal(S, firstRow);
  await snap('08-09-schedule');
  check('V533_09_FIRST_ROW_HIT', await hit(firstRow), { text:rows[0] });
  check('V533_09_DERIVED_TIMBER_SOURCE', rows.length === 15 && (mode === 'before'
    ? !lineage && layers.includes('沒有直屬角材')
    : lineage && sourceMessage), { rows, layers });
  if (entry) {
    await L.click(S, title);
  } else {
    // 舊選單是動作，選到 cutting 就重設排序，不能用預期值持續不變的 L.pick。
    const menu = '#timberScheduleOrder';
    const index = await page.$eval(menu, select => [...select.options].findIndex(option => option.value === 'cutting'));
    if (index < 0) throw Error('V533_07_MISSING_LEGACY_ACTION');
    const key = async (name, vk) => {
      for (const type of ['keyDown', 'keyUp'])
        await S.cdp.send('Input.dispatchKeyEvent', { type, key:name, code:name, windowsVirtualKeyCode:vk });
    };
    await L.click(S, menu, { wait:100 });
    await key('Home', 36);
    for (let i=0; i<index; i++) await key('ArrowDown', 40);
    await key('Enter', 13);
  }
  await page.waitForSelector('#cuttingDialog[open]');
  const purchaseLabel = await L.text(S, '#cuttingExport');
  check('V533_08_DISTINCT_EXPORTS', mode === 'before' ? label === purchaseLabel :
    label.includes('角材料單') && purchaseLabel.includes('採購裁切表') && label !== purchaseLabel,
    { label, purchaseLabel });
  await L.click(S, '#cuttingCalculate');
  await page.waitForFunction(() => document.querySelector('#cuttingPlan h3')?.textContent.includes('新料需購入 6 支'));
  const resultVisible = await hit('#cuttingPlan h3');
  await snap('10-calculated-result');
  // 第 10 項的舊缺陷只在 390 被回報；兩寬都記錄第一次算完當下的命中測試。
  check('V533_10_RESULT_IN_VIEW', width > 680 || (mode === 'before' ? !resultVisible : resultVisible),
    { width, resultVisible, heading: await L.text(S, '#cuttingPlan h3') });
  check('V533_07_10_SCENE_UNCHANGED', L.same(scene, await L.checkpoint(S)), { sceneSha: scene.sceneSha });
  await L.reveal(S, '#cuttingExport');
  check('V533_08_PURCHASE_EXPORT_IN_VIEW', await hit('#cuttingExport'), { purchaseLabel });
  await snap('08-purchase-export');
  if (mode === 'after') await download('#cuttingExport','purchase.csv');
  await L.click(S, '#cuttingDialog .cutting-heading button');
  await L.reveal(S, '#timberScheduleCSV');
  check('V533_08_TIMBER_EXPORT_IN_VIEW', await hit('#timberScheduleCSV'), { label });
  await snap('08-timber-export');
  if (mode === 'after') await download('#timberScheduleCSV','timber.csv');
  if (width===390 && await page.locator('#workspaceToggleLeft').getAttribute('aria-expanded')!=='true')
    await clickToolbar('#workspaceToggleLeft');
  const empty=await L.byText(S,'#faceLayerList .fl-empty',mode==='before' ? /沒有直屬角材/ : /面 1 的鋪排承載面上有 15 支角材/);
  if (!empty) throw Error('V533_09_EXPECT_SOURCE_MESSAGE');
  const r=await L.reveal(S,empty.sel,empty.nth);
  const target=r && await page.evaluate(([x,y])=>document.elementFromPoint(x,y)?.closest('.fl-empty')?.textContent,[r.x,r.y]);
  check('V533_09_LEFT_MESSAGE_HIT',typeof target==='string' && (mode==='before' ? target.includes('沒有直屬角材') : target.includes('面 1 的鋪排承載面上有 15 支角材')), {target});
  await snap('09-source-face-layer');
};
