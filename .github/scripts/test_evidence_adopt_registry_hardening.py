#!/usr/bin/env python3
"""L2 registry dispatch discrimination, using local synthetic Git history only."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / 'tests/registry_migrate.py'
WORKFLOW = 'ZhiQiYang/geometry-axiom/.github/workflows/integration-tests.yml'


def load_tool():
    spec = importlib.util.spec_from_file_location('l2_registry_hardening_subject', TARGET)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    return tool


class RegistryHardening(unittest.TestCase):
    def setUp(self):
        self.tool = load_tool()
        directory = tempfile.TemporaryDirectory(prefix='l2-registry-hardening-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git('init', '-q', '--initial-branch=main')
        self.git('config', 'user.name', 'L2 synthetic registry test')
        self.git('config', 'user.email', 'l2-registry@example.invalid')
        (self.root / 'only-fixture.txt').write_text('base\n', encoding='utf-8')
        self.git('add', '.')
        self.git('commit', '-qm', 'synthetic base')
        self.base = self.git('rev-parse', 'HEAD')
        (self.root / 'only-fixture.txt').write_text('next\n', encoding='utf-8')
        self.git('commit', '-qam', 'synthetic current')
        self.head = self.git('rev-parse', 'HEAD')
        self.env = {'GITHUB_ACTIONS': 'true', 'EVENT_NAME': 'workflow_dispatch',
                    'GITHUB_SHA': self.head, 'GITHUB_REF': 'refs/heads/main',
                    'PATH': os.environ.get('PATH', os.defpath)}

    def git(self, *args):
        result = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-C', str(self.root), *args],
                                capture_output=True, text=True, timeout=20, check=True)
        return result.stdout.strip()

    def result(self, env, marker):
        with patch.dict(os.environ, env, clear=True):
            try:
                return self.tool.trusted_base(self.root)
            except Exception as error:
                self.fail(marker + ': unexpected ' + type(error).__name__ + ': ' + str(error))

    def rejected(self, env, code, marker):
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(ValueError, code, msg=marker):
                self.tool.trusted_base(self.root)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.head, marker + '_NO_GIT_WRITE')
        self.assertEqual(self.git('status', '--porcelain'), '', marker + '_NO_SOURCE_WRITE')

    def test_ordinary_manual_event_alias_keeps_no_trust_anchor(self):
        result = self.result(self.env, 'L2R_MANUAL_ALIAS_NO_ANCHOR')
        self.assertIsNone(result['sha'], 'L2R_MANUAL_ALIAS_NO_ANCHOR')

    def test_ordinary_actual_dispatch_keeps_no_trust_anchor(self):
        env = dict(self.env, GITHUB_EVENT_NAME='workflow_dispatch',
                   GITHUB_WORKFLOW_REF='ZhiQiYang/geometry-axiom/.github/workflows/native-suite-measure.yml@refs/heads/main')
        result = self.result(env, 'L2R_MANUAL_ACTUAL_NO_ANCHOR')
        self.assertIsNone(result['sha'], 'L2R_MANUAL_ACTUAL_NO_ANCHOR')

    def test_ordinary_dispatch_cannot_borrow_a_different_checkout(self):
        self.rejected(dict(self.env, GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_SHA=self.base),
                      'R386_CI_CHECKOUT_DIFFERS_FROM_EVENT', 'L2R_MANUAL_EXACT_CHECKOUT')

    def test_l2_workflow_without_helper_does_not_downgrade(self):
        self.rejected(dict(self.env, GITHUB_EVENT_NAME='workflow_dispatch',
                           GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/heads/main'),
                      'P536L2_CI_REGISTRY_TRUSTED_HELPER', 'L2R_L2_MISSING_HELPER_REFUSED')

    def test_l2_workflow_on_other_ref_without_helper_still_refuses(self):
        self.rejected(dict(self.env, GITHUB_EVENT_NAME='workflow_dispatch',
                           GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/heads/feature'),
                      'P536L2_CI_REGISTRY_TRUSTED_HELPER', 'L2R_L2_OTHER_REF_NO_DOWNGRADE')

    def test_explicit_empty_l2_helper_does_not_downgrade(self):
        self.rejected(dict(self.env, GITHUB_EVENT_NAME='workflow_dispatch', L2_TRUSTED_CONTEXT=''),
                      'P536L2_CI_REGISTRY_TRUSTED_HELPER', 'L2R_EMPTY_HELPER_REFUSED')

    def test_l2_claimed_dispatch_requires_real_dispatch_event(self):
        self.rejected(dict(self.env, GITHUB_EVENT_NAME='push',
                           GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/heads/main'),
                      'P536L2_CI_REGISTRY_DISPATCH_ONLY', 'L2R_REAL_EVENT_REQUIRED')

    def test_l2_real_dispatch_cannot_masquerade_as_main_push(self):
        self.rejected(dict(self.env, EVENT_NAME='push', GITHUB_EVENT_NAME='workflow_dispatch',
                           GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/heads/main'),
                      'P536L2_CI_REGISTRY_DISPATCH_ONLY', 'L2R_EVENT_ALIAS_MISMATCH_REFUSED')

    def test_regular_main_push_keeps_original_first_parent_anchor(self):
        env = dict(self.env, EVENT_NAME='push', GITHUB_EVENT_NAME='push',
                   L2_TRUSTED_CONTEXT='/unused/l2-integration-context.py',
                   GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/heads/main')
        self.assertEqual(self.result(env, 'L2R_ORIGINAL_PUSH_ANCHOR'),
                         {'sha': self.base, 'source': 'main-push-first-parent'},
                         'L2R_ORIGINAL_PUSH_ANCHOR')

    def test_original_pull_request_requires_the_real_merge_parent(self):
        env = dict(self.env, EVENT_NAME='pull_request', GITHUB_EVENT_NAME='pull_request',
                   PR_HEAD=self.base, L2_TRUSTED_CONTEXT='/unused/l2-integration-context.py',
                   GITHUB_WORKFLOW_REF=WORKFLOW + '@refs/pull/1/merge')
        self.rejected(env, 'R386_CHILD_FAILED', 'L2R_ORIGINAL_PR_MERGE_REQUIRED')

    def test_local_capture_has_no_implicit_anchor(self):
        self.assertIsNone(self.result({}, 'L2R_LOCAL_NO_ANCHOR')['sha'], 'L2R_LOCAL_NO_ANCHOR')

    def test_explicit_local_anchor_is_still_explicit(self):
        with patch.dict(os.environ, {}, clear=True):
            result = self.tool.trusted_base(self.root, self.base)
        self.assertEqual(result, {'sha': self.base, 'source': 'explicit-local-trust'},
                         'L2R_EXPLICIT_LOCAL_TRUST_RETAINED')


def withdrawals(output):
    """Withdraw one guard at a time; judge only named assertion failures."""
    output.mkdir(parents=True, exist_ok=True)
    original = TARGET.read_bytes()
    text = original.decode('utf-8')
    cases = [
        ('ordinary-dispatch-classification',
         "if dispatch and l2_requested:", "if dispatch:",
         'test_ordinary_manual_event_alias_keeps_no_trust_anchor', 'L2R_MANUAL_ALIAS_NO_ANCHOR'),
        ('l2-missing-helper-classification',
         "or workflow_path == 'ZhiQiYang/geometry-axiom/.github/workflows/integration-tests.yml'",
         'or False', 'test_l2_workflow_without_helper_does_not_downgrade', 'L2R_L2_MISSING_HELPER_REFUSED'),
        ('explicit-empty-helper-classification',
         "'L2_TRUSTED_CONTEXT' in os.environ", "bool(os.environ.get('L2_TRUSTED_CONTEXT'))",
         'test_explicit_empty_l2_helper_does_not_downgrade', 'L2R_EMPTY_HELPER_REFUSED'),
        ('actual-dispatch-classification',
         "or os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch')", 'or False)',
         'test_l2_real_dispatch_cannot_masquerade_as_main_push', 'L2R_EVENT_ALIAS_MISMATCH_REFUSED'),
        ('dispatch-event-alias-agreement',
         "event == 'workflow_dispatch' and os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch',",
         "os.environ.get('GITHUB_EVENT_NAME') == 'workflow_dispatch',",
         'test_l2_real_dispatch_cannot_masquerade_as_main_push', 'L2R_EVENT_ALIAS_MISMATCH_REFUSED'),
    ]
    summary = []
    for name, old, new, test, marker in cases:
        if text.count(old) != 1:
            raise AssertionError('L2R_WITHDRAWAL_ANCHOR: ' + name)
        command = [sys.executable, '-B', str(Path(__file__).resolve()), 'RegistryHardening.' + test]

        def run(stage):
            child = subprocess.run(command, capture_output=True, timeout=30, check=False)
            raw = child.stdout + child.stderr
            (output / (name + '-' + stage + '.log')).write_bytes(raw)
            return child.returncode, raw.decode('utf-8', errors='replace')

        before, _ = run('before')
        try:
            TARGET.write_text(text.replace(old, new), encoding='utf-8', newline='\n')
            withdrawn, raw = run('withdrawn')
        finally:
            TARGET.write_bytes(original)
        restored, _ = run('restored')
        if ([before, withdrawn, restored] != [0, 1, 0] or marker not in raw
                or 'FAIL:' not in raw or 'ERROR:' in raw):
            raise AssertionError('L2R_WITHDRAWAL_JUDGE: ' + name)
        summary.append({'name': name, 'command': command, 'exit_codes': [before, withdrawn, restored],
                        'assertion': marker, 'source_restored_exactly': TARGET.read_bytes() == original})
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--withdrawals':
        withdrawals(Path(sys.argv[2]).resolve())
    else:
        unittest.main()
