"""Capture actual shipped /1,/2,/7 wire values; normalize only random owner keys."""
from copy import deepcopy
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from test_framing_template import FramingTemplateHarness, PARAMETERS, POLICY

POLICIES = {1: POLICY,
            2: '3641dec4060cfcf062e2f1d55f341ecb5ae5023da4a4d8a3aba2c3c4110b6d58',
            7: '927938b689f2422c2ad5ab2f30870b4fbd504fc81047c0b4874dfd8702ba4f15'}


def normalized(value):
    if isinstance(value, list):
        return [normalized(item) for item in value]
    if isinstance(value, dict):
        return {key: ('<random-key>' if key in ('contextKey', 'ownerKey') else normalized(item))
                for key, item in value.items()}
    return value


def capture(executable):
    rows = []
    for version in (1, 2, 7):
        for corner in ('min-min', 'max-min', 'min-max', 'max-max'):
            for along in ('u', 'v'):
                harness = FramingTemplateHarness('runTest')
                harness.executable = str(executable)
                try:
                    harness.setUp()
                    # /1 uses its shipped common-policy room; /2 and /7 use
                    # the fixed-jig room. Rotate the room with the long axis.
                    dimensions = (3740, 2000 if version == 1 else 3301)
                    if along == 'u':
                        dimensions = dimensions[::-1]
                    harness.surface(*dimensions)
                    template = dict(id='flat-ceiling', version=version, policyFingerprint=POLICIES[version])
                    request = dict(schema=f'framing-template-read/{version}', boundaryId=1)
                    if version != 1:
                        request['template'] = template
                    read = harness.packet('framing-template-read', request)
                    harness.assertTrue(read.get('ok'), 'H2_LEGACY_READ_ACCEPTED: '+repr(read))
                    payload = harness.request(read=read, corner=corner, along=along)
                    payload['template'] = template
                    if version == 7:
                        payload['sources']['obstacles'] = []
                    before = harness.snapshot()
                    preview = harness.packet('framing-template-preview', payload)
                    harness.assertTrue(preview.get('ok') and preview.get('preview', {}).get('valid'),
                                       'H2_LEGACY_PREVIEW_ACCEPTED: '+repr(preview))
                    harness.assertEqual(before, harness.snapshot(), 'H2_PARITY_PREVIEW_ZERO_WRITE')
                    confirm = harness.terminal(preview)
                    harness.assertTrue(confirm.get('ok'), 'H2_LEGACY_CONFIRM_ACCEPTED: '+repr(confirm))
                    after = harness.snapshot()
                    rows.append(dict(version=version, corner=corner, along=along, dimensions=dimensions,
                                     read=normalized(read), preview=normalized(preview),
                                     confirm=normalized(confirm), dump=after[0],
                                     revision=after[1], newid=after[2]))
                finally:
                    harness.doCleanups()
    return rows


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bridge', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    data = encoded(capture(args.bridge))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(json.dumps({'cases': 24, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                      'binary_sha256': hashlib.sha256(args.bridge.read_bytes()).hexdigest(),
                      'normalization': ['contextKey', 'ownerKey']}, ensure_ascii=False))
