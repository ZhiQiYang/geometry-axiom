"""Generate only reviewed PF4B author fragments with the official encoder.

No census, cost, mutation ledger or derived architecture evidence is written.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import architecture_contract as architecture

EXCLUSIONS = {
    'geometry-web/canvas_sections/P5073.js': (
        '7f185664ab141232a609543ea08d406f23af32abdba393e0d3afd7bdf526ea23',
        'PF4B strict Canvas acceptance module, dispatched only by canvas_registry.js; not a product runtime dependency.'),
    'geometry-web/pf4b_app_diagnostic.js': (
        '6ee2a2b6e512f7c9354f02f238dc4b52b7438c27bec0487d112a60aa51842378',
        'PF4B isolated real Chromium and owned bridge diagnostic; not loaded by the product.'),
    'geometry-web/pf4b_app_cold_diagnostic.js': (
        'a69cb42eed352d47f7bfffee500af9ccd9f25610990c2fb9a04faa2b5e70f88d',
        'PF4B isolated gcanvas cold-open diagnostic with owned native and browser processes; not loaded by the product.'),
}
SOURCES = (
    ('geometry-web/panel-fill-snapshot-session.js', 'javascript',
     'PF4B exact owner, immutable source and input handoff, native candidate lifecycle and original receipt reconciliation'),
    ('geometry-web/panel-fill-snapshot-workspace.js', 'javascript',
     'PF4B existing inspector form, native ordinary-grid presentation and exact-owner transport'),
    ('geometry-web/panel_fill_snapshot_transport.py', 'python',
     'PF4B bounded snapshot request admission and server-owned native request file'),
)
ROUTER_BEFORE = '05d9bb2b7292605f70e540cbd48039315ce811c9b8f1dbaecea16620f6d422dc'
ROUTER_AFTER = 'a06360190cb29bf5779c0e0bf04f4d142e116352b306530c6a8b922e7adaccc2'
DRIVER_SHA = 'c78502ee1454e2bf6d3a5d5ac0a5dad6ac80907df3e5ffdd33391cdd5a9d83ce'


def digest(relative):
    return hashlib.sha256((ROOT / relative).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def main(phase):
    if phase not in ('T', 'P'):
        raise SystemExit('stage_h4_pf4b.py T|P')
    directory = ROOT / 'geometry-core/domain-decoupling'
    manifest = architecture.load_manifest(directory / 'product-architecture.json')
    before = architecture.fragment_manifest_files(manifest)
    allowed = set()
    if phase == 'T':
        for path, (sha, reason) in EXCLUSIONS.items():
            if digest(path) != sha:
                raise AssertionError('H4_PF4B_REVIEWED_TEST_CHANGED ' + path)
            entry = {'path': path, 'hashMode': 'lf', 'sha256': sha, 'reason': reason}
            old = next((row for row in manifest['exclusions'] if row['path'] == path), None)
            if old is not None and old != entry:
                raise AssertionError('H4_PF4B_EXCLUSION_CONFLICT ' + path)
            if old is None:
                manifest['exclusions'].append(entry)
            allowed.add('product-architecture.d/exclusions/' + path + '.json')
    else:
        if digest('geometry-web/serve.py') != ROUTER_AFTER or digest('geometry-web/scenario-workspace.js') != DRIVER_SHA:
            raise AssertionError('H4_PF4B_ROUTER_REVIEW_REQUIRED')
        routes = [row for row in manifest['htmlEmbedRoutes'] if row['router'] == 'geometry-web/serve.py']
        if len(routes) != 1 or routes[0]['routerSha256'] not in (ROUTER_BEFORE, ROUTER_AFTER):
            raise AssertionError('H4_PF4B_ROUTER_BASE_CHANGED')
        if routes[0]['driver'] != 'geometry-web/scenario-workspace.js' or routes[0]['driverSha256'] != DRIVER_SHA:
            raise AssertionError('H4_PF4B_DRIVER_CHANGED')
        routes[0]['routerSha256'] = ROUTER_AFTER
        allowed.add('product-architecture.d/htmlEmbedRoutes/6bbfa20cf83da82d0d08fa4622ffd85653822c7ff44f4a3ed8b7a98894b92766.json')
        for path, language, purpose in SOURCES:
            entry = {'path': path, 'language': language, 'layer': 'H', 'purpose': purpose}
            old = next((row for row in manifest['sources'] if row['path'] == path), None)
            if old is not None and old != entry:
                raise AssertionError('H4_PF4B_SOURCE_CONFLICT ' + path)
            if old is None:
                manifest['sources'].append(entry)
            allowed.add('product-architecture.d/sources/' + path + '.json')
    generated = architecture.fragment_manifest_files(manifest)
    changed = {path for path, raw in generated.items() if before.get(path) != raw}
    if not changed <= allowed:
        raise AssertionError('H4_PF4B_UNREVIEWED_FRAGMENT ' + repr(changed - allowed))
    for relative in sorted(allowed):
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(generated[relative])
        print(json.dumps({'fragment': path.relative_to(ROOT).as_posix(), 'bytes': len(generated[relative]),
                          'sha256': hashlib.sha256(generated[relative]).hexdigest()}, sort_keys=True))
    print('H4_PF4B_AUTHOR_DECLARATIONS_ONLY; census/cost/ME/AE unchanged')


if __name__ == '__main__':
    main(sys.argv[1])
