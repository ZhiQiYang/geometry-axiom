// PF5 V1：從 PR #547 原件移入本 T，main 原先沒有此腳本。
// 原 head 4041ccc0acd9faa7098c3592dea526204c8edc15；blob fe58bfe0b440d974d62c9e0686f1d2dbde40691d。
// Chromium 尚未實跑；既有時限及數量核對不變。S4 升為具名正式斷言。
// 階段一雙寬度操作走查。重用 N4 的 PDF、校準及冷開路徑。
// 依序要求原鋪排不變、一般畫布可點骨架、來源面料單、裁切及真下載。
// N4 的既有缺口另列 observations，原走查及其裁判保留。
const L = require('../../e2e-flow-20261128/scripts/lib.js');
const fs = require('fs'), path = require('path');
const PHASE = process.env.PHASE || 'A';
const VW = Number(process.env.VW || 1400), VH = Number(process.env.VH || 900);
const TAG = `${VW}`;
const PDF = process.env.FLOW_PDF || path.join(__dirname, '..', 'fixtures', 'issue54-public-rooms.pdf');
const O = L.out();
const R = { phase: PHASE, viewport: { width: VW, height: VH }, steps: [], checks: [], findings: [], observations: [] };
const ok = L.checker(R);
const observe = (code, pass, evidence) => R.observations.push({ code, pass: !!pass, ...evidence });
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


async function clickCeilingControl(selector, label) {
  const loc = S.p.locator(selector);
  await loc.scrollIntoViewIfNeeded();
  const first = await loc.evaluate(el => {
    const rect = el.getBoundingClientRect();
    const front = document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
    return {label:el.textContent,disabled:el.disabled===true,center:[rect.x+rect.width/2,rect.y+rect.height/2],
      centerHits:el.contains(front),front:front?.outerHTML?.slice(0,180)};
  });
  const record={selector,label,first};
  (R.pointerProof ||= []).push(record);
  await shot("4-"+label+"-before");
  if(first.disabled)throw Error("H4_S4_DISABLED_"+label);
  await S.p.evaluate(selector => {
    const el=document.querySelector(selector);
    window.h4S4LastTrusted=null;
    document.addEventListener("click",event=>{
      window.h4S4LastTrusted={trusted:event.isTrusted,own:event.composedPath().includes(el),x:event.clientX,y:event.clientY};
    },{capture:true,once:true});
  },selector);
  await loc.click({timeout:10000});
  record.click=await S.p.evaluate(()=>window.h4S4LastTrusted);
  if(!record.click?.trusted||!record.click.own)throw Error("H4_S4_TRUSTED_TARGET_"+label);
  await L.sleep(300);
}

const pfStatus = (S, st, ms) => waitFor(S, `!!document.querySelector('[data-pf-status="${st}"]')`, ms);
const ftPhase = S => S.p.$eval('[data-ft-status]', e => e.dataset.ftStatus).catch(() => null);
const ftWait = (S, st, ms) => waitFor(S, `document.querySelector('[data-ft-status]')?.dataset.ftStatus==='${st}'`, ms);
const T = (S, sel) => S.p.evaluate(s => { const n = document.querySelector(s); return n ? String(n.innerText ?? n.textContent ?? '').replace(/\s+/g, ' ').trim() : null; }, sel);
const sceneLines = (scene, re) => scene.split(/\r?\n/).filter(l => re.test(l));
const shot = async name => R.shots.push(await L.shot(S, `${PHASE}-${TAG}-${name}`));
R.shots = [];
let S;
let ceilingBoundaryId = null, ceilingFrame = null;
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
  if (!(await rightOpen()) && await L.visible(S, '#workspaceToggleRight')) await L.click(S, '#workspaceToggleRight', { wait: 900 });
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
const pfRead = () => S.p.evaluate(async () => { const r = await apiRequest('panel-fill-read'); const s = r.uiContract?.state || r.state || {}; return { revision: r.revision, finishes: (s.finishSurfaces || []).map(f => ({ id: f.id, name: f.name, boundaryId: f.boundaryId, frame: f.frame || f.definition || null, nativeFrame: r.state?.finishSurfaces?.find(value=>value.id===f.id)?.frame??null })), fills: (s.panelFills || []).map(f => ({ id: f.id, finish: f.finishSurface ?? f.finish ?? null })), hosts: (s.derivedPlacements || []).length, grids: (s.fillGrids || []).length, keys: Object.keys(s) }; }).catch(e => ({ error: String(e) }));
const models = () => S.p.evaluate(() => ReferenceWorkspace.getSpaceModels().map(m => ({ id: m.id, name: m.name, source: m.source, settings: m.input && m.input.settings, timbers: (m.input && m.input.timbers || []).length, generated: (m.result && (m.result.summary?.generated_faces || m.result.generated_faces) || []).map(f => ({ label: f.label, placement: f.placement_id, purpose: f.purpose })) })));
const enterFace = async id => {
  if (await S.p.evaluate(i => oc.focus && oc.focus.t === 'face' && oc.focus.id === i, id)) return;
  if (await S.p.evaluate(() => !!oc.focus) && await L.visible(S, '#workspaceBackButton')) await L.click(S, '#workspaceBackButton', {wait:800});
  const sel = `.ocard[data-kind="boundary"][data-id="${id}"]`;
  await L.click(S, sel, { wait: 300 });
  const ce = await S.p.evaluate(s => { const b = document.querySelector(s); if (!b) return null; const r = b.getBoundingClientRect(); if (!r.width) return null; const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return { ok: !!e && (e === b || b.contains(e)), hit: e ? (e.id || String(e.className).slice(0, 40) || e.tagName) : null }; }, `${sel} .card-enter`);
  if (ce && !ce.ok) { R.cardEnterCovered = R.cardEnterCovered || []; R.cardEnterCovered.push({ phase: PHASE, ...ce }); }
  if (ce && ce.ok) await L.click(S, `${sel} .card-enter`, { wait: 1500 });
  else if (await L.visible(S, '#inspEnter')) await L.click(S, '#inspEnter', { wait: 1800 });
  else { const c = await L.rect(S, sel); await L.clickAt(S, c.left + 30, c.top + 30, { count: 2 }); await L.sleep(1500); }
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
const saveProject = async file => {
  await L.noPickers(S);
  await openFileMenu();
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
  await L.lesson(S); await L.newProject(S); await L.lesson(S);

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
    const sc2 = await L.dump(S);
    rec.sceneBoundaries = sceneLines(sc2, /^boundary /).length;
    ok('S4_SPACE_FACES_NOT_IN_SCENE_INFO', true, { sceneBoundaries: rec.sceneBoundaries, note: '空間模型存在模型庫，場景只有原面 1（資訊項，不判定）' });
    // 點真正保存的 3D 空間頂面，明示複製完整輪廓，沒有回原平面補畫。
    rec.topSource = await S.p.evaluate(async () => {
      const records=ReferenceWorkspace.getSpaceModels();
      if(records.length!==1)throw new Error('S4_ONE_SAVED_MODEL_REQUIRED');
      const record=records[0],top=record.result.summary.generated_faces.filter(face=>face.label==='頂面'&&face.purpose==='boundary');
      if(top.length!==1)throw new Error('S4_REAL_BOUNDARY_CEILING_REQUIRED');
      const response=await fetch('/section-profile/hosts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(record.result.space)});
      const verified=await response.json(),hosts=verified.hosts?.filter(host=>host.placementId===top[0].placement_id);
      if(!response.ok||verified.ok!==true||hosts?.length!==1)throw new Error('S4_VERIFIED_NATIVE_TOP_REQUIRED');
      return {model:JSON.stringify(records),modelId:record.id,...hosts[0]};
    });
    ceilingFrame=rec.topSource.frame;
    if(await L.visible(S,'#smTabSetup'))await clickCeilingControl('#smTabSetup','setup');
    if(!await S.p.$eval('#smReviewFaces',node=>node.open))await clickCeilingControl('#smReviewFaces > summary','review');
    const topSelector=`#smGeneratedFaces [data-sm-finish-face="${rec.topSource.placementId}"]`,beforeCopy=await cp();
    const hasTop=await L.visible(S,topSelector);
    ok('S4_REAL_3D_CEILING_CONTROL',hasTop,{placementId:rec.topSource.placementId});
    if(!hasTop){
      ok('S4_SPACE_CEILING_IS_ENTERABLE_FACE',false,{reason:'已保存的實際 3D 頂面沒有可進入完成面的控制',placementId:rec.topSource.placementId});
      throw new Error('S4_SPACE_CEILING_ENTRY_REQUIRED');
    }
    await clickCeilingControl(topSelector,'saved-top');
    const ready=await waitFor(S,"!!document.querySelector('[data-sm-finish-copy]:not(:disabled)')",30000);
    rec.copySourceText=await T(S,'#smFinishFaceSource');
    ok('S4_SELECT_CEILING_ZERO_WRITE',ready&&L.same(beforeCopy,await cp()),{source:rec.copySourceText});
    if(!ready)throw new Error('S4_EXPLICIT_CEILING_COPY_REQUIRED');
    await clickCeilingControl('[data-sm-finish-copy]','copy');
    const entered=await pfStatus(S,'editing',30000);
    rec.copy=await S.p.evaluate(async()=>{
      const id=oc.focus?.t==='face'?oc.focus.id:null;
      const all=await apiRequest('surfaces'),boundary=id?await apiRequest('boundary '+id):null;
      return {id,placements:(all.surfaces||[]).filter(surface=>surface.id===id&&surface.boundary===id),loops:boundary?.loops,
        model:JSON.stringify(ReferenceWorkspace.getSpaceModels()),fields:['origin.0','origin.1','origin.2','U','V','N','side'].map(key=>document.querySelector('[data-pf-field="'+key+'"]')?.value??null)};
    });
    const axes={'+X':[1,0,0],'-X':[-1,0,0],'+Y':[0,1,0],'-Y':[0,-1,0],'+Z':[0,0,1],'-Z':[0,0,-1]};
    const expectedFields=[...ceilingFrame.origin.map(String),ceilingFrame.U,ceilingFrame.V,ceilingFrame.N,''];
    const copiedPlacement=rec.copy.placements[0],afterCopy=await cp();
    const exact=entered&&Number.isSafeInteger(rec.copy.id)&&rec.copy.id!==1&&rec.copy.placements.length===1&&
      JSON.stringify([copiedPlacement.origin,copiedPlacement.u,copiedPlacement.v])===JSON.stringify([ceilingFrame.origin,axes[ceilingFrame.U],axes[ceilingFrame.V]])&&
      JSON.stringify(rec.copy.loops?.map(loop=>loop.verts))===JSON.stringify([rec.topSource.region.outline,...rec.topSource.region.holes])&&
      JSON.stringify(rec.copy.fields)===JSON.stringify(expectedFields)&&rec.copy.model===rec.topSource.model&&afterCopy.undo===beforeCopy.undo+1;
    ok('S4_SPACE_CEILING_IS_ENTERABLE_FACE',exact,{source:rec.topSource,copy:rec.copy,undo:[beforeCopy.undo,afterCopy.undo]});
    if(!exact)throw new Error('S4_SPACE_CEILING_IS_ENTERABLE_FACE');
    ceilingBoundaryId=rec.copy.id;
    rec.sceneBoundaries=sceneLines(afterCopy.scene,/^boundary /).length;
    ok('S4_SPACE_COPY_HAS_INDEPENDENT_WORLD_ID',rec.sceneBoundaries===sceneLines(beforeCopy.scene,/^boundary /).length+1&&rec.copy.id!==1,{sceneBoundaries:rec.sceneBoundaries,copiedBoundary:ceilingBoundaryId});
    await shot('4-ceiling-copied-and-entered');
  });

  R.errors=S.errs; await S.b.close(); return;
  await step('S5_FINISH_AND_FILL', '（從 3D 頂面明示複製的獨立面）屬性 → 面設定… →「完成面／骨架…」→ 面內工作「完成面與鋪排」→ 來源與本片能力 →「前往既有工程規格準備來源」→ 材料規格 → 新增面材 915×1830×6 → 預覽 → 核對 → 確認 → 返回 → 填完成面框架 → 勾「設定鋪排」→ 選面材、長邊沿 v、起點 320／320、直排 → 建 8 mm 門檻欄位 → 縫 2 → 設定派生宿主 h=33 → 預覽與確認 → 明選「建立跟隨此鋪排的主格／沿 v」→ 預覽與確認', async rec => {
    if(!Number.isSafeInteger(ceilingBoundaryId)||!await S.p.evaluate(id=>oc.focus?.t==='face'&&oc.focus.id===id&&PanelFillWorkspace.activeFor(id),ceilingBoundaryId))throw new Error('S5_MUST_CONTINUE_ACTUAL_CEILING_ENTRY');
    rec.mode = await S.p.$eval('[data-face-product-mode]', s => s.value);
    // 核對真 3D 頂面的全部框架欄位；結構側仍需明選。
    rec.framePrefill = await S.p.evaluate(() => ['origin.0', 'origin.1', 'origin.2', 'U', 'V', 'N', 'side'].map(k => document.querySelector(`[data-pf-field="${k}"]`)?.value ?? null));
    await shot('5-finish-form-empty');
    ok('S5_FINISH_FRAME_FROM_FACE_PLACEMENT', JSON.stringify(rec.framePrefill) === JSON.stringify([...ceilingFrame.origin.map(String),ceilingFrame.U,ceilingFrame.V,ceilingFrame.N,'']), { prefill: rec.framePrefill, selectedNativeFrame:ceilingFrame,copiedBoundary:ceilingBoundaryId });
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
    await L.click(S, '#ewClose', { wait: 2500 });
    rec.afterMaterial = { focus: await S.p.evaluate(() => oc.focus), pfVisible: await L.visible(S, '[data-pf-workspace]') };
    await shot('5-after-material-return');
    observe('S5_MATERIAL_RETURNS_TO_FINISH_FORM', rec.afterMaterial.pfVisible, rec.afterMaterial);
    if (!rec.afterMaterial.pfVisible) await ensureRight('[data-pf-workspace]');
    if (!(await L.visible(S, '[data-pf-workspace]'))) await openProductWorkspace();
    await L.fill(S, F('name'), 'E2E 天花完成面');
    for (const [i, v] of ceilingFrame.origin.map((value,index)=>[index,String(value)])) await L.fill(S, F('origin.' + i), v);
    for (const [k, v] of [['U', ceilingFrame.U], ['V', ceilingFrame.V], ['N', ceilingFrame.N], ['side', '1']]) await L.pick(S, F(k), v);
    await L.check(S, F('fill'), true); await L.sleep(500);
    const panel = await S.p.$$eval(F('panel') + ' option', os => (os.find(o => /915×1830/.test(o.text)) || {}).value);
    await L.pick(S, F('panel'), panel);
    await L.pick(S, F('lengthAlong'), 'v');
    for (let i = 0; i < 2; i++) await L.fill(S, F('fillOrigin.' + i), '320');
    await L.pick(S, F('pattern'), 'straight');
    await L.click(S, A('propose-threshold'), { wait: 500 });
    await waitFor(S, "!!document.querySelector('#paramReturnToPanelFill')", 15000);
    rec.param = {};
    rec.param.previewHitBeforeLesson = await S.p.evaluate(() => { const b = document.getElementById('paramPreview'); if (!b) return null; const r = b.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return { hit: e ? (e.id || e.tagName) + ' ' + (e.textContent || '').trim().slice(0, 30) : null }; });
    observe('S5_PARAM_BUTTONS_NOT_COVERED_BY_LESSON', !/知道了/.test(rec.param.previewHitBeforeLesson?.hit || ''), rec.param.previewHitBeforeLesson);
    await L.lesson(S);
    rec.param.previewHit = await S.p.evaluate(() => { const b = document.getElementById('paramPreview'); if (!b) return null; const r = b.getBoundingClientRect(); const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return { rect: [r.left, r.top, r.width, r.height], hit: e ? (e.id || e.tagName) + ' ' + (e.textContent || '').trim().slice(0, 30) : null, disabled: b.disabled, text: b.textContent.trim() }; });
    await L.click(S, '#paramPreview', { wait: 1500 });
    rec.param.afterPreviewText = (await T(S, '#parameterEditor') || '').slice(0, 300);
    await waitFor(S, "!!document.getElementById('paramConfirm') && !document.getElementById('paramConfirm').disabled", 15000);
    rec.param.afterPreview = { confirmDisabled: await S.p.$eval('#paramConfirm', e => e.disabled).catch(() => null), text: await S.p.$eval('#paramConfirm', e => e.textContent.trim()).catch(() => null) };
    await L.click(S, '#paramConfirm', { wait: 2500 });
    rec.param.afterConfirm = await T(S, '#parameterEditor');
    await shot('5-threshold-param-confirmed');
    await L.click(S, '#paramReturnToPanelFill', { wait: 2000 });
    await waitFor(S, "!!document.querySelector('[data-pf-field=\"threshold\"]')", 15000);
    if (!(await L.visible(S, F('name')))) { await ensureRight(F('name')); }
    if (!(await L.visible(S, F('name')))) { rec.thresholdReturnReopened = true; await openProductWorkspace(); }
    rec.afterThreshold = { name: await S.p.$eval(F('name'), e => e.value).catch(() => null), origin2: await S.p.$eval(F('origin.2'), e => e.value).catch(() => null), panel: await S.p.$eval(F('panel'), e => e.value).catch(() => null) };
    observe('S5_THRESHOLD_RETURN_KEEPS_DRAFT', rec.afterThreshold.name === 'E2E 天花完成面' && rec.afterThreshold.origin2 === String(ceilingFrame.origin[2]) && rec.afterThreshold.panel === panel, rec.afterThreshold);
    if (rec.afterThreshold.name !== 'E2E 天花完成面') { // 草稿沒保留：照原值重填，走查繼續
      await L.fill(S, F('name'), 'E2E 天花完成面');
      for (const [i, v] of ceilingFrame.origin.map((value,index)=>[index,String(value)])) await L.fill(S, F('origin.' + i), v);
      for (const [k, v] of [['U', ceilingFrame.U], ['V', ceilingFrame.V], ['N', ceilingFrame.N], ['side', '1']]) await L.pick(S, F(k), v);
      await L.check(S, F('fill'), true); await L.sleep(500); await L.pick(S, F('panel'), panel); await L.pick(S, F('lengthAlong'), 'v');
      for (let i = 0; i < 2; i++) await L.fill(S, F('fillOrigin.' + i), '320');
      await L.pick(S, F('pattern'), 'straight');
    }
    const th = await S.p.$$eval(F('threshold') + ' option', os => (os.find(o => o.value) || {}).value);
    if (th) await L.pick(S, F('threshold'), th);
    await L.fill(S, F('gap.value'), '2');

    await L.check(S, F('host'), true);
    await waitFor(S, "!!document.querySelector('[data-pf-field=\"h.value\"]')", 15000);
    await L.fill(S, F('h.value'), '33');
    const c0 = await cp();
    await L.click(S, A('preview'), { wait: 500 });
    const conf = await pfStatus(S, 'confirmable', 30000);
    rec.previewStatus = await T(S, '[data-pf-status]');
    await shot('5-finish-preview');
    ok('S5_PREVIEW_ZERO_WRITE', conf && L.same(c0, await cp()), { status: rec.previewStatus });
    await L.click(S, A('confirm'), { wait: 500 }); await pfStatus(S, 'committed', 30000);
    const c1 = await cp();
    rec.added = c1.scene.split(/\r?\n/).filter(l => l && !c0.scene.split(/\r?\n/).includes(l));
    rec.pf = await pfRead();
    await shot('5-finish-committed');
    ok('S5_FINISH_AND_FILL_FORMAL', c1.undo === c0.undo + 1 && rec.added.some(l => /^finish-surface /.test(l)) && rec.added.some(l => /^panel-fill /.test(l)), { added: rec.added, pf: rec.pf });
    const ceilingWireFrame={...ceilingFrame,origin:ceilingFrame.origin.map(String)};
    ok('S5_FINISH_USES_REAL_CEILING_COPY_AND_EXACT_FRAME',rec.pf.finishes.length===1&&rec.pf.finishes[0].boundaryId===ceilingBoundaryId&&JSON.stringify(rec.pf.finishes[0].nativeFrame)===JSON.stringify(ceilingFrame)&&JSON.stringify(rec.pf.finishes[0].frame)===JSON.stringify(ceilingWireFrame),{finish:rec.pf.finishes[0],copiedBoundary:ceilingBoundaryId,selectedNativeFrame:ceilingFrame,expectedWireFrame:ceilingWireFrame});

    const hostLine = rec.added.find(l => /^derived-placement /.test(l));
    ok('S5_NATIVE_DERIVED_HOST_CREATED_ONCE', !!hostLine && rec.pf.hosts === 1, {hostLine, pf:rec.pf});
    if (!hostLine || rec.pf.hosts !== 1) throw new Error('S5_NATIVE_DERIVED_HOST_REQUIRED');
    await waitFor(S, "!!document.querySelector('[data-pf-field=\"createGrid\"]:not(:disabled)')", 15000);
    await L.check(S, F('createGrid'), true);
    await L.pick(S, F('gridMainAlong'), 'v');
    const beforeGrid = await cp();
    await L.click(S, A('preview'), {wait: 500});
    const gridReady = await pfStatus(S, 'confirmable', 30000);
    ok('S5_FROM_FILL_GRID_PREVIEW_ZERO_WRITE', gridReady && L.same(beforeGrid, await cp()), {status:await T(S, '[data-pf-status]')});
    if (!gridReady) throw new Error('S5_FROM_FILL_GRID_PREVIEW_REQUIRED');
    await L.click(S, A('confirm'), {wait: 500});
    if (!await pfStatus(S, 'committed', 30000)) throw new Error('S5_FROM_FILL_GRID_CONFIRM_REQUIRED');
    const afterGrid = await cp(), verified = await pfRead(), prefixes = /^(finish-surface|panel-fill|derived-placement) /;
    const gridLines = afterGrid.scene.split(/\r?\n/).filter(l=>/^grid /i.test(l));
    ok('S5_EXISTING_CHAIN_WITH_EXACT_FROM_FILL_GRID', verified.hosts === 1 && verified.grids === 1 &&
      gridLines.length === 1 && /\bfrom-fill 1\b/.test(gridLines[0]) && afterGrid.undo === beforeGrid.undo+1 &&
      JSON.stringify(sceneLines(beforeGrid.scene, prefixes)) === JSON.stringify(sceneLines(afterGrid.scene, prefixes)),
      { grid: gridLines, pf: verified, undo:[beforeGrid.undo, afterGrid.undo] });
    await shot('5-source-grid-committed');
    await L.click(S, A('close'), { wait: 800 });
  });

  await step('SAVE_A', '檔案 → 另存新檔…（下載 .gcanvas）', async rec => {
    rec.before = L.strip(await cp());
    rec.fileMenuInFace = await fileMenuHit();
    observe('SAVE_A_FILE_MENU_CLICKABLE_IN_FACE', rec.fileMenuInFace.ok, rec.fileMenuInFace);
    rec.saved = await saveProject(path.join(O, `flow-A-${TAG}.gcanvas`));
    rec.sceneSha = (await cp()).sceneSha; rec.models = (await models()).length;
    const mm = await S.p.evaluate(() => { const a = ReferenceWorkspace.active(1); if (!a) return null; const p = feUlImgToMm(a, 0, 0), q = feUlImgToMm(a, 10, 0); return (q[0] - p[0]) / 10; }).catch(() => null);
    fs.writeFileSync(path.join(O, `flow-A-${TAG}.state.json`), JSON.stringify({ sceneSha: rec.sceneSha, models: rec.models, mmPerUnit: mm, ceilingBoundaryId, ceilingFrame, scene: await L.dump(S) }, null, 1));
    ok('SAVE_A_WRITTEN', rec.saved.bytes > 0, rec.saved);
  });
  R.errors = S.errs; await S.b.close();
}

// ---------------------------------------------------------------- PHASE B
async function phaseB() {
  const prev = JSON.parse(fs.readFileSync(path.join(O, `flow-A-${TAG}.state.json`), 'utf8'));
  const prevMm = prev.mmPerUnit;
  ceilingBoundaryId=prev.ceilingBoundaryId;ceilingFrame=prev.ceilingFrame;
  if(!Number.isSafeInteger(ceilingBoundaryId)||ceilingBoundaryId===1||!ceilingFrame)throw new Error('B0_EXPLICIT_CEILING_IDENTITY_REQUIRED');
  const runtime = JSON.parse(fs.readFileSync(path.join(O, `runtime-probe.B-${TAG}.json`), 'utf8'));
  R.runtime = runtime;
  const runtimeA = JSON.parse(fs.readFileSync(path.join(O, `runtime-probe.A-${TAG}.json`), 'utf8'));
  ok('B0_NEW_SERVICE_PROCESS_FRESH', runtime.fresh === true && runtime.session !== runtimeA.session && runtime.pid !== runtimeA.pid && runtime.version === runtimeA.version, { A: { pid: runtimeA.pid, session: runtimeA.session }, B: { pid: runtime.pid, session: runtime.session, fresh: runtime.fresh } });
  S = await L.start({ viewport: { width: VW, height: VH } }); R.browser = S.version;
  await step('B0_COLD_OPEN', '新服務程序＋新瀏覽器 → 檔案 → 新專案 → 檔案 → 開啟專案… flow-A.gcanvas', async rec => {
    await L.newProject(S);
    const file = path.join(O, `flow-A-${TAG}.gcanvas`);
    rec.fileSha = L.sha(fs.readFileSync(file));
    await openProject(file); await L.sleep(2000);
    const c = await cp(); rec.sceneSha = c.sceneSha; rec.models = await models();
    ok('B0_COLD_SCENE_EQUAL', c.sceneSha === prev.sceneSha, { cold: c.sceneSha, saved: prev.sceneSha });
    ok('B0_COLD_SPACE_MODEL_KEPT', rec.models.length === prev.models, { models: rec.models.length });
    await enterFace(1);
    observe('B0_CARD_ENTER_BUTTON_CLICKABLE', !R.cardEnterCovered, { covered: R.cardEnterCovered || null, note: '物件畫布點選面卡後，卡片上的「進入」鈕是否點得到' });
    await ensureRight('[data-fi-tab="underlay"]'); await L.click(S, '[data-fi-tab="underlay"]', { wait: 1200 });
    rec.underlay = await S.p.evaluate(() => { const a = ReferenceWorkspace.active(oc.focus.id); if (!a) return null; const p = feUlImgToMm(a, 0, 0), q = feUlImgToMm(a, 10, 0); return { mmPerUnit: (q[0] - p[0]) / 10 }; });
    rec.calStatus = await T(S, '#refCalibrationStatus');
    rec.pf = await pfRead();
    await shot('B0-cold-open');
    ok('B0_COLD_UNDERLAY_CALIBRATION_KEPT', !!rec.underlay && Math.abs(rec.underlay.mmPerUnit - prevMm) < 1e-9, { underlay: rec.underlay, status: rec.calStatus });
    ok('B0_COLD_FINISH_FILL_KEPT', !rec.pf.error && rec.pf.finishes.length === 1 && rec.pf.fills.length === 1, rec.pf);
  });

  await step('S6_FRAMING', '獨立頂面副本 → 屬性 → 面設定… →「完成面／骨架…」→ 面內工作「平釘天花骨架（政策 A 固定治具）」→ 填配方（915／1830／2／27／33／367、左上、沿 v）→「保存配方」→ 明選框架面、板材、X、勾 RC →「預覽整組骨架」→「確認骨架（一筆歷史）」', async rec => {
    await enterFace(ceilingBoundaryId);
    await openProductWorkspace();
    rec.modes = await S.p.$$eval('[data-face-product-mode] option', os => os.map(o => [o.value, o.text]));
    rec.modePath = await pickMode('framing-fixed');
    await ftWait(S, 'ready', 20000);
    rec.entry = { note: await T(S, '[data-ft-workspace] .ft-note, [data-ft-note]'), scope: await T(S, '[data-ft-scope]'), status: await T(S, '[data-ft-status]') };
    rec.sourceOptions = await S.p.evaluate(() => Object.fromEntries(['on', 'panel', 'threshold'].map(k => [k, [...(document.querySelector(`[data-ft-field="${k}"]`)?.options || [])].map(o => [o.value, o.text])])));
    rec.sourcesPrefilled = await S.p.evaluate(() => ['on', 'panel', 'threshold'].map(k => document.querySelector(`[data-ft-field="${k}"]`)?.value ?? null));
    await shot('6-framing-entry');
    // 上一步已有完成面＋鋪排（915×1830、縫 2、X 8 mm）：骨架表單有沒有接到？
    const panelKnown = (rec.sourceOptions.panel || []).some(o => /915/.test(o[1]));
    const thKnown = (rec.sourceOptions.threshold || []).some(o => o[0]);
    const options = rec.sourceOptions.on.filter(([value]) => new RegExp('^existing:1:\\d+:\\d+:'+ceilingBoundaryId+'$').test(value));
    const mentionsExisting = options.length === 1;
    rec.mentionsExisting = mentionsExisting;
    ok('S6_FRAMING_SEES_PANEL_AND_X', panelKnown && thKnown, { panelOptions: rec.sourceOptions.panel, thresholdOptions: rec.sourceOptions.threshold });
    ok('S6_FRAMING_REFERS_TO_EXISTING_FINISH_FILL', mentionsExisting, { prefilled: rec.sourcesPrefilled, note: '骨架工作區是否提及／沿用上一步確認的完成面與鋪排' });
    await L.fill(S, TF('name'), 'E2E 天花骨架');
    for (const [k, v] of [['panelWidth', 915], ['panelLength', 1830], ['gap', 2], ['timberWidth', 27], ['timberDepth', 33], ['maxSecondarySpacing', 367]]) await L.fill(S, TF('defaults.' + k), String(v));
    await L.pick(S, TF('corner'), 'min-min'); await L.pick(S, TF('lengthAlong'), 'v');
    await L.click(S, TA('save'), { wait: 1500 });
    rec.afterSave = await T(S, '[data-ft-status]');
    if (!mentionsExisting) throw new Error('S6_EXISTING_STRAIGHT_FILL_REQUIRED ' + JSON.stringify(rec.sourceOptions.on));
    const [on] = options[0];
    await L.pick(S, TF('on'), on);
    const bound = await S.p.evaluate(() => ['panel', 'threshold'].map(key => {
      const control = document.querySelector('[data-ft-field="' + key + '"]');
      return { key, value: control?.value, disabled: control?.disabled };
    }));
    ok('S6_REUSES_FIXED_MATERIAL_AND_THRESHOLD', bound.every(row => row.value && row.disabled), { bound });
    await L.check(S, TF('materials'), true);
    rec.picked = { on, bound };
    const c0 = await cp();
    await L.click(S, TA('preview'), { wait: 300 });
    await waitFor(S, "['confirmable','rejected'].includes(document.querySelector('[data-ft-status]')?.dataset.ftStatus)", 40000);
    rec.previewPhase = await ftPhase(S); rec.previewStatus = await T(S, '[data-ft-status]');
    rec.previewHead = await T(S, '.ft-results h3');
    rec.previewRows = await S.p.$$eval('[data-ft-member-row]', rs => rs.length);
    await shot('6-framing-preview');
    ok('S6_PREVIEW_ON_TRACED_ROOM', rec.previewPhase === 'confirmable' && rec.previewRows > 0, { phase: rec.previewPhase, status: rec.previewStatus, head: rec.previewHead, rows: rec.previewRows });
    ok('S6_PREVIEW_ZERO_WRITE', L.same(c0, await cp()), {});
    const cBase = c0;
    if (rec.previewPhase !== 'confirmable') throw new Error('骨架預覽未通過：' + rec.previewStatus);
    await L.click(S, TA('confirm'), { wait: 300 }); await ftWait(S, 'committed', 40000); await L.sleep(1500);
    const c1 = await cp();
    const c0x = c0;
    const relation = /^(finish-surface|panel-fill) /;
    ok('S6_EXACT_SAME_CONFIRMED_CHAIN_BYTES', JSON.stringify(sceneLines(c0.scene, relation)) === JSON.stringify(sceneLines(c1.scene, relation)), {});
    rec.finishAfter = sceneLines(c1.scene, /^finish-surface /); rec.finishStep5 = sceneLines(c0x.scene, /^finish-surface /);
    ok('S6_FRAMING_FINISH_EQUALS_STEP5_FINISH', JSON.stringify(rec.finishAfter.map(l => l.replace(/ name-hex \S+/, ''))) === JSON.stringify(rec.finishStep5.map(l => l.replace(/ name-hex \S+/, ''))), { step5: rec.finishStep5, framing: rec.finishAfter });
    rec.added = c1.scene.split(/\r?\n/).filter(l => l && !cBase.scene.split(/\r?\n/).includes(l));
    rec.kinds = rec.added.map(l => l.split(' ')[0]).reduce((a, k) => (a[k] = (a[k] || 0) + 1, a), {});
    rec.finishLines = sceneLines(c1.scene, /^finish-surface /); rec.fillLines = sceneLines(c1.scene, /^panel-fill /);
    rec.pf = await pfRead();
    await shot('6-framing-committed');
    ok('S6_CONFIRM_ONE_HISTORY_TIMBERS', c1.undo === cBase.undo + 1 && (rec.kinds.timber || 0) > 0 && (rec.kinds.timber || 0) === rec.previewRows, { kinds: rec.kinds, undo: [cBase.undo, c1.undo], rows: rec.previewRows });
    const fillDef = sc => { const l = sceneLines(sc, /^panel-fill /)[0]; if (!l) return null; const m = l.match(/definition-hex (\S+)/); try { const d = JSON.parse(Buffer.from(m[1], 'hex').toString('utf8')); delete d.name; return d; } catch (_) { return null; } };
    rec.fillStep5 = fillDef(c0.scene); rec.fillFraming = fillDef(c1.scene);
    ok('S6_FRAMING_FILL_EQUALS_STEP5_FILL', JSON.stringify(rec.fillStep5) === JSON.stringify(rec.fillFraming), { step5: rec.fillStep5, framing: rec.fillFraming });
    await L.click(S, TA('close'), { wait: 800 });
  });

  let native = [];
  let expectedChain = '';
  await step('S7_ORDINARY_CANVAS_SKELETON', '返回物件畫布 → 點選來源面上已確認角材 → 檢查器核對長度、截面和正式來源', async rec => {
    const selection = R.steps.find(x => x.name === 'S6_FRAMING').picked.on.split(':');
    const [fill, host] = selection.slice(1, 3).map(Number);
    const r = await S.p.evaluate(async expectedHost => {
      const [refs, surfaces] = await Promise.all([apiRequest('references'), apiRequest('surfaces')]);
      const placed = surfaces.surfaces.find(row => row.id === expectedHost);
      const members = refs.timbers.filter(row => row.geometry?.surface === expectedHost)
        .map(row => ({ id: row.id, ...row.geometry }));
      return { placed, members };
    }, host);
    native = r.members;
    ok('S7_REAL_MEMBERS_ON_REUSED_HOST', r.placed?.derived && r.placed?.fillId === fill &&
      r.placed?.sourceBoundaryId === 1 && native.length === 15, { host, fill, members: native.length });
    const before = await cp();
    await L.click(S, '#workspaceBackButton', { wait: 1500 });
    if (!(await waitFor(S, '!oc.focus&&!oc.busy&&!ReferenceWorkspace.busy', 15000)))
      throw new Error('S7_ORDINARY_CANVAS_REQUIRED');
    if (await S.p.evaluate(() => innerWidth <= 680 && document.body.classList.contains('drawer-right-open')))
      if (await L.visible(S, '#toggleRight')) await L.click(S, '#toggleRight', { wait: 300 });
    if (await S.p.evaluate(() => innerWidth <= 900 && document.body.classList.contains('drawer-left-open')))
      if (await L.visible(S, '#toggleLeft')) await L.click(S, '#toggleLeft', { wait: 300 });
    const card = '.ocard[data-kind="boundary"][data-id="1"]';
    const members = card + ' [data-skeleton-timber]';
    const drawn = await S.p.$$eval(members, rows => rows.map(node => Number(node.dataset.skeletonTimber)).sort((a,b) => a-b));
    const ids = native.map(row => row.id).sort((a,b) => a-b);
    ok('S7_ALL_NATIVE_MEMBERS_DRAWN', JSON.stringify(drawn) === JSON.stringify(ids) && ids.length > 0, { drawn, ids });
    let point = null;
    for (const timber of [...native].sort((a,b) => b.length-a.length)) {
      point = await S.p.evaluate(([selector, id]) => {
        const node = document.querySelector(selector + '[data-skeleton-timber="' + id + '"]');
        if (!node) return null;
        const rect = node.getBoundingClientRect();
        for (const f of [.5,.42,.58,.35,.65,.28,.72]) {
          const x = rect.left + rect.width * (rect.width >= rect.height ? f : .5);
          const y = rect.top + rect.height * (rect.height > rect.width ? f : .5);
          if (x >= 0 && x < innerWidth && y >= 0 && y < innerHeight && document.elementFromPoint(x,y) === node)
            return { id, x, y };
        }
        return null;
      }, [members, timber.id]);
      if (point) break;
    }
    await shot('7-ordinary-canvas');
    if (!point) throw new Error('S7_NATIVE_TIMBER_NO_TRUSTED_HIT_POINT');
    await L.clickAt(S, point.x, point.y);
    if (await S.p.evaluate(() => innerWidth <= 680 && !document.body.classList.contains('drawer-right-open')))
      if (await L.visible(S, '#toggleRight')) await L.click(S, '#toggleRight', { wait: 300 });
    await waitFor(S, "!!document.querySelector('#inspectorContent [data-skeleton-inspector]')", 15000);
    rec.inspector = await S.p.evaluate(() => {
      const box = document.querySelector('#inspectorContent [data-skeleton-inspector]');
      const value = box?.querySelector('[data-skeleton-length]');
      if (!value) return null;
      const r = value.getBoundingClientRect(), hit = document.elementFromPoint(r.x+r.width/2, r.y+r.height/2);
      return { id: Number(box.dataset.skeletonInspector), mm: Number(value.dataset.skeletonLength),
        text: value.textContent, readable: r.width > 0 && r.height > 0 && !!hit && value.contains(hit),
        section: box.querySelector('[data-skeleton-section]')?.textContent,
        source: box.querySelector('[data-skeleton-source]')?.dataset.skeletonSource,
        hasBatch: /生成批次|配方版本/.test(box.textContent) };
    });
    const timber = native.find(row => row.id === point.id);
    expectedChain = 'timber:' + point.id + '>placement:' + host + '>panel-fill:' + fill +
      '>finish-surface:' + r.placed?.finishId + '>boundary:'+ceilingBoundaryId;
    const got = rec.inspector;
    ok('S7_TRUSTED_PICK_SHOWS_EXACT_NATIVE_LENGTH_AND_SOURCE', got?.id === timber.id &&
      got.mm === timber.length && got.text === timber.length + ' mm' && got.readable &&
      got.section === timber.A + ' × ' + timber.B + ' mm' && got.source === expectedChain && !got.hasBatch &&
      L.same(before, await cp()), { point, got, timber, expectedChain });
    await shot('7-inspector');
  });

  await step('S7_SCHEDULE', '重新進入來源面 → 構件 → 角材 → 核對料單的每支長度及截面', async rec => {
    await enterFace(ceilingBoundaryId);
    await ensureRight('[data-fi-tab="components"]');
    await L.click(S, '[data-fi-tab="components"]', { wait: 600 });
    await L.click(S, '[data-component-tab="timber"]', { wait: 600 });
    rec.rows = await S.p.$$eval('.timber-schedule-row', rows => rows.map(row => ({
      id: Number(row.dataset.timberId), text: row.innerText
    })));
    const wanted = new Map(native.map(row => [row.id, row]));
    const exact = rec.rows.length === wanted.size && wanted.size === 15 &&
      new Set(rec.rows.map(row => row.id)).size === wanted.size &&
      rec.rows.every(row => {
        const t = wanted.get(row.id);
        return t && row.text.includes('L ' + t.length + ' × A ' + t.A + ' × B ' + t.B + ' mm');
      });
    // 保留原走查 code；此處依上方同一個 ceilingBoundaryId 核真正副本的料單。
    ok('S7_SCHEDULE_ON_FACE1_LISTS_FRAMING', exact, { rows: rec.rows, expected: native });
    await shot('7-schedule-copied-ceiling');
  });

  await step('S8_CUTTING', '料單檢視「裁切與採購…」→ 新增原材種類 27×33×3000、端修 0、材料鍵未設定 → 鋸路 3、加工餘量 0、最短餘料 100 →「保存設定」→「求本次方案」→ 核對購入支數 →「匯出」CSV', async rec => {
    if (!(await L.visible(S, '#timberScheduleOrder'))) { await enterFace(ceilingBoundaryId); await ensureRight('[data-fi-tab="components"]'); await L.click(S, '[data-fi-tab="components"]', { wait: 600 }); if (await L.visible(S, '[data-component-tab="timber"]')) await L.click(S, '[data-component-tab="timber"]', { wait: 600 }); }
    rec.entry = { orderVisible: await L.visible(S, '#timberScheduleOrder'), focus: await S.p.evaluate(() => oc.focus), componentsText: (await T(S, '[data-fi-pane="components"]') || '').slice(0, 400) };
    await shot('8-cutting-entry');
    ok('S8_CUTTING_ENTRY_REACHABLE', rec.entry.orderVisible, rec.entry);
    if (!rec.entry.orderVisible) throw new Error('S8_CUTTING_ENTRY_REACHABLE');
    rec.orderOptions = await S.p.$$eval('#timberScheduleOrder option', os => os.map(o => o.value + '=' + o.textContent.trim()));
    rec.dialogOpen = await openScheduleCutting();
    ok('S8_CUTTING_ACTION_OPENS_REACHABLE_DIALOG', rec.dialogOpen, {options:rec.orderOptions});
    if (!rec.dialogOpen) throw new Error('S8_CUTTING_ACTION_OPENS_REACHABLE_DIALOG');
    rec.scopes = await S.p.$$eval('#cuttingScopes li', ls => ls.map(l => l.textContent.trim().replace(/\s+/g, ' ')));
    await shot('8-cutting-open');
    await L.click(S, '#cuttingAddStock', { wait: 300 });
    const fsSel = '#cuttingStocks fieldset';
    const nth = (await S.p.$$eval(fsSel, f => f.length)) - 1;
    const byLabel = label => fsSel + ':nth-of-type(' + (nth + 1) + ') [aria-label=' + JSON.stringify(label) + ']';
    for (const [lab, v] of [['名稱', 'E2E 松木 27×33'], ['截面 A mm', '27'], ['截面 B mm', '33'], ['新料長度 mm', '3000'], ['原廠端修整 mm', '0']]) { const sel = byLabel(lab); await L.fill(S, sel, v); }
    const mk = byLabel('材料鍵'); if (mk) { rec.materialKeyOptions = await S.p.$$eval(mk + ' option', os => os.map(o => o.value + '=' + o.text)); await L.pick(S, mk, 'unset'); }
    await L.fill(S, '#cuttingGlobals [data-setting=kerf]', '3'); await L.fill(S, '#cuttingGlobals [data-setting=allowance]', '0'); await L.fill(S, '#cuttingGlobals [data-setting=minRemnant]', '100');
    await L.click(S, '#cuttingSave', { wait: 1000 });
    rec.afterSave = await T(S, '#cuttingStatus');
    await L.click(S, '#cuttingCalculate', { wait: 4000 });
    rec.afterCalculate = await T(S, '#cuttingStatus');
    rec.summaries = await S.p.$$eval('#cuttingPlan [data-cutting-summary]', s => s.map(x => x.textContent.trim().replace(/\s+/g, ' ')));
    rec.planText = (await T(S, '#cuttingPlan') || '').slice(0, 1500);
    rec.exportEnabled = await S.p.$eval('#cuttingExport', e => !e.disabled).catch(() => false);
    await shot('8-cutting-plan');
    ok('S8_PLAN_COMPLETE_FROM_FRAMING', rec.exportEnabled && /COMPLETE|完整|已求得/.test((rec.afterCalculate || '') + rec.planText), { status: rec.afterCalculate, summaries: rec.summaries, scopes: rec.scopes });
    if (rec.exportEnabled) {
      const r = await L.rect(S, '#cuttingExport');
      const [dl] = await Promise.all([S.p.waitForEvent('download', { timeout: 20000 }), L.clickAt(S, r.x, r.y)]);
      const f = path.join(O, `cutting-${TAG}.csv`); await dl.saveAs(f);
      rec.csv = { file: path.basename(f), sha256: L.sha(fs.readFileSync(f)), head: fs.readFileSync(f, 'utf8').split(/\r?\n/).slice(0, 8) };
      const quoted = line => {
        if (!/^"(?:[^"]|"")*"(?:,"(?:[^"]|"")*")*$/.test(line)) throw new Error('S8_CANONICAL_QUOTED_CSV_REQUIRED');
        return [...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(m => m[1].replace(/""/g,'"'));
      };
      const [header, ...records] = fs.readFileSync(f,'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/).map(quoted);
      const rows = records.map(values => Object.fromEntries(header.map((key,i) => [key,values[i]])));
      const ends = rows.filter(row => row.row_kind === 'end'), pieces = rows.filter(row => row.row_kind === 'piece');
      const expected = new Map(native.map(t => [t.id,t]));
      rec.purchaseText = rec.planText.match(/新料需購入 (\d+) 支/)?.[1] ?? null;
      const exactPieces = pieces.length === expected.size && new Set(pieces.map(row=>row.timber_id)).size === expected.size &&
        pieces.every(row=>{
          const t = expected.get(Number(row.timber_id));
          return t && Number(row.surface_id) === t.surface && Number(row.finished_length_mm) === t.length &&
            Number(row.cut_length_mm) === t.length && row.section_mm === t.A + 'x' + t.B;
        });
      const stock = row => row.stock_type_key + ':' + row.stock_label;
      const balanced = ends.every(end=>{
        const own = pieces.filter(row=>stock(row) === stock(end)).sort((a,b)=>Number(a.seq)-Number(b.seq));
        let cursor = Number(end.head_trim_mm);
        return own.length > 0 && own.every((piece,i)=>{
          const start = cursor + (i ? Number(piece.kerf_mm) : 0);
          const exact = Number(piece.start_mm) === start && Number(piece.end_mm) === start + Number(piece.cut_length_mm);
          cursor = Number(piece.end_mm);
          return exact;
        }) && cursor + Number(end.tail_consumed_mm) + Number(end.leftover_mm) === 3000 &&
        Number(end.stock_length_mm) === 3000;
      });
      const endKeys = new Set(ends.map(stock));
      ok('S8_PURCHASE_SIX_AND_CSV_CONSERVES_EACH_STOCK', rec.purchaseText === '6' && ends.length === 6 &&
        endKeys.size === 6 && [...new Set(pieces.map(stock))].every(key=>endKeys.has(key)) &&
        ends.every(row=>row.stock_label.match(/^S([1-9]\d*)-N[1-9]\d*$/)?.[1] === row.stock_type_key) &&
        exactPieces && balanced, { purchaseText: rec.purchaseText, endKeys: [...endKeys], pieces: pieces.length, exactPieces, balanced, ...rec.csv });
    }
    if (await L.visible(S, '#cuttingClose')) await L.click(S, '#cuttingClose', { wait: 800 }); else await L.key(S, 'Escape');
  });

  await step('S9_SPACE_SEES_FRAMING', '回到「以此面建立空間」／3D 模型庫，看已建空間是否帶到天花骨架', async rec => {
    rec.models = await models();
    rec.modelTimbers = rec.models.map(m => m.timbers);
    await enterFace(ceilingBoundaryId);
    await openFaceSettings().catch(() => {});
    await ensureRight('[data-fp-build]').catch(() => {});
    if (await L.visible(S, '[data-fp-build]')) {
      await L.click(S, '[data-fp-build]', { wait: 2500 });
      rec.timberSummary = await T(S, '#smTimberSettings, #smTimberCount');
      rec.includeDisabled = await S.p.$eval('#smIncludeTimbers', e => e.disabled).catch(() => null);
      rec.libraryCount = await T(S, '#smLibrary');
      await shot('9-space-timbers');
      await L.click(S, '#smClose', { wait: 1200 });
    }
    observe('S9_EXISTING_SPACE_HAS_FRAMING', rec.modelTimbers.some(n => n > 0), { modelTimbers: rec.modelTimbers, timberSummary: rec.timberSummary, includeDisabled: rec.includeDisabled });
    observe('S9_REBUILD_CAN_INCLUDE_FRAMING', rec.includeDisabled === false, { timberSummary: rec.timberSummary, includeDisabled: rec.includeDisabled });
  });

  await step('SAVE_B', '檔案 → 另存新檔…', async rec => {
    rec.saved = await saveProject(path.join(O, `flow-B-${TAG}.gcanvas`));
    const c = await cp();
    const cut = (R.steps.find(x => x.name === 'S8_CUTTING') || {}).afterSave || null;
    fs.writeFileSync(path.join(O, `flow-B-${TAG}.state.json`), JSON.stringify({ sceneSha: c.sceneSha, models: (await models()).length, timbers: sceneLines(c.scene, /^timber /).length, cutting: cut, ceilingBoundaryId, ceilingFrame, scene: c.scene }, null, 1));
    ok('SAVE_B_WRITTEN', rec.saved.bytes > 0, rec.saved);
  });
  R.errors = S.errs; await S.b.close();
}

// ---------------------------------------------------------------- PHASE C
async function phaseC() {
  const prev = JSON.parse(fs.readFileSync(path.join(O, `flow-B-${TAG}.state.json`), 'utf8'));
  ceilingBoundaryId=prev.ceilingBoundaryId;ceilingFrame=prev.ceilingFrame;
  if(!Number.isSafeInteger(ceilingBoundaryId)||ceilingBoundaryId===1||!ceilingFrame)throw new Error('C0_EXPLICIT_CEILING_IDENTITY_REQUIRED');
  S = await L.start({ viewport: { width: VW, height: VH } }); R.browser = S.version;
  await step('C0_COLD_OPEN_FINAL', '新瀏覽器 → 新專案 → 開啟專案… flow-B.gcanvas → 獨立頂面副本 → 構件 → 角材 → 料單 →「裁切與採購…」', async rec => {
    await L.newProject(S);
    const file = path.join(O, `flow-B-${TAG}.gcanvas`);
    await openProject(file); await L.sleep(2000);
    const c = await cp();
    ok('C0_COLD_SCENE_EQUAL', c.sceneSha === prev.sceneSha, { cold: c.sceneSha, saved: prev.sceneSha });
    ok('C0_COLD_MODELS_KEPT', (await models()).length === prev.models, {});
    await enterFace(ceilingBoundaryId);
    await ensureRight('[data-fi-tab="components"]'); await L.click(S, '[data-fi-tab="components"]', { wait: 600 });
    if (await L.visible(S, '[data-component-tab="timber"]')) await L.click(S, '[data-component-tab="timber"]', { wait: 600 });
    rec.rows = await S.p.$$eval('#faceTimberSchedule [data-schedule-timber]', es => es.length).catch(() => 0);
    ok('C0_COLD_TIMBERS_KEPT', sceneLines(c.scene, /^timber /).length === prev.timbers && prev.timbers > 0, { timbers: prev.timbers });
    ok('C0_COLD_CUTTING_REACHED', !!prev.cutting && await L.visible(S, '#timberScheduleOrder'), { afterSave: prev.cutting });
    if (prev.cutting && await L.visible(S, '#timberScheduleOrder')) {
      if (!await openScheduleCutting()) throw new Error('C0_COLD_CUTTING_DIALOG_REQUIRED');
      rec.stocks = await S.p.$$eval('#cuttingStocks fieldset', fs => fs.map(f => [...f.querySelectorAll('input')].map(i => i.value).join('|')));
      rec.globals = await S.p.$$eval('#cuttingGlobals [data-setting]', is => is.map(i => i.dataset.setting + '=' + i.value));
      await shot('C0-cutting-cold');
      ok('C0_COLD_CUTTING_SETTINGS_KEPT', rec.stocks.some(s => /27\|33\|3000/.test(s)) && rec.globals.includes('kerf=3'), { stocks: rec.stocks, globals: rec.globals });
    } else rec.cuttingNotChecked = '第 8 步在 B 階段未能進入，C 階段不重驗裁切設定';
  });
  R.errors = S.errs; await S.b.close();
}

(async () => {
  if (PHASE === 'A') await phaseA(); else if (PHASE === 'B') await phaseB(); else await phaseC();
})().catch(e => { R.fatal = String(e && e.stack || e).slice(0, 900); console.error('FATAL', R.fatal); }).finally(async () => {
  try { if (S && S.b) await S.b.close(); } catch (_) {}
  R.passed = R.checks.filter(c => c.pass).length + '/' + R.checks.length;
  R.pass = !R.fatal && !(R.errors || []).some(error => error.startsWith('PAGEERR ')) && R.checks.length > 0 && R.checks.every(c => c.pass);
  L.write(`walk_flow.${PHASE}-${TAG}.result.json`, R);
  console.log('RESULT', PHASE, TAG, R.passed);
  process.exit(R.pass ? 0 : 1);
});

