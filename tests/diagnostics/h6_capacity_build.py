"""物化固定舊／新容量來源；只取原件，不改 source、compiler flags 或 fingerprint。"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
HEADS = {'baseline': '1f0716dfaa74ca86ad607e08e6e6a1016c7284cf',
         'capacity526': 'c00a01b6a92791a34bc5041422cab05f9d84af17'}
PREFIXES = ('geometry-core/', 'geometry-web/', 'geometry-app/', 'geometry-templates/')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind', choices=HEADS)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    head = HEADS[args.kind]
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
    rows = subprocess.check_output(['git', 'ls-tree', '-rz', head], cwd=ROOT, env=env).split(b'\0')
    selected = {'current_geometry.c', 'tests/binaries.py', 'tests/test_engineering_json.py'}
    for row in rows:
        if not row: continue
        meta, path = row.split(b'\t', 1)
        name = path.decode('utf-8')
        if name.startswith(PREFIXES) and name.endswith(('.c', '.h', '.inc')):
            selected.add(name)
        elif '/' not in name and name.endswith(('.h', '.inc')):
            selected.add(name)
    sources = {}
    for name in sorted(selected):
        data = subprocess.check_output(['git', 'show', head + ':' + name], cwd=ROOT, env=env)
        target = args.output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        sources[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    manifest = {'source_head': head, 'kind': args.kind, 'files': sources,
                'formal_acceptance_receipt': False}
    (args.output/'source-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'head':head,'files':len(sources),'output':str(args.output)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
