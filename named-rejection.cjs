'use strict';
// 這份 .scene 逐位元組取自原 H1 收據的第 28 筆 dump（第 34 筆完全相同）。
// 只透過產品介面匯入、選面、預覽及另存；從 Chromium 收到的 response 讀取裁判資料。
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');

const sceneHash = '2b26693e01148ffa33e1ac015534901dfe1370f8ee87bb54d7de764785b6af78';
const sourceKey = 'existing:803:903:1003:103';
const diagnosticFragments = ['面 #103', '輔助線', '目前 128', '本次新增 8', '上限 128', '刪除', '拆分專案'];
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const field = name => '[data-ft-field="' + name + '"]';
const action = name => '[data-ft-action="' + name + '"]';

function checkImportedWorld(initial, scene) {
  const bytes = Buffer.from(scene);
  assert.ok(bytes.subarray(0, initial.length).equals(initial), 'H1_REJECTION_IMPORTED_CORE_BYTES');
  const positions = bytes.subarray(initial.length).toString('utf8');
  assert.ok(positions.endsWith('\n'), 'H1_REJECTION_POSITION_TERMINATOR');
  const lines = positions.slice(0, -1).split('\n');
  const expected = new Set(['boundary 101','boundary 102','boundary 103',
    'placement 901','placement 902','placement 903','parameter 90']);
  assert.equal(lines.length, expected.size, 'H1_REJECTION_INITIAL_POSITION_COUNT');
  for (const line of lines) {
    const match = /^canvas-pos (boundary|placement|parameter) (\d+) (-?\d+) (-?\d+)$/.exec(line);
    assert.ok(match && Number.isSafeInteger(Number(match[3])) && Number.isSafeInteger(Number(match[4])),
      'H1_REJECTION_POSITION_COORDINATES ' + line);
    assert.ok(expected.delete(match[1] + ' ' + match[2]), 'H1_REJECTION_POSITION_OWNER ' + line);
  }
  assert.equal(expected.size, 0, 'H1_REJECTION_MISSING_POSITION');
}

module.exports = async function verifyNamedRejection({page, helpers, directory, width, capture, observation}) {
  const fixture = path.join(__dirname, 'named-rejection.scene');
  const initial = fs.readFileSync(fixture);
  assert.equal(initial.length, 25108, 'H1_REJECTION_ORIGINAL_FIXTURE_BYTES');
  assert.equal(hash(initial), sceneHash, 'H1_REJECTION_ORIGINAL_FIXTURE_HASH');
  const prefix = 'rejection-' + width;
  const write = (name, value) => fs.writeFileSync(
    path.join(directory, prefix + '-' + name + '.json'), JSON.stringify(value, null, 2) + '\n');
  assert.equal(await page.evaluate(() => innerWidth), width, 'H1_REJECTION_VIEWPORT');
  await helpers.openScene(page, fixture, observation);
  const beforePath = path.join(directory, prefix + '-before.gcanvas');
  const before = await helpers.saveProject(page, beforePath);
  checkImportedWorld(initial, before.scene);
  assert.equal(before.manifest.sceneHash, hash(before.scene), 'H1_REJECTION_BEFORE_MANIFEST_HASH');
  assert.ok(before.manifest.projectId, 'H1_REJECTION_BEFORE_PROJECT');
  await helpers.enterFace(page, 103);
  await helpers.selectSources(page, 103);
  assert.equal(await page.locator(field('on')).inputValue(), sourceKey, 'H1_REJECTION_EXPLICIT_R02');
  assert.equal(await page.locator(field('panel')).inputValue(), '["r03-board",1]', 'H1_REJECTION_FIXED_PANEL');
  assert.equal(await page.locator(field('threshold')).inputValue(), '90:1', 'H1_REJECTION_THRESHOLD');
  assert.ok(await page.locator(field('materials')).isChecked(), 'H1_REJECTION_MATERIAL_CONFIRMED');

  const [response] = await Promise.all([
    page.waitForResponse(r => r.request().method() === 'POST' &&
      new URL(r.url()).pathname === '/framing-template/preview'),
    page.locator(action('preview')).click()
  ]);
  const request = response.request().postDataJSON();
  const reply = await response.json();
  write('native', {http:response.status(), request, reply});
  assert.equal(request.boundaryId, 103, 'H1_REJECTION_TARGET_FACE');
  assert.deepEqual(request.existing, {fillId:803, hostId:903, gridId:1003}, 'H1_REJECTION_TARGET_CHAIN');
  assert.equal(request.definitionFingerprint, sceneHash, 'H1_REJECTION_SAME_NATIVE_WORLD');
  assert.ok(response.ok(), 'H1_REJECTION_TRANSPORT');
  assert.equal(reply.ok, false, 'H1_REJECTION_NATIVE_REFUSAL');
  assert.equal(reply.code, 'CAPACITY', 'H1_REJECTION_NATIVE_CODE');
  assert.equal(reply.status, 'UNSUPPORTED', 'H1_REJECTION_NATIVE_STATUS');
  assert.ok(!Object.hasOwn(reply, 'preview'), 'H1_REJECTION_NO_CANDIDATE');
  const status = page.locator('[data-ft-status="rejected"]');
  await status.waitFor({state:'visible', timeout:15000});
  await status.scrollIntoViewIfNeeded();
  const text = (await status.innerText()).trim();
  const screenshot = await capture(prefix);
  write('display', {width, text, screenshot});
  for (const fragment of diagnosticFragments) {
    assert.ok(reply.error.includes(fragment), 'H1_REJECTION_NATIVE_CHINESE ' + fragment);
    assert.ok(text.includes(fragment), 'H1_REJECTION_VISIBLE_CHINESE ' + fragment);
  }
  assert.ok(await page.locator(action('confirm')).isDisabled(), 'H1_REJECTION_CONFIRM_DISABLED');

  await helpers.leaveFace(page);
  const saved = path.join(directory, prefix + '.gcanvas');
  const {scene, manifest} = await helpers.saveProject(page, saved);
  const lines = scene.split('\n');
  const stored = {bytes:Buffer.byteLength(scene), sha256:hash(scene), manifest:manifest.sceneHash,
    guides:lines.filter(s => s.startsWith('guide ')).length,
    timbers:lines.filter(s => s.startsWith('timber ')).length, project:manifest.projectId};
  assert.ok(Buffer.from(scene).equals(Buffer.from(before.scene)), 'H1_REJECTION_DOWNLOAD_ZERO_WRITE');
  assert.equal(stored.project, before.manifest.projectId, 'H1_REJECTION_SAME_PROJECT');
  assert.equal(stored.manifest, stored.sha256, 'H1_REJECTION_DOWNLOAD_MANIFEST');
  assert.equal(stored.guides, 128, 'H1_REJECTION_RETAINS_GUIDES');
  assert.equal(stored.timbers, 106, 'H1_REJECTION_RETAINS_TWO_FRAMES');
  const baseline = {archive:path.basename(beforePath), archive_sha256:hash(fs.readFileSync(beforePath)),
    world_sha256:before.manifest.sceneHash, project:before.manifest.projectId};
  const report = {width, face:103, source:sourceKey, native_code:reply.code, native_status:reply.status, baseline,
    visible:text, screenshot, archive:path.basename(saved), archive_sha256:hash(fs.readFileSync(saved)), stored};
  write('result', report);
  return report;
};
