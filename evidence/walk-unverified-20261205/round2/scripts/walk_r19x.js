// R19 其他房型：39 mm 牆階（A 27 → 拒絕；A 45 → 6 mm 互頂）、牆中間的柱（兩個 13 mm 牆階）。只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js');
const fs = require('fs'), path = require('path');
const O = process.env.OUT; fs.mkdirSync(O, { recursive: true });
const R = { cases: [] };
const dialogText = p => p.evaluate(() => { const d = document.querySelector('.reference-impact[open]'); return d ? d.innerText.replace(/\n{2,}/g, '\n') : null; });
const dialogOpen = p => p.evaluate(() => !!document.querySelector('.reference-impact[open]'));
const confirmState = p => p.evaluate(() => { const c = document.querySelector('.reference-impact[open] #impact-confirm'); return c ? { disabled: c.disabled, text: c.textContent.trim() } : null; });
const tl = s => s.split('\n').filter(l => /^(timber|place|boundary-pair)\b/.test(l));
async function enterFace(p) { await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300); await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p); }
async function timberTab(p) { await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500); await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500); await L.lesson(p); }
async function fillMember(p, n, { anchor, A = 27, B = 20, dir = '+u', side = '+n' }) { await U.pick(p, `#tbPair${n}Anchor`, anchor); await U.type(p, `#tbPair${n}A`, A); await U.type(p, `#tbPair${n}B`, B); await U.pick(p, `#tbPair${n}Dir`, dir); await U.pick(p, `#tbPair${n}Side`, side); }
async function waitDialog(p) { for (let i = 0; i < 40 && !(await dialogOpen(p)); i++) await p.waitForTimeout(250); await p.waitForTimeout(400); }
const CASES = [
  { key: 'S39-A27', scene: 'r19-step39.scene', a: 'e0', b: 'e2', A: 27 },
  { key: 'S39-A45', scene: 'r19-step39.scene', a: 'e0', b: 'e2', A: 45, confirm: true },
  { key: 'MID-A27', scene: 'r19-midcol.scene', a: 'e0', b: 'e2', A: 27 },
].filter(c => !process.env.ONLY || process.env.ONLY.split(',').includes(c.key));
(async () => {
  for (const c of CASES) {
    const { b, p, errs, version } = await L.start(); R.browser = version;
    const r = { key: c.key, scene: fs.readFileSync(path.join(__dirname, c.scene), 'utf8').trim(), input: c };
    await L.newProject(p); await L.openScene(p, path.join(__dirname, c.scene)); await enterFace(p);
    await timberTab(p); await U.pick(p, '#tbPlacementMode', 'boundary-pair'); await p.waitForTimeout(400); await L.lesson(p);
    r.anchorOptions = await p.$$eval('#tbPair1Anchor option', os => os.map(o => o.value + ' | ' + o.text));
    await fillMember(p, 1, { anchor: c.a, A: c.A }); await fillMember(p, 2, { anchor: c.b, A: c.A });
    await L.shot(p, O, `R19x-${c.key}-1-form`);
    const cp0 = await U.checkpoint(p, L);
    await p.click('#tbPairPreview'); await waitDialog(p);
    r.dialogOpen = await dialogOpen(p); r.preview = await dialogText(p); r.confirm = await confirmState(p); r.status = await L.text(p, '#tbPairStatus');
    await L.shot(p, O, `R19x-${c.key}-2-preview`);
    const cp1 = await U.checkpoint(p, L); r.previewZeroWrite = { same: U.same(cp0, cp1), diff: U.diff(cp0, cp1) };
    if (r.dialogOpen && c.confirm && r.confirm && !r.confirm.disabled) {
      await p.click('.reference-impact[open] #impact-confirm'); await p.waitForTimeout(1600);
      const cp2 = await U.checkpoint(p, L); r.confirmed = { timber: tl(cp2.scene), undoDelta: cp2.undo - cp0.undo };
      await p.keyboard.press('f'); await p.waitForTimeout(400); await L.shot(p, O, `R19x-${c.key}-3-confirmed`);
      await U.click(p, '#faceUndoButton', 1500); const cp3 = await U.checkpoint(p, L); r.undo = { backToBefore: cp3.sceneSha === cp0.sceneSha, timber: tl(cp3.scene) };
      await L.shot(p, O, `R19x-${c.key}-4-undo`);
      await U.click(p, '#faceRedoButton', 1500); const cp4 = await U.checkpoint(p, L); r.redo = { sameAsConfirmed: cp4.sceneSha === cp2.sceneSha, timber: tl(cp4.scene) };
      await L.shot(p, O, `R19x-${c.key}-5-redo`);
    } else if (r.dialogOpen) {
      await p.click('.reference-impact[open] .impact-actions button:not(#impact-confirm)'); await p.waitForTimeout(900);
      const cp2 = await U.checkpoint(p, L); r.cancelZeroWrite = { same: U.same(cp0, cp2), diff: U.diff(cp0, cp2) };
    }
    r.errs = errs.filter(e => !e.startsWith('DIALOG')); R.cases.push(r);
    console.log('CASE', c.key, JSON.stringify({ confirm: r.confirm, status: r.status, previewZeroWrite: r.previewZeroWrite.same, confirmed: r.confirmed, undo: r.undo, redo: r.redo, cancel: r.cancelZeroWrite }), '\n', (r.preview || '').slice(0, 2500));
    await b.close();
  }
  L.writeJson(O + '/walk_r19x.result.json', R);
})().catch(e => { console.error('FATAL', e.stack?.slice(0, 1500)); L.writeJson(O + '/walk_r19x.result.json', { ...R, fatal: String(e).slice(0, 800) }); process.exit(1); });
