"""Produce only reviewed PF6 author fragments with the existing encoder.

This does not measure suites/canvas, import costs, or write derived evidence.
The three existing source digests are reviewed exact byte identities.
"""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import architecture_contract as architecture

REVIEWED = {
    'geometry-web/serve.py': (
        '751b98128e9ac089d39b0e6e01263174ab33ba36aea9f0a74048b85fd4f521aa',
        '05d9bb2b7292605f70e540cbd48039315ce811c9b8f1dbaecea16620f6d422dc'),
    'geometry-web/panel_fill_workflow_test.js': (
        'db33ed38673fc783bdf8d2acf6fa47f3a873b742793e277cf9da3280f7c37d36',
        '8093ece2c8f8948444b74e4acbcb4ef2b473f5f625653ece8108397abffc8b5c'),
    'geometry-web/panel_fill_grid_workflow_test.js': (
        'aa248dfc8aee5f962d87acf2f99234ad352ef3dccc39f56ac0c13eb9b48fe8cb',
        'e33d54946d18ab42dc69435df2a6baee9e8d0ea592dd279c24337dcf364bbba8'),
}
NEW_SOURCES = (
    ('geometry-web/panel-fill-builder-session.js', 'javascript',
     'PF6 App exact candidate owner, explicit selected-set lifecycle and original receipt reconciliation'),
    ('geometry-web/panel-fill-builder-workspace.js', 'javascript',
     'PF6 existing face form, explicit sources and native selected-world presentation host'),
    ('geometry-web/panel_fill_builder_transport.py', 'python',
     'PF6 bounded HTTP admission and server-owned native request files'),
)
CANVAS = 'geometry-web/canvas_sections/P1286.js'
CANVAS_SHA = '1d4e166d47ec9766dc4f1b7170c7a75a646a13049e8d7af9c12b7974605806e7'


def sha(relative):
    return hashlib.sha256((ROOT / relative).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def main():
    base = ROOT / 'geometry-core/domain-decoupling'
    manifest = architecture.load_manifest(base / 'product-architecture.json')
    before = architecture.fragment_manifest_files(manifest)
    for relative, (old, new) in REVIEWED.items():
        if sha(relative) != new:
            raise AssertionError('H4_PF6_REVIEWED_SOURCE_CHANGED ' + relative)
        if relative.endswith('serve.py'):
            entry = next(row for row in manifest['htmlEmbedRoutes'] if row.get('router') == relative)
            if entry['routerSha256'] not in (old, new):
                raise AssertionError('H4_PF6_ROUTER_BASE_CHANGED')
            entry['routerSha256'] = new
        else:
            entry = next(row for row in manifest['exclusions'] if row['path'] == relative)
            if entry['sha256'] not in (old, new):
                raise AssertionError('H4_PF6_EXCLUSION_BASE_CHANGED ' + relative)
            entry['sha256'] = new
        print(json.dumps({'source': relative, 'old': old, 'new': new}, sort_keys=True))
    existing = {row['path']: row for row in manifest['sources']}
    for relative, language, purpose in NEW_SOURCES:
        entry = {'path': relative, 'language': language, 'layer': 'H', 'purpose': purpose}
        if relative in existing:
            if existing[relative] != entry:
                raise AssertionError('H4_PF6_SOURCE_DECLARATION_CONFLICT ' + relative)
        else:
            manifest['sources'].append(entry)
    if sha(CANVAS) != CANVAS_SHA:
        raise AssertionError('H4_PF6_CANVAS_REVIEWED_SOURCE_CHANGED')
    entry = {'path': CANVAS, 'hashMode': 'lf', 'sha256': CANVAS_SHA,
             'reason': 'PF6 P1286 strict CDP acceptance: normal face entry, selected-world controls, reload and readonly peer; dispatched only by canvas_registry.js, never a product runtime dependency.'}
    existing_canvas = next((row for row in manifest['exclusions'] if row['path'] == CANVAS), None)
    if existing_canvas is None:
        manifest['exclusions'].append(entry)
    elif existing_canvas != entry:
        raise AssertionError('H4_PF6_CANVAS_DECLARATION_CONFLICT')
    planned = architecture.fragment_manifest_files(manifest)
    allowed = {'product-architecture.d/sources/' + relative + '.json' for relative, _, _ in NEW_SOURCES}
    allowed.update('product-architecture.d/exclusions/' + relative + '.json' for relative in [CANVAS, *[p for p in REVIEWED if not p.endswith('serve.py')]])
    allowed.add('product-architecture.d/htmlEmbedRoutes/6bbfa20cf83da82d0d08fa4622ffd85653822c7ff44f4a3ed8b7a98894b92766.json')
    changed = [relative for relative, raw in planned.items() if before.get(relative) != raw]
    if not set(changed) <= allowed:
        raise AssertionError('H4_PF6_UNREVIEWED_ENCODER_CHANGE ' + repr(changed))
    for relative in sorted(allowed):
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = planned[relative]
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
        print(json.dumps({'fragment': path.relative_to(ROOT).as_posix(), 'bytes': len(raw),
                          'sha256': hashlib.sha256(raw).hexdigest()}, sort_keys=True))
    print('H4_PF6_AUTHOR_FRAGMENTS_ONLY; P2052/cost/census/ME/AE unchanged')


if __name__ == '__main__':
    main()
