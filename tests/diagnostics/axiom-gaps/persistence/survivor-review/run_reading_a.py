"""Run the unmodified existing Reading A source controls in their actual build.

The bridge runner cannot mutate this independently compiled native harness.
This observer saves its original native event records and build receipts.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))
OUT = HERE / 'M140-existing-native'
OUT.mkdir(exist_ok=False)
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['GITHUB_SHA'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
os.environ['GEO299316_EXECUTION_LOG'] = str(OUT / 'native-executions.jsonl')

import tests.test_geo318_reading_a_native as owner

name = 'tests.test_geo318_reading_a_native.ReadingANative.test_eleven_actual_source_controls_fail_named_assertions_then_restore'
suite = unittest.defaultTestLoader.loadTestsFromName(name)
with (OUT / 'unittest.stdout').open('w') as out, (OUT / 'unittest.stderr').open('w') as err:
    from contextlib import redirect_stdout, redirect_stderr
    with redirect_stdout(out), redirect_stderr(err):
        result = unittest.TextTestRunner(stream=err, verbosity=2).run(suite)

build = owner.native()
(OUT / 'build-log.json').write_text(json.dumps(build.logs, ensure_ascii=False, indent=2) + '\n')
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
files = ('tests/test_geo318_reading_a_native.py', 'tests/geo318_boundary_ends_harness.c',
         'tests/test_geo261_native_kernel.py', 'tests/test_geo261_wood_contacts.py',
         'geometry-templates/woodworking/native/contact_world.c')
control = next(c for c in owner.CONTROLS if c[0] == 'partial-admission')
source = ROOT / files[-1]
text = source.read_text()
assert text.count(control[2]) == 1
events = [json.loads(line) for line in (OUT / 'native-executions.jsonl').read_text().splitlines()]
selected = [e for e in events if e['control'] == 'partial-admission']
assert [e['phase'] for e in selected] == ['baseline', 'mutant', 'restored']
assert [e['actual_exit'] for e in selected] == [0, 1, 0]
assert 'ASSERT:positive-contact-without-new-minimum' in selected[1]['stderr']
assert selected[0]['executable_sha256'] == selected[2]['executable_sha256']
assert selected[0]['executable_sha256'] != selected[1]['executable_sha256']
private = build.woodworking / 'contact_world.c'
variant = build.woodworking / 'geo318-partial-admission.c'
assert private.read_text() == text
assert variant.read_text() == text.replace(control[2], control[3])
summary = {
    'id': 'REVIEW_M140', 'clause': 'I19', 'file': files[-1],
    'old': control[2], 'new': control[3], 'line': text[:text.index(control[2])].count('\n')+1,
    'test': name, 'selected_control': 'partial-admission',
    'all_controls_count': len(owner.CONTROLS), 'all_native_executions_count': len(events),
    'unittest_success': result.wasSuccessful(), 'unittest_tests_run': result.testsRun,
    'failures': len(result.failures), 'errors': len(result.errors), 'skips': len(result.skipped),
    'source_git_sha': os.environ['GITHUB_SHA'],
    'source_sha256': sha(source), 'private_source_sha256': sha(private),
    'mutant_source_sha256': sha(variant),
    'source_and_tests_sha256': {file: sha(ROOT/file) for file in files},
    'native_execution': selected,
    'raw_sha256': {p.name: sha(p) for p in OUT.iterdir() if p.is_file()},
    'verdict': 'killed_existing',
    'scope': 'Existing unchanged native source-control method; actual W public API source and existing harness assertion. No claim of DSL/load/rebuild reachability.',
    'prior_bridge_receipt': 'scoped-bridge/M140/result.json',
    'prior_scope_error': 'The selected ReadingANative method compiles its own original product objects and does not execute the mutated bridge.',
}
controls = []
for control_name, module, old, new, case, assertion in owner.CONTROLS:
    original = ROOT / ('geometry-templates/woodworking/native/' + module + '.c')
    private_source = build.woodworking / (module + '.c')
    changed_source = build.woodworking / ('geo318-' + control_name + '.c')
    original_text = original.read_text()
    assert original_text.count(old) == 1
    assert private_source.read_text() == original_text
    assert changed_source.read_text() == original_text.replace(old, new)
    executions = [e for e in events if e['control'] == control_name]
    assert [e['actual_exit'] for e in executions] == [0, 1, 0]
    assert 'ASSERT:' + assertion in executions[1]['stderr']
    controls.append({
        'control': control_name, 'test': name,
        'file': str(original.relative_to(ROOT)), 'old': old, 'new': new,
        'line': original_text[:original_text.index(old)].count('\n')+1,
        'source_sha256': sha(original), 'private_source_sha256': sha(private_source),
        'mutant_source_sha256': sha(changed_source),
        'source_equals_restored_private': True,
        'case': case, 'assertion': assertion, 'native_execution': executions,
        'verdict': 'killed_existing',
    })
(OUT / 'control-results.json').write_text(json.dumps(controls, ensure_ascii=False, indent=2) + '\n')
summary['raw_sha256']['control-results.json'] = sha(OUT / 'control-results.json')
summary['additional_verified_control'] = {
    'clause': 'R6', 'control': 'revalidate-partial',
    'scope': 'R6(e) W revalidation accepts the I19 partial-contact exception without repeating the ordinary full-width condition.',
    'evidence': 'control-results.json',
}
(OUT / 'result.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'id': summary['id'], 'verdict': summary['verdict'],
                  'actual_exits': [e['actual_exit'] for e in selected],
                  'unittest_success': result.wasSuccessful()}, ensure_ascii=False))
raise SystemExit(0 if result.wasSuccessful() else 1)
