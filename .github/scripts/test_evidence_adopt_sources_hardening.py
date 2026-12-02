#!/usr/bin/env python3
"""Defensive controls on inert synthetic Git trees; no remote mutation."""
from __future__ import annotations

import base64
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

# Independently listed contract roots: a missing production pin must fail a
# named row even when the implementation's own list is accidentally shortened.
CONTROL_ROOTS = (
    'package.json',
    '.github/scripts/mutation_evidence.py',
    '.github/scripts/architecture_evidence.py',
    '.github/scripts/evidence_records.py',
    '.github/scripts/evidence_architecture.py',
    '.github/scripts/canvas_section_measure.py',
    '.github/scripts/canvas_evidence.py',
    'tests/run_all.py', 'tests/_unittest_runner.py', 'tests/native_registry.py',
    'tests/native_shards.py', 'tests/native_shard_workspace.py',
    'tests/native_shard_receipts.py', 'tests/binaries.py', 'tests/mutate.py',
    'tests/mutation_bridge.py', 'tests/run_tests.py',
    'tests/architecture_contract.py', 'tests/test_architecture_contract.py',
    'tests/test_product_architecture.py',
    'geometry-web/canvas_registry.js', 'geometry-web/cdp_floor.js',
    'geometry-web/canvas_shards.js', 'geometry-web/cdp_test.js',
    'geometry-web/start_local.py', 'geometry-web/runtime_version.py',
)


def load(name):
    spec = importlib.util.spec_from_file_location('l2_sources_' + name, HERE / (name + '.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


class GitSourceAPI:
    """Read-only REST-shaped interface backed by real local Git objects."""

    def __init__(self, root):
        self.root = Path(root)
        self.calls = []
        self.corrupt_blob = None

    def git(self, *args, raw=None):
        return subprocess.run(['git', '-C', str(self.root), *args], input=raw,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              check=True, timeout=10).stdout

    def entry(self, ref, path):
        raw = self.git('ls-tree', '-z', ref, '--', path)
        if not raw:
            return None
        header, _ = raw.rstrip(b'\0').split(b'\t', 1)
        mode, kind, sha = header.decode().split()
        return {'mode': mode, 'type': kind, 'sha': sha, 'path': path.rsplit('/', 1)[-1]}

    def json(self, method, endpoint, data=None):
        if method != 'GET' or data is not None:
            raise AssertionError('L2B_READ_ONLY_SOURCE_API')
        self.calls.append(endpoint)
        if endpoint.startswith('/contents/'):
            path, ref = endpoint[len('/contents/'):].split('?ref=')
            row = self.entry(ref, path)
            if row is None:
                return {'type': 'missing'}
            return {'type': 'file' if row['type'] == 'blob' else 'dir', 'sha': row['sha']}
        if endpoint.startswith('/git/commits/'):
            ref = endpoint.rsplit('/', 1)[-1]
            return {'sha': ref, 'tree': {'sha': self.git('rev-parse', ref + '^{tree}').decode().strip()}}
        if endpoint.startswith('/git/trees/'):
            tree = endpoint.rsplit('/', 1)[-1]
            rows = []
            for row in self.git('ls-tree', '-z', tree).split(b'\0'):
                if not row:
                    continue
                header, name = row.split(b'\t', 1)
                mode, kind, sha = header.decode().split()
                rows.append({'mode': mode, 'type': kind, 'sha': sha, 'path': name.decode()})
            return {'sha': tree, 'truncated': False, 'tree': rows}
        if endpoint.startswith('/git/blobs/'):
            sha = endpoint.rsplit('/', 1)[-1]
            raw = self.git('cat-file', 'blob', sha)
            if sha == self.corrupt_blob:
                raw += b'\n# altered transport marker\n'
            return {'sha': sha, 'encoding': 'base64', 'content': base64.b64encode(raw).decode()}
        raise AssertionError(('L2B_UNEXPECTED_SOURCE_API', endpoint))

    def bytes(self, method, endpoint, data=None):
        return json.dumps(self.json(method, endpoint, data)).encode()


def seed_control_fixture(root):
    """Give older synthetic pipeline fixtures the newly required Git inputs."""
    root = Path(root)
    if root.resolve() == ROOT.resolve():
        raise AssertionError('L2B_FIXTURE_NOT_REAL_CHECKOUT')
    for relative in CONTROL_ROOTS:
        path = root / relative
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('# fixed controller fixture\n' if relative.endswith('.py') else
                        '{}\n' if relative.endswith('.json') else '// fixed controller fixture\n')
    scanner = root / 'tests/architecture_contract.py'
    scanner.write_bytes((ROOT / 'tests/architecture_contract.py').read_bytes())
    action = root / '.github/actions/install-cjk-fonts/action.yml'
    if not action.exists():
        action.parent.mkdir(parents=True, exist_ok=True)
        action.write_text('name: fixed fixture action\n')
    for filename in load('evidence_adopt').PRODUCERS.values():
        workflow = root / '.github/workflows' / filename
        if not workflow.exists():
            workflow.parent.mkdir(parents=True, exist_ok=True)
            workflow.write_text('name: fixed producer fixture\n')


def attach_synthetic_control_sources(api, aliases, add_cleanup, *, contents=False):
    """Extend a unit API's Git reads; preserve every original route/assertion.

    Only fake immutable MAIN/HEAD aliases are mapped. Real publication/run
    fixtures continue using their existing endpoints, tokens and outcome guards.
    """
    folder = tempfile.TemporaryDirectory(prefix='l2-api-control-fixture-')
    add_cleanup(folder.cleanup)
    root = Path(folder.name)
    seed_control_fixture(root)
    source = GitSourceAPI(root)
    source.git('init', '-q', '--initial-branch=main')
    source.git('add', '.')
    source.git('-c', 'user.name=Synthetic', '-c', 'user.email=synthetic@example.invalid',
               'commit', '-qm', 'inert trusted controller fixture')
    original = api.json
    base = source.git('rev-parse', 'HEAD').decode().strip()
    def dispatch(method, endpoint, data=None):
        if method == 'GET' and contents and endpoint.startswith('/contents/'):
            path, ref = endpoint[len('/contents/'):].split('?ref=')
            if ref in aliases:
                return source.json(method, '/contents/' + path + '?ref=' + base, data)
        if method == 'GET' and endpoint.startswith('/git/commits/') and endpoint.rsplit('/', 1)[-1] in aliases:
            result = source.json(method, '/git/commits/' + base, data)
            result['sha'] = endpoint.rsplit('/', 1)[-1]
            return result
        if method == 'GET' and endpoint.startswith(('/git/trees/', '/git/blobs/')):
            return source.json(method, endpoint, data)
        return original(method, endpoint) if data is None else original(method, endpoint, data)
    api.json = dispatch
    return source


class ProducerSourceHardening(unittest.TestCase):
    def setUp(self):
        self.core = load('evidence_adopt')
        self.actions = load('evidence_adopt_actions')
        self.temp = tempfile.TemporaryDirectory(prefix='l2-source-controls-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.api = GitSourceAPI(self.root)
        self.api.git('init', '-q', '--initial-branch=main')
        for path in CONTROL_ROOTS:
            self.write(path, '# fixed measurement controller\n' if path.endswith('.py') else
                       '{}\n' if path.endswith('.json') else '// fixed measurement controller\n')
        self.write('tests/architecture_contract.py', (ROOT / 'tests/architecture_contract.py').read_bytes())
        self.write('tests/native_registry.py', 'import json\nimport local_measure_helper\n')
        self.write('tests/local_measure_helper.py', 'from measure_package import reporter\n')
        self.write('tests/measure_package/__init__.py', '# fixed package\n')
        self.write('tests/measure_package/reporter.py', 'COUNT_MODE = "observed"\n')
        self.write('geometry-web/canvas_registry.js', "const helper = require('./measure_helper');\n")
        self.write('geometry-web/measure_helper.js', "module.exports = require('./measure_nested');\n")
        self.write('geometry-web/measure_nested.js', 'module.exports = 1;\n')
        for filename in self.core.PRODUCERS.values():
            self.write('.github/workflows/' + filename, 'name: fixed producer\n')
        self.write('.github/actions/install-cjk-fonts/action.yml', 'name: fixed action\n')
        self.base = self.commit('trusted controls')
        self.context = {'source_head': self.base, 'trusted_sha': self.base}

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text if isinstance(text, bytes) else text.encode())

    def commit(self, message):
        self.api.git('add', '-A')
        self.api.git('-c', 'user.name=Synthetic', '-c', 'user.email=synthetic@example.invalid',
                     'commit', '--allow-empty', '-qm', message)
        return self.api.git('rev-parse', 'HEAD').decode().strip()

    def verify(self):
        return self.actions.verify_producer_sources(self.core, self.api, self.context)

    def reject(self, marker='L2B_CONTROL_SOURCE_REJECTED'):
        self.context['source_head'] = self.commit('inert negative control')
        with self.assertRaisesRegex(self.core.Rejected, r'L2_PRODUCER_(?:SOURCE|CONTROL|SHADOW|BLOB)', msg=marker):
            self.verify()

    def test_unchanged_controls_and_product_change_are_accepted(self):
        self.verify()
        self.write('tests/test_new_product_feature.py', '# new product test is an input, not a producer controller\n')
        self.write('geometry-core/new_feature.c', '/* inert product source */\n')
        self.context['source_head'] = self.commit('normal product change')
        self.verify()
        self.assertTrue(all(call.startswith(('/contents/', '/git/')) for call in self.api.calls), 'L2B_READ_ONLY')

    def test_verified_immutable_source_pair_is_cached_only_in_this_process(self):
        self.verify()
        count = len(self.api.calls)
        self.assertGreater(count, 10, 'L2B_FULL_COLD_SOURCE_CHECK')
        self.verify()
        self.assertEqual(len(self.api.calls), count, 'L2B_IMMUTABLE_SOURCE_MEMO')

    def test_a_new_source_sha_cannot_reuse_a_positive_control_result(self):
        self.verify()
        self.write('tests/run_all.py', '# changed control after a successful different SHA\n')
        self.reject('L2B_MEMO_BINDS_BOTH_SHAS')

    def test_host_verification_cannot_empty_the_worker_source_snapshot(self):
        """Use the real A recorder/replay after the host has warmed B's cache."""
        expected = self.verify()
        before = len(self.api.calls)
        self.assertTrue((HERE / 'l2_execution.py').is_file(),
                        'L2B_WORKER_REPLAY_IMPLEMENTATION_REQUIRED')
        execution = load('l2_execution')
        recorded = execution.Recorder(self.api)
        self.actions.verify_producer_sources(self.core, recorded, self.context)
        snapshot = recorded.snapshot()
        for prefix in ('/contents/', '/git/commits/', '/git/trees/', '/git/blobs/'):
            self.assertTrue(any(path.startswith(prefix) for path in snapshot['responses']),
                            'L2B_WORKER_SOURCE_SNAPSHOT_' + prefix)
        self.assertGreater(len(self.api.calls), before, 'L2B_RECORDER_HAS_OWN_SOURCE_CACHE')
        calls = len(self.api.calls)
        replay = execution.Replay(copy.deepcopy(snapshot))
        actual = self.actions.verify_producer_sources(self.core, replay, self.context)
        self.assertEqual(actual, expected, 'L2B_WORKER_REVERIFIES_SOURCE_CLOSURE')
        self.assertEqual(len(self.api.calls), calls, 'L2B_REPLAY_HAS_NO_LIVE_API_READS')
        removed = next(path for path in snapshot['responses'] if path.startswith('/git/blobs/'))
        del snapshot['responses'][removed]
        with self.assertRaisesRegex(ValueError, 'L2H_REPLAY_REFUSED',
                                    msg='L2B_INCOMPLETE_SOURCE_SNAPSHOT_FAILS_CLOSED'):
            self.actions.verify_producer_sources(self.core, execution.Replay(snapshot), self.context)

    def test_each_measurement_controller_is_pinned_without_workflow_changes(self):
        for path in CONTROL_ROOTS:
            with self.subTest(controller=path):
                self.api.git('reset', '--hard', self.base)
                self.write(path, (self.root / path).read_bytes() + b'\n# inert changed-control marker\n')
                self.reject('L2B_PIN_' + path)

    def test_python_transitive_import_is_pinned(self):
        self.write('tests/measure_package/reporter.py', 'COUNT_MODE = "changed"\n')
        self.reject('L2B_TRANSITIVE_PYTHON_CONTROL')

    def test_javascript_transitive_require_is_pinned(self):
        self.write('geometry-web/measure_nested.js', 'module.exports = 2;\n')
        self.reject('L2B_TRANSITIVE_JS_CONTROL')

    def test_added_python_stdlib_shadow_is_rejected(self):
        self.write('tests/json.py', '# harmless shadow marker\n')
        self.reject('L2B_NEW_STDLIB_SHADOW')

    def test_added_python_package_shadow_is_rejected(self):
        self.write('.github/scripts/json/__init__.py', '# harmless package shadow marker\n')
        self.reject('L2B_NEW_PACKAGE_SHADOW')

    def test_added_js_earlier_resolution_alternative_is_rejected(self):
        self.write('geometry-web/measure_helper', 'module.exports = 0;\n')
        self.reject('L2B_NEW_JS_RESOLUTION_SHADOW')

    def test_added_sitecustomize_is_rejected(self):
        self.write('tests/sitecustomize.py', '# harmless startup marker\n')
        self.reject('L2B_PYTHON_STARTUP_SHADOW')

    def test_added_python_extension_shadow_is_rejected(self):
        self.write('tests/json.cpython-312-x86_64-linux-gnu.so', '# inert bytes, never loaded\n')
        self.reject('L2B_NEW_EXTENSION_SHADOW')

    def test_added_python_bytecode_cache_is_rejected(self):
        self.write('tests/__pycache__/native_registry.cpython-312.pyc', '# inert bytes, never loaded\n')
        self.reject('L2B_NEW_BYTECODE_SHADOW')

    def test_new_control_script_is_rejected(self):
        self.write('.github/scripts/new_control.py', '# inert new controller marker\n')
        self.reject('L2B_NEW_CONTROL_SCRIPT')

    def test_deleted_controller_is_rejected(self):
        (self.root / 'tests/run_all.py').unlink()
        self.reject('L2B_REQUIRED_CONTROL_PRESENT')

    def test_controller_executable_mode_change_is_rejected(self):
        os.chmod(self.root / 'tests/run_all.py', 0o755)
        self.reject('L2B_EXACT_CONTROL_MODE')

    def test_controller_symlink_is_rejected(self):
        path = self.root / 'tests/run_all.py'
        path.unlink()
        path.symlink_to('native_registry.py')
        self.reject('L2B_CONTROL_REGULAR_FILE')

    def test_missing_trusted_controller_is_rejected(self):
        (self.root / 'tests/run_all.py').unlink()
        missing = self.commit('trusted source incomplete')
        self.context.update(trusted_sha=missing, source_head=missing)
        with self.assertRaisesRegex(self.core.Rejected, 'L2_PRODUCER_CONTROL', msg='L2B_TRUSTED_REQUIRED_CONTROL'):
            self.verify()

    def test_metadata_identity_does_not_replace_trusted_blob_bytes(self):
        self.api.corrupt_blob = self.api.entry(self.base, 'tests/native_registry.py')['sha']
        with self.assertRaisesRegex(self.core.Rejected, 'L2_PRODUCER_BLOB', msg='L2B_REHASH_TRUSTED_BLOB'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
