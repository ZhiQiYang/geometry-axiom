"""在隔離副本撤回 native 發布守門；記錄原版／撤回／還原的具名斷言。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = [
    ('count', 'test_pending_count_must_equal_original_report',
     "outputs.get(suite_path) == original.canonical_bytes(declaration)", 'True',
     'P536L2_NATIVE_CENSUS_DERIVED'),
    ('cost', 'test_cost_must_equal_fixed_measured_formula',
     "outputs[cost_path] == original.canonical_bytes(expected_cost)", 'True',
     'P536L2_NATIVE_EXACT_COST_FORMULA'),
    ('head-source', 'test_binding_uses_actual_head_source_bytes',
     "report.get('suite_binding') == binding", 'True',
     'P536L2_NATIVE_ACTUAL_SOURCE_BYTES'),
    ('live-attempt', 'test_live_api_attempt_must_match_receipt',
     "all(receipt[field].get(key) == actual.get(key) for key in fields[field])", 'True',
     'P536L2_NATIVE_LIVE_API_ATTEMPT'),
    ('historical-cost', 'test_historical_cost_cannot_be_relabelled',
     "old_cost is None or core.parse(old_cost).get('kind') == 'ci-report'", 'True',
     'P536L2_NATIVE_HISTORICAL_COST_IMMUTABLE'),
    ('output-set', 'test_missing_or_extra_outputs_are_rejected',
     'actual_paths == expected_paths', 'True', 'P536L2_NATIVE_EXACT_OUTPUT_SET'),
    ('archive', 'test_archive_must_be_the_official_download',
     "base64.b64decode(receipt['archive_base64'], validate=True) == archive", 'True',
     'P536L2_NATIVE_OFFICIAL_ARCHIVE_BYTES'),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    source = (HERE / 'evidence_adopt_native_payload.py').read_bytes()
    text = source.decode('utf-8')
    results = []
    with tempfile.TemporaryDirectory(prefix='l2-native-payload-withdrawals-') as directory:
        checkout = Path(directory)
        scripts, tests = checkout / '.github/scripts', checkout / 'tests'
        scripts.mkdir(parents=True)
        tests.mkdir()
        for filename in ('test_evidence_adopt_native_payload.py', 'test_evidence_adopt.py',
                         'evidence_adopt.py'):
            shutil.copyfile(HERE / filename, scripts / filename)
        for filename in ('native_registry.py', 'native_shard_receipts.py', 'native_shards.py',
                         'native_shard_workspace.py'):
            shutil.copyfile(ROOT / 'tests' / filename, tests / filename)
        product = scripts / 'evidence_adopt_native_payload.py'
        for name, test, old, new, marker in CASES:
            if text.count(old) != 1:
                raise ValueError('撤回錨點必須唯一：' + name)
            command = [sys.executable, '-B', str(scripts / 'test_evidence_adopt_native_payload.py'),
                       'NativePayloadTests.' + test, '-v']
            runs, mutant = [], b''
            try:
                for index, raw in enumerate((source, text.replace(old, new).encode(), source)):
                    product.write_bytes(raw)
                    result = subprocess.run(command, cwd=checkout, stdout=subprocess.PIPE,
                                            stderr=subprocess.PIPE, timeout=15)
                    label = name + '-' + str(index)
                    (args.out / (label + '.stdout')).write_bytes(result.stdout)
                    (args.out / (label + '.stderr')).write_bytes(result.stderr)
                    runs.append({'command': command, 'exit_code': result.returncode,
                                 'stdout': label + '.stdout', 'stderr': label + '.stderr'})
                    if index == 1:
                        mutant = result.stderr
            finally:
                product.write_bytes(source)
            exits = [row['exit_code'] for row in runs]
            passed = (exits == [0, 1, 0] and marker.encode() in mutant
                      and b'FAIL:' in mutant and b'ERROR:' not in mutant)
            results.append({'id': name, 'marker': marker, 'exits': exits,
                            'named_assertion_failed': passed, 'runs': runs})
            print(name + ': ' + str(exits) + ' named=' + str(passed))
    report = {'schema': 'geometry-l2-local-native-payload-withdrawals/1',
              'synthetic_only': True, 'source_sha256': hashlib.sha256(source).hexdigest(),
              'cases': results, 'passed': all(row['named_assertion_failed'] for row in results)}
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                         encoding='utf-8')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
