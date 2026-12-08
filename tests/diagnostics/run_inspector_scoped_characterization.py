#!/usr/bin/env python3
"""Run the explicit inspector work-screen census in separate browsers, in order.

This is reproducible local browser evidence, not an official CI cost receipt.
Each child uses the existing native freshness and runtime identity checks.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--select', help='Comma-separated exact run IDs from the manifest')
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    manifest_path = Path(__file__).with_name('inspector_scoped_runs.json')
    manifest_bytes = manifest_path.read_bytes()
    runs = json.loads(manifest_bytes)['runs']
    if args.select:
        selected = args.select.split(',')
        unknown = set(selected) - {run['id'] for run in runs}
        if unknown:
            parser.error('Unknown run IDs: ' + ', '.join(sorted(unknown)))
        runs = [run for run in runs if run['id'] in selected]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / 'runs.source.json').write_bytes(manifest_bytes)
    (out / 'runner.source.py').write_bytes(Path(__file__).read_bytes())
    sources = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted((root / 'geometry-web').glob('*.js'))}
    results = []
    report = {'schema': 'geometry-inspector-census/1', 'head': subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
        'source_sha256': sources, 'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
        'results': results, 'acceptance': False}
    for run in runs:
        started = time.monotonic()
        run_out = out / run['id']
        environment = dict(os.environ, **run['env'])
        command = [sys.executable, str(Path(__file__).with_name('run_dom_id_audit.py')),
                   '--out', str(run_out), str(root / run['script'])]
        with (out / (run['id'] + '.raw')).open('wb') as raw:
            child = subprocess.run(command, cwd=root, env=environment, stdout=raw, stderr=subprocess.STDOUT)
        row = {'id': run['id'], 'exit': child.returncode, 'seconds': time.monotonic() - started}
        trace = run_out / 'inspector-characterization.json'
        if trace.exists():
            row['states'] = len(json.loads(trace.read_text())['traces'])
            row['trace_sha256'] = hashlib.sha256(trace.read_bytes()).hexdigest()
        if args.baseline:
            base_trace = args.baseline / run['id'] / 'inspector-characterization.json'
            comparison = ['node', str(Path(__file__).with_name('inspector_scoped_characterization.cjs')),
                          str(base_trace), str(trace)]
            with (out / (run['id'] + '.diff.json')).open('wb') as diff:
                row['comparison_exit'] = subprocess.run(comparison, cwd=root, stdout=diff,
                                                        stderr=subprocess.STDOUT).returncode
        results.append(row)
        (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(row), flush=True)
        current = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted((root / 'geometry-web').glob('*.js'))}
        if sources != current:
            raise RuntimeError('Product source changed during census; stop instead of mixing versions.')
    return int(any(row['exit'] or row.get('comparison_exit', 0) for row in results))


if __name__ == '__main__':
    raise SystemExit(main())
