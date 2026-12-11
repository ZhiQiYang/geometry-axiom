"""G2-1 local named withdrawals. Preserves every product byte in finally.

Run with GEOMETRY_TEST_BRIDGE set to the freshly built base bridge.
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
    # 決策包第 6 題第 4 項：同源替換已撤回，回 main 的累加；過期範圍依 I59(b) 回 SCOPE_STALE。
    mutants = [
        ('G2_REOPEN_REPLACES_ALL', SESSION,
         'const session=activeSession;for(const selected of scopes||[scope])session.addScope(selected);',
         'const session=activeSession;while(session.scopes.length)session.removeScope(0);for(const selected of scopes||[scope])session.addScope(selected);',
         'G2_DIALOG_REOPEN_REPORTS_SCOPE_STALE'),
        ('G2_DUPLICATE_SCOPE_APPENDED', SESSION, 'if(!duplicate)scopes.push(copy(scope));', 'scopes.push(copy(scope));',
         'G2_IDENTICAL_SCOPE_NOT_DUPLICATED'),
        ('G2_APP_SOURCE_OWNER_RESTORED', APP, "references:()=>apiRequest('references'),scopes,\n",
         "references:()=>apiRequest('references'),scopes,sourceSurface:snapshot.surface,\n",
         'G2_APP_NO_SOURCE_OWNER'),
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
