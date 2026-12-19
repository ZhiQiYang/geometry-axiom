#!/usr/bin/env python3
"""Cross-binary V1 .scene compatibility; actual .geometry UI belongs to canvas proof."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from test_timber_edit import Session


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scene(count):
    return ('surface 1 origin 0 0 2500 u +x v +y outline 0,0 3740,0 3740,3301 0,3301\n'
            'spec retained 100\n' + ''.join(f'guide {i} 1 u spec:retained\n' for i in range(1, count+1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old-bridge', type=Path, required=True)
    parser.add_argument('--new-bridge', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    old, new = Session(args.old_bridge), Session(args.new_bridge)
    report = {'schema':'v1-cross-binary-scene/1', 'old_binary_sha256':sha(args.old_bridge),
              'new_binary_sha256':sha(args.new_bridge), 'cases':[], 'success':False}
    try:
        with tempfile.TemporaryDirectory(prefix='v1-compat-') as folder:
            folder = Path(folder)
            path = folder / 'input.scene'
            path.write_text(scene(16), encoding='utf-8')
            original_input_sha = sha(path)
            assert old.command('loadfile '+str(path))['ok']
            old_text = old.command('dump')['text']
            assert sha(path) == original_input_sha, 'old app rewrote input file'
            old_file = folder / 'old-16.scene'
            old_file.write_text(old_text, encoding='utf-8')
            original_sha = sha(old_file)
            assert new.command('loadfile '+str(old_file))['ok']
            assert old_text == new.command('dump')['text'], 'new app changed old canonical definitions'
            assert sha(old_file) == original_sha, 'new app rewrote old file'
            report['cases'].append({'case':'old16_new_load_unchanged', 'ok':True,
                                    'bytes':old_file.stat().st_size, 'sha256':original_sha})
            for count in (24,128):
                path.write_text(scene(count), encoding='utf-8')
                started = time.perf_counter()
                assert new.command('loadfile '+str(path))['ok']
                load_ms = (time.perf_counter()-started)*1000
                started = time.perf_counter()
                canonical = new.command('dump')['text']
                dump_ms = (time.perf_counter()-started)*1000
                assert len([line for line in canonical.splitlines() if line.startswith('guide ')]) == count
                new_file = folder / f'new-{count}.scene'
                new_file.write_text(canonical, encoding='utf-8')
                input_sha = sha(new_file)
                before = old.command('dump')
                failures = []
                for command in ('load-prepare','loadfile'):
                    reply = old.command(command+' '+str(new_file))
                    assert not reply.get('ok'), 'old app accepted a partial prefix'
                    assert 'capacity' in reply.get('error','').lower(), reply
                    assert old.command('dump') == before, 'old app changed live World after refusal'
                    assert sha(new_file) == input_sha, 'old app changed incoming file'
                    failures.append({'command':command,'reply':reply})
                report['cases'].append({'case':f'new{count}_old_refuses_atomically', 'ok':True,
                                        'bytes':new_file.stat().st_size, 'sha256':input_sha,
                                        'new_load_ms':load_ms, 'new_dump_ms':dump_ms,
                                        'old_refusals':failures})
            report['success'] = True
    finally:
        report['old_receipts'] = old.receipts
        report['new_receipts'] = new.receipts
        old.stop();new.stop()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if not k.endswith('_receipts')}, ensure_ascii=False, indent=2))
    return 0 if report['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
