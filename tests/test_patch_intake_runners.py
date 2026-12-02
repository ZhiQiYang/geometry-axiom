#!/usr/bin/env python3
"""L1: real Python/Node subprocesses plus synthetic canvas result contracts."""
from __future__ import annotations

import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / '.github/scripts'
if not SCRIPTS.is_dir():
    SCRIPTS = Path(__file__).resolve().parent
MODULE = None
if (SCRIPTS / 'intake_runners.py').is_file():
    spec = importlib.util.spec_from_file_location('intake_runners', SCRIPTS / 'intake_runners.py')
    MODULE = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MODULE)


class IntakeRunnerTests(unittest.TestCase):
    def setUp(self):
        if MODULE is None:
            return
        self.tmp = tempfile.TemporaryDirectory(prefix='l1-runner-tests-')
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.repo = self.base / 'candidate'
        (self.repo / 'tests').mkdir(parents=True)
        (self.repo / 'tests/binaries.py').write_text('REGISTRY = []\n', encoding='utf-8')
        self.control = self.base / 'control'
        self.judge = self.control / '.github/scripts'
        self.judge.mkdir(parents=True)
        for name in ('intake_python_runner.py', 'intake_node_reporter.cjs', 'intake_canvas_runner.py'):
            shutil.copyfile(SCRIPTS / name, self.judge / name)
        (self.control / 'tests').mkdir()
        entry = ROOT / 'tests/_unittest_runner.py'
        if not entry.is_file():
            entry = SCRIPTS / 'reference/tests/_unittest_runner.py'
        shutil.copyfile(entry, self.control / 'tests/_unittest_runner.py')

    def require_control(self):
        self.assertIsNotNone(MODULE, 'L1_RUNNER_IMPLEMENTATION_PRESENT')

    def execute(self, profile, text):
        ext = 'py' if profile == 'python-unittest' else 'cjs'
        target = 'tests/test_probe.' + ext
        (self.repo / target).write_text(text, encoding='utf-8')
        command = MODULE.build_command(profile, target, self.repo, self.judge)
        run = subprocess.run(command['argv'], cwd=command['cwd'],
                             env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
                                  'HOME': str(self.base), 'LANG': 'C.UTF-8', **command['env']},
                             capture_output=True, text=True, encoding='utf-8', timeout=30)
        return MODULE.parse_output(profile, run.stdout, run.stderr, run.returncode, target)

    def python(self, body, before='', after=''):
        text = 'import unittest\n' + before + '\nclass Probe(unittest.TestCase):\n'
        text += ''.join('    ' + line + '\n' for line in body.splitlines()) + after
        return self.execute('python-unittest', text)

    def node(self, body):
        return self.execute('node-test', "const test=require('node:test');const assert=require('node:assert/strict');\n" + body)

    def driver(self, text, *, timeout=10, needs=None):
        for name in ('intake_test_driver.py', 'intake_capture.py', 'intake_runners.py'):
            shutil.copyfile(SCRIPTS / name, self.judge / name)
        target = 'tests/test_probe.py'
        (self.repo / target).write_text(text, encoding='utf-8')
        argv = [sys.executable, '-I', '-B', str(self.judge / 'intake_test_driver.py'),
                'python-unittest', target, str(self.repo), json.dumps(needs or []), str(timeout)]
        result = subprocess.run(argv, cwd=self.repo, capture_output=True, text=True, encoding='utf-8',
                                env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'),
                                     'HOME': str(self.base), 'LANG': 'C.UTF-8'}, timeout=20)
        self.assertEqual(result.stderr, '', 'L1_DRIVER_OUTER_STDERR_EMPTY')
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 1, 'L1_DRIVER_ONE_RESULT')
        self.assertTrue(lines[0].startswith('INTAKE_TEST_DRIVER_RESULT '), 'L1_DRIVER_RESULT_FRAME')
        record = MODULE.strict_json(lines[0][len('INTAKE_TEST_DRIVER_RESULT '):])
        self.assertEqual(record['exit_code'], result.returncode, 'L1_DRIVER_EXIT_BINDING')
        return record

    def test_driver_python_green_and_named_red(self):
        self.require_control()
        green = 'import unittest\nclass Probe(unittest.TestCase):\n    def test_run(self): self.assertEqual(1,1,"L1_DRIVER_RED")\n'
        for text, code in ((green, 0), (green.replace('assertEqual(1,1,', 'assertEqual(1,2,'), 1)):
            record = self.driver(text)
            self.assertTrue(record['build_ok'], 'L1_DRIVER_PYTHON_PREPARATION_COMPLETE')
            self.assertEqual(record['exit_code'], code, 'L1_DRIVER_PYTHON_EXIT')
            parsed = MODULE.parse_output('python-unittest',record['stdout'],record['stderr'],code,'tests/test_probe.py')
            expected = {'outcome':'pass','total':1} if not code else {
                'outcome':'assertion-failure','total':1,
                'failures':[{'test':'test_probe.Probe.test_run','marker':'L1_DRIVER_RED'}]}
            self.assertTrue(MODULE.adjudicate(parsed,expected)['matched'], 'L1_DRIVER_PYTHON_ADJUDICATION')

    def test_driver_real_deadline_is_not_named_red(self):
        self.require_control()
        record = self.driver('import unittest,time\nclass Probe(unittest.TestCase):\n'
                             '    def test_slow(self):\n        print("L1_TIMEOUT_MARKER",flush=True)\n'
                             '        time.sleep(10)\n', timeout=1)
        self.assertEqual(record['exit_code'], 2, 'L1_DRIVER_TIMEOUT_NOT_RED')
        self.assertIn('TimeoutExpired', record.get('error',''), 'L1_DRIVER_REAL_DEADLINE')
        self.assertNotIn('INTAKE_PYTHON_RESULT ', record['stdout'], 'L1_DRIVER_INCOMPLETE_NOT_FINISHED')

    def test_driver_build_failure_preserves_compiler_diagnostic(self):
        self.require_control()
        (self.repo / 'tests/binaries.py').write_text(
            'class Result:\n    ok=False\n    status="failed"\n    detail="L1_COMPILER_DIAGNOSTIC"\n'
            'def build(names): return {name:Result() for name in names}\n', encoding='utf-8')
        record = self.driver('raise AssertionError("SHOULD_NOT_RUN")\n', needs=['bridge'])
        self.assertFalse(record['build_ok'], 'L1_DRIVER_BUILD_FAILURE_NOT_READY')
        self.assertEqual(record['exit_code'], 2, 'L1_DRIVER_BUILD_FAILURE_NOT_RED')
        self.assertIn('L1_BUILD_FAILED', record.get('error',''), 'L1_DRIVER_BUILD_FAILURE_CLASSIFICATION')
        self.assertIn('L1_COMPILER_DIAGNOSTIC', record['build_log'], 'L1_DRIVER_BUILD_DIAGNOSTIC_PRESERVED')
        self.assertEqual(record['stdout'], '', 'L1_DRIVER_BUILD_FAILURE_STOPS_TEST')

    def invocation(self, profile='python-unittest', *, workspace='/synthetic/candidate',
                   judge_dir='/synthetic/trusted controller/scripts'):
        self.assertTrue(callable(getattr(MODULE,'verify_invocation',None)), 'L1_INVOCATION_VALIDATOR_PRESENT')
        target = {'python-unittest':'tests/test_probe.py','node-test':'tests/test_probe.cjs',
                  'canvas-module':'P99999'}[profile]
        command = {'profile':profile,'target':target}
        if profile == 'python-unittest':
            executed = [sys.executable,'-I','-B',judge_dir+'/intake_python_runner.py',workspace,workspace+'/'+target]
        elif profile == 'node-test':
            executed = ['node','--test','--test-reporter',judge_dir+'/intake_node_reporter.cjs',workspace+'/'+target]
        else:
            executed = [sys.executable,'-I','-B',judge_dir+'/intake_canvas_runner.py',workspace]
        record = {'command':[sys.executable,'-I','-B',judge_dir+'/intake_test_driver.py',
                             profile,target,workspace,'[]','9'],
                  'needs':[],'timeout':9,'executed':executed[:]}
        driver = {'profile':profile,'target':target,'needs':[],'timeout':9,'argv':executed[:]}
        return record,driver,command

    def test_invocation_all_fixed_profiles_accept(self):
        self.require_control()
        for profile in ('python-unittest','node-test','canvas-module'):
            with self.subTest(profile=profile):
                record,driver,command = self.invocation(profile)
                self.assertTrue(MODULE.verify_invocation(record,driver,command)['matched'],
                                'L1_INVOCATION_FIXED_PROFILE_ACCEPTED')

    def test_invocation_matches_actual_driver_command(self):
        self.require_control()
        driver = self.driver('import unittest\nclass Probe(unittest.TestCase):\n    def test_ok(self): pass\n')
        record,_,command = self.invocation(workspace=str(self.repo),judge_dir=str(self.judge))
        record.update(timeout=10,executed=driver['argv'][:]);record['command'][-1]='10'
        self.assertTrue(MODULE.verify_invocation(record,driver,command)['matched'],
                        'L1_INVOCATION_ACTUAL_DRIVER_ACCEPTED')

    def test_invocation_outer_command_disagreement_rejected(self):
        self.require_control()
        for index,value in ((0,'/bin/sh'),(1,'-c'),(2,'-m'),(3,'/synthetic/intake_other.py'),
                            (4,'node-test'),(5,'tests/test_other.py')):
            with self.subTest(index=index):
                record,driver,command = self.invocation()
                record['command'][index]=value
                with self.assertRaises(MODULE.RunnerError,msg='L1_INVOCATION_OUTER_COMMAND_MUST_MATCH'):
                    MODULE.verify_invocation(record,driver,command)
        record,driver,command = self.invocation();record['command'].append('extra')
        with self.assertRaises(MODULE.RunnerError,msg='L1_INVOCATION_NO_EXTRA_DRIVER_ARGV'):
            MODULE.verify_invocation(record,driver,command)

    def test_invocation_deadline_disagreement_rejected(self):
        self.require_control()
        for scenario in ('driver','record','argv','too-high','bool','string'):
            with self.subTest(scenario=scenario):
                record,driver,command = self.invocation('node-test')
                if scenario == 'driver': driver['timeout']=10
                elif scenario == 'record': record['timeout']=10
                elif scenario == 'argv': record['command'][-1]='10'
                elif scenario == 'too-high':
                    record['timeout']=driver['timeout']=301;record['command'][-1]='301'
                elif scenario == 'bool':
                    record['timeout']=driver['timeout']=True;record['command'][-1]='1'
                else:
                    record['timeout']=driver['timeout']='9'
                with self.assertRaisesRegex(MODULE.RunnerError,'L1_INVOCATION_TIMEOUT',
                                            msg='L1_INVOCATION_DEADLINE_MUST_MATCH'):
                    MODULE.verify_invocation(record,driver,command)

    def test_invocation_needs_disagreement_rejected(self):
        self.require_control()
        for scenario in ('driver','argv','duplicate','unknown','not-json'):
            with self.subTest(scenario=scenario):
                record,driver,command = self.invocation()
                if scenario == 'driver': driver['needs']=['bridge']
                elif scenario == 'argv': record['command'][-2]='["bridge"]'
                elif scenario in ('duplicate','unknown'):
                    value=['bridge','bridge'] if scenario == 'duplicate' else ['unknown-build']
                    record['needs']=value;driver['needs']=value[:];record['command'][-2]=json.dumps(value)
                else: record['command'][-2]='not JSON'
                with self.assertRaises(MODULE.RunnerError,msg='L1_INVOCATION_NEEDS_MUST_MATCH'):
                    MODULE.verify_invocation(record,driver,command)

    def test_invocation_child_command_disagreement_rejected(self):
        self.require_control()
        for profile in ('python-unittest','node-test','canvas-module'):
            for scenario in ('other-entry','other-workspace','extra'):
                with self.subTest(profile=profile,scenario=scenario):
                    record,driver,command = self.invocation(profile)
                    if scenario == 'other-entry': driver['argv'][3]='/synthetic/other_entry.py'
                    elif scenario == 'other-workspace': driver['argv'][-1]='/synthetic/other-candidate'
                    else: driver['argv'].append('extra')
                    record['executed']=driver['argv'][:]
                    with self.assertRaisesRegex(MODULE.RunnerError,'L1_INVOCATION_EXECUTED',
                                                msg='L1_INVOCATION_PROFILE_STRUCTURE_REQUIRED'):
                        MODULE.verify_invocation(record,driver,command)

    def test_invocation_executed_receipt_disagreement_rejected(self):
        self.require_control()
        record,driver,command = self.invocation();record['executed'][-1]='/synthetic/other.py'
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_INVOCATION_EXECUTED',
                                    msg='L1_INVOCATION_EXECUTED_RECEIPT_MUST_MATCH'):
            MODULE.verify_invocation(record,driver,command)

    def test_invocation_judge_and_interpreter_stay_outside_candidate(self):
        self.require_control()
        for scenario in ('judge','interpreter','dotdot'):
            with self.subTest(scenario=scenario):
                record,driver,command = self.invocation(
                    judge_dir='/synthetic/candidate/control' if scenario == 'judge' else '/synthetic/control')
                if scenario == 'interpreter':
                    record['command'][0]=driver['argv'][0]='/synthetic/candidate/python3'
                    record['executed']=driver['argv'][:]
                elif scenario == 'dotdot': record['command'][6]='/synthetic/elsewhere/../candidate'
                with self.assertRaises(MODULE.RunnerError,msg='L1_INVOCATION_PATH_BOUNDARY'):
                    MODULE.verify_invocation(record,driver,command)

    def test_invocation_validation_does_not_read_candidate(self):
        self.require_control()
        record,driver,command = self.invocation()
        with mock.patch.object(Path,'resolve',side_effect=AssertionError('L1_NO_CANDIDATE_RESOLVE')), \
             mock.patch.object(Path,'is_file',side_effect=AssertionError('L1_NO_CANDIDATE_STAT')), \
             mock.patch.object(Path,'read_bytes',side_effect=AssertionError('L1_NO_CANDIDATE_READ')):
            self.assertTrue(MODULE.verify_invocation(record,driver,command)['matched'],
                            'L1_INVOCATION_REPLAY_IS_PURE')

    def test_python_true_green(self):
        self.require_control()
        result = self.python('def test_ok(self): self.assertEqual(1,1)')
        self.assertEqual(MODULE.adjudicate(result, {'outcome':'pass','total':1})['passed'], 1,
                         'L1_PYTHON_REAL_GREEN')

    def test_python_named_multiline_failure(self):
        self.require_control()
        result = self.python('def test_red(self): self.assertEqual(1,2,"L1_MULTILINE\\nsecond line")')
        expected = {'outcome':'assertion-failure','total':1,
                    'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_MULTILINE'}]}
        self.assertTrue(MODULE.adjudicate(result, expected)['matched'], 'L1_PYTHON_MULTILINE_SAME_ASSERTION')

    def test_python_docstring_failure_keeps_identity(self):
        self.require_control()
        try:
            result = self.python('def test_red(self):\n    """An ordinary unittest description."""\n    self.fail("L1_DOCSTRING_RED")')
        except MODULE.RunnerError as exc:
            self.fail('L1_PYTHON_DOCSTRING_IDENTITY: ' + str(exc))
        self.assertTrue(MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                        'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_DOCSTRING_RED'}]})['matched'],
                        'L1_PYTHON_DOCSTRING_IDENTITY')

    def test_python_description_cannot_supply_assertion_marker(self):
        self.require_control()
        try:
            result = self.python('def test_red(self):\n    """L1_DESCRIPTION_MARKER"""\n    self.fail("OTHER_MARKER")')
        except MODULE.RunnerError as exc:
            self.fail('L1_PYTHON_DESCRIPTION_BLOCK_BINDING: ' + str(exc))
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_WRONG_ASSERTION_MARKER',
                                    msg='L1_PYTHON_DESCRIPTION_NOT_ASSERTION'):
            MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                                      'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_DESCRIPTION_MARKER'}]})

    def test_python_report_must_name_requested_file(self):
        self.require_control()
        report = {'file':'tests/test_other.py','total':1,'run':1,'passed':1,'failed':0,'skipped':0,
                  'blocked_by_error':0,'extra_errors':0,'expected_failed':0,'explicit_skipped':0,
                  'unrun_skipped':0,'expected_failures':[],'skip_items':[],'skip_reasons':{},'failures':[]}
        stdout = 'INTAKE_PYTHON_RESULT ' + json.dumps({'report':report,'log':''}) + '\n'
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_PYTHON_TARGET_BINDING',
                                    msg='L1_PYTHON_OTHER_FILE_REPORT_REJECTED'):
            MODULE.parse_output('python-unittest',stdout,'',0,'tests/test_probe.py')

    def test_python_marker_outside_exception_rejected(self):
        self.require_control()
        result = self.python('def test_red(self):\n    print("L1_NEARBY_MARKER")\n    self.assertEqual(1,2,"WRONG_MARKER")')
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_WRONG_ASSERTION_MARKER'):
            MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                                      'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_NEARBY_MARKER'}]})

    def test_python_same_marker_wrong_test_rejected(self):
        self.require_control()
        result = self.python('def test_wrong(self): self.fail("L1_TARGET")')
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_WRONG_FAILURE_SET'):
            MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                                      'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_TARGET'}]})

    def test_named_marker_cannot_match_another_marker_substring(self):
        self.require_control()
        result = self.python('def test_red(self): self.fail("L1_TARGET_OTHER")')
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_WRONG_ASSERTION_MARKER', msg='L1_EXACT_NAMED_MARKER'):
            MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                                      'failures':[{'test':'test_probe.Probe.test_red','marker':'L1_TARGET'}]})

    def test_python_setup_assertion_is_not_product_red(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_PYTHON_SETUP_ASSERTION', msg='L1_SETUP_ASSERTION_NOT_RED'):
            self.python('def setUp(self): self.fail("L1_NAMED")\ndef test_red(self): pass')

    def test_python_teardown_assertion_is_not_product_red(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_PYTHON_SETUP_ASSERTION'):
            self.python('def tearDown(self): self.fail("L1_NAMED")\ndef test_red(self): pass')

    def test_python_import_cannot_supply_red(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_PYTHON_IMPORT_OR_EMPTY'):
            self.python('def test_red(self): pass', before='raise AssertionError("L1_NAMED")')

    def test_python_setup_error_cannot_supply_red(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError):
            self.python('@classmethod\ndef setUpClass(cls): raise RuntimeError("L1_NAMED")\ndef test_red(self): pass')

    def test_python_skip_cannot_supply_green(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError):
            self.python('def test_skip(self): self.skipTest("not available")')

    def test_python_expected_failure_cannot_supply_green(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError):
            self.python('@unittest.expectedFailure\ndef test_x(self): self.fail("L1_NAMED")')

    def test_python_unexpected_success_cannot_supply_red(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError):
            self.python('@unittest.expectedFailure\ndef test_x(self): pass')

    def test_python_removed_test_is_rejected(self):
        self.require_control()
        result = self.python('def test_ok(self): pass')
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_EXPECTED_TOTAL_OR_COMPLETION', msg='L1_NO_TEST_COUNT_DROP'):
            MODULE.adjudicate(result, {'outcome':'pass','total':2})

    def test_node_true_green_and_named_red(self):
        self.require_control()
        result = self.node("test('ok',()=>assert.equal(1,1));test('red',()=>assert.equal(1,2,'L1_NODE_RED'));")
        self.assertTrue(MODULE.adjudicate(result, {'outcome':'assertion-failure','total':2,
                        'failures':[{'test':'red','marker':'L1_NODE_RED'}]})['matched'], 'L1_NODE_TRUE_ASSERTION')
        result = self.node("test('ok',()=>assert.equal(1,1));test('red',()=>assert.equal(1,1,'L1_NODE_RED'));")
        self.assertEqual(MODULE.adjudicate(result, {'outcome':'pass','total':2})['passed'], 2,
                         'L1_NODE_TRUE_GREEN')

    def test_node_import_is_not_named_red(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError):
            self.node("throw new Error('L1_NAMED');test('red',()=>{});")

    def test_node_nested_suite_keeps_identity(self):
        self.require_control()
        result = self.node("test.describe('suite',()=>{test.it('ok',()=>{});test.it('red',()=>assert.equal(1,2,'L1_NESTED'));});")
        self.assertTrue(MODULE.adjudicate(result, {'outcome':'assertion-failure','total':2,
                        'failures':[{'test':'suite > red','marker':'L1_NESTED'}]})['matched'], 'L1_NODE_NESTED_IDENTITY')

    def test_node_generic_error_is_not_assertion(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_NODE_NOT_ASSERTION'):
            self.node("test('red',()=>{throw new Error('L1_NAMED')});")

    def test_node_hook_assertion_is_not_product_red(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_NODE_NOT_ASSERTION'):
            self.node("test.beforeEach(()=>assert.equal(1,2,'L1_NAMED'));test('red',()=>{});")

    def test_node_stdout_cannot_supply_assertion_marker(self):
        self.require_control()
        result = self.node("test('red',()=>{console.log('L1_FORGED_MARKER');assert.equal(1,2,'OTHER');});")
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_WRONG_ASSERTION_MARKER', msg='L1_NO_LOG_MARKER_SUBSTITUTION'):
            MODULE.adjudicate(result, {'outcome':'assertion-failure','total':1,
                        'failures':[{'test':'red','marker':'L1_FORGED_MARKER'}]})

    def test_node_skip_cannot_supply_green(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_NODE_SKIP_OR_CANCEL'):
            self.node("test.skip('not run',()=>{});test('ok',()=>{});")

    def test_node_zero_test_cannot_supply_green(self):
        self.require_control()
        with self.assertRaises(MODULE.RunnerError, msg='L1_NODE_ZERO_TESTS_REJECTED'):
            self.node("console.log('there are no tests');")

    def test_node_truncated_event_stream_rejected(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError, 'L1_NODE_INCOMPLETE'):
            MODULE.parse_node('INTAKE_NODE_EVENT '+json.dumps({'type':'test:pass','data':{}})+'\n', 0)

    def canvas_record(self, failed=0):
        return {'schema':'geometry-cdp-result/1','completed':True,
                'scope':{'mode':'partial','module':'P99999','filters':['GEOMETRY_CANVAS_MODULE_ONLY'],
                         'modifiers':[],'acceptance':False},
                'goldenCompare':'not compared (partial mode)','skipped':[],
                'unexpectedBrowserExceptions':0,'passedAssertions':2-failed,'failedAssertions':failed,
                'sections':{'P99999':2-failed},'sectionsFailed':{'P99999':failed} if failed else {},
                'sectionOrder':['P99999'],'apiTransportTraceComplete':True}

    def canvas(self, record, *, failed=False, tail=''):
        return ('P99999 A ✓ \nP99999 B '+('✗ false' if failed else '✓ ')+'\nCDP_RESULT '+
                json.dumps(record)+'\n'+tail)

    def test_canvas_complete_named_red(self):
        self.require_control()
        result=MODULE.parse_canvas(self.canvas(self.canvas_record(1),failed=True),1,'P99999')
        self.assertTrue(MODULE.adjudicate(result, {'outcome':'assertion-failure','total':2,
                        'failures':[{'test':'P99999 B','marker':'P99999 B'}]})['matched'], 'L1_CANVAS_NAMED_RED')

    def test_canvas_timeout_never_counts_as_red(self):
        self.require_control()
        record=self.canvas_record(1);record.update(completed=False,fatal='timed out')
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_CANVAS_INCOMPLETE',msg='L1_CANVAS_INCOMPLETE_REJECTED'):
            MODULE.parse_canvas(self.canvas(record,failed=True),1,'P99999')

    def test_canvas_wrong_scope_rejected(self):
        self.require_control()
        record=self.canvas_record();record['scope']['module']='P123'
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_CANVAS_SCOPE'):
            MODULE.parse_canvas(self.canvas(record),0,'P99999')

    def test_canvas_duplicate_summary_rejected(self):
        self.require_control()
        record=self.canvas_record()
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_CANVAS_RESULT_COUNT'):
            MODULE.parse_canvas(self.canvas(record,tail='CDP_RESULT '+json.dumps(record)+'\n'),0,'P99999')

    def test_canvas_count_disagreement_rejected(self):
        self.require_control()
        record=self.canvas_record();record['passedAssertions']=3;record['sections']['P99999']=3
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_CANVAS_NAMED_COUNTS'):
            MODULE.parse_canvas(self.canvas(record),0,'P99999')

    def test_canvas_exception_cannot_supply_named_red(self):
        self.require_control()
        record=self.canvas_record(1);record['unexpectedBrowserExceptions']=1
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_CANVAS_SKIP_OR_EXCEPTION'):
            MODULE.parse_canvas(self.canvas(record,failed=True),1,'P99999')

    def test_command_cannot_inject_shell_or_environment(self):
        self.require_control()
        for value in ('tests/test_ok.py;echo ignored','tests/../test_ok.py','/tests/test_ok.py','tests/test_ok.py\nX'):
            with self.subTest(value=value),self.assertRaisesRegex(MODULE.RunnerError,'L1_COMMAND_PROFILE_TARGET'):
                MODULE.build_command('python-unittest',value,self.repo,self.judge)
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_BINARY_ENV'):
            MODULE.build_command('python-unittest','tests/test_ok.py',self.repo,self.judge,binary_env={'NODE_OPTIONS':'/tmp/a'})

    def test_command_does_not_read_runner_from_candidate(self):
        self.require_control()
        (self.repo/'tests/test_probe.py').write_text('')
        command=MODULE.build_command('python-unittest','tests/test_probe.py',self.repo,self.judge)
        self.assertEqual(command['argv'][3],str(self.judge/'intake_python_runner.py'),'L1_TRUSTED_PYTHON_ENTRY')
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_JUDGE_IN_CANDIDATE'):
            MODULE.build_command('python-unittest','tests/test_probe.py',self.repo,self.repo/'.github/scripts')

    def test_result_json_duplicate_key_rejected(self):
        self.require_control()
        with self.assertRaisesRegex(MODULE.RunnerError,'L1_RESULT_DUPLICATE_KEY'):
            MODULE.strict_json('{"total":1,"total":2}')



class ManualReceiptTests(unittest.TestCase):
    def module(self):
        path = SCRIPTS / 'intake_manual_tests.py'
        self.assertTrue(path.is_file(), 'L1_MANUAL_RECEIPT_ENTRYPOINT')
        spec = importlib.util.spec_from_file_location('manual_test_controller', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_manual_receipt_entrypoint(self):
        self.assertTrue(callable(self.module().verify_receipt), 'L1_MANUAL_REPLAY_ENTRY')

    def test_rebuild_capture_and_replay_independent_sources(self):
        m = self.module()
        spec = importlib.util.spec_from_file_location('intake_core_fixture', Path(__file__).with_name('test_patch_intake.py'))
        base = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(base)
        class AuditableFixture(base.IntakeCoreTests):
            def write(self, path, data):
                if path == '公理層.md':
                    super().write('tests/binaries.py', b'REGISTRY = []\n')
                super().write(path, data)
        case = AuditableFixture('test_manifest_accepts_real_synthetic_artifact')
        case.setUp()
        self.addCleanup(case.doCleanups)
        body = '~~~\n' + chr(96)*3 + 'json\n' + json.dumps(case.manifest) + '\n' + chr(96)*3 + '\n'
        class PublicFixture:
            def get(self, path, *, missing_ok=False):
                if path == '/issues/comments/100':
                    return case.comment(100, body)
                if path.startswith('/issues/comments/'):
                    return case.comments[int(path.rsplit('/', 1)[1])]
                if path == '/git/ref/heads/main':
                    return {'ref': 'refs/heads/main', 'object': {'type': 'commit', 'sha': case.base}}
                if missing_ok:
                    return None
                raise AssertionError(path)
        export = case.area / 'audited'
        m.core.audit_index(PublicFixture(), 100, case.repo, export)
        source = case.area / 'index-body'
        source.write_bytes(body.encode())
        logs = case.area / 'manual'
        def run_fixture(workspace, argv, timeout):
            # This callback only executes the constant one-assertion fixture constructed above.
            actual = [sys.executable, '-I', '-B', str(SCRIPTS / 'intake_test_driver.py'),
                      argv[4], argv[5], str(workspace), argv[7], argv[8]]
            proc = subprocess.run(actual, capture_output=True, env={'PATH': os.environ['PATH'],
                'HOME': str(case.area), 'LANG': 'C.UTF-8'}, timeout=timeout)
            frame = json.loads(proc.stdout.partition(b' ')[2])
            # The in-process fixture uses host-local temporary paths. Canonical execution
            # paths in a real capsule come directly from its unmodified driver frame.
            frame['argv'] = [argv[0], '-I', '-B', '/controller/.github/scripts/intake_python_runner.py',
                             '/candidate', '/candidate/tests/test_probe.py']
            return subprocess.CompletedProcess(argv, proc.returncode,
                ('INTAKE_TEST_DRIVER_RESULT ' + json.dumps(frame) + '\n').encode(), proc.stderr)
        params = (case.repo, export, source, case.base)
        image_id = os.environ.get('GEOMETRY_INTAKE_FIXTURE_IMAGE_ID')
        run = m.Capsule(image_id) if image_id else run_fixture
        mode = 'rootless-podman:' + image_id if image_id else 'benign-test-fixture'
        receipt = m.verify_pipeline(*params, logs, run, mode)
        self.assertEqual([v['label'] for v in receipt['checks']],
            ['step:T','step:P','withdrawal:M_VALUE:before','withdrawal:M_VALUE:red','withdrawal:M_VALUE:restored'],
            'L1_MANUAL_ORDERED_PHASES')
        self.assertEqual([v['verdict']['failed'] for v in receipt['checks']], [1,0,0,1,0], 'L1_MANUAL_NAMED_RED_GREEN')
        self.assertEqual(m.verify_receipt(*params, logs), receipt)
        original = copy.deepcopy(receipt)
        context = {'run_id': '123', 'attempt': '1'}
        bundle = {'schema':'geometry-patch-intake-bundle/1', 'context':context, 'index':case.comment(100, body),
                  'issue':536, 'branch':'intake/100', 'manifest':case.manifest,
                  'manifest_sha256':m.core.sha256(m.core.canonical(case.manifest)),
                  'comments':[case.comments[101], case.comments[102]], 'base_sha':case.base,
                  'base_witness':{'branch':'main','head':case.base}}
        bundle['binding'] = m.core.sha256(m.core.canonical(bundle))
        (logs / 'bundle.json').write_bytes(m.core.canonical(bundle))
        original.update(schema='geometry-patch-intake-receipt/1', mode='isolated-root-supervisor',
                        status='verified', branch='intake/100', context=context, binding=bundle['binding'])
        for item in original['checks']:
            item['matched'] = True
        for item in original['withdrawals']:
            item['restored'] = True
        (logs / 'receipt.json').write_bytes(m.core.canonical(original))
        self.assertEqual(m.verify_original(*params, logs)['final_tree'], receipt['final_tree'])
        changed = dict(original, binding='0'*64)
        (logs / 'receipt.json').write_bytes(m.core.canonical(changed))
        with self.assertRaisesRegex(ValueError, 'L1_MANUAL_ORIGINAL_BINDING'):
            m.verify_original(*params, logs)
        def disallow(change, message):
            with self.subTest(message=message):
                modified = copy.deepcopy(receipt)
                change(modified)
                (logs / 'receipt.json').write_bytes(m.core.canonical(modified))
                with self.assertRaises(ValueError, msg=message):
                    m.verify_receipt(*params, logs)
        disallow(lambda r: r['checks'].pop(), 'L1_MANUAL_NO_MISSING_PHASE')
        disallow(lambda r: r['checks'][0].update(timeout=17), 'L1_MANUAL_NO_WRONG_REGISTRY')
        disallow(lambda r: r['checks'][3].update(tree=r['checks'][4]['tree']), 'L1_MANUAL_NO_WRONG_WITHDRAWAL_TREE')
        disallow(lambda r: r['checks'][1]['verdict'].update(passed=5), 'L1_MANUAL_NO_INVENTED_RESULT')
        (logs / 'receipt.json').write_bytes(m.core.canonical(receipt))
        raw = logs / 'raw/00000.stdout'
        contents = raw.read_bytes()
        raw.write_bytes(contents + b' ')
        with self.assertRaisesRegex(ValueError, 'L1_HASH_RAW_LOG'):
            m.verify_receipt(*params, logs)
        raw.write_bytes(contents)
        modified = copy.deepcopy(case.manifest)
        modified['title'] += ' edited'
        (export / 'manifest.json').write_bytes(m.core.canonical(modified))
        with self.assertRaisesRegex(ValueError, 'L1_MANUAL_INDEX_MANIFEST'):
            m.verify_receipt(*params, logs)
        (export / 'manifest.json').write_bytes(m.core.canonical(case.manifest))
        with self.assertRaisesRegex(ValueError, 'L1_MANUAL_BASE'):
            m.verify_receipt(case.repo, export, source, '1'*40, logs)

    def test_no_host_fallback_for_isolation(self):
        m = self.module()
        with mock.patch.object(m.sys, 'platform', 'win32'), mock.patch.object(subprocess, 'run') as command:
            with self.assertRaisesRegex(ValueError, 'L1_MANUAL_LINUX_ROOTLESS'):
                m.Capsule('sha256:' + '0'*64)
        command.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
