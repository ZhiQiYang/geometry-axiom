'use strict';
/* H3 browser assertions shared by the stage-one extension and P5353. All
 * mutations use trusted-input controls. Native reads only observe results. */
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const sortedIds = rows => rows.map(row => Number(row.id)).sort((a, b) => a - b);
const pointKey = point => point.join(',');

function geometryFacts(native, record) {
  const input = record?.input?.timbers || [], objects = record?.result?.timbers?.derived?.objects || [];
  const expected = native.map(row => ({id: Number(row.id), ...(row.geometry || row)}));
  const ids = sortedIds(expected), inputIds = sortedIds(input), roots = objects.map(item => item.root || {});
  const exactIds = ids.length > 0 && new Set(ids).size === ids.length &&
    same(ids, inputIds) && same(ids, sortedIds(roots)) && roots.every(root => root.kind === 'timber');
  const members = expected.map(row => {
    const item = objects.find(object => object.root?.kind === 'timber' && object.root.id === row.id);
    const vertices = item?.vertices_mm || [], triangles = item?.triangles || [];
    const axes = row.axes, origin = row.origin;
    const vector = value => Array.isArray(value) && value.length === 3 && value.every(Number.isFinite);
    const numeric = vector(origin) && Array.isArray(axes) && axes.length === 3 && axes.every(vector) &&
      [row.length, row.A, row.B].every(value => Number.isSafeInteger(value) && value > 0);
    const corners = [];
    if (numeric) for (const l of [0, row.length]) for (const a of [0, row.A]) for (const b of [0, row.B]) {
      corners.push(origin.map((value, axis) => value + axes.at(0).at(axis) * l + axes.at(1).at(axis) * a + axes.at(2).at(axis) * b));
    }
    const actualBounds = vertices.length && vertices.every(vector) ? {
      min: [0, 1, 2].map(axis => Math.min(...vertices.map(point => point.at(axis)))),
      max: [0, 1, 2].map(axis => Math.max(...vertices.map(point => point.at(axis))))
    } : null;
    const exactVertices = numeric && vertices.length === 8 && new Set(vertices.map(pointKey)).size === 8 &&
      same(vertices.map(pointKey).sort(), corners.map(pointKey).sort());
    const triangleIndices = triangles.length === 12 && triangles.every(triangle => Array.isArray(triangle) &&
      triangle.length === 3 && new Set(triangle).size === 3 && triangle.every(index => Number.isSafeInteger(index) && index >= 0 && index < 8));
    const volume = numeric ? String(BigInt(row.length) * BigInt(row.A) * BigInt(row.B)) : null;
    return {id: row.id, length: row.length, A: row.A, B: row.B, exactVertices,
      exactBounds: same(actualBounds, row.worldBounds), triangleIndices,
      exactVolume: numeric && typeof item?.volume_mm3 === 'string' && item.volume_mm3 === volume,
      expectedVolume: volume, actualVolume: item?.volume_mm3};
  });
  return {exactIds, ids, inputIds, objectIds: sortedIds(roots), members,
    pass: exactIds && members.every(row => row.exactVertices && row.exactBounds && row.triangleIndices && row.exactVolume)};
}

async function modelRecords(driver) {
  return driver.read('ReferenceWorkspace.getSpaceModels()');
}

async function openStored(driver, id, edit) {
  await driver.openBuild();
  await driver.click('#smLibrary');
  await driver.click('[data-sm-' + (edit ? 'edit-height' : 'open-model') + '="' + id + '"]');
  if (edit) {
    await driver.click('#smCurrentSourceUpdate');
    await driver.wait('document.querySelector("#muDialog")?.open===true&&!document.querySelector("#muChoices").disabled');
  } else await driver.wait('SpaceModelWorkspace.snapshot().createdId===' + JSON.stringify(id));
}

async function chooseCurrent(driver, before, ids) {
  await driver.choose('#muPlacement', before.input.placement_id);
  const candidates = await driver.read('[...document.querySelectorAll("[data-mu-timber]")].map(node=>Number(node.dataset.muTimber)).sort((a,b)=>a-b)');
  if (!same(candidates, ids)) throw Error('H3_UPDATE_EXACT_NATIVE_CANDIDATES ' + JSON.stringify({candidates, ids}));
  const edges = await driver.read('[...document.querySelectorAll("[data-mu-edge]")].map(node=>Number(node.dataset.muEdge))');
  for (const index of edges) await driver.checkbox('[data-mu-edge="' + index + '"]', before.input.settings.edges.includes(index));
  for (const id of ids) {
    await driver.checkbox('[data-mu-timber="' + id + '"]', false);
    await driver.checkbox('[data-mu-timber="' + id + '"]', true);
  }
  await driver.click('#muPreview');
  await driver.wait('document.querySelector("#muDialog")?.getAttribute("aria-busy")==="false"&&!document.querySelector("#muReview").hidden');
}

async function inspectStored(driver, record, native) {
  await openStored(driver, record.id, false);
  const view = await driver.read('SpaceModelWorkspace.snapshot()');
  const facts = geometryFacts(native, record);
  const visible = view.viewer && view.viewer.width > 0 && view.viewer.height > 0 &&
    view.viewer.labels.filter(label => label === '角材結構').length === native.length && view.viewer.triangleCount >= native.length * 12;
  await driver.shot('9-space-native-timbers');
  await driver.click('#smClose');
  return {facts, visible: !!visible, view};
}

async function runSpaceChecks(driver, beforeModels, native) {
  const ids = sortedIds(native), before = beforeModels.find(model => model.input?.mode === 'plan');
  let rebuilt = false, existing = false, after = null, error = null;
  const evidence = {nativeIds: ids};
  // Both browser adapters record a failed check without throwing. Keep every
  // named prerequisite and its evidence, and gate the semantic result on the
  // whole explicit-update path rather than the first visible candidate/model.
  const checks = [], recordCheck = driver.check.bind(driver);
  driver = {...driver, check(code, pass, detail) {
    checks.push({code, pass: pass === true});
    return recordCheck(code, pass, detail);
  }};
  try {
    const untouched = await modelRecords(driver);
    driver.check('H3_D63_OLD_ZERO_TIMBER_SNAPSHOT_UNCHANGED', !!before && !(before.input.timbers || []).length && same(untouched, beforeModels), {beforeModels, untouched});
    if (!before || !same(untouched, beforeModels)) throw Error('H3_D63_OLD_SNAPSHOT_CHANGED_BEFORE_EXPLICIT_UPDATE');
    const beforeBuild = await driver.state();
    await driver.openBuild();
    const candidates = await driver.read('({disabled:document.querySelector("#smIncludeTimbers")?.disabled,ids:SpaceModelWorkspace.snapshot().timberCandidates.map(row=>row.id).sort((a,b)=>a-b)})');
    evidence.rebuild = candidates;
    rebuilt = candidates.disabled === false && same(candidates.ids, ids) && ids.length > 0;
    if (rebuilt) {
      await driver.checkbox('#smIncludeTimbers', false);
      await driver.checkbox('#smIncludeTimbers', true);
    }
    await driver.shot('9-rebuild-native-candidates');
    await driver.click('#smClose');
    driver.check('H3_REBUILD_SELECTION_CANCEL_ZERO_WRITE', same(await driver.state(), beforeBuild) && same(await modelRecords(driver), beforeModels));
    if (!rebuilt) throw Error('H3_REBUILD_NATIVE_TIMBERS_UNAVAILABLE');
    const beforeUpdate = await driver.state();
    await openStored(driver, before.id, true);
    await chooseCurrent(driver, before, ids);
    driver.check('H3_CURRENT_SOURCE_PREVIEW_ZERO_WRITE', same(await driver.state(), beforeUpdate) && same(await modelRecords(driver), beforeModels));
    await driver.click('#muClose');
    driver.check('H3_CURRENT_SOURCE_CANCEL_ZERO_WRITE', same(await driver.state(), beforeUpdate) && same(await modelRecords(driver), beforeModels));
    await openStored(driver, before.id, true);
    await chooseCurrent(driver, before, ids);
    await driver.checkbox('#muConfirmed', true);
    await driver.click('#muApply');
    await driver.wait('document.querySelector("#muDialog")?.open===false');
    const records = await modelRecords(driver), updated = await driver.state();
    after = records.find(model => model.id === before.id);
    driver.check('H3_UPDATE_SAME_ID_ONE_HISTORY', records.length === beforeModels.length && !!after &&
      !same(after, before) && updated.scene === beforeUpdate.scene && updated.undo === beforeUpdate.undo + 1 && updated.redo === 0,
    {id: before.id, beforeUndo: beforeUpdate.undo, afterUndo: updated.undo, beforeCount: beforeModels.length, afterCount: records.length});
    const inspected = await inspectStored(driver, after, native);
    evidence.geometry = inspected.facts; evidence.viewer = inspected.view.viewer;
    driver.check('H3_MODEL_EVERY_NATIVE_VERTEX_BOUNDS_LENGTH_VOLUME', inspected.facts.pass, inspected.facts);
    driver.check('H3_SAVED_MODEL_VIEWER_PAINTS_ALL_TIMBERS', inspected.visible, inspected.view.viewer);
    existing = inspected.facts.pass && inspected.visible;
    await driver.undo();
    driver.check('H3_UPDATE_UNDO_RESTORES_WHOLE_OLD_RECORD', same(await modelRecords(driver), beforeModels) && (await driver.state()).scene === beforeUpdate.scene);
    await driver.redo();
    driver.check('H3_UPDATE_REDO_RESTORES_WHOLE_NEW_RECORD', same(await modelRecords(driver), records) && same(await driver.state(), updated));
    const reopened = await inspectStored(driver, after, native);
    driver.check('H3_REENTER_WORKSPACE_KEEPS_SAME_NATIVE_GEOMETRY', reopened.facts.pass && reopened.visible && same(await modelRecords(driver), records));
  } catch (caught) {
    error = String(caught?.message || caught);
    driver.check('H3_SPACE_EXPLICIT_UPDATE_PATH', false, {error});
  } finally {
    // Late timeouts and nonthrowing failures must not leave either S9 green.
    const failedChecks = checks.filter(check => !check.pass).map(check => check.code);
    const complete = error === null && failedChecks.length === 0;
    driver.check('S9_EXISTING_SPACE_HAS_FRAMING', complete && existing, {...evidence, error, failedChecks});
    driver.check('S9_REBUILD_CAN_INCLUDE_FRAMING', complete && rebuilt, {...evidence, error, failedChecks});
  }
  return {record: after, native, error, pass: error === null && checks.every(check => check.pass)};
}

module.exports = {same, sortedIds, geometryFacts, modelRecords, openStored, chooseCurrent, inspectStored, runSpaceChecks};
