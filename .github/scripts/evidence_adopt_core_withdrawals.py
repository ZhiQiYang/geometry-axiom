"""在私有副本撤回 L2 核心守門；不改工作樹、不呼叫正式 GitHub。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
# 每項保留精確 before/after；runner 另記原檔與原始 log SHA-256。
CASES = [
    ('owner-and-pinned-head',
     ['test_only_owner_can_trigger_or_rerun', 'test_head_and_base_drift_are_rejected'],
     ['P536L2_OWNER_AND_RERUN_OWNER', 'P536L2_PIN_HEAD_AND_BASE'],
     [("context.get('actor') == OWNER and context.get('triggering_actor') == OWNER", 'True'),
      ("full_sha(head.get('sha')) and head['sha'] == context['source_head']\n"
       "            and full_sha(base.get('sha')) and base['sha'] == context['base_sha']", 'True')]),
    ('successful-run-and-child',
     ['test_failed_or_unfinished_run_is_not_receipt_success', 'test_native_true_failure_cannot_be_imported'],
     ['P536L2_RUN_MUST_SUCCEED', 'P536L2_NATIVE_TRUE_FAILURE'],
     [("run.get('status') == 'completed' and run.get('conclusion') == 'success'",
       "run.get('status') == 'completed'"),
      ("row.get('process_exit_code') == 0 and row.get('failed') == 0\n"
       "            and row.get('crashed') is False and row.get('env_problem') is False", 'True')]),
    ('margin-limit', ['test_cost_margin_comes_from_measurement_without_capping'],
     ['P536L2_COST_DERIVED_NO_CAP'],
     [('seconds * 1000 < upper < 1200000', 'seconds * 1000 < upper')]),
    ('one-origin', ['test_origin_parts_keep_single_head_run_and_attempt'],
     ['P536L2_SINGLE_ORIGIN'],
     [("item.get('head') == head and str(item.get('run_id')) == str(run_id)\n"
       "                and str(item.get('run_attempt')) == str(attempt)", 'True')]),
    ('output-path-and-regular-file',
     ['test_output_path_allowlist_and_protected_paths', 'test_transaction_symlink_is_rejected_and_removed'],
     ['P536L2_PROTECTED_PATHS', 'P536L2_TRANSACTION_NO_SYMLINK'],
     [("any(re.fullmatch(p, path) for p in patterns)", 'True'),
      ("target.is_file() and not target.is_symlink() and not target.stat().st_mode & 0o111", 'True')]),
    ('server-compare-and-swap-required',
     ['test_race_inside_server_compare_and_swap_cannot_overwrite_remote'],
     ['P536L2_SERVER_COMPARE_AND_SWAP'],
     [("api.graphql('mutation($input: UpdateRefsInput!) { updateRefs(input:$input) { clientMutationId } }', variables)",
       "pass  # withdrawn: no server enforcement of beforeOid/force:false")]),
    ('stage-final-check', ['test_transaction_two_imports_then_failure_restores_real_repo'],
     ['P536L2_TRANSACTION_ROLLBACK'],
     [('        for check in checks:\n            check(root)',
       '        for check in checks:\n            pass  # withdrawn final original judge')]),
    ('stage-rollback', ['test_transaction_two_imports_then_failure_restores_real_repo'],
     ['P536L2_TRANSACTION_ROLLBACK'],
     [("        git(root, 'reset', '--hard', expected_head)\n"
       "        git(root, 'clean', '-fd', '--', '.github/evidence', 'tests/registry-evidence/native',\n"
       "            'tests/native-costs.d', 'tests/suites.d', 'geometry-web/canvas-registry/costs', 'geometry-web/cdp_sections.d')",
       '        pass  # withdrawn rollback of tracked and newly imported files')]),
]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run(directory, out, label, command):
    process = subprocess.run(command, cwd=directory, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=30)
    row = {'command': command, 'cwd': str(directory), 'exit_code': process.returncode}
    for role, raw in (('stdout', process.stdout), ('stderr', process.stderr)):
        filename = label + '.' + role
        (out / filename).write_bytes(raw)
        row[role] = {'path': filename, 'bytes': len(raw), 'sha256': digest(raw)}
    return row, process.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    original = (HERE / 'evidence_adopt.py').read_bytes()
    text = original.decode('utf-8')
    test_raw = (HERE / 'test_evidence_adopt.py').read_bytes()
    workflow_raw = (HERE.parent / 'workflows/evidence-adopt.yml').read_bytes()
    results = []
    with tempfile.TemporaryDirectory(prefix='l2-core-withdrawals-') as name:
        root = Path(name)
        scripts, workflows = root / '.github/scripts', root / '.github/workflows'
        scripts.mkdir(parents=True)
        workflows.mkdir()
        product = scripts / 'evidence_adopt.py'
        testfile = scripts / 'test_evidence_adopt.py'
        testfile.write_bytes(test_raw)
        (workflows / 'evidence-adopt.yml').write_bytes(workflow_raw)
        for case_id, tests, markers, replacements in CASES:
            mutant = text
            changes = []
            for before, after in replacements:
                if mutant.count(before) != 1:
                    raise ValueError('撤回錨點必須唯一：' + case_id + ': ' + before)
                mutant = mutant.replace(before, after)
                changes.append({'before': before, 'after': after})
            mutant_raw = mutant.encode('utf-8')
            command = [sys.executable, '-B', str(testfile)] + [
                'AdoptionTests.' + test for test in tests] + ['-v']
            runs, mutant_log = [], b''
            try:
                for index, body in enumerate((original, mutant_raw, original)):
                    product.write_bytes(body)
                    row, stderr = run(root, args.out, case_id + '-' + str(index), command)
                    row['product_sha256'] = digest(body)
                    runs.append(row)
                    if index == 1:
                        mutant_log = stderr
            finally:
                product.write_bytes(original)
            exits = [row['exit_code'] for row in runs]
            named = (exits == [0, 1, 0] and b'FAIL:' in mutant_log and b'ERROR:' not in mutant_log
                     and all(marker.encode() in mutant_log for marker in markers))
            results.append({'id': case_id, 'tests': tests, 'markers': markers,
                            'replacements': changes, 'original_sha256': digest(original),
                            'withdrawn_sha256': digest(mutant_raw), 'exits': exits,
                            'named_assertions_failed': named, 'runs': runs})
            print(case_id + ': ' + str(exits) + ' named=' + str(named))
    report = {
        'schema': 'geometry-l2-local-core-withdrawals/1', 'synthetic_only': True,
        'base_sha': BASE, 'product': '.github/scripts/evidence_adopt.py',
        'product_bytes': len(original), 'product_sha256': digest(original),
        'tests_sha256': digest(test_raw), 'workflow_sha256': digest(workflow_raw),
        'cases': results, 'passed': all(row['named_assertions_failed'] for row in results)}
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                         encoding='utf-8')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
