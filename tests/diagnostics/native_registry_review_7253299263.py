#!/usr/bin/env python3
"""Issue #118 comment 7253299263: red tests for tests/native_registry.py review items.

Diagnostic only; not registered as a suite.  Every case runs in an isolated
temporary fixture built by native_registry_contract_check.make_fixture(); the
checkout's tests/suites.d, tests/native-costs.d and registry evidence are never
written.  Each red case fails at a named marker R118_NR<n>_...; a different
failure is an unrelated error, not evidence for the review item.

Usage:
  python3 -B tests/diagnostics/native_registry_review_7253299263.py          # all
  python3 -B tests/diagnostics/native_registry_review_7253299263.py -k NR1  # one item
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import native_registry_contract_check as contract  # noqa: E402

registry = contract.registry
run_all = contract.run_all
ROOT = contract.ROOT

# A real "check" that fails (exit 7) when run as declared, but argparse's
# --help exits 0 before the check body runs.
EXIT_ONLY_CHECK = (
    'import argparse\n'
    'argparse.ArgumentParser().parse_args()\n'
    'raise SystemExit(7)\n')
EXIT_ONLY_NODE = (
    "if (process.argv.includes('--help')) { process.exit(0); }\n"
    'process.exit(7);\n')
# A unittest module without unittest.main(): running it as a script exits 0
# and never executes the failing test.
MUST_FAIL_UNITTEST = (
    'import unittest\n'
    'class PendingBypass(unittest.TestCase):\n'
    '    def test_must_run_and_fail(self):\n'
    "        self.fail('must be executed')\n")


def snapshot(root, folders):
    result = {}
    for folder in folders:
        base = Path(root) / folder
        if base.exists():
            for path in sorted(base.rglob('*')):
                if path.is_file():
                    result[path.relative_to(root).as_posix()] = path.read_bytes()
    return result


class FailingWrite:
    """Patch Path.write_bytes so that call number `fail_at` raises.

    With `partial=True` the failing call first truncates the target and writes
    half the bytes (a torn write), then raises.
    """

    def __init__(self, fail_at, *, partial=False):
        self.fail_at, self.partial, self.calls = fail_at, partial, 0
        self.original = Path.write_bytes

    def __call__(self, path, data):
        self.calls += 1
        if self.calls == self.fail_at:
            if self.partial:
                self.original(path, data[:len(data) // 2])
            raise OSError(28, 'No space left on device (injected)')
        return self.original(path, data)


class NativeRegistryReview7253299263(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='r118-native-registry-review-')
        cls.base = Path(cls.temporary.name)
        cls.template = cls.base / 'template'
        contract.make_fixture(ROOT, cls.template)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.root = self.base / self._testMethodName
        shutil.copytree(self.template, self.root)
        if self.root.resolve() == ROOT.resolve():
            raise AssertionError('R118_NR_FIXTURE_MUST_BE_TEMPORARY')

    # Borrow the synthetic CI fixture of the R386 contract (never real CI evidence).
    path = contract.NativeRegistryContract.path
    write = contract.NativeRegistryContract.write
    ci_fixture = contract.NativeRegistryContract.ci_fixture

    def python(self, relative, *args):
        return subprocess.run([sys.executable, '-B', str(self.root / relative), *args],
                              capture_output=True, timeout=60).returncode

    # ---- item 1 -------------------------------------------------------------
    def test_nr1_new_exit_only_suite_rejects_additional_command_arguments(self):
        cases = (('python-script', 'script:r118-extra', 'tests/r118_extra_check.py', EXIT_ONLY_CHECK),
                 ('node-script', 'node:r118_extra', 'tests/r118_extra_check.js', EXIT_ONLY_NODE))
        for kind, name, relative, body in cases:
            with self.subTest(kind=kind):
                # One fixture per subTest: the tampered fragment of one kind must not be what
                # stops the other kind (init_suite reloads the whole registry first).
                self.root = self.base / ('%s-%s' % (self._testMethodName, kind))
                shutil.copytree(self.template, self.root)
                self.assertNotEqual(self.root.resolve(), ROOT.resolve(), 'R118_NR_FIXTURE_MUST_BE_TEMPORARY')
                (self.root / relative).write_text(body)
                if kind == 'python-script':
                    # The weakening is real: declared run fails, --help passes.
                    self.assertEqual(self.python(relative), 7)
                    self.assertEqual(self.python(relative, '--help'), 0)
                registry.init_suite(self.root, name=name, file=relative, kind=kind)
                # Positive control: the tool-generated declaration loads.
                registry.load_registry(self.root)
                row = json.loads(self.path(name).read_bytes())
                row['execution']['cmd'] = row['execution']['cmd'] + ['--help']
                self.write(self.path(name), row)
                try:
                    registry.load_registry(self.root)
                except ValueError as exc:
                    self.assertIn('R386_NATIVE_EXECUTION_FILE_BINDING', str(exc))
                else:
                    self.fail('R118_NR1_NEW_SCRIPT_EXTRA_ARGS_ACCEPTED: load_registry accepted new %s '
                              'cmd %r (extra argument after the bound file)' % (kind, row['execution']['cmd']))

    # ---- item 2 -------------------------------------------------------------
    def check_registry_problems(self):
        with mock.patch.object(run_all, 'ROOT', self.root), \
                mock.patch.object(run_all, 'HERE', self.root / 'tests'):
            return run_all.check_registry()

    def test_nr2_top_level_unittest_file_cannot_use_exit_only_kind(self):
        relative = 'tests/test_r118_pending_bypass.py'
        (self.root / relative).write_text(MUST_FAIL_UNITTEST)
        # The real failing test is never executed when run as a script.
        self.assertEqual(self.python(relative), 0)
        # Control: unregistered, the census flags it.
        self.assertTrue(any('test_r118_pending_bypass' in p for p in self.check_registry_problems()))
        # Control: a non-test_ exit-code check is still allowed as python-script.
        (self.root / 'tests/r118_plain_check.py').write_text('raise SystemExit(0)\n')
        registry.init_suite(self.root, name='script:r118-plain', file='tests/r118_plain_check.py',
                            kind='python-script')
        try:
            registry.init_suite(self.root, name='script:r118-pending-bypass', file=relative,
                                kind='python-script')
        except ValueError:
            return
        row = json.loads(self.path('script:r118-pending-bypass').read_bytes())
        registry.load_registry(self.root)  # formally loadable, no pending census
        census = [p for p in self.check_registry_problems() if 'test_r118_pending_bypass' in p]
        self.fail('R118_NR2_TEST_FILE_REGISTERED_EXIT_ONLY: init_suite accepted %s as python-script '
                  '(expected=%r); load_registry passes and the disk census no longer flags it (%r); '
                  'running it exits 0 without executing test_must_run_and_fail'
                  % (relative, row['expected'], census))

    # ---- item 3 -------------------------------------------------------------
    FOLDERS = (registry.SUITES, registry.COSTS, registry.SOURCES)

    def pending_import(self, fault):
        contract.isolate_synthetic_ci(self.root)
        responses, arguments = self.ci_fixture(pending=True)
        before = snapshot(self.root, self.FOLDERS)
        with mock.patch.object(Path, 'write_bytes', autospec=True, side_effect=fault):
            with self.assertRaises(OSError):
                registry.import_ci_cost(self.root, self.root, **arguments, fetch=responses.__getitem__)
        after = snapshot(self.root, self.FOLDERS)
        added = sorted(after.keys() - before.keys())
        changed = sorted(p for p in before.keys() & after.keys() if before[p] != after[p])
        return added, changed, arguments

    def test_nr3_control_pending_import_without_fault_delivers_three_files(self):
        contract.isolate_synthetic_ci(self.root)
        responses, arguments = self.ci_fixture(pending=True)
        imported = registry.import_ci_cost(self.root, self.root, **arguments, fetch=responses.__getitem__)
        self.assertEqual(len(imported), 3)
        registry.load_registry(self.root)
        self.assertEqual(registry.timing_profile(self.root)['added'][arguments['name']], 1000)

    def test_nr3a_pending_cost_import_second_write_failure_is_zero_write(self):
        added, changed, _ = self.pending_import(FailingWrite(2))
        if added or changed:
            self.fail('R118_NR3_IMPORT_NOT_ZERO_WRITE: failed import left added=%r changed=%r' % (added, changed))

    def test_nr3b_pending_cost_import_torn_third_write_is_zero_write(self):
        added, changed, arguments = self.pending_import(FailingWrite(3, partial=True))
        if added or changed:
            try:
                registry.load_registry(self.root, allow_pending=True)
                state = 'registry still loads'
            except ValueError as exc:
                state = 'registry now unreadable: ' + str(exc)[:120]
            self.fail('R118_NR3_IMPORT_NOT_ZERO_WRITE: failed import left added=%r changed=%r (%s)'
                      % (added, changed, state))

    # ---- item 4 -------------------------------------------------------------
    def bumped_entries(self, *names):
        entries = copy.deepcopy(registry.expected(self.root)['suites'])
        for name in names:
            entries[name]['count'] += 1
        return entries

    def test_nr4a_update_expected_of_sealed_suite_writes_then_demands_amendment(self):
        """Decided direction: write, revalidate, do not roll the fragment back, name the suite.

        update_expected() must not return normally while the registry is unloadable; it
        raises a named error listing the sealed suite that needs --amend-suite, keeps the
        new fragment, touches nothing else, and the named remedy really restores the registry.
        """
        name = 'py:test_unittest_runner'
        relative = self.path(name).relative_to(self.root).as_posix()
        entries = self.bumped_entries(name)
        row = json.loads(self.path(name).read_bytes())
        wanted = dict(row, expected=entries[name])
        self.assertNotEqual(row['expected'], entries[name])
        before = snapshot(self.root, (registry.SUITES,))
        self.assertIn(relative, before)
        amendment = self.root / registry.AMENDMENTS / (registry.key(name) + '.json')
        self.assertFalse(amendment.exists())
        try:
            registry.update_expected(self.root, entries)
        except ValueError as exc:
            message = str(exc)
        else:
            try:
                registry.load_registry(self.root)
            except ValueError as exc:
                self.fail('R118_NR4_UPDATE_EXPECTED_SILENT_INVALID: update_expected returned normally, '
                          'then load_registry raised %s' % str(exc)[:160])
            self.fail('R118_NR4_UPDATE_EXPECTED_NO_AMENDMENT_DEMAND: update_expected changed the expected '
                      'of sealed %s and returned normally without demanding --amend-suite' % name)
        if 'R386_NATIVE_EXPECTED_AMENDMENT_REQUIRED' not in message or name not in message:
            self.fail('R118_NR4_UPDATE_EXPECTED_UNNAMED_REFUSAL: expected '
                      'R386_NATIVE_EXPECTED_AMENDMENT_REQUIRED naming %s, got %s' % (name, message[:200]))
        after = snapshot(self.root, (registry.SUITES,))
        if after.get(relative) != registry.canonical_bytes(wanted):
            state = 'unchanged' if after.get(relative) == before[relative] else 'neither old nor new'
            self.fail('R118_NR4_UPDATE_EXPECTED_FRAGMENT_NOT_KEPT: after the refusal %s is %s; the decided '
                      'direction keeps the written fragment (no pre-write refusal, no rollback)'
                      % (relative, state))
        self.assertEqual(json.loads(after[relative])['expected'], entries[name])
        others = sorted(p for p in before.keys() | after.keys()
                        if p != relative and before.get(p) != after.get(p))
        if others:
            self.fail('R118_NR4_UPDATE_EXPECTED_TOUCHED_OTHER_FRAGMENTS: %r' % others)
        self.assertFalse(amendment.exists(), 'update_expected must not write the amendment by itself')
        # Until the amendment exists the registry stays honestly unloadable.
        with self.assertRaisesRegex(ValueError, 'R386_NATIVE_LEGACY_EXECUTION_PIN'):
            registry.load_registry(self.root)
        # The remedy named by the message works on exactly this state.
        registry.amend_suite(self.root, name=name, reason='R118 NR4a fixture: reviewed count increase')
        self.assertTrue(amendment.is_file())
        loaded = {r['name']: r['expected'] for r in registry.load_registry(self.root)}
        self.assertEqual(loaded[name], entries[name])
        self.assertEqual(snapshot(self.root, (registry.SUITES,)), after)

    def test_nr4b_update_expected_second_write_failure_is_not_rolled_back(self):
        names = ('py:test_unittest_runner', 'py:test_serve')
        entries = self.bumped_entries(*names)
        before = snapshot(self.root, (registry.SUITES,))
        with mock.patch.object(Path, 'write_bytes', autospec=True, side_effect=FailingWrite(2)):
            with self.assertRaises(OSError):
                registry.update_expected(self.root, entries)
        after = snapshot(self.root, (registry.SUITES,))
        changed = sorted(p for p in before if before[p] != after.get(p))
        if changed:
            self.fail('R118_NR4_UPDATE_EXPECTED_NOT_ROLLED_BACK: failed update left %r rewritten' % changed)

    # ---- item 5 -------------------------------------------------------------
    def measure(self, name, relative, needs):
        (self.root / relative).write_text(
            'import unittest\nclass Example(unittest.TestCase):\n def test_one(self): self.assertEqual(1, 1)\n')
        registry.init_suite(self.root, name=name, file=relative, kind='unittest', needs=needs)
        registry.load_registry(self.root, allow_pending=True)
        shutil.copyfile(ROOT / 'tests/_unittest_runner.py', self.root / 'tests/_unittest_runner.py')
        shutil.copyfile(ROOT / 'tests/binaries.py', self.root / 'tests/binaries.py')
        # Every real binary name is known but not built; no compiler is invoked.
        infos = {b.name: mock.Mock(state='missing', reason='fixture: not built', path=None)
                 for b in run_all.binaries.REGISTRY}
        output = io.StringIO()
        with mock.patch.object(run_all, 'ROOT', self.root), \
                mock.patch.object(run_all, 'HERE', self.root / 'tests'), \
                mock.patch.object(run_all, 'EXPECTED_FILE', self.root / 'tests/run_all.expected.json'), \
                mock.patch.object(run_all, 'LOG_DIR', self.root / 'logs'), \
                mock.patch.object(run_all.binaries, 'OUT_DIR', self.root / 'out'), \
                mock.patch.object(run_all.binaries, 'inspect_all', return_value=infos), \
                mock.patch.object(run_all, 'child_env', return_value={}), \
                mock.patch.object(run_all.subprocess, 'check_output', return_value='f' * 40), \
                contextlib.redirect_stdout(output):
            return run_all.main(['--measure-suite', name, '--report', str(self.root / 'measurement.json')])

    def test_nr5_control_known_need_is_an_environment_problem_not_a_crash(self):
        code = self.measure('py:test_r118_known_need', 'tests/test_r118_known_need.py', ['bridge'])
        self.assertIsInstance(code, int)

    def test_nr5_unknown_need_is_rejected_by_the_registry(self):
        name, relative = 'py:test_r118_unknown_need', 'tests/test_r118_unknown_need.py'
        try:
            code = self.measure(name, relative, ['brigde'])
        except ValueError:
            return  # rejected as a named registry error: the wanted behavior
        except KeyError as exc:
            self.fail('R118_NR5_UNKNOWN_NEED_KEYERROR: init_suite/load_registry accepted needs=[brigde]; '
                      'run_all --measure-suite crashed with KeyError %s before any report' % exc)
        self.fail('R118_NR5_UNKNOWN_NEED_ACCEPTED: measurement returned %r for an unknown need' % code)


if __name__ == '__main__':
    unittest.main(verbosity=2)
