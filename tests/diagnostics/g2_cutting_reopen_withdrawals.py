"""G2-1 local named withdrawals. Preserves every product byte in finally.

Run after T+P with GEOMETRY_TEST_BRIDGE set to the freshly built base bridge.
These are local diagnostic raw outputs, not mutation-ledger/CI receipts.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SESSION = ROOT / 'geometry-web/cutting-workspace.js'
APP = ROOT / 'geometry-web/app.js'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    originals = {path: path.read_bytes() for path in (SESSION, APP)}
    text = originals[SESSION].decode('utf-8')
    begin = text.index('   replaceSourceScopes(sourceSurface,selected){')
    end = text.index('   removeScope(index)', begin)
    mutants = [
        ('G2_REPLACE_REMOVED', SESSION, text[begin:end],
         '   replaceSourceScopes(sourceSurface,selected){for(const scope of selected)this.addScope(scope);},\n',
         'G2_REOPEN_AFTER_DELETE_COMPLETE'),
        ('G2_MANUAL_OWNER_REMOVED', SESSION, 'else owners[index].add(owner);',
         'else if(owner!==null)owners[index].add(owner);',
         'G2_IDENTICAL_MANUAL_SCOPE_OWNERSHIP_PRESERVED'),
        ('G2_DIALOG_OWNER_REMOVED', SESSION,
         'else session.replaceSourceScopes(sourceSurface,scopes||[scope]);',
         'else {for(const selected of scopes||[scope])session.addScope(selected);}',
         'G2_DIALOG_OPEN_REPLACES_SOURCE_SCOPES'),
        ('G2_APP_OWNER_REMOVED', APP, 'scopes,sourceSurface:snapshot.surface,', 'scopes,',
         'G2_APP_PASSES_SOURCE_SURFACE_OWNER'),
    ]
    command = ['node', '--test', '--test-reporter=spec', 'tests/test_g2_cutting_reopen.js']
    results = []
    try:
        for name, target, before, after, marker in mutants:
            original = originals[target]
            assert original.count(before.encode()) == 1, name + '_UNIQUE_EDIT'
            rows = []
            for phase in ('baseline', 'withdrawn', 'restored'):
                for path, content in originals.items():
                    path.write_bytes(content)
                if phase == 'withdrawn':
                    target.write_bytes(original.replace(before.encode(), after.encode(), 1))
                run = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=90)
                (out / f'{name}-{phase}.stdout').write_bytes(run.stdout)
                (out / f'{name}-{phase}.stderr').write_bytes(run.stderr)
                raw = (run.stdout + run.stderr).decode('utf-8', 'replace')
                rows.append({'phase': phase, 'exit': run.returncode,
                             'named_assertion': marker in raw and 'AssertionError' in raw})
            good = [row['exit'] for row in rows] == [0, 1, 0] and rows[1]['named_assertion']
            results.append({'name': name, 'marker': marker, 'phases': rows, 'pass': good})
            print(name, '0/1/0' if good else 'FAIL', marker, flush=True)
    finally:
        for path, content in originals.items():
            path.write_bytes(content)
        assert all(path.read_bytes() == content for path, content in originals.items()), 'G2_RESTORE_BYTES'
    report = {'base': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
              'command': command, 'bridge': os.environ.get('GEOMETRY_TEST_BRIDGE'),
              'product_sha256': {str(path.relative_to(ROOT)): hashlib.sha256(content).hexdigest()
                                 for path, content in originals.items()},
              'official_ci_evidence': False, 'results': results}
    (out / 'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return 0 if all(row['pass'] for row in results) else 1


if __name__ == '__main__':
    sys.exit(main())
