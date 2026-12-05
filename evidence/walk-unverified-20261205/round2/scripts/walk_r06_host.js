// R06 第 1 段：在範例專案建立衍生承載面（R02 UI-1 表單），存成 r06-host.gcanvas。只用滑鼠鍵盤。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const EX = path.resolve(__dirname, '../../wt-walk2/geometry-web/examples/assembly-generation-v1.gcanvas');
const R = { steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1500)); };
const F = n => `[data-pf-field="${n}"]`;
const pickText = async (p, sel, re) => { const v = await p.$$eval(sel + ' option', (os, src) => os.find(o => new RegExp(src).test(o.text))?.value, re.source); if (v == null) throw Error('no option ' + re + ' in ' + sel); await U.pick(p, sel, v); };
async function fillPf(p, panelRe) {
  await U.type(p, F('name'), 'R06 衍生承載完成面');
  for (const [i, v] of [[0, '6000'], [1, '0'], [2, '2500']]) await U.type(p, F('origin.' + i), v);
  for (const [a, v] of [['U', '+X'], ['V', '+Y'], ['N', '+Z'], ['side', '1']]) await U.pick(p, F(a), v);
  await U.check(p, F('fill'), true); await p.waitForTimeout(300);
  await pickText(p, F('panel'), panelRe); await U.pick(p, F('lengthAlong'), 'v');
  await U.type(p, F('fillOrigin.0'), '0'); await U.type(p, F('fillOrigin.1'), '0'); await U.pick(p, F('pattern'), 'straight');
}
(async () => {
  const { b, p, errs, version } = await L.start(); R.browser = version;
  await L.newProject(p); await L.openProject(p, EX);
  // 面材規格 4000×3000×9
  await U.click(p, '#fileMenuBtn', 250); await U.click(p, '#btnEngineeringSpecs', 1200);
  await p.getByRole('button', { name: '建立面材規格' }).click(); await p.waitForTimeout(500);
  await U.type(p, '#ewField-material-name', 'R06 衍生面材 4000×3000'); await U.type(p, '#ewField-material-width', '4000'); await U.type(p, '#ewField-material-length', '3000'); await U.type(p, '#ewField-material-thickness', '9');
  await p.getByRole('button', { name: '預覽發布面材' }).click(); await p.waitForTimeout(2500);
  if (await p.locator('#ewReviewed').isVisible().catch(() => false)) await U.check(p, '#ewReviewed', true);
  await U.click(p, '#ewConfirm', 2500); await U.click(p, '#ewClose', 1000);
  // 面 1 → 面設定… → 完成面與鋪排…
  const bx = await p.locator('.ocard[data-kind="boundary"][data-id="1"]').boundingBox();
  await p.mouse.dblclick(bx.x + 40, bx.y + 40); await p.waitForTimeout(1500); await L.lesson(p);
  await p.getByRole('button', { name: '面設定…' }).click(); await p.waitForTimeout(400);
  await U.click(p, '[data-panel-fill-open]', 1500);
  await fillPf(p, /4000/);
  const th = await p.$$eval(F('threshold') + ' option', os => os.map(o => o.value).filter(Boolean));
  if (!th.length) {
    await U.click(p, '[data-pf-action="propose-threshold"]', 300); await p.waitForSelector('#paramReturnToPanelFill', { timeout: 15000 });
    await U.click(p, '#paramPreview', 2500); await U.click(p, '#paramConfirm', 2500); await U.click(p, '#paramReturnToPanelFill', 1500);
    await fillPf(p, /4000/);
  }
  const th2 = await p.$$eval(F('threshold') + ' option', os => os.map(o => o.value).filter(Boolean));
  await U.pick(p, F('threshold'), th2[0]);
  await U.type(p, F('gap.value'), '0');
  await U.check(p, F('host'), true); await p.waitForTimeout(300);
  await U.type(p, F('h.value'), '33');
  await U.click(p, '[data-pf-action="preview"]', 300); await p.waitForSelector('[data-pf-status="confirmable"]', { timeout: 30000 });
  await U.click(p, '[data-pf-action="confirm"]', 300); await p.waitForSelector('[data-pf-status="committed"]', { timeout: 30000 });
  const host = await p.evaluate(async () => { const x = await apiRequest('panel-fill-read'); return x.state.derivedPlacements.map(h => ({ id: h.definition.id, fillId: h.definition.fillId, h: h.definition.h, components: h.derived.components.map(c => ({ outline: c.outline, edges: c.edges.map(e => JSON.stringify(e.key) + ' ' + e.fixity) })) })); });
  step('host', { host });
  await L.shot(p, O, 'R06f-01-host-committed');
  await U.click(p, '#workspaceBackButton', 1200);
  await L.saveProject(p, O + '/r06-host.gcanvas');
  R.errs = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(O + '/walk_r06_host.result.json', R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + '/walk_r06_host.result.json', { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
