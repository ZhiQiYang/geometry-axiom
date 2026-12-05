// R04：面內「角材」工具逐支放 110 支（2 邊框材 + 108 主支），每支一筆歷史；全部復原、全部重做；另存、新瀏覽器冷開。
// 只用滑鼠鍵盤；page.evaluate 只讀。
const L = require('./lib.js'), U = require('./ui.js'); const fs = require('fs'), path = require('path');
const O = path.resolve(__dirname, '..', 'r04'); fs.mkdirSync(O, { recursive: true });
const N = +(process.env.N || 110);
const R = { n: N, places: [], steps: [] }; const step = (n, d) => { R.steps.push({ n, ...d }); console.log('STEP', n, JSON.stringify(d).slice(0, 700)); };
async function enterFace(p) { await p.click('.ocard[data-kind="boundary"][data-id="1"]'); await p.waitForTimeout(300); await p.click('.ocard[data-kind="boundary"][data-id="1"] .card-enter'); await p.waitForTimeout(1500); await L.lesson(p); }
async function timberTab(p) { await U.click(p, '#faceInspectorTabs [data-fi-tab="components"]', 500); await U.click(p, '#faceComponentSwitch [data-component-tab="timber"]', 500); await L.lesson(p); }
const hist = p => p.evaluate(() => ({ undo: ReferenceWorkspace.history.undo.length, redo: ReferenceWorkspace.history.redo.length }));
const count = s => s.split('\n').filter(l => /^timber /.test(l)).length;
async function waitCount(p, want, ms = 30000) { const t0 = Date.now(); for (;;) { const s = await L.snap(p); if (count(s) === want) return { s, ms: Date.now() - t0 }; if (Date.now() - t0 > ms) return { s, ms: -1 }; await p.waitForTimeout(100); } }
// 錨點下拉很長：滑鼠點選取得焦點，Escape 收起，End 到最後一項，再用方向鍵逐項移到目標（只用鍵盤）
async function pickLong(p, sel, value) {
  await p.click(sel); await p.keyboard.press('Escape'); await p.waitForTimeout(60); await p.keyboard.press('End'); await p.waitForTimeout(60);
  for (let guard = 0; guard < 600; guard++) {
    const st = await p.$eval(sel, (s, v) => ({ cur: s.selectedIndex, want: [...s.options].findIndex(o => o.value === v) }), value);
    if (st.want < 0) throw new Error('no option ' + value); if (st.cur === st.want) break;
    await p.keyboard.press(st.cur < st.want ? 'ArrowDown' : 'ArrowUp'); await p.waitForTimeout(30);
  }
  const got = await p.$eval(sel, s => s.value); if (got !== value) throw new Error(`pickLong ${sel}: ${got} != ${value}`); await p.waitForTimeout(150);
}
async function place(p, k, { anchor, dir, role }) {
  await pickLong(p, '#tbAnchor', anchor); await U.pick(p, '#tbDir', dir);
  if (k <= 3) { await U.type(p, '#tbA', 27); await U.type(p, '#tbB', 20); await U.pick(p, '#tbSide', '+n'); }
  await U.pick(p, '#tbRole', role);
  if (k >= N - 40) R.snaps = R.snaps || {};
  const h0 = await hist(p); const t0 = Date.now(); await p.click('#tbPlace');
  const w = await waitCount(p, k); if (R.snaps && w.ms >= 0) R.snaps[k] = w.s; let h1 = await hist(p); for (let i = 0; i < 10 && h1.undo === h0.undo; i++) { await p.waitForTimeout(100); h1 = await hist(p); }
  const rec = { k, anchor, ms: Date.now() - t0, oneHistory: h1.undo === h0.undo + 1, undo: h1.undo, ok: w.ms >= 0 };
  if (!rec.ok) {
    rec.fail = { placeDisabled: await p.$eval('#tbPlace', b => b.disabled).catch(() => null), form: await p.evaluate(() => ['#tbAnchor', '#tbDir', '#tbRole', '#tbA', '#tbB'].map(s => document.querySelector(s)?.value)), status: await L.status(p), api: R.api.slice(-8) };
    await L.shot(p, O, `R04p-fail-${k}`);
    // 再按一次「放置」看是否可重現
    const t1 = Date.now(); await p.click('#tbPlace'); const w2 = await waitCount(p, k, 15000); rec.retry = { ok: w2.ms >= 0, ms: Date.now() - t1, api: R.api.slice(-6) }; rec.ok = w2.ms >= 0;
  }
  R.places.push(rec); if (k % 10 === 0 || !rec.ok || rec.fail) console.log('PLACE', JSON.stringify(rec).slice(0, 3000));
  return rec;
}
(async () => {
  let { b, p, errs } = await L.start();
  R.api = []; p.on('response', async r => { if (r.request().method() !== 'POST') return; const u = new URL(r.url()).pathname; const q = (r.request().postData() || '').slice(0, 160); if (/"cmd":"(dump|newid|obstacles|references|source-inspect|section-profile-read|engineering-read)/.test(q)) return; let j = null; try { j = await r.json(); } catch {} R.api.push({ u, q, ok: j?.ok, err: j?.error || null }); if (R.api.length > 40) R.api.shift(); });
  await L.newProject(p); await L.openScene(p, path.join(__dirname, 'r04-rect.scene')); await enterFace(p); await timberTab(p);
  const s0 = await L.snap(p); const h0 = await hist(p);
  await place(p, 1, { anchor: 'at-face e0', dir: '+u', role: 'boundary' });
  await place(p, 2, { anchor: 'at-face e2', dir: '+u', role: 'boundary' });
  await place(p, 3, { anchor: 'at-face e3', dir: '+v', role: 'primary' });
  for (let k = 4; k <= N; k++) { const r = await place(p, k, { anchor: `at-face t${k - 1}`, dir: '+v', role: 'primary' }); if (!r.ok) break; }
  const sN = await L.snap(p); const hN = await hist(p);
  await L.shot(p, O, 'R04p-01-placed-110');
  const ms = R.places.map(x => x.ms);
  step('placed', { timbers: count(sN), allOneHistory: R.places.every(x => x.oneHistory), undoDelta: hN.undo - h0.undo, msFirst10: ms.slice(0, 10), msLast10: ms.slice(-10), msMax: Math.max(...ms), msMean: Math.round(ms.reduce((a, b) => a + b, 0) / ms.length), lastLines: sN.split('\n').filter(l => /^(timber|place) /.test(l)).slice(-2) });
  fs.writeFileSync(path.join(O, 'dump-placed.scene'), sN);
  R.sUndoFile = null;
  // 全部復原（面內「復原」逐次按），再全部重做
  const tU = Date.now(); let u = 0;
  const nPlaced = count(sN); while ((await hist(p)).undo > h0.undo && u < N + 5) { await p.click('#faceUndoButton'); u++; await waitCount(p, nPlaced - u, 20000); }
  const sU = await L.snap(p); const undoMs = Date.now() - tU; fs.writeFileSync(path.join(O, 'dump-undone.scene'), sU);
  await L.shot(p, O, 'R04p-02-all-undone');
  step('undo-all', { clicks: u, ms: undoMs, timbers: count(sU), sameAsOpened: sU === s0, sameAsAfterK: (n => sU === R.snaps?.[n])(count(sU)), hist: await hist(p) });
  const tR = Date.now(); let r = 0;
  const nU = count(sU); while ((await hist(p)).redo > 0 && r < N + 5) { await p.click('#faceRedoButton'); r++; await waitCount(p, nU + r, 20000); }
  const sR = await L.snap(p); const redoMs = Date.now() - tR;
  await L.shot(p, O, 'R04p-03-all-redone');
  step('redo-all', { clicks: r, ms: redoMs, timbers: count(sR), sameAsPlaced: sR === sN, hist: await hist(p) });
  // 另存 → 新瀏覽器冷開
  await U.click(p, '#workspaceBackButton', 800).catch(() => {});
  const file = path.join(O, 'r04p-110.gcanvas'); await L.saveProject(p, file); await b.close();
  ({ b, p, errs: R.errs2 } = await L.start());
  const tC = Date.now(); await L.openProject(p, file); const wc = await waitCount(p, count(sN), 60000);
  await L.shot(p, O, 'R04p-04-cold-open');
  step('cold-open', { ms: Date.now() - tC, timbers: count(wc.s), sameAsPlaced: wc.s === sN, bytes: fs.statSync(file).size });
  await enterFace(p); await L.shot(p, O, 'R04p-05-cold-face');
  for (const [n, sc] of Object.entries(R.snaps || {})) fs.writeFileSync(path.join(O, `dump-k${n}.scene`), sc); delete R.snaps;
  R.errs = errs; L.writeJson(path.join(O, 'walk_r04p.result.json'), R); await b.close();
})().catch(e => { console.error(e); L.writeJson(path.join(O, 'walk_r04p.result.json'), { ...R, error: String(e.stack || e) }); process.exit(1); });
