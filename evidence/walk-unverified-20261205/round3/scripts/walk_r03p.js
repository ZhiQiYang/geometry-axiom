// R03 第二片：錯 pin 開檔拒絕、未知版本唯讀。只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path'), cp_ = require('child_process');
const S = path.resolve(__dirname, '..'), O = path.join(S, 'r03p'); fs.mkdirSync(O, { recursive: true });
const R = { steps: [] }; const step = (n, d) => { R.steps.push({ n, ...d }); console.log('STEP', n, JSON.stringify(d).slice(0, 600)); };
const KIND = 'framing-template-recipes';
const T = (p, sel) => p.$eval(sel, e => e.innerText.replace(/\n{2,}/g, '\n').trim()).catch(() => null);
const cp = async p => {
  const base = await U.checkpoint(p, L);
  const x = await p.evaluate(k => { const ps = ReferenceWorkspace.getProjectState?.() || {}; return { recipe: ReferenceWorkspace.readFeatureAttachment(k) ?? null, name: ps.name ?? null, dirty: ps.dirty ?? null, prov: ReferenceWorkspace.context().provenance || null }; }, KIND);
  return { ...base, ...x, recipeSha: U.sha(JSON.stringify(x.recipe)) };
};
const strip = c => { const { scene, lastUndo, ...r } = c; return { ...r, recipe: c.recipe?.recipes?.map(q => q.template) }; };
async function enterFace(p, bid) {
  await U.click(p, '#workspaceBackButton', 800).catch(() => {});
  const card = p.locator(`.ocard[data-kind="boundary"][data-id="${bid}"]`).first(); const bx = await card.boundingBox();
  await p.mouse.dblclick(bx.x + 20, bx.y + 20); await p.waitForTimeout(1500); await L.lesson(p);
}
async function openMode(p, mode) {
  await U.click(p, '#faceInspectorTabs [data-fi-tab="prop"]', 500);
  await U.click(p, '[data-face-settings]', 400);
  await U.click(p, '[data-panel-fill-open]', 1500);
  await p.waitForSelector('[data-face-product-mode]:not(:disabled)', { timeout: 15000 });
  R.modeOptions = await p.$$eval('[data-face-product-mode] option', os => os.map(o => [o.value, o.text]));
  await pickMode(p, mode);
}
// 面內工作下拉每按一次方向鍵就重繪：每步重新點選再按一次方向鍵
async function pickMode(p, mode) {
  const sel = '[data-face-product-mode]';
  for (let i = 0; i < 8; i++) {
    const st = await p.$eval(sel, (s, v) => ({ cur: s.selectedIndex, want: [...s.options].findIndex(o => o.value === v) }), mode);
    if (st.cur === st.want) break;
    await p.click(sel); await p.keyboard.press('Escape'); await p.waitForTimeout(80);
    await p.keyboard.press(st.cur < st.want ? 'ArrowDown' : 'ArrowUp'); await p.waitForTimeout(2000);
  }
  R.modePath = (R.modePath || []).concat(await p.$eval(sel, s => s.value));
}
const form = p => p.evaluate(() => { const q = s => document.querySelector(s); return {
  status: q('[data-ft-status]')?.textContent.trim(), phase: q('[data-ft-status]')?.dataset.ftStatus,
  recipeOptions: [...document.querySelectorAll('[data-ft-field="recipe"] option')].map(o => [o.value, o.text]), recipe: q('[data-ft-field="recipe"]')?.selectedOptions[0]?.text,
  nameDisabled: q('[data-ft-field="name"]')?.closest('fieldset')?.disabled ?? null, name: q('[data-ft-field="name"]')?.value,
  preview: q('[data-ft-action="preview"]') ? { disabled: q('[data-ft-action="preview"]').disabled } : null,
  save: [...document.querySelectorAll('[data-ft-action]')].map(b => [b.dataset.ftAction, b.textContent.trim(), b.disabled]),
  scope: q('.ft-workspace .pf-heading')?.textContent.trim().slice(0, 200) }; });
(async () => {
  let { b, p, errs } = await L.start();
  const net = []; p.on('request', r => { const u = new URL(r.url()); if (u.pathname.startsWith('/framing-template/')) net.push(u.pathname); });
  // A. 開 11-22 UI 另存的 r03a.gcanvas，再在這個 main 另存成基準檔
  await L.newProject(p);
  await L.openProject(p, path.join(S, 'ev/r03a.gcanvas')); await p.waitForTimeout(2000);
  const a0 = await cp(p); step('A-open-r03a', strip(a0));
  const baseFile = path.join(O, 'base.gcanvas'); await L.saveProject(p, baseFile); await p.waitForTimeout(800);
  const a1 = await cp(p); step('A-saved', { sceneSame: a1.scene === a0.scene, recipeSame: a1.recipeSha === a0.recipeSha, dirty: a1.dirty });
  cp_.execFileSync('python3', ['-I', path.join(__dirname, 'tamper_ft.py'), baseFile, path.join(O, 'wrong-pin.gcanvas'), path.join(O, 'unknown-version.gcanvas')]);
  await L.shot(p, O, 'R03p-01-base-open');
  // B. 錯 pin：在已開的非空專案上開錯包
  const bBefore = await cp(p); p._accept = true;
  await L.openProject(p, path.join(O, 'wrong-pin.gcanvas')); await p.waitForTimeout(2500); p._accept = false;
  const bStatus = { main: await T(p, '#status'), visible: await L.status(p), projectFile: await p.$eval('#projectFile', n => n.value).catch(() => null) }; const bAfter = await cp(p);
  await L.shot(p, O, 'R03p-02-wrong-pin-rejected');
  step('B-wrong-pin', { status: bStatus, same: U.same(bBefore, bAfter), recipeSame: bBefore.recipeSha === bAfter.recipeSha, nameSame: bBefore.name === bAfter.name, diff: U.diff(bBefore, bAfter), prov: [bBefore.prov, bAfter.prov], errs: errs.slice() });
  // B2. 錯包被拒後，原專案的骨架入口仍可用（只看）
  await enterFace(p, 1); await openMode(p, 'framing-fixed');
  const bForm = await form(p); await L.shot(p, O, 'R03p-03-after-reject-framing');
  const bAfterForm = await cp(p); step('B-after-form', { form: bForm, zero: U.same(bAfter, bAfterForm) && bAfter.recipeSha === bAfterForm.recipeSha });
  // C. 未知版本：開檔
  const netBeforeC = net.length; const cBefore = await cp(p); p._accept = true;
  await L.openProject(p, path.join(O, 'unknown-version.gcanvas')); await p.waitForTimeout(2500); p._accept = false;
  const cOpen = await cp(p); const cStatus = { main: await T(p, '#status'), visible: await L.status(p) };
  await L.shot(p, O, 'R03p-04-unknown-opened');
  step('C-unknown-open', { status: cStatus, sceneSameAsBase: cOpen.scene === a0.scene, recipe: cOpen.recipe, undo: cOpen.undo, redo: cOpen.redo, prov: cOpen.prov, ftRequests: net.slice(netBeforeC) });
  // C2. 進面 1 → 平釘天花（固定治具）模式：看配方能不能選、能不能預覽
  await enterFace(p, 1); await openMode(p, 'framing-fixed');
  const c2a = await form(p); await L.shot(p, O, 'R03p-05-unknown-framing-mode');
  const want = c2a.recipeOptions.find(o => /999/.test(o[1]));
  if (want) { await U.pick(p, '[data-ft-field="recipe"]', want[0]); await p.waitForTimeout(1500); }
  const c2b = await form(p); await L.shot(p, O, 'R03p-06-unknown-recipe-selected');
  // 各來源仍嘗試明選（若欄位可用）
  const srcState = await p.evaluate(() => ['on', 'panel', 'threshold', 'materials'].map(k => { const n = document.querySelector(`[data-ft-field="${k}"]`); return [k, n ? { disabled: n.disabled || !!n.closest('fieldset[disabled]'), opts: n.options ? n.options.length : null } : null]; }));
  const c2 = await cp(p);
  step('C-framing', { modeOptions: R.modeOptions, before: c2a, afterSelect: c2b, srcState, zero: U.same(cOpen, c2) && cOpen.recipeSha === c2.recipeSha, diff: U.diff(cOpen, c2), ftRequests: net.slice(netBeforeC) });
  // 也看 v1 模式下拉（不應出現 999 被當 v1/v2 用）
  await pickMode(p, 'framing');
  const c3 = await form(p); await L.shot(p, O, 'R03p-07-unknown-v1-mode');
  step('C-v1-mode', { form: c3 });
  // C3. 另存：配方原樣保留
  await U.click(p, '#workspaceBackButton', 800).catch(() => {});
  const resaved = path.join(O, 'unknown-resaved.gcanvas'); await L.saveProject(p, resaved); await p.waitForTimeout(800);
  const c4 = await cp(p);
  step('C-resave', { zero: U.same(cOpen, c4) && cOpen.recipeSha === c4.recipeSha, ftRequestsTotal: net.slice(netBeforeC) });
  R.errs = errs; L.writeJson(path.join(O, 'walk_r03p.result.json'), R);
  await b.close();
})().catch(e => { console.error(e); L.writeJson(path.join(O, 'walk_r03p.result.json'), { ...R, error: String(e.stack || e) }); process.exit(1); });
