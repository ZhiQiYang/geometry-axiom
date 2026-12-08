'use strict';
/* #550 inspector refactor safety net.
 * The six dom_id_* walks supply real UI states. This module observes every
 * field in every pane and calls the current App renderer or a documented public
 * workspace refresh. It never replaces a renderer or restores a test value.
 * Modal workflows also keep an observation handle between named UI states:
 * those are workflow transitions, not claims of a pure same-draft redraw.
 * Their original UI actions may write project data; only presentation probes
 * assert that persistence/history are unchanged. Detached controls and actual
 * child-list mutations distinguish reconstruction from static observations.
 *
 * Enable while running one of those walks with
 *   GEOMETRY_INSPECTOR_CHARACTERIZE=1
 * Optional GEOMETRY_INSPECTOR_BASELINE points to that walk's baseline JSON;
 * any changed feature (including focus, scroll, details and fields without
 * IDs) is reported with its exact path. Raw captures remain in the output.
 * The tests do not assert a draftRevision value or decide its persistence.
 */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const enabled = process.env.GEOMETRY_INSPECTOR_CHARACTERIZE === '1';
const traces = [];
const baselinePath = process.env.GEOMETRY_INSPECTOR_BASELINE;
const baseline = enabled && baselinePath ? JSON.parse(fs.readFileSync(baselinePath, 'utf8')) : null;
const baselineByKey = new Map((baseline?.traces || []).map(t => [t.key, t]));
const sourceBytes = fs.readFileSync(__filename);
const sourceSHA256 = crypto.createHash('sha256').update(sourceBytes).digest('hex');
const pendingTransitions = new Map();

function viewports() {
  const all = [{width: 1400, height: 900}, {width: 390, height: 844}];
  const requested = process.env.GEOMETRY_DOM_AUDIT_WIDTH;
  if (!requested || requested === '0') return all;
  if (!['1400', '390'].includes(requested)) throw Error('GEOMETRY_DOM_AUDIT_WIDTH must be 1400 or 390.');
  return all.filter(viewport => viewport.width === Number(requested));
}

function differences(before, after, at = '$', found = []) {
  if (Object.is(before, after)) return found;
  if (!before || !after || typeof before !== 'object' || typeof after !== 'object' || Array.isArray(before) !== Array.isArray(after)) {
    found.push({path: at, before, after});
    return found;
  }
  for (const key of new Set([...Object.keys(before), ...Object.keys(after)])) {
    differences(before[key], after[key], at + (Array.isArray(before) ? '[' + key + ']' : '.' + key), found);
  }
  return found;
}

/* This function is serialized by Playwright and runs in the inspected Document,
 * including scenario iframes. A parent and child Document never share an ID map.
 */
async function inspectCurrentWorkspace(options = {}) {
  const selector = '#inspectorContent,#faceInspectorContent,#spaceInspectorContent,dialog,[role="dialog"]';
  const roots = () => [...new Set([document.body, ...document.querySelectorAll(selector)])];
  const owner = element => element?.closest?.(selector) || document.body;
  const relativePath = (element, root) => {
    if (element === root) return ':scope';
    const items = [];
    for (let node = element; node && node !== root; node = node.parentElement) {
      items.unshift(node.tagName.toLowerCase() + ':nth-child(' + ([...node.parentElement.children].indexOf(node) + 1) + ')');
    }
    return items.join('>');
  };
  const rootKey = root => root === document.body ? 'document' : root.id ? '#' + root.id : relativePath(root, document.body);
  const owned = (root, query) => [...root.querySelectorAll(query)].filter(node => owner(node) === root);
  const localKey = (node, root) => node.id ? '#' + node.id : relativePath(node, root);
  const elementKey = node => node ? [rootKey(owner(node)), localKey(node, owner(node))] : null;
  const field = (node, root) => ({
    key: localKey(node, root), path: relativePath(node, root), tag: node.tagName,
    type: node.getAttribute('type'), name: node.getAttribute('name'), value: node.value,
    checked: 'checked' in node ? node.checked : null, disabled: node.matches(':disabled'), readOnly: !!node.readOnly,
    selected: node.tagName === 'SELECT' ? [...node.selectedOptions].map(option => ({value: option.value, label: option.textContent})) : null,
    selection: 'selectionStart' in node ? [node.selectionStart, node.selectionEnd, node.selectionDirection] : null
  });
  const scroll = node => node ? {left: node.scrollLeft, top: node.scrollTop} : null;
  const snapshot = () => {
    const rootList = roots(), duplicateRootIds = [];
    const rootIds = new Map();
    for (const root of rootList) if (root.id) rootIds.set(root.id, (rootIds.get(root.id) || 0) + 1);
    for (const [id, count] of rootIds) if (count > 1) duplicateRootIds.push({id, count});
    return {
      viewport: {width: innerWidth, height: innerHeight}, focus: elementKey(document.activeElement),
      panes: rootList.map(root => {
        const ids = new Map();
        for (const node of [root, ...owned(root, '[id]')]) if (node.id) {
          if (!ids.has(node.id)) ids.set(node.id, []);
          ids.get(node.id).push(relativePath(node, root));
        }
        return {
          key: rootKey(root), hidden: !!root.hidden, open: root.tagName === 'DIALOG' ? root.open : null,
          fields: owned(root, 'input,select,textarea').map(node => field(node, root)),
          details: owned(root, 'details').map(node => ({key: localKey(node, root), path: relativePath(node, root), open: node.open})),
          scroll: scroll(root), parentScroll: scroll(root.parentElement),
          nestedScroll: owned(root, '*').filter(node => node.scrollTop || node.scrollLeft ||
            node.clientHeight > 0 && node.scrollHeight > node.clientHeight && /auto|scroll/.test(getComputedStyle(node).overflowY) ||
            node.clientWidth > 0 && node.scrollWidth > node.clientWidth && /auto|scroll/.test(getComputedStyle(node).overflowX))
            .map(node => ({key: localKey(node, root), path: relativePath(node, root), ...scroll(node)})),
          duplicates: [...ids].filter(([, nodes]) => nodes.length > 1).map(([id, nodes]) => ({id, nodes}))
        };
      }), duplicateRootIds
    };
  };

  const persistenceState = () => {
    if (typeof ReferenceWorkspace === 'undefined') return null;
    const workspace = ReferenceWorkspace;
    return {projectJSON: JSON.stringify(workspace.getProjectState()),
      undoLength: workspace.history.undo.length, redoLength: workspace.history.redo.length,
      attachmentsJSON: JSON.stringify(workspace.context().featureAttachments)};
  };
  const before = snapshot(), persistenceBefore = persistenceState();
  const refs = roots().flatMap(root => owned(root, 'input,select,textarea,details').map(node => ({node, key: elementKey(node), path: relativePath(node, root)})));
  const modal = document.querySelector('dialog:modal') || [...document.querySelectorAll('[role="dialog"][aria-modal="true"]')]
    .find(node => !node.hidden && node.checkVisibility({checkVisibilityCSS: true}));
  let renderer = null, rendererPane = null, reason = null, error = null, coverage = null;
  const mutations = {records: 0, addedElements: 0, removedElements: 0, targets: [], panes: {}};
  const collect = records => { for (const record of records) {
    const added = [...record.addedNodes].filter(node => node.nodeType === 1).length;
    const removed = [...record.removedNodes].filter(node => node.nodeType === 1).length;
    const key = record.target.id ? '#' + record.target.id : record.target.nodeName;
    const pane = rootKey(owner(record.target.nodeType === 1 ? record.target : record.target.parentElement));
    const local = mutations.panes[pane] ||= {records: 0, addedElements: 0, removedElements: 0, targets: []};
    for (const item of [mutations, local]) {
      item.records++; item.addedElements += added; item.removedElements += removed;
      if (!item.targets.includes(key)) item.targets.push(key);
    }
  } };
  const observer = new MutationObserver(collect);
  observer.observe(document.body, {subtree: true, childList: true});
  const finish = () => {
    collect(observer.takeRecords()); observer.disconnect();
    const after = snapshot(), persistenceAfter = persistenceState();
    return {before, after, renderer, rendererPane, reason, error, expectedCoverage: coverage,
      modal: modal ? {id: modal.id, tag: modal.tagName} : null, mutations,
      persistence: {before: persistenceBefore, after: persistenceAfter},
      identity: refs.map(({node, key, path}) => ({key, path, detached: !node.isConnected}))};
  };
  const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  if (options.defer) {
    reason = 'Observed original UI actions between named states; the observer invoked no renderer.';
    coverage = 'workflow-transition';
    return {finish: async () => {await frames();return finish();}, dispose: () => observer.disconnect()};
  }
  try {
    if (modal?.id === 'ewWorkspace' && typeof window.EngineeringWorkspace?.refresh === 'function') {
      renderer = 'EngineeringWorkspace.refresh'; coverage = 'form-reconstruction';
      await EngineeringWorkspace.refresh();
    } else if (modal?.id === 'smWorkspace' && typeof window.SpaceModelWorkspace?.refresh === 'function') {
      renderer = 'SpaceModelWorkspace.refresh'; coverage = 'library-and-status-subtree';
      SpaceModelWorkspace.refresh();
    } else if (modal) reason = 'Modal observed; reconstruction is tested through its original UI workflow transition.';
    else if (window.WorkspaceView?.activeScope()) {
      renderer = 'WorkspaceView.redraw'; coverage = 'view-controls-and-rendered-geometry';
      rendererPane = elementKey(document.getElementById('v3ViewSettings'))?.[0] || 'document';
      await WorkspaceView.redraw(WorkspaceView.activeScope());
    }
    else if (typeof oc === 'undefined') reason = 'No App inspector in this Document.';
    else if (oc.focus?.t === 'face' && oc.edit && typeof renderFaceInspector === 'function') {
      renderer = 'renderFaceInspector'; coverage = 'face-inspector'; renderFaceInspector();
    } else if (oc.focus?.t === 'space' && typeof renderSpaceInspector === 'function') {
      const space = oc.spaces.find(item => item.id === oc.focus.id);
      if (!space) throw Error('Active space is missing from the native snapshot.');
      renderer = 'renderSpaceInspector'; coverage = 'space-inspector'; renderSpaceInspector(space);
    } else if (!oc.focus && typeof renderInspector === 'function') {
      renderer = 'renderInspector'; coverage = typeof view3 !== 'undefined' && view3 ? 'background-main-inspector' : 'main-inspector'; renderInspector();
    } else reason = 'The active workspace has no App inspector renderer.';
    await frames();
  } catch (failure) { error = String(failure.stack || failure); }
  return finish();
}

function comparable(trace) {
  return trace && {before: trace.before, after: trace.after, renderer: trace.renderer, reason: trace.reason,
    rendererPane: trace.rendererPane, expectedCoverage: trace.expectedCoverage,
    identity: trace.identity, operation: trace.operation};
}

async function record(frame, {family, state, out, scope = 'body', operation} = {}, observed) {
  if (!out || !family || !state) throw Error('INSPECTOR_CHARACTERIZATION_CONTEXT_REQUIRED');
  const width = observed.before.viewport.width, height = observed.before.viewport.height;
  const documentKind = typeof frame.mainFrame === 'function' || frame.parentFrame?.() === null ? 'main' : 'iframe';
  const key = [family, state, width, height, documentKind, scope].join(' / ');
  if (traces.some(trace => trace.key === key)) throw Error('INSPECTOR_CHARACTERIZATION_DUPLICATE_STATE: ' + key);
  const duplicateIds = ['before', 'after'].flatMap(phase => observed[phase].panes.flatMap(pane => pane.duplicates.map(duplicate => ({phase, pane: pane.key, ...duplicate}))));
  const duplicateRoots = ['before', 'after'].flatMap(phase => observed[phase].duplicateRootIds.map(duplicate => ({phase, ...duplicate})));
  const targetPane = observed.modal?.id ? '#' + observed.modal.id : observed.rendererPane ||
    ({renderInspector: '#inspectorContent', renderFaceInspector: '#faceInspectorContent', renderSpaceInspector: '#spaceInspectorContent'})[observed.renderer] || (scope === 'body' ? 'document' : scope);
  const beforePane = observed.before.panes.find(pane => pane.key === targetPane);
  const fieldPaths = new Set(beforePane?.fields.map(field => field.path) || []);
  const detachedFields = observed.identity.filter(item => item.detached && item.key[0] === targetPane && fieldPaths.has(item.path)).length;
  const changedSubtree = !!observed.mutations.panes[targetPane]?.records;
  const actualCoverage = detachedFields ? detachedFields === fieldPaths.size ? 'all-pane-fields-reconstructed' : 'some-pane-fields-reconstructed' :
    changedSubtree ? 'subtree-mutated-without-field-reconstruction' : 'no-field-or-subtree-reconstruction-observed';
  const trace = {key, family, state, width, height, documentKind, scope, ...observed, ...(operation ? {operation} : {}),
    coverage: operation?.kind === 'workflow-transition' ? 'workflow-transition' : actualCoverage,
    redrawDifferences: differences(observed.before, observed.after), duplicateIds, duplicateRoots,
    persistenceDifferences: differences(observed.persistence.before, observed.persistence.after),
    reconstructionEvidence: {targetPane, fieldsBefore: fieldPaths.size, detachedFields, actualCoverage,
      childListsChanged: changedSubtree}};
  const previous = baselineByKey.get(key);
  const comparison = baseline ? previous ? differences(comparable(previous), comparable(trace)) : [{path: '$', before: 'missing baseline state', after: key}] : [];
  trace.baselineDifferences = comparison;
  traces.push(trace);
  fs.writeFileSync(path.join(out, 'inspector-characterization.json'), JSON.stringify({schema: 'geometry-inspector-characterization/1',
    sourceSHA256, baseline: baselinePath || null, traces}, null, 2) + '\n');
  fs.writeFileSync(path.join(out, 'inspector_scoped_characterization.source.cjs'), sourceBytes);
  const unique = duplicateIds.length === 0 && duplicateRoots.length === 0;
  const presentation = operation?.kind !== 'workflow-transition';
  console.log((unique ? 'PASS ' : 'FAIL ') + 'INSPECTOR_IDS_UNIQUE_PER_PANE ' + key + ' ' + JSON.stringify({duplicateIds, duplicateRoots}));
  console.log((presentation ? trace.persistenceDifferences.length ? 'FAIL ' : 'PASS ' : 'OBSERVED ') +
    (presentation ? 'INSPECTOR_REDRAW_NO_PERSISTENCE_OR_HISTORY_WRITE ' : 'INSPECTOR_WORKFLOW_PERSISTENCE_DELTA ') + key + ' ' + JSON.stringify(trace.persistenceDifferences));
  console.log('INSPECTOR_CHARACTERIZATION ' + key + ' ' + JSON.stringify({renderer: trace.renderer, reason: trace.reason,
    fields: trace.before.panes.reduce((sum, pane) => sum + pane.fields.length, 0),
    detached: trace.identity.filter(item => item.detached).length, mutations: trace.mutations,
    operation: trace.operation || null, coverage: trace.coverage, redrawDifferences: trace.redrawDifferences.length,
    baselineDifferences: comparison.length}));
  if (baseline) console.log((comparison.length ? 'FAIL ' : 'PASS ') + 'INSPECTOR_CHARACTERIZATION_UNCHANGED ' + key + ' ' + JSON.stringify(comparison));
  if (!unique || observed.error || comparison.length || presentation && trace.persistenceDifferences.length) {
    throw Error((!unique ? 'INSPECTOR_IDS_DUPLICATED' : observed.error ? 'INSPECTOR_REDRAW_THREW: ' + observed.error :
      presentation && trace.persistenceDifferences.length ? 'INSPECTOR_REDRAW_CHANGED_PERSISTENCE_OR_HISTORY' : 'INSPECTOR_CHARACTERIZATION_CHANGED') + ': ' + key);
  }
  return trace;
}

async function armTransition(frame, metadata) {
  const handle = await frame.evaluateHandle(inspectCurrentWorkspace, {defer: true});
  pendingTransitions.set(frame, {handle, metadata});
}

async function flush(frame, next = {family: 'workflow', state: 'finished'}) {
  if (!enabled) return null;
  const pending = pendingTransitions.get(frame);
  if (!pending) return null;
  pendingTransitions.delete(frame);
  let observed;
  try {observed = await pending.handle.evaluate(observation => observation.finish());}
  finally {await pending.handle.dispose();}
  const from = pending.metadata;
  return record(frame, {...from,
    state: 'workflow: ' + from.state + ' -> ' + next.family + ':' + next.state,
    operation: {kind: 'workflow-transition', from: {family: from.family, state: from.state},
      to: {family: next.family, state: next.state}, persistence: 'observed-not-asserted'}}, observed);
}

async function capture(frame, metadata = {}) {
  if (!enabled) return null;
  await flush(frame, metadata);
  const observed = await frame.evaluate(inspectCurrentWorkspace);
  const trace = await record(frame, metadata, observed);
  if (observed.modal) await armTransition(frame, metadata);
  return trace;
}

/* The caller supplies a real Playwright UI action. This helper retains DOM
 * references only in an evaluateHandle closure, never on a product global.
 * Call immediately after a capture, before the next original workflow action.
 */
async function presentation(frame, metadata, action) {
  if (!enabled) return null;
  await flush(frame, {family: metadata.family, state: metadata.state + ':before-action'});
  const handle = await frame.evaluateHandle(inspectCurrentWorkspace, {defer: true});
  let observed, failure;
  try {await action();} catch (error) {failure = error;}
  try {observed = await handle.evaluate(observation => observation.finish());}
  finally {await handle.dispose();}
  observed.reason = 'Original UI action reselected the same retained object; no private renderer was injected.';
  observed.expectedCoverage = metadata.coverage || 'form-reconstruction';
  if (failure) observed.error = String(failure.stack || failure);
  const trace = await record(frame, {...metadata, operation: {kind: 'presentation', action: metadata.action,
    persistence: 'assert-no-write'}}, observed);
  if (observed.modal) await armTransition(frame, metadata);
  return trace;
}

function compareFiles(beforeFile, afterFile) {
  const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
  const before = read(beforeFile), after = read(afterFile);
  const index = new Map(before.traces.map(trace => [trace.key, trace]));
  const changes = [], visited = new Set();
  for (const trace of after.traces) {
    const old = index.get(trace.key); visited.add(trace.key);
    const changesHere = old ? differences(comparable(old), comparable(trace)) : [{path: '$', before: null, after: 'new state'}];
    if (changesHere.length) changes.push({key: trace.key, differences: changesHere});
  }
  for (const key of index.keys()) if (!visited.has(key)) changes.push({key, differences: [{path: '$', before: 'expected state', after: 'missing state'}]});
  return {schema: 'geometry-inspector-characterization-diff/1', beforeFile, afterFile, beforeStates: before.traces.length,
    afterStates: after.traces.length, unchangedStates: after.traces.length - changes.filter(change => visited.has(change.key)).length, changes};
}

module.exports = {capture, presentation, flush, compareFiles, differences, viewports, enabled};
if (require.main === module) {
  const args = process.argv.slice(2);
  if (args.length !== 2) throw Error('Usage: node inspector_scoped_characterization.cjs BASELINE_JSON CANDIDATE_JSON');
  const result = compareFiles(...args); console.log(JSON.stringify(result, null, 2));
  if (result.changes.length) process.exitCode = 1;
}
