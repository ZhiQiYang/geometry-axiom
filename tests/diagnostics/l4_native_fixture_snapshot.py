"""Build the offline L4 replay fixture from fixed Git blobs, never CI evidence.

Only this reproducibility tool needs the historical commit. The registered
test reads the checked-in, SHA256-pinned fixture without Git or network access.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import textwrap

BASE = '43d7e01f98515d894cbd3a539391efcb0cc51e7c'
SCHEMA = 'geometry-l4-native-replay-fixture/1'
ROOTS = ('tests/registry-layout.json', 'tests/suites.d', 'tests/native-costs.d',
         'tests/registry-evidence', 'tests/native_shard_evidence')


def snapshot(root, ref=BASE):
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
    result = subprocess.run(['git', '-C', str(root), 'ls-tree', '-r', '--name-only',
                             ref, '--', *ROOTS], capture_output=True, check=True,
                            text=True, timeout=30, env=env)

    def originals(paths):
        paths = sorted(set(paths))
        process = subprocess.run(['git', '-C', str(root), 'cat-file', '--batch'],
                                 input=''.join(ref + ':' + path + '\n' for path in paths).encode(),
                                 capture_output=True, check=True, timeout=30, env=env)
        data, offset, found = process.stdout, 0, {}
        for relative in paths:
            end = data.index(b'\n', offset)
            header = data[offset:end].split()
            if len(header) != 3 or header[1] != b'blob':
                raise AssertionError('L4_NATIVE_BASELINE_GIT_BLOB_REQUIRED: ' + relative)
            size = int(header[2])
            raw = data[end + 1:end + 1 + size]
            if len(raw) != size or data[end + 1 + size:end + 2 + size] != b'\n':
                raise AssertionError('L4_NATIVE_BASELINE_GIT_BLOB_BYTES: ' + relative)
            offset = end + 2 + size
            found[relative] = raw
        if offset != len(data):
            raise AssertionError('L4_NATIVE_BASELINE_GIT_BATCH_TRAILING_BYTES')
        return found

    blobs = originals(result.stdout.splitlines())
    suites = {json.loads(raw)['name']: json.loads(raw)
              for path, raw in blobs.items() if path.startswith('tests/suites.d/')}
    costs = [json.loads(raw) for path, raw in blobs.items()
             if path.startswith('tests/native-costs.d/')]
    required_sources = {path for cost in costs if cost['kind'] == 'ci-report'
                        for path in suites[cost['name']]['files']}
    all_sources = {path for row in suites.values() for path in row['files']}
    sources = originals(all_sources)
    blobs.update({path: sources[path] for path in required_sources})
    # Historical declarations validate file existence, not source bytes. Do
    # not duplicate seven MB of code that this fixture never executes. Only
    # the receipt-bound sources above retain executable original bytes.
    existence_only = sorted(all_sources - blobs.keys())
    payload = json.dumps({
        'originals': {path: raw.decode('utf-8') for path, raw in sorted(blobs.items())},
        'existence_only': {
            path: {'original_bytes': len(sources[path]),
                   'original_sha256': hashlib.sha256(sources[path]).hexdigest()}
            for path in existence_only},
    }, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    stream = io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as bundle:
        bundle.write(payload)
    compressed = stream.getvalue()
    return {
        'schema': SCHEMA,
        'base_sha': ref,
        'acceptance': False,
        'purpose': 'Offline temporary unit-test input; not a CI receipt or census.',
        'payload_sha256': hashlib.sha256(payload).hexdigest(),
        'payload_gzip_base64': textwrap.wrap(base64.b64encode(compressed).decode('ascii'), 96),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    value = snapshot(args.root)
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode('utf-8')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps({'acceptance': False, 'base_sha': BASE, 'path': str(args.output),
                      'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}))


if __name__ == '__main__':
    main()
