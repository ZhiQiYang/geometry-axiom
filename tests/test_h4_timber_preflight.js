'use strict';
// Real ReferenceWorkspace, ContextHistory, app transport and TimberEdit source.
// The DOM and HTTP responses are controlled ports: this is Node evidence, not
// a Chromium run or a native bridge receipt.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const {fixture} = require('./fixtures/evidence_adoption_host.cjs');

function deferred() {
  let resolve;
  const promise = new Promise(done => { resolve = done; });
  return {promise, resolve};
}
const flush = () => new Promise(resolve => setImmediate(resolve));

function host({gateAt = null, previewResult = null, lostResponse = false, delayResponse = false, delayCancel = false} = {}) {
  const gate = deferred(), responseGate = deferred(), cancelGate = deferred(), preflights = [], leases = [], released = [], requests = [], notices = [];
  let f, visible = false, eligible = false;
  f = fixture({native: async command => {
    if (command === 'engineering-read') return {ok:true, state:{materials:[], specs:[], applications:[]}};
    if (/^timber-edit-cancel \d+$/.test(command)) {
      if (delayCancel) await cancelGate.promise;
      return {ok:true, cancelled:true, revision:'7'};
    }
    throw Error('Unexpected native command: ' + command);
  }});
  const nodes = new Map(), patches = [], fields = [], controls = [], inputHandlers = [];
  function element(id = '') {
    return {id, value:'', checked:false, disabled:false, hidden:false, dataset:{}, textContent:'',
      parentElement:{hidden:false}, isConnected:true, classList:{toggle(){}, contains(){return false;}},
      setAttribute(){}, removeAttribute(){}, replaceChildren(){}, addEventListener(){}, focus(){},
      contains(node){return nodes.get(node.id) === node;}, closest(){return null;},
      querySelector(){return null;}, querySelectorAll(){return [];}};
  }
  const get = id => {
    if (id === 'timberEditForm' && !visible) return null;
    if (!nodes.has(id)) nodes.set(id, element(id));
    return nodes.get(id);
  };
  const form = element('timberEditForm'); nodes.set(form.id, form);
  form.addEventListener = (name, handler) => { if (name === 'input') inputHandlers.push(handler); };
  for (const name of ['A','B','role','priority','direction']) {
    const patch = element(); patch.dataset.timberPatch = name; patches.push(patch);
    const field = element(); field.dataset.timberField = name; field.querySelector = () => patch;
    const ids = ['A','B'].includes(name)
      ? ['Mode','Value','Source','OverrideMode','OverrideSource','OverrideValue'].map(suffix => 'timberEdit' + name + suffix)
      : [name === 'role' ? 'timberEditRole' : name === 'priority' ? 'timberEditPriority' : 'timberEditDirection'];
    const own = ids.map(get); controls.push(...own); field.querySelectorAll = () => own; fields.push(field);
  }
  form.querySelector = selector => selector === '[data-timber-patch]' ? patches[0] : null;
  form.querySelectorAll = selector => selector === '[data-timber-field]' ? (eligible ? fields : [])
    : selector === '[data-timber-patch]:checked' ? patches.filter(node => node.checked)
      : selector === 'input,select' ? [...patches, ...controls] : [];
  Object.defineProperty(get('faceInspectorContent'), 'innerHTML', {set(html) {
    visible = html.includes('id="timberEditForm"'); eligible = html.includes('data-timber-field');
    patches.forEach(node => {node.checked = false;}); controls.forEach(node => {node.value = '';});
  }});
  // The edit form and its controls are owned by the face inspector pane.
  get('faceInspectorContent').querySelector = selector => /^#[\w-]+$/.test(selector) ? get(selector.slice(1)) : null;
  f.env.document.getElementById = get;
  f.env.document.body = {classList:{contains(){return false;}}};
  f.env.document.querySelector = selector => {
    const match = selector.match(/^\[data-timber-patch="([^"]+)"\]$/);
    return match ? patches.find(node => node.dataset.timberPatch === match[1]) : null;
  };
  Object.assign(f.env, {ReferenceWorkspace:f.w, apiRequest:f.api, feSid:() => 0,
    fe:{timberSelection:new Set([42]), sel:{kind:'timber',id:42}, tool:'select'},
    fiShowTab(){}, openPanel(){}, renderFaceInspector(){}, timberDirectionName:value => value,
    toast:message => notices.push(message), FaceContextMenu:{refreshEligibility(){}}});
  Object.assign(f.env.oc, {edit:{bid:1}, focus:{t:'face',id:1}});
  f.env.window.DraftGate = {register(){}};
  const begin = f.w.beginTimberPreview, finish = f.w.finishTimberPreview;
  f.w.beginTimberPreview = (...args) => {const lease = begin(...args); leases.push(lease); return lease;};
  f.w.finishTimberPreview = owner => {released.push(owner); return finish(owner);};
  const prepare = f.w.prepareExternalPreview;
  assert.equal(typeof prepare, 'function', 'H4_TIMBER_REAL_CENTRAL_PREFLIGHT_AVAILABLE');
  f.w.prepareExternalPreview = async request => {
    preflights.push(request);
    await prepare(request);
    // Pause after the real coordinator has checked its owner. Resuming the
    // caller must still recheck the form/session and the exact leased object.
    if (gateAt === (request.owner ? 'post' : 'acquire')) await gate.promise;
  };
  const row = {id:42, eligible:true, owner:null, groups:[], groupsKnown:true, placed:true, placementOrder:'1',
    definition:{A:{mode:'direct',value:27}, B:{mode:'direct',value:33}, role:'primary', priority:1,
      placement:{on:0,anchor:'at-face e0',selector:'',direction:'+u',side:'+n'}}, effective:{A:27,B:33}};
  const originalFetch = f.env.fetch;
  f.env.fetch = async (url, options) => {
    if (url === '/api') return originalFetch(url, options);
    const body = JSON.parse(options.body); requests.push({url, body}); let result;
    if (url === '/timber-edit/read') {
      result = {ok:true, schema:'timber-edit-read-result/1', revision:'7', contextKey:'a'.repeat(64),
        boundaryId:1, maxOperations:64, eligible:true, reason:null, timbers:[row]};
    } else {
      assert.equal(url, '/timber-edit/preview');
      if (delayResponse) await responseGate.promise;
      if (lostResponse) throw TypeError('preview response lost after dispatch');
      result = previewResult || {ok:true, preview:{schema:'timber-edit-preview-result/1', revision:'7', token:71,
        valid:true, noOp:false, before:[row], after:[{...row,definition:{...row.definition,role:'boundary'}}],
        violations:[], dependencies:[]}};
    }
    return {ok:true, status:200, headers:{get:() => 'test-session'}, json:async () => result};
  };
  vm.runInContext(fs.readFileSync(process.env.GEOMETRY_TEST_TIMBER_EDIT || require.resolve('../geometry-web/timber-edit.js'), 'utf8'),
    f.env, {filename:'actual-timber-edit.js'});
  const timber = f.env.window.TimberEdit;
  return {f, timber, gate, responseGate, cancelGate, preflights, leases, released, requests, notices, get,
    previewRequests:() => requests.filter(item => item.url === '/timber-edit/preview'),
    cancellations:() => f.requests.filter(item => item.cmd?.startsWith('timber-edit-cancel')),
    async open(){await timber.openBatch(); assert.equal(get('timberEditPreview').disabled,false,'H4_TIMBER_BATCH_ELIGIBLE');},
    preview(){patches.find(node => node.dataset.timberPatch === 'role').checked = true; get('timberEditRole').value = 'boundary'; return get('timberEditPreview').onclick();},
    changeInput(){for (const handler of inputHandlers) handler();}};
}

test('H4_TIMBER_PREFLIGHT_EXACT_LEASE: both barriers precede HTTP and pass the same owner', async () => {
  const h = host({gateAt:'post'}); await h.open();
  const pending = h.preview(); await flush();
  try {
    assert.equal(h.preflights.length,2,'H4_TIMBER_TWO_PREFLIGHTS');
    assert.equal(h.preflights[0].kind,'timber-edit');
    assert.equal(h.preflights[0].owner,undefined,'H4_TIMBER_BEFORE_ACQUIRE_HAS_NO_OWNER');
    assert.equal(h.leases.length,1);
    assert.equal(h.preflights[1].kind,'timber-edit');
    assert.equal(h.preflights[1].owner,h.leases[0],'H4_TIMBER_POST_EXACT_OWNER');
    assert.equal(h.previewRequests().length,0,'H4_TIMBER_POST_WAITS_FOR_PREFLIGHT');
  } finally {h.gate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,1);
  assert.doesNotThrow(() => h.f.w.assertTimberPreview(h.leases[0],71));
  assert.equal(h.cancellations().length,0);
});

test('H4_TIMBER_ACQUIRE_WAITS: no lease or POST before external candidate retirement', async () => {
  const h = host({gateAt:'acquire'}); await h.open();
  const pending = h.preview(); await flush();
  try {
    assert.equal(h.preflights.length,1,'H4_TIMBER_ACQUIRE_PREFLIGHT_REACHED');
    assert.equal(h.leases.length,0,'H4_TIMBER_NO_LEASE_DURING_RETIREMENT');
    assert.equal(h.previewRequests().length,0,'H4_TIMBER_NO_POST_DURING_RETIREMENT');
  } finally {h.gate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,1);
});

for (const [name, change] of [
  ['RAW_INPUT', h => {h.get('timberEditRole').value = 'secondary';}],
  ['GENERATION', h => {h.changeInput();}],
  ['CLOSED', h => {h.timber.close(false);}],
  ['SESSION', h => {h.f.transport.connection.session = 'replacement-session';}],
  ['PHASE', h => {h.f.transport.connection.phase = 'reconnecting';}],
  ['REVISION', h => {h.f.w.changed(1);}],
  ['FRAME', h => {h.f.w.history.replace(h.f.w.history.makeContext(), [], 'replace during preflight');}],
]) test('H4_TIMBER_ACQUIRE_RECHECK_' + name + ': waiting input cannot acquire or dispatch later', async () => {
  const h = host({gateAt:'acquire'}); await h.open();
  const pending = h.preview(); await flush();
  try {
    assert.equal(h.preflights.length,1,'H4_TIMBER_ACQUIRE_BARRIER_' + name);
    change(h);
  } finally {h.gate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,0,'H4_TIMBER_STALE_ACQUIRE_NO_HTTP_' + name);
  assert.equal(h.leases.length,0,'H4_TIMBER_STALE_ACQUIRE_NO_LEASE_' + name);
  assert.equal(h.cancellations().length,0,'H4_TIMBER_STALE_ACQUIRE_NO_CANCEL_' + name);
});

for (const [name, change] of [
  ['RAW_INPUT', h => {h.get('timberEditRole').value = 'secondary';}],
  ['GENERATION', h => {h.changeInput();}],
  ['CLOSED', h => {h.timber.close(false);}],
  ['SESSION', h => {h.f.transport.connection.session = 'replacement-session';}],
  ['PHASE', h => {h.f.transport.connection.phase = 'reconnecting';}],
]) test('H4_TIMBER_POST_RECHECK_' + name + ': second barrier rejects stale input and releases its unused lease', async () => {
  const h = host({gateAt:'post'}); await h.open();
  const pending = h.preview(); await flush();
  try {
    assert.equal(h.preflights.length,2,'H4_TIMBER_POST_BARRIER_' + name);
    change(h);
  } finally {h.gate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,0,'H4_TIMBER_STALE_POST_NO_HTTP_' + name);
  assert.equal(h.cancellations().length,0,'H4_TIMBER_UNSENT_REQUEST_NO_CANCEL_' + name);
  assert.ok(h.released.includes(h.leases[0]),'H4_TIMBER_UNUSED_EXACT_LEASE_RELEASED_' + name);
  assert.doesNotThrow(() => h.f.w.assertEditable(),'H4_TIMBER_NO_UNUSED_LEASE_' + name);
});

test('H4_TIMBER_POST_REJECTS_SAME_KIND_REPLACEMENT: a replacement owner survives local rejection', async () => {
  const h = host({gateAt:'post'}); await h.open();
  const pending = h.preview(); await flush(); let replacement;
  try {
    assert.equal(h.preflights.length,2,'H4_TIMBER_REPLACEMENT_POST_BARRIER');
    h.f.w.finishTimberPreview(h.leases[0]);
    replacement = h.f.w.beginTimberPreview('timber-edit');
    assert.notEqual(replacement,h.leases[0]);
  } finally {h.gate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,0,'H4_TIMBER_REPLACEMENT_NO_HTTP');
  assert.equal(h.cancellations().length,0,'H4_TIMBER_REPLACEMENT_NO_CANCEL');
  assert.doesNotThrow(() => h.f.w.assertTimberPreview(replacement),'H4_TIMBER_REPLACEMENT_OWNER_RETAINED');
});

test('H4_TIMBER_PENDING_RELEASES_NEW_LEASE: native refusal never invents a cancellation token', async () => {
  const h = host({previewResult:{ok:false,code:'PENDING',error:'Another exact native candidate owns the slot'}}); await h.open();
  await h.preview();
  assert.equal(h.previewRequests().length,1,'H4_TIMBER_PENDING_WAS_DISPATCHED');
  assert.equal(h.cancellations().length,0,'H4_TIMBER_PENDING_NO_TOKENLESS_CANCEL');
  assert.equal(h.leases.length,1);
  assert.ok(h.released.includes(h.leases[0]),'H4_TIMBER_PENDING_EXACT_NEW_LEASE_RELEASED');
  assert.doesNotThrow(() => h.f.w.assertEditable(),'H4_TIMBER_PENDING_NOT_STUCK');
  assert.equal(h.timber.beforeWorldMutation(),null,'H4_TIMBER_PENDING_NO_RETIRED_UNKNOWN_CANDIDATE');
});

test('H4_TIMBER_UNKNOWN_RESPONSE_RETAINS_OWNER: transport ambiguity still cannot guess a token', async () => {
  const h = host({lostResponse:true}); await h.open(); await h.preview();
  assert.equal(h.previewRequests().length,1);
  assert.equal(h.cancellations().length,0,'H4_TIMBER_UNKNOWN_NO_GUESSED_CANCEL');
  assert.doesNotThrow(() => h.f.w.assertTimberPreview(h.leases[0]),'H4_TIMBER_UNKNOWN_EXACT_OWNER_RETAINED');
  assert.throws(() => h.f.w.assertEditable(),/候選|確認/,'H4_TIMBER_UNKNOWN_BLOCKS_WRITERS');
});

test('H4_TIMBER_STALE_SUCCESS_EXACT_CANCEL: a dispatched valid token is cancelled exactly once', async () => {
  const h = host({delayResponse:true}); await h.open();
  const pending = h.preview(); await flush();
  assert.equal(h.previewRequests().length,1,'H4_TIMBER_NATIVE_RESPONSE_PENDING');
  h.get('timberEditRole').value = 'secondary';
  h.responseGate.resolve(); await pending;
  assert.deepEqual(h.cancellations().map(item => item.cmd),['timber-edit-cancel 71'],'H4_TIMBER_STALE_CANCELS_EXACT_TOKEN');
  assert.doesNotThrow(() => h.f.w.assertEditable(),'H4_TIMBER_STALE_SUCCESS_RELEASES_AFTER_ACK');
});

test('H4_TIMBER_CANCEL_WAIT_RECHECK: edits while retiring the previous token cannot reuse old operations', async () => {
  const h = host({delayCancel:true}); await h.open(); await h.preview();
  const pending = h.preview(); await flush();
  try {
    assert.deepEqual(h.cancellations().map(item => item.cmd),['timber-edit-cancel 71'],'H4_TIMBER_PREVIOUS_EXACT_CANCEL_WAIT');
    h.get('timberEditRole').value = 'secondary';
  } finally {h.cancelGate.resolve(); await pending;}
  assert.equal(h.previewRequests().length,1,'H4_TIMBER_CANCEL_WAIT_NO_STALE_SECOND_POST');
  assert.equal(h.leases.length,1,'H4_TIMBER_CANCEL_WAIT_NO_SECOND_LEASE');
  assert.doesNotThrow(() => h.f.w.assertEditable(),'H4_TIMBER_OLD_TOKEN_RETIRED_WITHOUT_REPLACEMENT');
});
