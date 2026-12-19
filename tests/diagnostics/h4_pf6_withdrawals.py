"""H4 PF6 full-suite named withdrawals, isolated product copies, fixed tests.

Each row runs all 46 handoff tests at baseline/withdrawn/restored. This is local
diagnostic evidence, not the formal mutation ledger or a Chromium receipt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SESSION = 'geometry-web/panel-fill-builder-session.js'
APP = 'geometry-web/app.js'
WORKSPACE = 'geometry-web/panel-fill-builder-workspace.js'
SUITE = 'tests/test_h4_pf6_handoff.js'
ROWS = [
    ('H4_PF6_WITHDRAW_SUGGEST_HANDOFF', SESSION,
     "const waiting=this.host.prepareExternalPreview?.({kind:'pf6',owner:this.lease});if(waiting)await waiting; // H4_PF6_SUGGEST_WAIT_BEFORE_ACQUIRE",
     "const waiting=null;if(waiting)await waiting; // H4_PF6_SUGGEST_WAIT_BEFORE_ACQUIRE",
     'H4_PF6_SESSION_PREFLIGHT_REQUIRED'),
    ('H4_PF6_WITHDRAW_SELECT_HANDOFF', SESSION,
     "const waiting=this.host.prepareExternalPreview?.({kind:'pf6',owner:this.lease});if(waiting)await waiting; // H4_PF6_SELECT_WAIT_BEFORE_ACQUIRE",
     "const waiting=null;if(waiting)await waiting; // H4_PF6_SELECT_WAIT_BEFORE_ACQUIRE",
     'H4_PF6_SELECT_RECHECK_SELECTION'),
    ('H4_PF6_WITHDRAW_TOKENLESS_RELEASE', SESSION,
     'else this.release(); /* H4_PF6_PENDING_RELEASES_TOKENLESS_LEASE */',
     'else void 0; /* H4_PF6_PENDING_RELEASES_TOKENLESS_LEASE */',
     'H4_PF6_PENDING_RELEASES_NEW_LEASE'),
    ('H4_PF6_WITHDRAW_POST_RECHECK', APP,
     'check(); // H4_PF6_POST_RECHECK',
     'void 0; // H4_PF6_POST_RECHECK',
     'H4_PF6_POST_WAIT_REJECTS_BODY'),
    ('H4_PF6_WITHDRAW_WORKSPACE_OWNER', WORKSPACE,
     'post:(path,body,origin,owner)=>panelFillBuilderPost(path,body,origin,owner)',
     'post:(path,body,origin,owner)=>panelFillBuilderPost(path,body,origin,undefined)',
     'H4_PF6_R14_TO_SUGGEST_REACHABLE'),
    ('H4_PF6_WITHDRAW_MALFORMED_RECEIPT_GUARD', APP,
     "if (mode === 'select' && result.ok) {",
     "if (false && mode === 'select' && result.ok) {",
     'H4_PF6_MALFORMED_RECEIPT_NOT_ACKED'),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def details(text):
    summary = {key: int(value) for key, value in re.findall(
        r'^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$', text, re.M)}
    failures = []
    for match in re.finditer(r'^not ok \d+ - (.+)\n([\s\S]*?)(?=^# Subtest:|^ok \d+|^not ok \d+|^1\.\.|\Z)', text, re.M):
        body = match[2]
        failures.append({'test': match[1],
                         'markers': sorted(set(re.findall(r'\bH4_PF6_[A-Z_a-z0-9-]+\b', body))),
                         'assertion_error': "code: 'ERR_ASSERTION'" in body})
    return summary, failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() or out == ROOT or ROOT in out.parents:
        parser.error('--out must be a new directory outside the repository')
    out.mkdir(parents=True)
    originals = {relative: (ROOT / relative).read_bytes() for relative in
                 (SESSION, APP, WORKSPACE, 'geometry-web/panel-fill-adapter.js')}
    test_paths = [SUITE, 'tests/fixtures/h4_pf6_vm.cjs', 'tests/fixtures/h4_pf6_handoff_vm.cjs',
                  'tests/fixtures/h4_pf6_replies.cjs', 'tests/fixtures/reference_workspace_vm.cjs',
                  'tests/fixtures/h4_r14_provider_76d5f43f.js', 'tests/test_panel_fill_builder_session.js']
    test_pins = {relative: sha((ROOT / relative).read_bytes()) for relative in test_paths}
    command = ['node', '--test', '--test-reporter=tap', SUITE]
    rows = []
    with tempfile.TemporaryDirectory(prefix='h4-pf6-withdraw-') as temp:
        temp = Path(temp)
        for relative, raw in originals.items():
            path = temp / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        env = os.environ.copy()
        env.update({
            'GEOMETRY_TEST_PF6_SESSION': str(temp / SESSION),
            'GEOMETRY_H4_PF6_SESSION': str(temp / SESSION),
            'GEOMETRY_TEST_APP': str(temp / APP),
            'GEOMETRY_H4_PF6_APP': str(temp / APP),
            'GEOMETRY_H4_PF6_WORKSPACE': str(temp / WORKSPACE),
        })
        for name, relative, before, after, marker in ROWS:
            raw = originals[relative]
            if raw.count(before.encode()) != 1:
                raise AssertionError(name + ': exact before must occur once')
            mutant = raw.replace(before.encode(), after.encode(), 1)
            row = {'name': name, 'source': relative, 'before': before, 'after': after,
                   'source_sha256': sha(raw), 'withdrawn_sha256': sha(mutant),
                   'required_marker': marker, 'command': command, 'stages': []}
            for stage, data in [('baseline', raw), ('withdrawn', mutant), ('restored', raw)]:
                (temp / relative).write_bytes(data)
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                prefix = name + '-' + stage
                (out / (prefix + '.stdout')).write_bytes(result.stdout)
                (out / (prefix + '.stderr')).write_bytes(result.stderr)
                summary, failures = details(result.stdout.decode('utf-8', errors='replace'))
                row['stages'].append({'stage': stage, 'exit_code': result.returncode,
                                      'summary': summary, 'failures': failures,
                                      'stdout': prefix + '.stdout', 'stderr': prefix + '.stderr'})
            row['exit_codes'] = [stage['exit_code'] for stage in row['stages']]
            row['verified'] = row['exit_codes'] == [0, 1, 0] and all(
                stage['summary'].get('tests') == 46 and stage['summary'].get('cancelled') == 0
                and stage['summary'].get('skipped') == 0 for stage in row['stages'])
            withdrawn = row['stages'][1]
            row['verified'] = row['verified'] and any(marker in f['markers'] and f['assertion_error'] for f in withdrawn['failures'])
            rows.append(row)
            print(json.dumps({'name': name, 'codes': row['exit_codes'], 'verified': row['verified'],
                              'failed_tests': len(withdrawn['failures'])}, sort_keys=True), flush=True)
    if test_pins != {relative: sha((ROOT / relative).read_bytes()) for relative in test_paths}:
        raise AssertionError('H4_PF6_IMMUTABLE_TEST_BYTES')
    report = {'schema': 'h4-pf6-full-suite-withdrawals/1', 'official_mutation_evidence': False,
              'full_suite': SUITE, 'expected_total': 46, 'test_pins': test_pins, 'rows': rows}
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    if not all(row['verified'] for row in rows):
        raise AssertionError('H4_PF6_NAMED_FULL_SUITE_WITHDRAWAL_FAILED')


if __name__ == '__main__':
    main()
