"""Run L2 payload guard withdrawals in private copies; never mutate the checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CASES = [
    ('extra-mutation-object', 'test_unreferenced_object_cannot_be_smuggled_with_valid_chain',
     "require(path in expected and raw == expected[path], 'EXACT_MUTATION_MAPPING')",
     "require(True, 'EXACT_MUTATION_MAPPING')", 'P536L2_PAYLOAD_NO_EXTRA_OBJECT'),
    ('mutation-chain', 'test_partial_dependency_chain_is_rejected',
     "require((output[path] if path in output else prior(path)) == raw, 'COMPLETE_MUTATION_CHAIN')",
     "require(True, 'COMPLETE_MUTATION_CHAIN')", 'P536L2_PAYLOAD_COMPLETE_CHAIN'),
    ('migration-retains-original', 'test_migration_cannot_drop_old_reference',
     "allow(candidate_path(rid, obj['record'], old_raw), old_raw, True)",
     "allow(candidate_path(rid, obj['record'], old_raw), old_raw, False)", 'P536L2_PAYLOAD_MIGRATION_NO_LOSS'),
    ('migration-complete', 'test_migration_cannot_publish_format_without_all_old_references',
     'ids = set(migration_ids)', 'ids = set()', 'P536L2_PAYLOAD_COMPLETE_MIGRATION'),
    ('single-attempt', 'test_official_original_parts_do_not_mix_attempts',
     'and len(origins) == len(tools) == len(supervisors) == 1',
     'and len(tools) == len(supervisors) == 1', 'P536L2_PAYLOAD_ORIGINAL_ATTEMPT_BOUNDARY'),
    ('extra-architecture-bundle', 'test_architecture_unofficial_extra_bundle_is_rejected',
     "require(path in expected and raw == expected[path], 'EXACT_ARCHITECTURE_MAPPING')",
     "require(True, 'EXACT_ARCHITECTURE_MAPPING')", 'P536L2_PAYLOAD_NO_EXTRA_ARCHITECTURE'),
    ('architecture-chain', 'test_architecture_partial_bundle_is_rejected',
     "require((output[path] if path in output else prior(path)) == raw, 'COMPLETE_ARCHITECTURE_CHAIN')",
     "require(True, 'COMPLETE_ARCHITECTURE_CHAIN')", 'P536L2_PAYLOAD_ARCHITECTURE_COMPLETE'),
]


def execute(directory, output, label, command):
    process = subprocess.run(command, cwd=directory, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=15)
    (output / (label + '.stdout')).write_bytes(process.stdout)
    (output / (label + '.stderr')).write_bytes(process.stderr)
    return {'command': command, 'exit_code': process.returncode,
            'stdout': label + '.stdout', 'stderr': label + '.stderr'}, process.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    source = (HERE / 'evidence_adopt_payload.py').read_bytes()
    text = source.decode('utf-8')
    tests = HERE / 'test_evidence_adopt_payload.py'
    results = []
    with tempfile.TemporaryDirectory(prefix='l2-payload-withdrawal-') as temporary:
        directory = Path(temporary)
        shutil.copyfile(tests, directory / tests.name)
        script = directory / 'evidence_adopt_payload.py'
        for case_id, test, old, new, marker in CASES:
            if text.count(old) != 1:
                raise ValueError('withdrawal anchor must occur exactly once: ' + case_id)
            command = [sys.executable, '-B', tests.name, 'PayloadTests.' + test, '-v']
            runs = []
            mutant_output = b''
            try:
                for index, body in enumerate((source, text.replace(old, new).encode(), source)):
                    script.write_bytes(body)
                    row, stderr = execute(directory, args.out, case_id + '-' + str(index), command)
                    runs.append(row)
                    if index == 1:
                        mutant_output = stderr
            finally:
                script.write_bytes(source)
            exits = [r['exit_code'] for r in runs]
            killed = (exits == [0, 1, 0] and marker.encode() in mutant_output
                      and b'FAIL:' in mutant_output and b'ERROR:' not in mutant_output)
            results.append({'id': case_id, 'marker': marker, 'exits': exits,
                            'named_assertion_failed': killed, 'runs': runs})
            print(case_id + ': ' + str(exits) + ' named=' + str(killed))
    report = {'schema': 'geometry-l2-local-payload-withdrawals/1', 'synthetic_only': True,
              'source_sha256': hashlib.sha256(source).hexdigest(), 'cases': results,
              'passed': all(r['named_assertion_failed'] for r in results)}
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
