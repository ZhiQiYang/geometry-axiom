// R08 未核對：規則本身引用撞名規格時只匯入規則。只用滑鼠鍵盤；page.evaluate 只讀 engineering-read 與畫面文字。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const EX = path.resolve(__dirname, '../../wt-walk2/geometry-web/examples/assembly-generation-v1.gcanvas');
const SRC = path.join(__dirname, 'r08c-source.gcanvas');
const R = { steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1500)); };
const shot = (p, n) => L.shot(p, O, 'R08x-' + n);
const text = (p, sel) => p.$eval(sel, e => e.innerText.replace(/\s+\n/g, '\n').trim()).catch(() => null);
const eng = p => p.evaluate(async () => { const r = await apiRequest('engineering-read'), s = r.state;
  const bindings = (s.assembly?.bindings || []).map(b => b.value || b), rules = (s.assembly?.rules || []).map(x => x.value || x);
  return { revision: r.revision, specs: s.specs.map(x => x.name + '=' + x.value), rules: rules.map(x => ({ id: x.id, version: x.version, keys: Object.keys(x), specRefs: JSON.stringify(x).match(/"kind":"spec"/g) || [] })), bindings: bindings.map(b => ({ id: b.id, specRefs: JSON.stringify(b).match(/\{"kind":"spec","name":"[^"]*"\}/g) || [] })) }; });
async function cmd(p, line) { await U.click(p, '#cmdToggle', 300); await p.click('#cmd'); await p.keyboard.type(line); await p.keyboard.press('Enter'); await p.waitForTimeout(1500); await U.click(p, '#cmdToggle', 300); }
async function openImport(p, file) {
  await L.noPickers(p); await U.click(p, '#fileMenuBtn', 250);
  const [fc] = await Promise.all([p.waitForEvent('filechooser', { timeout: 15000 }), p.click('#btnDefinitionImport')]);
  await fc.setFiles(file); await p.waitForTimeout(2000);
}
const dialog = async p => ({ status: await text(p, '#definitionImportStatus'), names: await text(p, '#definitionImportNames'),
  rows: await p.$$eval('#definitionImportNames [data-di-row]', es => es.map(e => e.dataset.diRow)), closure: await text(p, '#definitionImportClosure'),
  map: await text(p, '#definitionImportMap'), confirmEnabled: await p.isEnabled('#definitionImportConfirm') });
(async () => {
  let { b, p, errs, version } = await L.start(); R.browser = version;
  // 來源檔：r08c-source（規則 1@1；配置 1 構件 1 的 A／B 引用「柱寬」「柱厚」）。先讀來源本身的規則與配置。
  await L.newProject(p); await L.openProject(p, SRC);
  step('source', await eng(p));
  // 目標：範例 + spec 柱寬 50、柱厚 35
  await L.newProject(p); await L.openProject(p, EX);
  await cmd(p, 'spec 柱寬 50'); await cmd(p, 'spec 柱厚 35');
  const before = await eng(p); const cp0 = await U.checkpoint(p, L);
  step('target-before', before);
  // 1 只勾規則
  await openImport(p, SRC);
  const ruleOptions = await p.$$eval('#definitionImportRules input', es => es.map(e => e.value + ':' + (e.closest('label')?.innerText.trim() || '')));
  const bindingOptions = await p.$$eval('#definitionImportBindings input', es => es.map(e => (e.dataset.diBinding || e.value) + ':' + (e.closest('label')?.innerText.trim() || '')));
  step('import-options', { ruleOptions, bindingOptions });
  await p.click('#definitionImportRules input >> nth=0'); await p.waitForTimeout(300);
  await U.click(p, '#definitionImportPreview', 2500);
  const rulesOnly = await dialog(p);
  step('rules-only-preview', { ...rulesOnly, world: await eng(p) });
  await shot(p, '01-rules-only-preview');
  // 2 再加勾配置 1（對照：配置引用撞名規格）
  await p.click('#definitionImportBindings input[data-di-binding="1"]'); await p.waitForTimeout(300);
  await U.click(p, '#definitionImportPreview', 2500);
  const withBinding = await dialog(p);
  step('rule-plus-binding-preview', { ...withBinding, world: await eng(p) });
  await shot(p, '02-rule-plus-binding-preview');
  // 3 取消配置，回到只有規則 → 確認
  await p.click('#definitionImportBindings input[data-di-binding="1"]'); await p.waitForTimeout(300);
  await U.click(p, '#definitionImportPreview', 2500);
  const again = await dialog(p);
  step('rules-only-again', again);
  if (again.confirmEnabled) await U.click(p, '#definitionImportConfirm', 2500);
  const after = await eng(p);
  step('after-confirm', { after, specsUnchanged: JSON.stringify(after.specs) === JSON.stringify(before.specs) });
  await shot(p, '03-after-rules-only-confirm');
  await U.click(p, '#btnUndo', 2000);
  const cp1 = await U.checkpoint(p, L);
  step('undo', { eng: await eng(p), sceneSameAsBefore: cp0.sceneSha === cp1.sceneSha });
  R.errs = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(O + '/walk_r08x.result.json', R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + '/walk_r08x.result.json', { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
