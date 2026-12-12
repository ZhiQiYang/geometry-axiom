#!/usr/bin/env python3
"""A4 measurement receipt: whole-house World usage and cross-version behaviour.

Builds tests/world_capacity_house.py through the public bridge of --bridge:
eight room shells with ceiling framing, then floor panel fills, then one native
`space` per room. Every step records the native id-space usage read back from
the dump. With --old-bridge it also replays the saved house file into an older
build (expected: explicit refusal, World unchanged) and an old-capacity project
into the new build (expected: byte-identical). Evidence only; it never edits
formal registries or expected counts.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import test_framing_template as framing  # noqa: E402
import world_capacity_house as house  # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def measure_house(bridge, directory):
    session = framing.Session(bridge)
    try:
        builder = house.HouseBuilder(session, directory, framing.POLICY_A)
        builder.ok('reset')
        builder.seed_sources()
        steps = []
        builder.build(record=steps.append)
        started = time.monotonic()
        floors = builder.finish_floors()
        floor_seconds = time.monotonic() - started
        spaces = []
        for step in builder.rooms:
            identifier = builder.ok('newid')['space']
            reply = session.command('line space %d boundary %s' % (identifier, ' '.join(map(str, step['surfaces']))))
            spaces.append({'room': step['room'], 'ok': reply.get('ok'), 'error': reply.get('error')})
        scene = builder.ok('dump')['text']
        return {'rooms': steps, 'after_floors': floors, 'floor_seconds': round(floor_seconds, 3),
                'native_spaces': spaces, 'final_counts': house.counts(scene),
                'scene_bytes': len(scene.encode('utf-8')), 'scene_sha256': hashlib.sha256(scene.encode()).hexdigest(),
                'scene': scene}
    finally:
        session.stop()


def replay(bridge, text, directory, name):
    path = Path(directory) / name
    path.write_text(text, encoding='utf-8')
    session = framing.Session(bridge)
    try:
        session.command('reset')
        before = session.command('dump')['text']
        reply = session.command('loadfile ' + str(path))
        after = session.command('dump')['text']
        return {'reply': {k: reply.get(k) for k in ('ok', 'code', 'status', 'error')},
                'world_unchanged': before == after, 'dump_equals_file': after == text,
                'file_unchanged': path.read_text(encoding='utf-8') == text}
    finally:
        session.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bridge', required=True)
    parser.add_argument('--old-bridge')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = {'schema': 'wcap-whole-house/1', 'platform': platform.platform(),
              'bridge_sha256': sha(args.bridge), 'house': [list(room) for room in house.ROOMS]}
    with tempfile.TemporaryDirectory(prefix='wcap-house-') as directory:
        started = time.monotonic()
        measured = measure_house(args.bridge, directory)
        measured['seconds'] = round(time.monotonic() - started, 3)
        scene = measured.pop('scene')
        report['measurement'] = measured
        if args.old_bridge:
            report['old_bridge_sha256'] = sha(args.old_bridge)
            report['old_bridge_opens_new_house'] = replay(args.old_bridge, scene, directory, 'house.scene')
            old_project = ''.join(f'boundary {i} outline 0,0 1000,0 1000,1000 0,1000\n' for i in range(1, 17))
            old_project += ''.join(f'placement {i} on boundary {i} origin {i * 2000} 0 9000 u +x v +y\n'
                                   for i in range(1, 17))
            report['old_project_in_old_bridge'] = replay(args.old_bridge, old_project, directory, 'old.scene')
            report['old_project_in_new_bridge'] = replay(args.bridge, old_project, directory, 'old.scene')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'measurement'}, ensure_ascii=False, indent=2))
    print(json.dumps(report['measurement']['final_counts'], ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
