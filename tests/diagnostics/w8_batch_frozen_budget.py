"""Compare every fresh sample with the unchanged archived #510 budgets.

No percentile discards samples. The inherited probe's proposedUpperMs is not
used; fixed56-4 preview remains 180 ms. This is a diagnostic, not an official
cost receipt or a claim about the historical AMD runner's scheduler.
"""
from pathlib import Path
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE_SHA = '91554eced0c16b964eb295185579f69038ebe091fb4440a8435a9d48da957b3b'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,required=True)
    args=p.parse_args()
    source=(ROOT / 'tests/fixtures/w8_batch_original_budget.json').read_bytes()
    if hashlib.sha256(source).hexdigest()!=ARCHIVE_SHA:
        raise AssertionError('W8_FROZEN_BUDGET_BYTE_PIN')
    budgets=json.loads(source)
    report=json.loads(args.report.read_bytes())
    if report['status']!='measured' or report['repeats']!=5:
        raise AssertionError('W8_ALL_FIVE_FRESH_SAMPLES_REQUIRED')
    if {c['key'] for c in report['cases']}!=set(budgets['cases']):
        raise AssertionError('W8_COMPLETE_FROZEN_CASE_SET')
    failures=[]
    for case in report['cases']:
        if len(case['samples'])!=5:
            raise AssertionError('W8_NO_DROPPED_SAMPLE')
        for operation in ('preview','confirm'):
            limit=budgets['cases'][case['key']][operation]
            samples=[s['batch']['operationsMs'][operation] for s in case['samples']]
            print(json.dumps({'case':case['key'],'operation':operation,'limitMs':limit,'allSamplesMs':samples},ensure_ascii=False))
            for index,value in enumerate(samples):
                if value>limit:
                    failures.append({'case':case['key'],'operation':operation,'index':index,'actualMs':value,'limitMs':limit})
    print(json.dumps({'status':'FAIL' if failures else 'PASS','exceedances':failures,
                      'historicalOutlier':'fixed56-4 preview index 2 = 185.637619 ms > 180 ms; retained, cause unconfirmed',
                      'formalCostReceipt':False},ensure_ascii=False,sort_keys=True))
    return bool(failures)


if __name__=='__main__':
    raise SystemExit(main())
