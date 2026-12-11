#!/usr/bin/env python3
"""Observe the unchanged native mutation runner and retain its raw child output.

This is a scoped audit, not a replacement for the official evidence producer.
The existing runner remains the judge; this wrapper only records subprocesses.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--definitions', type=Path,
                        help='Additional diagnostic definitions; leaves the official table unchanged')
    parser.add_argument('ids', nargs='+')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    os.environ['MUTATE_CACHE'] = str(args.cache.resolve())
    os.environ['MUTATE_RESULTS'] = str(out / 'results.json')
    sys.path.insert(0, str(root / 'tests'))
    import mutate
    definitions = (json.loads(args.definitions.read_text())
                   if args.definitions else mutate.MUTANTS)
    original = mutate.run_cmd
    receipts = []

    def observed(cmd, cwd, timeout=120):
        started = time.monotonic()
        proc = original(cmd, cwd, timeout)
        number = len(receipts) + 1
        stem = f'child-{number:03d}'
        stdout, stderr = proc.stdout.encode('utf-8'), proc.stderr.encode('utf-8')
        (out / (stem + '.stdout')).write_bytes(stdout)
        (out / (stem + '.stderr')).write_bytes(stderr)
        record = dict(command=[str(x) for x in cmd], cwd=str(cwd), exit_code=proc.returncode,
                      seconds=time.monotonic()-started, stdout=stem+'.stdout', stderr=stem+'.stderr',
                      stdout_sha256=hashlib.sha256(stdout).hexdigest(),
                      stderr_sha256=hashlib.sha256(stderr).hexdigest())
        receipts.append(record)
        (out / 'commands.json').write_text(json.dumps(receipts, ensure_ascii=False, indent=2)+'\n')
        return proc

    mutate.run_cmd = observed
    selected = set(args.ids)
    unknown = selected - {m['id'] for m in definitions}
    if unknown:
        raise SystemExit('Unknown mutations: '+str(sorted(unknown)))
    (out / 'definitions.json').write_text(json.dumps(
        [m for m in definitions if m['id'] in selected], ensure_ascii=False, indent=2)+'\n')
    return mutate.run_pass(definitions, selected, root=root,
                           results_path=out/'results.json', audit_equivalents=True)


if __name__ == '__main__':
    sys.exit(main())
