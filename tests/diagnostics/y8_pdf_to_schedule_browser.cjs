/* Y8 / X1-S2: uninterrupted, real Chromium UI flow from a repository PDF.
 * All writes use visible controls. Browser evaluation observes product state;
 * it never seeds/replaces a scene, attachment, candidate, model or transaction.
 * The unresolved D07 -> live operation is an explicit failing checkpoint.
 * Downstream stages remain blocked; no fixture is substituted to make them run.
 *
 * GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ GEOMETRY_Y8_ISOLATED=1 \
 * GEOMETRY_Y8_OUT=/tmp/y8-new-run node tests/diagnostics/y8_pdf_to_schedule_browser.cjs
 * Optional GEOMETRY_Y8_ROOT points to the exact service checkout when this file
 * is run outside it. GEOMETRY_CHROME selects the installed Chromium executable.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright');
const ROOT = path.resolve(process.env.GEOMETRY_Y8_ROOT || path.join(__dirname, '../..'));
const APP_URL = process.env.GEOMETRY_TEST_URL;
const OUT = process.env.GEOMETRY_Y8_OUT;
if (!APP_URL || !OUT || process.env.GEOMETRY_Y8_ISOLATED !== '1')
  throw Error('Explicit isolated URL, GEOMETRY_Y8_ISOLATED=1 and a new output directory are required');
const address = new URL(APP_URL);
if (!['127.0.0.1', 'localhost', '[::1]'].includes(address.hostname))
  throw Error('A dedicated loopback service is required');
const relative = path.relative(os.tmpdir(), path.resolve(OUT));
if (!relative || relative.startsWith('..') || path.isAbsolute(relative) || fs.existsSync(OUT))
  throw Error('Output must be a new dedicated directory below os.tmpdir()');
fs.mkdirSync(OUT, {recursive: true});
const hash = file => {
  const digest = crypto.createHash('sha256'), block = Buffer.allocUnsafe(65536);
  const descriptor = fs.openSync(file, 'r');
  try {
    for (let count; (count = fs.readSync(descriptor, block, 0, block.length, null)) > 0;)
      digest.update(block.subarray(0, count));
  } finally {fs.closeSync(descriptor);}
  return digest.digest('hex');
};
const fixture = path.join(ROOT, 'geometry-web/docs/fixtures/issue54-public-rooms.pdf');
const chromePath = process.env.GEOMETRY_CHROME || '/usr/bin/chromium';
const stages = ['PDF import', 'calibration', 'reviewed room', 'R13 confirmed height',
  'explicit world placement', 'R13 to D07', 'D07 saved model', 'D07 to live finish',
  'R02 fill', 'R03 framing', 'D16 schedule', 'R05 procurement'];
const report = {schema: 'y8-pdf-to-schedule-browser/1', acceptance: false,
  fullFlowComplete: false, startedAt: new Date().toISOString(),
  fixture: {path: path.relative(ROOT, fixture), sha256: hash(fixture), bytes: fs.statSync(fixture).size},
  source: {root: ROOT, head: execFileSync('git', ['rev-parse', 'HEAD'], {cwd: ROOT, encoding: 'utf8'}).trim(),
    script: hash(__filename), app: hash(path.join(ROOT, 'geometry-web/app.js')),
    reconstruction: hash(path.join(ROOT, 'geometry-web/reconstruction-workspace.js')),
    space: hash(path.join(ROOT, 'geometry-web/space-workspace.js'))},
  cases: [], checks: [], errors: [], dialogs: []};
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const save = (name, value) => fs.writeFileSync(path.join(OUT, name), JSON.stringify(value, null, 2) + '\n');
class ProductStop extends Error { constructor(name) { super(name); this.name = 'ProductStop'; } }
let browser, chromiumRan = false;
function check(testCase, name, ok, detail = null) {
  const row = {width: testCase?.width ?? null, name, ok: ok === true, detail};
  report.checks.push(row); testCase?.checks.push(row);
  console.log((row.ok ? 'PASS ' : 'FAIL ') + name + (testCase ? ' ' + testCase.width : ''));
  return row.ok;
}
function requireCheck(testCase, name, ok, detail) {
  if (!check(testCase, name, ok, detail)) throw new ProductStop(name);
}
async function run(width) {
  const testCase = {width, height: width === 390 ? 844 : 900, checks: [], observations: {},
    stages: stages.map(name => ({name, status: 'blocked'})), requests: [], errors: [], firstFailure: null};
  report.cases.push(testCase);
  const context = await browser.newContext({viewport: {width, height: testCase.height}});
  const page = await context.newPage();
  page.setDefaultTimeout(20000);
  let bid = null, allowedDialogs = null;
  const read = expression => page.evaluate(expression);
  const wait = expression => page.waitForFunction(expression, null, {timeout: 20000});
  const passed = name => {testCase.stages.find(stage => stage.name === name).status = 'passed';};
  const feature = "ReferenceWorkspace.readFeatureAttachment('reconstruction-data')";
  const record = feature + '.records.at(0)';
  page.on('pageerror', error => testCase.errors.push({kind: 'pageerror', message: error.message}));
  page.on('request', request => {
    const url = new URL(request.url());
    if (url.origin === address.origin && request.method() !== 'GET') {
      const body = request.postData() || '';
      testCase.requests.push({method: request.method(), path: url.pathname,
        bytes: Buffer.byteLength(body), body: body.length < 12000 ? body : null,
        sha256: crypto.createHash('sha256').update(body).digest('hex')});
    }
  });
  page.on('dialog', async dialog => {
    const message = dialog.message(), expected = dialog.type() === 'confirm' && allowedDialogs?.has(message);
    report.dialogs.push({width, type: dialog.type(), message, accepted: !!expected});
    if (expected) {allowedDialogs.delete(message); await dialog.accept();}
    else {testCase.errors.push({kind: 'unexpected-dialog', type: dialog.type(), message}); await dialog.dismiss();}
  });
  async function settle() {
    await wait("typeof connection==='object'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group");
    await read('new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true))))');
  }
  async function disclose(selector) {
    for (let i = 0; i < 12; i++) {
      const closed = await page.locator(selector).evaluate(element => {
        const parents = [];
        for (let p = element.parentElement; p; p = p.parentElement)
          if (p.tagName === 'DETAILS' && !p.open) parents.unshift({id: p.id, text: p.querySelector(':scope > summary').textContent});
        return parents[0] || null;
      });
      if (!closed) return;
      await (closed.id ? page.locator('#' + closed.id + ' > summary') :
        page.locator('summary').filter({hasText: closed.text}).first()).click();
    }
    throw Error('Y8_TEST_DETAILS_UNREACHABLE: ' + selector);
  }
  async function ctl(selector) {await disclose(selector); await page.locator(selector).click(); await settle();}
  async function input(selector, value) {
    await disclose(selector); await page.locator(selector).fill(value);
    await page.locator(selector).press('Tab'); await settle();
  }
  async function select(selector, value) {
    await disclose(selector); await page.locator(selector).selectOption(value); await settle();
  }
  async function panel(open = true) {
    if (await read(`innerWidth<=680&&document.body.classList.contains('drawer-right-open')!==${open}`))
      await ctl('#workspaceToggleRight');
  }
  async function sourcePoint(point) {
    await panel(false);
    const coordinates = await read(`(()=>{const p=ReferenceWorkspace.active(${bid}),
      mm=feUlImgToMm(p,${point[0]},${point[1]}),q=new DOMPoint(...mm).matrixTransform($('faceEditorRoot').getScreenCTM());
      const hit=document.elementFromPoint(q.x,q.y);return {x:q.x,y:q.y,hit:!!hit?.closest('#faceEditorSvg'),hitTag:hit?.tagName,hitId:hit?.id};})()`);
    requireCheck(testCase, 'Y8_PDF_POINT_IS_VISIBLE', coordinates.x >= 0 && coordinates.y >= 0 &&
      coordinates.x < width && coordinates.y < testCase.height && coordinates.hit, coordinates);
    await page.mouse.click(coordinates.x, coordinates.y); await settle();
  }
  async function capture() {
    return read(`(async()=>({bid:oc.edit?.bid,focus:oc.focus,
      world:(await apiRequest('dump')).text,room:RoomCollectionWorkspace.roomForBoundary(${bid}),
      page:(()=>{const p=ReferenceWorkspace.active(${bid});return p&&{sourceId:p.sourceId,id:p.id,page:p.page,
        imgW:p.imgW,imgH:p.imgH,mmPerPx:p.mmPerPx,x:p.x,y:p.y,rot:p.rot,calibration:p.calibration};})(),surfaces:oc.surfs,
      reconstruction:${feature},models:ReferenceWorkspace.getSpaceModels(),
      history:{undo:ReferenceWorkspace.history.undo.length,redo:ReferenceWorkspace.history.redo.length}}))()`);
  }
  try {
    await page.goto(APP_URL); await settle();
    requireCheck(testCase, 'Y8_APP_IDENTITY', /構形 Canvas/.test(await page.title()) && await page.locator('#btnImportReference').count() === 1);
    await ctl('#fileMenuBtn');
    const dirty = await read('ReferenceWorkspace.context().dirty===true');
    allowedDialogs = new Set(['建立一份空白新專案，切換為新的專案識別及「未命名專案」。' +
      (dirty ? '目前尚未保存的變更不會自動寫入檔案。' : '') +
      '本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？']);
    if (dirty) allowedDialogs.add('目前專案有尚未保存的變更。要離開目前專案嗎？');
    try {await ctl('#btnNewProject'); await wait('oc.faces.length===0&&!ReferenceWorkspace.busy');}
    finally {allowedDialogs = null;}
    await ctl('#fileMenuBtn');
    const choosing = page.waitForEvent('filechooser'); await ctl('#btnImportReference');
    await (await choosing).setFiles(fixture);
    await wait("$('referenceDialog').open&&!$('refApply').disabled");
    await ctl('#refApply');
    await wait("!$('referenceDialog').open&&!!oc.edit&&!!ReferenceWorkspace.active(oc.edit.bid)");
    bid = await read('oc.edit.bid'); await panel(); await ctl('#faceInspectorTabs [data-fi-tab="underlay"]');
    requireCheck(testCase, 'Y8_REPO_PDF_BYTES_REACH_SOURCE', await read(`ReferenceWorkspace.active(${bid}).sourceId`) === report.fixture.sha256);
    passed('PDF import');
    await ctl('#ulCalibStart'); await sourcePoint([30, 30]); await sourcePoint([230, 30]);
    await wait('fe.ulCalib?.pts.length===2'); await panel(); await input('#ulCalibDist', '2000');
    await ctl('#ulCalibApply'); await wait(`!!ReferenceWorkspace.active(${bid}).calibration&&!fe.ulCalib`);
    await ctl('#refFit');
    const scale = await read(`ReferenceWorkspace.active(${bid}).mmPerPx`);
    requireCheck(testCase, 'Y8_TWO_POINT_SCALE_IS_EXACT_INPUT', Math.abs(scale - 10) < 0.001, scale);
    passed('calibration');
    await ctl('#refRoomPick'); await sourcePoint([70, 70]);
    await wait('!!RoomOutlineWorkspace.snapshot()||!RoomOutlineWorkspace.hasWork'); await panel();
    const draft = await read('RoomOutlineWorkspace.snapshot()');
    const expected = [[320, 320], [2280, 320], [2280, 1480], [320, 1480]];
    requireCheck(testCase, 'Y8_PDF_VECTOR_ROOM_CANDIDATE', draft?.method === 'pdf-vector' && equal(draft.points, expected), draft);
    await ctl('#refRoomReviewed'); await ctl('#refRoomConfirm');
    await wait('!RoomOutlineWorkspace.hasWork&&!ReferenceWorkspace.busy'); bid = await read('oc.edit.bid');
    const nativePoints = await read(`oc.bmap[${bid}]?.at(0)?.verts`);
    requireCheck(testCase, 'Y8_SAME_REVIEWED_RING_REACHES_NATIVE', equal(nativePoints, expected), nativePoints);
    testCase.observations.room = await capture();
    fs.writeFileSync(path.join(OUT, 'room-' + width + '.scene'), testCase.observations.room.world);
    passed('reviewed room'); await page.screenshot({path: path.join(OUT, 'room-' + width + '.png')});
    await panel(); await ctl('#faceInspectorTabs [data-fi-tab="underlay"]');
    requireCheck(testCase, 'Y8_R13_RECORD_EDITOR_PRESENT', await page.locator('#rdPanel').count() === 1);
    await ctl('#rdAdd'); await wait(`${feature}?.records.length===1`);
    await input('#rdName', 'Y8 PDF 房間高度');
    await select('#rdBottomUnit', 'mm'); await input('#rdBottomRaw', '-100');
    await select('#rdBottomBasis', 'world-z'); await input('#rdBottomNote', '本例人工明示世界 Z 零點，不從 PDF 推定');
    await select('#rdHeightUnit', 'cm'); await input('#rdHeightRaw', '270.0');
    await select('#rdTopUnit', 'mm'); await select('#rdTopBasis', 'world-z');
    await input('#rdTopNote', '與底高採相同世界 Z 基準，頂高須另行確認');
    await ctl('#rdConfirmBottom'); await ctl('#rdConfirmHeight'); await ctl('#rdConfirmDerived');
    requireCheck(testCase, 'Y8_HEIGHT_REMAINS_CONFIRMED_RECORD', await read(`${record}.fields.bottom.confirmation.value===-100&&${record}.fields.height.raw==='270.0'&&${record}.fields.height.confirmation.value===2700&&${record}.fields.top.confirmation.value===2600`));
    testCase.observations.height = await capture(); passed('R13 confirmed height');
    const beforeHandoff = await capture(); await ctl('#rdAdopt');
    const placementInput = page.locator('#faceInspectorContent #placeOX');
    const placementOpened = await placementInput.isVisible();
    requireCheck(testCase, 'Y8_R13_UNPLACED_ROOM_REACHES_EXISTING_PLACEMENT', placementOpened,
      {status: await read("document.querySelector('#rdStatus')?.textContent||null"),
        activeElement: await read('document.activeElement?.id'), originalBoundary: bid});
    const afterHandoff = await capture();
    requireCheck(testCase, 'Y8_PLACEMENT_NAVIGATION_ZERO_WRITE', beforeHandoff.world === afterHandoff.world &&
      equal(beforeHandoff.reconstruction, afterHandoff.reconstruction) && equal(beforeHandoff.history, afterHandoff.history));
    await input('#faceInspectorContent #placeOX', '140'); await input('#faceInspectorContent #placeOY', '-300');
    await input('#faceInspectorContent #placeOZ', '2500');
    await select('#faceInspectorContent #placeU', '+x'); await select('#faceInspectorContent #placeV', '+y');
    await ctl('#faceInspectorContent #placeSubmit');
    await wait(`!!oc.surfs.find(s=>s.boundary===${bid})`);
    const surface = await read(`oc.surfs.find(s=>s.boundary===${bid})`);
    requireCheck(testCase, 'Y8_WORLD_FRAME_IS_EXPLICIT_USER_INPUT', equal(surface.origin, [140, -300, 2500]) &&
      equal(surface.u, [1, 0, 0]) && equal(surface.v, [0, 1, 0]), surface);
    passed('explicit world placement');
    await ctl('#faceInspectorTabs [data-fi-tab="underlay"]');
    await disclose('#rdAdopt');
    const afterPlace = await capture();
    requireCheck(testCase, 'Y8_SAME_HEIGHT_RECORD_AFTER_PLACEMENT', equal(afterPlace.reconstruction, beforeHandoff.reconstruction));
    await ctl('#rdAdopt');
    await wait("$('smWorkspace').open&&SpaceModelWorkspace.snapshot().phase==='ready'");
    const handoff = await read("({bottom:$('smBottom').value,height:$('smHeight').value,thickness:$('smThickness').value,walls:$('smWallsEnabled').checked,source:SpaceModelWorkspace.snapshot()})");
    requireCheck(testCase, 'Y8_R13_VALUES_REACH_D07_WITHOUT_REENTRY', handoff.bottom === '-100' && handoff.height === '2700' &&
      handoff.thickness === '' && handoff.walls === false, handoff);
    testCase.observations.d07Handoff = handoff; passed('R13 to D07');
    await select('#smProjectionView', 'top'); await ctl('#smConfirmProjection');
    await wait(`ReferenceWorkspace.getFaceProjection(${bid},${surface.id})?.view==='top'`);
    await select('#smFloor', 'boundary'); await select('#smCeiling', 'boundary');
    requireCheck(testCase, 'Y8_D07_HAS_THE_FOUR_TRACED_EDGES', await page.locator('[data-sm-edge]').count() === nativePoints.length);
    for (let edge = 0; edge < nativePoints.length; edge++) {
      const selector = '[data-sm-edge="' + edge + '"]';
      await disclose(selector); await page.locator(selector).setChecked(true); await settle();
    }
    await ctl('#smReconstructionSubset'); await ctl('#smPreview');
    await wait("SpaceModelWorkspace.snapshot().phase==='preview'");
    const preview = await read('SpaceModelWorkspace.snapshot().resultSummary');
    requireCheck(testCase, 'Y8_D07_PREVIEW_USES_RECORDED_HEIGHT', preview.bottom === -100 && preview.top === 2600 && preview.closed === true, preview);
    const confirmedHeight = beforeHandoff.reconstruction.records[0].fields.height.confirmation.value;
    if (!nativePoints.every(point => point.length === 2 && point.every(Number.isSafeInteger)) ||
        !Number.isSafeInteger(confirmedHeight) || confirmedHeight <= 0)
      throw Error('Y8_ORACLE_REQUIRES_SAFE_INTEGER_RING_AND_POSITIVE_HEIGHT');
    // Independently integrate the actual native ring, retaining exact integer
    // arithmetic and either winding. This fixture must have integral mm^2 area.
    let signedTwiceArea = 0n;
    for (let i = 0; i < nativePoints.length; i++) {
      const a = nativePoints[i], b = nativePoints[(i + 1) % nativePoints.length];
      signedTwiceArea += BigInt(a[0]) * BigInt(b[1]) - BigInt(b[0]) * BigInt(a[1]);
    }
    const twiceArea = signedTwiceArea < 0n ? -signedTwiceArea : signedTwiceArea;
    if (twiceArea === 0n || twiceArea % 2n !== 0n)
      throw Error('Y8_ORACLE_REQUIRES_NONZERO_INTEGRAL_RING_AREA');
    const area = twiceArea / 2n;
    // The model contract serializes exact mm^3 as decimal text, not a float.
    const expectedVolume = (area * BigInt(confirmedHeight)).toString();
    requireCheck(testCase, 'Y8_PDF_AREA_TIMES_CONFIRMED_HEIGHT_REACHES_MODEL', preview.volume_mm3 === expectedVolume,
      {nativePoints, signedTwiceArea: signedTwiceArea.toString(), area: area.toString(), confirmedHeight,
        expectedVolume, actualVolume: preview.volume_mm3});
    await ctl('#smConfirmFaces'); await ctl('#smCreate');
    await wait(`ReferenceWorkspace.getSpaceModels().length===1&&${feature}.reviews.length===1`);
    const built = await capture(), model = built.models[0], review = built.reconstruction.reviews[0];
    requireCheck(testCase, 'Y8_SAVED_MODEL_USES_SAME_PDF_ROOM_AND_HEIGHT', model.source.boundary_id === bid &&
      model.source.placement_id === surface.id && model.input.settings.bottom === -100 &&
      model.input.settings.height === 2700 && review.modelId === model.id &&
      equal(built.reconstruction.records, beforeHandoff.reconstruction.records), {source: model.source, settings: model.input.settings, review});
    requireCheck(testCase, 'Y8_D07_SNAPSHOT_DOES_NOT_REWRITE_LIVE_WORLD', built.world === afterPlace.world);
    testCase.observations.savedModel = built;
    save('saved-model-' + width + '.json', model); fs.writeFileSync(path.join(OUT, 'live-after-model-' + width + '.scene'), built.world);
    passed('D07 saved model'); await page.screenshot({path: path.join(OUT, 'model-' + width + '.png')});
    await ctl('#smLibrary');
    const card = page.locator('.sm-model-card').filter({has: page.locator('[data-sm-open-model="' + model.id + '"]')});
    const actions = await card.locator('button').allTextContents();
    testCase.observations.modelActions = actions;
    // This assertion intentionally documents the unimplemented, unapproved
    // handoff. It is not acceptance of a UI name or of any future adoption
    // semantics. A later approved slice must replace this checkpoint with its
    // complete real transaction and continue using exactly this model output.
    requireCheck(testCase, 'Y8_D07_MODEL_TO_LIVE_FINISH_ENTRY', actions.some(label => /(?:取值|依此模型面).*建立.*完成面/.test(label)),
      {modelId: model.id, actualActions: actions, liveWorldUnchanged: built.world === afterPlace.world,
        owner: 'D07 -> live finish: candidate clause approval, then X1 follow-up T/P',
        unverified: 'No live finish, fill, framing, schedule or procurement was created from this model.'});
    throw Error('Y8_APPROVED_DOWNSTREAM_ADAPTER_REQUIRED: an entrance alone cannot prove the full chain');
  } catch (error) {
    testCase.firstFailure = {kind: error instanceof ProductStop ? 'named-assertion' : 'harness-or-product-execution', message: error.message};
    if (!(error instanceof ProductStop)) {testCase.errors.push({kind: 'execution', stack: error.stack}); console.error(error.stack);}
    const firstBlocked = testCase.stages.find(stage => stage.status === 'blocked');
    if (firstBlocked) {firstBlocked.status = 'failed'; firstBlocked.assertion = error.message;}
    for (const stage of testCase.stages.filter(stage => stage.status === 'blocked')) stage.blockedBy = error.message;
    await page.screenshot({path: path.join(OUT, 'stop-' + width + '.png')}).catch(() => {});
    fs.writeFileSync(path.join(OUT, 'stop-' + width + '.html'), await page.content().catch(() => ''));
    testCase.observations.final = await capture().catch(error => ({captureError: error.message}));
  } finally {
    check(testCase, 'Y8_NO_BROWSER_EXCEPTIONS', testCase.errors.length === 0, testCase.errors);
    save('case-' + width + '.json', testCase); await context.close();
  }
}
(async () => {
  try {
    const response = await fetch(new URL('/runtime', APP_URL));
    if (!response.ok) throw Error('Y8_RUNTIME_HTTP: ' + response.status);
    report.runtime = await response.json();
    requireCheck(null, 'Y8_FRESH_ISOLATED_RUNTIME', report.runtime.fresh === true && path.resolve(report.runtime.root) === ROOT, report.runtime);
    report.chromiumExecutable = {path: chromePath, bytes: fs.statSync(chromePath).size, sha256: hash(chromePath)};
    report.chromiumLaunch = {executablePath: chromePath, headless: true,
      args: ['--no-sandbox', '--no-proxy-server', '--no-zygote', '--in-process-gpu', '--single-process']};
    // A constrained headless host uses one Chromium process. Each viewport
    // still starts and closes its own browser; no context or profile is reused.
    report.browserIsolation = 'fresh browser and profile per viewport; sequential';
    for (const width of [1400, 390]) {
      browser = await chromium.launch(report.chromiumLaunch); chromiumRan = true;
      report.chromiumVersion = browser.version();
      try {await run(width);}
      finally {await browser.close(); browser = null;}
    }
  } catch (error) {report.errors.push({kind: 'setup', stack: error.stack}); console.error(error.stack);}
  finally {
    await browser?.close(); report.finishedAt = new Date().toISOString(); report.chromiumRun = chromiumRan;
    report.exitCode = report.errors.length || report.cases.some(row => row.errors.length) || report.checks.some(row => !row.ok) ? 1 : 0;
    save('report.json', report);
    console.log('Y8_BROWSER_REPORT ' + JSON.stringify({fullFlowComplete: report.fullFlowComplete, checks: report.checks.length,
      failures: report.checks.filter(row => !row.ok).length, errors: report.errors.length + report.cases.reduce((sum, row) => sum + row.errors.length, 0),
      report: path.join(OUT, 'report.json')}));
    process.exitCode = report.exitCode;
  }
})();
