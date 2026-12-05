// R21 未核對子路徑：正交分段接合、交換連續／終止角色、複製成新規則、390 px。
// 變更只經滑鼠與鍵盤；page.evaluate 只讀 engineering-read、畫面文字與版面寬度。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { steps: [] };
const step = (name, data) => { R.steps.push({ name, ...data }); console.log('STEP', name, JSON.stringify(data).slice(0, 1200)); };
const shot = (p, n) => L.shot(p, O, 'R21x-' + n);
const asm = p => p.evaluate(async () => { const a = (await apiRequest('engineering-read')).state?.assembly; return { rules: a.rules.map(r => ({ id: r.value.id, version: r.value.version, name: r.value.name, fp: r.fingerprint, slots: r.value.slots.map(s => s.id + ':' + s.name), members: r.value.members.map(m => m.id + '@' + m.slotId), joints: r.value.joints.map(j => JSON.stringify(j)) })), bindings: a.bindings.length }; });
const st = p => p.evaluate(() => ({ status: document.getElementById('asmStatus')?.innerText.replace(/\s+/g, ' ').slice(0, 500), error: document.getElementById('asmStatus')?.classList.contains('asm-error'), confirm: (c => c ? (c.hidden ? 'hidden' : c.disabled ? 'disabled' : 'enabled') : 'absent')(document.getElementById('asmConfirm')) }));
const previewText = p => p.evaluate(() => (document.getElementById('asmPreviewResult')?.innerText || '').replace(/\s+/g, ' ').split('完整資料')[0].trim().slice(0, 900));
const caption = p => p.evaluate(() => [...document.querySelectorAll('#assemblyWorkspace p, #assemblyWorkspace figcaption, #asmDiagram *')].map(e => e.innerText?.trim()).filter(t => t && /抵住|連續通過/.test(t)).filter((x, i, a) => a.indexOf(x) === i).slice(0, 4));
const nav = p => p.$$eval('#assemblyWorkspace [data-asm-rule], #assemblyWorkspace [data-asm-draft]', es => [...new Set(es.filter(e => e.offsetParent).map(e => (e.dataset.asmRule ? 'rule ' + e.dataset.asmRule : 'draft') + ': ' + e.textContent.replace(/\s+/g, ' ').trim()))]);
const width = p => p.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth, bodyScroll: document.body.scrollWidth }));
const openAsm = async p => { await U.click(p, (await L.visible(p, '#btnCreateObject')) ? '#btnCreateObject' : '#mobileCreateObject', 300); await U.click(p, '#btnNewAssembly', 1200); await L.lesson(p); };
const cur = (p, sel) => p.$eval(sel, e => e.value);
(async () => {
  let { b, p, errs, version } = await L.start(); R.browser = version;
  if (process.env.ONLY390) { try { Object.assign(R, JSON.parse(fs.readFileSync(O + '/walk_r21x.result.json'))); } catch (_) {} R.steps = R.steps.filter(s => !s.name.startsWith('n390')); await b.close(); }
  else {
  await L.newProject(p);
  await openAsm(p);
  // 1 新規則：槽位「通長」(構件 1)、槽位「分段」(構件 2)
  await U.click(p, '#asmNewRule', 600);
  await U.type(p, '#asmName', '正交分段測試');
  await U.click(p, '#asmAddSlot', 300); await U.type(p, '#asmSlot1', '通長'); await U.click(p, '#asmAddMember', 300);
  await U.click(p, '#asmAddSlot', 300); await U.type(p, '#asmSlot2', '分段'); await U.click(p, '#asmAddMember', 300);
  await U.click(p, '#asmAddJoint', 500);
  // 1a 只有兩個構件時選「正交分段」
  await U.pick(p, '#asmKind1', 'ortho-split').catch(e => step('pick-ortho-2members-error', { e: String(e).slice(0, 200) }));
  await p.waitForTimeout(400);
  step('ortho-with-2-members', { kind: await cur(p, '#asmKind1'), ...(await st(p)), world: await asm(p) });
  await shot(p, '01-ortho-needs-3');
  // 1b 加第 3 個構件（槽位「分段」），再選正交分段
  await U.click(p, '#asmAddMember', 400);
  await U.pick(p, '#asmKind1', 'ortho-split'); await p.waitForTimeout(500);
  step('ortho-fields', { kind: await cur(p, '#asmKind1'), cont: await cur(p, '#asmContinuous1'), first: await cur(p, '#asmFirst1'), second: await cur(p, '#asmSecond1'), caption: await caption(p) });
  // 讓連續構件 = 1（通長），分段 = 2、3
  if (await cur(p, '#asmContinuous1') !== '1') await U.pick(p, '#asmContinuous1', '1');
  if (await cur(p, '#asmFirst1') !== '2') await U.pick(p, '#asmFirst1', '2');
  // 1c 兩個分段選同一構件 → 預覽應拒絕
  await U.pick(p, '#asmSecond1', '2');
  await U.type(p, '#asmScope1', '十字中央');
  await U.click(p, '#asmPreview', 2000);
  step('ortho-same-split-preview', { ...(await st(p)), text: await previewText(p), world: await asm(p) });
  await shot(p, '02-ortho-same-split-rejected');
  if ((await st(p)).confirm === 'enabled') await U.click(p, '#asmCancel', 800);
  // 1d 改成 2、3 → 預覽 → 取消 → 預覽 → 確認發布第 1 版
  await U.pick(p, '#asmSecond1', '3');
  step('ortho-valid-caption', { caption: await caption(p) });
  await U.click(p, '#asmPreview', 2000);
  step('ortho-valid-preview', { ...(await st(p)), text: await previewText(p), world: await asm(p) });
  await shot(p, '03-ortho-preview');
  await U.click(p, '#asmCancel', 1000);
  step('ortho-cancel', { world: await asm(p), ...(await st(p)) });
  await U.click(p, '#asmPreview', 2000); await U.click(p, '#asmConfirm', 2000);
  const v1 = await asm(p);
  step('ortho-published-v1', { world: v1, ...(await st(p)), nav: await nav(p) });
  // 2 交換：第 1 版 → 編輯為下一版 → 交換此處的連續／終止角色
  await U.click(p, '[data-asm-rule="1:1"]', 700);
  step('v1-view', { caption: await caption(p), actions: await p.$$eval('#assemblyWorkspace button', es => es.filter(e => e.offsetParent && /^asm(Edit|Copy|Bind|DeletePublished)$/.test(e.id)).map(e => e.id + ':' + e.textContent.trim())) });
  await shot(p, '04-v1-published');
  await U.click(p, '#asmEdit', 900);
  const beforeSwap = { cont: await cur(p, '#asmContinuous1'), first: await cur(p, '#asmFirst1'), second: await cur(p, '#asmSecond1'), caption: await caption(p) };
  await U.click(p, '#asmSwap1', 600);
  const afterSwap = { cont: await cur(p, '#asmContinuous1'), first: await cur(p, '#asmFirst1'), second: await cur(p, '#asmSecond1'), caption: await caption(p) };
  step('ortho-swap', { title: await p.evaluate(() => document.querySelector('#asmEditor h3')?.textContent), beforeSwap, afterSwap, world: await asm(p) });
  await shot(p, '05-ortho-swapped-draft');
  await U.click(p, '#asmPreview', 2000);
  step('v2-preview', { ...(await st(p)), text: await previewText(p) });
  await U.click(p, '#asmConfirm', 2000);
  const v2 = await asm(p);
  step('v2-published', { world: v2, v1Unchanged: JSON.stringify(v2.rules.find(r => r.id === 1 && r.version === 1)) === JSON.stringify(v1.rules.find(r => r.id === 1 && r.version === 1)), nav: await nav(p) });
  // 3 複製成新規則（從第 2 版）
  await U.click(p, '[data-asm-rule="1:2"]', 700);
  await U.click(p, '#asmCopy', 900);
  step('copy-draft', { title: await p.evaluate(() => document.querySelector('#asmEditor h3')?.textContent), name: await cur(p, '#asmName'), slots: [await cur(p, '#asmSlot1'), await cur(p, '#asmSlot2')], kind: await cur(p, '#asmKind1'), caption: await caption(p), nav: await nav(p), world: await asm(p) });
  await shot(p, '06-copy-draft');
  await U.type(p, '#asmName', '複製的端抵側');
  // 把接合改成端抵側，再交換終止／目標
  await U.pick(p, '#asmKind1', 'end-to-side'); await p.waitForTimeout(400);
  const e2sBefore = { term: await cur(p, '#asmTerm1'), target: await cur(p, '#asmTarget1'), end: await cur(p, '#asmEnd1'), caption: await caption(p) };
  await U.click(p, '#asmSwap1', 600);
  const e2sAfter = { term: await cur(p, '#asmTerm1'), target: await cur(p, '#asmTarget1'), end: await cur(p, '#asmEnd1'), caption: await caption(p) };
  step('e2s-swap', { e2sBefore, e2sAfter });
  await shot(p, '07-copy-e2s-swapped');
  await U.click(p, '#asmPreview', 2000);
  step('copy-preview', { ...(await st(p)), text: await previewText(p) });
  await shot(p, '08-copy-preview');
  await U.click(p, '#asmConfirm', 2000);
  const v3 = await asm(p);
  step('copy-published', { world: v3, rule1Unchanged: JSON.stringify(v3.rules.filter(r => r.id === 1)) === JSON.stringify(v2.rules.filter(r => r.id === 1)), nav: await nav(p) });
  await shot(p, '09-after-copy-publish');
  // 4 復原 / 重做（復原發布的複製規則）
  await U.click(p, '#asmClose', 800);
  await U.click(p, '#btnUndo', 1500); step('undo', { world: await asm(p) });
  await U.click(p, '#btnRedo', 1500); step('redo', { world: await asm(p) });
  await L.saveProject(p, O + '/r21x.gcanvas');
  const saved = await asm(p);
  R.errsA = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  // 5 冷開
  ({ b, p, errs } = await L.start());
  await L.newProject(p); await L.openProject(p, O + '/r21x.gcanvas');
  const cold = await asm(p);
  step('cold-open', { same: JSON.stringify(cold) === JSON.stringify(saved), world: cold });
  R.errsB = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  }
  // 6 390 px：開同一檔 → 組構規則 → 第 2 版 → 編輯為下一版 → 交換 → 預覽 → 取消；另選複製規則 → 複製成新規則 → 預覽 → 取消
  ({ b, p, errs } = await L.start({ w: 390, h: 844 }));
  await L.newProject(p); await L.openProject(p, O + '/r21x.gcanvas');
  const n0 = await U.checkpoint(p, L);
  await openAsm(p);
  step('n390-open', { width: await width(p), nav: await nav(p) });
  await shot(p, '10-390-workspace');
  await U.click(p, '[data-asm-rule="1:2"]', 700);
  await shot(p, '11-390-v2');
  await U.click(p, '#asmEdit', 900);
  await p.locator('#asmSwap1').scrollIntoViewIfNeeded();
  const b390 = { cont: await cur(p, '#asmContinuous1'), first: await cur(p, '#asmFirst1') };
  await U.click(p, '#asmSwap1', 600);
  const a390 = { cont: await cur(p, '#asmContinuous1'), first: await cur(p, '#asmFirst1'), caption: await caption(p) };
  step('n390-swap', { b390, a390, width: await width(p) });
  await shot(p, '12-390-swapped');
  await U.click(p, '#asmPreview', 2000);
  step('n390-preview', { ...(await st(p)), text: await previewText(p), width: await width(p) });
  await p.locator('#asmConfirm').scrollIntoViewIfNeeded().catch(() => {});
  await shot(p, '13-390-preview');
  await U.click(p, '#asmCancel', 1000);
  // 刪除這份草稿，回到不變狀態
  await p.locator('#asmDeleteDraft').scrollIntoViewIfNeeded().catch(() => {});
  if (await L.visible(p, '#asmDeleteDraft')) await U.click(p, '#asmDeleteDraft', 600);
  await U.click(p, '#asmClose', 800);
  const n1 = await U.checkpoint(p, L);
  step('n390-zero-write', { same: U.same(n0, n1), diff: U.diff(n0, n1), width: await width(p) });
  R.errsC = errs.filter(e => !e.startsWith('DIALOG')); await b.close();
  L.writeJson(O + '/walk_r21x.result.json', R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + '/walk_r21x.result.json', { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
