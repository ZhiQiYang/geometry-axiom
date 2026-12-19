"""在CI用真覆蓋／預算測試反證：各具名撤回必須正常AssertionError紅，恢復綠。"""
import argparse
import atexit
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Lock
import time

PROGRAM = r'''
import json, os, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path('tests').resolve()))
import run_all
import native_shards
mode, output = sys.argv[1:]
# NSN: share real-registry scenario plans between children. The key binds the
# planner code, so a withdrawn planner recomputes (the parent checks hits == 0).
native_shards.PLAN_CACHE_DIR = os.environ.get('NATIVE_PLAN_CACHE') or None
def drop_added_suites(names):
    # R386: after fragment migration the effective costs come from the
    # registry; dropping one historical source must also remove exactly those
    # suites from the costs the guard sees, as the base modes already do.
    names = set(names)
    effective = native_shards.added_suite_costs
    native_shards.added_suite_costs = lambda: {
        name: ms for name, ms in effective().items() if name not in names}
removed = []
target = 'test_unittest_runner.NativeShardCoverage.test_partition_covers_actual_suite_registry_once'
capacity_modes = {
    'R443_RESTORE_SWAP_TRIAL_SCORING': ('_swap_scenarios', 'current', 'restore'),
    'R443_RESTORE_EXCHANGE_TRIAL_SCORING': ('_exchange_scenarios', 'pair_score', 'restore'),
    'R443_REJECT_EQUAL_SWAP_PEAK': ('_swap_scenarios', 'current', 'equal'),
    'R443_REJECT_EQUAL_EXCHANGE_PEAK': ('_exchange_scenarios', 'pair_score', 'equal'),
}
if mode == 'capacity-baseline' or mode in capacity_modes:
    target = 'test_unittest_runner.NativeShardCoverage._assert_rejected_trial_capacity_and_ties'
    if mode in capacity_modes:
        import inspect
        method, score_name, withdrawal = capacity_modes[mode]
        source = inspect.getsource(getattr(native_shards, method))
        anchor = ('if a_load[r] > ' + score_name + '[0] or '
                  'b_load[r] > ' + score_name + '[0]:')
        assert source.count(anchor) == 1, 'R443_CAPACITY_WITHDRAWAL_SITE'
        replacement = 'if False:' if withdrawal == 'restore' else anchor.replace(' > ', ' >= ')
        exec(compile(source.replace(anchor, replacement), '<' + mode + '>', 'exec'),
             native_shards.__dict__)
if mode in ('drop-one-suite', 'R348_FOUR_SHARD_DROP_ONE_SUITE', 'R378_SIX_SHARD_DROP_ONE_SUITE',
            'NSN_CI_SHARD_DROP_ONE_SUITE'):
    original = run_all.partition_suites
    def mutated(suites, count, weights=None):
        parts = original(suites, count, weights)
        if (mode == 'drop-one-suite' or mode == 'R348_FOUR_SHARD_DROP_ONE_SUITE' and count == 4
                or mode == 'R378_SIX_SHARD_DROP_ONE_SUITE' and count == 6
                or mode == 'NSN_CI_SHARD_DROP_ONE_SUITE' and count == native_shards.CI_SHARD_COUNT):
            removed.append(parts[0].pop(0).name)
        return parts
    run_all.partition_suites = mutated
historical_workflow_replacements = {
    'R348_REVERT_TO_THREE_NATIVE_SHARDS': [
        ('matrix.shard }}/4', 'matrix.shard }}/3'),
        ('max-parallel: 4', 'max-parallel: 3'),
        ('shard: [1, 2, 3, 4]', 'shard: [1, 2, 3]'),
        ('--parts 4', '--parts 3')],
    'R348_REVERT_NATIVE_JOB_NAME': [('name: native (${{ matrix.shard }}/4)',
                                    'name: native (${{ matrix.shard }}/3)')],
    'R348_REVERT_NATIVE_RUNNER_DENOMINATOR': [("--shard '${{ matrix.shard }}/4'",
                                             "--shard '${{ matrix.shard }}/3'")],
    'R348_DROP_FOURTH_MATRIX_ENTRY': [('shard: [1, 2, 3, 4]', 'shard: [1, 2, 3]')],
    'R348_REVERT_COVERAGE_PARTS': [('--parts 4', '--parts 3')],
    'R348_RELAX_NATIVE_JOB_TIMEOUT': [('timeout-minutes: 35', 'timeout-minutes: 36')],
}
# NSN froze R378's six-shard blocks as HISTORICAL_SIX_NATIVE_WORKFLOW; its
# original named mutants keep their exact anchors against that fixture.
historical_six_workflow_replacements = {
    'R378_REVERT_TO_FOUR_NATIVE_SHARDS': [
        ('matrix.shard }}/6', 'matrix.shard }}/4'),
        ('max-parallel: 6', 'max-parallel: 4'),
        ('shard: [1, 2, 3, 4, 5, 6]', 'shard: [1, 2, 3, 4]'),
        ('--parts 6', '--parts 4')],
    'R378_REVERT_NATIVE_JOB_NAME': [('name: native (${{ matrix.shard }}/6)',
                                    'name: native (${{ matrix.shard }}/4)')],
    'R378_REVERT_NATIVE_RUNNER_DENOMINATOR': [("--shard '${{ matrix.shard }}/6'",
                                             "--shard '${{ matrix.shard }}/4'")],
    'R378_DROP_FIFTH_MATRIX_ENTRY': [('shard: [1, 2, 3, 4, 5, 6]', 'shard: [1, 2, 3, 4, 6]')],
    'R378_DROP_SIXTH_MATRIX_ENTRY': [('shard: [1, 2, 3, 4, 5, 6]', 'shard: [1, 2, 3, 4, 5]')],
    'R378_REVERT_COVERAGE_PARTS': [('--parts 6', '--parts 4')],
    'R378_REVERT_MAX_PARALLEL': [('max-parallel: 6', 'max-parallel: 4')],
    'R378_RELAX_NATIVE_JOB_TIMEOUT': [('timeout-minutes: 35', 'timeout-minutes: 36')],
    'R378_NATIVE_ALLOW_SKIP': [('python3 tests/run_all.py --build --shard',
                               'python3 tests/run_all.py --allow-skip --build --shard')],
}
# NSN: live-workflow mutants derive their anchors from the one CI_SHARD_COUNT.
_n = native_shards.CI_SHARD_COUNT
_matrix = 'shard: [' + ', '.join(str(i) for i in range(1, _n + 1)) + ']'
current_workflow_replacements = {
    'NSN_REVERT_TO_SIX_NATIVE_SHARDS': [
        ('matrix.shard }}/%d' % _n, 'matrix.shard }}/6'),
        ('max-parallel: %d' % _n, 'max-parallel: 6'),
        (_matrix, 'shard: [1, 2, 3, 4, 5, 6]'),
        ('--parts %d' % _n, '--parts 6')],
    'NSN_REVERT_NATIVE_JOB_NAME': [('name: native (${{ matrix.shard }}/%d)' % _n,
                                   'name: native (${{ matrix.shard }}/6)')],
    'NSN_REVERT_NATIVE_RUNNER_DENOMINATOR': [("--shard '${{ matrix.shard }}/%d'" % _n,
                                            "--shard '${{ matrix.shard }}/6'")],
    'NSN_DROP_LAST_MATRIX_ENTRY': [(_matrix, _matrix.replace(', %d]' % _n, ']'))],
    'NSN_REVERT_COVERAGE_PARTS': [('--parts %d' % _n, '--parts %d' % (_n - 1))],
    'NSN_REVERT_MAX_PARALLEL': [('max-parallel: %d' % _n, 'max-parallel: 6')],
    'NSN_RELAX_NATIVE_JOB_TIMEOUT': [('timeout-minutes: 35', 'timeout-minutes: 36')],
    'NSN_NATIVE_ALLOW_SKIP': [('python3 tests/run_all.py --build --shard',
                              'python3 tests/run_all.py --allow-skip --build --shard')],
    'NSN_NARROW_RECEIPT_DOWNLOAD': [('pattern: native-shard-*', 'pattern: native-shard-1*')],
    # #391 F2: the browser path-scope gate and canvas-complete skipped branch.
    'R391_BROWSER_GATE_TRUE_ONLY': [("if: needs.path-scope.outputs.browser != 'false'",
                                     "if: needs.path-scope.outputs.browser == 'true'")],
    'R391_DROP_BROWSER_NEEDS_PATH_SCOPE': [('    needs: path-scope\n', '')],
    'R391_DROP_CANVAS_SKIPPED_BRANCH': [(
        "      - name: Browser groups were skipped only because of the documented path scope\n"
        "        if: steps.scope.outputs.browser == 'false'\n"
        "        env:\n"
        "          BROWSER_RESULT: ${{ needs.browser.result }}\n"
        "        run: test \"$BROWSER_RESULT\" = skipped\n", '')],
}
path_scope_target = ('test_unittest_runner.BrowserPathScopeWiring.'
                     'test_browser_jobs_skip_only_on_explicit_path_scope_false')
evidence_modes = ('R348_DROP_LATEST_MEASURED_RUN', 'R348_REWRITE_RETAINED_MEASUREMENT',
                  'R348_LOWER_LATEST_MEASUREMENT', 'R378_DROP_FOURTH_MEASURED_RUN',
                  'R378_REWRITE_FOURTH_SOURCE', 'R378_LOWER_FOURTH_MEASUREMENT')
receipt_modes = ('R396_IGNORE_EXIT_ONLY_PROCESS_FAILURE', 'R396_ACCEPT_BOOLEAN_EXIT_CODE',
                 'R396_ACCEPT_EXIT_ONLY_FAKE_COUNT')
if mode in ('workspace-provenance-baseline', 'R396_ALLOW_DUPLICATE_LEGACY_COST',
            'R396_ALLOW_DUPLICATE_R14_COST', 'R396_OMIT_ADDED_RECEIPTS_FROM_DIGEST',
            'R396_DROP_WORKSPACE_WITHDRAWAL') or mode in receipt_modes:
    target = 'test_unittest_runner.NativeShardCoverage.test_workspace_receipt_provenance_rejects_named_mutations'
if (mode in ('measured-baseline', 'R348_REVERT_MEASURED_PROFILE', 'R348_REMOVE_SCENARIO_SWAP',
             'R380_REVERT_SINGLE_PAIR_SWEEP', 'R380_DROP_ADDED_SUITE_EVIDENCE',
             'R380_REMOVE_MULTISTART_SCREENING',
             'R379_DROP_R14_SUITE_EVIDENCE', 'R396_DROP_WORKSPACE_COSTS', 'R17_DROP_SUITE_EVIDENCE',
             'R12_DROP_SUITE_EVIDENCE', 'PF4A_DROP_SUITE_EVIDENCE', 'PF4A_DROP_ONE_SUITE')
        or mode in historical_workflow_replacements or mode in evidence_modes):
    target = 'test_unittest_runner.NativeShardCoverage.test_profile_balances_measured_work'
if mode in ('r14-baseline', 'R379_REVERT_SINGLE_START_ONE_SWEEP'):
    target = 'test_unittest_runner.NativeShardCoverage.test_r14_historical_budget'
if mode in ('provenance-baseline', 'R379_ALLOW_DUPLICATE_SOURCE',
            'R379_OMIT_R14_SOURCE_FROM_DIGEST', 'R17_OMIT_SOURCE_FROM_DIGEST',
            'PF4A_OMIT_SOURCE_FROM_DIGEST', 'PF4A_TAMPER_SOURCE_IDENTITY',
            'PF4A_ACCEPT_UNVALIDATED_EVIDENCE', 'PF4A_ALLOW_R12_DUPLICATE'):
    target = 'test_unittest_runner.NativeShardCoverage.test_added_suite_provenance_rejects_named_mutations'
if mode == 'path-scope-baseline' or mode.startswith('R391_'):
    target = path_scope_target
if mode == 'NSN_RESTRICT_ENVELOPE_GATE_TO_SIX':
    # Withdraw only the generalization: the gate is again tied to six shards.
    import inspect
    source = inspect.getsource(native_shards._scenario_owners)
    anchor = 'if count >= ENVELOPE_GATE_MIN_SHARDS:'
    assert source.count(anchor) == 1, 'NSN_ENVELOPE_GATE_WITHDRAWAL_SITE'
    exec(compile(source.replace(anchor, 'if count == 6:'), '<' + mode + '>', 'exec'),
         native_shards.__dict__)
# Each value: (module, function, anchor, replacement, ...) for one exec'd
# source edit that withdraws exactly one plan-cache guard.
plan_cache_source_modes = {
    # Default arguments no longer reach the fingerprint.
    'NSN_PLAN_CACHE_IGNORE_DEFAULTS': [
        ('native_shards', '_plan_fingerprint', 'enumerate(value.__defaults__ or ())', 'enumerate(())',
         'sorted((value.__kwdefaults__ or {}).items())', 'sorted({}.items())')],
    # A set literal's constant is hashed in hash-seed order again.
    'NSN_PLAN_CACHE_SEED_DEPENDENT_KEY': [
        ('native_shards', '_code_names',
         "        elif isinstance(const, frozenset):\n"
         "            # A set literal's repr follows the per-process hash seed.\n"
         "            h.update(repr(sorted(const, key=repr)).encode())\n", '')],
    # Names that resolve to builtins are no longer followed.
    'NSN_PLAN_CACHE_IGNORE_BUILTINS': [
        ('native_shards', '_plan_fingerprint', 'if n not in module and n in builtin)', 'if False)')],
    # Only the format is checked; recorded loads/peak are trusted.
    'NSN_PLAN_CACHE_SKIP_CONTENT_CHECK': [
        ('native_shards', '_plan_cache_valid',
         "return stored['loads'] == loads and stored['peak'] == max(max(load) for load in loads)",
         'return True')],
    # A repeated suite name collapses to its last value instead of refusing.
    'NSN_PLAN_CACHE_ALLOW_DUPLICATE_SUITE': [
        ('native_shards', '_plan_cache_read', ", object_pairs_hook=_unique_pairs)", ')')],
    # The proof reuses whatever an earlier run left in its cache directory.
    'NSN_PLAN_CACHE_KEEP_STALE': [
        ('native_sharding_mutation_check', 'plan_cache_dir',
         'shutil.rmtree(directory, ignore_errors=True)', 'pass')],
    # The cache lands inside the uploaded proof directory again.
    'NSN_PLAN_CACHE_UNDER_OUTPUT': [
        ('native_sharding_mutation_check', 'plan_cache_dir',
         "Path(tempfile.gettempdir()) / ('native-plan-cache-' + digest)", "Path(output) / 'plan-cache'")],
}
if mode == 'plan-cache-baseline' or mode.startswith('NSN_PLAN_CACHE_'):
    target = 'test_unittest_runner.NativeShardCoverage._assert_plan_cache_isolation'
    if mode == 'NSN_PLAN_CACHE_IGNORE_CODE':
        # Withdraw the code binding: every planner variant shares one key.
        native_shards._plan_fingerprint = lambda root: 'withdrawn'
    elif mode == 'NSN_PLAN_CACHE_IGNORE_SOURCE':
        # Withdraw the on-disk binding: editing the planner file keeps the key.
        native_shards._planner_source_digest = lambda: 'withdrawn'
    elif mode == 'NSN_PLAN_CACHE_PRODUCTION_READS':
        # The production runner starts reading the proof's cache directory.
        _run_all_path = pathlib.Path(run_all.__file__).resolve()
        _original_runner_read = pathlib.Path.read_text
        def runner_reads_cache(path, *args, **kwargs):
            value = _original_runner_read(path, *args, **kwargs)
            if path.resolve() == _run_all_path:
                value += "\nnative_shards.PLAN_CACHE_DIR = os.environ.get('NATIVE_PLAN_CACHE')\n"
            return value
        pathlib.Path.read_text = runner_reads_cache
    elif mode in plan_cache_source_modes:
        import importlib, inspect
        for module_name, function, *edits in plan_cache_source_modes[mode]:
            module = importlib.import_module(module_name)
            source = inspect.getsource(getattr(module, function))
            for anchor, replacement in zip(edits[::2], edits[1::2]):
                assert source.count(anchor) == 1, (mode, 'withdrawal site', anchor)
                source = source.replace(anchor, replacement)
            exec(compile(source, '<' + mode + '>', 'exec'), module.__dict__)
if mode == 'NSN_REVERT_CI_COUNT_TO_SIX':
    # The single source disagrees with the live workflow's count sites.
    native_shards.CI_SHARD_COUNT = 6
if mode == 'NSN_SHIFT_COUNT_WITH_WORKFLOW':
    # The single source and every live workflow count site move together to
    # 13: only the independent value pin can notice.
    _old, _new = native_shards.CI_SHARD_COUNT, native_shards.CI_SHARD_COUNT + 1
    _workflow_path = pathlib.Path('.github/workflows/integration-tests.yml').resolve()
    _shift_replacements = [
        ('shard: [' + ', '.join(str(i) for i in range(1, _old + 1)) + ']',
         'shard: [' + ', '.join(str(i) for i in range(1, _new + 1)) + ']'),
        ('matrix.shard }}/%d' % _old, 'matrix.shard }}/%d' % _new),
        ('max-parallel: %d' % _old, 'max-parallel: %d' % _new),
        ('--parts %d' % _old, '--parts %d' % _new)]
    _original_workflow_read = pathlib.Path.read_text
    def shifted_workflow(path, *args, **kwargs):
        value = _original_workflow_read(path, *args, **kwargs)
        if path.resolve() == _workflow_path:
            for before, after in _shift_replacements:
                assert before in value, ('NSN_SHIFT_COUNT_WITH_WORKFLOW anchor', before)
                value = value.replace(before, after)
        return value
    pathlib.Path.read_text = shifted_workflow
    native_shards.CI_SHARD_COUNT = _new
if mode == 'r03-provenance-baseline' or mode.startswith('R03_'):
    target = 'test_unittest_runner.NativeShardCoverage.test_r03_workspace_cost_provenance'
    import native_shard_workspace as workspace
    removed_guards = {
        'R03_IGNORE_SOURCE_PIN': ('R03_CI_ARTIFACT_SHA256:source',),
        'R03_IGNORE_FAILED_CHILD': ('R03_CI_ROW_PASS',),
        'R03_IGNORE_COUNT_MODE': ('R03_CI_ROW_COUNT',),
        'R03_IGNORE_OBSERVED_TIME': ('R03_CI_ROW_TIME',),
        'R03_IGNORE_PLANNING_MARGIN': ('R03_CI_PLANNING_MARGIN',),
        'R03_ALLOW_DUPLICATE_ROW': ('R03_CI_DUPLICATE_OBSERVATION',),
        'R03_IGNORE_BINARY_SOURCE': ('R03_CI_BINARY_SOURCE_PIN', 'R03_CI_BINARY_FINGERPRINT'),
        'R03_IGNORE_RUNTIME_SOURCE': ('R03_CI_SOURCE_CLOSURE',),
        'R03_IGNORE_ORIGINAL_ROW': ('R03_CI_ORIGINAL_ROW_BINDING',),
        'R03_IGNORE_RUNNER_IDENTITY': ('R03_CI_RUNNER_IDENTITY',),
        'R03_RELABEL_WORKSPACE_AS_CI': ('R03_CI_WORKSPACE_SOURCE',),
    }
    if mode in removed_guards:
        original_require = workspace.require
        def withdrawn_require(condition, marker):
            if marker not in removed_guards[mode]:
                original_require(condition, marker)
        workspace.require = withdrawn_require
    elif mode == 'R03_DROP_STDOUT_VALIDATION':
        workspace.validate_stdout = lambda record, directory: None
    elif mode == 'R03_DROP_CHILD_REPORT_VALIDATION':
        workspace.validate_child = lambda entry, directory: None
    elif mode == 'R03_ALLOW_CROSS_SOURCE_DUPLICATE':
        from unittest import mock
        original_added = native_shards.added_suite_costs
        def duplicate_workspace():
            addition = native_shards.added_r03_suite_costs()
            with mock.patch.object(native_shards, 'added_r03_suite_costs', return_value={}):
                original = original_added()
            return {**original, **addition}
        native_shards.added_suite_costs = duplicate_workspace
    elif mode == 'R03_OMIT_SOURCE_FROM_DIGEST':
        import hashlib
        # Merge with main (#430 R12, #429 PF-4A): omit only the R03 source from the
        # complete merged digest list, keeping every other source in its order.
        native_shards.profile_digest = lambda: hashlib.sha256(b'\0'.join(
            path.read_bytes().replace(b'\r\n', b'\n') for path in
            (native_shards.TIMINGS, native_shards.ADDED_EVIDENCE,
             native_shards.ADDED_R14_EVIDENCE, native_shards.ADDED_RECEIPTS,
             native_shards.ADDED_R17_EVIDENCE, native_shards.ADDED_R12_RECEIPTS,
             native_shards.ADDED_PF4A_EVIDENCE))).hexdigest()
    elif mode == 'R03_DROP_SUITE_EVIDENCE':
        target = 'test_unittest_runner.NativeShardCoverage.test_profile_balances_measured_work'
        # R386 (same as R12/PF-4A above): the registry would otherwise mask the
        # dropped historical source; remove exactly those suites from the guard.
        drop_added_suites(native_shards.added_r03_suite_costs())
        native_shards.added_r03_suite_costs = lambda: {}
    elif mode == 'R03_DROP_EXPECTED_ENTRIES':
        target = 'test_unittest_runner.NativeShardCoverage.test_partition_covers_actual_suite_registry_once'
        # R386: the retired run_all.expected.json is no longer read; intercept
        # run_all.load_expected exactly like R17/R12/PF-4A's withdrawals.
        original_expected = run_all.load_expected
        def missing_r03_expected():
            data, error = original_expected()
            for name in ('py:test_framing_template', 'node:framing_recipe_project_store',
                         'node:framing_template_session', 'node:framing_template_browser_scope'):
                data['suites'].pop(name)
            return data, error
        run_all.load_expected = missing_r03_expected
    elif mode == 'R03_CONTAMINATE_HISTORICAL_UNIVERSE':
        target = 'test_unittest_runner.NativeShardCoverage.test_profile_balances_measured_work'
        original_partition = native_shards.partition_suites
        def contaminated(suites, count, weights=None):
            suites = list(suites)
            if weights is not None and count == 3 and len(suites) == 328:  # merged historical universe (pre-R12/PF-4A/R03)
                suites.append(next(s for s in run_all.build_suites() if s.name == 'py:test_framing_template'))
            return original_partition(suites, count, weights)
        native_shards.partition_suites = contaminated
    elif mode == 'R03_DROP_PRIOR_SUITE':
        original_registry = run_all.build_suites
        run_all.build_suites = lambda: [s for s in original_registry() if s.name != 'py:test_boundary_pair_host']
if mode in ('r12-provenance-baseline', 'R12_OMIT_SOURCE_FROM_DIGEST', 'R12_ACCEPT_FAILED_CHILD',
            'R12_ALLOW_DUPLICATE_SOURCE', 'R12_RESTORE_PRE_REPAIR_COSTS'):
    target = 'test_unittest_runner.NativeShardCoverage.test_r12_receipt_provenance_rejects_named_mutations'
if mode == 'r443-r396-baseline' or mode.startswith('R443F_R396_'):
    target = 'test_unittest_runner.NativeShardCoverage.test_workspace_historical_budget'
    if mode == 'R443F_R396_RESTORE_UNPROJECTED_SOURCE':
        import inspect, textwrap, test_unittest_runner as checks
        original = checks.NativeShardCoverage.test_workspace_historical_budget
        source = textwrap.dedent(inspect.getsource(original))
        projection = 'set(added) - fragment_additions'
        assert source.count(projection) == 1, 'R443F_R396_WITHDRAWAL_SITE'
        namespace = dict(vars(checks))
        exec(compile(source.replace(projection, 'set(added)', 1),
                     '<R443F_R396_RESTORE_UNPROJECTED_SOURCE>', 'exec'), namespace)
        checks.NativeShardCoverage.test_workspace_historical_budget = namespace[original.__name__]
    elif mode == 'R443F_R396_DROP_HISTORICAL_COST':
        drop_added_suites({'node:workspace_view_state'})
    elif mode == 'R443F_R396_DROP_HISTORICAL_SUITE':
        original_registry = run_all.build_suites
        run_all.build_suites = lambda: [s for s in original_registry() if s.name != 'node:cdp_settle']
    elif mode == 'R443F_R396_ADMIT_UNKNOWN_HISTORICAL_COST':
        original_added = native_shards.added_suite_costs
        native_shards.added_suite_costs = lambda: {
            **original_added(), 'node:r443_unregistered_historical': 1000}
if mode == 'R348_REVERT_MEASURED_PROFILE':
    original = native_shards.partition_suites
    def legacy(suites, count, weights=None):
        if weights is None:
            weights = native_shards.timing_weights()
            profile = json.loads(native_shards.TIMINGS.read_text(encoding='utf-8'))
            weights.update({name: row['planning_weight_ms']
                            for name, row in profile['supplemental'].items()})
        return original(suites, count, weights)
    native_shards.partition_suites = legacy
elif mode == 'R348_REMOVE_SCENARIO_SWAP':
    native_shards._improve_scenarios = lambda parts, loads, costs: None
elif mode == 'R380_REVERT_SINGLE_PAIR_SWEEP':
    native_shards._improve_scenarios = native_shards._swap_scenarios
elif mode == 'R380_REMOVE_MULTISTART_SCREENING':
    def single_start(parts, loads, costs):
        for _ in range(2):
            native_shards._swap_scenarios(parts, loads, costs)
        for _ in range(4):
            native_shards._exchange_scenarios(parts, loads, costs)
            native_shards._swap_scenarios(parts, loads, costs)
    native_shards._improve_scenarios = single_start
elif mode == 'R380_DROP_ADDED_SUITE_EVIDENCE':
    native_shards.added_suite_costs = lambda: {}
elif mode == 'R379_REVERT_SINGLE_START_ONE_SWEEP':
    def original_owners(suites, count, profiles):
        costs = {s.name: [p.get(s.name, 1000) for p in profiles] for s in suites}
        parts, loads = native_shards._greedy_scenarios(costs, count)
        native_shards._swap_scenarios(parts, loads, costs)
        return {name: i for i, part in enumerate(parts) for name in part}
    native_shards._scenario_owners = original_owners
elif mode == 'R379_DROP_R14_SUITE_EVIDENCE':
    drop_added_suites(native_shards.added_r14_suite_costs())
    native_shards.added_r14_suite_costs = lambda: {}
elif mode == 'R379_ALLOW_DUPLICATE_SOURCE':
    def duplicate_r14_source():
        legacy = native_shards._legacy_added_suite_costs()
        r14 = native_shards.added_r14_suite_costs()
        receipts = native_shards.added_receipt_costs()
        if (legacy.keys() | r14.keys()) & receipts.keys():
            raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_LEGACY_SUITE')
        r17 = native_shards.added_r17_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
            raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        r12 = native_shards.added_r12_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & r12.keys():
            raise ValueError('R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        pf4a = native_shards.added_pf4a_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys()) & pf4a.keys():
            raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        # Merge with R03: keep the later seventh source unchanged.
        r03 = native_shards.added_r03_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
            raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
        return {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    native_shards.added_suite_costs = duplicate_r14_source
elif mode == 'R379_OMIT_R14_SOURCE_FROM_DIGEST':
    import hashlib
    native_shards.profile_digest = lambda: hashlib.sha256(
        native_shards.TIMINGS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R17_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_PF4A_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
elif mode == 'R396_DROP_WORKSPACE_COSTS':
    drop_added_suites(native_shards.added_receipt_costs())
    native_shards.added_receipt_costs = lambda: {}
elif mode == 'R396_ALLOW_DUPLICATE_LEGACY_COST':
    def duplicate_workspace_legacy_source():
        legacy = native_shards._legacy_added_suite_costs()
        r14 = native_shards.added_r14_suite_costs()
        receipts = native_shards.added_receipt_costs()
        if legacy.keys() & r14.keys():
            raise ValueError('R379_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        if r14.keys() & receipts.keys():
            raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_R14_SUITE')
        r17 = native_shards.added_r17_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
            raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        r12 = native_shards.added_r12_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & r12.keys():
            raise ValueError('R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        pf4a = native_shards.added_pf4a_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys()) & pf4a.keys():
            raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        # Merge with R03: keep the later seventh source unchanged.
        r03 = native_shards.added_r03_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
            raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
        return {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    native_shards.added_suite_costs = duplicate_workspace_legacy_source
elif mode == 'R396_ALLOW_DUPLICATE_R14_COST':
    def duplicate_workspace_r14_source():
        legacy = native_shards._legacy_added_suite_costs()
        r14 = native_shards.added_r14_suite_costs()
        receipts = native_shards.added_receipt_costs()
        if legacy.keys() & r14.keys():
            raise ValueError('R379_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        if legacy.keys() & receipts.keys():
            raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_LEGACY_SUITE')
        r17 = native_shards.added_r17_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
            raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        r12 = native_shards.added_r12_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & r12.keys():
            raise ValueError('R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        pf4a = native_shards.added_pf4a_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys()) & pf4a.keys():
            raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        # Merge with R03: keep the later seventh source unchanged.
        r03 = native_shards.added_r03_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
            raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
        return {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    native_shards.added_suite_costs = duplicate_workspace_r14_source
elif mode == 'R396_OMIT_ADDED_RECEIPTS_FROM_DIGEST':
    import hashlib
    native_shards.profile_digest = lambda: hashlib.sha256(
        native_shards.TIMINGS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R14_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R17_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_PF4A_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
elif mode == 'R379_DROP_R14_EXPECTED_ENTRIES':
    original_expected = run_all.load_expected
    def missing_r14_expected():
        data, error = original_expected()
        for name in ('node:r14_app', 'node:r14_host', 'py:test_r14_browser_receipt'):
            data['suites'].pop(name)
        return data, error
    run_all.load_expected = missing_r14_expected
if mode == 'R396_DROP_WORKSPACE_EXPECTED_ENTRIES':
    original_expected = run_all.load_expected
    def missing_workspace_expected():
        data, error = original_expected()
        for name in ('node:workspace_view_state', 'py:test_workspace_view_server',
                     'py:test_workspace_view', 'node:workspace_context_menu_state'):
            data['suites'].pop(name)
        return data, error
    run_all.load_expected = missing_workspace_expected
elif mode in receipt_modes:
    original_receipt_read = pathlib.Path.read_text
    def ignored_receipt_guard(path, *args, **kwargs):
        value = original_receipt_read(path, *args, **kwargs)
        if path.resolve() == native_shards.ADDED_RECEIPTS.resolve():
            data = json.loads(value)
            for source in data['runs']:
                for shard in source['shards']:
                    for entry in shard['observations']:
                        row = entry['row']
                        if row['counted']:
                            continue
                        if (mode == 'R396_IGNORE_EXIT_ONLY_PROCESS_FAILURE'
                                and type(row['process_exit_code']) is int
                                and row['process_exit_code'] == 1):
                            row['process_exit_code'] = 0
                        elif (mode == 'R396_ACCEPT_BOOLEAN_EXIT_CODE'
                              and type(row['process_exit_code']) is bool):
                            row['process_exit_code'] = int(row['process_exit_code'])
                        elif mode == 'R396_ACCEPT_EXIT_ONLY_FAKE_COUNT':
                            row['total'] = 0
            value = json.dumps(data)
        return value
    pathlib.Path.read_text = ignored_receipt_guard
elif mode == 'R396_DROP_WORKSPACE_WITHDRAWAL':
    original_catalog_read = pathlib.Path.read_text
    catalog_path = pathlib.Path('tests/native_sharding_mutation_check.py').resolve()
    def dropped_catalog_entry(path, *args, **kwargs):
        value = original_catalog_read(path, *args, **kwargs)
        if path.resolve() == catalog_path:
            anchor = "        'R396_DROP_WORKSPACE_COSTS': ('measured-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),\n"
            assert value.count(anchor) == 1, 'mutation catalog anchor missing'
            value = value.replace(anchor, '')
        return value
    pathlib.Path.read_text = dropped_catalog_entry
elif mode == 'R17_DROP_SUITE_EVIDENCE':
    drop_added_suites(native_shards.added_r17_suite_costs())
    native_shards.added_r17_suite_costs = lambda: {}
elif mode == 'R17_OMIT_SOURCE_FROM_DIGEST':
    import hashlib
    native_shards.profile_digest = lambda: hashlib.sha256(
        native_shards.TIMINGS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R14_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_PF4A_EVIDENCE.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
elif mode == 'R17_DROP_EXPECTED_ENTRIES':
    original_expected = run_all.load_expected
    def missing_r17_expected():
        data, error = original_expected()
        for name in ('py:test_boundary_pair_host', 'node:boundary_pair_ui',
                     'node:boundary_pair_project', 'node:boundary_pair_browser_scope'):
            data['suites'].pop(name)
        return data, error
    run_all.load_expected = missing_r17_expected
elif mode == 'R12_DROP_SUITE_EVIDENCE':
    drop_added_suites(native_shards.added_r12_suite_costs())
    native_shards.added_r12_suite_costs = lambda: {}
elif mode == 'R12_RESTORE_PRE_REPAIR_COSTS':
    original_r12_costs = native_shards.added_r12_suite_costs
    def pre_repair_r12_costs():
        costs = original_r12_costs()
        costs.update({'py:test_space_profile_runs': 100000,
                      'py:test_space_profile_update': 150000})
        return costs
    native_shards.added_r12_suite_costs = pre_repair_r12_costs
elif mode == 'R12_OMIT_SOURCE_FROM_DIGEST':
    import hashlib
    native_shards.profile_digest = lambda: hashlib.sha256(b'\0'.join(
        path.read_bytes().replace(b'\r\n', b'\n') for path in
        (native_shards.TIMINGS, native_shards.ADDED_EVIDENCE, native_shards.ADDED_R14_EVIDENCE,
         native_shards.ADDED_RECEIPTS, native_shards.ADDED_R17_EVIDENCE,
         native_shards.ADDED_PF4A_EVIDENCE))).hexdigest()
elif mode == 'R12_ALLOW_DUPLICATE_SOURCE':
    def duplicate_r12_source():
        legacy = native_shards._legacy_added_suite_costs()
        r14 = native_shards.added_r14_suite_costs()
        receipts = native_shards.added_receipt_costs()
        if legacy.keys() & r14.keys():
            raise ValueError('R379_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        if (legacy.keys() | r14.keys()) & receipts.keys():
            raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_LEGACY_SUITE')
        r17 = native_shards.added_r17_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
            raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        r12 = native_shards.added_r12_suite_costs()
        pf4a = native_shards.added_pf4a_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys()) & pf4a.keys():
            raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        # Merge with R03: keep the later seventh source unchanged.
        r03 = native_shards.added_r03_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
            raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
        return {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    native_shards.added_suite_costs = duplicate_r12_source
elif mode == 'R12_ACCEPT_FAILED_CHILD':
    original_r12_read = pathlib.Path.read_text
    def accept_failed_r12_child(path, *args, **kwargs):
        value = original_r12_read(path, *args, **kwargs)
        if path.resolve() == native_shards.ADDED_R12_RECEIPTS.resolve():
            data = json.loads(value)
            for source in data['runs']:
                for shard in source['shards']:
                    for entry in shard['observations']:
                        row = entry['row']
                        if type(row['process_exit_code']) is int and row['process_exit_code'] == 1:
                            row['process_exit_code'] = 0
            value = json.dumps(data)
        return value
    pathlib.Path.read_text = accept_failed_r12_child
elif mode == 'R12_DROP_EXPECTED_ENTRIES':
    original_expected = run_all.load_expected
    def missing_r12_expected():
        data, error = original_expected()
        for name in ('py:test_space_profile_runs', 'py:test_space_profile_update',
                         'py:test_r12_browser_evidence', 'node:space_profile_ui',
                         'node:space_profile_view', 'node:space_profile_update_ui',
                         'node:profile_space_browser_contract'):
            data['suites'].pop(name)
        return data, error
    run_all.load_expected = missing_r12_expected
elif mode == 'PF4A_ALLOW_R12_DUPLICATE':
    def duplicate_pf4a_r12_source():
        legacy = native_shards._legacy_added_suite_costs()
        r14 = native_shards.added_r14_suite_costs()
        receipts = native_shards.added_receipt_costs()
        if legacy.keys() & r14.keys():
            raise ValueError('R379_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        if (legacy.keys() | r14.keys()) & receipts.keys():
            raise ValueError('R396_ADDED_RECEIPT_DUPLICATE_LEGACY_SUITE')
        r17 = native_shards.added_r17_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys()) & r17.keys():
            raise ValueError('R17_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        r12 = native_shards.added_r12_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & r12.keys():
            raise ValueError('R12_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        pf4a = native_shards.added_pf4a_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys()) & pf4a.keys():
            raise ValueError('PF4A_NEW_SUITE_UNIQUE_ACROSS_SOURCES')
        # Merge with R03: keep the later seventh source unchanged; only the
        # PF-4A x R12 duplicate check above is withdrawn.
        r03 = native_shards.added_r03_suite_costs()
        if (legacy.keys() | r14.keys() | receipts.keys() | r17.keys() | r12.keys() | pf4a.keys()) & r03.keys():
            raise ValueError('R03_CI_UNIQUE_ACROSS_SOURCES')
        return {**legacy, **r14, **receipts, **r17, **r12, **pf4a, **r03}
    native_shards.added_suite_costs = duplicate_pf4a_r12_source
elif mode == 'PF4A_DROP_SUITE_EVIDENCE':
    drop_added_suites(native_shards.added_pf4a_suite_costs())
    native_shards.added_pf4a_suite_costs = lambda: {}
elif mode in ('PF4A_DROP_ONE_SUITE', 'PF4A_TAMPER_SOURCE_IDENTITY'):
    if mode == 'PF4A_DROP_ONE_SUITE':
        drop_added_suites(['node:panel_fill_grid_ui'])
    # Mutate only this child's in-memory read of the PF-4A source file.
    original_pf4a_read = pathlib.Path.read_text
    def mutated_pf4a_read(path, *args, **kwargs):
        value = original_pf4a_read(path, *args, **kwargs)
        if path.resolve() == native_shards.ADDED_PF4A_EVIDENCE.resolve():
            data = json.loads(value)
            if mode == 'PF4A_DROP_ONE_SUITE':
                data['observations'] = [row for row in data['observations']
                                        if row['name'] != 'node:panel_fill_grid_ui']
            else:
                data['source_head'] = '0' * 40
            value = json.dumps(data)
        return value
    pathlib.Path.read_text = mutated_pf4a_read
elif mode == 'PF4A_OMIT_SOURCE_FROM_DIGEST':
    import hashlib
    native_shards.profile_digest = lambda: hashlib.sha256(
        native_shards.TIMINGS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R14_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_RECEIPTS.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R17_EVIDENCE.read_bytes().replace(b'\r\n', b'\n') + b'\0' +
        native_shards.ADDED_R12_RECEIPTS.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
elif mode == 'PF4A_ACCEPT_UNVALIDATED_EVIDENCE':
    # Withdraw only PF-4A's use of the shared validator: understated upper
    # bounds, failed suites, unverified sources etc. would then be accepted.
    def unvalidated_pf4a():
        data = json.loads(native_shards.ADDED_PF4A_EVIDENCE.read_text(encoding='utf-8'))
        return {row['name']: row['planning_upper_ms'] for row in data.get('observations', [])
                if type(row) is dict and 'name' in row and 'planning_upper_ms' in row}
    native_shards.added_pf4a_suite_costs = unvalidated_pf4a
elif mode == 'PF4A_DROP_EXPECTED_ENTRIES':
    original_expected = run_all.load_expected
    def missing_pf4a_expected():
        data, error = original_expected()
        for name in ('py:test_panel_fill_grid_transaction', 'node:panel_fill_grid_ui'):
            data['suites'].pop(name)
        return data, error
    run_all.load_expected = missing_pf4a_expected
if mode in current_workflow_replacements or mode in evidence_modes:
    # Mutate only this child's in-memory file read; never rewrite the checkout.
    original_read = pathlib.Path.read_text
    workflow_path = pathlib.Path('.github/workflows/integration-tests.yml').resolve()
    timings_path = native_shards.TIMINGS.resolve()
    def mutated_read(path, *args, **kwargs):
        value = original_read(path, *args, **kwargs)
        if mode in current_workflow_replacements and path.resolve() == workflow_path:
            for before, after in current_workflow_replacements[mode]:
                if before not in value:
                    raise RuntimeError('mutation anchor missing: ' + before)
                value = value.replace(before, after)
        elif mode in evidence_modes and path.resolve() == timings_path:
            profile = json.loads(value)
            if mode == 'R348_DROP_LATEST_MEASURED_RUN':
                profile['measured_runs'].pop(2)
            elif mode == 'R348_LOWER_LATEST_MEASUREMENT':
                profile['measured_runs'][2]['shards'][0]['timings_ms']['py:test_geo261_timber_capacity_host'] = 1
            elif mode == 'R378_DROP_FOURTH_MEASURED_RUN':
                profile['measured_runs'].pop(3)
            elif mode == 'R378_REWRITE_FOURTH_SOURCE':
                profile['measured_runs'][3]['source_checkout'] = '0' * 40
            elif mode == 'R378_LOWER_FOURTH_MEASUREMENT':
                profile['measured_runs'][3]['shards'][0]['timings_ms']['py:test_geo261_timber_capacity_host'] = 1
            else:
                profile['measured_runs'][0]['source_checkout'] = '0' * 40
            value = json.dumps(profile)
        return value
    pathlib.Path.read_text = mutated_read
if mode in ('receipt-baseline', 'R378_RELAX_RECEIPT_LIMIT', 'R378_ACCEPT_RECEIPT_AT_LIMIT',
            'NSN_ALLOW_DUPLICATE_SHARD_INDEX'):
    target = 'test_unittest_runner.NativeShardCoverage.test_cross_shard_report_requires_all_rows'
    if mode != 'receipt-baseline':
        import native_shard_receipts
        source_path = pathlib.Path(native_shard_receipts.__file__)
        source = source_path.read_text(encoding='utf-8')
        if mode == 'NSN_ALLOW_DUPLICATE_SHARD_INDEX':
            # Withdraw only the identity-stage duplicate check; the row
            # Counter stays, so the receipt is still refused, but later.
            anchor, replacement = ' or index in seen\n', '\n'
        else:
            anchor = "report['seconds'] < 1200"
            replacement = ("report['seconds'] < 1201" if mode == 'R378_RELAX_RECEIPT_LIMIT'
                           else "report['seconds'] <= 1200")
        assert source.count(anchor) == 1
        exec(compile(source.replace(anchor, replacement), str(source_path), 'exec'),
             native_shard_receipts.__dict__)
import test_unittest_runner
if mode in historical_workflow_replacements:
    # Preserve every old four-shard mutation against the frozen four-shard
    # fixture; R378 six-shard mutants use the frozen six-shard fixture below and
    # NSN mutants operate on the live workflow.
    value = test_unittest_runner.HISTORICAL_FOUR_NATIVE_WORKFLOW
    for before, after in historical_workflow_replacements[mode]:
        if before not in value:
            raise RuntimeError('historical mutation anchor missing: ' + before)
        value = value.replace(before, after)
    test_unittest_runner.HISTORICAL_FOUR_NATIVE_WORKFLOW = value
if mode in historical_six_workflow_replacements:
    value = test_unittest_runner.HISTORICAL_SIX_NATIVE_WORKFLOW
    for before, after in historical_six_workflow_replacements[mode]:
        if before not in value:
            raise RuntimeError('historical six mutation anchor missing: ' + before)
        value = value.replace(before, after)
    test_unittest_runner.HISTORICAL_SIX_NATIVE_WORKFLOW = value
suite = unittest.defaultTestLoader.loadTestsFromName(target)
result = unittest.TextTestRunner(verbosity=2).run(suite)
markers = ('R443_NATIVE_SWAP_REJECTED_TRIAL_CAPACITY',
           'R443_NATIVE_EXCHANGE_REJECTED_TRIAL_CAPACITY',
           'R443_NATIVE_SWAP_EQUAL_PEAK_REMAINS_ELIGIBLE',
           'R443_NATIVE_EXCHANGE_EQUAL_PEAK_REMAINS_ELIGIBLE',
           'R348_MEASURED_RECEIPT_BUDGET', 'R348_FOUR_NATIVE_WORKFLOW',
           'R348_RETAINED_MEASURED_EVIDENCE', 'R348_FOUR_SHARDS_COVER_FULL_REGISTRY',
           'R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'R378_SIX_NATIVE_WORKFLOW',
           'R378_SIX_SHARDS_COVER_FULL_REGISTRY', 'R378_RETAINED_MEASURED_EVIDENCE',
           'R378_SIX_NATIVE_RECEIPT_LIMIT', 'R378_MEASURED_RECEIPT_BUDGET',
           'R379_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'R379_COMPLETE_EXPECTED_REGISTRY',
           'R379_ADDED_SUITE_MUTATION_cross-source-duplicate',
           'R379_PROFILE_DIGEST_BINDS_R14_SOURCE',
           'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'R396_COMPLETE_EXPECTED_REGISTRY',
           'R396_ADDED_RECEIPT_failed-child', 'R396_ADDED_RECEIPT_bool-exit',
           'R396_ADDED_RECEIPT_fake-exit-only-count', 'R396_ADDED_RECEIPT_duplicate-legacy',
           'R396_PROFILE_DIGEST_BINDS_ADDED_RECEIPTS', 'R396_NAMED_WITHDRAWALS_RETAINED',
           'R396_ADDED_RECEIPT_duplicate-r14', 'R396_HISTORICAL_321_REGISTRY',
           'R17_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'R17_COMPLETE_EXPECTED_REGISTRY',
           'R17_PROFILE_DIGEST_BINDS_R17_SOURCE',
           'R12_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'R12_COMPLETE_EXPECTED_REGISTRY',
           'R12_PROFILE_DIGEST_BINDS_ORIGINAL_RECEIPTS', 'R12_ADDED_RECEIPT_failed-child',
           'R12_ADDED_RECEIPT_cross-source-duplicate', 'R12_ADDED_SUITE_PLANNING_UPPER_BOUNDS',
           'PF4A_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS', 'PF4A_COMPLETE_EXPECTED_REGISTRY',
           'PF4A_PROFILE_DIGEST_BINDS_PF4A_SOURCE', 'PF4A_SOURCE_IDENTITY',
           'PF4A_ADDED_SUITE_MUTATION_', 'PF4A_ADDED_SUITE_MUTATION_cross-r12-duplicate',
           'R391_BROWSER_PATH_SCOPE_WIRING',
           'R03_NEW_SUITES_HAVE_SOURCE_BOUND_WORKSPACE_RECEIPTS', 'R03_COMPLETE_EXPECTED_REGISTRY',
           'R03_CI_GUARD_SOURCE_PIN', 'R03_CI_GUARD_STDOUT', 'R03_CI_GUARD_PASS',
           'R03_CI_GUARD_COUNT', 'R03_CI_GUARD_TIME', 'R03_CI_GUARD_MARGIN',
           'R03_CI_GUARD_DUPLICATE', 'R03_CI_GUARD_BINARY_SOURCE', 'R03_CI_GUARD_ORIGINAL_ROW',
           'R03_CI_GUARD_RUNNER', 'R03_CI_GUARD_SOURCE_REQUIRED', 'R03_CI_GUARD_CROSS_SOURCE',
           'R03_CI_GUARD_PROFILE_DIGEST', 'R03_PRIOR_324_REGISTRY_UNCHANGED',
           'R03_HISTORICAL_WEIGHT_UNIVERSE', 'R03_CI_GUARD_CHILD_REPORT', 'R03_CI_GUARD_RUNTIME_SOURCE',
           'NSN_CI_NATIVE_WORKFLOW', 'NSN_CI_SHARDS_COVER_FULL_REGISTRY',
           'NSN_ENVELOPE_GATE_EVERY_CI_COUNT', 'NSN_CI_MEASURED_RECEIPT_BUDGET',
           'NSN_CI_NATIVE_RECEIPTS_REQUIRED', 'NSN_CI_NATIVE_RECEIPT_LIMIT',
           'NSN_PLAN_CACHE_ISOLATION', 'NSN_DUPLICATE_SHARD_RECEIPT_IDENTITY',
           'NSN_CI_SHARD_COUNT_PINNED')
row = dict(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
           skips=len(result.skipped), failure_ids=[case.id() for case,_ in result.failures],
           assertion_failure=all('AssertionError' in text for _,text in result.failures), removed=removed,
           budget_failure=all('R348_MEASURED_RECEIPT_BUDGET' in text for _,text in result.failures),
           failure_markers=[marker for marker in markers
                            if result.failures and all(marker in text for _, text in result.failures)],
           plan_cache=dict(native_shards.PLAN_CACHE_STATS))
pathlib.Path(output).write_text(json.dumps(row, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
raise SystemExit(0 if result.wasSuccessful() else 1)
'''


def plan_cache_dir(output):
    """NSN: an emptied plan cache for one proof run, outside the uploaded --output."""
    digest = hashlib.sha256(str(Path(output).resolve()).encode('utf-8')).hexdigest()[:16]
    directory = Path(tempfile.gettempdir()) / ('native-plan-cache-' + digest)
    shutil.rmtree(directory, ignore_errors=True)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    proof_group = parser.add_mutually_exclusive_group()
    proof_group.add_argument('--r03', action='store_true',
                        help='run the independent R03 workspace-provenance proof; leave the existing coverage job unchanged')
    proof_group.add_argument('--r443-r396', action='store_true',
                        help='prove the R396 historical projection and retained cost/suite negative controls')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    proof_started = time.monotonic()
    proof_started_at = datetime.now(timezone.utc).isoformat()
    rows = []
    # NSN: one plan cache per proof run, emptied at the start, kept outside
    # the uploaded --output, and removed when the proof ends.
    # (atexit keeps main() a single function: R396 reads its catalog by AST.)
    cache = plan_cache_dir(args.output)
    atexit.register(shutil.rmtree, cache, ignore_errors=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8',
               NATIVE_PLAN_CACHE=str(cache))
    clock_lock = Lock()

    def run_child(stem, mode):
        report, log = args.output/(stem+'.json'), args.output/(stem+'.log')
        started_at = datetime.now(timezone.utc).isoformat()
        started = time.monotonic()
        with log.open('wb') as stream:
            result = subprocess.run([sys.executable, '-B', '-c', PROGRAM, mode, str(report.resolve())],
                                    env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=60)
        timing = dict(started_at=started_at, finished_at=datetime.now(timezone.utc).isoformat(),
                      seconds=round(time.monotonic()-started, 6))
        row = json.loads(report.read_text(encoding='utf-8'))
        row['timing'] = timing
        report.write_text(json.dumps(row, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        # Keep original child logs and each real run; make future attribution
        # possible even when a later step exhausts the five-minute job budget.
        with clock_lock:
            print(json.dumps(dict(event='native-sharding-child', stem=stem, mode=mode,
                                  exit=result.returncode, **timing)), flush=True)
        return result, row

    initial = [] if args.r03 or args.r443_r396 else [('baseline','baseline',0), ('removed','drop-one-suite',1), ('restored','baseline',0)]
    for label, mode, expected in initial:
        result, row = run_child(label, mode)
        assert result.returncode == expected and row['tests'] == 1 and row['errors'] == row['skips'] == 0, row
        assert row['failures'] == expected, row
        if expected:
            assert len(row['removed']) == 1 and row['assertion_failure']
            assert row['failure_ids'] == ['test_unittest_runner.NativeShardCoverage.test_partition_covers_actual_suite_registry_once']
        rows.append(dict(label=label, exit=result.returncode, **row))
    mutations = {
        'R443_RESTORE_SWAP_TRIAL_SCORING': ('capacity-baseline', 'R443_NATIVE_SWAP_REJECTED_TRIAL_CAPACITY'),
        'R443_RESTORE_EXCHANGE_TRIAL_SCORING': ('capacity-baseline', 'R443_NATIVE_EXCHANGE_REJECTED_TRIAL_CAPACITY'),
        'R443_REJECT_EQUAL_SWAP_PEAK': ('capacity-baseline', 'R443_NATIVE_SWAP_EQUAL_PEAK_REMAINS_ELIGIBLE'),
        'R443_REJECT_EQUAL_EXCHANGE_PEAK': ('capacity-baseline', 'R443_NATIVE_EXCHANGE_EQUAL_PEAK_REMAINS_ELIGIBLE'),
        'R379_REVERT_SINGLE_START_ONE_SWEEP': ('r14-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R379_DROP_R14_SUITE_EVIDENCE': ('measured-baseline', 'R379_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R379_DROP_R14_EXPECTED_ENTRIES': ('baseline', 'R379_COMPLETE_EXPECTED_REGISTRY'),
        'R379_ALLOW_DUPLICATE_SOURCE': ('provenance-baseline', 'R379_ADDED_SUITE_MUTATION_cross-source-duplicate'),
        'R379_OMIT_R14_SOURCE_FROM_DIGEST': ('provenance-baseline', 'R379_PROFILE_DIGEST_BINDS_R14_SOURCE'),
        'R17_DROP_SUITE_EVIDENCE': ('measured-baseline', 'R17_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R17_DROP_EXPECTED_ENTRIES': ('baseline', 'R17_COMPLETE_EXPECTED_REGISTRY'),
        'R17_OMIT_SOURCE_FROM_DIGEST': ('provenance-baseline', 'R17_PROFILE_DIGEST_BINDS_R17_SOURCE'),
        'R12_DROP_SUITE_EVIDENCE': ('measured-baseline', 'R12_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R12_DROP_EXPECTED_ENTRIES': ('baseline', 'R12_COMPLETE_EXPECTED_REGISTRY'),
        'R12_OMIT_SOURCE_FROM_DIGEST': ('r12-provenance-baseline', 'R12_PROFILE_DIGEST_BINDS_ORIGINAL_RECEIPTS'),
        'R12_ACCEPT_FAILED_CHILD': ('r12-provenance-baseline', 'R12_ADDED_RECEIPT_failed-child'),
        'R12_ALLOW_DUPLICATE_SOURCE': ('r12-provenance-baseline', 'R12_ADDED_RECEIPT_cross-source-duplicate'),
        'R12_RESTORE_PRE_REPAIR_COSTS': ('r12-provenance-baseline', 'R12_ADDED_SUITE_PLANNING_UPPER_BOUNDS'),
        'PF4A_ALLOW_R12_DUPLICATE': ('provenance-baseline', 'PF4A_ADDED_SUITE_MUTATION_cross-r12-duplicate'),
        'PF4A_DROP_SUITE_EVIDENCE': ('measured-baseline', 'PF4A_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'PF4A_DROP_ONE_SUITE': ('measured-baseline', 'PF4A_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'PF4A_DROP_EXPECTED_ENTRIES': ('baseline', 'PF4A_COMPLETE_EXPECTED_REGISTRY'),
        'PF4A_OMIT_SOURCE_FROM_DIGEST': ('provenance-baseline', 'PF4A_PROFILE_DIGEST_BINDS_PF4A_SOURCE'),
        'PF4A_TAMPER_SOURCE_IDENTITY': ('provenance-baseline', 'PF4A_SOURCE_IDENTITY'),
        'PF4A_ACCEPT_UNVALIDATED_EVIDENCE': ('provenance-baseline', 'PF4A_ADDED_SUITE_MUTATION_'),
        'R348_REVERT_MEASURED_PROFILE': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R348_REMOVE_SCENARIO_SWAP': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R380_REVERT_SINGLE_PAIR_SWEEP': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R380_REMOVE_MULTISTART_SCREENING': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R380_DROP_ADDED_SUITE_EVIDENCE': ('measured-baseline', 'R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R348_REVERT_TO_THREE_NATIVE_SHARDS': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R348_REVERT_NATIVE_JOB_NAME': ('measured-baseline', 'R348_FOUR_NATIVE_WORKFLOW'),
        'R348_REVERT_NATIVE_RUNNER_DENOMINATOR': ('measured-baseline', 'R348_FOUR_NATIVE_WORKFLOW'),
        'R348_DROP_FOURTH_MATRIX_ENTRY': ('measured-baseline', 'R348_MEASURED_RECEIPT_BUDGET'),
        'R348_REVERT_COVERAGE_PARTS': ('measured-baseline', 'R348_FOUR_NATIVE_WORKFLOW'),
        'R348_RELAX_NATIVE_JOB_TIMEOUT': ('measured-baseline', 'R348_FOUR_NATIVE_WORKFLOW'),
        'R348_DROP_LATEST_MEASURED_RUN': ('measured-baseline', 'R348_RETAINED_MEASURED_EVIDENCE'),
        'R348_REWRITE_RETAINED_MEASUREMENT': ('measured-baseline', 'R348_RETAINED_MEASURED_EVIDENCE'),
        'R348_LOWER_LATEST_MEASUREMENT': ('measured-baseline', 'R348_RETAINED_MEASURED_EVIDENCE'),
        'R348_FOUR_SHARD_DROP_ONE_SUITE': ('baseline', 'R348_FOUR_SHARDS_COVER_FULL_REGISTRY'),
        'R396_DROP_WORKSPACE_COSTS': ('measured-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R396_DROP_WORKSPACE_EXPECTED_ENTRIES': ('baseline', 'R396_COMPLETE_EXPECTED_REGISTRY'),
        'R396_IGNORE_EXIT_ONLY_PROCESS_FAILURE': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_failed-child'),
        'R396_ACCEPT_BOOLEAN_EXIT_CODE': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_bool-exit'),
        'R396_ACCEPT_EXIT_ONLY_FAKE_COUNT': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_fake-exit-only-count'),
        'R396_ALLOW_DUPLICATE_LEGACY_COST': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_duplicate-legacy'),
        'R396_OMIT_ADDED_RECEIPTS_FROM_DIGEST': ('workspace-provenance-baseline', 'R396_PROFILE_DIGEST_BINDS_ADDED_RECEIPTS'),
        'R396_DROP_WORKSPACE_WITHDRAWAL': ('workspace-provenance-baseline', 'R396_NAMED_WITHDRAWALS_RETAINED'),
        'R396_ALLOW_DUPLICATE_R14_COST': ('workspace-provenance-baseline', 'R396_ADDED_RECEIPT_duplicate-r14'),
        'R378_REVERT_TO_FOUR_NATIVE_SHARDS': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_REVERT_NATIVE_JOB_NAME': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_REVERT_NATIVE_RUNNER_DENOMINATOR': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_DROP_FIFTH_MATRIX_ENTRY': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_DROP_SIXTH_MATRIX_ENTRY': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_REVERT_COVERAGE_PARTS': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_REVERT_MAX_PARALLEL': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_RELAX_NATIVE_JOB_TIMEOUT': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_NATIVE_ALLOW_SKIP': ('baseline', 'R378_SIX_NATIVE_WORKFLOW'),
        'R378_SIX_SHARD_DROP_ONE_SUITE': ('baseline', 'R378_SIX_SHARDS_COVER_FULL_REGISTRY'),
        'R378_DROP_FOURTH_MEASURED_RUN': ('measured-baseline', 'R378_RETAINED_MEASURED_EVIDENCE'),
        'R378_REWRITE_FOURTH_SOURCE': ('measured-baseline', 'R378_RETAINED_MEASURED_EVIDENCE'),
        'R378_LOWER_FOURTH_MEASUREMENT': ('measured-baseline', 'R378_RETAINED_MEASURED_EVIDENCE'),
        'R378_RELAX_RECEIPT_LIMIT': ('receipt-baseline', 'R378_SIX_NATIVE_RECEIPT_LIMIT'),
        'R378_ACCEPT_RECEIPT_AT_LIMIT': ('receipt-baseline', 'R378_SIX_NATIVE_RECEIPT_LIMIT'),
        'NSN_REVERT_TO_SIX_NATIVE_SHARDS': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_REVERT_NATIVE_JOB_NAME': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_REVERT_NATIVE_RUNNER_DENOMINATOR': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_DROP_LAST_MATRIX_ENTRY': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_REVERT_COVERAGE_PARTS': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_REVERT_MAX_PARALLEL': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_RELAX_NATIVE_JOB_TIMEOUT': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_NATIVE_ALLOW_SKIP': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_NARROW_RECEIPT_DOWNLOAD': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_REVERT_CI_COUNT_TO_SIX': ('baseline', 'NSN_CI_NATIVE_WORKFLOW'),
        'NSN_CI_SHARD_DROP_ONE_SUITE': ('baseline', 'NSN_CI_SHARDS_COVER_FULL_REGISTRY'),
        'NSN_RESTRICT_ENVELOPE_GATE_TO_SIX': ('baseline', 'NSN_ENVELOPE_GATE_EVERY_CI_COUNT'),
        'NSN_PLAN_CACHE_IGNORE_CODE': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_IGNORE_SOURCE': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_IGNORE_DEFAULTS': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_IGNORE_BUILTINS': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_SKIP_CONTENT_CHECK': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_ALLOW_DUPLICATE_SUITE': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_KEEP_STALE': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_UNDER_OUTPUT': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_PRODUCTION_READS': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_PLAN_CACHE_SEED_DEPENDENT_KEY': ('plan-cache-baseline', 'NSN_PLAN_CACHE_ISOLATION'),
        'NSN_SHIFT_COUNT_WITH_WORKFLOW': ('baseline', 'NSN_CI_SHARD_COUNT_PINNED'),
        'NSN_ALLOW_DUPLICATE_SHARD_INDEX': ('receipt-baseline', 'NSN_DUPLICATE_SHARD_RECEIPT_IDENTITY'),
        'R391_BROWSER_GATE_TRUE_ONLY': ('path-scope-baseline', 'R391_BROWSER_PATH_SCOPE_WIRING'),
        'R391_DROP_BROWSER_NEEDS_PATH_SCOPE': ('path-scope-baseline', 'R391_BROWSER_PATH_SCOPE_WIRING'),
        'R391_DROP_CANVAS_SKIPPED_BRANCH': ('path-scope-baseline', 'R391_BROWSER_PATH_SCOPE_WIRING'),
    }
    # Merge with main (#427 R396_NAMED_WITHDRAWALS_RETAINED): keep main's single
    # `mutations` catalog; the independent --r03 proof selects its own catalog below.
    r03_mutations = {
            'R03_DROP_SUITE_EVIDENCE': ('measured-baseline', 'R03_NEW_SUITES_HAVE_SOURCE_BOUND_WORKSPACE_RECEIPTS'),
            'R03_DROP_EXPECTED_ENTRIES': ('baseline', 'R03_COMPLETE_EXPECTED_REGISTRY'),
            'R03_IGNORE_SOURCE_PIN': ('r03-provenance-baseline', 'R03_CI_GUARD_SOURCE_PIN'),
            'R03_DROP_STDOUT_VALIDATION': ('r03-provenance-baseline', 'R03_CI_GUARD_STDOUT'),
            'R03_DROP_CHILD_REPORT_VALIDATION': ('r03-provenance-baseline', 'R03_CI_GUARD_CHILD_REPORT'),
            'R03_IGNORE_FAILED_CHILD': ('r03-provenance-baseline', 'R03_CI_GUARD_PASS'),
            'R03_IGNORE_COUNT_MODE': ('r03-provenance-baseline', 'R03_CI_GUARD_COUNT'),
            'R03_IGNORE_OBSERVED_TIME': ('r03-provenance-baseline', 'R03_CI_GUARD_TIME'),
            'R03_IGNORE_PLANNING_MARGIN': ('r03-provenance-baseline', 'R03_CI_GUARD_MARGIN'),
            'R03_ALLOW_DUPLICATE_ROW': ('r03-provenance-baseline', 'R03_CI_GUARD_DUPLICATE'),
            'R03_IGNORE_BINARY_SOURCE': ('r03-provenance-baseline', 'R03_CI_GUARD_BINARY_SOURCE'),
            'R03_IGNORE_RUNTIME_SOURCE': ('r03-provenance-baseline', 'R03_CI_GUARD_RUNTIME_SOURCE'),
            'R03_IGNORE_ORIGINAL_ROW': ('r03-provenance-baseline', 'R03_CI_GUARD_ORIGINAL_ROW'),
            'R03_IGNORE_RUNNER_IDENTITY': ('r03-provenance-baseline', 'R03_CI_GUARD_RUNNER'),
            'R03_RELABEL_WORKSPACE_AS_CI': ('r03-provenance-baseline', 'R03_CI_GUARD_SOURCE_REQUIRED'),
            'R03_ALLOW_CROSS_SOURCE_DUPLICATE': ('r03-provenance-baseline', 'R03_CI_GUARD_CROSS_SOURCE'),
            'R03_OMIT_SOURCE_FROM_DIGEST': ('r03-provenance-baseline', 'R03_CI_GUARD_PROFILE_DIGEST'),
            'R03_CONTAMINATE_HISTORICAL_UNIVERSE': ('measured-baseline', 'R03_HISTORICAL_WEIGHT_UNIVERSE'),
            'R03_DROP_PRIOR_SUITE': ('r03-provenance-baseline', 'R03_PRIOR_324_REGISTRY_UNCHANGED'),
        }
    r443_r396_mutations = {
        'R443F_R396_RESTORE_UNPROJECTED_SOURCE': ('r443-r396-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R443F_R396_DROP_HISTORICAL_COST': ('r443-r396-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
        'R443F_R396_DROP_HISTORICAL_SUITE': ('r443-r396-baseline', 'R396_HISTORICAL_321_REGISTRY'),
        'R443F_R396_ADMIT_UNKNOWN_HISTORICAL_COST': ('r443-r396-baseline', 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
    }
    planner_code_mutants = {'R348_REMOVE_SCENARIO_SWAP', 'R380_REVERT_SINGLE_PAIR_SWEEP',
                            'R380_REMOVE_MULTISTART_SCREENING', 'R379_REVERT_SINGLE_START_ONE_SWEEP',
                            'NSN_RESTRICT_ENVELOPE_GATE_TO_SIX'}
    def prove(item):
        mutation, (baseline, marker) = item
        proof = []
        for label, mode, expected in [('baseline', baseline, 0),
                                      ('withdrawn', mutation, 1), ('restored', baseline, 0)]:
            stem = mutation + '-' + label
            result, row = run_child(stem, mode)
            assert result.returncode == expected and row['tests'] == 1 and row['errors'] == row['skips'] == 0, row
            assert bool(row['failures']) == bool(expected), row
            if expected:
                assert row['assertion_failure'] and marker in row['failure_markers'], row
                methods = {'capacity-baseline': 'NativeShardCoverage._assert_rejected_trial_capacity_and_ties',
                           'baseline': 'NativeShardCoverage.test_partition_covers_actual_suite_registry_once',
                           'measured-baseline': 'NativeShardCoverage.test_profile_balances_measured_work',
                           'receipt-baseline': 'NativeShardCoverage.test_cross_shard_report_requires_all_rows',
                           'provenance-baseline': ('NativeShardCoverage.'
                                                   'test_added_suite_provenance_rejects_named_mutations'),
                           'workspace-provenance-baseline': ('NativeShardCoverage.'
                                                             'test_workspace_receipt_provenance_rejects_named_mutations'),
                           'r14-baseline': 'NativeShardCoverage.test_r14_historical_budget',
                           'r12-provenance-baseline': ('NativeShardCoverage.'
                                                     'test_r12_receipt_provenance_rejects_named_mutations'),
                           'path-scope-baseline': ('BrowserPathScopeWiring.'
                                                   'test_browser_jobs_skip_only_on_explicit_path_scope_false'),
                           'r03-provenance-baseline': ('NativeShardCoverage.'
                                                       'test_r03_workspace_cost_provenance'),
                           'r443-r396-baseline': ('NativeShardCoverage.'
                                                 'test_workspace_historical_budget'),
                           'plan-cache-baseline': 'NativeShardCoverage._assert_plan_cache_isolation'}
                assert all(name.startswith('test_unittest_runner.' + methods[baseline])
                           for name in row['failure_ids']), row
            if label == 'withdrawn' and mutation in planner_code_mutants:
                # A withdrawn planner must never be served an unwithdrawn plan.
                assert row['plan_cache']['hits'] == 0, ('NSN_PLAN_CACHE_MUTANT_ISOLATION', row)
            proof.append(dict(label=label, exit=result.returncode, **row))
        return mutation, dict(baseline_mutant_restored_exit=[r['exit'] for r in proof], rows=proof)
    # Independent child processes mutate only their own in-memory imports.
    # Bound concurrency to two; retain a separate real 0/1/0 for every name
    # without extending the native coverage job's existing five-minute limit.
    selected_mutations = (r443_r396_mutations if args.r443_r396 else
                          r03_mutations if args.r03 else mutations)
    with ThreadPoolExecutor(max_workers=2) as pool:
        timing_proofs = dict(pool.map(prove, selected_mutations.items()))
    cache_totals = {}
    for row in rows + [r for proof in timing_proofs.values() for r in proof['rows']]:
        for key, value in row.get('plan_cache', {}).items():
            cache_totals[key] = cache_totals.get(key, 0) + value
    receipt = dict(passed=True, baseline_mutant_restored_exit=[r['exit'] for r in rows], rows=rows,
                   plan_cache_totals=cache_totals,
                   timing_proofs=timing_proofs,
                   timing=dict(started_at=proof_started_at,
                               finished_at=datetime.now(timezone.utc).isoformat(),
                               seconds=round(time.monotonic()-proof_started, 6)))
    (args.output/'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()
