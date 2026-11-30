"""W7 host source withdrawals. Every middle run must fail its named assertion."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = ('geometry-web/framing-template-session.js',
         'geometry-web/framing-recipes.js', 'tests/test_framing_beam_session.js')
SESSION = FILES[0]
CASES = (
    ('W7_H_MULTIPLE_BEAMS', 'W7_H02', 'W7_EXPLICIT_BEAM_SOURCE',
     'refs.length>1||', ''),
    ('W7_H_DROP_OBSTACLE_BINDING', 'W7_H03', 'W7_SOURCE_IDENTITY_TO_NATIVE',
     'chosen.obstacles=clone(refs);', 'chosen.obstacles=[];'),
    ('W7_H_TRUST_INVALID_BEAM_READ', 'W7_H04', 'W7_NATIVE_BEAM_METADATA_REQUIRED',
     'if(beam&&!validBeamSources(r?.sources?.beams))return false;',
     'if(false)return false;'),
    ('W7_H_TRUST_CHANGED_OBSTACLE_ECHO', 'W7_H05', 'Missing expected rejection',
     'same(p.sources,this.selectedSource?.sources)',
     '(this.template.version===7||same(p.sources,this.selectedSource?.sources))'),
    ('W7_H_TRUST_CONTRADICTORY_LAYERS', 'W7_H09', 'W7_CONSISTENT_NATIVE_BEAM_LAYERS',
     "beam.panelIntersects===beam.timberIntersects&&(beam.mode==='split')===beam.timberIntersects&&", ''),
    ('W7_H_VERSION_ONLY_DISPATCH', 'W7_H10', 'W7_EXPLICIT_TEMPLATE_DISPATCH',
     "const profile=t=>{const key=templateKey(t);if(key===null||!Object.hasOwn(PROFILES,key))throw fail(",
     "const profile=t=>{const key='flat-ceiling/'+(t?.version===1?1:t?.version===7?7:2);if(false)throw fail("),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    records = []
    for name, test, marker, before, after in CASES:
        with tempfile.TemporaryDirectory(prefix='w7-host-withdrawal-') as directory:
            root = Path(directory)
            for file in FILES:
                target = root / file
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / file, target)
            path = root / SESSION
            original = path.read_bytes()
            assert original.count(before.encode()) == 1, name + ': ambiguous anchor'
            command = ['node', '--test', '--test-name-pattern=' + test, FILES[2]]
            exits = []
            for step in ('before', 'withdrawn', 'restored'):
                path.write_bytes(original.replace(before.encode(), after.encode()) if step == 'withdrawn' else original)
                completed = subprocess.run(command, cwd=root, capture_output=True, timeout=30)
                stdout, stderr = completed.stdout, completed.stderr
                (args.out / (name + '.' + step + '.stdout')).write_bytes(stdout)
                (args.out / (name + '.' + step + '.stderr')).write_bytes(stderr)
                exits.append(completed.returncode)
                if step == 'withdrawn':
                    output = (stdout + stderr).decode('utf-8', errors='replace')
                    assert completed.returncode == 1 and marker in output and 'ERR_ASSERTION' in output, (name, output)
                    assert not any(word in output for word in ('SyntaxError:', 'ReferenceError:', 'Cannot find module', 'ERR_MODULE_NOT_FOUND')), (name, output)
                else:
                    assert completed.returncode == 0, (name, step, stdout, stderr)
            assert path.read_bytes() == original
            row = {'name': name, 'command': command, 'exit': exits, 'assertion': marker,
                   'source_sha256': hashlib.sha256(original).hexdigest()}
            records.append(row)
            print(name + ' ' + '/'.join(map(str, exits)) + ' ' + marker, flush=True)
    (args.out / 'receipt.json').write_text(json.dumps({'schema': 'w7-host-withdrawals/1', 'cases': records}, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
