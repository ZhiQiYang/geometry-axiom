/* X1 real Chromium walkthrough of the full-flow entrance, intentionally red at
 * the first missing handoff. No browser result is claimed by shipping this file.
 * Run only against an explicitly isolated, fresh geometry-web service:
 * GEOMETRY_TEST_URL=http://127.0.0.1:PORT/ GEOMETRY_X1_ISOLATED=1 \
 * GEOMETRY_X1_OUT=/tmp/x1-browser-new node tests/diagnostics/x1_pdf_workflow_browser.cjs
 * GEOMETRY_CHROME may specify the installed Chromium executable.
 * This diagnostic is separate from the P4921 local R02->R03 acceptance module.
 */
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const {chromium} = require('playwright');
const ROOT = path.resolve(__dirname, '../..');
const URL = process.env.GEOMETRY_TEST_URL;
const OUT = process.env.GEOMETRY_X1_OUT;
if (!URL || !OUT || process.env.GEOMETRY_X1_ISOLATED !== '1') {
  throw Error('Explicit isolated URL, GEOMETRY_X1_ISOLATED=1, and new temporary output directory required');
}
const address = new globalThis.URL(URL);
if (!['127.0.0.1', 'localhost', '[::1]'].includes(address.hostname)) throw Error('Dedicated loopback service required');
const relative = path.relative(os.tmpdir(), path.resolve(OUT));
if (!relative || relative.startsWith('..') || path.isAbsolute(relative) || fs.existsSync(OUT)) {
  throw Error('Output must be a new dedicated directory below os.tmpdir()');
}
fs.mkdirSync(OUT, {recursive: true});
const fixture = path.join(ROOT, 'geometry-web/docs/fixtures/issue54-public-rooms.pdf');
const hash = file => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const report = {schema: 'x1-browser-flow-audit/1', acceptance: false, fullFlowComplete: false,
  startedAt: new Date().toISOString(), fixture: {path: fixture, sha256: hash(fixture)},
  source: {script: hash(__filename), app: hash(path.join(ROOT, 'geometry-web/app.js'))},
  checks: [], cases: [], errors: [], blocked: [], acceptedNewProjectDialogs: []};
let browser, page, bid, newProjectDialogs = null;
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const read = expression => page.evaluate(expression);
const wait = expression => page.waitForFunction(expression, null, {timeout: 20000});
function check(name, value, detail) {
  report.checks.push({name, ok: value === true, detail});
  console.log((value === true ? 'PASS ' : 'FAIL ') + name);
  return value === true;
}
function requireCheck(name, value, detail) {
  if (!check(name, value, detail)) throw Error(name);
}
async function settle() {
  await wait(`typeof connection==='object'&&connection.phase==='ready'&&!oc.busy&&!ReferenceWorkspace.busy&&!ReferenceWorkspace.history.group`);
  await page.waitForTimeout(100);
}
async function disclose(selector) {
  for (let i = 0; i < 8; i++) {
    const closed = await page.locator(selector).evaluate(element => {
      for (let parent = element.parentElement; parent; parent = parent.parentElement) {
        if (parent.tagName === 'DETAILS' && !parent.open) {
          return {id: parent.id, text: parent.querySelector(':scope > summary').textContent};
        }
      }
      return null;
    });
    if (!closed) return;
    await (closed.id ? page.locator('#' + closed.id + ' > summary') :
      page.locator('summary').filter({hasText: closed.text}).first()).click();
  }
  throw Error('X1_BROWSER_DETAILS_UNREACHABLE: ' + selector);
}
async function ctl(selector) {await disclose(selector); await page.locator(selector).click(); await settle();}
async function panel() {
  if (await read(`innerWidth<=680&&!document.body.classList.contains('drawer-right-open')`)) await ctl('#workspaceToggleRight');
}
async function sourcePoint(point) {
  const coordinates = await read(`(()=>{const p=ReferenceWorkspace.active(${bid}),
    mm=feUlImgToMm(p,${point[0]},${point[1]}),q=new DOMPoint(...mm).matrixTransform($('faceEditorRoot').getScreenCTM());
    return {x:q.x,y:q.y};})()`);
  await page.mouse.click(coordinates.x, coordinates.y);
  await settle();
}
async function run(width) {
  await page.setViewportSize({width, height: width === 390 ? 844 : 900});
  await ctl('#fileMenuBtn');
  const dirty = await read('ReferenceWorkspace.context().dirty===true');
  // Only this explicit fixture transition may discard this script's prior
  // project. Match the shipping replaceWithEmpty(false) confirmation exactly,
  // including the current dirty-state warning; each allowed text is one-shot.
  const confirmation = '建立一份空白新專案，切換為新的專案識別及「未命名專案」。' +
    (dirty ? '目前尚未保存的變更不會自動寫入檔案。' : '') +
    '本次切換可一步復原；僅保存在本頁的形狀特徵參數不會恢復。確定繼續嗎？';
  newProjectDialogs = {width, messages: new Set([confirmation])};
  if (dirty) newProjectDialogs.messages.add('目前專案有尚未保存的變更。要離開目前專案嗎？');
  try {
    await ctl('#btnNewProject');
    await wait('oc.faces.length===0&&!ReferenceWorkspace.busy');
  } finally {newProjectDialogs = null;}
  await ctl('#fileMenuBtn');
  const choosing = page.waitForEvent('filechooser');
  await ctl('#btnImportReference');
  await (await choosing).setFiles(fixture);
  await wait(`$('referenceDialog').open&&!$('refApply').disabled`);
  await ctl('#refApply');
  await wait(`!$('referenceDialog').open&&!!oc.edit&&!!ReferenceWorkspace.active(oc.edit.bid)`);
  bid = await read('oc.edit.bid');
  await panel(); await ctl('#faceInspectorTabs [data-fi-tab="underlay"]');
  requireCheck('X1_BROWSER_ACTUAL_PDF_IMPORT ' + width,
    await read(`ReferenceWorkspace.active(${bid}).sourceId`) === report.fixture.sha256);
  await ctl('#ulCalibStart');
  await sourcePoint([30, 30]); await sourcePoint([230, 30]);
  await wait('fe.ulCalib?.pts.length===2');
  await disclose('#ulCalibDist'); await page.locator('#ulCalibDist').fill('2000');
  await page.locator('#ulCalibDist').press('Tab'); await settle();
  await ctl('#ulCalibApply');
  await wait(`!!ReferenceWorkspace.active(${bid}).calibration&&!fe.ulCalib`);
  await ctl('#refFit');
  const scale = await read(`ReferenceWorkspace.active(${bid}).mmPerPx`);
  requireCheck('X1_BROWSER_TWO_POINT_SCALE ' + width, Math.abs(scale - 10) < 0.001, scale);
  await ctl('#refRoomPick'); await sourcePoint([70, 70]);
  await wait('!!RoomOutlineWorkspace.snapshot()||!RoomOutlineWorkspace.hasWork');
  await panel();
  const draft = await read('RoomOutlineWorkspace.snapshot()');
  const expected = [[320, 320], [2280, 320], [2280, 1480], [320, 1480]];
  requireCheck('X1_BROWSER_PDF_CANDIDATE ' + width,
    draft?.method === 'pdf-vector' && equal(draft.points, expected), draft);
  await ctl('#refRoomReviewed'); await ctl('#refRoomConfirm');
  await wait('!RoomOutlineWorkspace.hasWork&&!ReferenceWorkspace.busy');
  bid = await read('oc.edit.bid');
  const state = await read(`(async()=>({bid:oc.edit.bid,
    nativePoints:oc.bmap[oc.edit.bid]?.at(0)?.verts,world:(await apiRequest('dump')).text,
    page:(()=>{const p=ReferenceWorkspace.active(oc.edit.bid);return p&&{
      sourceId:p.sourceId,id:p.id,page:p.page,imgW:p.imgW,imgH:p.imgH,mmPerPx:p.mmPerPx,
      x:p.x,y:p.y,rot:p.rot,calibration:p.calibration};})(),room:RoomCollectionWorkspace.roomForBoundary(oc.edit.bid),
    readerCapabilities:GeometryProject.readerCapabilities([],{cutting:true})}))()`);
  requireCheck('X1_BROWSER_REVIEWED_RING_REACHES_NATIVE ' + width, equal(state.nativePoints, expected), state.nativePoints);
  fs.writeFileSync(path.join(OUT, 'room-' + width + '.scene'), state.world);
  await page.screenshot({path: path.join(OUT, 'room-' + width + '.png'), fullPage: true});
  const available = state.readerCapabilities.includes('reconstruction-data/1');
  // Availability is evidence of an entrance, never a fabricated height/RC ->
  // D07 call. A later R13 version requires its actual UI/record adapter here.
  if (available) throw Error('X1_BROWSER_DIAGNOSTIC_R13_ADAPTER_REQUIRED: consume the advertised R13 real UI/record handoff');
  check('X1_BROWSER_R13_HEIGHT_RC_HANDOFF ' + width, available,
    {readerHasCapability: available, expected: 'reconstruction-data/1',
      reason: 'Baseline has no reconstruction-data/1 record writer/reader; no heights or RC values were inferred.',
      owner: 'R13 / PR #468'});
  report.cases.push({width, state, uninterruptedFlowStoppedAt: 'R13'});
  report.blocked.push({width, stages: ['D07 from recorded height/RC', 'R02 on D07 ceiling',
    'R03 from that R02 fill', 'D16 schedule', 'R05 cutting/procurement'],
    reason: 'X1_BROWSER_R13_HEIGHT_RC_HANDOFF'});
}
async function main() {
  const response = await fetch(new globalThis.URL('/runtime', URL));
  if (!response.ok) throw Error('X1_BROWSER_RUNTIME_HTTP: ' + response.status);
  report.runtime = await response.json();
  requireCheck('X1_BROWSER_FRESH_ISOLATED_RUNTIME', report.runtime.fresh === true &&
    path.resolve(report.runtime.root) === ROOT, report.runtime);
  browser = await chromium.launch({executablePath: process.env.GEOMETRY_CHROME || '/usr/bin/chromium',
    headless: true, args: ['--no-sandbox', '--no-proxy-server']});
  const context = await browser.newContext({viewport: {width: 1400, height: 900}});
  page = await context.newPage();
  page.on('pageerror', error => report.errors.push({kind: 'pageerror', message: error.message}));
  page.on('dialog', async dialog => {
    const message = dialog.message();
    if (dialog.type() === 'confirm' && newProjectDialogs?.messages.has(message)) {
      newProjectDialogs.messages.delete(message);
      report.acceptedNewProjectDialogs.push({width: newProjectDialogs.width, type: dialog.type(), message});
      await dialog.accept();
      return;
    }
    report.errors.push({kind: 'unexpected-dialog', type: dialog.type(), message});
    await dialog.dismiss();
  });
  await page.goto(URL); await settle();
  requireCheck('X1_BROWSER_APP_IDENTITY', /構形 Canvas/.test(await page.title()) &&
    await page.locator('#btnImportReference').count() === 1, {url: page.url(), title: await page.title()});
  for (const width of [1400, 390]) await run(width);
  check('X1_BROWSER_NO_EXCEPTIONS', report.errors.length === 0, report.errors);
}
(async () => {
  try {await main();}
  catch (error) {
    report.errors.push({kind: 'setup-or-assertion-error', message: error.stack});
    console.error(error.stack);
    if (page && !page.isClosed()) await page.screenshot({path: path.join(OUT, 'failure.png')}).catch(() => {});
  } finally {
    await browser?.close();
    report.finishedAt = new Date().toISOString();
    report.chromiumRun = !!browser;
    report.exitCode = report.errors.length || report.checks.some(row => !row.ok) ? 1 : 0;
    fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2) + '\n');
    console.log('X1_BROWSER_AUDIT ' + JSON.stringify({fullFlowComplete: false,
      checks: report.checks.length, failures: report.checks.filter(row => !row.ok).length,
      errors: report.errors.length, report: path.join(OUT, 'report.json')}));
    process.exitCode = report.exitCode;
  }
})();
