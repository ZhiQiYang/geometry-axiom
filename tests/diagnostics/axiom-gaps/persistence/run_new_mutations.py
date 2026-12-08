#!/usr/bin/env python3
"""Reproduce baseline green -> named behavioral assertion red -> restored green.

No product bytes, original mutation receipts or top-level tests are edited.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
from probe_candidates import CANDIDATES, run

def main():
    selected = set(sys.argv[1:])
    axiom = (ROOT/'公理層.md').read_bytes().replace(b'\r\n', b'\n').decode('utf8')
    clause_lines = {}
    for number, line in enumerate(axiom.splitlines(), 1):
        match = re.match(r'^(?:\*\*)?([DIR]\d+[a-z]?)\s', line)
        if match:
            clause_lines[match.group(1)] = number
    outputs = []
    failed = []
    for definition in CANDIDATES:
        if selected and definition['id'] not in selected:
            continue
        folder = HERE / definition['id']
        spec = folder / 'mutation.json'
        previous = json.loads(spec.read_text())
        record = {**previous, **definition}
        source = (ROOT / record['file']).read_bytes()
        text = source.decode('utf8')
        if text.count(record['old']) != 1:
            raise AssertionError('nonunique mutation anchor ' + record['id'])
        record['source_sha256'] = hashlib.sha256(source).hexdigest()
        record['mutant_sha256'] = hashlib.sha256(text.replace(record['old'], record['new']).encode()).hexdigest()
        record['line'] = text[:text.index(record['old'])].count('\n') + 1
        record['axiom_lf_line'] = clause_lines.get(record['clause'])
        record['axiom_normalized_sha256'] = hashlib.sha256((ROOT/'公理層.md').read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        record['new_test'] = 'tests/integration/axiom_gaps_persistence.cjs::GAP_' + record['id']
        record['new_test_sha256'] = hashlib.sha256((ROOT/'tests/integration/axiom_gaps_persistence.cjs').read_bytes()).hexdigest()
        record['existing_suite_sha256'] = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in record['tests']}
        record['baseline_commit'] = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
        record['scope_note'] = 'Existing results cover only the explicit recorded suite commands; complete native/browser repository mutation coverage is not claimed.'
        command = ['node', '--test', '--test-name-pattern=GAP_' + record['id'] + ' ', 'tests/integration/axiom_gaps_persistence.cjs']
        record['new_baseline'] = run('new-baseline', command, folder, os.environ.copy())
        spec.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
        env = dict(os.environ, AXIOM_GAP_ROOT=str(ROOT), AXIOM_GAP_MUTANT=str(spec))
        mutant_command = ['node', '--require', str(HERE/'load_mutant.cjs'), *command[1:]]
        record['new_mutant'] = run('new-mutant', mutant_command, folder, env)
        record['new_restored'] = run('new-restored', command, folder, os.environ.copy())
        stdout = (folder/'new-mutant.stdout').read_text()
        stderr = (folder/'new-mutant.stderr').read_text()
        record['named_assertion_red'] = record['new_mutant']['returncode'] == 1 and 'AssertionError' in stdout + stderr and 'GAP_' + record['id'] in stdout + stderr
        record['mutation_executed'] = ('MUTATION_LOADED ' + record['id'] + ' ' + record['file'] + ' ' + record['mutant_sha256']) in stdout + stderr
        record['product_source_restored'] = (ROOT/record['file']).read_bytes() == source
        record['status'] = 'survived_existing_killed_new' if record['existing_baseline']['returncode'] == 0 and record['existing_mutant']['returncode'] == 0 and record['new_baseline']['returncode'] == 0 and record['named_assertion_red'] and record['mutation_executed'] and record['new_restored']['returncode'] == 0 and record['product_source_restored'] else 'needs_review'
        spec.write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
        outputs.append(record)
        print(record['id'], record['clause'], record['status'], 'new=', record['new_baseline']['returncode'], record['new_mutant']['returncode'], record['new_restored']['returncode'], flush=True)
        if record['status'] != 'survived_existing_killed_new':
            failed.append(record['id'])
    # A targeted rerun updates its receipt without deleting the other cases.
    # Both indexes refer to the current per-case receipt, not an older test hash.
    records = [json.loads((HERE/item['id']/'mutation.json').read_text()) for item in CANDIDATES
               if (HERE/item['id']/'mutation.json').exists()]
    for filename in ('results.json', 'candidate-results.json'):
        (HERE/filename).write_text(json.dumps(records, ensure_ascii=False, indent=2)+'\n')
    return bool(failed)

if __name__ == '__main__':
    raise SystemExit(main())
