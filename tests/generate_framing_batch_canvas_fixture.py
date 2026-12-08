"""Generate new H2 batch Canvas expected values from main's unified oracle.

No product generator is imported and no observed browser/native result is used.
The fixture is test-only and does not confer product authorization.
"""
import hashlib
import json
from pathlib import Path

from r03_composition.api import evaluate
from r03_composition.cases import base_case

ROOT = Path(__file__).resolve().parents[1]


def main():
    rows = []
    for version in (1,2):
        case = base_case(3740,2000)
        case['policies'].update(seam_retreat='none',r_butt=False,opening_rule='reject',
                                mark_mode='legacy_common' if version==1 else 'fixed_jig')
        expected = evaluate(case)
        if expected['status']!='geometry_ok' or expected['independent_failures'] or expected['product_authorized']:
            raise RuntimeError('H2_BATCH_CANVAS_ORACLE_INVALID: '+repr(expected))
        along=case['layout']['lengthAlong']
        across='v' if along=='u' else 'u'
        seams={across:expected['seams_a'],along:expected['seams_b']}
        marks=sorted({m['at'] for m in expected['members']
                      if m['kind']=='secondary' and m.get('mark_role')=='mark'})
        rows.append({'version':version,'input':case,'expected':{
            'members':[[m['kind'].split(':')[0],m['role'],m['rect'],m['length']] for m in expected['members']],
            'seams':seams,'marks':marks}})
    oracle = ROOT / 'tests/r03_composition'
    pins = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(oracle.rglob('*.py'))}
    value = {'schema':'h2-framing-batch-canvas-fixture/1',
             'oracle':{'entry':'tests/r03_composition/api.py:evaluate','sha256':pins},'faces':rows}
    target = ROOT / 'tests/fixtures/framing_template_batch_canvas.json'
    if target.exists():
        raise RuntimeError('Refuse replacing an existing expected fixture')
    target.write_text(json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n',newline='\n')
    print('Generated',target.relative_to(ROOT),'from independent unified oracle; Chromium 未驗')


if __name__=='__main__':
    main()
