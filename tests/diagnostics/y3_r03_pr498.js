#!/usr/bin/env node
'use strict';
// PR #498 L498-1 / L498-2: one isolated, real native bridge per case. DOM
// presentation is a VM fixture, not a browser verdict. No fake native replies.
// Run with a fresh O2 GEOMETRY_TEST_BRIDGE and case arg: exact-token | retire-reconnect.
const assert = require('node:assert/strict');
const {spawn, execFileSync} = require('node:child_process');
const {once} = require('node:events');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const readline = require('node:readline'), vm = require('node:vm');
const {fixture} = require('../fixtures/reference_workspace_vm.cjs');
const {Session} = require('../../geometry-web/framing-template-session.js');
const F = require('../../geometry-web/project-store.js').Features.Framing;
const ROOT = path.resolve(__dirname, '../..');
const read = relative => fs.readFileSync(path.join(ROOT, 'geometry-web', relative), 'utf8');
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);

async function run(mode) {
  const binary = process.env.GEOMETRY_TEST_BRIDGE;
  assert.ok(binary, 'GEOMETRY_TEST_BRIDGE is required');
  execFileSync('python3', ['-B', '-c', 'import sys; sys.path.insert(0, "tests"); import binaries; binaries.require_fresh("bridge", sys.argv[1])', binary], {cwd: ROOT});
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'y3-pr498-'));
  const child = spawn(binary, [], {cwd: ROOT, stdio: ['pipe', 'pipe', 'inherit']});
  const closed = once(child, 'close');
  const lines = readline.createInterface({input:child.stdout})[Symbol.asyncIterator]();
  async function ask(command) {
    assert.ok(child.stdin.write(command + '\n'), 'native command failed to queue');
    let timer;
    try {
      const row = await Promise.race([lines.next(), new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error('native response timed out')), 10000);
      })]);
      assert.ok(!row.done, 'premature native EOF');
      return JSON.parse(row.value);
    } finally { clearTimeout(timer); }
  }
  async function ok(command) {
    const result = await ask(command);
    assert.equal(result.ok, true, JSON.stringify(result));
    return result;
  }
  async function packet(command, value) {
    const file = path.join(directory, 'request.json');
    fs.writeFileSync(file, JSON.stringify(value));
    return ask(command + ' ' + file);
  }
  async function snapshot() {
    const values = [];
    for (const command of ['dump', 'identity-read', 'newid', 'engineering-read']) values.push(await ok(command));
    return values;
  }
  async function history() {
    // The seed has no newer redo. Walk every frame and restore the cursor.
    const dumps = [(await ok('dump')).text];
    for (;;) {
      if (!(await ask('line undo')).ok) break;
      assert.ok(dumps.length < 16, 'fixture history outside bound');
      dumps.push((await ok('dump')).text);
    }
    for (let i = dumps.length - 2; i >= 0; i--) {
      await ok('line redo');
      assert.equal((await ok('dump')).text, dumps[i]);
    }
    assert.equal((await ask('line redo')).ok, false);
    return dumps;
  }
  const wire = [];
  try {
    await ok('reset');
    await ok('line surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000');
    const parameter = (id, input) => ({op:'put-parameter', value:{id,name:'承接',fields:[{id:1,name:'X',type:'dimension',input}]}});
    const engineering = async operations => packet('engineering-preview', {schema:'engineering-transaction/1',
      expectedRevision:(await ok('engineering-read')).revision, operations});
    const seed = await engineering([
      {op:'publish-material',value:{id:'pr498-board',version:1,kind:'panel',name:'試驗板材',width:915,length:1830,thickness:'6'}},
      parameter(90, '8')]);
    assert.ok(seed.ok && seed.preview.valid, 'engineering fixture rejected');
    await ok('engineering-confirm ' + seed.preview.token);
    const historyBefore = await history();
    const f = await fixture();
    Object.assign(f.env.connection, {session:'pr498-isolated-native',known:true,recovering:false});
    const sessionHeader = f.env.connection.session;
    let captured, loadRecoveryCalls = 0;
    const app = read('app.js');
    const section = (start, end) => {
      const i = app.indexOf(start), j = app.indexOf(end, i + start.length);
      assert.ok(i >= 0 && j > i, 'app.js diagnostic anchors moved');
      return app.slice(i, j);
    };
    Object.assign(f.env, {
      ReferenceWorkspace:f.w, pageRuntimeVersion:'isolated-probe', performance,
      pendingApiResults:new Map(), pendingAssemblyConfirmations:new Map(), acknowledgedApiResults:new Set(), apiRecoveryNeedsAbort:false,
      showConnectionState(){}, renderObjects:async () => true, refreshSurfaces:async () => {}, render:async () => {}, drawObjects(){},
      fetch:async (url, request) => {
        const body = JSON.parse(request.body);
        if (url === '/api') assert.equal(body.session, sessionHeader);
        const result = url === '/api' ? await ask(body.cmd) : await packet(url.endsWith('/read') ? 'framing-template-read' : 'framing-template-preview', body);
        if (url === '/api') wire.push({command:body.cmd, ok:result.ok, code:result.code, error:result.error});
        return {ok:true, status:200, headers:{get:key=>key==='X-Geometry-Session'?sessionHeader:null}, json:async()=>result};
      },
    });
    f.env.document.querySelector = () => null;
    f.env.window.GeometryFramingRecipes = F;
    f.env.window.GeometryFramingSession = {Session:class extends Session { constructor(options) { super(options); captured = this; } }};
    // Stubs cover only presentation and the load recovery observation. The
    // connection gate, receipt loop, retire cleanup and exception path are real.
    f.env.ReferenceWorkspace = Object.assign({}, f.w, {
      recoverLoad: async () => { loadRecoveryCalls++; return true; }, restoreSession:async () => {},
    });
    vm.runInNewContext(section('function checkApiSession(', '// 離線只保留物件畫布') +
      section('function connectionFailed(', '$("connectionRetry").addEventListener') +
      section('async function apiRequest(', 'async function api(cmd)'), f.env, {filename:'app.js (diagnostic slices)'});
    vm.runInNewContext(read('framing-template-workspace.js'), f.env, {filename:'framing-template-workspace.js'});
    const workspace = f.env.window.FramingWorkspace;
    assert.equal(await workspace.open(1, null, 1), true);
    const s = captured;
    s.save(F.create('pr498', 'PR498 真原生診斷'));
    s.selectSource(1, {boundary:'rc',timber:'literal'}, {panel:{id:'pr498-board',version:1},threshold:{parameterId:90,fieldId:1}});
    const before = await snapshot();
    await s.preview();
    const token = s.candidate.token, owner = s.ownerKey;
    const peer = await engineering([parameter(91, '10')]);
    assert.deepEqual([peer.ok, peer.code], [false, 'PENDING'], 'peer must not replace the exact owner');
    // Inject absence using a real out-of-band exact cancel within the *same*
    // process/epoch. Do not pretend the now-blocked engineering path did this.
    const exact = `framing-template-cancel ${token} ${owner}`;
    assert.equal((await ok(exact)).cancelled, true);
    assert.deepEqual(await snapshot(), before, 'out-of-band cancel wrote formal state');
    const phases = [], confirmed = [];
    if (mode === 'exact-token') {
      const reply = await s.confirm();
      confirmed.push(reply.code);
      assert.equal(reply.code, 'TOKEN');
      phases.push(s.phase);
      for (let i = 0; i < 2; i++) {
        await assert.rejects(() => s.cancel(), {code:'TOKEN'});
        phases.push(s.phase);
      }
      assert.throws(() => f.w.assertEditable());
      assert.equal(workspace.close(), false);
    } else {
      await workspace.retireContext();
      phases.push(f.env.connection.phase);
      for (let i = 0; i < 2; i++) {
        await f.env.recoverConnection();
        phases.push(f.env.connection.phase);
      }
      assert.deepEqual(phases, ['error', 'error', 'error']);
      assert.equal(loadRecoveryCalls, 0);
      assert.equal(workspace.isOpen, false);
    }
    const cancellations = wire.filter(row => row.command === exact);
    assert.deepEqual(cancellations.map(row => [row.ok, row.code]), Array(mode === 'exact-token' ? 2 : 3).fill([false, 'TOKEN']));
    assert.ok(s.pending && workspace.pending && s.lease && s.phase === 'cleanup-required');
    assert.ok(equal(await snapshot(), before), 'rejected commands wrote formal state');
    assert.deepEqual(await history(), historyBefore, 'native undo/redo changed');
    const live = await engineering([parameter(91, '10')]);
    assert.ok(live.ok && live.preview.valid, 'native process must still accept independent work');
    assert.equal((await ok('engineering-cancel ' + live.preview.token)).cancelled, true);
    console.log(JSON.stringify({finding:mode === 'exact-token' ? 'L498-1' : 'L498-2', reproduced:true,
      peer:peer.code, token, confirm:confirmed, cancel:cancellations.map(row => row.code), phases, sessionPhase:s.phase,
      pending:s.pending, hostLease:!!s.lease, workspaceOpen:workspace.isOpen, loadRecoveryCalls,
      connectionError:f.env.connection.error, nativeStillResponsive:true, zeroWrite:true, historyExact:true}));
  } finally {
    child.stdin.end();
    let timer;
    try {
      const [code, signal] = await Promise.race([closed, new Promise((_, reject) => {
        timer = setTimeout(() => { child.kill('SIGKILL'); reject(Error('native cleanup timed out')); }, 3000);
      })]);
      assert.equal(code, 0, 'native process failed during cleanup: ' + signal);
    } finally { clearTimeout(timer); fs.rmSync(directory, {recursive:true,force:true}); }
  }
}

const mode = process.argv[2];
assert.ok(['exact-token', 'retire-reconnect'].includes(mode), 'choose exact-token or retire-reconnect');
run(mode).catch(error => { console.error(error); process.exitCode = 1; });
