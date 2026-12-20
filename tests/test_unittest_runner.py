"""One parent test guards the reporter's synthetic outcome matrix (#118)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import argparse
import ast
import builtins
import inspect
from collections import Counter
from copy import deepcopy
import contextlib
import io
import json
import hashlib
import re
import random
import shutil
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import run_all
import native_shards
import native_registry
import historical_native_registry
import native_score_reference
from native_shards import parse_shard, partition_suites, timing_weights, validate_partition
import native_shard_receipts
from native_shard_receipts import validate_rows

# Exact native job blocks from f3ee80cf: frozen four-shard regression fixture.
# Historical mutants change this fixture, never the live CI workflow.
HISTORICAL_FOUR_NATIVE_WORKFLOW = r'''
  native:
    name: native (${{ matrix.shard }}/4)
    runs-on: ubuntu-latest
    # R348: retain all measured runs; four native shards, still 35 minutes each.
    timeout-minutes: 35
    strategy:
      fail-fast: false
      max-parallel: 4
      matrix:
        shard: [1, 2, 3, 4]
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
      - uses: actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 # v4
        with:
          node-version: '24'
      - name: Build and run assigned non-browser suites
        run: |
          ulimit -s 16384
          python3 tests/run_all.py --build --shard '${{ matrix.shard }}/4' --report '${{ runner.temp }}/native-shard-${{ matrix.shard }}/shard-${{ matrix.shard }}.json'
      - name: Preserve original shard receipts
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-shard-${{ matrix.shard }}
          path: ${{ runner.temp }}/native-shard-${{ matrix.shard }}/
          if-no-files-found: error
          retention-days: 14
      - name: Preserve original suite logs
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-logs-${{ matrix.shard }}
          path: /tmp/geometry-tests/run_all-logs/
          if-no-files-found: error
          retention-days: 14

  native-complete:
    name: native complete coverage
    runs-on: ubuntu-latest
    needs: native
    if: always()
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
      - name: Prove real coverage test kills a removed suite
        run: python3 -B tests/native_sharding_mutation_check.py --output '${{ runner.temp }}/native-sharding-proof'
      - name: Prove archive capability guards with the original mutation judge
        run: python3 geometry-core/card-reference/run_archive_mutations.py --output '${{ runner.temp }}/archive-mutations'
      - uses: actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093 # v4
        with:
          pattern: native-shard-*
          path: ${{ runner.temp }}/native-shards
          merge-multiple: true
      - name: Verify complete disjoint actual execution
        run: python3 -B tests/native_shard_receipts.py --input '${{ runner.temp }}/native-shards' --parts 4 --output '${{ runner.temp }}/native-complete.json'
      - name: Preserve coverage and mutation proof
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-complete-coverage
          path: |
            ${{ runner.temp }}/native-sharding-proof/
            ${{ runner.temp }}/native-complete.json
            ${{ runner.temp }}/archive-mutations/
          if-no-files-found: error
          retention-days: 14


'''

# Exact native and native-complete blocks from c3e26977 (R378 six-shard CI),
# frozen when NSN moved CI to native_shards.CI_SHARD_COUNT shards. The R378
# wiring assertions and their named mutants now run against this fixture.
HISTORICAL_SIX_NATIVE_WORKFLOW = r'''
  native:
    name: native (${{ matrix.shard }}/6)
    runs-on: ubuntu-latest
    # R378: retain all measured runs; six native shards, still 35 minutes each.
    timeout-minutes: 35
    strategy:
      fail-fast: false
      max-parallel: 6
      matrix:
        shard: [1, 2, 3, 4, 5, 6]
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
      - uses: actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020 # v4
        with:
          node-version: '24'
      - name: Materialize the checked repo ledger for the original mutation gate
        run: python3 -B .github/scripts/evidence_records.py materialize --root .
      - name: Build and run assigned non-browser suites
        run: |
          ulimit -s 16384
          python3 tests/run_all.py --build --shard '${{ matrix.shard }}/6' --report '${{ runner.temp }}/native-shard-${{ matrix.shard }}/shard-${{ matrix.shard }}.json'
      - name: Preserve original shard receipts
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-shard-${{ matrix.shard }}
          path: ${{ runner.temp }}/native-shard-${{ matrix.shard }}/
          if-no-files-found: error
          retention-days: 14
      - name: Preserve original suite logs
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-logs-${{ matrix.shard }}
          path: /tmp/geometry-tests/run_all-logs/
          if-no-files-found: error
          retention-days: 14

  native-complete:
    name: native complete coverage
    runs-on: ubuntu-latest
    needs: [native, registry-contract]
    if: always()
    timeout-minutes: 5
    steps:
      - name: Require registry contract success
        env:
          REGISTRY_RESULT: ${{ needs.registry-contract.result }}
        run: test "$REGISTRY_RESULT" = success
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2
        with:
          persist-credentials: false
          fetch-depth: 2
          filter: blob:none
          sparse-checkout-cone-mode: false
          sparse-checkout: |
            /*
            !/evidence/
      - name: Prove real coverage test kills a removed suite
        run: python3 -B tests/native_sharding_mutation_check.py --output '${{ runner.temp }}/native-sharding-proof'
      - name: Prove archive capability guards with the original mutation judge
        run: python3 geometry-core/card-reference/run_archive_mutations.py --output '${{ runner.temp }}/archive-mutations'
      - uses: actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093 # v4
        with:
          pattern: native-shard-*
          path: ${{ runner.temp }}/native-shards
          merge-multiple: true
      - name: Verify complete disjoint actual execution
        run: python3 -B tests/native_shard_receipts.py --input '${{ runner.temp }}/native-shards' --parts 6 --output '${{ runner.temp }}/native-complete.json'
      - name: Preserve coverage and mutation proof
        if: always()
        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4
        with:
          name: native-complete-coverage
          path: |
            ${{ runner.temp }}/native-sharding-proof/
            ${{ runner.temp }}/native-complete.json
            ${{ runner.temp }}/archive-mutations/
          if-no-files-found: error
          retention-days: 14

'''



class RunnerClassification(unittest.TestCase):
    def test_synthetic_parent_outcomes(self):
        verifier = Path(__file__).parent / 'runner_classification' / 'verify.py'
        env = {key: value for key, value in os.environ.items() if not key.startswith('GEOMETRY_')}
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        with tempfile.TemporaryDirectory(prefix='geometry-runner-classification-') as temp:
            result = subprocess.run([sys.executable, str(verifier), '--out', str(Path(temp) / 'receipts')],
                                    env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


# These are fixed historical cohorts, derived from the immutable migration
# catalog. Adding a new suite never changes this source or an exclusion union.
def _historical_cohort(filename):
    return historical_native_registry.source_cohort(run_all.ROOT, 'tests/' + filename)


R379_ADDED_SUITES = _historical_cohort('native_shard_added_evidence_r14.json')
R380_ADDED_SUITES = _historical_cohort('native_shard_added_evidence.json')
R396_ADDED_SUITES = _historical_cohort('native_shard_added_receipts.json')
R17_ADDED_SUITES = _historical_cohort('native_shard_added_evidence_r17.json')
R12_ADDED_SUITES = _historical_cohort('native_shard_added_receipts_r12.json')
PF4A_ADDED_SUITES = _historical_cohort('native_shard_added_evidence_pf4a.json')
R03_ADDED_SUITES = _historical_cohort('native_shard_added_evidence_r03.json')
PF6_ADDED_SUITES = frozenset({'py:test_panel_fill_builder', 'py:test_builder_token_owners'})
R443_ADDED_SUITES = frozenset({
    'node:engineering_override_display', 'node:face_length_overlay',
})
R443_ADDED_ORDERS = {
    'node:engineering_override_display': 'new/node__engineering_override_display',
    'node:face_length_overlay': 'new/node__face_length_overlay',
}
R443_ADDED_COSTS = {
    'node:engineering_override_display': 5000,
    'node:face_length_overlay': 5000,
}

W1_ADDED_SUITES = frozenset({
    'node:w1_skeleton_presentation', 'py:test_w1_derived_host_projection',
})
W1_ADDED_ORDERS = {
    'node:w1_skeleton_presentation': 'new/node__w1_skeleton_presentation',
    'py:test_w1_derived_host_projection': 'new/py__test_w1_derived_host_projection',
}


A1V4_ADDED_ORDERS = {
    'node:derived_host_presentation': 'new/node__derived_host_presentation',
    'py:test_derived_host_read_model': 'new/py__test_derived_host_read_model',
}
A1V4_ADDED_COSTS = {
    'node:derived_host_presentation': 30000,
    'py:test_derived_host_read_model': 21000,
}
A1V4_ADDED_SUITES = frozenset(A1V4_ADDED_ORDERS)


Z2_ADDED_SUITES = frozenset({'py:test_r03_composition'})
Z2_ADDED_ORDERS = {
    'py:test_r03_composition': 'new/py__test_r03_composition',
}
Z2_ADDED_COSTS = {
    'py:test_r03_composition': 60000,
}

V1_ADDED_ORDERS = {
    'py:test_v1_guide_capacity': 'new/py__test_v1_guide_capacity',
    'py:test_v1_guide_import': 'new/py__test_v1_guide_import',
    'py:test_x7_performance': 'new/py__test_x7_performance',
}
V1_ADDED_SUITES = frozenset(V1_ADDED_ORDERS)

H1_ADDED_ORDERS = {
    'py:test_reference_dump_ready': 'new/py__test_reference_dump_ready',
    'py:test_h1_capacity_contract': 'new/py__test_h1_capacity_contract',
}
H1_ADDED_SUITES = frozenset(H1_ADDED_ORDERS)

U1_ADDED_ORDERS = {
    'node:source_schedule_app': 'new/node__source_schedule_app',
    'node:source_timber_schedule': 'new/node__source_timber_schedule',
    'py:test_source_timber_schedule': 'new/py__test_source_timber_schedule',
}
U1_ADDED_SUITES = frozenset(U1_ADDED_ORDERS)

W7_ADDED_SUITES = frozenset({
    'node:framing_beam_session',
    'py:test_r03_beam_native',
    'py:test_r03_beam_oracle',
})
W7_ADDED_ORDERS = {
    'node:framing_beam_session': 'new/node__framing_beam_session',
    'py:test_r03_beam_native': 'new/py__test_r03_beam_native',
    'py:test_r03_beam_oracle': 'new/py__test_r03_beam_oracle',
}
W7_ADDED_COSTS = {
    'node:framing_beam_session': 5000,
    'py:test_r03_beam_native': 60000,
    'py:test_r03_beam_oracle': 60000,
}

# B570-07 replanned these eight receipts' planning_upper_ms (120000 -> 5000 or
# 60000). The fixed offline history replayed by test_l4_native_history
# (BASE 43d7e01f) keeps the costs as originally receipted, so a replay of that
# fixture is judged against the original value, never against today's replan.
B570_07_ORIGINAL_COSTS = {name: 120000 for name in (
    'node:engineering_override_display', 'node:face_length_overlay',
    'node:framing_beam_session', 'node:x1_existing_fill_session',
    'py:test_r03_beam_native', 'py:test_r03_beam_oracle',
    'py:test_r03_composition', 'py:test_x1_existing_fill')}
_LIVE_ROOT = Path(run_all.ROOT).resolve()


def _planned_costs(current):
    if Path(run_all.ROOT).resolve() == _LIVE_ROOT:
        return current
    return {name: B570_07_ORIGINAL_COSTS.get(name, cost) for name, cost in current.items()}


# X1-S1 (#501): the two existing-fill suites, with their adopted formal census and costs.
X1_ADDED_SUITES = frozenset({
    'node:x1_existing_fill_session',
    'py:test_x1_existing_fill',
})
X1_ADDED_ORDERS = {
    'node:x1_existing_fill_session': 'new/node__x1_existing_fill_session',
    'py:test_x1_existing_fill': 'new/py__test_x1_existing_fill',
}
X1_ADDED_COSTS = {
    'node:x1_existing_fill_session': 5000,
    'py:test_x1_existing_fill': 60000,
}
X1_ADDED_COUNTS = {
    'node:x1_existing_fill_session': 5,
    'py:test_x1_existing_fill': 14,
}

# H7 (#546): approved stage-two suites and their adopted formal census.
H7_ADDED_COUNTS = {
    'node:h7-stage2-adapter': 17,
    'node:h7-stage2-browser': 8,
    'node:h7-stage2-display': 19,
    'node:h7-stage2-fixture': 10,
    'node:h7-stage2-flow': 44,
    'node:h7-stage2-judge': 20,
    'node:h7-stage2-mesh': 33,
    'node:h7-stage2-runner': 10,
}
H7_ADDED_SUITES = frozenset(H7_ADDED_COUNTS)
H7_ADDED_ORDERS = {name: 'new/' + name.replace(':', '__') for name in H7_ADDED_SUITES}
H7_ADDED_COSTS = dict.fromkeys(H7_ADDED_SUITES, 2000)

# R15-S2: exact formal census; costs are planning bounds above the CI observations.
R15_ADDED_SUITES = frozenset({
    'py:test_r15_second_template_direction',
    'py:test_r15_suspended_ceiling_native',
})
R15_ADDED_ORDERS = {
    'py:test_r15_second_template_direction': 'new/py__test_r15_second_template_direction',
    'py:test_r15_suspended_ceiling_native': 'new/py__test_r15_suspended_ceiling_native',
}
R15_ADDED_COUNTS = {
    'py:test_r15_second_template_direction': 8,
    'py:test_r15_suspended_ceiling_native': 18,
}
R15_ADDED_COSTS = {
    'py:test_r15_second_template_direction': 10000,
    'py:test_r15_suspended_ceiling_native': 5000,
}

# H4 arbitration slice: declarations are initialized locally; formal census and
# costs still come only from the registry's original CI receipt validators.
H4_ADDED_ORDERS = {
    'node:y3-pending-message': 'new/node__y3-pending-message',
    'node:z3_frontend_lifecycle': 'new/node__z3_frontend_lifecycle',
    'node:z3_native_session': 'new/node__z3_native_session',
    'py:test_y3_candidate_arbitration': 'new/py__test_y3_candidate_arbitration',
    'py:test_y3_shared_slot_model': 'new/py__test_y3_shared_slot_model',
    'py:test_z3_transaction_model': 'new/py__test_z3_transaction_model',
    'py:test_transaction_properties': 'new/py__test_transaction_properties',
    'py:test_y7_transaction_contracts': 'new/py__test_y7_transaction_contracts',
    'py:test_y7_runner_contracts': 'new/py__test_y7_runner_contracts',
    'py:test_y7_leases': 'new/py__test_y7_leases',
    'node:h4_preview_preflight': 'new/node__h4_preview_preflight',
    'node:h4_r03_preflight': 'new/node__h4_r03_preflight',
    'node:h4_timber_preflight': 'new/node__h4_timber_preflight',
    'node:panel_fill_builder_host': 'new/node__panel_fill_builder_host',
    'node:panel_fill_builder_session': 'new/node__panel_fill_builder_session',
    'node:panel_fill_builder_ui': 'new/node__panel_fill_builder_ui',
    'py:test_panel_fill_builder_app_view': 'new/py__test_panel_fill_builder_app_view',
    'py:test_panel_fill_builder_transport': 'new/py__test_panel_fill_builder_transport',
    'node:h4_pf6_handoff': 'new/node__h4_pf6_handoff',
    'node:h4_pf6_native': 'new/node__h4_pf6_native',
    'py:test_panel_fill_snapshot': 'new/py__test_panel_fill_snapshot',
    'py:test_panel_fill_snapshot_intake': 'new/py__test_panel_fill_snapshot_intake',
    'node:panel_fill_snapshot_session': 'new/node__panel_fill_snapshot_session',
    'node:panel_fill_snapshot_host': 'new/node__panel_fill_snapshot_host',
    'node:panel_fill_snapshot_workspace': 'new/node__panel_fill_snapshot_workspace',
    'py:test_panel_fill_snapshot_owner': 'new/py__test_panel_fill_snapshot_owner',
    'py:test_panel_fill_snapshot_transport': 'new/py__test_panel_fill_snapshot_transport',
    'node:h4_pf4b_bridge': 'new/node__h4_pf4b_bridge',
    'node:panel_fill_spatial_ui': 'new/node__panel_fill_spatial_ui',
    'node:pf5_space_face': 'new/node__pf5_space_face',
    'node:pf5_space_face_intake': 'new/node__pf5_space_face_intake',
    'py:test_pf5_geometry_oracle': 'new/py__test_pf5_geometry_oracle',
    'py:test_pf5_mutation_evidence': 'new/py__test_pf5_mutation_evidence',
    'py:test_pf5_spatial_native': 'new/py__test_pf5_spatial_native',
    'py:test_pf5_space_face_native': 'new/py__test_pf5_space_face_native',
}
H4_ADDED_SUITES = frozenset(H4_ADDED_ORDERS)

class BrowserPathScopeWiring(unittest.TestCase):
    """#391 審查 F2：釘住「文件／測試類 PR 只跑 native」的 workflow 接線。

    browser 只能在 path-scope 明確輸出 false 時略過（任何其他值、包含空字串都全跑）；
    browser-canvas-complete 用同一支分類器重算，略過時只接受 skipped，否則照舊要求 success
    並核對收據。具名撤回見 tests/native_sharding_mutation_check.py 的 R391_*。"""

    MARKER = 'R391_BROWSER_PATH_SCOPE_WIRING'

    @staticmethod
    def _job(workflow, job):
        match = re.search(r'^  ' + re.escape(job) + r':\n(.*?)(?=^  \S|\Z)', workflow, re.M | re.S)
        return match[1] if match else None

    @staticmethod
    def _steps(block):
        return ['      - ' + step for step in re.split(r'^      - ', block, flags=re.M)[1:]]

    def _assert_lines(self, block, lines):
        for line in lines:
            self.assertIn('\n' + line + '\n', '\n' + block, self.MARKER + ': missing ' + line.strip())

    def test_browser_jobs_skip_only_on_explicit_path_scope_false(self):
        marker = self.MARKER
        workflow = (Path(__file__).parent.parent / '.github/workflows/integration-tests.yml').read_text(
            encoding='utf-8')
        scope, browser, complete = (self._job(workflow, job)
                                    for job in ('path-scope', 'browser', 'browser-canvas-complete'))
        for name, block in (('path-scope', scope), ('browser', browser), ('browser-canvas-complete', complete)):
            self.assertIsNotNone(block, marker + ': missing job ' + name)

        self._assert_lines(scope, ('    outputs:', '      browser: ${{ steps.scope.outputs.browser }}',
                                   '        run: python3 -B .github/scripts/ci_path_scope.py --selftest'))
        classify = ('python3 -B .github/scripts/ci_path_scope.py --event "$EVENT_NAME" '
                    '--pr-head "$PR_HEAD" --github-output "$GITHUB_OUTPUT"')
        self.assertIn(classify, scope, marker)

        # browser：需要 path-scope，且只有輸出恰為 'false' 才略過。
        self._assert_lines(browser, ('    needs: path-scope',
                                     "    if: needs.path-scope.outputs.browser != 'false'"))
        self.assertNotIn("browser == 'true'", browser, marker)

        # canvas-complete：仍然 needs browser + always()，並以同一分類器重算範圍。
        self._assert_lines(complete, ('    needs: browser', '    if: always()'))
        steps = self._steps(complete)
        index = {}
        for position, step in enumerate(steps):
            if '        id: scope\n' in step:
                self.assertIn(classify, step, marker)
                index['scope'] = position
            if 'run: test "$BROWSER_RESULT" = skipped' in step:
                self._assert_lines(step, ("        if: steps.scope.outputs.browser == 'false'",
                                          '          BROWSER_RESULT: ${{ needs.browser.result }}'))
                index['skipped'] = position
            if 'run: test "$BROWSER_RESULT" = success' in step:
                self._assert_lines(step, ("        if: steps.scope.outputs.browser != 'false'",
                                          '          BROWSER_RESULT: ${{ needs.browser.result }}'))
                index['success'] = position
            if 'canvas_evidence.py verify' in step or 'pattern: canvas-shard-*' in step:
                self.assertIn("        if: steps.scope.outputs.browser != 'false'\n", step, marker)
                index.setdefault('evidence', position)
        for key in ('scope', 'skipped', 'success', 'evidence'):
            self.assertIn(key, index, marker + ': missing canvas-complete step ' + key)
        self.assertLess(index['scope'], min(index['skipped'], index['success'], index['evidence']), marker)
        self.assertNotIn("browser == 'true'", complete, marker)


class NativeShardCoverage(unittest.TestCase):
    def _native_workflow(self, workflow=None, marker='NSN_CI_NATIVE_WORKFLOW'):
        if workflow is None:
            workflow = (Path(__file__).parent.parent / '.github/workflows/integration-tests.yml').read_text(
                encoding='utf-8')
        blocks = []
        for job in ('native', 'native-complete'):
            match = re.search(r'^  ' + job + r':\n(.*?)(?=^  \S|\Z)', workflow, re.M | re.S)
            self.assertIsNotNone(match, marker + ': missing ' + job)
            blocks.append(match[1])
        match = re.search(r'^        shard: \[([0-9, ]+)\]$', blocks[0], re.M)
        self.assertIsNotNone(match, marker + ': missing native matrix')
        return blocks[0], blocks[1], [int(value) for value in match[1].split(',')]

    def _assert_four_native_workflow(self):
        native, complete, matrix = self._native_workflow(
            HISTORICAL_FOUR_NATIVE_WORKFLOW, 'R348_FOUR_NATIVE_WORKFLOW')
        marker = 'R348_FOUR_NATIVE_WORKFLOW'
        self.assertEqual(matrix, [1, 2, 3, 4], marker)
        for line in ('    name: native (${{ matrix.shard }}/4)',
                     '    timeout-minutes: 35', '      fail-fast: false', '      max-parallel: 4'):
            self.assertIn('\n' + line + '\n', '\n' + native, marker)
        command = next((line.strip() for line in native.splitlines()
                        if line.strip().startswith('python3 tests/run_all.py ')), '')
        self.assertIn("--build --shard '${{ matrix.shard }}/4' --report ", command, marker)
        for flag in ('--only', '--extra-py', '--allow-skip', '--simulate-missing', '--update-expected'):
            self.assertNotIn(flag, command, marker)
        self.assertNotIn('continue-on-error:', native + complete, marker)
        for line in ('    name: native complete coverage', '    needs: native', '    if: always()'):
            self.assertIn('\n' + line + '\n', '\n' + complete, marker)
        command = next((line.strip() for line in complete.splitlines()
                        if line.strip().startswith('run: python3 -B tests/native_shard_receipts.py ')), '')
        self.assertIn("--parts 4 --output ", command, marker)

    def _assert_six_native_workflow(self):
        native, complete, matrix = self._native_workflow(
            HISTORICAL_SIX_NATIVE_WORKFLOW, 'R378_SIX_NATIVE_WORKFLOW')
        marker = 'R378_SIX_NATIVE_WORKFLOW'
        self.assertEqual(matrix, [1, 2, 3, 4, 5, 6], marker)
        for line in ('    name: native (${{ matrix.shard }}/6)',
                     '    timeout-minutes: 35', '      fail-fast: false', '      max-parallel: 6'):
            self.assertIn('\n' + line + '\n', '\n' + native, marker)
        command = next((line.strip() for line in native.splitlines()
                        if line.strip().startswith('python3 tests/run_all.py ')), '')
        self.assertIn("--build --shard '${{ matrix.shard }}/6' --report ", command, marker)
        for flag in ('--only', '--extra-py', '--allow-skip', '--simulate-missing', '--update-expected'):
            self.assertNotIn(flag, command, marker)
        self.assertNotIn('continue-on-error:', native + complete, marker)
        for line in ('    name: native complete coverage',
                     '    needs: [native, registry-contract]', '    if: always()'):
            self.assertIn('\n' + line + '\n', '\n' + complete, marker)
        command = next((line.strip() for line in complete.splitlines()
                        if line.strip().startswith('run: python3 -B tests/native_shard_receipts.py ')), '')
        self.assertIn("--parts 6 --output ", command, marker)

    def _assert_ci_native_workflow(self):
        # NSN: every count site in the live workflow follows the single
        # native_shards.CI_SHARD_COUNT; job and receipt limits are unchanged.
        native, complete, matrix = self._native_workflow()
        marker = 'NSN_CI_NATIVE_WORKFLOW'
        count = native_shards.CI_SHARD_COUNT
        self.assertEqual(matrix, list(range(1, count + 1)), marker)
        for line in ('    name: native (${{ matrix.shard }}/%d)' % count,
                     '    timeout-minutes: 35', '      fail-fast: false',
                     '      max-parallel: %d' % count):
            self.assertIn('\n' + line + '\n', '\n' + native, marker)
        command = next((line.strip() for line in native.splitlines()
                        if line.strip().startswith('python3 tests/run_all.py ')), '')
        self.assertIn("--build --shard '${{ matrix.shard }}/%d' --report " % count, command, marker)
        for flag in ('--only', '--extra-py', '--allow-skip', '--simulate-missing', '--update-expected'):
            self.assertNotIn(flag, command, marker)
        self.assertNotIn('continue-on-error:', native + complete, marker)
        # Each matrix job uploads its own receipt artifact; coverage downloads
        # every one of them and requires exactly CI_SHARD_COUNT receipts.
        self.assertIn('\n          name: native-shard-${{ matrix.shard }}\n', '\n' + native, marker)
        for line in ('    name: native complete coverage',
                     '    needs: [native, registry-contract]', '    if: always()',
                     '          pattern: native-shard-*', '          merge-multiple: true'):
            self.assertIn('\n' + line + '\n', '\n' + complete, marker)
        command = next((line.strip() for line in complete.splitlines()
                        if line.strip().startswith('run: python3 -B tests/native_shard_receipts.py ')), '')
        self.assertIn("--parts %d --output " % count, command, marker)
        # This verification job needs the current source tree, not archived
        # root evidence bundles. Keep its original five-minute contract.
        self.assertIn('\n    timeout-minutes: 5\n', '\n' + complete,
                      'R379_NATIVE_COVERAGE_SPARSE_CHECKOUT')
        self.assertIn('          filter: blob:none\n'
                      '          sparse-checkout-cone-mode: false\n'
                      '          sparse-checkout: |\n'
                      '            /*\n'
                      '            !/evidence/\n', complete,
                      'R379_NATIVE_COVERAGE_SPARSE_CHECKOUT')
        # The new registry proof has its own five-minute budget. An always()
        # coverage job must propagate a failed, cancelled or skipped proof.
        registry_marker = 'R386_REGISTRY_SEPARATE_JOB'
        workflow = (Path(__file__).parent.parent / '.github/workflows/integration-tests.yml').read_text(
            encoding='utf-8')
        registry = BrowserPathScopeWiring._job(workflow, 'registry-contract')
        self.assertIsNotNone(registry, registry_marker)
        for line in ('    name: registry contract', '    timeout-minutes: 5',
                     '          fetch-depth: 2', '          filter: blob:none',
                     '          sparse-checkout-cone-mode: false', '          sparse-checkout: |',
                     '            /*', '            !/evidence/', "          node-version: '24'",
                     '          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}',
                     '          EVENT_NAME: ${{ github.event_name }}',
                     '          PR_HEAD: ${{ github.event.pull_request.head.sha }}',
                     "        run: python3 -B tests/registry_migrate.py check --self-test --report '${{ runner.temp }}/registry-contract.json'",
                     '          name: registry-contract',
                     '          path: ${{ runner.temp }}/registry-contract.json',
                     '          if-no-files-found: error', '          retention-days: 14'):
            self.assertIn('\n' + line + '\n', '\n' + registry, registry_marker)
        self.assertNotIn('continue-on-error:', registry, registry_marker)
        self.assertNotIn('registry_migrate.py', complete, registry_marker)
        for line in ('      - name: Require registry contract success',
                     '          REGISTRY_RESULT: ${{ needs.registry-contract.result }}',
                     '        run: test "$REGISTRY_RESULT" = success'):
            self.assertIn('\n' + line + '\n', '\n' + complete, registry_marker)

    def test_partition_covers_actual_suite_registry_once(self):
        suites = run_all.build_suites()
        expected, error = run_all.load_expected()
        self.assertFalse(error)
        self.assertEqual({
            'node:r14_app': {'mode': 'count', 'count': 7, 'unit': 'node test'},
            'node:r14_host': {'mode': 'count', 'count': 15, 'unit': 'node test'},
            'py:test_r14_browser_receipt': {'mode': 'count', 'count': 10, 'unit': 'test'},
        }, {name: expected['suites'].get(name) for name in R379_ADDED_SUITES},
                         'R379_COMPLETE_EXPECTED_REGISTRY')
        self.assertEqual({
            'node:workspace_view_state': {'mode': 'count', 'count': 15, 'unit': 'node test'},
            'py:test_workspace_view_server': {'mode': 'count', 'count': 2, 'unit': 'test'},
            'py:test_workspace_view': {'mode': 'count', 'count': 10, 'unit': 'test'},
            'node:workspace_context_menu_state': {'mode': 'exit-code-only'},
        }, {name: expected['suites'].get(name) for name in R396_ADDED_SUITES},
                         'R396_COMPLETE_EXPECTED_REGISTRY')
        # #531 adds H02b (test_H02b_dsl_route_settles_host_built_pair_by_token,
        # since I8b(c) rewritten as test_H02b_dsl_route_refuses_host_built_pair).
        # Project only that one addition; retain R17's exact 19/12/8/7
        # census and named kill while requiring the current host count of 20.
        r17_before_531 = deepcopy({name: expected['suites'].get(name)
                                  for name in R17_ADDED_SUITES})
        host = r17_before_531.get('py:test_boundary_pair_host')
        if isinstance(host, dict) and type(host.get('count')) is int:
            host['count'] -= 1
        self.assertEqual({
            'py:test_boundary_pair_host': {'mode': 'count', 'count': 19, 'unit': 'test'},
            'node:boundary_pair_ui': {'mode': 'count', 'count': 12, 'unit': 'node test'},
            'node:boundary_pair_project': {'mode': 'count', 'count': 8, 'unit': 'node test'},
            'node:boundary_pair_browser_scope': {'mode': 'count', 'count': 7, 'unit': 'node test'},
        }, r17_before_531,
                         'R17_COMPLETE_EXPECTED_REGISTRY')
        self.assertEqual(R12_ADDED_SUITES, R12_ADDED_SUITES & expected['suites'].keys(),
                         'R12_COMPLETE_EXPECTED_REGISTRY')
        self.assertEqual({
            'py:test_panel_fill_grid_transaction': {'mode': 'count', 'count': 13, 'unit': 'test'},
            'node:panel_fill_grid_ui': {'mode': 'count', 'count': 13, 'unit': 'node test'},
        }, {name: expected['suites'].get(name) for name in PF4A_ADDED_SUITES},
                         'PF4A_COMPLETE_EXPECTED_REGISTRY')
        # R03 second slice adds 7 native, 10 Session and 4 browser-contract
        # tests to the same suites. Project only those explicit additions;
        # the original 15/9/12/4 census assertion and its named kill stay live.
        # The expected file itself must still come from run_all's full census.
        r03_before_jig = deepcopy({name: expected['suites'].get(name)
                                  for name in R03_ADDED_SUITES})
        for name, added in (('py:test_framing_template', 7),
                            ('node:framing_template_session', 10),
                            ('node:framing_template_browser_scope', 4)):
            entry = r03_before_jig.get(name)
            if isinstance(entry, dict) and type(entry.get('count')) is int:
                entry['count'] -= added
        self.assertEqual({
            'py:test_framing_template': {'mode': 'count', 'count': 15, 'unit': 'test'},
            'node:framing_recipe_project_store': {'mode': 'count', 'count': 9, 'unit': 'node test'},
            'node:framing_template_session': {'mode': 'count', 'count': 12, 'unit': 'node test'},
            'node:framing_template_browser_scope': {'mode': 'count', 'count': 4, 'unit': 'node test'},
        }, r03_before_jig,
                         'R03_COMPLETE_EXPECTED_REGISTRY')
        # One strict registry read for this test. The checkout does not change
        # while it runs, so the four plans below and the cost checks at the end
        # each re-read and re-validated the same registry bytes only to get an
        # equal mapping. Read it once here and hand copies on (the injection
        # the historical replays already use); measured_profiles() still reads
        # and validates native_shard_timings.json itself, and the planner, the
        # counts and every assertion are unchanged.
        added = native_shards.added_suite_costs()
        with mock.patch.object(native_shards, 'added_suite_costs',
                               side_effect=lambda: dict(added)):
            profiles = native_shards.measured_profiles()
        def plan(count):
            with mock.patch.object(native_shards, 'measured_profiles',
                                   return_value=[dict(profile) for profile in profiles]):
                return run_all.partition_suites(suites, count)
        parts = plan(3)
        actual = Counter(s.name for part in parts for s in part)
        self.assertEqual(actual, Counter({name:1 for name in expected['suites']}),
                         '分片必須完整涵蓋原套件清單，且每個suite恰好一次；R396_COMPLETE_EXPECTED_REGISTRY')
        self.assertEqual(sum(map(len, parts)), len(suites))
        four = plan(4)
        self.assertEqual(Counter(s.name for part in four for s in part),
                         Counter({name: 1 for name in expected['suites']}),
                         'R348_FOUR_SHARDS_COVER_FULL_REGISTRY')
        self.assertEqual(sum(map(len, four)), len(suites))
        self._assert_four_native_workflow()
        six = plan(6)
        self.assertEqual(Counter(s.name for part in six for s in part),
                         Counter({name: 1 for name in expected['suites']}),
                         'R378_SIX_SHARDS_COVER_FULL_REGISTRY')
        self.assertEqual(sum(map(len, six)), len(suites))
        self._assert_six_native_workflow()
        # NSN: the live matrix length is the CI count; every suite in exactly one shard.
        _, _, matrix = self._native_workflow()
        self.assertEqual(len(matrix), native_shards.CI_SHARD_COUNT, 'NSN_CI_NATIVE_WORKFLOW')
        ci = plan(len(matrix))
        self.assertEqual(len(ci), native_shards.CI_SHARD_COUNT, 'NSN_CI_SHARDS_COVER_FULL_REGISTRY')
        self.assertEqual(Counter(s.name for part in ci for s in part),
                         Counter({name: 1 for name in expected['suites']}),
                         'NSN_CI_SHARDS_COVER_FULL_REGISTRY')
        self.assertEqual(sum(map(len, ci)), len(suites), 'NSN_CI_SHARDS_COVER_FULL_REGISTRY')
        self._assert_ci_native_workflow()
        # NSN: an independent pin on the value itself. CI_SHARD_COUNT and every
        # workflow count site may move together and still agree with each
        # other (checked above); changing the count must also change this line in review.
        self.assertEqual(native_shards.CI_SHARD_COUNT, 12, 'NSN_CI_SHARD_COUNT_PINNED')
        self._assert_envelope_gate_every_ci_count()
        self._assert_rejected_trial_capacity_and_ties()
        # H7 is a current-registry contract. Keep these exact assertions out
        # of the frozen 321-suite replay used by L4 and R205D adversaries.
        rows = native_registry.load_registry(run_all.ROOT)
        h7_rows = [row for row in rows if row['name'] in H7_ADDED_SUITES]
        self.assertEqual(len(H7_ADDED_SUITES), len(h7_rows),
                         'H7_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(H7_ADDED_ORDERS, {row['name']: row['order'] for row in h7_rows},
                         'H7_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(H7_ADDED_COUNTS, {row['name']: row['expected'].get('count') for row in h7_rows},
                         'H7_NEW_SUITES_EXACT_CENSUS')
        self.assertEqual(H7_ADDED_COSTS, {name: added.get(name) for name in H7_ADDED_SUITES},
                         'H7_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        # V1/H1 (#543) are current-registry contracts too: same reason as H7,
        # they stay out of the frozen 321-suite replay.
        v1_rows = [row for row in rows if row['name'] in V1_ADDED_SUITES]
        self.assertEqual(len(V1_ADDED_SUITES), len(v1_rows), 'V1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(V1_ADDED_ORDERS, {row['name']: row['order'] for row in v1_rows},
                         'V1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(V1_ADDED_SUITES, set(added) & V1_ADDED_SUITES,
                         'V1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        h1_rows = [row for row in rows if row['name'] in H1_ADDED_SUITES]
        self.assertEqual(len(H1_ADDED_SUITES), len(h1_rows), 'H1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(H1_ADDED_ORDERS, {row['name']: row['order'] for row in h1_rows},
                         'H1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(H1_ADDED_SUITES, set(added) & H1_ADDED_SUITES,
                         'H1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        # R15-S2 (#576) is a current-registry contract like H7: its suites are
        # absent from the frozen 321-suite replay. cohorts['new'] in
        # test_workspace_historical_budget already accounts for them and runs
        # the strict receipt validator; these keep the exact identity/census/cost.
        r15_rows = [row for row in rows if row['name'] in R15_ADDED_SUITES]
        self.assertEqual(len(R15_ADDED_SUITES), len(r15_rows),
                         'R15_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(R15_ADDED_ORDERS,
                         {row['name']: row['order'] for row in r15_rows},
                         'R15_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(R15_ADDED_COUNTS,
                         {row['name']: row['expected'].get('count') for row in r15_rows},
                         'R15_NEW_SUITES_EXACT_CENSUS')
        self.assertEqual(R15_ADDED_COSTS,
                         {name: added.get(name) for name in R15_ADDED_SUITES},
                         'R15_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')

    def _assert_envelope_gate_every_ci_count(self):
        # NSN: the 20-minute envelope gate is not tied to six shards. Force a
        # scenario plan whose per-suite maxima overrun one shard: A and B are
        # complementary across scenarios, so pairing them balances every
        # observed run but their envelope is 1200 s. Every count from six up
        # (including CI_SHARD_COUNT) must replace it with an envelope plan
        # below 1050 s; frozen three/four-shard replays keep the given plan.
        marker = 'NSN_ENVELOPE_GATE_EVERY_CI_COUNT'
        usable_ms = (20 * 60 - 120 - 30) * 1000
        costs = {'gate-a': [600000, 1], 'gate-b': [1, 600000],
                 'gate-c': [360000, 360000], 'gate-d': [360000, 360000]}
        profiles = [{name: values[r] for name, values in costs.items()} for r in range(2)]
        suites = [SimpleNamespace(name=name) for name in sorted(costs)]
        def scenario_plan(parts, loads, costs_):
            forced = [{'gate-a', 'gate-b'}, {'gate-c', 'gate-d'}] + [set() for _ in parts[2:]]
            parts[:] = forced
            loads[:] = [[sum(costs_[n][r] for n in part) for r in range(2)] for part in forced]
        counts = sorted({3, 4, 6, 7, 8, native_shards.CI_SHARD_COUNT, 10, 12})
        for count in counts:
            with self.subTest(envelope_gate_count=count), \
                    mock.patch.object(native_shards, '_improve_scenarios', scenario_plan):
                owners = native_shards._scenario_owners(suites, count, profiles)
                loads = [sum(max(costs[n]) for n in owners if owners[n] == i) for i in range(count)]
                if count >= 6:
                    self.assertLess(max(loads), usable_ms, marker + ': %d shards' % count)
                else:
                    self.assertEqual(owners['gate-a'], owners['gate-b'],
                                     marker + ': frozen %d-shard replay' % count)

    def _assert_rejected_trial_capacity_and_ties(self):
        # Count actual scoring work, not runner seconds. Every shard is
        # balanced at [100, 100], while every cross-shard swap or two-for-one
        # exchange exceeds 100 in at least one scenario. Such a trial cannot
        # improve the descending score and must not sort its full score.
        for count in sorted({2, 4, 6, native_shards.CI_SHARD_COUNT}):
            parts = [{'s-%d-a' % i, 's-%d-b' % i} for i in range(count)]
            costs = {name: ([i + 1, 99 - i] if name.endswith('-a')
                            else [99 - i, i + 1])
                     for i, part in enumerate(parts) for name in part}
            loads = [[100, 100] for _ in parts]
            for method, kind in (('_swap_scenarios', 'SWAP'),
                                 ('_exchange_scenarios', 'EXCHANGE')):
                marker = 'R443_NATIVE_' + kind + '_REJECTED_TRIAL_CAPACITY'
                with self.subTest(method=method, capacity_parts=count):
                    wanted_parts, wanted_loads = [set(p) for p in parts], [p[:] for p in loads]
                    getattr(native_score_reference, method)(wanted_parts, wanted_loads, costs)
                    scalar_inputs = 0
                    def counted_sorted(values, *args, **kwargs):
                        nonlocal scalar_inputs
                        values = list(values)
                        if values and all(type(value) is int for value in values):
                            scalar_inputs += len(values)
                        return sorted(values, *args, **kwargs)
                    actual_parts, actual_loads = [set(p) for p in parts], [p[:] for p in loads]
                    with mock.patch.object(native_shards, 'sorted', counted_sorted, create=True):
                        getattr(native_shards, method)(actual_parts, actual_loads, costs)
                    self.assertEqual(actual_parts, wanted_parts, marker + ': owners')
                    self.assertEqual(actual_loads, wanted_loads, marker + ': loads')
                    # Only the initial pair scores remain; exchange also
                    # compares one initial complete score. No trial is accepted.
                    bound = (4 * (count * (count - 1) // 2) if kind == 'SWAP'
                             else 2 * count + 4 * count * (count - 1))
                    self.assertLessEqual(scalar_inputs, bound, marker)
        # Equal maxima are not grounds for rejection: lower score components
        # can still improve. Pin both the owners and every resulting load, and
        # independently compare the frozen full-score oracle. Using >= instead
        # of > for the early rejection leaves these candidates wrongly untouched.
        fixtures = (
            ('_swap_scenarios', 'SWAP',
             {'a': [1, 3], 'b': [5, 3], 'c': [1, 1], 'd': [3, 1]},
             [{'b', 'c'}, {'a', 'd'}], [[6, 4], [4, 4]]),
            ('_exchange_scenarios', 'EXCHANGE',
             {'a': [2, 1], 'b': [6, 6], 'c': [3, 3], 'd': [3, 1]},
             [{'a', 'c', 'd'}, {'b'}], [[8, 5], [6, 6]]),
        )
        for method, kind, costs, pinned_parts, pinned_loads in fixtures:
            marker = 'R443_NATIVE_' + kind + '_EQUAL_PEAK_REMAINS_ELIGIBLE'
            with self.subTest(method=method, equal_peak=True):
                parts = [{'a', 'b'}, {'c', 'd'}]
                loads = [[sum(costs[name][r] for name in part) for r in range(2)]
                         for part in parts]
                wanted_parts, wanted_loads = [set(p) for p in parts], [p[:] for p in loads]
                getattr(native_score_reference, method)(wanted_parts, wanted_loads, costs)
                self.assertEqual(wanted_parts, pinned_parts, marker + ': oracle owners')
                self.assertEqual(wanted_loads, pinned_loads, marker + ': oracle loads')
                actual_parts, actual_loads = [set(p) for p in parts], [p[:] for p in loads]
                getattr(native_shards, method)(actual_parts, actual_loads, costs)
                self.assertEqual(actual_parts, wanted_parts, marker + ': owners')
                self.assertEqual(actual_loads, wanted_loads, marker + ': loads')


    def test_partition_is_deterministic(self):
        suites = run_all.build_suites()
        first = partition_suites(suites, 3)
        second = partition_suites(suites, 3)
        self.assertEqual([[s.name for s in p] for p in first], [[s.name for s in p] for p in second])
        reverse = partition_suites(list(reversed(suites)), 3)
        self.assertEqual([set(s.name for s in p) for p in first], [set(s.name for s in p) for p in reverse])
        four = partition_suites(suites, 4)
        reverse = partition_suites(list(reversed(suites)), 4)
        self.assertEqual([set(s.name for s in p) for p in four], [set(s.name for s in p) for p in reverse])
        for part in four:
            self.assertEqual(part, [suite for suite in suites if suite in part])
        six = partition_suites(suites, 6)
        reverse = partition_suites(list(reversed(suites)), 6)
        self.assertEqual([set(s.name for s in p) for p in six], [set(s.name for s in p) for p in reverse])
        for part in six:
            self.assertEqual(part, [suite for suite in suites if suite in part])
        ci = partition_suites(suites, native_shards.CI_SHARD_COUNT)
        reverse = partition_suites(list(reversed(suites)), native_shards.CI_SHARD_COUNT)
        self.assertEqual([set(s.name for s in p) for p in ci], [set(s.name for s in p) for p in reverse])
        for part in ci:
            self.assertEqual(part, [suite for suite in suites if suite in part])

        self._assert_score_sweeps_match_full_reference()
        self._assert_plan_cache_isolation()

    def _assert_plan_cache_isolation(self):
        # NSN: the coverage proof shares scenario plans between child processes.
        # A stored plan may serve only the identical planner code and costs; a
        # withdrawn planner must recompute, and a forged entry is refused.
        marker = 'NSN_PLAN_CACHE_ISOLATION'
        rng = random.Random(592)
        suites = [SimpleNamespace(name='cache-%02d' % i) for i in range(24)]
        profiles = [{s.name: rng.randrange(1, 100) for s in suites} for _ in range(3)]
        fresh = {'hits': 0, 'misses': 0, 'bypass': 0, 'rejected': 0}
        with tempfile.TemporaryDirectory(prefix='native-plan-cache-') as temp, \
                mock.patch.object(native_shards, 'PLAN_CACHE_DIR', temp), \
                mock.patch.dict(native_shards.PLAN_CACHE_STATS, fresh):
            stats = native_shards.PLAN_CACHE_STATS
            with mock.patch.object(native_shards, 'PLAN_CACHE_DIR', None):
                direct = native_shards._scenario_owners(suites, 4, profiles)
            first = native_shards._scenario_owners(suites, 4, profiles)
            self.assertEqual(first, direct, marker + ': cached plan equals uncached plan')
            self.assertEqual((stats['hits'], stats['misses']), (0, 1), marker + ': first plan stored')
            self.assertEqual(native_shards._scenario_owners(suites, 4, profiles), first, marker)
            self.assertEqual(stats['hits'], 1, marker + ': identical input reused')
            # Withdrawn planner variants: a replaced function and an exec'd
            # source edit under the same name. Neither may read the stored plan.
            source = inspect.getsource(native_shards._swap_scenarios)
            anchor = 'if improved < current:'
            self.assertEqual(source.count(anchor), 1, marker)
            edited = {}
            exec(compile(source.replace(anchor, 'if improved > current:'), '<plan-cache>', 'exec'),
                 native_shards.__dict__, edited)
            for label, name, value in (
                    ('no improvement pass', '_improve_scenarios', lambda parts, loads, costs: None),
                    ('edited swap source', '_swap_scenarios', edited['_swap_scenarios'])):
                with mock.patch.object(native_shards, name, value):
                    withdrawn = native_shards._scenario_owners(suites, 4, profiles)
                    with mock.patch.object(native_shards, 'PLAN_CACHE_DIR', None):
                        uncached = native_shards._scenario_owners(suites, 4, profiles)
                self.assertEqual(stats['hits'], 1, marker + ': withdrawn planner read a stored plan (%s)' % label)
                self.assertEqual(withdrawn, uncached, marker + ': ' + label)
            self.assertNotEqual(uncached, first, marker + ': fixture distinguishes the edited planner')
            # Different costs, and a different count, are different keys.
            changed = [dict(profile, **{'cache-00': profile['cache-00'] + 1}) for profile in profiles]
            native_shards._scenario_owners(suites, 4, changed)
            native_shards._scenario_owners(suites, 5, profiles)
            self.assertEqual(stats['hits'], 1, marker + ': costs and count bind the key')
            # A Mock reachable from the planner cannot be fingerprinted: bypass.
            with mock.patch.object(native_shards, '_greedy_scenarios',
                                   mock.Mock(wraps=native_shards._greedy_scenarios)):
                native_shards._scenario_owners(suites, 4, profiles)
            self.assertEqual((stats['hits'], stats['bypass']), (1, 1), marker + ': opaque planner bypasses')
            # A stored plan that drops a suite is refused and recomputed.
            for path in Path(temp).glob('*.json'):
                path.write_text(json.dumps({'cache-00': 0}), encoding='utf-8')
            self.assertEqual(native_shards._scenario_owners(suites, 4, profiles), first, marker)
            self.assertGreaterEqual(stats['rejected'], 1, marker + ': forged plan refused')
            self._assert_plan_cache_binds_defaults_builtins_and_file(suites, profiles, stats, marker)
            self._assert_plan_cache_checks_content(suites, profiles, first, stats, temp, marker)
        self._assert_plan_cache_directory(marker)

    def _assert_plan_cache_binds_defaults_builtins_and_file(self, suites, profiles, stats, marker):
        # A changed default argument, a patched builtin and an edited planner
        # file are different planners: none may read the stored plan.
        # A set literal compiles to a frozenset constant whose iteration order
        # follows the per-process hash seed; equal constants must give one key
        # in every child process.
        code = compile("name in {'a', 'b'}", '<plan-cache-seed>', 'eval')
        digests = set()
        for const in (frozenset([-1, -2]), frozenset([-2, -1])):
            self.assertEqual(const, frozenset([-1, -2]), marker)
            digest = hashlib.sha256()
            native_shards._code_names(code.replace(co_consts=tuple(
                const if isinstance(c, frozenset) else c for c in code.co_consts)), digest, set())
            digests.add(digest.hexdigest())
        self.assertEqual(len(digests), 1, marker + ': key follows the hash seed')
        native_shards._scenario_owners(suites, 4, profiles)
        hits = stats['hits']
        self.assertEqual(native_shards._greedy_scenarios.__defaults__, ((),), marker)
        with mock.patch.object(native_shards._greedy_scenarios, '__defaults__', (('cache-03',),)):
            native_shards._scenario_owners(suites, 4, profiles)
        self.assertEqual(stats['hits'], hits, marker + ': changed default argument read a stored plan')
        original_max = builtins.max
        with mock.patch.object(builtins, 'max', lambda *args, **kwargs: original_max(*args, **kwargs)):
            native_shards._scenario_owners(suites, 4, profiles)
        self.assertEqual(stats['hits'], hits, marker + ': patched builtin read a stored plan')
        source = Path(native_shards.__file__).read_text(encoding='utf-8')
        anchor = 'def _greedy_scenarios(costs, count, colocated=()):'
        self.assertEqual(source.count(anchor), 1, marker)
        with tempfile.TemporaryDirectory(prefix='native-planner-copy-') as copy_dir:
            copy = Path(copy_dir) / 'native_shards.py'
            copy.write_text(source, encoding='utf-8', newline='\n')
            with mock.patch.object(native_shards, '_PLANNER_SOURCE', copy):
                native_shards._scenario_owners(suites, 4, profiles)
                native_shards._scenario_owners(suites, 4, profiles)
                self.assertEqual(stats['hits'], hits + 1, marker + ': identical planner file reused')
                # CRLF checkouts hash like LF checkouts.
                copy.write_bytes(source.replace('\n', '\r\n').encode('utf-8'))
                native_shards._scenario_owners(suites, 4, profiles)
                self.assertEqual(stats['hits'], hits + 2, marker + ': CRLF planner file reused')
                # An on-disk default edit, never loaded into memory, still misses.
                copy.write_text(source.replace(anchor, "def _greedy_scenarios(costs, count, colocated=('cache-03',)):"),
                                encoding='utf-8', newline='\n')
                native_shards._scenario_owners(suites, 4, profiles)
                self.assertEqual(stats['hits'], hits + 2, marker + ': edited planner file read a stored plan')

    def _assert_plan_cache_checks_content(self, suites, profiles, first, stats, temp, marker):
        # A well-formed file must also be a valid plan for exactly this input:
        # every suite once, `count` parts, each recorded part load equal to its
        # members' cost sum, and the recorded peak equal to their maximum.
        costs = {s.name: [p[s.name] for p in profiles] for s in suites}
        native_shards._scenario_owners(suites, 4, profiles)
        path = Path(temp) / (native_shards._plan_cache_key(costs, 4) + '.json')
        genuine = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(genuine['owners'], first, marker)
        loads = [[sum(costs[n][r] for n, i in first.items() if i == part) for r in range(3)]
                 for part in range(4)]
        self.assertEqual((genuine['count'], genuine['loads'], genuine['peak']),
                         (4, loads, max(map(max, loads))), marker + ': stored plan records its loads')
        moved = dict(first, **{'cache-00': (first['cache-00'] + 1) % 4})
        duplicate = json.dumps(genuine)
        index = duplicate.index('"cache-00": ')
        duplicate = duplicate[:index] + '"cache-00": %d, ' % moved['cache-00'] + duplicate[index:]
        forgeries = (
            ('suite moved to another part', json.dumps(dict(genuine, owners=moved))),
            ('peak rewritten', json.dumps(dict(genuine, peak=genuine['peak'] - 1))),
            ('part load rewritten', json.dumps(dict(genuine, loads=[[ms + 1 for ms in load]
                                                                    for load in genuine['loads']]))),
            ('wrong count', json.dumps(dict(genuine, count=5, loads=genuine['loads'] + [[0, 0, 0]]))),
            ('suite listed twice', duplicate),
            ('suite missing', json.dumps(dict(genuine, owners={n: i for n, i in first.items()
                                                               if n != 'cache-00'}))),
        )
        for label, text in forgeries:
            path.write_text(text, encoding='utf-8')
            hits, rejected = stats['hits'], stats['rejected']
            self.assertEqual(native_shards._scenario_owners(suites, 4, profiles), first, marker + ': ' + label)
            self.assertEqual((stats['hits'], stats['rejected']), (hits, rejected + 1),
                             marker + ': forged plan accepted (%s)' % label)
        # The genuine file, rewritten by the recompute, is accepted again.
        hits = stats['hits']
        native_shards._scenario_owners(suites, 4, profiles)
        self.assertEqual(stats['hits'], hits + 1, marker + ': genuine plan reused')

    def _assert_plan_cache_directory(self, marker):
        # The proof empties its cache at the start and keeps it out of the
        # uploaded native-complete-coverage artifact.
        import native_sharding_mutation_check as proof
        workflow = (Path(__file__).parent.parent / '.github/workflows/integration-tests.yml').read_text(
            encoding='utf-8')
        complete = BrowserPathScopeWiring._job(workflow, 'native-complete')
        self.assertIn("\n        run: python3 -B tests/native_sharding_mutation_check.py "
                      "--output '${{ runner.temp }}/native-sharding-proof'\n", complete, marker)
        upload = re.search(r'^          name: native-complete-coverage\n          path: \|\n((?:            \S.*\n)+)',
                           complete, re.M)
        self.assertIsNotNone(upload, marker + ': coverage upload paths')
        with tempfile.TemporaryDirectory(prefix='native-runner-temp-') as runner_temp:
            output = Path(runner_temp) / 'native-sharding-proof'
            cache = proof.plan_cache_dir(output)
            try:
                (cache / 'stale.json').write_text('{}', encoding='utf-8')
                self.assertEqual(proof.plan_cache_dir(output), cache, marker)
                self.assertEqual(sorted(cache.iterdir()), [], marker + ': stale plan cache survived')
                for line in (line.strip() for line in upload[1].splitlines()):
                    uploaded = Path(line.replace('${{ runner.temp }}', runner_temp)).resolve()
                    self.assertFalse(cache.resolve().is_relative_to(uploaded),
                                     marker + ': plan cache inside uploaded ' + line)
            finally:
                shutil.rmtree(cache, ignore_errors=True)
        main = inspect.getsource(proof.main)
        for wiring in ('cache = plan_cache_dir(args.output)',
                       'atexit.register(shutil.rmtree, cache, ignore_errors=True)',
                       'NATIVE_PLAN_CACHE=str(cache)'):
            self.assertIn(wiring, main, marker + ': proof wiring')
        # Production sharding never reads a stored plan: only the proof sets
        # the directory, and its default stays None.
        root = Path(__file__).resolve().parent.parent
        self.assertIn('\nPLAN_CACHE_DIR = None\n', Path(native_shards.__file__).read_text(encoding='utf-8'),
                      marker + ': production default')
        proof_files = {'native_sharding_mutation_check.py', 'test_unittest_runner.py'}
        for path in sorted([*root.glob('tests/*.py'), *root.glob('tests/suites.d/*'),
                            *root.glob('.github/workflows/*.yml'), *root.glob('.github/scripts/*.py')]):
            if path.name in proof_files or not path.is_file():
                continue
            text = path.read_text(encoding='utf-8')
            self.assertFalse('NATIVE_PLAN_CACHE' in text, marker + ': production reads plan cache: ' + path.name)
            if path.name != 'native_shards.py':
                self.assertFalse('PLAN_CACHE_DIR' in text, marker + ': production sets plan cache: ' + path.name)

    def _assert_score_sweeps_match_full_reference(self):
        # Compare the complete resulting partitions and load vectors with the
        # pre-optimization implementation, including ties and varied scenarios.
        randomizer = random.Random(379)
        sweeps = (('_swap_scenarios', 'R379_NATIVE_SWAP_LOCAL_SCORE'),
                  ('_exchange_scenarios', 'R379_NATIVE_EXCHANGE_LOCAL_SCORE'))
        for count in sorted({2, 3, 4, 6, native_shards.CI_SHARD_COUNT, 12}):
            for scenarios in (1, 2, 4):
                for case in range(4):
                    parts, costs = [], {}
                    for part in range(count):
                        names = {'s-%02d-%02d' % (part, n)
                                 for n in range(1 + randomizer.randrange(4))}
                        parts.append(names)
                        for name in sorted(names):
                            costs[name] = [randomizer.randrange(1, 10)
                                           for _ in range(scenarios)]
                    loads = [[sum(costs[name][r] for name in part)
                              for r in range(scenarios)] for part in parts]
                    for method, marker in sweeps:
                        with self.subTest(method=method, parts=count,
                                          scenarios=scenarios, case=case):
                            wanted_parts, wanted_loads = [set(p) for p in parts], [p[:] for p in loads]
                            actual_parts, actual_loads = [set(p) for p in parts], [p[:] for p in loads]
                            getattr(native_score_reference, method)(wanted_parts, wanted_loads, costs)
                            getattr(native_shards, method)(actual_parts, actual_loads, costs)
                            self.assertEqual(actual_parts, wanted_parts, marker + ': owners/tie order')
                            self.assertEqual(actual_loads, wanted_loads, marker + ': load vectors')
        # On an already balanced fixture every trial is rejected. Sorting
        # unchanged shards once per trial adds a needless factor of shard count.
        # Count scalar score inputs, not wall time, so a slow runner cannot mask
        # or invent this complexity regression. Suite-name sorting is excluded.
        count, members, scenarios = 12, 4, 4
        parts = [{'s-%02d-%02d' % (part, n) for n in range(members)}
                 for part in range(count)]
        costs = {name: [1] * scenarios for part in parts for name in part}
        loads = [[members] * scenarios for _ in parts]
        for method, marker in sweeps:
            with self.subTest(method=method, complexity='balanced-rejected-trials'):
                scalar_inputs = 0
                def counted_sorted(values, *args, **kwargs):
                    nonlocal scalar_inputs
                    values = list(values)
                    if values and all(type(value) is int for value in values):
                        scalar_inputs += len(values)
                    return sorted(values, *args, **kwargs)
                actual_parts, actual_loads = [set(p) for p in parts], [p[:] for p in loads]
                with mock.patch.object(native_shards, 'sorted', counted_sorted, create=True):
                    getattr(native_shards, method)(actual_parts, actual_loads, costs)
                self.assertEqual(actual_parts, parts, marker + ': no change on ties')
                self.assertEqual(actual_loads, loads, marker + ': no change on ties')
                if method == '_swap_scenarios':
                    pairs = count * (count - 1) // 2
                    trials = pairs * members * members
                else:
                    pairs = count * (count - 1)
                    trials = pairs * (members * (members - 1) // 2) * members
                bound = count * scenarios + 2 * scenarios * (pairs + trials)
                self.assertLessEqual(scalar_inputs, bound, marker + ': unaffected score work')

    def test_profile_balances_measured_work(self):
        suites = run_all.build_suites()
        # Keep even max(weights.values()) at the historical 129900ms bound;
        # R12's 300000ms costs belong only to the current six-shard proof.
        # R386: later fragment-only suites are likewise outside this replay.
        # Merge (R03 × main): R03's four suites are likewise outside this history
        # (they are in later_added, exactly as main excludes them by name).
        pre_r12_known = R380_ADDED_SUITES | R379_ADDED_SUITES | R396_ADDED_SUITES | R17_ADDED_SUITES
        # One strict registry read for this test. The checkout does not change
        # while it runs, so the reads that used to follow (here twice, then
        # inside timing_weights(), measured_profiles() and the CI plan) each
        # re-validated the same bytes and returned an equal mapping. Those
        # callers now receive a copy of this one; they still read and validate
        # native_shard_timings.json themselves.
        added = native_shards.added_suite_costs()
        def same_registry_costs():
            return mock.patch.object(native_shards, 'added_suite_costs',
                                     side_effect=lambda: dict(added))
        later_added = set(added) - pre_r12_known
        with same_registry_costs():
            weights = {name: ms for name, ms in timing_weights().items()
                       if name not in later_added}
        self.assertEqual(129900, max(weights.values()), 'R12_HISTORICAL_BALANCE_BOUND_UNCHANGED')
        # Keep the historical 224-row and supplemental relative-weight checks.
        # Freeze the original two-run/three-shard regression and its two
        # mutation proofs. It is historical coverage, not the current CI plan.
        # Each positive cohort is fixed by its original catalog/contract.
        # Later verified additions never require edits to another cohort.
        retained_added = set(added)
        legacy_added = {row['name']: row['planning_upper_ms'] for row in json.loads(
            native_shards.ADDED_EVIDENCE.read_text(encoding='utf-8'))['observations']}
        self.assertEqual(R380_ADDED_SUITES, set(legacy_added),
                         'R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual({'py:test_panel_fill_grid_source': 65000,
                          'node:panel_fill_grid_read_compat': 2000},
                         {name: added.get(name) for name in legacy_added},
                         'R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R380_ADDED_SUITES, retained_added & R380_ADDED_SUITES,
                         'R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R379_ADDED_SUITES, retained_added & R379_ADDED_SUITES,
                         'R379_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R396_ADDED_SUITES, retained_added & R396_ADDED_SUITES,
                         'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R17_ADDED_SUITES, retained_added & R17_ADDED_SUITES,
                         'R17_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R12_ADDED_SUITES, retained_added & R12_ADDED_SUITES,
                         'R12_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(PF4A_ADDED_SUITES, retained_added & PF4A_ADDED_SUITES,
                         'PF4A_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(R03_ADDED_SUITES, retained_added & R03_ADDED_SUITES,
                         'R03_NEW_SUITES_HAVE_SOURCE_BOUND_WORKSPACE_RECEIPTS')
        self.assertEqual(
            Z2_ADDED_SUITES,
            retained_added & Z2_ADDED_SUITES,
            'Z2_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        self.assertEqual(
            W7_ADDED_SUITES,
            retained_added & W7_ADDED_SUITES,
            'W7_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        with same_registry_costs():
            profiles = native_shards.measured_profiles()
        historical_names = set(profiles[0]) - set(added)
        self.assertEqual({s.name for s in suites}, historical_names | set(added),
                         'R348_MEASURED_PROFILE_COVERS_REGISTRY')
        self.assertEqual(315, len(historical_names),
                         'R348_HISTORICAL_315_UNCHANGED')
        # Main's historical 317-suite proof retains its original universe.
        # R379's 318-suite and R396's 321-suite proofs have independent
        # tests below; R17's four suites are likewise outside main's history.
        # The live six-shard proof covers all suites, including R12's seven
        # and PF-4A's two plus R03's four; no new source belongs to historical replays.
        main_history = [s for s in suites if s.name in historical_names | R380_ADDED_SUITES]
        self.assertEqual(historical_names | R380_ADDED_SUITES,
                         {s.name for s in main_history}, 'R380_HISTORICAL_317_REGISTRY')
        self.assertEqual(317, len(main_history), 'R380_HISTORICAL_317_UNCHANGED')
        # The retired three-shard relative-weight guard retains the exact
        # pre-R12/PF-4A registry. Current capacity below covers all suites on six
        # shards with the receipt-backed R12 planning costs, never 1000ms guesses.
        pre_r12_suites = [s for s in suites
                          if s.name in historical_names | (retained_added & pre_r12_known)]
        self.assertEqual(328, len(pre_r12_suites), 'R12_PREVIOUS_328_REGISTRY_RETAINED')
        # R03's base main (fa83e6ad) universe is the 324 suites before R03,
        # #427's R396 four, R12 and PF-4A; preserve that exact scope as well.
        prior_suites = [s for s in suites if s.name in historical_names
                        | (retained_added & (R380_ADDED_SUITES | R379_ADDED_SUITES | R17_ADDED_SUITES))]
        self.assertEqual(len(prior_suites), 324, 'R03_PRIOR_324_REGISTRY_UNCHANGED')
        parts = partition_suites(pre_r12_suites, 3, weights)
        self.assertEqual(Counter(s.name for part in parts for s in part),
                         Counter(s.name for s in pre_r12_suites), 'R03_HISTORICAL_WEIGHT_UNIVERSE')
        loads = [sum(weights.get(s.name, 1000) for s in part) for part in parts]
        self.assertLess(max(loads), 600000, '固定main實測配置應低於每片10分鐘，留建置與新套件餘量')
        self.assertLessEqual(max(loads)-min(loads), max(weights.values()))
        with mock.patch.object(native_shards, 'measured_profiles', return_value=profiles[:2]):
            current_parts = partition_suites(main_history, 3)
        owners = {s.name: i for i, part in enumerate(current_parts) for s in part}
        self.assertNotEqual(owners['py:test_geo261_timber_capacity_host'],
                            owners['py:test_axiom_reader'], 'R348_SHARD_H7_READER_SEPARATION')
        profile = json.loads((Path(__file__).parent / 'native_shard_timings.json').read_text(encoding='utf-8'))
        current_weights = dict(weights)
        current_weights.update({name: row['planning_weight_ms']
                                for name, row in profile.get('supplemental', {}).items()})
        historical_parts = partition_suites(pre_r12_suites, 3, current_weights)
        self.assertEqual(Counter(s.name for part in historical_parts for s in part),
                         Counter(s.name for s in pre_r12_suites), 'R03_HISTORICAL_WEIGHT_UNIVERSE')
        current_loads = [sum(current_weights.get(s.name, 1000) for s in p) for p in historical_parts]
        self.assertLess(max(current_loads), 650000, 'R348_SHARD_SUPPLEMENTAL_PROFILE_CEILING')
        # Preserve both original measurements and the original 100s + 30s
        # historical assertion; append the failed d7515daf run without relabeling.
        runs = profile['measured_runs']
        self.assertEqual([r['source_run'].rsplit('/', 1)[-1] for r in runs[:3]],
                         ['43162989157', '43150038015', '43177620127'],
                         'R348_RETAINED_MEASURED_EVIDENCE')
        retained = json.dumps(runs[:2], sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        self.assertEqual(hashlib.sha256(retained).hexdigest(),
                         'd62190050069eb18657d8444421d763396b253ebf226dba3e81894a4d9e88e39',
                         'R348_RETAINED_MEASURED_EVIDENCE')
        latest = json.dumps(runs[2], sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        self.assertEqual(hashlib.sha256(latest).hexdigest(),
                         '7a232306cd33de36c7a7bf4e729e3338261cfca2d07112e8be26d771557c5963',
                         'R348_RETAINED_MEASURED_EVIDENCE')
        self.assertEqual(len(runs), 4, 'R378_RETAINED_MEASURED_EVIDENCE')
        newest = json.dumps(runs[3], sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        self.assertEqual(hashlib.sha256(newest).hexdigest(),
                         '0152b8cb82ddb720670243c7c5f468a64a719cc4b7d6b34807d57eb20f28e5e2',
                         'R378_RETAINED_MEASURED_EVIDENCE')
        for run in runs:
            with self.subTest(source_run=run['source_run']):
                measured = {name: ms for shard in run['shards']
                            for name, ms in shard['timings_ms'].items()}
                self.assertEqual(sum(len(s['timings_ms']) for s in run['shards']), len(measured))
                self.assertEqual(len(measured), run['suite_count'])
                self.assertEqual(set(measured), historical_names,
                                 'R348_HISTORICAL_MEASURED_REGISTRY_EXACT')
                self.assertFalse(set(measured) & set(added),
                                 'R380_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & R379_ADDED_SUITES,
                                 'R379_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & R396_ADDED_SUITES,
                                 'R396_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & R17_ADDED_SUITES,
                                 'R17_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & R12_ADDED_SUITES,
                                 'R12_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & PF4A_ADDED_SUITES,
                                 'PF4A_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertFalse(set(measured) & R03_ADDED_SUITES,
                                 'R03_NEW_SUITES_NOT_FORGED_IN_OLD_RUNS')
                self.assertEqual(set(measured) | set(added), {s.name for s in suites},
                                 'R348_MEASURED_PROFILE_COVERS_REGISTRY')
                if run in runs[:2]:
                    combined = {**measured, **added}
                    replay = [sum(combined[s.name] for s in part) for part in current_parts]
                    self.assertLess(max(replay) + 100000 + 30000, 1200000,
                                    'R348_MEASURED_RECEIPT_BUDGET')
        # Retain the original three-scenario/four-shard proof and its named
        # mutants against the frozen workflow. Do not present it as current CI.
        _, _, old_matrix = self._native_workflow(
            HISTORICAL_FOUR_NATIVE_WORKFLOW, 'R348_FOUR_NATIVE_WORKFLOW')
        with mock.patch.object(native_shards, 'measured_profiles', return_value=profiles[:3]):
            four = partition_suites(main_history, len(old_matrix))
        for measured in profiles[:3]:
            replay = [sum(measured[s.name] for s in part) for part in four]
            self.assertLess(max(replay) + 120000 + 30000, 1200000,
                            'R348_MEASURED_RECEIPT_BUDGET: four-shard observed run')
        envelope = {s.name: max(measured[s.name] for measured in profiles[:3]) for s in main_history}
        replay = [sum(envelope[s.name] for s in part) for part in four]
        self.assertLess(max(replay) + 120000 + 30000, 1200000,
                        'R348_MEASURED_RECEIPT_BUDGET: per-suite maximum across all runs')
        self._assert_four_native_workflow()
        self._assert_six_native_workflow()
        # The current plan uses every scenario plus independent R379/R380/R396 upper
        # bounds. Keep R378's strict 1200s ceiling, 120s overhead and 30s margin;
        # NSN applies them at the live workflow's CI_SHARD_COUNT shards.
        _, _, matrix = self._native_workflow()
        self.assertEqual(len(matrix), native_shards.CI_SHARD_COUNT, 'NSN_CI_NATIVE_WORKFLOW')
        self._assert_ci_measured_budget(suites, profiles, len(matrix))
        self._assert_ci_native_workflow()

    def _assert_ci_measured_budget(self, suites, profiles, count):
        # Same rule as R378's six-shard proof; only the shard count follows CI.
        # Kept separate so a supplied cost set can be replayed at any count.
        # `profiles` is the caller's measured_profiles() of this same checkout;
        # plan from it instead of reading the registry once more.
        with mock.patch.object(native_shards, 'measured_profiles',
                               return_value=[dict(profile) for profile in profiles]):
            plan = partition_suites(suites, count)
        for measured in profiles:
            replay = [sum(measured[s.name] for s in part) for part in plan]
            self.assertLess(max(replay) + 120000 + 30000, 1200000,
                            'R378_MEASURED_RECEIPT_BUDGET NSN_CI_MEASURED_RECEIPT_BUDGET: '
                            '%d-shard observed run' % count)
        envelope = {s.name: max(measured[s.name] for measured in profiles) for s in suites}
        replay = [sum(envelope[s.name] for s in part) for part in plan]
        self.assertLess(max(replay) + 120000 + 30000, 1200000,
                        'R378_MEASURED_RECEIPT_BUDGET NSN_CI_MEASURED_RECEIPT_BUDGET: '
                        '%d-shard per-suite maximum across all runs' % count)

    def test_r14_historical_budget(self):
        # Preserve R379's original 318-suite regression independently of the
        # current six-shard plan and main's R380 history. Every assertion is
        # executed here; the dedicated target avoids recomputing this proof
        # for unrelated main mutants, without sharing any 0/1/0 result.
        profiles = native_shards.measured_profiles()
        added = native_shards.added_suite_costs()
        self.assertEqual(R379_ADDED_SUITES,
                         set(added) & R379_ADDED_SUITES,
                         'R379_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        historical_names = set(profiles[0]) - set(added)
        self.assertEqual(315, len(historical_names), 'R348_HISTORICAL_315_UNCHANGED')
        selected_names = historical_names | R379_ADDED_SUITES
        suites = [s for s in run_all.build_suites() if s.name in selected_names]
        self.assertEqual(selected_names, {s.name for s in suites}, 'R379_HISTORICAL_318_REGISTRY')
        self.assertEqual(len(suites), 318, 'R379_HISTORICAL_318_REGISTRY')
        with mock.patch.object(native_shards, 'measured_profiles', return_value=profiles[:2]):
            three = partition_suites(suites, 3)
        owners = {s.name: i for i, part in enumerate(three) for s in part}
        self.assertNotEqual(owners['py:test_geo261_timber_capacity_host'],
                            owners['py:test_axiom_reader'], 'R348_SHARD_H7_READER_SEPARATION')
        for measured in profiles[:2]:
            with self.subTest(scenario=profiles.index(measured)):
                replay = [sum(measured[s.name] for s in part) for part in three]
                self.assertLess(max(replay) + 100000 + 30000, 1200000,
                                'R348_MEASURED_RECEIPT_BUDGET: R379 historical three-shard run')
        _, _, matrix = self._native_workflow(
            HISTORICAL_FOUR_NATIVE_WORKFLOW, 'R348_FOUR_NATIVE_WORKFLOW')
        with mock.patch.object(native_shards, 'measured_profiles', return_value=profiles[:3]):
            four = partition_suites(suites, len(matrix))
        for measured in profiles[:3]:
            replay = [sum(measured[s.name] for s in part) for part in four]
            self.assertLess(max(replay) + 120000 + 30000, 1200000,
                            'R348_MEASURED_RECEIPT_BUDGET: R379 historical four-shard run')
        envelope = {s.name: max(measured[s.name] for measured in profiles[:3]) for s in suites}
        replay = [sum(envelope[s.name] for s in part) for part in four]
        self.assertLess(max(replay) + 120000 + 30000, 1200000,
                        'R348_MEASURED_RECEIPT_BUDGET: R379 historical per-suite envelope')
        self._assert_four_native_workflow()

    def test_added_suite_provenance_rejects_named_mutations(self):
        r14_path = Path(__file__).with_name('native_shard_added_evidence_r14.json')
        self.assertTrue(r14_path.is_file(), 'R379_INDEPENDENT_SOURCE_FILE_REQUIRED')
        self.assertEqual(native_shards.ADDED_R14_EVIDENCE, r14_path)
        sources = (
            ('R380', 'ADDED_EVIDENCE', (0, 61900), (0, 12)),
            ('R379', 'ADDED_R14_EVIDENCE', (1, 4900), (2, 9)),
        )
        for label, attribute, understated, failed in sources:
            path = getattr(native_shards, attribute)
            original = json.loads(path.read_text(encoding='utf-8'))
            for mutation in ('duplicate', 'missing-job', 'understated-upper',
                             'unverified-source', 'failed-suite'):
                with self.subTest(source=label, mutation=mutation):
                    mutant = json.loads(json.dumps(original))
                    if mutation == 'duplicate':
                        mutant['observations'].append(dict(mutant['observations'][0]))
                    elif mutation == 'missing-job':
                        mutant['observations'][0]['source_job'] = ''
                    elif mutation == 'understated-upper':
                        mutant['observations'][understated[0]]['planning_upper_ms'] = understated[1]
                    elif mutation == 'unverified-source':
                        mutant['source_run'] = 'unverified'
                    else:
                        mutant['observations'][failed[0]]['passed'] = failed[1]
                    with tempfile.TemporaryDirectory(prefix='native-added-mutation-') as directory:
                        test_path = Path(directory) / 'added.json'
                        test_path.write_text(json.dumps(mutant), encoding='utf-8')
                        with mock.patch.object(native_shards, attribute, test_path):
                            with self.assertRaises(ValueError, msg=label + '_ADDED_SUITE_MUTATION_' + mutation):
                                native_shards.added_suite_costs()
        with tempfile.TemporaryDirectory(prefix='native-added-cross-source-') as directory:
            duplicate = Path(directory) / 'duplicate.json'
            duplicate.write_bytes(native_shards.ADDED_EVIDENCE.read_bytes())
            with mock.patch.object(native_shards, 'ADDED_R14_EVIDENCE', duplicate):
                with self.assertRaises(ValueError, msg='R379_ADDED_SUITE_MUTATION_cross-source-duplicate'):
                    native_shards.added_suite_costs()
        bounds = native_shards.added_suite_costs()
        self.assertEqual({'py:test_panel_fill_grid_source': 65000,
                          'node:panel_fill_grid_read_compat': 2000},
                         {name: bounds.get(name) for name in R380_ADDED_SUITES},
                         'R380_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        self.assertEqual({'node:r14_app': 2000, 'node:r14_host': 7000,
                          'py:test_r14_browser_receipt': 2000},
                         {name: bounds.get(name) for name in R379_ADDED_SUITES},
                         'R379_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        self.assertEqual(R379_ADDED_SUITES | R380_ADDED_SUITES | R396_ADDED_SUITES | R17_ADDED_SUITES | R12_ADDED_SUITES | PF4A_ADDED_SUITES | R03_ADDED_SUITES,
                         set(bounds) & (R379_ADDED_SUITES | R380_ADDED_SUITES | R396_ADDED_SUITES | R17_ADDED_SUITES | R12_ADDED_SUITES | PF4A_ADDED_SUITES | R03_ADDED_SUITES),
                         'R379_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        # R17 (PR #419) is a third independent /1 source. It passes the same
        # field, provenance, all-passed and margin checks, and must not repeat a
        # suite already supplied by R380 or R379.
        r17_path = Path(__file__).with_name('native_shard_added_evidence_r17.json')
        self.assertTrue(r17_path.is_file(), 'R17_INDEPENDENT_SOURCE_FILE_REQUIRED')
        self.assertEqual(native_shards.ADDED_R17_EVIDENCE, r17_path)
        original = json.loads(r17_path.read_text(encoding='utf-8'))
        for mutation in ('duplicate', 'missing-job', 'understated-upper',
                         'unverified-source', 'failed-suite'):
            with self.subTest(source='R17', mutation=mutation):
                mutant = json.loads(json.dumps(original))
                if mutation == 'duplicate':
                    mutant['observations'].append(dict(mutant['observations'][0]))
                elif mutation == 'missing-job':
                    mutant['observations'][0]['source_job'] = ''
                elif mutation == 'understated-upper':
                    mutant['observations'][0]['planning_upper_ms'] = 4600
                elif mutation == 'unverified-source':
                    mutant['source_run'] = 'unverified'
                else:
                    mutant['observations'][0]['passed'] = 18
                with tempfile.TemporaryDirectory(prefix='native-added-mutation-') as directory:
                    test_path = Path(directory) / 'added.json'
                    test_path.write_text(json.dumps(mutant), encoding='utf-8')
                    with mock.patch.object(native_shards, 'ADDED_R17_EVIDENCE', test_path):
                        with self.assertRaises(ValueError, msg='R17_ADDED_SUITE_MUTATION_' + mutation):
                            native_shards.added_suite_costs()
        for attribute in ('ADDED_EVIDENCE', 'ADDED_R14_EVIDENCE'):
            with tempfile.TemporaryDirectory(prefix='native-added-cross-source-') as directory:
                duplicate = Path(directory) / 'duplicate.json'
                duplicate.write_bytes(getattr(native_shards, attribute).read_bytes())
                with mock.patch.object(native_shards, 'ADDED_R17_EVIDENCE', duplicate):
                    with self.assertRaises(ValueError,
                                           msg='R17_ADDED_SUITE_MUTATION_cross-source-duplicate ' + attribute):
                        native_shards.added_suite_costs()
        self.assertEqual({'py:test_boundary_pair_host': 7000, 'node:boundary_pair_ui': 2000,
                          'node:boundary_pair_project': 2000, 'node:boundary_pair_browser_scope': 2000},
                         {name: bounds.get(name) for name in R17_ADDED_SUITES},
                         'R17_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        # PF-4A (PR #429) is a fourth independent /1 source, from the first
        # exact-head CI run whose two new suites passed but were unregistered.
        # Same field, provenance, all-passed and margin checks; no repeats.
        pf4a_path = Path(__file__).with_name('native_shard_added_evidence_pf4a.json')
        self.assertTrue(pf4a_path.is_file(), 'PF4A_INDEPENDENT_SOURCE_FILE_REQUIRED')
        self.assertEqual(native_shards.ADDED_PF4A_EVIDENCE, pf4a_path)
        original = json.loads(pf4a_path.read_text(encoding='utf-8'))
        self.assertEqual((original['source_run'], original['source_head'], original['source_checkout']),
                         ('https://github.com/ZhiQiYang/geometry-axiom/actions/runs/44014636612',
                          'ba9d4fa3424a947ffd2fc6a8904029c497f76a6e',
                          'd7c314b2bd9f37be14fe630fc2da09fcdf3b4443'), 'PF4A_SOURCE_IDENTITY')
        self.assertEqual({row['name']: (row['source_job'].rsplit('/', 1)[-1], row['discovered'],
                                        row['passed'], row['seconds_rounded'])
                          for row in original['observations']},
                         {'py:test_panel_fill_grid_transaction': ('133809508770', 13, 13, 6.4),
                          'node:panel_fill_grid_ui': ('133809508659', 13, 13, 0.1)},
                         'PF4A_SOURCE_OBSERVATIONS')
        for mutation in ('duplicate', 'missing-job', 'understated-upper',
                         'unverified-source', 'failed-suite', 'missing-suite'):
            with self.subTest(source='PF4A', mutation=mutation):
                mutant = json.loads(json.dumps(original))
                if mutation == 'duplicate':
                    mutant['observations'].append(dict(mutant['observations'][0]))
                elif mutation == 'missing-job':
                    mutant['observations'][0]['source_job'] = ''
                elif mutation == 'understated-upper':
                    mutant['observations'][0]['planning_upper_ms'] = 6400
                elif mutation == 'unverified-source':
                    mutant['source_run'] = 'unverified'
                elif mutation == 'failed-suite':
                    mutant['observations'][0]['passed'] = 12
                else:
                    mutant['observations'] = []
                with tempfile.TemporaryDirectory(prefix='native-added-mutation-') as directory:
                    test_path = Path(directory) / 'added.json'
                    test_path.write_text(json.dumps(mutant), encoding='utf-8')
                    with mock.patch.object(native_shards, 'ADDED_PF4A_EVIDENCE', test_path):
                        with self.assertRaises(ValueError, msg='PF4A_ADDED_SUITE_MUTATION_' + mutation):
                            native_shards.added_suite_costs()
        for attribute in ('ADDED_EVIDENCE', 'ADDED_R14_EVIDENCE', 'ADDED_R17_EVIDENCE'):
            with tempfile.TemporaryDirectory(prefix='native-added-cross-source-') as directory:
                duplicate = Path(directory) / 'duplicate.json'
                duplicate.write_bytes(getattr(native_shards, attribute).read_bytes())
                with mock.patch.object(native_shards, 'ADDED_PF4A_EVIDENCE', duplicate):
                    with self.assertRaises(ValueError,
                                           msg='PF4A_ADDED_SUITE_MUTATION_cross-source-duplicate ' + attribute):
                        native_shards.added_suite_costs()
        # Keep the PF-4A schema valid: a receipt-format file would be rejected
        # before the cross-source guard, so merely swapping file paths is not proof.
        mutant = json.loads(json.dumps(original))
        mutant['observations'][0]['name'] = 'py:test_space_profile_runs'
        with tempfile.TemporaryDirectory(prefix='native-pf4a-r12-duplicate-') as directory:
            changed = Path(directory) / pf4a_path.name
            changed.write_text(json.dumps(mutant), encoding='utf-8')
            with mock.patch.object(native_shards, 'ADDED_PF4A_EVIDENCE', changed):
                self.assertEqual(native_shards.added_pf4a_suite_costs()['py:test_space_profile_runs'],
                                 mutant['observations'][0]['planning_upper_ms'],
                                 'PF4A_R12_DUPLICATE_FIXTURE_VALID')
                self.assertIn('py:test_space_profile_runs', native_shards.added_r12_suite_costs(),
                              'PF4A_R12_DUPLICATE_FIXTURE_VALID')
                with self.assertRaisesRegex(ValueError, 'PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES',
                                            msg='PF4A_ADDED_SUITE_MUTATION_cross-r12-duplicate'):
                    native_shards.added_suite_costs()
        self.assertEqual({'py:test_panel_fill_grid_transaction': 10000, 'node:panel_fill_grid_ui': 2000},
                         {name: bounds.get(name) for name in PF4A_ADDED_SUITES},
                         'PF4A_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        # Each independent source must actually change the digest that six
        # shard receipts bind; check R14 first, then R17, then the exact bytes.
        digest = native_shards.profile_digest()
        # The registry part of the digest is the test's own strict read, the
        # one the exact-bytes check at the end has always used. Each changed
        # copy below alters one legacy source and no registry byte, so its
        # profile_digest() re-read the whole registry to get this same value;
        # hand it over instead. With the registry part held equal, the digest
        # can differ only through the one changed source.
        registry_digest = (native_registry.source_digest(run_all.ROOT)
                           if native_registry.active(run_all.ROOT) else None)
        for attribute, path, marker in (('ADDED_R14_EVIDENCE', r14_path, 'R379_PROFILE_DIGEST_BINDS_R14_SOURCE'),
                                        ('ADDED_R17_EVIDENCE', r17_path, 'R17_PROFILE_DIGEST_BINDS_R17_SOURCE'),
                                        ('ADDED_PF4A_EVIDENCE', pf4a_path, 'PF4A_PROFILE_DIGEST_BINDS_PF4A_SOURCE')):
            with tempfile.TemporaryDirectory(prefix='native-digest-source-') as directory:
                changed = Path(directory) / path.name
                changed.write_bytes(path.read_bytes() + b' ')
                with mock.patch.object(native_shards, attribute, changed), \
                        mock.patch.object(native_registry, 'source_digest', return_value=registry_digest):
                    self.assertNotEqual(native_shards.profile_digest(), digest, marker)
        source_bytes = [path.read_bytes().replace(b'\r\n', b'\n') for path in
                        (native_shards.TIMINGS, native_shards.ADDED_EVIDENCE,
                         r14_path, native_shards.ADDED_RECEIPTS, r17_path,
                         native_shards.ADDED_R12_RECEIPTS, pf4a_path)]
        source_bytes.append(native_shards.native_shard_workspace.material(native_shards.ADDED_R03_EVIDENCE))
        if registry_digest is not None:
            source_bytes.append(registry_digest.encode('ascii'))
        self.assertEqual(hashlib.sha256(b'\0'.join(source_bytes)).hexdigest(),
                         digest, 'R379_PROFILE_DIGEST_BINDS_R14_SOURCE')

    def test_h4_new_suite_declarations(self):
        # H4's positive contract belongs to the current checkout. Frozen
        # historical replays predate H4 and still use the original receipt judge.
        rows = native_registry.load_registry(run_all.ROOT, allow_pending=True)
        h4_rows = [row for row in rows if row['name'] in H4_ADDED_SUITES]
        self.assertEqual(len(H4_ADDED_SUITES), len(h4_rows),
                         'H4_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(H4_ADDED_ORDERS,
                         {row['name']: row['order'] for row in h4_rows},
                         'H4_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        added = native_shards.added_suite_costs()
        self.assertEqual(H4_ADDED_SUITES, set(added) & H4_ADDED_SUITES,
                         'H4_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')

    def test_workspace_historical_budget(self):
        # Keep the PR's 321-suite/four-shard proof separate from R379's
        # 318-suite history and the current 324-suite/six-shard plan.
        profiles = native_shards.measured_profiles()
        added = native_shards.added_suite_costs()
        # Preserve each already reviewed fragment's exact identity/order/cost.
        # These positive contracts are not an ever-growing exclusion allowlist.
        rows = (native_registry.load_registry(run_all.ROOT)
                if native_registry.active(run_all.ROOT) else [])
        u1_rows = [row for row in native_registry.load_registry(run_all.ROOT) if row['name'] in U1_ADDED_SUITES]
        self.assertEqual(len(U1_ADDED_SUITES), len(u1_rows), 'U1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(U1_ADDED_ORDERS, {row['name']: row['order'] for row in u1_rows},
                         'U1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(U1_ADDED_SUITES, set(added) & U1_ADDED_SUITES,
                         'U1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        pf6_rows = [row for row in rows if row['name'] in PF6_ADDED_SUITES]
        self.assertEqual(len(PF6_ADDED_SUITES), len(pf6_rows),
                         'PF6_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(PF6_ADDED_SUITES,
                         {row['name'] for row in pf6_rows if row['order'].startswith('new/')},
                         'PF6_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(PF6_ADDED_SUITES, set(added) & PF6_ADDED_SUITES,
                         'R396_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        r443_rows = [row for row in rows if row['name'] in R443_ADDED_SUITES]
        self.assertEqual(len(R443_ADDED_SUITES), len(r443_rows),
                         'R443_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(R443_ADDED_ORDERS,
                         {row['name']: row['order'] for row in r443_rows},
                         'R443_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(_planned_costs(R443_ADDED_COSTS),
                         {name: added.get(name) for name in R443_ADDED_SUITES},
                         'R443_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        w1_rows = [row for row in rows if row['name'] in W1_ADDED_SUITES]
        self.assertEqual(len(W1_ADDED_SUITES), len(w1_rows),
                         'W1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(W1_ADDED_ORDERS, {row['name']: row['order'] for row in w1_rows},
                         'W1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(W1_ADDED_SUITES, set(added) & W1_ADDED_SUITES,
                         'W1_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        a1_rows = [row for row in rows if row['name'] in A1V4_ADDED_SUITES]
        self.assertEqual(len(A1V4_ADDED_SUITES), len(a1_rows),
                         'A1V4_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(A1V4_ADDED_ORDERS,
                         {row['name']: row['order'] for row in a1_rows},
                         'A1V4_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(A1V4_ADDED_COSTS,
                         {name: added.get(name) for name in A1V4_ADDED_SUITES},
                         'A1V4_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        z2_rows = [row for row in rows if row['name'] in Z2_ADDED_SUITES]
        self.assertEqual(len(Z2_ADDED_SUITES), len(z2_rows),
                         'Z2_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(Z2_ADDED_ORDERS,
                         {row['name']: row['order'] for row in z2_rows},
                         'Z2_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(_planned_costs(Z2_ADDED_COSTS),
                         {name: added.get(name) for name in Z2_ADDED_SUITES},
                         'Z2_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        w7_rows = [row for row in rows if row['name'] in W7_ADDED_SUITES]
        self.assertEqual(len(W7_ADDED_SUITES), len(w7_rows),
                         'W7_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(W7_ADDED_ORDERS,
                         {row['name']: row['order'] for row in w7_rows},
                         'W7_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(_planned_costs(W7_ADDED_COSTS),
                         {name: added.get(name) for name in W7_ADDED_SUITES},
                         'W7_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        x1_rows = [row for row in rows if row['name'] in X1_ADDED_SUITES]
        self.assertEqual(len(X1_ADDED_SUITES), len(x1_rows),
                         'X1_NEW_SUITES_REGISTERED_ONCE')
        self.assertEqual(X1_ADDED_ORDERS,
                         {row['name']: row['order'] for row in x1_rows},
                         'X1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT')
        self.assertEqual(X1_ADDED_COUNTS,
                         {row['name']: row['expected'].get('count') for row in x1_rows},
                         'X1_NEW_SUITES_EXACT_CENSUS')
        self.assertEqual(_planned_costs(X1_ADDED_COSTS),
                         {name: added.get(name) for name in X1_ADDED_SUITES},
                         'X1_REGISTERED_NEW_SUITES_HAVE_INDEPENDENT_COSTS')
        # Validate all receipts first, then derive additions from the immutable
        # historical catalogs and the actual registry. No per-PR list edit.
        try:
            cohorts = historical_native_registry.classify(run_all.ROOT, rows, added)
        except ValueError as error:
            self.fail('R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS: ' + str(error))
        verified = cohorts['verified_added']
        fragment_additions = cohorts['new']
        self.assertFalse(
            (set(added) & H4_ADDED_SUITES) - fragment_additions,
            'H4_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        historical_additions = set(added) - fragment_additions
        self.assertFalse(
            (set(added) & U1_ADDED_SUITES) - fragment_additions,
            'U1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        self.assertFalse(
            (set(added) & W7_ADDED_SUITES) - fragment_additions,
            'W7_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        self.assertFalse(
            (set(added) & V1_ADDED_SUITES) - fragment_additions,
            'V1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        self.assertFalse(
            (set(added) & H1_ADDED_SUITES) - fragment_additions,
            'H1_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        self.assertEqual(
            R396_ADDED_SUITES,
            historical_additions
            - R380_ADDED_SUITES - R379_ADDED_SUITES - R17_ADDED_SUITES
            - R12_ADDED_SUITES - PF4A_ADDED_SUITES - R03_ADDED_SUITES,
            'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        # Kept after the R396 check so an unlisted new/ row is still rejected
        # under the R396 marker that tests/diagnostics/r447_pf6_historical_budget.py pins.
        self.assertFalse(
            historical_additions
            - R380_ADDED_SUITES - R379_ADDED_SUITES - R396_ADDED_SUITES
            - R17_ADDED_SUITES - R12_ADDED_SUITES - PF4A_ADDED_SUITES
            - R03_ADDED_SUITES,
            'Z2_NEW_SUITES_HAVE_EXPLICIT_ACCOUNTING')
        # This equality guards an injected/replaced cost mapping at the seam.
        # classify() above re-reads the strict timing_profile (original receipts).
        self.assertEqual(verified, added,
                         'R396_CURRENT_COSTS_MATCH_VERIFIED_REGISTRY')
        historical_names = set(profiles[0]) - set(added)
        self.assertEqual(315, len(historical_names), 'R348_HISTORICAL_315_UNCHANGED')
        selected_names = historical_names | R380_ADDED_SUITES | R396_ADDED_SUITES
        suites = [s for s in run_all.build_suites() if s.name in selected_names]
        self.assertEqual(selected_names, {s.name for s in suites}, 'R396_HISTORICAL_321_REGISTRY')
        self.assertEqual(321, len(suites), 'R396_HISTORICAL_321_REGISTRY')
        _, _, matrix = self._native_workflow(
            HISTORICAL_FOUR_NATIVE_WORKFLOW, 'R348_FOUR_NATIVE_WORKFLOW')
        with mock.patch.object(native_shards, 'measured_profiles', return_value=profiles[:3]):
            four = partition_suites(suites, len(matrix))
        for measured in profiles[:3]:
            replay = [sum(measured[s.name] for s in part) for part in four]
            self.assertLess(max(replay) + 120000 + 30000, 1200000,
                            'R348_MEASURED_RECEIPT_BUDGET: R396 historical four-shard run')
        envelope = {s.name: max(measured[s.name] for measured in profiles[:3]) for s in suites}
        replay = [sum(envelope[s.name] for s in part) for part in four]
        self.assertLess(max(replay) + 120000 + 30000, 1200000,
                        'R348_MEASURED_RECEIPT_BUDGET: R396 historical per-suite envelope')
        self._assert_four_native_workflow()

    def test_workspace_receipt_provenance_rejects_named_mutations(self):
        bounds = native_shards.added_suite_costs()
        self.assertEqual({'node:workspace_view_state': 1000,
                          'py:test_workspace_view_server': 2000,
                          'py:test_workspace_view': 3000,
                          'node:workspace_context_menu_state': 1000},
                         {name: bounds.get(name) for name in R396_ADDED_SUITES},
                         'R396_ADDED_SUITE_OBSERVED_UPPER_BOUNDS')
        receipt_path = native_shards.ADDED_RECEIPTS
        receipt_bytes = receipt_path.read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(receipt_bytes).hexdigest(),
                         '55c6c00be8984fad5bf475993e55b1808fc67c96716a46d9630e9c411ea70ff4',
                         'R396_RETAINED_ADDED_RECEIPTS')
        receipts = json.loads(receipt_bytes)
        observed = {entry['row']['name']: entry['row']
                    for source in receipts['runs'] for shard in source['shards']
                    for entry in shard['observations']}
        expected, error = run_all.load_expected()
        self.assertFalse(error)
        for name, row in observed.items():
            # The original missing-census diagnosis remains in the evidence;
            # this projection checks the new registration, never rewrites it.
            validate_rows([name], [dict(row, expected_problem='')], expected['suites'])
        modes = ('duplicate', 'duplicate-legacy', 'duplicate-r14', 'missing-job', 'wrong-run',
                 'missing-receipt-hash',
                 'understated-upper', 'failed-child', 'bool-exit', 'not-run',
                 'skipped', 'crashed', 'env-problem', 'failed-count',
                 'fake-exit-only-count', 'bool-counter', 'nan-time')
        for mutation in modes:
            with self.subTest(receipt_mutation=mutation):
                mutant = json.loads(receipt_bytes)
                source = mutant['runs'][0]
                shard = source['shards'][0]
                entry = shard['observations'][1]  # actual exit-only suite
                row = entry['row']
                if mutation == 'duplicate':
                    shard['observations'].append(dict(entry))
                elif mutation == 'duplicate-legacy':
                    row['name'] = 'py:test_panel_fill_grid_source'
                elif mutation == 'duplicate-r14':
                    row['name'] = 'node:r14_app'
                elif mutation == 'missing-job':
                    shard['source_job'] = ''
                elif mutation == 'wrong-run':
                    source['source_run'] = source['source_run'].replace('43336972629', '43336972628')
                elif mutation == 'missing-receipt-hash':
                    shard['receipt_sha256'] = ''
                elif mutation == 'understated-upper':
                    entry['planning_upper_ms'] = 1
                elif mutation == 'failed-child':
                    row['process_exit_code'] = 1
                elif mutation == 'bool-exit':
                    row['process_exit_code'] = False
                elif mutation == 'not-run':
                    row['ran'] = False
                elif mutation == 'skipped':
                    row['skipped'] = row['allowed_skips'] = 1
                elif mutation == 'crashed':
                    row['crashed'] = True
                elif mutation == 'env-problem':
                    row['env_problem'] = True
                elif mutation == 'failed-count':
                    row['failed'] = 1
                elif mutation == 'fake-exit-only-count':
                    row['total'] = 1
                elif mutation == 'bool-counter':
                    row['passed'] = True
                else:
                    row['seconds'] = float('nan')
                with tempfile.TemporaryDirectory(prefix='native-receipt-mutation-') as directory:
                    test_path = Path(directory) / 'receipts.json'
                    test_path.write_text(json.dumps(mutant), encoding='utf-8')
                    with mock.patch.object(native_shards, 'ADDED_RECEIPTS', test_path):
                        with self.assertRaisesRegex(ValueError, 'R396_',
                                                    msg='R396_ADDED_RECEIPT_' + mutation):
                            native_shards.added_suite_costs()
        wanted_digest = hashlib.sha256(
            native_shards.TIMINGS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            native_shards.ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            native_shards.ADDED_R14_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            receipt_bytes + b'\0' +
            native_shards.ADDED_R17_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            native_shards.ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            native_shards.ADDED_PF4A_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
            native_shards.native_shard_workspace.material(native_shards.ADDED_R03_EVIDENCE)
            + ((b'\0' + native_registry.source_digest(run_all.ROOT).encode('ascii'))
               if native_registry.active(run_all.ROOT) else b'')).hexdigest()
        self.assertEqual(wanted_digest, native_shards.profile_digest(),
                         'R396_PROFILE_DIGEST_BINDS_ADDED_RECEIPTS')
        # A conflict resolution must not silently drop the original R396
        # withdrawals while leaving every ordinary unit test green.
        proof_source = Path(__file__).with_name('native_sharding_mutation_check.py').read_text(
            encoding='utf-8')
        proof_main = next(node for node in ast.parse(proof_source).body
                          if isinstance(node, ast.FunctionDef) and node.name == 'main')
        catalogs = [node.value for node in ast.walk(proof_main)
                    if isinstance(node, ast.Assign)
                    and any(isinstance(target, ast.Name) and target.id == 'mutations'
                            for target in node.targets)]
        self.assertEqual(len(catalogs), 1, 'R396_NAMED_WITHDRAWALS_RETAINED')
        catalog = ast.literal_eval(catalogs[0])
        required = {
            'R396_DROP_WORKSPACE_COSTS': ('measured-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
            'R396_DROP_WORKSPACE_EXPECTED_ENTRIES': ('baseline', 'R396_COMPLETE_EXPECTED_REGISTRY'),
            'R396_IGNORE_EXIT_ONLY_PROCESS_FAILURE': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_failed-child'),
            'R396_ACCEPT_BOOLEAN_EXIT_CODE': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_bool-exit'),
            'R396_ACCEPT_EXIT_ONLY_FAKE_COUNT': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_fake-exit-only-count'),
            'R396_ALLOW_DUPLICATE_LEGACY_COST': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_duplicate-legacy'),
            'R396_OMIT_ADDED_RECEIPTS_FROM_DIGEST': ('workspace-provenance-baseline', 'R396_PROFILE_DIGEST_BINDS_ADDED_RECEIPTS'),
        }
        self.assertEqual({name: catalog.get(name) for name in required}, required,
                         'R396_NAMED_WITHDRAWALS_RETAINED')

    def test_r12_receipt_provenance_rejects_named_mutations(self):
        path = Path(__file__).with_name('native_shard_added_receipts_r12.json')
        self.assertEqual(getattr(native_shards, 'ADDED_R12_RECEIPTS', None), path,
                         'R12_INDEPENDENT_RECEIPT_SOURCE_REQUIRED')
        raw = path.read_bytes().replace(b'\r\n', b'\n')
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'cac85f68a1eba8f5ceac2a55f740cf25b03eb54840eca93dca79d8e9d3de07cf',
                         'R12_RETAINED_ORIGINAL_CI_RECEIPTS')
        original = json.loads(raw)
        rows = [entry['row'] for shard in original['runs'][0]['shards']
                for entry in shard['observations']]
        self.assertEqual({row['name'] for row in rows}, R12_ADDED_SUITES,
                         'R12_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS')
        bounds = native_shards.added_r12_suite_costs()
        wanted = {name: 1000 for name in R12_ADDED_SUITES}
        wanted.update({'py:test_space_profile_runs': 300000,
                       'py:test_space_profile_update': 300000})
        self.assertEqual(bounds, wanted, 'R12_ADDED_SUITE_PLANNING_UPPER_BOUNDS')
        for mutation in ('duplicate', 'missing-job', 'understated-upper',
                         'failed-child', 'bool-exit', 'not-run', 'failed-count'):
            with self.subTest(receipt_mutation=mutation):
                mutant = json.loads(raw)
                shard = mutant['runs'][0]['shards'][0]
                entry = shard['observations'][0]
                row = entry['row']
                if mutation == 'duplicate':
                    shard['observations'].append(dict(entry))
                elif mutation == 'missing-job':
                    shard['source_job'] = ''
                elif mutation == 'understated-upper':
                    entry['planning_upper_ms'] = 1
                elif mutation == 'failed-child':
                    row['process_exit_code'] = 1
                elif mutation == 'bool-exit':
                    row['process_exit_code'] = False
                elif mutation == 'not-run':
                    row['ran'] = False
                else:
                    row['failed'] = 1
                with tempfile.TemporaryDirectory(prefix='native-r12-receipt-') as directory:
                    changed = Path(directory) / path.name
                    changed.write_text(json.dumps(mutant), encoding='utf-8')
                    with mock.patch.object(native_shards, 'ADDED_R12_RECEIPTS', changed):
                        with self.assertRaises(ValueError, msg='R12_ADDED_RECEIPT_' + mutation):
                            native_shards.added_r12_suite_costs()
        with mock.patch.object(native_shards, 'ADDED_R12_RECEIPTS', native_shards.ADDED_RECEIPTS):
            with self.assertRaisesRegex(ValueError, 'R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES',
                                        msg='R12_ADDED_RECEIPT_cross-source-duplicate'):
                native_shards.added_suite_costs()
        # The reciprocal collision must also reach the uniqueness guard with
        # a valid R12 receipt; the later PF-4A source owns the duplicate marker.
        mutant = json.loads(raw)
        entry = mutant['runs'][0]['shards'][0]['observations'][0]
        entry['row']['name'] = 'py:test_panel_fill_grid_transaction'
        with tempfile.TemporaryDirectory(prefix='native-r12-pf4a-duplicate-') as directory:
            changed = Path(directory) / path.name
            changed.write_text(json.dumps(mutant), encoding='utf-8')
            with mock.patch.object(native_shards, 'ADDED_R12_RECEIPTS', changed):
                self.assertEqual(
                    native_shards.added_r12_suite_costs()['py:test_panel_fill_grid_transaction'],
                    entry['planning_upper_ms'], 'R12_PF4A_DUPLICATE_FIXTURE_VALID')
                self.assertIn('py:test_panel_fill_grid_transaction', native_shards.added_pf4a_suite_costs(),
                              'R12_PF4A_DUPLICATE_FIXTURE_VALID')
                with self.assertRaisesRegex(ValueError, 'PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES',
                                            msg='R12_ADDED_RECEIPT_cross-pf4a-duplicate'):
                    native_shards.added_suite_costs()
        digest = native_shards.profile_digest()
        with tempfile.TemporaryDirectory(prefix='native-r12-digest-') as directory:
            changed = Path(directory) / path.name
            changed.write_bytes(path.read_bytes() + b' ')
            with mock.patch.object(native_shards, 'ADDED_R12_RECEIPTS', changed):
                self.assertNotEqual(native_shards.profile_digest(), digest,
                                    'R12_PROFILE_DIGEST_BINDS_ORIGINAL_RECEIPTS')

    def test_r03_workspace_cost_provenance(self):
        self.assertTrue(hasattr(native_shards, 'ADDED_R03_EVIDENCE'), 'R03_CI_GUARD_SOURCE_REQUIRED')
        path = native_shards.ADDED_R03_EVIDENCE
        self.assertTrue(path.is_file(), 'R03_CI_GUARD_SOURCE_REQUIRED')
        import native_shard_workspace as W
        original, bounds = W.load(path)
        self.assertEqual(set(bounds), R03_ADDED_SUITES, 'R03_CI_GUARD_SOURCE_REQUIRED')
        self.assertEqual(original['source']['kind'], 'workspace', 'R03_CI_GUARD_SOURCE_REQUIRED')
        # This former main universe is immutable: its 324 suites are still
        # covered, independently of the complete current six-shard universe.
        suites = run_all.build_suites()
        # Merge with main: #427 (R396), #430 (R12) and #429 (PF-4A) entered main
        # after R03's base fa83e6ad, so they are outside that former universe.
        prior_added = R379_ADDED_SUITES | R380_ADDED_SUITES | R17_ADDED_SUITES
        historical = set(native_shards.measured_profiles()[0]) - set(native_shards.added_suite_costs())
        # R386: later fragment-only suites are outside this former universe too.
        former = {s.name for s in suites} & (historical | prior_added)
        self.assertEqual(former, historical | prior_added, 'R03_PRIOR_324_REGISTRY_UNCHANGED')
        self.assertEqual(len(former), 324, 'R03_PRIOR_324_REGISTRY_UNCHANGED')

        def encode(value):
            return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')

        def pin(directory, record, value):
            payload = encode(value)
            (directory / record['path']).write_bytes(payload)
            record.update(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())

        cases = (
            ('source-pin', 'R03_CI_ARTIFACT_SHA256:source', 'R03_CI_GUARD_SOURCE_PIN'),
            ('missing-stdout', 'R03_CI_ARTIFACT_EXISTS:stdout', 'R03_CI_GUARD_STDOUT'),
            ('stdout-pin', 'R03_CI_ARTIFACT_SHA256:stdout', 'R03_CI_GUARD_STDOUT'),
            ('failed-child', 'R03_CI_ROW_PASS', 'R03_CI_GUARD_PASS'),
            ('bool-exit', 'R03_CI_ROW_PASS', 'R03_CI_GUARD_PASS'),
            ('bad-count', 'R03_CI_ROW_COUNT', 'R03_CI_GUARD_COUNT'),
            ('fake-exit-only-count', 'R03_CI_ROW_COUNT', 'R03_CI_GUARD_COUNT'),
            ('bool-time', 'R03_CI_ROW_TIME', 'R03_CI_GUARD_TIME'),
            ('nan-time', None, 'R03_CI_GUARD_TIME'),
            ('understated-upper', 'R03_CI_PLANNING_MARGIN', 'R03_CI_GUARD_MARGIN'),
            ('duplicate', 'R03_CI_DUPLICATE_OBSERVATION', 'R03_CI_GUARD_DUPLICATE'),
            ('fake-ci', 'R03_CI_WORKSPACE_SOURCE', 'R03_CI_GUARD_SOURCE_REQUIRED'),
            ('missing-native-source', 'R03_CI_BINARY_SOURCE_PIN', 'R03_CI_GUARD_BINARY_SOURCE'),
            ('missing-runtime-source', 'R03_CI_SOURCE_CLOSURE', 'R03_CI_GUARD_RUNTIME_SOURCE'),
            ('wrong-binary-fingerprint', 'R03_CI_BINARY_FINGERPRINT', 'R03_CI_GUARD_BINARY_SOURCE'),
            ('mismatched-row', 'R03_CI_ORIGINAL_ROW_BINDING', 'R03_CI_GUARD_ORIGINAL_ROW'),
            ('bool-nproc', 'R03_CI_RUNNER_IDENTITY', 'R03_CI_GUARD_RUNNER'),
            ('missing-child-report', 'R03_CI_ARTIFACT_EXISTS:child-report', 'R03_CI_GUARD_CHILD_REPORT'),
            ('missing-child-log', 'R03_CI_ARTIFACT_EXISTS:child-log', 'R03_CI_GUARD_CHILD_REPORT'),
            ('child-count-drift', 'R03_CI_CHILD_REPORT', 'R03_CI_GUARD_CHILD_REPORT'),
        )
        for mutation, error, marker in cases:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory(prefix='r03-cost-guard-') as directory:
                directory = Path(directory)
                data = json.loads(json.dumps(original))
                descriptions = [data['source']['manifest']]
                for entry in data['observations']:
                    descriptions += [entry['stdout'], entry['receipt']]
                    descriptions += [entry[key] for key in ('child_report', 'child_log') if entry[key] is not None]
                for record in descriptions:
                    target = directory / record['path']
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path.parent / record['path'], target)
                entry = data['observations'][0]
                row = entry['row']
                if mutation == 'source-pin':
                    record = data['source']['manifest']
                    target = directory / record['path']
                    manifest = json.loads(target.read_text())
                    item = next(item for item in manifest['files'] if item['path'] == 'geometry-web/framing-recipes.js')
                    value = item['sha256']
                    changed = ('0' if value[0] != '0' else '1') + value[1:]
                    target.write_bytes(target.read_bytes().replace(value.encode(), changed.encode(), 1))
                elif mutation == 'missing-stdout':
                    (directory / entry['stdout']['path']).unlink()
                elif mutation == 'stdout-pin':
                    node = next(observation for observation in data['observations']
                                if observation['row']['name'].startswith('node:'))
                    target = directory / node['stdout']['path']
                    raw = target.read_bytes()
                    target.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
                elif mutation == 'failed-child': row['process_exit_code'] = 1
                elif mutation == 'bool-exit': row['process_exit_code'] = False
                elif mutation == 'bad-count': row['total'] += 1
                elif mutation == 'fake-exit-only-count': row['counted'] = False
                elif mutation == 'bool-time': row['seconds'] = True
                elif mutation == 'nan-time': row['seconds'] = float('nan')
                elif mutation == 'understated-upper': entry['planning_upper_ms'] = int(row['seconds'] * 1000)
                elif mutation == 'duplicate':
                    duplicate = json.loads(json.dumps(entry))
                    for key in ('stdout', 'receipt', 'child_report', 'child_log'):
                        if duplicate[key] is None:
                            continue
                        old_path = directory / duplicate[key]['path']
                        duplicate[key]['path'] += '.duplicate'
                        shutil.copyfile(old_path, directory / duplicate[key]['path'])
                    data['observations'].append(duplicate)
                elif mutation == 'fake-ci': data['source']['kind'] = 'github-actions'
                elif mutation in ('missing-native-source', 'missing-runtime-source', 'wrong-binary-fingerprint'):
                    manifest = json.loads((directory / data['source']['manifest']['path']).read_text())
                    if mutation == 'missing-native-source':
                        manifest['files'] = [item for item in manifest['files'] if item['path'] != 'current_geometry.c']
                    elif mutation == 'missing-runtime-source':
                        manifest['files'] = [item for item in manifest['files'] if item['path'] != '公理層.md']
                    else:
                        manifest['binary']['fingerprint'] = '0' * 64
                    pin(directory, data['source']['manifest'], manifest)
                    for observation in data['observations']:
                        receipt = json.loads((directory / observation['receipt']['path']).read_text())
                        receipt['source_manifest_sha256'] = data['source']['manifest']['sha256']
                        pin(directory, observation['receipt'], receipt)
                elif mutation == 'mismatched-row':
                    receipt = json.loads((directory / entry['receipt']['path']).read_text())
                    receipt['row']['passed'] = 0
                    pin(directory, entry['receipt'], receipt)
                elif mutation == 'bool-nproc': data['source']['runner']['nproc'] = True
                elif mutation in ('missing-child-report', 'missing-child-log'):
                    key = 'child_report' if mutation == 'missing-child-report' else 'child_log'
                    (directory / entry[key]['path']).unlink()
                elif mutation == 'child-count-drift':
                    child = json.loads((directory / entry['child_report']['path']).read_text())
                    child['total'] += 1
                    pin(directory, entry['child_report'], child)
                    receipt = json.loads((directory / entry['receipt']['path']).read_text())
                    receipt['child_report_sha256'] = entry['child_report']['sha256']
                    pin(directory, entry['receipt'], receipt)
                if mutation in ('failed-child', 'bool-exit', 'bad-count', 'fake-exit-only-count', 'bool-time', 'nan-time'):
                    # Re-pin the original row deliberately: the row guard,
                    # not an unrelated stale artifact hash, must kill it.
                    receipt = json.loads((directory / entry['receipt']['path']).read_text())
                    receipt['row'] = row
                    child = json.loads((directory / entry['child_report']['path']).read_text())
                    for key in ('total', 'passed', 'failed', 'skipped'):
                        child[key] = row[key]
                    child['run'] = row['total']
                    pin(directory, entry['child_report'], child)
                    receipt['child_report_sha256'] = entry['child_report']['sha256']
                    pin(directory, entry['receipt'], receipt)
                changed = directory / path.name
                changed.write_bytes(encode(data))
                context = (self.assertRaisesRegex(ValueError, error, msg=marker) if error
                           else self.assertRaises(ValueError, msg=marker))
                with context:
                    W.costs(changed)
        for source in (native_shards._legacy_added_suite_costs, native_shards.added_r14_suite_costs,
                       native_shards.added_receipt_costs, native_shards.added_r17_suite_costs,
                       native_shards.added_r12_suite_costs, native_shards.added_pf4a_suite_costs):
            with mock.patch.object(native_shards, 'added_r03_suite_costs', return_value=source()):
                with self.assertRaisesRegex(ValueError, 'R03_CI_UNIQUE_ACROSS_SOURCES',
                                            msg='R03_CI_GUARD_CROSS_SOURCE'):
                    native_shards.added_suite_costs()
        source_bytes = [p.read_bytes().replace(b'\r\n', b'\n') for p in
                        (native_shards.TIMINGS, native_shards.ADDED_EVIDENCE,
                         native_shards.ADDED_R14_EVIDENCE, native_shards.ADDED_RECEIPTS,
                         native_shards.ADDED_R17_EVIDENCE, native_shards.ADDED_R12_RECEIPTS,
                         native_shards.ADDED_PF4A_EVIDENCE)]
        source_bytes.append(W.material(path))
        if native_registry.active(run_all.ROOT):
            source_bytes.append(native_registry.source_digest(run_all.ROOT).encode('ascii'))
        self.assertEqual(native_shards.profile_digest(), hashlib.sha256(b'\0'.join(source_bytes)).hexdigest(),
                         'R03_CI_GUARD_PROFILE_DIGEST')

    def test_invalid_shards_are_rejected(self):
        for value in ['0/2', '1/0', '4/3', '5/4', '7/6', '10/9', '13/12', 'a/2', '1/2/3', '-1/3']:
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                parse_shard(value)
        self.assertEqual(parse_shard('2/3'), (2, 3))
        self.assertEqual(parse_shard('4/4'), (4, 4))
        self.assertEqual(parse_shard('6/6'), (6, 6))
        self.assertEqual(parse_shard('9/9'), (9, 9))
        self.assertEqual(parse_shard('12/12'), (12, 12))

    def test_shards_cannot_update_or_filter_expected(self):
        for shard in ('1/3', '1/4', '1/6', '6/6', '1/9', '9/9', '1/12', '12/12'):
            for extra in [['--only', 'bridge'], ['--extra-py', 'unused.py'],
                          ['--simulate-missing', 'GEOMETRY_MODEL_BASE'], ['--update-expected']]:
                with self.subTest(shard=shard, extra=extra), mock.patch.object(run_all, 'run') as child, contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(run_all.main(['--shard', shard, *extra]), 2)
                    child.assert_not_called()

    def test_partition_rejects_missing_duplicate_and_unknown(self):
        suites = [SimpleNamespace(name=n) for n in ['a', 'b', 'c']]
        for parts in [[suites[:1], suites[2:]], [suites, suites[:1]],
                      [suites, [SimpleNamespace(name='unknown')]]]:
            with self.subTest(parts=parts), self.assertRaisesRegex(ValueError, '分片聯集'):
                validate_partition(suites, parts)

    def test_orphan_expected_entry_is_rejected_for_shard(self):
        selected = [run_all.Suite('a', 'unittest', [])]
        universe = selected + [run_all.Suite('b', 'unittest', [])]
        expected = {'suites': {n:{'mode':'count', 'count':1} for n in ['a', 'b', 'orphan']}}
        row = run_all.Row('a'); row.ran = True; row.total = row.passed = 1
        problems = run_all.compare_expected([row], selected, expected, '', False, universe=universe)
        self.assertEqual([name for name, _ in problems], ['orphan'])

    def test_selected_count_mismatch_is_rejected(self):
        suites = [run_all.Suite('a', 'unittest', [])]
        row = run_all.Row('a'); row.ran = True; row.total = row.passed = 1
        problems = run_all.compare_expected([row], suites, {'suites':{'a':{'mode':'count','count':2}}},
                                            '', False, universe=suites)
        self.assertEqual([name for name, _ in problems], ['a'])
        self.assertTrue(row.expected_problem)

    def test_cross_shard_report_requires_all_rows(self):
        row = vars(run_all.Row('a')); row.update(ran=True, total=1, passed=1, process_exit_code=0)
        expected = {'a':{'mode':'count','count':1}, 'b':{'mode':'count','count':1}}
        with self.assertRaisesRegex(ValueError, '缺少或重複suite'):
            validate_rows(['a','b'], [row], expected)
        # These are synthetic validator fixtures, not execution/timing evidence.
        # R378's six-shard proof stays; NSN repeats it at CI_SHARD_COUNT.
        for parts_count, required, limit in (
                (6, 'R378_SIX_NATIVE_RECEIPTS_REQUIRED', 'R378_SIX_NATIVE_RECEIPT_LIMIT'),
                (native_shards.CI_SHARD_COUNT, 'NSN_CI_NATIVE_RECEIPTS_REQUIRED',
                 'R378_SIX_NATIVE_RECEIPT_LIMIT NSN_CI_NATIVE_RECEIPT_LIMIT')):
            with self.subTest(receipt_parts=parts_count):
                self._assert_synthetic_receipts(parts_count, required, limit)

    def _assert_synthetic_receipts(self, parts_count, required_marker, limit_marker):
        suites = [run_all.Suite('fixture-%d' % i, 'unittest', [])
                  for i in range(1, parts_count + 1)]
        expected = {'suites': {s.name: {'mode': 'count', 'count': 1} for s in suites}}
        with tempfile.TemporaryDirectory(prefix='native-six-receipt-fixture-') as temp:
            directory = Path(temp)
            expected_file = directory / 'expected.json'
            expected_file.write_text(json.dumps(expected), encoding='utf-8')
            expected_sha = hashlib.sha256(expected_file.read_bytes()).hexdigest()
            # Explicit synthetic fixture weights are not production CI costs.
            fixture_profiles = [{s.name: 1 for s in suites}] * 2
            with mock.patch.object(native_shards, 'measured_profiles', return_value=fixture_profiles):
                plans = partition_suites(suites, parts_count)
            # NSN: the registry digest is identical for every verify() below;
            # compute it once (it re-reads the full registry each call).
            digest = native_shards.profile_digest()
            reports = []
            for i, part in enumerate(plans, 1):
                rows = []
                for suite in part:
                    row = vars(run_all.Row(suite.name))
                    row.update(ran=True, total=1, passed=1, process_exit_code=0)
                    rows.append(row)
                reports.append(dict(schema='geometry-native-shard/1', shard=[i, parts_count],
                    commit_sha='f' * 40, universe=[s.name for s in suites],
                    selected=[s.name for s in part], rows=rows, exit_code=0, seconds=1.0,
                    registry_errors=[], expected_problems=[], expected_sha256=expected_sha,
                    timings_sha256=digest))
            def write_reports():
                for i, report in enumerate(reports, 1):
                    (directory / ('shard-%d.json' % i)).write_text(json.dumps(report), encoding='utf-8')
            def verify():
                with mock.patch.object(sys, 'argv', ['receipts', '--input', str(directory),
                        '--parts', str(parts_count), '--output', str(directory / 'complete.json')]), \
                        mock.patch.object(run_all, 'check_registry', return_value=[]), \
                        mock.patch.object(run_all, 'build_suites', return_value=suites), \
                        mock.patch.object(run_all, 'load_expected', return_value=(expected, '')), \
                        mock.patch.object(run_all, 'EXPECTED_FILE', expected_file), \
                        mock.patch.object(native_shards, 'measured_profiles', return_value=fixture_profiles), \
                        mock.patch.object(native_shard_receipts.subprocess, 'check_output', return_value='f' * 40), \
                        mock.patch.object(native_shard_receipts, 'profile_digest', return_value=digest), \
                        contextlib.redirect_stdout(io.StringIO()):
                    native_shard_receipts.main()
            write_reports()
            verify()
            self.assertEqual(json.loads((directory / 'complete.json').read_text())['executed_suites'],
                             parts_count, required_marker)
            for missing in (parts_count - 1, parts_count):
                (directory / ('shard-%d.json' % missing)).unlink()
                with self.assertRaisesRegex(ValueError, '缺少原始分片收據',
                                            msg=required_marker):
                    verify()
                write_reports()
            # NSN: a second receipt for an index already seen is refused at the
            # identity stage and names that file, not only later by the row
            # Counter. The duplicate replaces the last shard, so the file count
            # still equals --parts.
            (directory / ('shard-%d.json' % parts_count)).write_text(json.dumps(reports[0]), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '分片身分／規劃／真實退出不符：.*shard-%d\\.json' % parts_count,
                                        msg='NSN_DUPLICATE_SHARD_RECEIPT_IDENTITY'):
                verify()
            write_reports()
            verify()
            for seconds in (1200, 1200.001, float('nan'), float('inf'), -1):
                reports[-1]['seconds'] = seconds
                write_reports()
                with self.assertRaisesRegex(ValueError, '分片身分／規劃／真實退出不符',
                                            msg=limit_marker):
                    verify()
            reports[-1]['seconds'] = 1199.999
            write_reports()
            verify()

    def test_cross_shard_report_rejects_inconsistent_counters(self):
        row = vars(run_all.Row('a')); row.update(ran=True, total=1, passed=0, process_exit_code=0)
        with self.assertRaisesRegex(ValueError, '計數不守恆'):
            validate_rows(['a'], [row], {'a':{'mode':'count','count':1}})

    def test_inventory_keeps_zero_assertions_and_requires_real_child_exit(self):
        suite = next(s for s in run_all.build_suites() if s.name == 'mutation:check')
        expected = {suite.name:{'mode':'exit-code-only'}}
        with tempfile.TemporaryDirectory(prefix='geometry-inventory-exit-') as temp:
            with mock.patch.object(run_all, 'LOG_DIR', Path(temp)):
                for code in [0, 1, 2, -11, None, False]:
                    with mock.patch.object(run_all, 'run_process',
                                           return_value=run_all.ProcResult(code, '', 0.0, False)):
                        observed = json.loads(json.dumps(run_all.report_row(run_all.run_suite(suite, {}, {}))))
                    self.assertEqual(observed['process_exit_code'], code)
                    self.assertIs(type(observed['process_exit_code']), type(code))
                    if type(code) is int and code == 0:
                        row = observed
                    else:
                        with self.assertRaisesRegex(ValueError, '子行程退出碼'):
                            validate_rows([suite.name], [observed], expected)
        self.assertEqual(row['process_exit_code'], 0)
        self.assertEqual([row[k] for k in ['total', 'passed', 'failed', 'skipped']], [0, 0, 0, 0])
        validate_rows([suite.name], [row], expected)
        for code in [1, 2, -11, None, False]:
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, '子行程退出碼'):
                validate_rows([suite.name], [dict(row, process_exit_code=code)], expected)
        missing = dict(row); missing.pop('process_exit_code')
        with self.assertRaisesRegex(ValueError, '子行程退出碼'):
            validate_rows([suite.name], [missing], expected)
        with self.assertRaisesRegex(ValueError, '僅退出碼'):
            validate_rows([suite.name], [dict(row, passed=1)], expected)
        script = dict(row, name='oracle:framing-selftest')
        with self.assertRaisesRegex(ValueError, '僅退出碼'):
            validate_rows([script['name']], [script], {script['name']:{'mode':'exit-code-only'}})
        validate_rows([script['name']], [dict(script, passed=1)],
                      {script['name']:{'mode':'exit-code-only'}})


if __name__ == '__main__':
    unittest.main()
