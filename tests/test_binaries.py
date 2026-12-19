"""Public, non-destructive binary freshness oracles; fixture bytes are never executed."""
import hashlib
import contextlib
import importlib
import io
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import binaries
import _bridge
import run_all


class BinaryFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='binary-freshness-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / 'out'
        self.out.mkdir()
        (self.root / 'current_geometry.c').write_bytes(b'public source\r\n')
        self.b = binaries.Binary('bridge', 'bridge', 'current_geometry.c', [], [], [],
                                 ['GEOMETRY_TEST_BRIDGE'], smoke='bridge')
        for name, value in [('ROOT', self.root), ('OUT_DIR', self.out),
                            ('REGISTRY', [self.b]), ('BY_NAME', {'bridge': self.b})]:
            p = patch.object(binaries, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.compile = patch.object(binaries, '_compile', side_effect=self.fake_compile).start()
        self.addCleanup(patch.stopall)
        self.smoke_patch = patch.object(binaries, 'smoke_with_sac_retry', return_value=None)
        self.smoke = self.smoke_patch.start()

    def fake_compile(self, binary, source):
        binary.path.write_bytes(b'public fixture\r\nnever execute')
        # 成功的模擬連結每次都給產物新的時間戳，兩次快寫也可在粗粒度檔案系統上區分。
        stamp = 1_700_000_000 + 2 * self.compile.call_count
        os.utime(binary.path, (stamp, stamp))
        return 0, '', False

    def build(self):
        result = binaries.build_one(self.b, log=lambda *_: None)
        self.assertTrue(result.ok, result.detail)
        return result

    def tamper(self, path=None):
        path = path or self.b.path
        before = path.stat()
        data = path.read_bytes()
        path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(path.stat().st_size, before.st_size)
        self.assertEqual(path.stat().st_mtime_ns, before.st_mtime_ns)

    @contextlib.contextmanager
    def working_directory(self, path):
        previous = Path.cwd()
        os.chdir(path)
        try:
            yield
        finally:
            os.chdir(previous)

    def copied_binary(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        copied = directory / self.b.exe
        shutil.copy2(self.b.path, copied)
        shutil.copy2(self.b.sidecar, copied.with_name(copied.name + binaries.SIDECAR_SUFFIX))
        copied.chmod(0o755)
        return copied

    def test_same_size_mtime_byte_change_is_stale_and_not_exported(self):
        self.build()
        self.tamper()
        info = binaries.inspect_one(self.b)
        self.assertEqual(info.state, 'stale')
        self.assertIn('SHA-256', info.reason)
        self.assertEqual(binaries.env_vars({'bridge': info}), {})
        self.assertEqual(self.smoke.call_count, 1)  # only mock smoke before tamper

    def test_fresh_reuses_without_compile_smoke_or_metadata_write(self):
        def snapshot(path):
            stat = path.stat()
            # Reading a fresh binary or its sidecar may update access time.
            metadata = {name: getattr(stat, name) for name in dir(stat)
                        if name.startswith('st_') and name not in ('st_atime', 'st_atime_ns')}
            return metadata, path.read_bytes()

        self.assertEqual(self.build().status, 'built')
        before = (snapshot(self.b.path), snapshot(self.b.sidecar))
        self.assertEqual(self.build().status, 'reused')
        self.assertEqual(before, (snapshot(self.b.path), snapshot(self.b.sidecar)))
        self.assertEqual(self.compile.call_count, 1)
        self.assertEqual(self.smoke.call_count, 1)

    def test_sidecar_records_raw_binary_hash(self):
        self.build()
        side = json.loads(self.b.sidecar.read_text())
        raw = hashlib.sha256(self.b.path.read_bytes()).hexdigest()
        self.assertEqual(side['exe_sha256'], raw)
        self.assertNotEqual(raw, binaries._normalized_sha(self.b.path))
        self.assertEqual(side['fingerprint'], binaries.compute_fingerprint(self.b)[0])

    def test_missing_binary_is_missing(self):
        self.assertEqual(binaries.inspect_one(self.b).state, 'missing')

    def test_missing_legacy_and_malformed_sidecars_are_stale(self):
        self.build()
        valid = json.loads(self.b.sidecar.read_text())
        for data in [None, '{bad', '[]', 'null', '42', '{"files": []}',
                     json.dumps({k: v for k, v in valid.items() if k != 'exe_sha256'}),
                     json.dumps({**valid, 'exe_sha256': '0' * 64}),
                     json.dumps({**valid, 'fingerprint': 'old', 'files': 42})]:
            with self.subTest(data=data):
                self.b.sidecar.unlink(missing_ok=True)
                if data is not None:
                    self.b.sidecar.write_text(data)
                self.assertEqual(binaries.inspect_one(self.b).state, 'stale')

    def test_source_and_command_change_stale_but_crlf_checkout_does_not(self):
        self.build()
        (self.root / 'current_geometry.c').write_bytes(b'public source\n')
        self.assertEqual(binaries.inspect_one(self.b).state, 'fresh')
        self.b.posix_flags.append('-changed')
        self.b.win_flags.append('/changed')
        self.assertEqual(binaries.inspect_one(self.b).state, 'stale')
        self.b.posix_flags.clear()
        self.b.win_flags.clear()
        (self.root / 'current_geometry.c').write_bytes(b'changed source\n')
        self.assertEqual(binaries.inspect_one(self.b).state, 'stale')

    def test_host_and_template_source_bytes_invalidate_native_freshness(self):
        write_bytes = Path.write_bytes
        def same_tick_binary_write(path, data):
            result = write_bytes(path, data)
            if path == self.b.path:
                os.utime(path, (1_700_001_000, 1_700_001_000))
            return result

        for directory in ('geometry-app/native', 'geometry-templates/woodworking/native'):
            for suffix in ('.c', '.h', '.inc'):
                with self.subTest(directory=directory, suffix=suffix):
                    # Model the reported coarse-clock .h case without changing
                    # the real build guard or relying on this host's clock tick.
                    same_tick = (directory, suffix) == ('geometry-templates/woodworking/native', '.h')
                    clock = (patch.object(Path, 'write_bytes', same_tick_binary_write)
                             if same_tick else contextlib.nullcontext())
                    with clock:
                        source = self.root / directory / ('policy' + suffix)
                        source.parent.mkdir(parents=True, exist_ok=True)
                        source.write_bytes(b'original policy\n')
                        self.build()
                        self.assertEqual('fresh', binaries.inspect_one(self.b).state)
                        self.assertIn(source.relative_to(self.root).as_posix(), binaries.compute_fingerprint(self.b)[1])
                        source.write_bytes(b'changed policy!\n')
                        self.assertEqual('stale', binaries.inspect_one(self.b).state)
                        result = binaries.build_one(self.b, log=lambda *_: None)
                        self.assertTrue(result.ok, 'J5_B457_COARSE_CLOCK_REBUILD: ' + result.detail)
                        source.unlink()
                        self.assertEqual('stale', binaries.inspect_one(self.b).state)

    def test_blocked_pending_retries_without_recompile_and_then_publishes(self):
        self.smoke.return_value = 'winerror=4551'
        self.assertEqual(binaries.build_one(self.b).status, 'blocked')
        self.assertFalse(self.b.sidecar.exists())
        self.assertEqual(binaries.inspect_one(self.b).state, 'stale')
        pend = json.loads(binaries._pending_path(self.b).read_text())
        self.assertEqual(pend['exe_sha256'], hashlib.sha256(self.b.path.read_bytes()).hexdigest())
        self.smoke.return_value = None
        self.assertEqual(self.build().status, 'built')
        self.assertEqual(self.compile.call_count, 1)
        self.assertFalse(binaries._pending_path(self.b).exists())

    def test_tampered_pending_is_never_smoked_before_recompile(self):
        self.smoke.return_value = 'winerror=4551'
        binaries.build_one(self.b)
        self.tamper()
        self.assertFalse(binaries._pending_matches(self.b, binaries.compute_fingerprint(self.b)[0]))
        self.smoke.return_value = None
        self.compile.side_effect = lambda b, src: (1, 'controlled failure', False)
        self.assertEqual(binaries.build_one(self.b).status, 'compile-failed')
        self.assertEqual(self.smoke.call_count, 1)
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(binaries._pending_path(self.b).exists())

    def test_bad_and_legacy_pending_cannot_authorize_reuse(self):
        self.smoke.return_value = 'winerror=4551'
        binaries.build_one(self.b)
        valid = json.loads(binaries._pending_path(self.b).read_text())
        for data in ['[]', 'null', '{bad', json.dumps({k: v for k, v in valid.items() if k != 'exe_sha256'})]:
            with self.subTest(data=data):
                binaries._pending_path(self.b).write_text(data)
                self.assertFalse(binaries._pending_matches(self.b, valid['fingerprint']))

    def test_source_change_during_compile_refuses_smoke_and_sidecar(self):
        def compile_changed(b, src):
            self.fake_compile(b, src)
            src.write_bytes(b'changed during build')
            return 0, '', False
        self.compile.side_effect = compile_changed
        self.assertEqual(binaries.build_one(self.b).status, 'compile-failed')
        self.smoke.assert_not_called()
        self.assertFalse(self.b.sidecar.exists())

    def test_source_or_binary_change_during_smoke_cannot_be_blessed(self):
        for kind in ['source', 'binary']:
            with self.subTest(kind=kind):
                def smoke_changed(*_):
                    if kind == 'binary':
                        self.tamper()
                    else:
                        src = self.root / 'current_geometry.c'
                        src.write_bytes(src.read_bytes() + b'changed')
                self.smoke.side_effect = smoke_changed
                self.assertEqual(binaries.build_one(self.b, force=True).status, 'compile-failed')
                self.assertFalse(self.b.sidecar.exists())

    def test_compile_and_launch_failure_leave_no_fresh_credentials(self):
        self.build()
        self.compile.side_effect = None
        self.compile.return_value = (0, '', False)
        unchanged = binaries.build_one(self.b, force=True)
        self.assertEqual(unchanged.status, 'compile-failed', 'J5_B457_UNCHANGED_BINARY_REFUSED')
        self.assertIn('exe 的 mtime 沒有更新', unchanged.detail)
        self.assertEqual(self.smoke.call_count, 1)
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(binaries._pending_path(self.b).exists())

        self.compile.return_value = (1, 'controlled failure', False)
        self.assertEqual(binaries.build_one(self.b, force=True).status, 'compile-failed')
        self.assertFalse(self.b.sidecar.exists())
        self.compile.side_effect = self.fake_compile
        self.smoke.return_value = 'other launch error'
        self.assertEqual(binaries.build_one(self.b).status, 'compile-failed')
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(binaries._pending_path(self.b).exists())

    def test_atomic_sidecar_write_failure_leaves_no_partial_or_fresh_record(self):
        original = os.replace
        def replace(src, dst):
            if Path(dst) == self.b.sidecar:
                raise OSError('controlled write failure')
            return original(src, dst)
        with patch.object(binaries.os, 'replace', side_effect=replace):
            self.assertEqual(binaries.build_one(self.b).status, 'compile-failed')
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(list(self.out.glob('*.tmp')))
        self.assertEqual(binaries.inspect_one(self.b).state, 'stale')

    def test_explicit_bridge_path_is_rechecked_after_same_metadata_tamper(self):
        self.build()
        with patch.dict(os.environ, {'GEOMETRY_TEST_BRIDGE': str(self.b.path)}, clear=True):
            self.assertEqual(_bridge.find_bridge(), str(self.b.path))
            self.tamper()
            with self.assertRaises(unittest.SkipTest):
                _bridge.find_bridge()
            with patch.object(_bridge.subprocess, 'Popen') as spawn:
                with self.assertRaises(unittest.SkipTest):
                    _bridge.BridgeSession(self.b.path)
                spawn.assert_not_called()
            with patch.object(_bridge.subprocess, 'run') as run:
                with self.assertRaises(unittest.SkipTest):
                    _bridge.run_once('reset\n', bridge=self.b.path)
                run.assert_not_called()

    def test_copied_override_uses_its_own_sidecar_and_bytes(self):
        self.build()
        copied = self.root / self.b.exe
        sidecar = copied.with_name(copied.name + binaries.SIDECAR_SUFFIX)
        shutil.copy2(self.b.path, copied)
        shutil.copy2(self.b.sidecar, sidecar)
        self.assertEqual(binaries.require_fresh('bridge', copied), str(copied))
        self.tamper(copied)
        with self.assertRaises(RuntimeError):
            binaries.require_fresh('bridge', copied)
        sidecar.unlink()
        with self.assertRaises(RuntimeError):
            binaries.require_fresh('bridge', copied)
        self.assertEqual(binaries.inspect_one(self.b).state, 'fresh')

    def test_binary_hash_read_failure_is_stale(self):
        self.build()
        with patch.object(binaries, '_binary_identity', side_effect=PermissionError('controlled unreadable')):
            self.assertEqual(binaries.inspect_one(self.b).state, 'stale')

    def test_pending_atomic_write_failure_never_smokes(self):
        with patch.object(binaries.os, 'replace', side_effect=OSError('controlled pending failure')):
            self.assertEqual(binaries.build_one(self.b).status, 'compile-failed')
        self.smoke.assert_not_called()
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(binaries._pending_path(self.b).exists())
        self.assertFalse(list(self.out.glob('*.tmp')))

    def test_cc_override_is_part_of_source_fingerprint(self):
        with patch.object(binaries, 'IS_WIN', False):
            before = binaries.compute_fingerprint(self.b)[0]
            with patch.dict(os.environ, {'CC': 'another-compiler'}):
                self.assertNotEqual(before, binaries.compute_fingerprint(self.b)[0])

    def test_bare_bridge_override_cannot_spawn_a_path_shadow(self):
        self.build()
        verified = self.copied_binary(self.root)
        shadow = self.copied_binary(self.root / 'shadow')
        self.tamper(shadow)
        with self.working_directory(self.root), patch.dict(os.environ,
                {'GEOMETRY_TEST_BRIDGE': self.b.exe, 'PATH': str(shadow.parent)}, clear=True):
            # All spawns are mocked; even the deliberately different shadow is never executed.
            self.assertEqual(binaries.require_fresh('bridge', self.b.exe), str(verified.resolve()))
            with patch.object(_bridge.subprocess, 'Popen') as spawn:
                with _bridge.BridgeSession():
                    pass
                self.assertEqual(spawn.call_args.args[0], [str(verified.resolve())])
            with patch.object(_bridge.subprocess, 'run') as run:
                _bridge.run_once('reset\n')
                self.assertEqual(run.call_args.args[0], [str(verified.resolve())])
            if os.name == 'posix':
                alias = self.root / ('alias-' + self.b.exe)
                alias.symlink_to(self.b.path)
                with patch.dict(os.environ, {'GEOMETRY_TEST_BRIDGE': str(alias)}), \
                        patch.object(_bridge.subprocess, 'Popen') as spawn:
                    with _bridge.BridgeSession(cwd=shadow.parent):
                        pass
                    self.assertEqual(spawn.call_args.args[0], [str(self.b.path.resolve())])

    def test_relative_bridge_override_cannot_move_with_child_cwd(self):
        self.build()
        verified = self.copied_binary(self.root)
        shadow = self.copied_binary(self.root / 'child')
        self.tamper(shadow)
        value = './' + self.b.exe
        with self.working_directory(self.root), patch.dict(os.environ,
                {'GEOMETRY_TEST_BRIDGE': value}, clear=True), patch.object(_bridge.subprocess, 'Popen') as spawn:
            for explicit in [None, value]:
                with self.subTest(explicit=explicit), _bridge.BridgeSession(explicit, cwd=shadow.parent):
                    pass
                self.assertEqual(spawn.call_args.args[0], [str(verified.resolve())])

    def test_path_only_override_is_fixed_before_child_environment_changes(self):
        self.build()
        verified = self.copied_binary(self.root / 'path-only')
        shadow = self.copied_binary(self.root / 'shadow')
        self.tamper(shadow)
        with self.working_directory(self.root), patch.dict(os.environ,
                {'GEOMETRY_TEST_BRIDGE': self.b.exe, 'PATH': str(verified.parent)}, clear=True), \
                patch.object(_bridge.subprocess, 'Popen') as spawn:
            self.assertEqual(binaries.require_fresh('bridge', self.b.exe), str(verified.resolve()))
            with _bridge.BridgeSession(env={'PATH': str(shadow.parent)}, cwd=shadow.parent):
                pass
            self.assertEqual(spawn.call_args.args[0], [str(verified.resolve())])

    def test_core_and_gdi_consumers_spawn_the_verified_absolute_path(self):
        self.build()
        verified = self.copied_binary(self.root)
        binaries.BY_NAME.update({'core': self.b, 'gdi': self.b})
        consumers = [('test_cli_args', 'CORE', 'CliArgs', 'test_unknown_option'),
                     ('test_gdi_contract', 'HARNESS', 'GdiContract', 'test_confirmed_failures_release_real_resources')]
        for module_name, variable, class_name, method in consumers:
            module = importlib.import_module(module_name)
            case = getattr(module, class_name)(method)
            with self.subTest(module=module_name), self.working_directory(self.root), \
                    patch.object(module, 'binaries', binaries), patch.object(module, variable, './' + self.b.exe), \
                    patch.object(module.subprocess, 'run', side_effect=RuntimeError('captured mock spawn')) as spawn:
                with self.assertRaisesRegex(RuntimeError, 'captured mock spawn'):
                    if variable == 'CORE':
                        case.run_core([], True)
                    else:
                        getattr(case, method)()
                self.assertEqual(spawn.call_args.args[0][0], str(verified.resolve()))

    def test_engineering_json_prebuilt_uses_the_verified_absolute_path(self):
        self.build()
        verified = self.copied_binary(self.root)
        binaries.BY_NAME['engjson'] = self.b
        helper = importlib.import_module('test_engineering_json').EngineeringJson
        with self.working_directory(self.root), patch.dict(os.environ,
                {'GEOMETRY_TEST_ENGINEERING_JSON': './' + self.b.exe}, clear=True), \
                patch.dict(sys.modules, {'tests': None}):
            try:
                helper.setUpClass()
                self.assertEqual(helper.exe, verified.resolve())
            finally:
                helper.doClassCleanups()

    def test_unittest_preflight_passes_canonical_override_to_test_module(self):
        self.build()
        verified = self.copied_binary(self.root)
        fixture = self.root / 'test_canonical_override_receipt.py'
        fixture.write_text('import os, unittest\nclass Fixture(unittest.TestCase):\n'
                           '    def test_override(self):\n'
                           '        self.assertEqual(os.environ["GEOMETRY_TEST_BRIDGE"], %r)\n' % str(verified.resolve()))
        runner = importlib.import_module('_unittest_runner')
        with self.working_directory(self.root), patch.dict(os.environ,
                {'GEOMETRY_TEST_BRIDGE': './' + self.b.exe}, clear=True), \
                patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(runner.main([str(fixture)]), 0)

    def test_actual_sac_retry_rejects_identity_changed_during_wait(self):
        self.smoke_patch.stop()
        denied = PermissionError('controlled denied')
        denied.winerror = 4551
        with patch.object(binaries.subprocess, 'run', side_effect=denied) as spawn, \
                patch.object(binaries.time, 'sleep', side_effect=lambda _: self.tamper()) as wait, \
                patch.object(binaries, '_smoke_once', wraps=binaries._smoke_once) as attempts:
            result = binaries.build_one(self.b, log=lambda *_: None)
        self.assertEqual(result.status, 'compile-failed')
        self.assertIn('identity changed before smoke', result.detail)
        self.assertEqual(wait.call_count, 1)
        self.assertEqual(attempts.call_count, 2)
        self.assertEqual(spawn.call_count, 1)  # second retry rejects before a subprocess call
        self.assertFalse(self.b.sidecar.exists())
        self.assertFalse(binaries._pending_path(self.b).exists())

    def test_binary_replacement_during_hash_cannot_return_an_identity(self):
        self.build()
        replacement = self.root / 'replacement'
        data = self.b.path.read_bytes()
        replacement.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        before = self.b.path.stat()
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        original_open = Path.open
        target = self.b.path

        class ReplacingReader:
            def __init__(self, fh):
                self.fh, self.replaced = fh, False
            def __enter__(self):
                return self
            def __exit__(self, *_):
                self.fh.close()
            def fileno(self):
                return self.fh.fileno()
            def read(self, size):
                chunk = self.fh.read(size)
                if not self.replaced:
                    self.replaced = True
                    os.replace(replacement, target)
                return chunk

        def open_replacing(path, *args, **kwargs):
            fh = original_open(path, *args, **kwargs)
            return ReplacingReader(fh) if path == target and args == ('rb',) else fh

        with patch.object(Path, 'open', autospec=True, side_effect=open_replacing):
            with self.assertRaises(OSError):
                binaries._binary_identity(target)
        if os.name == 'posix':
            self.assertFalse(replacement.exists())
            self.assertEqual(target.read_bytes(), bytes([data[0] ^ 1]) + data[1:])
            self.assertEqual(binaries.inspect_one(self.b).state, 'stale')

    def test_stable_file_with_separate_write_time_keeps_its_hash(self):
        path = self.root / 'neutral.bin'
        payload = b'stable-bytes-v1'
        path.write_bytes(payload)
        created = path.stat()
        os.utime(path, ns=(created.st_atime_ns, created.st_mtime_ns + 2_000_000_000))
        ident = binaries._binary_identity(path)
        self.assertEqual(ident['exe_sha256'], hashlib.sha256(payload).hexdigest())
        self.assertEqual(ident['exe_size'], len(payload))
        self.assertEqual(ident['exe_mtime_ns'], path.stat().st_mtime_ns)

    def test_identity_stamp_falls_back_when_birth_time_is_absent(self):
        class Sample:
            def __init__(self, ctime, birth=None):
                self.st_dev, self.st_ino, self.st_size, self.st_mtime_ns = 11, 22, 33, 44
                self.st_ctime_ns = ctime
                if birth is not None:
                    self.st_birthtime_ns = birth

        missing = Sample(5)
        self.assertFalse(hasattr(missing, 'st_birthtime_ns'))
        self.assertEqual(binaries._identity_signature(missing)[-1], 5)
        born = Sample(5, birth=9)
        other_ctime = Sample(8, birth=9)
        if os.name == 'nt':
            self.assertEqual(binaries._identity_signature(born)[-1], 9)
            self.assertEqual(binaries._identity_signature(born), binaries._identity_signature(other_ctime))
        else:
            self.assertEqual(binaries._identity_signature(born)[-1], 5)
            self.assertNotEqual(binaries._identity_signature(born), binaries._identity_signature(other_ctime))
        self.assertNotEqual(binaries._observed_signature(born), binaries._observed_signature(other_ctime))

    def test_metadata_or_size_change_during_hash_is_rejected(self):
        path = self.root / 'neutral.bin'
        payload = b'0123456789abcdef'
        path.write_bytes(payload)
        original = Path.open

        class ChangingReader:
            def __init__(self, fh, mutate):
                self.fh, self.mutate, self.done = fh, mutate, False
            def __enter__(self):
                return self
            def __exit__(self, *_):
                self.fh.close()
            def fileno(self):
                return self.fh.fileno()
            def read(self, size):
                chunk = self.fh.read(size)
                if chunk and not self.done:
                    self.done = True
                    self.mutate()
                return chunk

        def check(mutate):
            path.write_bytes(payload)
            def open_changing(self, *args, **kwargs):
                fh = original(self, *args, **kwargs)
                if self == path and args == ('rb',):
                    return ChangingReader(fh, mutate)
                return fh
            with patch.object(Path, 'open', open_changing):
                with self.assertRaises(OSError) as caught:
                    binaries._binary_identity(path)
            self.assertIn('during hashing', str(caught.exception))

        stamped = path.stat()

        def move_mtime():
            os.utime(path, ns=(stamped.st_atime_ns, stamped.st_mtime_ns + 5_000_000_000))

        def append():
            with original(path, 'ab') as extra:
                extra.write(b'MORE')

        check(move_mtime)
        check(append)

    def test_replacement_during_hash_is_rejected(self):
        path = self.root / 'neutral.bin'
        payload = b'original-content'
        path.write_bytes(payload)
        other = self.root / 'other.bin'
        other.write_bytes(b'replacement-content')
        real_stat = Path.stat
        calls = {'n': 0}

        def stat_then_replace(self, *args, **kwargs):
            if self == path:
                calls['n'] += 1
                if calls['n'] == 2 and other.exists():
                    os.replace(other, path)
            return real_stat(self, *args, **kwargs)

        with patch.object(Path, 'stat', stat_then_replace):
            with self.assertRaises(OSError) as caught:
                binaries._binary_identity(path)
        self.assertIn('replaced during hashing', str(caught.exception))
        self.assertFalse(other.exists())
        self.assertEqual(path.read_bytes(), b'replacement-content')

        path.write_bytes(payload)
        other.write_bytes(b'replacement-content')
        original = Path.open

        class ReplacingReader:
            def __init__(self, fh):
                self.fh, self.done = fh, False
            def __enter__(self):
                return self
            def __exit__(self, *_):
                self.fh.close()
            def fileno(self):
                return self.fh.fileno()
            def read(self, size):
                chunk = self.fh.read(size)
                if chunk and not self.done:
                    self.done = True
                    os.replace(other, path)
                return chunk

        def open_replacing(self, *args, **kwargs):
            fh = original(self, *args, **kwargs)
            if self == path and args == ('rb',):
                return ReplacingReader(fh)
            return fh

        with patch.object(Path, 'open', open_replacing):
            with self.assertRaises(OSError) as caught:
                binaries._binary_identity(path)
        if other.exists():
            self.assertEqual(path.read_bytes(), payload)
        else:
            self.assertEqual(path.read_bytes(), b'replacement-content')
            self.assertTrue('replaced' in str(caught.exception) or 'during hashing' in str(caught.exception))

    def test_same_size_rewrite_restoring_mtime_is_not_published(self):
        path = self.root / 'neutral.bin'
        payload = b'0123456789abcdef'
        path.write_bytes(payload)
        created = path.stat()
        os.utime(path, ns=(created.st_atime_ns, created.st_mtime_ns + 2_000_000_000))
        before = path.stat()
        before_sig = binaries._identity_signature(before)
        original = Path.open

        class Rewriter:
            def __init__(self, fh):
                self.fh, self.done = fh, False
            def __enter__(self):
                return self
            def __exit__(self, *_):
                self.fh.close()
            def fileno(self):
                return self.fh.fileno()
            def read(self, size):
                chunk = self.fh.read(size)
                if chunk and not self.done:
                    self.done = True
                    if os.name != 'nt':
                        # stat change time has finite granularity. Cross a tick on
                        # the same filesystem before rewriting the hashed file.
                        sentinel = path.with_name('ctime-sentinel')
                        sentinel.touch()
                        deadline = time.monotonic() + 1.0
                        while True:
                            os.utime(sentinel, None)
                            if sentinel.stat().st_ctime_ns > before.st_ctime_ns:
                                break
                            if time.monotonic() >= deadline:
                                raise RuntimeError('environment: ctime did not advance within 1s')
                            time.sleep(0.001)
                    held = path.stat()
                    with original(path, 'r+b') as writer:
                        first = writer.read(1)
                        writer.seek(0)
                        writer.write(bytes([first[0] ^ 0xff]))
                        writer.flush()
                        os.fsync(writer.fileno())
                    os.utime(path, ns=(held.st_atime_ns, held.st_mtime_ns))
                return chunk

        def open_rewriting(self, *args, **kwargs):
            fh = original(self, *args, **kwargs)
            if self == path and args == ('rb',):
                return Rewriter(fh)
            return fh

        with patch.object(Path, 'open', open_rewriting):
            with self.assertRaises(OSError) as caught:
                binaries._binary_identity(path)
        self.assertIn('during hashing', str(caught.exception))
        after = path.stat()
        self.assertEqual(after.st_dev, before.st_dev)
        self.assertEqual(after.st_ino, before.st_ino)
        self.assertEqual(after.st_size, before.st_size)
        self.assertEqual(after.st_mtime_ns, before.st_mtime_ns)
        # Windows birth time stays fixed; POSIX change time moves on this write.
        if os.name == 'nt' and isinstance(getattr(before, 'st_birthtime_ns', None), int):
            self.assertEqual(binaries._identity_signature(after), before_sig)
        self.assertNotEqual(path.read_bytes(), payload)

    def test_full_runner_refuses_tampered_binary_without_invoking_suite(self):
        self.build()
        self.tamper()
        args = type('Args', (), {'simulate_missing': [], 'build': False, 'update_expected': False,
                                'allow_skip': False})()
        suite = run_all.Suite('py:fixture', 'unittest', [], ['bridge'], 10)
        with patch.object(run_all, 'run_suite') as run, patch.object(run_all, 'compare_expected', return_value=[]), \
                patch('sys.stdout', new_callable=io.StringIO):
            self.assertEqual(run_all.run(args, [suite], [], []), 2)
        run.assert_not_called()


def rglob_shared_reference():
    """The pre-GEO-261-cost scan, kept verbatim as the oracle for _scan_shared."""
    files = [binaries.ROOT / 'current_geometry.c']
    for pattern in ('*.h', '*.inc'):
        files += sorted(binaries.ROOT.glob(pattern))
    for top in ('geometry-core', 'geometry-web', 'geometry-app', 'geometry-templates'):
        base = binaries.ROOT / top
        for pattern in ('*.c', '*.h', '*.inc'):
            for f in base.rglob(pattern):
                rel_parts = f.relative_to(base).parts[:-1]
                if any(part in binaries.EXTRA_SCAN_SKIP_DIRS for part in rel_parts):
                    continue
                files.append(f)
    return files


class SharedScanTests(unittest.TestCase):
    """_scan_shared runs before every bridge call; its file set is the fingerprint input."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='binary-shared-scan-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        p = patch.object(binaries, 'ROOT', self.root)
        p.start()
        self.addCleanup(p.stop)
        for name in ('current_geometry.c', 'root.h', 'root.inc', 'root.c', 'notes.txt',
                     'geometry-core/a.c', 'geometry-core/sub/b.h', 'geometry-core/sub/deep/c.inc',
                     'geometry-core/vendor/skipped.c', 'geometry-core/sub/node_modules/skipped.h',
                     'geometry-web/__pycache__/skipped.inc', 'geometry-web/.git/skipped.c',
                     'geometry-web/web_bridge.c', 'geometry-web/readme.md', 'geometry-web/vendorish/kept.c',
                     'geometry-app/native/UPPER.C', 'geometry-app/native/mixed.Inc',
                     'geometry-templates/woodworking/native/dir.c/inner.h',
                     'geometry-templates/woodworking/native/.hidden.inc',
                     'geometry-templates/woodworking/native/members.c.txt'):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'x\n')
        if os.name != 'nt':
            os.symlink(self.root / 'geometry-core/a.c', self.root / 'geometry-core/link.c')
            os.symlink(self.root / 'geometry-core/sub', self.root / 'geometry-core/linkdir')
            os.symlink(self.root / 'geometry-core/sub', self.root / 'geometry-core/linkdir.inc')

    def test_shared_scan_matches_the_per_pattern_rglob_inventory(self):
        expected = sorted(map(str, rglob_shared_reference()))
        actual = sorted(map(str, binaries._scan_shared()))
        self.assertEqual(expected, actual)
        self.assertIn(str(self.root / 'geometry-templates/woodworking/native/dir.c'), actual)
        self.assertNotIn(str(self.root / 'geometry-core/vendor/skipped.c'), actual)
        self.assertIn(str(self.root / 'geometry-web/vendorish/kept.c'), actual)

    def test_repository_scan_and_fingerprint_match_the_rglob_inventory(self):
        real = Path(__file__).resolve().parents[1]
        with patch.object(binaries, 'ROOT', real):
            self.assertEqual(sorted(map(str, rglob_shared_reference())), sorted(map(str, binaries._scan_shared())))

    def test_shared_scan_walks_each_tree_once_without_rglob(self):
        walks = []
        walk = os.walk

        def counted(top, *args, **kwargs):
            walks.append(Path(top))
            return walk(top, *args, **kwargs)

        def refuse(*args, **kwargs):
            raise AssertionError('shared scan must not repeat one rglob per pattern')
        with patch.object(binaries.os, 'walk', side_effect=counted), patch.object(Path, 'rglob', refuse):
            binaries._scan_shared()
        self.assertEqual([self.root / top for top in ('geometry-core', 'geometry-web', 'geometry-app', 'geometry-templates')],
                         walks)


if __name__ == '__main__':
    unittest.main()

