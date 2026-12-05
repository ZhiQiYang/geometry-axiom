"""Y6: ten real R03/R02 rejections, recovery, state/history, and shipped consumers.

The official bridge and the bounded observer both execute every case. The
observer includes the unchanged bridge and memcmp-checks the live World plus
every occupied undo/redo snapshot. Public history is also walked on the official
binary. A native error is never replaced with a fixture response. The fixture
contains independent literal expectations, not formatter-derived expectations.

The final named MESSAGE assertion is intentionally after native rejection,
zero-write checks and real repaired confirmation. T-only main must reach that
assertion through the consumer's raw fallback, not fail on an absent P import.
The finite DOM consumer runner is adapter evidence, not browser click/layout QA.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests import _bridge  # noqa: E402
from tests.helpers.z4_history_bridge import build  # noqa: E402

FIXTURE = json.loads((ROOT / 'tests/fixtures/y6_native_refusals.json').read_text(encoding='utf-8'))
CASES = {case['key']: case for case in FIXTURE['cases']}
POLICY = '21d364e9cbc1d98bf7d3663d0878829c00adc17f43957127d6cea748b3cebd83'
PARAMETERS = dict(panelWidth=915, panelLength=1830, gap=2, timberWidth=27,
                  timberDepth=33, maxSecondarySpacing=367)
HISTORY_BOUND = 34


class NativeSession:
    """Finite line protocol with real bridge replies and a per-command timeout."""
    def __init__(self, executable, directory):
        if os.name != 'nt':
            import resource
            soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
            resource.setrlimit(resource.RLIMIT_STACK, (max(soft, 16 * 1024 * 1024), hard))
        self.directory = directory
        self.errors = tempfile.TemporaryFile(mode='w+b')
        self.process = subprocess.Popen([str(executable)], cwd=directory, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.errors, text=True, encoding='utf-8', bufsize=1)
        self.output = queue.Queue()
        self.receipts = []
        self.last_wire = ''

        def reader():
            try:
                for line in self.process.stdout:
                    self.output.put(line)
            finally:
                self.output.put(None)
        self.reader = threading.Thread(target=reader, daemon=True)
        self.reader.start()

    def command(self, command):
        self.process.stdin.write(command + '\n')
        self.process.stdin.flush()
        try:
            wire = self.output.get(timeout=15)
        except queue.Empty as error:
            raise AssertionError('Y6_BRIDGE_TIMEOUT: ' + command) from error
        if wire is None:
            try:
                returncode = self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                returncode = None
            self.errors.seek(0)
            raise AssertionError('Y6_BRIDGE_EOF: ' + command +
                                 ' returncode=' + str(returncode) + '\n' +
                                 self.errors.read().decode('utf-8', errors='replace'))
        self.last_wire = wire
        result = json.loads(wire)
        self.receipts.append(dict(command=command, reply=result))
        return result

    def commit(self, command):
        result = self.command('line ' + command)
        if 'preview' in result:
            assert result['preview']['valid'] is True, (command, result)
            result = self.command('line confirm ' + str(result['preview']['token']))
        assert result.get('ok') is True, (command, result)
        return result

    def packet(self, command, value):
        path = self.directory / 'request.json'
        path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
        result = self.command(command + ' ' + str(path))
        self.receipts[-1]['request'] = deepcopy(value)
        return result

    def batch(self, family, operations):
        request = dict(schema=family + '-transaction/1',
            expectedRevision=self.command('engineering-read')['revision'], operations=operations)
        result = self.packet(family + '-preview', request)
        assert result.get('ok') and result['preview']['valid'], result
        result = self.command(family + '-confirm ' + str(result['preview']['token']))
        assert result.get('ok'), result
        return result

    def stop(self):
        try:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        finally:
            self.process.stdout.close()
            self.reader.join(timeout=1)
            self.errors.close()


def parameter(value):
    return dict(op='put-parameter', value=dict(id=90, name='承接門檻', fields=[
        dict(id=1, name='X', type='dimension', input=str(value))]))


def prepare(session, case):
    assert session.command('reset')['ok']
    if case['kind'] == 'framing':
        v = '-y' if case['key'] == 'FRAME_UP' else '+y'
        session.commit('surface 1 origin 0 0 2500 u +x v ' + v +
                       ' outline 0,0 3740,0 3740,2000 0,2000')
        session.batch('engineering', [dict(op='publish-material', value=dict(
            id='r03-board', version=1, kind='panel', name='Y6 明選板材',
            width=915, length=1830, thickness='6')),
            parameter(0 if case['key'] == 'THRESHOLD_REF' else 8)])
        if case['key'] == 'SCOPE_SHAPE':
            session.commit('column 1 at 900 900 size 100 100 z 0 3000')
        if case['key'] == 'EXISTING_GRID':
            session.commit('grid 0 on 1 u 100 v 200')
        stale_read = session.packet('framing-template-read',
            dict(schema='framing-template-read/1', boundaryId=1))
        assert stale_read.get('ok'), stale_read
    else:
        session.commit('boundary 8 outline 0,0 250,0 250,250 0,250 kind room_plan')
        session.batch('engineering', [dict(op='publish-material', value=dict(
            id='pf-board', version=1, kind='panel', name='Y6 明選板材',
            width=100, length=100, thickness='9')), parameter(8)])
        session.batch('panel-fill', [dict(op='put-finish-surface', value=dict(
            id=1, name='Y6 完成面', boundaryId=8, structureSide=1, obstacles=[],
            frame=dict(origin=[0, 0, 0], U='+X', V='+Y', N='+Z')))])
        stale_read = None
    # A valid live redo branch must survive the refusal, not only an empty ring.
    session.commit('spec y6_history 901')
    session.commit('spec y6_history 902')
    session.commit('undo')
    return stale_read


def snapshot(session):
    result = {}
    dump = session.command('dump')
    assert dump.get('ok'), dump
    result['scene'] = dump['text'].encode('utf-8')
    for command in ('objects', 'references', 'newid'):
        reply = session.command(command)
        assert reply.get('ok'), reply
        result[command] = session.last_wire.encode('utf-8')
    result['revision'] = session.command('engineering-read')['revision']
    return result


def public_history(session):
    """Compare every reachable canonical history state, excluding revision ticks."""
    start = snapshot(session)
    trace, counts = [], {}
    for action in ('undo', 'redo'):
        counts[action] = 0
        for _ in range(HISTORY_BOUND):
            reply = session.command('line ' + action)
            state = {k: v for k, v in snapshot(session).items() if k != 'revision'}
            trace.append((action, reply.get('ok'), reply.get('history_changed'), state))
            if not reply.get('ok'):
                break
            counts[action] += 1
        else:
            raise AssertionError('Y6_HISTORY_BOUND: ' + action)
    assert counts['undo'] > 0 and counts['redo'] > counts['undo'], counts
    for _ in range(counts['redo'] - counts['undo']):
        assert session.command('line undo').get('ok')
    restored = snapshot(session)
    assert {k: v for k, v in start.items() if k != 'revision'} == {
        k: v for k, v in restored.items() if k != 'revision'}, 'Y6_HISTORY_CURSOR_RESTORED'
    return trace, counts


def framing_request(read):
    return dict(schema='framing-template-generate/1', expectedRevision=read['revision'],
        contextKey=read['contextKey'], definitionFingerprint=read['definitionFingerprint'],
        boundaryId=1, on=1, template=dict(id='flat-ceiling', version=1, policyFingerprint=POLICY),
        parameters=dict(PARAMETERS), layout=dict(corner='min-min', lengthAlong='v'),
        material=dict(boundary='rc', timber='literal'), sources=dict(
            panel=dict(id='r03-board', version=1), threshold=dict(parameterId=90, fieldId=1)))


def panel_value(case, repair):
    value = dict(id=1, finishSurfaceId=1, panel=dict(id='pf-board', version=1),
        lengthAlong='v', origin=[0, 0], gap=3, pattern='straight',
        threshold=dict(parameterId=90, fieldId=1))
    if case['key'] == 'STAGGER_COINCIDES':
        value.update(pattern='stagger', stagger=dict(axis='u', value=20 if repair else 103))
    if not repair:
        if case['key'] == 'MISSING_FINISH': value['finishSurfaceId'] = 99
        if case['key'] == 'PANEL_FIXED_VERSION': value['panel']['version'] = 99
        if case['key'] == 'GAP_NEGATIVE': value['gap'] = -1
    return value


def make_request(session, case, stale_read=None, repair=False):
    if case['kind'] == 'framing':
        read = stale_read if case['key'] == 'SOURCE_STALE' and not repair else session.packet(
            'framing-template-read', dict(schema='framing-template-read/1', boundaryId=1))
        assert read.get('ok'), read
        request = framing_request(read)
        if case['key'] == 'PANEL_VERSION' and not repair:
            request['parameters']['panelWidth'] = 916
    else:
        read = session.command('panel-fill-read')
        assert read.get('ok'), read
        request = dict(schema='panel-fill-transaction/1', expectedRevision=read['revision'],
            operations=[dict(op='put-panel-fill', value=panel_value(case, repair))])
    return read, request


def repair_sources(session, case):
    key = case['key']
    if key == 'THRESHOLD_REF': session.batch('engineering', [parameter(8)])
    if key == 'SCOPE_SHAPE': session.commit('delete column 1')
    if key == 'FRAME_UP':
        session.commit('surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,2000 0,2000')
    if key == 'EXISTING_GRID': session.commit('delete grid 0')


def write_evidence(case, data):
    directory = os.environ.get('GEOMETRY_Y6_EVIDENCE_DIR')
    if directory:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        (target / (case['id'] + '.json')).write_text(json.dumps(data,
            ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


class Y6NativeRefusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if FIXTURE['schema'] != 'y6-native-refusals/1' or len(CASES) != 10:
            raise AssertionError('Y6_NATIVE_LITERAL_FIXTURE_SCHEMA')
        executable = (os.environ.get(_bridge.ENV_PRIMARY) or
                      str(_bridge.binaries.BY_NAME['bridge'].path))
        cls.bridge = _bridge.binaries.require_fresh('bridge', executable)
        cls.observer = build()
        cls.node = shutil.which('node')
        if not cls.node:
            raise AssertionError('Y6_NODE_REQUIRED')

    def exercise(self, key):
        case, observations, payload = CASES[key], {}, None
        tag = case['id']
        for label, executable in (('official', self.bridge), ('observer', self.observer)):
            with tempfile.TemporaryDirectory(prefix='geometry-y6-native-') as temporary:
                session = NativeSession(executable, Path(temporary))
                try:
                    stale_read = prepare(session, case)
                    history_before = public_history(session) if label == 'official' else None
                    read, request = make_request(session, case, stale_read)
                    extra = {name: session.command(name) for name in
                             ('engineering-read', 'objects', 'newid', 'references', 'surfaces')}
                    before = snapshot(session)
                    pin = session.command('__z4_capture') if label == 'observer' else None
                    if pin:
                        self.assertGreater(pin['undoCount'], 0, tag + '_LIVE_UNDO')
                        self.assertGreater(pin['redoCount'], 0, tag + '_LIVE_REDO')
                        self.assertGreater(pin['historyBytes'], 0, tag + '_LIVE_HISTORY_BYTES')
                    family = 'framing-template' if case['kind'] == 'framing' else 'panel-fill'
                    reply = session.packet(family + '-preview', request)
                    if case['kind'] == 'framing':
                        self.assertIs(reply.get('ok'), False, (tag + '_NATIVE_REFUSAL', reply))
                        raw = reply.get('error')
                    else:
                        self.assertIs(reply.get('ok'), True, (tag + '_NATIVE_ENVELOPE', reply))
                        self.assertIs(reply['preview']['valid'], False, tag + '_NATIVE_REFUSAL')
                        # The first complete diagnostic is the native failure;
                        # later entries (including "candidate rejected") remain
                        # separate native records in the unmodified envelope.
                        raw = reply['preview']['violations'][0]['message']
                    self.assertEqual(case['raw'], raw, tag + '_NATIVE_RAW')
                    self.assertEqual(before, snapshot(session), tag + '_STATE_BYTES_UNCHANGED')
                    memory = session.command('__z4_compare') if pin else None
                    if memory:
                        for field in ('worldEqual', 'historyEqual', 'metadataEqual', 'revisionEqual', 'equal'):
                            self.assertIs(memory[field], True, tag + '_MEMCMP_' + field)
                    if case['kind'] == 'panel-fill':
                        cancelled = session.command('panel-fill-cancel ' + str(reply['preview']['token']))
                        self.assertTrue(cancelled.get('ok'), (tag + '_CANCEL', cancelled))
                        self.assertEqual(before, snapshot(session), tag + '_CANCEL_ZERO_WRITE')
                        if pin:
                            self.assertIs(session.command('__z4_compare')['equal'], True,
                                          tag + '_CANCEL_MEMCMP')
                    if history_before:
                        self.assertEqual(history_before, public_history(session),
                                         tag + '_PUBLIC_HISTORY_UNCHANGED')
                    repair_sources(session, case)
                    recovery_read, recovery_request = make_request(session, case, repair=True)
                    repair_before = snapshot(session)
                    if pin: session.command('__z4_capture')
                    recovery = session.packet(family + '-preview', recovery_request)
                    self.assertTrue(recovery.get('ok') and recovery.get('preview', {}).get('valid'),
                                    (tag + '_RECOVERY_NATIVE', recovery))
                    self.assertEqual(repair_before, snapshot(session), tag + '_RECOVERY_PREVIEW_READONLY')
                    if pin:
                        self.assertIs(session.command('__z4_compare')['equal'], True,
                                      tag + '_RECOVERY_PREVIEW_MEMCMP')
                    terminal = family + '-confirm ' + str(recovery['preview']['token'])
                    if case['kind'] == 'framing': terminal += ' ' + recovery['ownerKey']
                    committed = session.command(terminal)
                    self.assertTrue(committed.get('ok'), (tag + '_RECOVERY_CONFIRM', committed))
                    self.assertNotEqual(repair_before['scene'], snapshot(session)['scene'],
                                        tag + '_RECOVERY_WRITES_REAL_GEOMETRY')
                    positive = session.command('__z4_compare') if pin else None
                    if positive:
                        self.assertIs(positive['worldEqual'], False, tag + '_OBSERVER_POSITIVE_WORLD')
                        self.assertIs(positive['historyEqual'], False, tag + '_OBSERVER_POSITIVE_HISTORY')
                        self.assertIs(positive['equal'], False, tag + '_OBSERVER_POSITIVE_CONTROL')
                    observations[label] = dict(raw=raw, pin=pin, refusalMemory=memory,
                        positiveControl=positive, publicHistoryCounts=history_before[1] if history_before else None,
                        binarySha256=hashlib.sha256(Path(executable).read_bytes()).hexdigest(),
                        stateSha256={k: hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else v
                                     for k, v in before.items()}, recoveryConfirmed=True)
                    if label == 'official':
                        payload = dict(kind=case['kind'], raw=raw,
                            context=dict(case['context'], flow=case['kind']),
                            reply=reply, recovery=recovery, read=read, request=request,
                            operations=request.get('operations'), recoveryRead=recovery_read,
                            recoveryRequest=recovery_request,
                            recoveryOperations=recovery_request.get('operations'),
                            engineering=extra['engineering-read'], objects=extra['objects'],
                            newid=extra['newid'], references=extra['references'],
                            surfaces=extra['surfaces'])
                finally:
                    session.stop()
        self.assertEqual(observations['official']['raw'], observations['observer']['raw'],
                         tag + '_OFFICIAL_OBSERVER_SAME_NATIVE_RAW')
        # Save the genuine input even when the expected T-only MESSAGE assertion fails.
        write_evidence(case, dict(schema='y6-native-refusal-evidence/1', payload=payload,
                                 observations=observations))
        rendered = subprocess.run([self.node, str(ROOT / 'tests/helpers/y6_refusal_render.js')],
            input=json.dumps(payload, ensure_ascii=False), capture_output=True, text=True,
            encoding='utf-8', timeout=30, check=False)
        self.assertEqual(0, rendered.returncode, tag + '_CONSUMER_EXECUTION\n' + rendered.stderr)
        shown = json.loads(rendered.stdout)
        self.assertTrue(shown['replyUnchanged'], tag + '_REPLY_IMMUTABLE')
        primary = shown['text']
        parts = re.search(r'位置：(.*?)原因：(.*?)修改：(.*)', primary, re.S)
        self.assertIsNotNone(parts, tag + '_MESSAGE: missing where / why / fix\n' + primary)
        for field, text in zip(('where', 'why', 'fix'), parts.groups()):
            for pattern in case[field]:
                self.assertRegex(text, pattern, tag + '_MESSAGE: ' + field + '\n' + primary)
        self.assertEqual(case['raw'], shown['raw'], tag + '_COMPLETE_RAW_DIAGNOSTIC')
        self.assertTrue(shown['rawCollapsed'], tag + '_RAW_SECONDARY_COLLAPSED')
        for field in ('hostHistoryUnchanged', 'recoveryEnabled', 'cancelReachable', 'confirmDisabled'):
            self.assertIs(shown[field], True, tag + '_CONSUMER_' + field)
        write_evidence(case, dict(schema='y6-native-refusal-evidence/1', payload=payload,
                                 observations=observations, rendered=shown))

    def test_y6_n01_source_stale(self): self.exercise('SOURCE_STALE')
    def test_y6_n02_panel_version(self): self.exercise('PANEL_VERSION')
    def test_y6_n03_threshold_ref(self): self.exercise('THRESHOLD_REF')
    def test_y6_n04_scope_shape(self): self.exercise('SCOPE_SHAPE')
    def test_y6_n05_frame_up(self): self.exercise('FRAME_UP')
    def test_y6_n06_existing_grid(self): self.exercise('EXISTING_GRID')
    def test_y6_n07_missing_finish(self): self.exercise('MISSING_FINISH')
    def test_y6_n08_panel_fixed_version(self): self.exercise('PANEL_FIXED_VERSION')
    def test_y6_n09_gap_negative(self): self.exercise('GAP_NEGATIVE')
    def test_y6_n10_stagger_coincides(self): self.exercise('STAGGER_COINCIDES')

    def test_y6_unknown_text_and_wrong_flow_keep_exact_bytes(self):
        # T-only fallback is the existing raw path. No missing P import is red.
        script = r'''
const fs=require('node:fs'),path=require('node:path');
const cases=JSON.parse(fs.readFileSync(0,'utf8'));
const sourceRoot=process.env.GEOMETRY_Y6_UI_ROOT||process.cwd();
const file=path.join(sourceRoot,'geometry-web/native-workflow-refusals.js');
const fallback={explain:()=>null,text:raw=>raw};
const api=fs.existsSync(file)?require(file):fallback;
const failures=[];
for(const c of cases){
  const context={...c.context,flow:c.kind};
  const variants=[c.raw+'\n',' '+c.raw,c.raw+' ',c.raw+'；未確認的其他原因',
    'SCHEMA：'+c.raw,'I52: unrelated failure with a shared code'];
  for(const raw of variants){
    if(api.explain(raw,context)!==null||api.text(raw,context)!==raw)
      failures.push({id:c.id,raw,kind:'unknown raw'});
  }
  for(const wrong of [{},{...context,flow:'unknown'},{...context,flow:c.kind==='framing'?'panel-fill':'framing'}]){
    if(api.explain(c.raw,wrong)!==null||api.text(c.raw,wrong)!==c.raw)
      failures.push({id:c.id,context:wrong,kind:'wrong flow'});
  }
}
const scope=cases.find(c=>c.key==='SCOPE_SHAPE');
for(const template of [undefined,{id:'flat-ceiling',version:7},
  {id:'flat-ceiling-rbutt',version:1},{id:'flat-ceiling',version:999}]){
  const context={...scope.context,flow:'framing',template};
  if(api.explain(scope.raw,context)!==null||api.text(scope.raw,context)!==scope.raw)
    failures.push({id:scope.id,template,kind:'no unqualified no-beam explanation for another template'});
}
for(const raw of ['I55: panel-fill 01 references missing finish surface 99',
  'I55: panel-fill 1 references missing finish surface 4294967296',
  'I52: panel-fill 1 needs an existing fixed panel material version\n']){
  const context={flow:'panel-fill',fillId:1};
  if(api.explain(raw,context)!==null||api.text(raw,context)!==raw)
    failures.push({raw,kind:'inexact native number or suffix'});
}
process.stdout.write(JSON.stringify(failures));
'''
        result = subprocess.run([self.node, '-e', script], input=json.dumps(FIXTURE['cases']),
            cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=10, check=False)
        self.assertEqual(0, result.returncode, 'Y6_EXACT_RAW_RUNNER\n' + result.stderr)
        self.assertEqual([], json.loads(result.stdout), 'Y6_UNKNOWN_OR_CONTEXT_FALLBACK_BYTES')


if __name__ == '__main__':
    unittest.main()
