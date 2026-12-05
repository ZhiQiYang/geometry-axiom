// R06 第 2 段：面內工具能否直接放到衍生宿主。只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1800)); };
const shot = (p, n) => L.shot(p, O, 'R06f-' + n);
const opts = (p, sel) => p.$$eval(sel + ' option', os => os.map(o => o.value + ' | ' + o.text)).catch(() => null);
const vis = p => p.$$eval('#faceInspector input, #faceInspector select, #faceInspector button', es => es.filter(e => e.offsetParent).map(e => e.id || e.textContent.trim().slice(0, 16))).catch(() => null);
(async () => {
  const { b, p, errs, version } = await L.start(); R.browser = version;
  await L.newProject(p); await L.openProject(p, O + '/r06-host.gcanvas');
  const cp0 = await U.checkpoint(p, L);
  step('cards', { cards: await p.$$eval('.ocard', es => es.map(e => e.dataset.kind + '#' + e.dataset.id + ' | ' + e.querySelector('.card-enter')?.getAttribute('aria-label') + ' | ' + e.textContent.replace(/\s+/g, ' ').trim().slice(0, 50))), surfacesInScene: cp0.scene.split('\n').filter(l => /^(placement|boundary|surface|derived)/.test(l)) });
  // 1 點衍生宿主卡片（承載面 2）
  const card = p.locator('.ocard[data-kind="placement"][data-id="2"]'); const bb = await card.boundingBox();
  await p.mouse.click(bb.x + 20, bb.y + 20); await p.waitForTimeout(800);
  const insp = await p.evaluate(() => { const a = document.querySelector('aside.sidebar-right'); return a ? a.innerText.replace(/\n{2,}/g, '\n').slice(0, 1500) : null; });
  const inspButtons = await p.$$eval('aside.sidebar-right button', es => es.filter(e => e.offsetParent).map(e => (e.id || '-') + ':' + e.textContent.trim().slice(0, 24)));
  const enterBtn = await p.$eval('#inspEnter', e => ({ disabled: e.disabled, title: e.title, text: e.textContent.trim() })).catch(() => null);
  step('derived-card-selected', { inspector: insp, inspButtons, enterBtn });
  await shot(p, '02-derived-card-inspector');
  await p.click('#inspEnter', { force: true, timeout: 3000 }).catch(e => step('inspEnter-click', { e: String(e).slice(0, 160) })); await p.waitForTimeout(1000);
  step('after-inspEnter', { faceWorkspace: await L.visible(p, '#faceEditorSvg'), back: await L.visible(p, '#workspaceBackButton') });
  // 卡片上的「檢查 ›」：用鍵盤（Tab 焦點在卡片動作上時按 Enter）不可靠，改為雙擊卡片本體
  await p.mouse.dblclick(bb.x + 20, bb.y + 20); await p.waitForTimeout(1500);
  const afterDbl = { focusTitle: await p.evaluate(() => document.querySelector('#faceEditorSvg') && document.querySelector('#faceEditorSvg').getBoundingClientRect().width > 0), workspaceBack: await L.visible(p, '#workspaceBackButton'), heading: await p.evaluate(() => [...document.querySelectorAll('h1,h2,.workspace-title')].filter(e => e.offsetParent).map(e => e.textContent.trim()).slice(0, 4)) };
  step('derived-card-dblclick', afterDbl);
  await shot(p, '03-derived-card-dblclick');
  if (afterDbl.workspaceBack) { await U.click(p, '#workspaceBackButton', 1200); }
  // 2 進入面 1，看角材與參考線表單可選的承載面／定位
  const c1 = p.locator('.ocard[data-kind="boundary"][data-id="1"]'); const b1 = await c1.boundingBox();
  await p.mouse.dblclick(b1.x + 40, b1.y + 40); await p.waitForTimeout(1800); await L.lesson(p);
  await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500); await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500); await L.lesson(p);
  step('face1-timber-form', { anchor: await opts(p, '#tbAnchor'), mode: await opts(p, '#tbPlacementMode'), role: await opts(p, '#tbRole'), controls: await vis(p), faceHeader: await p.evaluate(() => document.querySelector('#faceInspectorContent')?.innerText.slice(0, 300)) });
  await shot(p, '04-face1-timber-anchor');
  await U.click(p, '#faceComponentSwitch [data-component-tab="guide"]', 500); await L.lesson(p);
  step('face1-guide-form', { axis: await opts(p, '#refGuideAxis'), mode: await opts(p, '#refGuideMode'), controls: await vis(p) });
  await shot(p, '05-face1-guide-form');
  // 面 1 的屬性：有沒有切換承載面
  await U.click(p, '#faceInspectorTabs [data-fi-tab="properties"]', 500).catch(() => {});
  step('face1-properties', { text: await p.evaluate(() => document.querySelector('#faceInspectorContent')?.innerText.replace(/\n{2,}/g, '\n').slice(0, 1200)), selects: await p.$$eval('#faceInspector select', es => es.filter(e => e.offsetParent).map(e => e.id + ':' + [...e.options].map(o => o.text).join('/'))) });
  await shot(p, '06-face1-properties');
  const cp1 = await U.checkpoint(p, L);
  step('zero-write', { same: U.same(cp0, cp1), diff: U.diff(cp0, cp1) });
  R.errs = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(O + '/walk_r06_face.result.json', R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + '/walk_r06_face.result.json', { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
