'use strict';
/* Extend the real PR #547 walk without changing historical evidence. Usage:
 * PHASE=A|B|C VW=1400|390 APP_URL=... OUT=... FLOW_PDF=... node this-file
 *   [--source-walk /absolute/path/to/PR547/scripts/walk_flow.js]
 * The default is the byte-identical PR547 source fixture delivered with T.
 * Keep the original new-service/new-browser A/B/C orchestration and probes.
 * --emit FILE writes the exact extended script for inspection; it does not run.
 * Chromium execution is intentionally separate from Node structure checks. */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const Module = require('node:module');
const H3 = require('../../geometry-web/h3_space_flow_test.js');
const SOURCE_SHA256 = '947b7334a193ca7b5c656eae0d8009101aee8195f1dff2fc97978d615504fec8';
const S9 = ['S9_EXISTING_SPACE_HAS_FRAMING', 'S9_REBUILD_CAN_INCLUDE_FRAMING'];
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const literalChecks = source => [...source.matchAll(/\bok\('([^']+)'/g)].map(match => match[1]);
function replaceOnce(source, before, after) {
  if (source.split(before).length !== 2) throw Error('H3_WALK_UNIQUE_ANCHOR_REQUIRED ' + before.slice(0, 80));
  return source.replace(before, after);
}

function driver(context) {
  const {S, L, waitFor, enterFace, openFaceSettings, ensureRight, shot, ok} = context;
  const read = expression => S.p.evaluate(expression);
  const click = selector => L.click(S, selector, {wait: 500});
  const wait = async expression => {
    if (!await waitFor(S, expression, 30000)) throw Error('H3_UI_WAIT ' + expression);
  };
  return {read, click, wait, check: ok, shot,
    checkbox: (selector, value) => L.check(S, selector, value),
    choose: (selector, value) => L.pick(S, selector, String(value)),
    state: async () => {const c = await L.checkpoint(S); return {scene: c.scene, undo: c.undo, redo: c.redo};},
    openBuild: async () => {
      await enterFace(1); await openFaceSettings(); await ensureRight('[data-fp-build]');
      await click('[data-fp-build]');
      await wait('document.querySelector("#smWorkspace")?.open===true&&SpaceModelWorkspace.snapshot().phase==="ready"');
      if (await L.visible(S, '#smTabSetup')) await click('#smTabSetup');
    },
    undo: async () => {await click('#faceUndoButton'); await wait('!oc.busy&&!ReferenceWorkspace.busy');},
    redo: async () => {await click('#faceRedoButton'); await wait('!oc.busy&&!ReferenceWorkspace.busy');}
  };
}

async function runS9(context, beforeModels, native) {
  const filename = path.join(context.O, 'h3-space-' + context.TAG + '.json');
  // A failed retry must not leave the previous run's successful sidecar behind.
  fs.rmSync(filename, {force: true});
  const result = await H3.runSpaceChecks(driver(context), beforeModels, native);
  if (result.pass === true && result.record) fs.writeFileSync(filename, JSON.stringify(result, null, 2) + '\n');
  return result;
}

async function runCold(context) {
  const d = driver(context);
  let saved = null, sourceError = null;
  try { saved = JSON.parse(fs.readFileSync(path.join(context.O, 'h3-space-' + context.TAG + '.json'), 'utf8')); }
  catch (error) { sourceError = String(error?.message || error); }
  const accepted = saved?.pass === true && saved.error === null && !!saved.record &&
    Array.isArray(saved.native) && saved.native.length > 0;
  d.check('H3_COLD_S9_SUCCESS_REQUIRED', accepted, {error: sourceError || saved?.error || null});
  if (!accepted) throw Error('H3_COLD_S9_SUCCESS_REQUIRED');
  if (await context.L.visible(context.S, '#cuttingClose')) await d.click('#cuttingClose');
  const models = await H3.modelRecords(d), record = models.find(model => model.id === saved.record.id);
  d.check('H3_COLD_OPEN_WHOLE_UPDATED_RECORD', H3.same(record, saved.record), {id: saved.record.id});
  const before = await d.state(), inspection = await H3.inspectStored(d, record, saved.native);
  d.check('H3_COLD_OPEN_NATIVE_GEOMETRY_AND_VISIBLE_VIEWER', inspection.facts.pass && inspection.visible, inspection.facts);
  d.check('H3_COLD_OPEN_INSPECTION_ZERO_WRITE', H3.same(await d.state(), before) && H3.same(await H3.modelRecords(d), models));
}

function extend(source, helperFile = __filename) {
  if (hash(Buffer.from(source, 'utf8')) !== SOURCE_SHA256) throw Error('H3_WALK_SOURCE_SHA256_MISMATCH');
  const oldChecks = literalChecks(source);
  if (oldChecks.length !== 41) throw Error('H3_WALK_ORIGINAL_41_REQUIRED');
  const start = "  await step('S9_SPACE_SEES_FRAMING',";
  const finish = "\n\n  await step('SAVE_B',";
  if (source.split(start).length !== 2 || source.split(finish).length !== 2) throw Error('H3_WALK_S9_UNIQUE_BOUNDARIES');
  const at = source.indexOf(start), end = source.indexOf(finish, at);
  const context = '{S,L,waitFor,enterFace,openFaceSettings,ensureRight,shot,ok,O,TAG}';
  let result = source.slice(0, at) +
    "  await step('S9_SPACE_SEES_FRAMING', 'H3：明選現行來源、預覽核對、同 id 整筆更新及 3D 骨架', async rec => {\n" +
    '    rec.h3 = await H3Walk.runS9(' + context + ', h3BeforeModels, native);\n  });' + source.slice(end);
  const libFile = path.resolve(__dirname, '../../evidence/e2e-flow-20261128/scripts/lib.js');
  const pdfFile = path.resolve(__dirname, '../../geometry-web/docs/fixtures/issue54-public-rooms.pdf');
  result = replaceOnce(result, "const L = require('../../e2e-flow-20261128/scripts/lib.js');", "const H3Walk = require(" + JSON.stringify(path.resolve(helperFile)) + ");\nconst L = require(" + JSON.stringify(libFile) + ");");
  result = replaceOnce(result, "const PDF = process.env.FLOW_PDF || path.join(__dirname, '..', 'fixtures', 'issue54-public-rooms.pdf');", 'const PDF = process.env.FLOW_PDF || ' + JSON.stringify(pdfFile) + ';');
  result = replaceOnce(result, "  await step('S6_FRAMING',", "  const h3BeforeModels = await S.p.evaluate(() => ReferenceWorkspace.getSpaceModels());\n  await step('S6_FRAMING',");
  const phaseC = result.indexOf('async function phaseC()');
  const tail = result.slice(phaseC);
  result = result.slice(0, phaseC) + replaceOnce(tail, '  R.errors = S.errs; await S.b.close();',
    "  await step('H3_COLD_UPDATED_SPACE', '冷開同一模型的骨架', async rec => { rec.h3 = await H3Walk.runCold(" + context + "); });\n  R.errors = S.errs; await S.b.close();");
  result = replaceOnce(result, '  R.passed = R.checks.filter(c => c.pass).length',
    "  if (PHASE === 'B') H3Walk.ensureS9(R, ok, {O, TAG});\n  R.passed = R.checks.filter(c => c.pass).length");
  if (!H3.same(literalChecks(result), oldChecks)) throw Error('H3_WALK_ORIGINAL_CHECKS_CHANGED');
  return result;
}

function ensureS9(report, check, context) {
  for (const code of S9) if (!report.checks.some(row => row.code === code))
    check(code, false, {error: 'H3_S9_NOT_REACHED', fatal: report.fatal || null});
  const succeeded = S9.every(code => {
    const rows = report.checks.filter(row => row.code === code);
    return rows.length > 0 && rows.every(row => row.pass === true);
  });
  if (context && !succeeded)
    fs.rmSync(path.join(context.O, 'h3-space-' + context.TAG + '.json'), {force: true});
}

function main(args) {
  const sourceAt = args.indexOf('--source-walk'), emitAt = args.indexOf('--emit');
  if (sourceAt >= 0 && !args[sourceAt + 1]) throw Error('H3 --source-walk requires a filename');
  const filename = sourceAt >= 0 ? path.resolve(args[sourceAt + 1]) : path.resolve(__dirname, '../fixtures/h3_stage1_walk_flow.js');
  const bytes = fs.readFileSync(filename);
  if (bytes.includes(13)) throw Error('H3_WALK_SOURCE_MUST_BE_LF');
  const extended = extend(bytes.toString('utf8'));
  if (emitAt >= 0) {fs.writeFileSync(path.resolve(args[emitAt + 1]), extended); return;}
  const running = new Module(filename, module);
  running.filename = filename; running.paths = Module._nodeModulePaths(path.dirname(filename));
  running._compile(extended, filename);
}
module.exports = {SOURCE_SHA256, S9, hash, literalChecks, replaceOnce, extend, ensureS9, driver, runS9, runCold};
if (require.main === module) main(process.argv.slice(2));
