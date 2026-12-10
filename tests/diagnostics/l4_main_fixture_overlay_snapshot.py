"""Build the additive L4 reconnect fixture from two fixed Git snapshots."""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import textwrap

import l4_native_fixture_snapshot as snapshot_builder

MAIN = '16f64b652bf9100c8db1d563dbba5b1c7f42a459'
BASE_FIXTURE_SHA256 = '25d6e1e2148d4d548473347e0e822b7941780634f5de418e0244f23a078329ea'


def decode(snapshot):
    raw = gzip.decompress(base64.b64decode(''.join(snapshot['payload_gzip_base64']), validate=True))
    if hashlib.sha256(raw).hexdigest() != snapshot['payload_sha256']:
        raise AssertionError('L4_MAIN_OVERLAY_INPUT_PAYLOAD_BYTES')
    return json.loads(raw)


def build(root):
    base_raw = (root / 'tests/fixtures/l4_native_history.json').read_bytes()
    if hashlib.sha256(base_raw).hexdigest() != BASE_FIXTURE_SHA256:
        raise AssertionError('L4_MAIN_OVERLAY_ORIGINAL_FIXTURE_UNCHANGED')
    base = decode(json.loads(base_raw))
    current = decode(snapshot_builder.snapshot(root, ref=MAIN))
    old_paths = set(base['originals']) | set(base['existence_only'])
    new_paths = set(current['originals']) | set(current['existence_only'])
    delta = {
        'originals': {path: value for path, value in current['originals'].items()
                      if base['originals'].get(path) != value},
        'existence_only': {path: value for path, value in current['existence_only'].items()
                           if base['existence_only'].get(path) != value},
        'remove': sorted(old_paths - new_paths),
    }
    payload = json.dumps(delta, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    stream = io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as bundle:
        bundle.write(payload)
    value = {
        'schema': 'geometry-l4-native-main-overlay/1',
        'base_sha': snapshot_builder.BASE,
        'main_sha': MAIN,
        'base_fixture_sha256': BASE_FIXTURE_SHA256,
        'acceptance': False,
        'purpose': 'Additive fixed-main input for temporary tests; not a current CI receipt or census.',
        'payload_sha256': hashlib.sha256(payload).hexdigest(),
        'payload_gzip_base64': textwrap.wrap(base64.b64encode(stream.getvalue()).decode('ascii'), 96),
    }
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode('utf-8'), delta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw, delta = build(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps({'main_sha': MAIN, 'acceptance': False, 'bytes': len(raw),
                      'sha256': hashlib.sha256(raw).hexdigest(),
                      'originals': len(delta['originals']),
                      'existence_only': len(delta['existence_only']),
                      'remove': len(delta['remove'])}))


if __name__ == '__main__':
    main()
