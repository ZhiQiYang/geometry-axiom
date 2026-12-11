"""Read-only research: exercise the existing scanner on all 70 actual K sources.

Synthetic W probes are inert and exist only in a temporary source tree. This is
not a product manifest or a construction rule.
"""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path('/tmp/r15-second-template-s2-20261209')
sys.path.insert(0, str(ROOT / 'tests'))
from architecture_contract import scan, load_manifest


def main():
    original = load_manifest(ROOT / 'geometry-core/domain-decoupling/product-architecture.json')
    config = deepcopy(original)
    config.update(sourceRoots=['geometry-core', 'geometry-templates'], sourceFiles=[],
                  sources=[deepcopy(x) for x in original['sources'] if x['layer'] == 'K'],
                  exclusions=[], htmlScriptRoutes=[], javascriptImportRoutes=[],
                  htmlEmbedRoutes=[], trustedVendorBundles=[],
                  searchRoots={'c': ['.', 'geometry-core/kernel'],
                               'python': ['geometry-core'], 'javascript': ['geometry-core']})
    with tempfile.TemporaryDirectory(prefix='r15-any-template-') as folder:
        root = Path(folder)
        (root / 'geometry-templates').mkdir()
        for entry in config['sources']:
            target = root / entry['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / entry['path'], target)
        base = scan(root, config)
        assert base.ok, base.to_dict()
        print(json.dumps({'label': 'all-actual-k-without-any-template', 'sourceCount': len(base.sources), 'ok': base.ok}))
        for domain in ['woodworking', 'suspended_ceiling', 'future_unspecified_domain']:
            path = root / 'geometry-templates' / domain
            path.mkdir()
            module = 'probe_' + domain
            domain_sources = [
                ('probe.h', 'c', 'int probe_value;\n'),
                (module + '.py', 'python', 'value = 1\n'),
                ('probe.mjs', 'javascript', 'export const value = 1;\n'),
            ]
            for filename, language, source in domain_sources:
                target = path / filename
                target.write_text(source, encoding='utf-8')
                config['sources'].append({'path': target.relative_to(root).as_posix(), 'layer': 'W',
                                          'language': language, 'purpose': 'Temporary dependency negative control'})
            config['searchRoots']['python'].append(path.relative_to(root).as_posix())
            controls = [
                ('native-direct', 'geometry-core/kernel/geometry.c',
                 '#include "../../geometry-templates/' + domain + '/probe.h"\n'),
                ('native-through-header', 'geometry-core/kernel/geometry.h',
                 '#include "../../geometry-templates/' + domain + '/probe.h"\n'),
                ('python-import', 'geometry-core/geometry_kernel/canonical.py', 'import ' + module + '\n'),
                ('javascript-import', 'geometry-core/interval-allocation.js',
                 'import "../geometry-templates/' + domain + '/probe.mjs";\n'),
            ]
            for label, relative, mutation in controls:
                target = root / relative
                before = target.read_bytes()
                clean = scan(root, config)
                assert clean.ok, clean.to_dict()
                target.write_bytes(before + b'\n' + mutation.encode())
                denied = scan(root, config)
                hits = [x for x in denied.diagnostics if x.code == 'LAYER_DIRECTION' and x.direction == 'K -> W' and x.path == relative]
                assert not denied.ok and hits, denied.to_dict()
                if label == 'native-through-header':
                    assert any(len(x.chain) >= 3 for x in hits), denied.to_dict()
                target.write_bytes(before)
                restored = scan(root, config)
                assert restored.ok, restored.to_dict()
                print(json.dumps({'domain': domain, 'label': label, 'sequence': [0, 1, 0],
                                  'diagnostic': hits[0].__dict__}, ensure_ascii=False))
        target = root / 'geometry-templates' / 'future_unspecified_domain' / 'unregistered.h'
        target.write_text('int extra;\n', encoding='utf-8')
        denied = scan(root, config)
        assert any(x.code == 'SOURCE_UNREGISTERED' and x.path == target.relative_to(root).as_posix()
                   for x in denied.diagnostics), denied.to_dict()
        print(json.dumps({'label': 'unregistered-future-template', 'diagnostic': denied.diagnostics[0].__dict__}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
