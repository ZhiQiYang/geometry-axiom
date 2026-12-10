'use strict';
// #557：只重走卡 01／05。原 2026-11-28 腳本、輸入與失敗原件不修改。
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { createRequire } = require('node:module');

const [card, size, mode] = process.argv.slice(2);
const width = Number(size), height = width === 390 ? 844 : 900;
assert.ok(['01', '05'].includes(card) && [1400, 390].includes(width),
  '用法：node recheck.cjs 01|05 1400|390 [--original-guide]');
assert.ok(!mode || mode === '--original-guide', '只接受 --original-guide');
assert.ok(!process.getuid || process.getuid() !== 0, '使用非 root 帳號');
const original = mode === '--original-guide';
const repo = fs.realpathSync(process.env.GEOMETRY_REPO_ROOT || path.resolve(__dirname, '../..'));
const url = process.env.APP_URL;
assert.ok(url && /^http:\/\/(?:127\.0\.0\.1|localhost):\d+\/$/.test(url),
  '須明選專用、可丟棄的回環測試服務 APP_URL');
const oldDir = path.join(repo, 'evidence/l5-guide-check-20261128');
const input = path.join(oldDir, 'inputs', card + '.gcanvas'); // 不讀 OUT/inputs 的替代檔
const out = path.resolve(process.env.OUT || fs.mkdtempSync(path.join(os.tmpdir(), 'b557-guide-')));
assert.ok(out !== oldDir && !out.startsWith(oldDir + path.sep), '不得覆寫歷史證據');
fs.mkdirSync(out, { recursive: true });
const dir = path.join(out, card + '-' + width + '-' + (original ? 'original' : 'corrected'));
fs.mkdirSync(dir); // 拒絕覆寫前次輸出；重跑請使用新 OUT
fs.mkdirSync(path.join(dir, 'screens'));
const outFd = fs.openSync(path.join(dir, 'stdout.log'), 'wx');
const errFd = fs.openSync(path.join(dir, 'stderr.log'), 'wx');
for (const [stream, fd] of [[process.stdout, outFd], [process.stderr, errFd]]) {
  const write = stream.write.bind(stream);
  stream.write = (chunk, ...args) => {
    fs.writeSync(fd, Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk,
      typeof args[0] === 'string' ? args[0] : 'utf8'));
    return write(chunk, ...args);
  };
}
const hash = (bytes) => crypto.createHash('sha256').update(bytes).digest('hex');
const record = {
  schema: 'b557-guide-recheck/1', card, viewport: { width, height },
  guide: original ? 'original' : 'corrected', repo, url,
  startedAt: new Date().toISOString(), stage: 'setup', status: 'not_completed',
  input: path.relative(repo, input), newL4: false, l5: false,
};
let p, b, L, where = '前置';
const note = (...args) => console.log(...args);
const step = (name) => { where = name; note('→', name); };
const pause = (ms = 300) => p.waitForTimeout(ms);
const loc = (s) => p.locator(s).first();
const visible = (s) => loc(s).isVisible();
const text = (s) => loc(s).innerText();
const click = async (s, ms) => { await loc(s).click(); await pause(ms); };
const pick = async (s, value) => { await loc(s).selectOption(value); await pause(250); };
const checked = async (s) => { await loc(s).setChecked(true); await pause(); };
const wait = (s) => p.waitForSelector(s, { timeout: 15000 }); // 沿用原卡等待
const world = () => L.snap(p); // 唯讀 dump
const F = (k) => '[data-ft-field="' + k + '"]';
const A = (k) => '[data-ft-action="' + k + '"]';
const P = (k) => '[data-pf-field="' + k + '"]';
const B = (k) => '[data-pf-action="' + k + '"]';
async function shot(name, selector) {
  if (selector) await loc(selector).scrollIntoViewIfNeeded();
  await p.screenshot({ path: path.join(dir, 'screens', name + '.jpg'), type: 'jpeg', quality: 84 });
}
async function enter() {
  await loc('.ocard[data-kind="boundary"][data-id="1"]').dblclick({ position: { x: 25, y: 25 } });
  await wait('#workspaceBackButton');
  await L.lesson(p);
}
async function settings() {
  if (!(await visible('#faceInspectorTabs [data-fi-tab="prop"]'))) await click('#workspaceToggleRight');
  await click('#faceInspectorTabs [data-fi-tab="prop"]');
  await click('[data-face-settings]');
  await click('[data-panel-fill-open]');
  await wait('[data-face-product-mode]:not(:disabled)');
}
async function option(selector, pattern) {
  const options = await loc(selector).locator('option').evaluateAll(es => es.map(e => [e.text, e.value]));
  const found = options.find(([label]) => pattern.test(label));
  assert.ok(found, JSON.stringify(options));
  await pick(selector, found[1]);
  return found[0];
}
async function sourcePicks() {
  await pick(F('on'), '1');
  note('來源', await option(F('panel'), /915 × 1830 × 6/), await option(F('threshold'), /8\/1 mm/));
  await checked(F('materials'));
}
async function three() {
  await click('#btnObj', 800);
  await wait('[data-owner-kind="timber"]');
  const data = await p.locator('[data-owner-kind="timber"]').evaluateAll(es => {
    const count = new Set(es.map(e => e.dataset.ownerId)).size;
    const points = es.filter(e => e.tagName !== 'text').map(e => {
      const r = e.getBoundingClientRect();
      return { x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height };
    }).filter(r => r.w > 0 && r.h > 0 && r.y < innerHeight &&
      document.elementFromPoint(r.x, r.y)?.closest('[data-owner-kind="timber"]'))
      .sort((a, b) => b.y - a.y);
    return [count, points[0]];
  });
  assert.equal(data[0], 53);
  assert.ok(data[1], '仰視圖沒有可點角材');
  const timberId = await p.evaluate(({ x, y }) =>
    document.elementFromPoint(x, y).closest('[data-owner-kind="timber"]').dataset.ownerId, data[1]);
  await p.mouse.click(data[1].x, data[1].y); // 真指標事件；不呼叫選取內部 API
  await pause();
  await shot('pick');
  const result = loc('#v3PickInfo');
  assert.equal((await result.innerText()).trim(), '角材 ' + timberId);
  const before = await result.isVisible();
  note('三視圖', data, '點料命中角材', timberId, '展開前欄位可見', before);
  assert.equal(before, width !== 390);
  const toggle = p.getByRole('button', { name: '檢查器', exact: true });
  if (width === 390) await toggle.click();
  await result.waitFor({ state: 'visible' });
  assert.equal((await result.innerText()).trim(), '角材 ' + timberId);
  const onScreen = await result.evaluate(el => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const r = range.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.left >= 0 && r.right <= innerWidth &&
      r.top >= 0 && r.bottom <= innerHeight &&
      el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
  });
  note('選取結果', await result.innerText(), '文字在視窗內且中心未遮擋', onScreen);
  assert.ok(onScreen);
  await shot('inspector');
  if (width === 390) await toggle.click();
}
async function card01() {
  await enter();
  await settings();
  await pick('[data-face-product-mode]', 'framing-fixed');
  await wait('[data-ft-status="ready"]');
  const before = await world();
  assert.ok(!/^timber /m.test(before), '前置不可已有角材');
  step('2–3 明選來源、53 支預覽、取消零寫入');
  await sourcePicks();
  await click(A('preview'));
  await wait('[data-ft-status="confirmable"]');
  assert.equal(await p.locator('[data-ft-member-row]').count(), 53);
  note(await text('.ft-results h3'), '53 列');
  await shot('preview', '.ft-results svg');
  await click(A('cancel'));
  await wait('[data-ft-status="ready"]');
  note(await text('[data-ft-status]'));
  assert.equal(await world(), before);
  step('4 再明選、預覽並確認');
  await sourcePicks();
  await click(A('preview'));
  await wait('[data-ft-status="confirmable"]');
  assert.equal(await p.locator('[data-ft-member-row]').count(), 53);
  await click(A('confirm'));
  await wait('[data-ft-status="committed"]');
  note(await text('[data-ft-status]'));
  step(original ? '5 原導覽：返回面設定 → 三視圖' :
    '5 修正導覽：返回面設定 → 物件畫布 → 三視圖 → 選取結果');
  await click(A('close'));
  if (!original) await click('#workspaceBackButton');
  await three(); // original 保留缺步，逾時原樣記失敗；不偷偷補步
}
async function card05() {
  await enter();
  await settings();
  const before = await world();
  assert.ok(!/^grid \d+ on \d+ from-fill /m.test(before), '前置不可已有來源主格');
  const preview = async () => {
    await checked(P('createGrid'));
    await pick(P('gridMainAlong'), 'u');
    await click(B('preview'));
    await wait('[data-pf-status="confirmable"]');
  };
  step('2–3 沿 u 主格預覽：三筆原生變更、四張可讀表');
  await preview();
  const caps = await p.locator('[data-pf-impact] table.pf-readable-table caption').allInnerTexts();
  const expected = ['鋪排 #1 · 原生派生結果變動', '派生宿主 #1 · 原生派生結果變動',
    '來源主格 #1 · 新增', '主格 #1'];
  note('比較表', caps);
  assert.deepEqual(caps, expected);
  const native = await text('[data-pf-native-changes]');
  note(native);
  assert.equal(native.trim(),
    '原生列出 3 筆變更：鋪排 #1・原生派生結果變動、派生宿主 #1・原生派生結果變動、來源主格 #1・新增。');
  const pref = p.locator('[data-pf-grid-impact] tr').filter({ hasText: '主支偏好' });
  note(await pref.innerText());
  assert.match(await pref.innerText(), /不存在\s+沿 u/);
  await shot('preview', '[data-pf-grid-impact]');
  await click(B('cancel'));
  await settings();
  assert.equal(await world(), before);
  assert.ok(!(await visible('[data-pf-grid-existing]')));
  step('4 再預覽、確認、重開');
  await preview();
  await click(B('confirm'));
  await wait('[data-pf-status="committed"]');
  note(await text('[data-pf-status]'));
  await click(B('close'));
  await settings();
  const grid = await text('[data-pf-grid-existing]');
  note(grid);
  assert.match(grid, /來源主格 #1/);
  const committed = await world();
  step('5 復原與重做，同一份主格');
  await click(B('close'));
  await click('#faceUndoButton');
  await settings();
  assert.equal(await world(), before);
  assert.ok(!(await visible('[data-pf-grid-existing]')));
  note('復原後主格提示存在', await visible('[data-pf-grid-existing]'));
  await click(B('close'));
  await click('#faceRedoButton');
  await settings();
  assert.equal(await text('[data-pf-grid-existing]'), grid);
  assert.equal(await world(), committed);
  await shot('redo', '[data-pf-grid-existing]');
  note('重做', grid);
  if (original) assert.ok(caps.some(t => t.startsWith('完成面')),
    'B557-02：原導覽要求完成面比較表，但本前置只有三筆變更；未放寬原期待');
}
async function main() {
  try {
    record.inputSha256 = hash(fs.readFileSync(input));
    const git = spawnSync('git', ['rev-parse', 'HEAD'], { cwd: repo, encoding: 'utf8' });
    assert.equal(git.status, 0, git.stderr);
    record.head = git.stdout.trim();
    note('受測來源', record.head, '輸入', input, record.inputSha256, '輸出', dir);
    record.stage = 'runtime-probe';
    const probe = spawnSync(process.env.PYTHON || 'python3',
      [path.join(repo, 'geometry-web/runtime_version.py'), '--probe', new URL(url).port],
      { cwd: repo, encoding: 'utf8' });
    fs.writeFileSync(path.join(dir, 'runtime.stdout'), probe.stdout || '');
    fs.writeFileSync(path.join(dir, 'runtime.stderr'), probe.stderr || '');
    record.runtimeProbeExit = probe.status;
    if (probe.error) throw probe.error;
    assert.equal(probe.status, 0, '官方 runtime probe 未成功：' + probe.stderr);
    record.runtime = JSON.parse(probe.stdout);
    assert.equal(record.runtime.fresh, true);
    note('runtime', probe.stdout.trim());
    record.stage = 'browser';
    const libPath = path.join(repo, 'evidence/l4-cloud-20261122r03a/scripts/lib.js');
    L = require(libPath);
    const { chromium } = createRequire(libPath)('playwright');
    b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome',
      args: ['--no-sandbox'] }); // 與原 lib 相同；不修改任何環境權限
    const ctx = await b.newContext({ viewport: { width, height }, acceptDownloads: true });
    p = await ctx.newPage();
    p.setDefaultTimeout(5500);
    p.on('pageerror', error => console.error('PAGEERR', String(error)));
    p.on('dialog', dialog => { if (p._accept) void dialog.accept(p._promptText); else void dialog.dismiss(); });
    await p.goto(url, { waitUntil: 'networkidle' });
    await pause(1200);
    await L.lesson(p);
    record.browser = await b.version();
    assert.deepEqual(await p.evaluate(() => [innerWidth, innerHeight]), [width, height]);
    note(record.browser, await p.evaluate(() => [innerWidth, innerHeight]), 'uid',
      process.getuid ? process.getuid() : 'n/a');
    record.stage = 'precondition';
    step('前置：檔案 → 新專案 → 開啟原始確認前副本');
    await L.newProject(p);
    assert.ok(!/^(?:boundary|placement|grid|timber|place) /m.test(await world()), '新專案未清空');
    await L.openProject(p, input);
    note('開檔', path.basename(input), (await world()).split('\n').filter(s => /^boundary /.test(s)));
    record.stage = 'card';
    await (card === '01' ? card01() : card05());
    record.status = 'passed';
    record.completed = true;
    note('走至最後一步', card, width, record.guide);
    process.exitCode = 0;
  } catch (error) {
    record.status = record.stage === 'card' ? 'failed' : 'not_completed';
    record.completed = false;
    record.error = String(error);
    record.step = where;
    console.error('停在', record.stage, where, String(error));
    if (error.stack) console.error(error.stack);
    if (p) {
      try { await shot('stop'); } catch (shotError) { console.error('截圖未完成', String(shotError)); }
    }
    process.exitCode = record.stage === 'card' ? 1 : 2;
  } finally {
    if (b) {
      try { await b.close(); } catch (error) { console.error('瀏覽器關閉未完成', String(error)); }
    }
    record.finishedAt = new Date().toISOString();
    record.exitCode = process.exitCode || 0;
    // 自動記錄本次實際執行；層級由獨立審查依畫面與原始輸出判讀，不在腳本自升 L4/L5。
    fs.writeFileSync(path.join(dir, 'result.json'), JSON.stringify(record, null, 2) + '\n');
    note('結果', record.status, '階段', record.stage, '結束碼', record.exitCode);
  }
}
main().catch(error => { console.error(error); process.exitCode = 2; });

