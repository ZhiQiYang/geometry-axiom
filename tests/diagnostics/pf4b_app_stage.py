"""Stage the single W3-reviewed iframe router author declaration.

The reviewed serve.py delta adds only the bounded snapshot POST admission and
dispatch. GET, scenario selection, root index routing and the iframe driver
are unchanged. This uses the original fragment encoder; it creates no scan,
cost, census, mutation or CI receipt. Any later source edit needs a new review.
"""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import architecture_contract as architecture

MANIFEST = ROOT / 'geometry-core/domain-decoupling/product-architecture.json'
ROUTER_BEFORE = '05d9bb2b7292605f70e540cbd48039315ce811c9b8f1dbaecea16620f6d422dc'
ROUTER_REVIEWED = 'a06360190cb29bf5779c0e0bf04f4d142e116352b306530c6a8b922e7adaccc2'
DRIVER_REVIEWED = 'c78502ee1454e2bf6d3a5d5ac0a5dad6ac80907df3e5ffdd33391cdd5a9d83ce'
FRAGMENT = 'product-architecture.d/htmlEmbedRoutes/6bbfa20cf83da82d0d08fa4622ffd85653822c7ff44f4a3ed8b7a98894b92766.json'


def digest(relative):
    return hashlib.sha256((ROOT / relative).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def main():
    value = architecture.load_manifest(MANIFEST)
    if digest('geometry-web/serve.py') != ROUTER_REVIEWED:
        raise SystemExit('PF4B_APP_ROUTER_REVIEW_REQUIRED')
    if digest('geometry-web/scenario-workspace.js') != DRIVER_REVIEWED:
        raise SystemExit('PF4B_APP_IFRAME_DRIVER_REVIEW_REQUIRED')
    routes = [entry for entry in value['htmlEmbedRoutes']
              if entry['router'] == 'geometry-web/serve.py']
    if len(routes) != 1:
        raise SystemExit('PF4B_APP_ROUTER_DECLARATION_COUNT')
    route = routes[0]
    if route['routerSha256'] not in {ROUTER_BEFORE, ROUTER_REVIEWED}:
        raise SystemExit('PF4B_APP_ROUTER_PREVIOUS_PIN_DIFFERS')
    expected = {
        'source': 'geometry-web/index.html', 'elementId': 'scenarioEditorFrame',
        'driver': 'geometry-web/scenario-workspace.js', 'driverSha256': DRIVER_REVIEWED,
        'router': 'geometry-web/serve.py', 'receiver': 'owner.frame',
        'queryValue': 'context', 'srcPrefix': '/?scenario=',
        'target': 'geometry-web/index.html', 'loadCount': 1, 'resetCount': 2,
        'purpose': 'Audited scenario editor: exact frame binding and src assignments; serve.py urlsplit/query selection serves the same root index document. Host driver/router digests require re-review on change.'}
    if {key: val for key, val in route.items() if key != 'routerSha256'} != expected:
        raise SystemExit('PF4B_APP_IFRAME_ROUTE_REVIEW_REQUIRED')
    route['routerSha256'] = ROUTER_REVIEWED
    generated = architecture.fragment_manifest_files(value)
    for relative, raw in generated.items():
        if relative != FRAGMENT and (MANIFEST.parent / relative).read_bytes() != raw:
            raise SystemExit('PF4B_APP_UNRELATED_FRAGMENT_CHANGED: ' + relative)
    target = MANIFEST.parent / FRAGMENT
    target.write_bytes(generated[FRAGMENT])
    print(target.relative_to(ROOT))


if __name__ == '__main__':
    main()
