// 階段一雙寬度操作走查。重用 N4 的 PDF、校準及冷開路徑。
// 依序要求原鋪排不變、一般畫布可點骨架、來源面料單、裁切及真下載。
// 18-3：保留原 41 個核對，六個指定缺口升為正式核對；其餘觀察維持原範圍。
// 來源 PR #547 head 4041ccc0acd9faa7098c3592dea526204c8edc15；不覆寫歷史走查原件。
const L = require('../../../../evidence/e2e-flow-20261128/scripts/lib.js');
const Pointer = require('./pointer_probe.js');
const Lesson = require('./lesson_probe.js');
const fs = require('fs'), path = require('path');
const PHASE = process.env.PHASE || 'A';
const VW = Number(process.env.VW || 1400), VH = Number(process.env.VH || 900);
const TAG = `${VW}`;
const PDF = process.env.FLOW_PDF || path.join(__dirname, '../../../../geometry-web/docs/fixtures/issue54-public-rooms.pdf');
const O = L.out();
const R = { phase: PHASE, viewport: { width: VW, height: VH }, steps: [], checks: [], findings: [], observations: [] };
const ok = L.checker(R);
const observe = (code, pass, evidence) => R.observations.push({ code, pass: !!pass, ...evidence });
const REQUIRED = {
  A: ['S5_FINISH_FRAME_FROM_FACE_PLACEMENT', 'S5_MATERIAL_RETURNS_TO_FINISH_FORM',
    'S5_THRESHOLD_RETURN_KEEPS_DRAFT', 'S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON', 'SAVE_A_FILE_MENU_CLICKABLE_IN_FACE'],
  B: ['B0_CARD_ENTER_BUTTON_CLICKABLE'], C: []
};
const F = n => `[data-pf-field="${n}"]`, A = n => `[data-pf-action="${n}"]`;
const TF = n => `[data-ft-field="${n}"]`, TA = n => `[data-ft-action="${n}"]`;
const waitFor = async (S, expr, ms = 30000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await S.p.evaluate(expr).catch(() => false)) return true; await L.sleep(200); } return false; };

async function openScheduleCutting() {
  const order = '#timberScheduleOrder';
  const index = await S.p.$eval(order, select => [...select.options].findIndex(option => option.value === 'cutting'));
  if (index < 0) throw new Error('S8_CUTTING_ORDER_ACTION_REQUIRED');
  const key = async (name, code, vk) => {
    for (const type of ['keyDown','keyUp'])
      await S.cdp.send('Input.dispatchKeyEvent', {type,key:name,code,windowsVirtualKeyCode:vk});
  };
  await L.click(S, order, {wait:100});
  await key('Home','Home',36);
  for (let i=0;i<index;i++) await key('ArrowDown','ArrowDown',40);
  await key('Enter','Enter',13);
  const opened=await waitFor(S, "document.querySelector('#cuttingDialog')?.open === true", 15000);
  return opened && await L.visible(S, '#cuttingDialog');
}

const pfStatus = (S, st, ms) => waitFor(S, `!!document.querySelector('[data-pf-status="${st}"]')`, ms);
const ftPhase = S => S.p.$eval('[data-ft-status]', e => e.dataset.ftStatus).catch(() => null);
const ftWait = (S, st, ms) => waitFor(S, `document.querySelector('[data-ft-status]')?.dataset.ftStatus==='${st}'`, ms);
const T = (S, sel) => S.p.evaluate(s => { const n = document.querySelector(s); return n ? String(n.innerText ?? n.textContent ?? '').replace(/\s+/g, ' ').trim() : null; }, sel);
const sceneLines = (scene, re) => scene.split(/\r?\n/).filter(l => re.test(l));
const shot = async name => R.shots.push(await L.shot(S, `${PHASE}-${TAG}-${name}`));
R.shots = [];
let S;
let broken = null; // 第一個拋錯的步驟
const step = async (name, pathText, fn) => {
  const rec = { name, path: pathText, status: 'run' };
  R.steps.push(rec);
  if (broken) { rec.status = 'SKIP'; rec.reason = `前一步 ${broken} 失敗`; ok(`${name}_REACHED`, false, { skipped: true, after: broken }); return; }
  console.log('STEP', name);
  try { rec.result = await fn(rec); rec.status = 'done'; }
  catch (e) {
    rec.status = 'ERROR'; rec.error = String(e && e.stack || e).slice(0, 900); broken = name;
    try { await shot(`${name}-ERROR`); } catch (_) {}
    ok(`${name}_REACHED`, false, { error: String(e && e.message || e).slice(0, 400) });
  }
};
const finding = f => { R.findings.push(f); console.log('FINDING', f.id, f.title); };

// 窄畫面：右欄（檢查器）收起時，先按右欄切換鈕
const rightOpen = () => S.p.evaluate(() => innerWidth > 680 || document.body.classList.contains('drawer-right-open'));
const ensureRight = async sel => {
  if (await L.visible(S, sel)) return;
  if (!(await rightOpen()) && await L.visible(S, '#workspaceToggleRight')) {
    // The phone toolbar scrolls horizontally. Move it with the same wheel input
    // a user can use before clicking the existing inspector button.
    const move = await S.p.evaluate(() => {
      const button = document.querySelector('#workspaceToggleRight');
      const strip = button?.closest('.object-workspace-actions');
      if (!strip || strip.scrollWidth <= strip.clientWidth) return null;
      const viewport = strip.getBoundingClientRect(), target = button.getBoundingClientRect();
      const dx = target.right > viewport.right ? Math.ceil(target.right - viewport.right) + 4 :
        target.left < viewport.left ? Math.floor(target.left - viewport.left) - 4 : 0;
      return dx ? {x:viewport.left + 12, y:viewport.top + viewport.height / 2, deltaX:dx} : null;
    });
    if (move) {
      await S.cdp.send('Input.dispatchMouseEvent', {type:'mouseWheel', ...move, deltaY:0});
      await L.sleep(400);
    }
    const click = await Pointer.clickWithProof(S, '#workspaceToggleRight');
    if (!click.pass) throw new Error('未能點到面內操作列的檢查器按鈕：' + JSON.stringify(click));
    await L.sleep(900);
  }
  if (!(await L.visible(S, sel))) {
    const tab = await S.p.evaluate(s => { const n = document.querySelector(s); const pane = n && n.closest('[data-fi-pane]'); return pane ? pane.dataset.fiPane : null; }, sel);
    if (tab && await L.visible(S, `[data-fi-tab="${tab}"]`)) await L.click(S, `[data-fi-tab="${tab}"]`, { wait: 700 });
  }
};
const closeRightIfCovering = async (x, y) => {
  const onCanvas = await S.p.evaluate(([x, y]) => { const e = document.elementFromPoint(x, y); return !!e && !!e.closest('#faceEditorSvg, #faceCanvasWrap, .face-canvas'); }, [x, y]);
  if (!onCanvas && await rightOpen() && await S.p.evaluate(() => innerWidth <= 680) && await L.visible(S, '#workspaceToggleRight')) { await L.click(S, '#workspaceToggleRight', { wait: 900 }); return true; }
  return false;
};
const srcPt = (x, y) => S.p.evaluate(([x, y]) => { const q = feUlImgToMm(ReferenceWorkspace.active(oc.focus.id), x, y), svg = document.getElementById('faceEditorSvg'), root = document.getElementById('faceEditorRoot'), s = svg.createSVGPoint(); s.x = q[0]; s.y = q[1]; const t = s.matrixTransform(root.getScreenCTM()); return { x: t.x, y: t.y, mm: q }; }, [x, y]);
const canvasClickSrc = async (x, y) => { let t = await srcPt(x, y); if (await closeRightIfCovering(t.x, t.y)) t = await srcPt(x, y); await L.clickAt(S, t.x, t.y); await L.sleep(250); return t; };
const outlineOf = (d, id) => { const m = d.match(new RegExp('^boundary ' + id + ' outline (.*)$', 'm')); return m ? m[1].trim().split(/\s+/).map(p => p.split(',').map(Number)) : null; };
const edges = pts => pts ? pts.map((p, i) => { const q = pts[(i + 1) % pts.length]; return Math.round(Math.hypot(q[0] - p[0], q[1] - p[1])); }) : null;
const pfRead = () => S.p.evaluate(async () => { const r = await apiRequest('panel-fill-read'); const s = r.uiContract?.state || r.state || {}; return { revision: r.revision, finishes: (s.finishSurfaces || []).map(f => ({ id: f.id, name: f.name, frame: f.frame || f.definition || null })), fills: (s.panelFills || []).map(f => ({ id: f.id, finish: f.finishSurface ?? f.finish ?? null })), hosts: (s.derivedPlacements || []).length, grids: (s.fillGrids || []).length, keys: Object.keys(s) }; }).catch(e => ({ error: String(e) }));
const models = () => S.p.evaluate(() => ReferenceWorkspace.getSpaceModels().map(m => ({ id: m.id, name: m.name, source: m.source, settings: m.input && m.input.settings, timbers: (m.input && m.input.timbers || []).length, generated: (m.result && (m.result.summary?.generated_faces || m.result.generated_faces) || []).map(f => ({ label: f.label, placement: f.placement_id, purpose: f.purpose })) })));
const enterFace = async (id, requiredMarker = null) => {
  if (await S.p.evaluate(i => oc.focus && oc.focus.t === 'face' && oc.focus.id === i, id)) return;
  const sel = `.ocard[data-kind="boundary"][data-id="${id}"]`;
  await L.click(S, sel, { wait: 300 });
  // 等普通點選引起的相機動畫結束；不收起檢查器、不借用它的按鈕判綠。
  await L.sleep(300);
  const probe = await Pointer.clickWithProof(S, `${sel} .card-enter`);
  await L.sleep(1500);
  const entered = await S.p.evaluate(i => oc.focus && oc.focus.t === 'face' && oc.focus.id === i, id);
  if (requiredMarker) ok(requiredMarker, probe.pass && entered, { pointer: probe, entered });
  if (!probe.pass || !entered) {
    R.cardEnterCovered = R.cardEnterCovered || []; R.cardEnterCovered.push({ phase: PHASE, pointer: probe, entered });
    // 已記否；以下僅收集後續缺口，不能把本項改判為是。
    if (!entered && await L.visible(S, '#inspEnter')) await L.click(S, '#inspEnter', { wait: 1800 });
    else if (!entered) { const c = await L.rect(S, sel); await L.clickAt(S, c.left + 30, c.top + 30, { count: 2 }); await L.sleep(1500); }
  }
  await L.lesson(S);
  if (!(await S.p.evaluate(i => oc.focus && oc.focus.t === 'face' && oc.focus.id === i, id))) throw new Error('進不了面 ' + id);
};
const openFaceSettings = async () => {
  if (!(await L.visible(S, '[data-face-settings]'))) {
    await ensureRight('[data-fi-tab="prop"]');
    await L.click(S, '[data-fi-tab="prop"]', { wait: 600 });
  }
  await L.click(S, '[data-face-settings]', { wait: 600 });
};
const openProductWorkspace = async () => {
  await openFaceSettings();
  await L.click(S, '[data-panel-fill-open]', { wait: 2500 });
  await waitFor(S, "!!document.querySelector('[data-face-product-mode]:not(:disabled)')", 20000);
};
// 面內工作下拉：收合 select 每按一次方向鍵就觸發 change 並重繪，逐步按、等工作區就緒（同 r03a walk 的 pickMode）
const pickMode = async mode => {
  const seen = [];
  for (let g = 0; g < 6; g++) {
    const st = await S.p.$eval('[data-face-product-mode]', (s, v) => ({ cur: s.selectedIndex, want: [...s.options].findIndex(o => o.value === v), value: s.value }), mode);
    seen.push(st.value);
    if (st.want < 0) throw new Error('no mode ' + mode);
    if (st.cur === st.want) return seen;
    await L.click(S, '[data-face-product-mode]', { wait: 100 }); await L.key(S, 'Escape');
    await L.key(S, st.cur < st.want ? 'ArrowDown' : 'ArrowUp'); await L.sleep(1500);
    await waitFor(S, "!!document.querySelector('[data-face-product-mode]:not(:disabled)')", 20000);
    await L.sleep(500);
  }
  throw new Error('pickMode failed ' + seen.join('>'));
};
const visibleControls = root => S.p.evaluate(r => [...document.querySelectorAll(r + ' :is(button,select,input,a[href])')].filter(e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; }).map(e => (e.textContent || e.value || '').trim().replace(/\s+/g, ' ').slice(0, 40)), root);
const cp = async () => { const c = await L.checkpoint(S); return c; };
const draftFields = () => S.p.evaluate(() => [...document.querySelectorAll('[data-pf-field], [data-pf-obstacle]')]
  .map(node => [node.dataset.pfField ?? ('obstacle:' + node.dataset.pfObstacle), node.type === 'checkbox' ? node.checked : node.value])
  .sort((a, b) => a[0].localeCompare(b[0])));
const equalDraft = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const unchanged = (a, b) => L.same(a, b) && a.revision === b.revision;

// 另存／開啟：同 lib.js，但選單項目先以 reveal（CDP 滾輪）捲到點得到（390 px 檔案選單較長）
const fileMenuHit = () => S.p.evaluate(() => { const b = document.getElementById('fileMenuBtn'); if (!b) return { exists: false }; const r = b.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2; const e = r.width > 0 ? document.elementFromPoint(x, y) : null; return { exists: true, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)], inView: x >= 0 && x <= innerWidth && y >= 0 && y <= innerHeight, hit: e ? (e.id || e.className || e.tagName) + ' ' + (e.textContent || '').trim().slice(0, 20) : null, ok: !!e && (e === b || b.contains(e)), focus: oc.focus }; });
const openFileMenu = async () => {
  const h = await fileMenuHit();
  if (!h.ok) {
    R.fileMenuBlocked = R.fileMenuBlocked || []; R.fileMenuBlocked.push(h);
    if (await L.visible(S, '#workspaceBackButton')) { await L.click(S, '#workspaceBackButton', { wait: 1500 }); }
  }
  await L.click(S, '#fileMenuBtn', { wait: 300 });
  return h;
};
const saveProject = async (file, menuAlreadyOpen = false) => {
  await L.noPickers(S);
  if (!menuAlreadyOpen) await openFileMenu();
  const r = await L.reveal(S, '#btnSaveProject'); if (!r) throw new Error('看不到「另存新檔…」');
  const [dl] = await Promise.all([S.p.waitForEvent('download', { timeout: 30000 }), L.clickAt(S, r.x, r.y)]);
  await dl.saveAs(file); return { suggested: dl.suggestedFilename(), sha256: L.sha(fs.readFileSync(file)), bytes: fs.statSync(file).size };
};
const openProject = async file => {
  await L.noPickers(S); S.p._accept = true;
  await openFileMenu();
  const r = await L.reveal(S, '#btnOpenProject'); if (!r) throw new Error('看不到「開啟專案…」');
  const [fc] = await Promise.all([S.p.waitForEvent('filechooser', { timeout: 20000 }), L.clickAt(S, r.x, r.y)]);
  await fc.setFiles(file); await L.sleep(3000); S.p._accept = false;
};

// ---------------------------------------------------------------- PHASE A
async function phaseA() {
  S = await L.start({ viewport: { width: VW, height: VH } }); R.browser = S.version;
  R.pdf = { file: path.basename(PDF), sha256: L.sha(fs.readFileSync(PDF)), bytes: fs.statSync(PDF).size };
  await L.newProject(S); await L.lesson(S);

  await step('S1_IMPORT_PDF', '檔案 → 匯入參考資料… PDF／圖片 → 選 issue54-public-rooms.pdf → 第 1 頁 → 加入位置「建立描繪用面（預設矩形）」→ 加入參考頁', async rec => {
    await L.click(S, '#fileMenuBtn', { wait: 300 });
    await L.chooseFile(S, '#btnImportReference', PDF);
    rec.page = await S.p.$eval('#refPageNumber', e => e.value);
    rec.targets = await S.p.$$eval('#refTarget option', os => os.map(o => o.value + ':' + o.textContent.trim()));
    await shot('1-import-dialog');
    await L.click(S, '#refApply', { wait: 3000 }); await L.lesson(S);
    rec.focus = await S.p.evaluate(() => oc.focus);
    const sc = await L.dump(S); rec.scene = sceneLines(sc, /^(boundary|placement) /);
    rec.reference = await T(S, '[data-project-action="reference"]');
    await shot('1-trace-face');
    ok('S1_PDF_PAGE1_ON_NEW_TRACE_FACE', rec.page === '1' && rec.focus && rec.focus.t === 'face' && /第 1 頁/.test(rec.reference || ''), { page: rec.page, focus: rec.focus, reference: rec.reference, scene: rec.scene });
  });

  await step('S2_CALIBRATE', '底圖分頁 →「在底圖上選取兩點」→ 點房間上緣左右兩端（頁面 (30,30)、(230,30)）→ 距離 2000 mm →「套用比例尺」', async rec => {
    await ensureRight('#ulCalibStart');
    await L.click(S, '#ulCalibStart', { wait: 400 });
    for (const [x, y] of [[30, 30], [230, 30]]) await canvasClickSrc(x, y);
    await ensureRight('#ulCalibDist');
    await L.fill(S, '#ulCalibDist', '2000', { tab: false });
    rec.unit = await S.p.$eval('#ulCalibUnit', e => e.value);
    await L.click(S, '#ulCalibApply', { wait: 1500 });
    rec.status = await T(S, '#refCalibrationStatus');
    rec.mmPerUnit = await S.p.evaluate(() => { const a = ReferenceWorkspace.active(oc.focus.id), p = feUlImgToMm(a, 0, 0), q = feUlImgToMm(a, 10, 0); return (q[0] - p[0]) / 10; });
    await shot('2-calibrated');
    ok('S2_CALIBRATED_10MM_PER_PDF_UNIT', Math.abs(rec.mmPerUnit - 10) < 1e-3 && /已校準/.test(rec.status || ''), { mmPerUnit: rec.mmPerUnit, status: rec.status, unit: rec.unit });
  });

  await step('S3_TRACE_ROOM', '「3 選房間／描外環」→「在圖上選房間／框選重取」→ 點房間內 → 核對候選四邊 → 勾「已逐邊核對…」→「確認替換外環，交核心驗證」', async rec => {
    await ensureRight('#refRoomPick');
    const c0 = await cp();
    await L.click(S, '#refRoomPick', { wait: 500 });
    await canvasClickSrc(70, 70);
    await waitFor(S, '!!RoomOutlineWorkspace.snapshot() || !RoomOutlineWorkspace.hasWork', 20000); await L.sleep(800);
    rec.draft = await S.p.evaluate(() => fe.draft && fe.draft.pts);
    await ensureRight('#refRoomConfirm');
    rec.candidate = await T(S, '#refRoomCandidate');
    await shot('3-candidate');
    ok('S3_CANDIDATE_ZERO_WRITE', L.same(c0, await cp()), {});
    await L.click(S, '#refRoomReviewed', { wait: 300 }); await L.click(S, '#refRoomConfirm', { wait: 2500 });
    if (await L.visible(S, '.reference-impact[open] #impact-confirm')) await L.click(S, '.reference-impact[open] #impact-confirm', { wait: 2000 });
    const c1 = await cp(); const out = outlineOf(c1.scene, 1);
    rec.outline = out; rec.edges = edges(out);
    rec.state = await S.p.evaluate(() => ReferenceWorkspace.reconstructionState(1));
    await shot('3-outline-confirmed');
    // 校準 10 mm／單位；PDF 矩形牆線 200×120 單位、線寬 4 → 內緣 196×116 單位 → 1960×1160 mm
    ok('S3_OUTLINE_MATCHES_CALIBRATED_PDF', JSON.stringify(rec.edges) === JSON.stringify([1960, 1160, 1960, 1160]) && c1.undo === c0.undo + 1 && rec.state === 'confirmed', { edges: rec.edges, outline: out, undo: [c0.undo, c1.undo], state: rec.state });
  });

  await step('S4_PLACE_AND_BUILD_SPACE', '屬性 → 位置與朝向「天花」預設 → O.z 3000 →「放置這片面」→「以此面建立空間」→ 俯視 →「確認用途與觀看方向」→「牆底設為 0 mm」→「更新預覽」→ 勾核對 →「建立空間」→「返回畫布」', async rec => {
    await ensureRight('[data-fi-tab="prop"]'); await L.click(S, '[data-fi-tab="prop"]', { wait: 600 });
    rec.beforePlaceControls = (await visibleControls('[data-fi-pane="prop"], #faceInspector')).filter(t => /建立空間|放置/.test(t));
    await L.click(S, '[data-place-preset="天花"]', { wait: 300 });
    await L.fill(S, '#placeOZ', '3000');
    await L.click(S, '#placeSubmit', { wait: 2000 });
    const sc = await L.dump(S); rec.placement = sceneLines(sc, /^placement /);
    ok('S4_FACE_PLACED_CEILING_Z3000', rec.placement.length === 1 && /origin 0 0 3000 u \+x v \+y/.test(rec.placement[0]), rec.placement);
    await ensureRight('[data-fp-build]');
    await L.click(S, '[data-fp-build]', { wait: 2500 });
    rec.smSource = await S.p.$eval('#smSourceSelect', s => s.selectedOptions[0]?.text).catch(() => null);
    rec.projectionView = await S.p.$eval('#smProjectionView', s => s.value).catch(() => null);
    if (await L.visible(S, '#smConfirmProjection')) await L.click(S, '#smConfirmProjection', { wait: 1500 });
    if (!(await L.visible(S, '#smBottomZero')) && await L.visible(S, '#smTabSetup')) await L.click(S, '#smTabSetup', { wait: 600 });
    await L.click(S, '#smBottomZero', { wait: 300 });
    rec.height = await S.p.$eval('#smHeight', e => e.value);
    await L.click(S, '#smPreview', { wait: 5000 });
    rec.summary = await T(S, '#smCommitSummary');
    rec.generated = await S.p.$$eval('#smGeneratedFaces li', ls => ls.map(l => l.textContent.trim()));
    rec.generatedControls = await S.p.$$eval('#smGeneratedFaces :is(button,a,input,select)', es => es.length);
    await shot('4-space-preview');
    await L.check(S, '#smConfirmFaces', true); await L.sleep(300);
    await L.click(S, '#smCreate', { wait: 4000 });
    rec.notice = await T(S, '#smSaveNotice');
    rec.models = await models();
    await shot('4-space-created');
    ok('S4_SPACE_FROM_TRACED_FACE', rec.models.length === 1 && /z 0～3000 mm/.test(rec.summary || '') && /6 個面/.test(rec.summary || ''), { summary: rec.summary, source: rec.smSource, models: rec.models.map(m => ({ name: m.name, source: m.source })) });
    // 下一步要在「天花面」做完成面：3D 空間的頂面能否當作可編輯的面進入下一步？
    const topFace = rec.generated.find(t => /頂面/.test(t));
    observe('S4_SPACE_CEILING_IS_ENTERABLE_FACE', rec.generatedControls > 0, { topFace, generatedControls: rec.generatedControls, note: '生成面清單只有文字，沒有任何控制可把頂面帶到完成面／鋪排' });
    await L.click(S, '#smClose', { wait: 1500 });
    rec.afterClose = await S.p.evaluate(() => oc.focus);
    const sc2 = await L.dump(S);
    rec.sceneBoundaries = sceneLines(sc2, /^boundary /).length;
    ok('S4_SPACE_FACES_NOT_IN_SCENE_INFO', true, { sceneBoundaries: rec.sceneBoundaries, note: '空間模型存在模型庫，場景只有原面 1（資訊項，不判定）' });
  });

  await step('S5_FINISH_AND_FILL', '（面 1＝天花 z=3000）屬性 → 面設定… →「完成面／骨架…」→ 面內工作「完成面與鋪排」→ 來源與本片能力 →「前往既有工程規格準備來源」→ 材料規格 → 新增面材 915×1830×6 → 預覽 → 核對 → 確認 → 返回 → 填完成面框架 → 勾「設定鋪排」→ 選面材、長邊沿 v、起點 320／320、直排 → 建 8 mm 門檻欄位 → 縫 2 → 設定派生宿主 h=33 → 預覽與確認 → 明選「建立跟隨此鋪排的主格／沿 v」→ 預覽與確認', async rec => {
    await enterFace(1);
    const beforeOpen = await cp();
    await openProductWorkspace();
    rec.mode = await S.p.$eval('[data-face-product-mode]', s => s.value);
    // 完成面框架是否從面 1 的放置（origin 0 0 3000、u +x、v +y）帶入
    rec.framePrefill = await S.p.evaluate(() => ['origin.0', 'origin.1', 'origin.2', 'U', 'V', 'N', 'side'].map(k => document.querySelector(`[data-pf-field="${k}"]`)?.value ?? null));
    await shot('5-finish-form-prefill');
    rec.afterOpen = L.strip(await cp());
    // D41：s 是獨立明選輸入。placement 只能預填 O/U/V/N 六欄；沒有高度或側別預設。
    ok('S5_FINISH_FRAME_FROM_FACE_PLACEMENT',
      equalDraft(rec.framePrefill, ['0', '0', '3000', '+X', '+Y', '+Z', '']) && unchanged(beforeOpen, rec.afterOpen),
      { prefill: rec.framePrefill, placement: 'origin 0 0 3000 u +x v +y', before: L.strip(beforeOpen), after: rec.afterOpen });
    await L.fill(S, F('name'), 'E2E 天花完成面');
    rec.beforeMaterialDraft = await draftFields();
    // 面材來源
    const sm = await L.byText(S, '[data-pf-workspace] summary', /來源與本片能力/); if (sm) await L.click(S, sm.sel, { nth: sm.nth, wait: 400 });
    rec.capability = await S.p.evaluate(() => { const d = [...document.querySelectorAll('[data-pf-workspace] details')].find(d => /來源與本片能力/.test(d.querySelector('summary')?.textContent || '')); return d ? d.innerText.replace(/\s+/g, ' ') : null; });
    await L.click(S, A('sources'), { wait: 2500 }); await L.lesson(S);
    await L.click(S, '[data-ew-section="materials"]', { wait: 800 });
    await L.click(S, '[data-ew-new-material="panel"]', { wait: 800 });
    await L.fill(S, '#ewField-material-name', 'E2E 面材 915×1830');
    await L.fill(S, '#ewField-material-width', '915'); await L.fill(S, '#ewField-material-length', '1830'); await L.fill(S, '#ewField-material-thickness', '6');
    await L.click(S, '#ewPreview', { wait: 2500 });
    await L.check(S, '#ewReviewed', true); await L.click(S, '#ewConfirm', { wait: 2500 });
    rec.ewStatus = await T(S, '#ewStatus');
    const beforeMaterialReturn = await cp();
    await L.click(S, '#ewClose', { wait: 2500 });
    await waitFor(S, () => !!document.querySelector('[data-pf-field=name]') &&
      ['editing', 'invalid'].includes(document.querySelector('[data-pf-status]')?.dataset.pfStatus), 20000);
    rec.afterMaterial = { focus: await S.p.evaluate(() => oc.focus), pfVisible: await L.visible(S, '[data-pf-workspace]'), draft: await draftFields(), checkpoint: L.strip(await cp()) };
    await shot('5-after-material-return');
    ok('S5_MATERIAL_RETURNS_TO_FINISH_FORM', rec.afterMaterial.pfVisible &&
      equalDraft(rec.beforeMaterialDraft, rec.afterMaterial.draft) && unchanged(beforeMaterialReturn, rec.afterMaterial.checkpoint), rec.afterMaterial);
    // 若本項失敗，原走查的續走操作只採集其他核對，具名 false 不會被覆蓋。
    if (!rec.afterMaterial.pfVisible) await ensureRight('[data-pf-workspace]');
    if (!(await L.visible(S, '[data-pf-workspace]'))) await openProductWorkspace();
    await L.fill(S, F('name'), 'E2E 天花完成面');
    for (const [i, v] of [[0, '0'], [1, '0'], [2, '3000']]) await L.fill(S, F('origin.' + i), v);
    for (const [k, v] of [['U', '+X'], ['V', '+Y'], ['N', '+Z'], ['side', '1']]) await L.pick(S, F(k), v);
    await L.check(S, F('fill'), true); await L.sleep(500);
    const panel = await S.p.$$eval(F('panel') + ' option', os => (os.find(o => /915×1830/.test(o.text)) || {}).value);
    await L.pick(S, F('panel'), panel);
    await L.pick(S, F('lengthAlong'), 'v');
    for (let i = 0; i < 2; i++) await L.fill(S, F('fillOrigin.' + i), '320');
    await L.pick(S, F('pattern'), 'straight');
    rec.beforeThresholdDraft = await draftFields();
    const priorParameters = (await L.q(S, 'engineering-read')).state.parameters;
    await L.click(S, A('propose-threshold'), { wait: 500 });
    await waitFor(S, "!!document.querySelector('#paramReturnToPanelFill')", 15000);

    const state = () => S.p.evaluate(() => ({
      nav:oc.navigationSequence, focus:oc.focus, selection:oc.selection, selected:oc.sel,
      workspace:!!document.querySelector('[data-pf-workspace]'),
      phase:document.querySelector('[data-pf-status]')?.dataset.pfStatus ?? null,
      name:document.querySelector('[data-pf-field="name"]')?.value ?? null,
      confirmationDisabled:document.querySelector('[data-pf-action="confirm"]')?.disabled ?? null,
      parameterDraft:document.querySelector('[data-param-field] [data-input]')?.value ?? null,
    }));
    const prev=await state(), original=await cp();
    await L.reveal(S,'#paramDiscard');
    await shot('source-discard-before-click');
    const pointer=await Pointer.clickWithProof(S,'#paramDiscard');
    const returned=await waitFor(S,"!!document.querySelector('[data-pf-status=editing]')",15000);
    const next=await state(), current=await cp(), draft=await draftFields();
    const cards=(await L.q(S,'engineering-read')).state.parameters;
    await shot('source-discard-after-click');
    const record={head:process.env.PRODUCT,width:VW,height:VH,prev,next,pointer,returned,
      rawFields:rec.beforeThresholdDraft,returnedFields:draft,original:L.strip(original),current:L.strip(current),
      sameFields:equalDraft(rec.beforeThresholdDraft,draft),sameState:unchanged(original,current),
      noCardWritten:JSON.stringify(priorParameters)===JSON.stringify(cards)};
    L.write('discard.json',record);
    if (!pointer.pass || prev.parameterDraft!=='8' || !record.sameState || !record.noCardWritten)
      throw Error('SOURCE_DISCARD_INVALID_INTERACTION');
    if (process.env.COMPARISON==='repaired') {
      if (!returned || next.phase!=='editing' || next.focus?.t!=='face' || next.focus.id!==1 ||
          next.name!=='E2E 天花完成面' || !next.confirmationDisabled || !record.sameFields)
        throw Error('SOURCE_DISCARD_DID_NOT_RESTORE_RAW_DRAFT');
    } else if(returned || next.workspace || next.nav!==prev.nav+1) {
      throw Error('SOURCE_DISCARD_ORIGINAL_GUARD_NOT_REPRODUCED');
    }
  });
  R.errors=S.errs; await S.b.close();
}
phaseA().then(()=>{
  L.write('phase-A-prefix.json',R);
  if (broken || !fs.existsSync(path.join(O,'discard.json')) || R.checks.some(c=>!c.pass) || R.errors.some(e=>e.startsWith('PAGEERR '))) process.exitCode=1;
}).catch(e=>{console.error(e);process.exitCode=1});
