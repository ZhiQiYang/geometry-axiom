#!/usr/bin/env python3
"""Run the original A1 suite / original withdrawal / original suite, unchanged."""
import argparse
from datetime import datetime, timezone
import filecmp
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
INPUTS = ('geometry-core/kernel/source.c', 'tests/test_geo381_key_exact.py',
          'tests/geo381_key_exact_harness.c', 'tests/geo381_source_trace.h',
          'tests/diagnostics/r381_equiv/withdrawal.py')
SUITE_TIMEOUT_SECONDS = 1200


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def binding():
    return {name: sha(ROOT / name) for name in INPUTS}


def utc():
    return datetime.now(timezone.utc).isoformat()


def pack(out):
    """Preserve every path; deduplicate only identical complete gzip originals."""
    seen, rows = {}, []
    for path in sorted(out.rglob('graph.bin.gz')):
        key = (path.stat().st_size, sha(path))
        original = seen.get(key)
        if original is None:
            seen[key] = path
            continue
        if not filecmp.cmp(path, original, shallow=False):
            raise RuntimeError('Equal digest but different complete graph bytes')
        temporary = path.with_name(path.name + '.identical-link')
        os.link(original, temporary)
        os.replace(temporary, path)
        rows.append({'path': str(path.relative_to(out)), 'same_bytes_as': str(original.relative_to(out)),
                     'bytes': key[0], 'sha256': key[1], 'complete_byte_comparison': True})
    write_json(out / 'graph-storage-deduplication.json', rows)
    members = [path for path in sorted(out.rglob('*')) if path.is_file()]
    write_json(out / 'members.json', [{'path': str(path.relative_to(out)), 'bytes': path.stat().st_size,
                                      'sha256': sha(path)} for path in members])
    archive = out.with_name(out.name + '.tar.gz')
    if archive.exists():
        raise RuntimeError('Refuse to overwrite an earlier archive')
    with tarfile.open(archive, 'x:gz', compresslevel=1, format=tarfile.PAX_FORMAT) as handle:
        handle.add(out, arcname=out.name)
    write_json(archive.with_suffix(archive.suffix + '.receipt.json'),
               {'archive': archive.name, 'bytes': archive.stat().st_size,
                'sha256': sha(archive), 'original_paths_preserved': True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    state = {'schema': 'r381-original-withdrawal-ci/1', 'success': False, 'started_utc': utc(),
             'suite_timeout_seconds': SUITE_TIMEOUT_SECONDS, 'phases': [], 'inputs_before': binding(),
             'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
             'tree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=ROOT, text=True).strip(),
             'runner': {key: os.environ.get(key) for key in
                        ('GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'RUNNER_NAME', 'ImageVersion')}}
    expected_head = os.environ.get('R381_EXPECTED_HEAD')
    result = 1
    try:
        if state['head'] != expected_head:
            raise RuntimeError('Checkout differs from the exact triggering SHA')
        for name in INPUTS:
            destination = out / 'inputs' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((ROOT / name).read_bytes())
        for phase in ('before', 'withdrawn', 'restored'):
            directory = out / phase
            directory.mkdir()
            env = dict(os.environ)
            if phase == 'withdrawn':
                command = [sys.executable, '-B', 'tests/diagnostics/r381_equiv/withdrawal.py',
                           '--out', str(directory / 'withdrawal')]
                env.pop('GEO381_EQUIV_LOG', None)
            else:
                command = [sys.executable, '-B', '-m', 'unittest', '-v', 'tests.test_geo381_key_exact']
                env['GEO381_EQUIV_LOG'] = str(directory / 'samples')
            row = {'phase': phase, 'command': command, 'started_utc': utc(), 'returncode': None}
            state['phases'].append(row)
            write_json(out / 'manifest.json', state)
            print('START ' + phase, flush=True)
            started = time.monotonic()
            with (directory / 'stdout.bin').open('wb') as stdout, (directory / 'stderr.bin').open('wb') as stderr:
                process = subprocess.run(command, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                         timeout=SUITE_TIMEOUT_SECONDS)
            row.update(returncode=process.returncode, wall_s=time.monotonic() - started, finished_utc=utc())
            row['inputs_after'] = binding()
            if row['inputs_after'] != state['inputs_before']:
                raise RuntimeError('Original inputs changed during ' + phase)
            if phase != 'withdrawn':
                log = (directory / 'stderr.bin').read_text(encoding='utf-8')
                row['original_three_tests_passed'] = bool(re.search(r'Ran 3 tests in [0-9.]+s', log)
                                                          and log.rstrip().endswith('OK'))
            print('DONE ' + phase + ' exit=' + str(process.returncode), flush=True)
            write_json(out / 'manifest.json', state)
        withdrawal = json.loads((out / 'withdrawn/withdrawal/summary.json').read_text())
        state['withdrawal_accepted'] = withdrawal['accepted_withdrawal']
        state['original_suite_passes'] = all(row.get('original_three_tests_passed') for row in state['phases']
                                             if row['phase'] != 'withdrawn')
        state['observed_exits'] = [row['returncode'] for row in state['phases']]
        state['success'] = (state['observed_exits'] == [0, 1, 0] and state['withdrawal_accepted']
                            and state['original_suite_passes'])
        if not state['success']:
            raise RuntimeError('Require original 3/3, accepted named withdrawal failure, original 3/3')
        result = 0
    except BaseException as error:
        state['error'] = type(error).__name__ + ': ' + str(error)
        traceback.print_exc()
    finally:
        state['finished_utc'] = utc()
        state['inputs_after'] = binding()
        state['inputs_stable'] = state['inputs_after'] == state['inputs_before']
        state['success'] = state['success'] and state['inputs_stable']
        write_json(out / 'manifest.json', state)
        pack(out)
    return result if state['success'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
