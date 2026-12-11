"""Generate H2 R-butt Canvas expectations from the independent #478 oracle.

No product header, native reply or browser result is an input. This does not
update any existing golden or declare an assertion count/cost.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORACLE = ROOT / 'tests/diagnostics/r03_retreat_oracle.py'
OUT = ROOT / 'tests/fixtures/framing_template_rbutt_canvas.json'
SOURCE = '233097379ecdb4873fa67939686c3bdcfbf7fe30'
CASE = {
    'bounds': [0, 0, 3709, 2000],
    'parameters': {'panelWidth': 915, 'panelLength': 1830, 'gap': 2,
                   'timberWidth': 27, 'timberDepth': 33, 'maxSecondarySpacing': 367},
    'layout': {'corner': 'min-min', 'lengthAlong': 'v'},
    'threshold': {'num': 8, 'den': 1}, 'seam_retreat': 'none', 'r_butt': True,
}


def produce():
    spec = importlib.util.spec_from_file_location('r03r_canvas_independent_oracle', ORACLE)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    expected = oracle.build(CASE)
    assert oracle.check(CASE, expected) == [], 'R03R_CANVAS_ORACLE_PRECONDITION'
    members = [[row['kind'], row['rect'], row['length']]
               for row in expected['members']]
    seam_sources = {(row['axis'], row['k']): row['center'] for row in expected['seam_rows']}
    shifts = [['u', row['seam_key'], seam_sources[('u', row['seam_key'])], row['shift']]
              for row in expected['members'] if row['kind'] == 'main' and row['shift']]
    assert shifts == [['u', 3, 3667, 1]], 'R03R_CANVAS_NONZERO_SHIFT'
    return {
        'schema': 'framing-template-rbutt-canvas-fixture/1', 'source': SOURCE,
        'oracle': {'path': str(ORACLE.relative_to(ROOT)),
                   'sha256': hashlib.sha256(ORACLE.read_bytes()).hexdigest()},
        'case': CASE,
        'template': {'id': 'flat-ceiling-rbutt', 'version': 1,
                     'policyFingerprint': '2e4d5dc2507d00558dfd5a02389391101210c999bed8265bbee0a2656e2b9de7'},
        'expected': {'members': members, 'seams': expected['seams'], 'marks': expected['marks'],
                     'shifts': shifts, 'panels': expected['panels']},
    }


if __name__ == '__main__':
    raw = (json.dumps(produce(), ensure_ascii=False, indent=2) + '\n').encode()
    OUT.write_bytes(raw)
    print(str(OUT.relative_to(ROOT)), len(raw), hashlib.sha256(raw).hexdigest())
