#!/usr/bin/env python3
"""Named L2 producer-control withdrawals in isolated local synthetic repositories."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
TARGET = '.github/scripts/evidence_adopt_actions.py'
TEST = '.github/scripts/test_evidence_adopt_sources_hardening.py'
CASES = (
    ('L2B_CLOSURE_ENTRY', 'result = _producer_closure(core, api, context)', 'result = {}',
     'test_each_measurement_controller_is_pinned_without_workflow_changes', 'L2B_PIN_'),
    ('L2B_REQUIRED_RUNNER', "'tests/run_all.py', 'tests/_unittest_runner.py'", "'tests/_unittest_runner.py'",
     'test_each_measurement_controller_is_pinned_without_workflow_changes', 'L2B_PIN_tests/run_all.py'),
    ('L2B_PYTHON_TRANSITIVE', 'python_module(alias.name, path)', 'pass',
     'test_python_transitive_import_is_pinned', 'L2B_TRANSITIVE_PYTHON_CONTROL'),
    ('L2B_JS_TRANSITIVE', 'javascript_module(name, path)', 'pass',
     'test_javascript_transitive_require_is_pinned', 'L2B_TRANSITIVE_JS_CONTROL'),
    ('L2B_MODE', "for k in ('type', 'mode', 'sha')", "for k in ('type', 'sha')",
     'test_controller_executable_mode_change_is_rejected', 'L2B_EXACT_CONTROL_MODE'),
    ('L2B_NEW_SHADOW', "core.require(after is None, 'PRODUCER_SHADOW_ADDED', path)", 'pass',
     'test_added_python_stdlib_shadow_is_rejected', 'L2B_NEW_STDLIB_SHADOW'),
    ('L2B_BLOB_BYTES', "core.require(digest == item['sha'], 'PRODUCER_BLOB_IDENTITY', path)",
     "core.require(True, 'PRODUCER_BLOB_IDENTITY', path)",
     'test_metadata_identity_does_not_replace_trusted_blob_bytes', 'L2B_REHASH_TRUSTED_BLOB'),
    ('L2B_STARTUP_SHADOW', 'same(posixpath.join(root, name))', 'pass',
     'test_added_sitecustomize_is_rejected', 'L2B_PYTHON_STARTUP_SHADOW'),
    ('L2B_CONTROL_DIRECTORY', "core.require(not seal or before.get('sha') == after.get('sha'), 'PRODUCER_CONTROL_DRIFT', path)",
     "core.require(True, 'PRODUCER_CONTROL_DRIFT', path)",
     'test_new_control_script_is_rejected', 'L2B_NEW_CONTROL_SCRIPT'),
    ('L2B_MEMO_SOURCE_SHA', "key = (context.get('repository_id'), context['trusted_sha'], context['source_head'])",
     "key = (context.get('repository_id'), context['trusted_sha'], context['trusted_sha'])",
     'test_a_new_source_sha_cannot_reuse_a_positive_control_result', 'L2B_MEMO_BINDS_BOTH_SHAS'),
    ('L2B_MEMO_API_INSTANCE', "cache = getattr(api, '_l2_verified_producer_sources', {})",
     "cache = globals().setdefault('_l2_unsafe_shared_source_cache', {})",
     'test_host_verification_cannot_empty_the_worker_source_snapshot', 'L2B_WORKER_SOURCE_SNAPSHOT_'),
)


def main():
    records = []
    with tempfile.TemporaryDirectory(prefix='l2-source-withdrawals-') as folder:
        root = Path(folder)
        for relative in (TARGET, TEST, '.github/scripts/evidence_adopt.py',
                         '.github/scripts/l2_execution.py', 'tests/architecture_contract.py'):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        target = root / TARGET
        original = target.read_bytes()
        for name, before, after, test, marker in CASES:
            source = original.decode()
            if source.count(before) != 1:
                raise AssertionError(name + ': expected exactly one mutation site')
            outputs = []
            try:
                for label, content in (('baseline', original), ('withdrawn', source.replace(before, after).encode()),
                                       ('restored', original)):
                    target.write_bytes(content)
                    child = subprocess.run([sys.executable, '-B', str(root / TEST),
                                            'ProducerSourceHardening.' + test],
                                           cwd=root, capture_output=True, text=True, timeout=60)
                    outputs.append({'phase': label, 'exit_code': child.returncode,
                                    'stdout': child.stdout, 'stderr': child.stderr})
            finally:
                target.write_bytes(original)
            codes = [item['exit_code'] for item in outputs]
            withdrawn = outputs[1]['stderr']
            if codes != [0, 1, 0] or marker not in withdrawn or 'AssertionError:' not in withdrawn or 'ERROR:' in withdrawn:
                raise AssertionError(json.dumps({'name': name, 'runs': outputs}, ensure_ascii=False))
            records.append({'name': name, 'exit': codes, 'marker': marker,
                            'restored_sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'runs': outputs})
    print(json.dumps({'schema': 'geometry-l2-source-withdrawals/1', 'cases': records}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
