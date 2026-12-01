'use strict';
// Real bridge + shipping Python transport + production Session. The VM fixture
// supplies project/lease ownership only; it does not supply geometry answers.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const path = require('node:path');
const {fixture} = require('./fixtures/reference_workspace_vm.cjs');
const F = require('../geometry-web/framing-recipes.js');
const {Session} = require('../geometry-web/framing-template-session.js');
const PanelFill = require('../geometry-web/panel-fill-adapter.js');

const existing = Object.freeze({fillId: 9, hostId: 12, gridId: 14});
const sources = Object.freeze({panel: {id: 'u4-board', version: 1}, threshold: {parameterId: 90, fieldId: 1}});
const material = Object.freeze({boundary: 'rc', timber: 'literal'});
const room = Object.freeze({width: 3740, height: 3000});
const acceptedOffset = 916;
const rejectedOffset = 1;

function native(t) {
  const child = spawn(process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3'),
    ['-B', path.join(__dirname, 'helpers/u4_session_bridge.py')], {stdio: ['pipe', 'pipe', 'pipe']});
  let errors = '', waiting = null, exited = false;
  const output = createInterface({input: child.stdout});
  child.stderr.on('data', bytes => { errors += bytes.toString(); });
  output.on('line', line => {
    const pending = waiting; waiting = null;
    if (!pending) return;
    try {
      const value = JSON.parse(line);
      if (value.helperError) throw Error('U4_SESSION_INFRASTRUCTURE: ' + JSON.stringify(value.helperError) + '\n' + errors);
      pending.resolve(value);
    } catch (error) { pending.reject(error); }
  });
  const stop = reason => {
    exited = true;
    if (waiting) { waiting.reject(Error('U4_SESSION_BRIDGE_EXIT: ' + reason + '\n' + errors)); waiting = null; }
  };
  child.on('error', error => stop(error.message));
  child.on('exit', (code, signal) => stop('code=' + code + ' signal=' + signal));
  t.after(async () => {
    child.stdin.end();
    if (!exited) await new Promise(resolve => {
      const timeout = setTimeout(() => { child.kill(); resolve(); }, 1000);
      child.once('exit', () => { clearTimeout(timeout); resolve(); });
    });
    output.close();
  });
  const request = value => {
    if (waiting || exited) throw Error('U4_SESSION_PROTOCOL: bridge requests must be serial and live');
    return new Promise((resolve, reject) => {
      waiting = {resolve, reject}; child.stdin.write(JSON.stringify(value) + '\n');
    });
  };
  return {
    seed: offset => request({operation: 'seed', value: {...room, offset}}),
    setOffset: value => request({operation: 'set-offset', value}),
    state: () => request({operation: 'state'}),
    command: value => request({operation: 'command', value}),
    post: (url, value) => request({operation: 'post', url, value}),
  };
}

async function ready(t, offset) {
  const bridge = native(t); await bridge.seed(offset);
  const f = await fixture(); f.env.connection.session = 'u4-native-session';
  const session = new Session({host: f.w, transport: bridge, boundaryId: 1, template: F.TEMPLATES.find(t => t.version === 2)});
  await session.open();
  session.save(F.create('u4', '沿用已確認交丁', {...F.DEFAULTS}, {corner: 'min-min', lengthAlong: 'v'}, 2));
  session.selectSource(1, material, sources, existing);
  return {bridge, session, ...f};
}

function chain(world) {
  return world.split('\n').filter(line => /^(finish-surface|panel-fill|derived-placement|grid) /.test(line));
}

test('U4_SESSION_REAL_STAGGER reuses the exact R02 chain, cancels without writes and confirms one native history entry', {timeout: 30000}, async t => {
  const {bridge, session, w} = await ready(t, acceptedOffset);
  const before = await bridge.state(), saved = structuredClone(w.readFeatureAttachment(F.KIND));
  assert.deepEqual(session.payload().existing, existing);
  let preview;
  try { preview = await session.preview(); }
  catch (error) { assert.fail('U4_SESSION_ACCEPTS_CONFIRMED_STAGGER: ' + error.message); }
  assert.equal(session.phase, 'confirmable');
  assert.deepEqual(preview.existing, existing, 'U4_SESSION_EXACT_NATIVE_CHAIN');
  assert.ok(preview.members.length > 0 && preview.members.every(m => m.geometry.surface === existing.hostId));
  assert.deepEqual(await bridge.state(), before, 'U4_SESSION_PREVIEW_ZERO_WRITE');
  await session.cancel();
  assert.equal(session.pending, false, 'U4_SESSION_CANCEL_RELEASES_LEASE');
  assert.deepEqual(await bridge.state(), before, 'U4_SESSION_CANCEL_ZERO_WRITE');
  assert.deepEqual(w.readFeatureAttachment(F.KIND), saved, 'U4_SESSION_EXISTING_FILL_NOT_IN_RECIPE');
  const second = await session.preview();
  assert.deepEqual(second.members, preview.members, 'U4_SESSION_CANCEL_CONSUMES_NO_IDS');
  const result = await session.confirm();
  assert.equal(result.ok, true);
  assert.equal(result.history_changed, true, 'U4_SESSION_NATIVE_CONFIRM_HISTORY');
  assert.equal(BigInt(result.revision), BigInt(before.revision) + 1n, 'U4_SESSION_ONE_NATIVE_REVISION');
  assert.equal(session.phase, 'committed');
  assert.equal(session.pending, false);
  const after = await bridge.state();
  assert.deepEqual(chain(after.world), chain(before.world), 'U4_SESSION_KEEP_CONFIRMED_FILL_BYTES');
  assert.equal((await bridge.command('references')).timbers.length, preview.members.length);
  assert.equal((await bridge.command('line undo')).ok, true);
  assert.equal((await bridge.state()).world, before.world, 'U4_SESSION_UNDO_RETAINS_R02');
  assert.equal((await bridge.command('line redo')).ok, true);
  assert.equal((await bridge.state()).world, after.world, 'U4_SESSION_REDO_EXACT');
  assert.equal(session.selectedSource, null, 'U4_SESSION_NO_AUTO_REBIND_AFTER_COMMIT');
});

test('U4_SESSION_REAL_REFUSAL identifies the board edge causing a jig-mark conflict, writes nothing and permits a corrected fresh selection', {timeout: 30000}, async t => {
  const {bridge, session} = await ready(t, rejectedOffset);
  const before = await bridge.state();
  await assert.rejects(() => session.preview(), error => {
    assert.equal(error.code, 'STAGGER_MARK_CONFLICT', 'U4_SESSION_NATIVE_EDGE_CODE');
    assert.match(error.message, /位置：/);
    assert.match(error.message, /鋪排\s*9/);
    assert.match(error.message, /板片/);
    assert.match(error.message, /[uv].*mm/);
    assert.match(error.message, /原因：/);
    assert.match(error.message, /修改：/);
    assert.match(error.message, /交丁量/);
    return true;
  }, 'U4_SESSION_ACTIONABLE_STAGGER_EDGE');
  assert.equal(session.phase, 'rejected');
  assert.equal(session.pending, false, 'U4_SESSION_REFUSAL_RELEASES_LEASE');
  assert.deepEqual(await bridge.state(), before, 'U4_SESSION_REFUSAL_ZERO_WRITE');
  await assert.rejects(() => session.confirm(), /FT_NOT_CONFIRMABLE/);
  await session.cancel();
  assert.deepEqual(await bridge.state(), before, 'U4_SESSION_REFUSAL_CANCEL_ZERO_WRITE');
  await bridge.setOffset(acceptedOffset);
  await session.open(); session.select('u4');
  assert.equal(session.selectedSource, null, 'U4_SESSION_CORRECTION_REQUIRES_RESELECT');
  session.selectSource(1, material, sources, existing);
  const preview = await session.preview();
  assert.equal(preview.supportComplete, true, 'U4_SESSION_CORRECTED_NATIVE_CANDIDATE');
  await session.cancel();
});

test('U4_ADAPTER_REAL_STAGGER retains native signed board and band keys without converting or reconstructing geometry', {timeout: 30000}, async t => {
  const bridge = native(t); await bridge.seed(acceptedOffset);
  const reply = await bridge.command('panel-fill-read');
  const actual = PanelFill.contract(reply).state;
  assert.deepEqual(actual, reply.uiContract.state, 'U4_ADAPTER_EXACT_NATIVE_STATE');
  const fill = actual.panelFills.find(row => row.definition.id === existing.fillId);
  assert.deepEqual(fill.definition.stagger, {axis: 'v', value: acceptedOffset});
  assert.ok(fill.derived.tiles.some(tile => tile.i === '1' && tile.j === '-1'), 'U4_ADAPTER_NEGATIVE_BOARD_INDEX_RETAINED');
  assert.ok(fill.derived.seamLines.some(seam => seam.axis === 'v' && seam.band === '1'), 'U4_ADAPTER_BAND_RETAINED');
  const grid = actual.fillGrids.find(row => row.id === existing.gridId);
  assert.equal(grid.derived.staggerAxis, 'v');
  assert.equal(grid.derived.staggerDelta, String(acceptedOffset));
  const broken = structuredClone(reply);
  broken.uiContract.state.fillGrids.find(row => row.id === existing.gridId).derived.staggerDelta = acceptedOffset;
  assert.throws(() => PanelFill.contract(broken), /來源主格索引與結構側/, 'U4_ADAPTER_NO_IMPLICIT_INTEGER_COERCION');
});
