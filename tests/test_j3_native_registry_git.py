"""J3／P460-1：Git 故障不得冒充歷史缺檔；保留 #508 的 archive 語意。"""
from __future__ import annotations

import contextlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_registry as registry

REV = '1' * 40
BLOB = '2' * 40
OTHER = '3' * 40
ROOT = Path('/j3-native-registry-unit-fixture')


class GitProbeFailures(unittest.TestCase):
    def setUp(self):
        for name in ('_UNAVAILABLE', '_DERIVED'):
            getattr(registry, name, {}).clear()

    def probe(self, stage, *, repeat=False, malformed=None, entrypoint='bytes'):
        checks = 0
        calls = []

        def fake_run(argv, **kwargs):
            nonlocal checks
            args = tuple(argv[3:])
            calls.append(args)
            out, code, error = '', 0, ''
            if args[:2] == ('rev-parse', '--absolute-git-dir'):
                out = '/j3-native-registry-unit-fixture/.git\n'
            elif args[:2] == ('cat-file', '-e'):
                pass
            elif args[:2] == ('config', '--get-regexp'):
                out = 'remote.origin.promisor true\n'
            elif args[0] == 'show':
                code, error = 128, 'show-probe-failure\n'
            elif args[0] == 'ls-tree':
                if stage == 'tree':
                    code, error = 128, 'tree-probe-failure\n'
                elif stage == 'tree-oserror':
                    raise OSError('tree-probe-oserror')
                elif stage == 'tree-timeout':
                    raise subprocess.TimeoutExpired(argv, 30, stderr=b'tree-probe-timeout')
                elif stage == 'absent':
                    pass
                else:
                    out = '100644 blob ' + BLOB + '\tsample\0'
            elif args[:2] == ('cat-file', '--batch-check'):
                checks += 1
                if stage == 'after' and checks == 1:
                    out = BLOB + ' missing\n'
                elif stage in ('before', 'after'):
                    code, error = 128, 'batch-probe-failure\n'
                    out = malformed if malformed is not None else ''
                elif stage == 'malformed':
                    out = malformed
                elif stage == 'still-missing':
                    out = BLOB + ' missing\n'
                else:
                    out = BLOB + ' blob 1\n'
            else:
                raise AssertionError('unexpected argv ' + repr(args))
            text = kwargs.get('text', False)
            return subprocess.CompletedProcess(argv, code,
                out if text else out.encode(), error if text else error.encode())

        def invoke():
            if entrypoint == 'sources':
                return registry._legacy_base_sources(ROOT, REV)
            if entrypoint == 'archive':
                return registry.legacy_execution_from_git(ROOT, REV)
            return registry._git_bytes(ROOT, REV, 'sample')

        errors = []
        with mock.patch.object(registry.subprocess, 'run', side_effect=fake_run), \
                mock.patch.object(registry, '_bounded_fetch', create=True) as fetch:
            for _ in range(2 if repeat else 1):
                try:
                    invoke()
                except Exception as exc:
                    errors.append(exc)
                else:
                    errors.append(None)
            fetch_calls = fetch.call_count
        return errors, calls, fetch_calls

    def assert_unavailable(self, caught, marker, *details):
        self.assertIsInstance(caught, OSError, marker + ': ' + repr(caught))
        self.assertNotIsInstance(caught, ValueError, marker)
        self.assertIn('R386_NATIVE_BASE_OBJECTS_UNAVAILABLE', str(caught), marker)
        for detail in details:
            self.assertIn(detail, str(caught), marker)
        self.assertTrue(getattr(registry, '_UNAVAILABLE', {}), marker + '_CACHED')

    def test_tree_failure_is_not_a_missing_path(self):
        errors, _, _ = self.probe('tree')
        self.assert_unavailable(errors[0], 'P460_TREE_QUERY_FAILURE_NOT_ABSENCE',
                                'ls-tree', '128', 'tree-probe-failure')

    def test_batch_before_fetch_failure_is_not_absence(self):
        for answer in ('', BLOB + ' blob 1\n'):
            with self.subTest(answer=answer):
                getattr(registry, '_UNAVAILABLE', {}).clear()
                errors, _, _ = self.probe('before', malformed=answer)
                self.assert_unavailable(errors[0], 'P460_BATCH_BEFORE_FAILURE_NOT_ABSENCE',
                                        'batch-check-before', '128', 'batch-probe-failure')

    def test_batch_after_fetch_failure_is_not_absence(self):
        for answer in ('', BLOB + ' blob 1\n'):
            with self.subTest(answer=answer):
                getattr(registry, '_UNAVAILABLE', {}).clear()
                errors, _, fetches = self.probe('after', malformed=answer)
                self.assert_unavailable(errors[0], 'P460_BATCH_AFTER_FAILURE_NOT_ABSENCE',
                                        'batch-check-after', '128', 'batch-probe-failure')
                self.assertEqual(fetches, 1, 'P460_ONLY_MISSING_BLOBS_FETCHED')

    def test_batch_reply_must_cover_each_requested_oid_once(self):
        invalid = ['', BLOB + ' blob 1', OTHER + ' blob 1\n',
                   BLOB + ' blob 1\n' + BLOB + ' blob 1\n',
                   BLOB + ' tree 1\n', BLOB + ' blob -1\n',
                   BLOB + ' blob 1 extra\n', 'missing\n']
        for answer in invalid:
            with self.subTest(answer=answer):
                getattr(registry, '_UNAVAILABLE', {}).clear()
                errors, _, _ = self.probe('malformed', malformed=answer)
                self.assert_unavailable(errors[0], 'P460_BATCH_EXACT_OID_REPLY_REQUIRED',
                                        'batch-check-before')

    def test_successful_absent_path_keeps_the_original_value_error(self):
        errors, _, fetches = self.probe('absent')
        self.assertIsInstance(errors[0], ValueError, 'P460_REAL_ABSENCE_REMAINS_COMPATIBLE')
        self.assertEqual(str(errors[0]), 'R386_NATIVE_BASE_ORIGINAL_REQUIRED: sample')
        self.assertFalse(getattr(registry, '_UNAVAILABLE', {}))
        self.assertEqual(fetches, 0)

    def test_present_path_with_failed_show_is_not_absence(self):
        errors, _, _ = self.probe('present-show-fails')
        self.assert_unavailable(errors[0], 'P460_PRESENT_PATH_READ_FAILURE_NOT_ABSENCE',
                                'show', '128', 'show-probe-failure')

    def test_oserror_and_timeout_are_named_and_cached(self):
        for stage in ('tree-oserror', 'tree-timeout'):
            with self.subTest(stage=stage):
                getattr(registry, '_UNAVAILABLE', {}).clear()
                errors, _, _ = self.probe(stage)
                self.assert_unavailable(errors[0], 'P460_PROBE_OS_FAILURE_NOT_ABSENCE',
                                        'ls-tree', stage.replace('tree-', 'tree-probe-'))

    def test_same_base_failure_does_not_repeat_git_queries(self):
        errors, calls, fetches = self.probe('tree', repeat=True)
        self.assert_unavailable(errors[0], 'P460_FAILURE_CACHE_STOPS_REPEAT')
        self.assertEqual(type(errors[0]), type(errors[1]), 'P460_CACHED_ERROR_CLASS')
        self.assertEqual(str(errors[0]), str(errors[1]), 'P460_CACHED_ERROR_DETAIL')
        self.assertEqual(sum(args[0] == 'ls-tree' for args in calls), 1,
                         'P460_FAILURE_CACHE_STOPS_REPEAT')
        self.assertEqual(fetches, 0)

    def test_still_missing_after_fetch_is_cached(self):
        errors, _, fetches = self.probe('still-missing')
        self.assert_unavailable(errors[0], 'P460_POST_FETCH_MISSING_IS_UNAVAILABLE',
                                'still missing after fetch')
        self.assertEqual(fetches, 1)

    def test_source_listing_failure_uses_the_same_named_boundary(self):
        errors, _, _ = self.probe('tree', entrypoint='sources')
        self.assert_unavailable(errors[0], 'P460_SOURCE_LISTING_FAILURE_NOT_ABSENCE', 'ls-tree')

    def test_archive_listing_failure_uses_the_same_named_boundary(self):
        errors, _, _ = self.probe('tree', entrypoint='archive')
        self.assert_unavailable(errors[0], 'P460_ARCHIVE_LISTING_FAILURE_NOT_ABSENCE', 'ls-tree')

    def test_success_bytes_are_identical_and_lazy_fetch_is_disabled(self):
        original = b'\0unchanged\r\n\xff\n'
        result = subprocess.CompletedProcess([], 0, original, b'')
        with mock.patch.object(registry.subprocess, 'run', return_value=result) as call:
            self.assertEqual(registry._git_bytes(ROOT, REV, 'sample'), original,
                             'P460_SUCCESS_BYTES_UNCHANGED')
        self.assertEqual(call.call_args.kwargs.get('env', {}).get('GIT_NO_LAZY_FETCH'), '1',
                         'P460_READS_NEVER_LAZY_FETCH')


class HistoricalArchive(unittest.TestCase):
    def setUp(self):
        getattr(registry, '_UNAVAILABLE', {}).clear()
        getattr(registry, '_DERIVED', {}).clear()
        if hasattr(registry, '_FETCH_DEADLINE'):
            registry._FETCH_DEADLINE = None

    def git(self, root, *args, **kwargs):
        return subprocess.check_output(['git', '-C', str(root), *args], **kwargs)

    @contextlib.contextmanager
    def historical_repo(self):
        with tempfile.TemporaryDirectory(prefix='j3-archive-') as temporary:
            folder = Path(temporary)
            remote = folder / 'remote'
            remote.mkdir()
            self.git(remote, 'init', '-q')
            paths = {
                '.gitattributes': b'tests/ignored.txt export-ignore\ntests/run_all.py export-subst\n',
                'tests/run_all.py': b"identity = '$Format:%H$'\n",
                'tests/run_all.expected.json': b'{}\n',
                'tests/ignored.txt': b'not exported\n',
                'tests/nested/.gitattributes': b'payload.txt export-subst\n',
                'tests/nested/payload.txt': b'$Format:%H$\n',
                'docs/unrelated.bin': b'unrelated historical blob\0' * 100,
            }
            for name, raw in paths.items():
                target = remote / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            self.git(remote, 'add', '.')
            self.git(remote, '-c', 'user.name=J3', '-c', 'user.email=j3@example.invalid',
                     'commit', '-qm', 'J3 archive fixture')
            sha = self.git(remote, 'rev-parse', 'HEAD', text=True).strip()
            unrelated = self.git(remote, 'rev-parse', sha + ':docs/unrelated.bin', text=True).strip()
            self.git(remote, 'config', 'uploadpack.allowFilter', 'true')
            yield folder, remote, sha, unrelated

    def extracted(self, root, sha):
        observations = {}

        def inspect(base):
            for path in base.rglob('*'):
                if path.is_file():
                    observations[path.relative_to(base).as_posix()] = path.read_bytes()
            return {'suites': [], 'expected': {'suites': {}}}

        hint = {'suites': {'unit': {'files': ['tests/nested/payload.txt'], 'execution': {'cmd': None}}}}
        with mock.patch.object(registry, '_legacy_export', side_effect=inspect):
            self.assertEqual(registry.legacy_execution_from_git(root, sha, hint), {})
        return observations

    def assert_historical_attributes(self, observed, sha):
        self.assertNotIn('tests/ignored.txt', observed, 'J3_ARCHIVE_HISTORICAL_EXPORT_IGNORE')
        self.assertEqual(observed['tests/run_all.py'], f"identity = '{sha}'\n".encode(),
                         'J3_ARCHIVE_HISTORICAL_EXPORT_SUBST')
        self.assertEqual(observed['tests/nested/payload.txt'], (sha + '\n').encode(),
                         'J3_ARCHIVE_NESTED_ATTRIBUTES_FROM_SAME_SHA')

    def test_archive_uses_historical_root_and_nested_attributes(self):
        with self.historical_repo() as (_, remote, sha, _):
            (remote / '.gitattributes').write_text('tests/run_all.py export-ignore\n')
            (remote / 'tests/nested/.gitattributes').write_text('payload.txt export-ignore\n')
            self.assert_historical_attributes(self.extracted(remote, sha), sha)

    def test_partial_clone_fetches_selected_blobs_and_attributes_only(self):
        with self.historical_repo() as (folder, remote, sha, unrelated):
            client = folder / 'client'
            self.git(folder, 'clone', '-q', '--depth=1', '--filter=blob:none', '--no-checkout',
                     remote.as_uri(), str(client))
            env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
            def absent():
                return subprocess.run(['git', '-C', str(client), 'cat-file', '-e', unrelated],
                                      env=env, capture_output=True).returncode != 0
            self.assertTrue(absent(), 'J3_ARCHIVE_COLD_PARTIAL_CLONE_CONTROL')
            observed = self.extracted(client, sha)
            self.assert_historical_attributes(observed, sha)
            self.assertTrue(absent(), 'R386_HISTORICAL_ARCHIVE_FETCHED_UNRELATED_BLOB')


if __name__ == '__main__':
    unittest.main(verbosity=2)
