'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require(process.env.WITNESS_LIB);
const helpers = require(path.join(process.env.TESTED_ROOT, 'geometry-web/cdp_helpers.js'));
const out = process.env.OUT;
const rawPattern = /I24: 網格系統 (?:0|[1-9]\d*) 的 u、v 兩軸都設了相位差。同一份網格只能有一軸錯開（D10b）；請只保留一軸的 stagger/;

async function verify(width) {
  const S = await L.start({ viewport: { width, height: width === 390 ? 844 : 900 } });
  const page = S.p;
  const readDom = expression => page.evaluate(expression);
  const send = (method, params) => S.cdp.send(method, params);
  const click = (x,y) => L.clickAt(S,x,y);
  const sleep = ms => L.sleep(ms);
  let ctl;
  ctl = helpers.makeCtl({eval_:readDom,sleep,click},{
    scroll:'center',attempts:8,pollMs:80,settleMs:100,hitElement:true,
    before:async selector => {
      if (selector === '#btnQuickGrid') await helpers.openCreateObjectMenu(readDom,ctl)(selector);
    }
  });
  const key = helpers.makeKey({send,sleep},{afterMs:80});
  const fill = helpers.makeFill({ctl,key,send,sleep},{afterMs:80});
  const tag = 'r18-' + width;
  const rawRows = [];
  const pending = [];
  const observe = async response => {
    if (new URL(response.url()).pathname !== '/api') return;
    const json = await response.json();
    if (rawPattern.test(JSON.stringify(json))) rawRows.push(json);
  };
  page.on('response', response => pending.push(observe(response).catch(() => {})));
  try {
    await L.lesson(S);
    await L.newProject(S);
    await L.lesson(S);
    await ctl(width === 390 ? '#btnQuickGrid' : '#btnNewGridSystem');
    await page.waitForFunction(() => document.querySelector('#infiniteGridWorkspace')?.open && !document.querySelector('#igName').disabled);
    await fill('#igName', 'R18 雙軸相位差 ' + width);
    await fill('#igUStep', '600');
    await fill('#igVStep', '600');
    for (const [axis, field, value] of [['u','#igUStagger','400'],['v','#igVStagger','300']]) {
      await ctl('[data-ig-add-stagger="' + axis + '"]');
      await fill(field, value);
    }
    await key('Tab','Tab',9);
    assert.deepEqual(await page.locator('#igUStagger, #igVStagger').evaluateAll(nodes => nodes.map(e => e.value)), ['400','300']);
    await ctl('#igSaveSource');
    const dialog = page.locator('.reference-impact[open]');
    await dialog.waitFor();
    await page.waitForFunction(() => /I24|兩軸/.test(document.querySelector('.reference-impact[open]')?.textContent));
    const read = () => dialog.evaluate(d => ({
      primary:d.querySelector('[data-refusal-code="STAGGER_TWO_AXES"]')?.textContent ?? '',
      raw:d.querySelector('.impact-diagnostic code')?.textContent ?? '',
      details:d.querySelector('.impact-diagnostic')?.open ?? null,
      disabled:d.querySelector('#impact-confirm')?.disabled,
      cancel:d.querySelector('#impact-cancel')?.textContent,
      text:d.innerText
    }));
    const initial = await read();
    await L.shot(S, tag + '-refusal');
    if (await dialog.locator('.impact-diagnostic summary').count()) {
      await ctl('.reference-impact[open] .impact-diagnostic summary');
      await L.shot(S, tag + '-raw');
    }
    const expanded = await read();
    await Promise.all(pending);
    fs.writeFileSync(path.join(out, tag + '.json'), JSON.stringify({width, initial, expanded, rawRows}, null, 2));
    assert.equal(initial.disabled, true);
    assert.equal(initial.cancel, '返回修改');
    assert.ok(rawRows.length, '缺少原生 /api 回應');
    const native = JSON.stringify(rawRows).match(rawPattern)[0];
    assert.ok((expanded.raw + expanded.text).includes(native), '畫面與原生拒絕逐字相符');
    if (process.env.MODE === 'before') {
      assert.equal(initial.primary, '');
      assert.ok(initial.text.includes(native), '修前顯示核心原文');
    } else {
      assert.equal(initial.details, false);
      assert.match(initial.primary, /位置：網格系統 \d+／u、v 軸相位差/);
      assert.match(initial.primary, /原因：這次編輯讓 u、v 兩軸同時設了相位差/);
      assert.match(initial.primary, /修改：返回網格設定，只保留一軸的相位差/);
      assert.equal(expanded.details, true);
    }
    console.log('PASS R18 refusal and native bytes', width, process.env.MODE);
  } catch (e) {
    await L.shot(S, tag + '-error').catch(() => {});
    throw e;
  } finally { await S.b.close(); }
}

(async () => {
  let bad = false;
  const widths = process.env.R18_NARROW_ONLY === '1' ? [390] : [1400, 390];
  for (const width of widths) {
    try { await verify(width); } catch (e) { bad = true; console.error(e.stack); }
  }
  if (bad) process.exitCode = 1;
})();
