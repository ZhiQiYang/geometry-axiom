#!/usr/bin/env python3
"""Named synthetic 0/1/0 controls; restore product bytes after every mutation."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CONTROLLER = HERE / 'l2_job_shell.py'
CONTEXT = HERE / 'l2_integration_context.py'
WORKFLOW = HERE.parent / 'workflows/integration-tests.yml'
SHELL = "        shell: ${{ github.event_name == 'workflow_dispatch' && 'python3 -I -B /tmp/geometry-l2-control/.github/scripts/l2_job_shell.py {0}' || 'bash --noprofile --norc -e -o pipefail {0}' }}"
CASES = [
    ('workflow-private-shell', WORKFLOW, SHELL, '        shell: bash',
     'test_every_candidate_step_uses_controller_and_main_bootstrap', 'L2H_ALL_DISPATCH_RUNS_ISOLATED'),
    ('single-candidate-shell-override', WORKFLOW,
     '      - name: Prove evidence storage, source selection and CI entry points\n',
     '      - name: Prove evidence storage, source selection and CI entry points\n        shell: bash\n',
     'test_every_candidate_step_uses_controller_and_main_bootstrap', 'L2H_ALL_DISPATCH_RUNS_ISOLATED'),
    ('bootstrap-main-archive', WORKFLOW, 'git archive "$TRUSTED_SHA" .github/scripts .github/actions/install-cjk-fonts',
     'git archive HEAD .github/scripts .github/actions/install-cjk-fonts',
     'test_every_candidate_step_uses_controller_and_main_bootstrap', 'L2H_ALL_DISPATCH_RUNS_ISOLATED'),
    ('fixed-host-result-only', WORKFLOW, '        run: test "$REGISTRY_RESULT" = success',
     '        run: python3 tests/registry_migrate.py check',
     'test_every_candidate_step_uses_controller_and_main_bootstrap', 'L2H_FIXED_HOST_RESULT_ONLY'),
    ('font-pr-action-excluded', WORKFLOW, "        if: github.event_name != 'workflow_dispatch'\n        timeout-minutes: 8",
     '        if: true\n        timeout-minutes: 8',
     'test_workflow_keeps_timeout_matrix_checkout_and_font_boundary', 'L2H_NO_PR_FONT_ACTION_ON_MAIN'),
    ('live-current-head', CONTEXT, 'pr["head"].get("sha") == expected_head', 'True',
     'test_real_merge_identity_rechecked_before_every_launch', 'L2H_LIVE_CONTEXT_EACH_STEP'),
    ('actual-merge-and-parents', CONTROLLER,
     "actual == checked['execution_sha'] and parents == [checked['base_sha'], checked['pr_head']]", 'True',
     'test_actual_checkout_and_ordered_parents_are_required', 'L2H_ACTUAL_CHECKOUT_REQUIRED'),
    ('private-checkout-mount', CONTROLLER, "execution.docker_command(name, private / 'source', self.trusted,",
     'execution.docker_command(name, self.source, self.trusted,',
     'test_private_checkout_and_tmp_persist_without_host_modification', 'L2H_PRIVATE_PERSISTENCE'),
    ('scope-exact-true', CONTROLLER, "raw == b'browser=true\\n'", "raw.startswith(b'browser=')",
     'test_path_scope_allows_only_exact_browser_true', 'L2H_SCOPE_EXACT_TRUE'),
    ('original-artifact-allowlist', CONTROLLER,
     "rules = [('state', 'native-shard-' + shard, None), ('tmp', 'geometry-tests/run_all-logs', None)]",
     "rules = [('state', 'native-shard-' + shard, None), ('tmp', 'geometry-tests/run_all-logs', None), ('state', 'not-an-artifact', None)]",
     'test_only_original_artifact_paths_are_collected', 'L2H_ARTIFACT_ALLOWLIST'),
    ('stopped-before-collection', CONTROLLER, "require(record.get('active') is None, 'L2H_STOP_BEFORE_COLLECTION')",
     "require(True, 'L2H_STOP_BEFORE_COLLECTION')",
     'test_unfinished_container_blocks_collection', 'L2H_STOP_BEFORE_COLLECTION'),
    ('base-catalog-preload', CONTROLLER, "if self.git('ls-tree', '-z', checked['base_sha'], '--', name):",
     "if False and self.git('ls-tree', '-z', checked['base_sha'], '--', name):",
     'test_partial_clone_base_catalogs_work_with_private_remote_unavailable', 'L2H_REQUIRED_BASE_BLOBS_PRELOADED'),
    ('process-output-not-relayed', CONTROLLER,
     "        print('L2 isolated step completed: exit=' + str(status) + '; raw logs saved as data')",
     "        print((self.runner / 'l2-isolated-logs' / tag / 'container.stdout').read_text())\n        print('L2 isolated step completed: exit=' + str(status) + '; raw logs saved as data')",
     'test_process_output_is_captured_without_workflow_command_forwarding', 'L2H_NO_COMMAND_RELAY'),
]


def main(output):
    output.mkdir(parents=True, exist_ok=True)
    summary = []
    cases = [(name, path, before, after, HERE / 'test_l2_job_shell.py', 'JobShellTests.' + test, marker)
             for name, path, before, after, test, marker in CASES]
    for name in ('evidence-adopt.yml', 'integration-tests.yml'):
        cases.append(('platform-cache-' + name.removesuffix('.yml'), HERE.parent / 'workflows' / name,
            'cache-mode: none', '# cache policy removed by this synthetic withdrawal', HERE / 'test_l2_execution_isolation.py',
            'Isolation.test_workflows_disable_cache_and_wrap_dispatch_programs', 'L2H_MAIN_CACHE_DISABLED'))
    original_mutations = ast.parse((HERE.parent.parent / 'tests/native_sharding_mutation_check.py').read_text())
    program = next(ast.literal_eval(node.value) for node in original_mutations.body
                   if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name)
                      and target.id == 'PROGRAM' for target in node.targets))
    table = next(ast.literal_eval(node.value) for node in ast.parse(program).body
                 if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name)
                    and target.id == 'current_workflow_replacements' for target in node.targets))
    legacy_test = HERE / 'test_l2_legacy_workflow_compatibility.py'
    for name, edits in table.items():
        if name.startswith('R391_'):
            if len(edits) != 1:
                raise AssertionError('L2H_ORIGINAL_R391_MUTATION_REQUIRED')
            before, after = edits[0]
            cases.append((name, WORKFLOW, before, after, legacy_test,
                          'LegacyWiring.test_original_browser_wiring', 'R391_BROWSER_PATH_SCOPE_WIRING'))
    for name, before, after, test, marker in (
        ('original-native-dependency', '    needs: [integration-context, native, registry-contract]',
         '    needs: [integration-context, registry-contract]', 'test_original_native_wiring', 'R378_SIX_NATIVE_WORKFLOW'),
        ('original-registry-dependency', '    needs: [integration-context, native, registry-contract]',
         '    needs: [integration-context, native]', 'test_original_native_wiring', 'R378_SIX_NATIVE_WORKFLOW'),
        ('original-browser-dependency', '    needs: [integration-context, browser]',
         '    needs: [integration-context]', 'test_original_browser_wiring', 'R391_BROWSER_PATH_SCOPE_WIRING'),
        ('registry-event-source', '          EVENT_NAME: ${{ needs.integration-context.outputs.event_name }}',
         '          EVENT_NAME: ${{ github.event_name }}', 'test_original_native_wiring', 'R386_REGISTRY_SEPARATE_JOB'),
        ('registry-head-source', '          PR_HEAD: ${{ needs.integration-context.outputs.pr_head }}',
         '          PR_HEAD: ${{ github.event.pull_request.head.sha }}', 'test_original_native_wiring', 'R386_REGISTRY_SEPARATE_JOB')):
        cases.append((name, WORKFLOW, before, after, legacy_test, 'LegacyWiring.' + test, marker))
    for name, path, before, after, test_file, test, marker in cases:
        original = path.read_bytes(); source = original.decode()
        if before not in source:
            raise AssertionError('L2H_WITHDRAWAL_ANCHOR: ' + name)
        command = [sys.executable, '-B', str(test_file), test]
        def run(stage):
            process = subprocess.run(command, capture_output=True, timeout=60, check=False)
            raw = process.stdout + process.stderr
            (output / (name + '-' + stage + '.log')).write_bytes(raw)
            return process.returncode, raw.decode('utf-8', 'replace')
        normal, _ = run('before')
        try:
            path.write_text(source.replace(before, after, 1), newline='\n')
            removed, raw = run('withdrawn')
        finally:
            path.write_bytes(original)
        restored, _ = run('restored')
        result = {'name': name, 'assertion': marker, 'statuses': [normal, removed, restored],
                  'source_sha256': hashlib.sha256(original).hexdigest(),
                  'named_failure': 'FAIL:' in raw and marker in raw and 'ERROR:' not in raw,
                  'restored_exact_bytes': path.read_bytes() == original}
        summary.append(result)
        (output / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n')
        if result['statuses'] != [0, 1, 0] or not result['named_failure'] or not result['restored_exact_bytes']:
            raise AssertionError('L2H_WITHDRAWAL_FAILED: ' + name + ' ' + json.dumps(result))
        print(name + ': 0/1/0; named assertion; exact bytes restored')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--output', required=True, type=Path)
    raise SystemExit(main(parser.parse_args().output))
