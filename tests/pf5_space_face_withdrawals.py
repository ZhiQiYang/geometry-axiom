"""Local PF5 ceiling-entry 0/1/0 checks using the existing exact Node judge.

Copies only the selected source closure, retains the original 60 second child
limit and structured event reporter, and never treats setup/runtime failures as
a killed source withdrawal. This is not a Chromium or official ME receipt.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

import pf5_spatial_ui_withdrawals as judge

ROOT = Path(__file__).resolve().parents[1]
TEST = 'tests/test_pf5_space_face.js'
MODULE = 'geometry-web/panel-fill-space-face.js'
SPACE = 'geometry-web/space-workspace.js'
FORM = 'geometry-web/panel-fill-workspace.js'
FILES = [TEST, MODULE, SPACE, FORM]
SOURCE_TEST = 'PF5_SPACE_EXACT_FRAME_AND_REGION: selected native face is copied without model-to-World identity inference'
CASES = [
    {'id': 'H4_9_WITHDRAW_NO_SPACE_FACE_ENTRY', 'test': 'H4_9_NO_SPACE_FACE_ENTRY: the real saved-model renderer lists faces without any finish or copy entry',
     'path': SPACE, 'before': '實際邊界"}</span></li>`).join(""); // H4_9_NO_SPACE_FACE_ENTRY',
     'after': '實際邊界"}</span><button type="button" class="sm-button" data-sm-finish-face="${f.placement_id}" disabled>完成面與鋪排（這一版未開放）</button></li>`).join(""); // H4_9_NO_SPACE_FACE_ENTRY',
     'marker': 'H4_9_NO_FINISH_FACE_ENTRY', 'assertion_source': "assert.doesNotMatch(html,/data-sm-finish-face/,'H4_9_NO_FINISH_FACE_ENTRY')",
     'operator': 'doesNotMatch', 'expected': {'kind': 'regexp', 'source': 'data-sm-finish-face', 'flags': ''}},
    {'id': 'PF5_SPACE_WITHDRAW_EXACT_NATIVE_FRAME', 'test': SOURCE_TEST, 'path': MODULE,
     'before': 'frame:checkedFrame(host.frame)', 'after': 'frame:checkedFrame({...host.frame,origin:[0,0,0]})',
     'marker': 'PF5_SPACE_EXACT_CEILING_HEIGHT', 'assertion_source': "assert.equal(source.frame.origin[2],2800,'PF5_SPACE_EXACT_CEILING_HEIGHT')",
     'operator': 'strictEqual', 'expected': {'kind': 'number', 'value': 2800}, 'actual': {'kind': 'number', 'value': 0}},
    {'id': 'PF5_SPACE_WITHDRAW_ALL_NATIVE_HOLES', 'test': SOURCE_TEST, 'path': MODULE,
     'before': "region.holes.map(hole=>' hole '+ring(hole)).join('')", 'after': "region.holes.slice(0,0).map(hole=>' hole '+ring(hole)).join('')",
     'marker': 'PF5_SPACE_ALL_LOOPS_IN_SINGLE_SURFACE',
     'assertion_source': "assert.equal(command.command,'surface 71 origin 17 -23 2800 u +x v +y outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20','PF5_SPACE_ALL_LOOPS_IN_SINGLE_SURFACE')",
     'operator': 'strictEqual', 'expected': {'kind': 'string', 'value': 'surface 71 origin 17 -23 2800 u +x v +y outline 0,0 120,0 120,100 0,100 hole 20,20 20,40 40,40 40,20'},
     'actual': {'kind': 'string', 'value': 'surface 71 origin 17 -23 2800 u +x v +y outline 0,0 120,0 120,100 0,100'}},
    {'id': 'PF5_SPACE_WITHDRAW_SOURCE_RECHECK', 'test': 'PF5_SPACE_STALE_ALLOCATION_NEVER_DISPATCHES_SURFACE', 'path': MODULE,
     'before': 'assert(run===generation&&owner.current()); // PF5_SPACE_RECHECK_BEFORE_WRITE',
     'after': 'assert(run===generation); // PF5_SPACE_RECHECK_BEFORE_WRITE withdrawn',
     'marker': 'PF5_SPACE_STALE_ALLOCATION_ZERO_DISPATCH', 'assertion_source': "assert.equal(dispatched,0,'PF5_SPACE_STALE_ALLOCATION_ZERO_DISPATCH')",
     'operator': 'strictEqual', 'expected': {'kind': 'number', 'value': 0}, 'actual': {'kind': 'number', 'value': 1}},
    {'id': 'PF5_SPACE_WITHDRAW_FORM_FRAME', 'test': 'PF5_SPACE_FORM_PREFILL: the real finish selector keeps exact copied frame and leaves side and obstacles explicit',
     'path': FORM, 'before': 'const frame=value?.frame||s.spaceFace?.frame;', 'after': 'const frame=value?.frame;',
     'marker': 'PF5_SPACE_FORM_EXACT_CEILING_HEIGHT', 'assertion_source': "assert.equal(s.draft.origin[2],'2800','PF5_SPACE_FORM_EXACT_CEILING_HEIGHT')",
     'operator': 'strictEqual', 'expected': {'kind': 'string', 'value': '2800'}, 'actual': {'kind': 'string', 'value': ''}},
    {'id': 'PF5_SPACE_WITHDRAW_NAVIGATION_SESSION', 'test': 'PF5_SPACE_NAVIGATION_OWNS_EVERY_AWAIT: late render, focus or form reads cannot navigate a different session',
     'path': SPACE, 'before': 'now.context===pin.context&&now.session===pin.session&&now.phase===\'ready\'&&now.frame===pin.frame&&',
     'after': 'now.context===pin.context&&now.phase===\'ready\'&&now.frame===pin.frame&&',
     'marker': 'PF5_SPACE_STALE_NAVIGATION_REJECTED_form', 'assertion_source': "assert.equal(result,changeAt==='none','PF5_SPACE_STALE_NAVIGATION_REJECTED_'+changeAt)",
     'operator': 'strictEqual', 'expected': {'kind': 'boolean', 'value': False}, 'actual': {'kind': 'boolean', 'value': True}},
]


def location(raw, case, tree):
    source = raw.decode('utf-8')
    openings = ["test('" + case['test'] + "',", "withProduct('" + case['test'] + "',"]
    found = [(source.index(value), value) for value in openings if source.count(value) == 1]
    if len(found) != 1:
        raise RuntimeError('PF5_SPACE_WITHDRAWAL_TEST_IDENTITY')
    begin, opening = found[0]
    ends = [source.find(prefix, begin + len(opening)) for prefix in ('\ntest(', '\nwithProduct(')]
    end = min([offset for offset in ends if offset >= 0] or [len(source)])
    if source[begin:end].count(case['assertion_source']) != 1:
        raise RuntimeError('PF5_SPACE_WITHDRAWAL_EXACT_ASSERTION')
    offset = source.index(case['assertion_source'], begin, end) + len('assert.')
    return {'file': str(tree / TEST), 'line': source.count('\n', 0, offset) + 1,
            'column': offset - source.rfind('\n', 0, offset), 'marker': case['marker'], 'source': case['assertion_source']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    original = {name: (ROOT / name).read_bytes() for name in FILES}
    report = {'schema': 'pf5-space-face-withdrawals/1', 'scope': 'local Node; Chromium and official ME unverified',
              'inputs': {name: {'bytes': len(raw), 'sha256': judge.digest(raw)} for name, raw in original.items()},
              'childTimeoutSeconds': 60, 'mutations': [], 'ok': False}
    try:
        with tempfile.TemporaryDirectory(prefix='pf5-space-withdrawal-') as tmp:
            tree = Path(tmp)
            judge.copy_tree(tree, original)
            for case in CASES:
                target = tree / case['path']
                raw = original[case['path']]
                if raw.count(case['before'].encode()) != 1:
                    raise RuntimeError(case['id'] + ': exact source edit is not unique')
                mutant = raw.replace(case['before'].encode(), case['after'].encode())
                point = location(original[TEST], case, tree)
                command = [shutil.which('node') or 'node', '--test', '--test-reporter=./withdrawal-reporter.cjs',
                           '--test-name-pattern=^' + re.escape(case['test']) + '$', TEST]
                row = {**case, 'assertionLocation': point, 'originalSha256': judge.digest(raw), 'mutantSha256': judge.digest(mutant)}
                for label, value, expected in [('baseline', raw, 0), ('withdrawn', mutant, 1), ('restored', raw, 0)]:
                    target.write_bytes(value)
                    result = judge.run(command, tree, out, case['id'] + '-' + label)
                    judge.judge(result, case, point, expected)
                    row[label] = result
                row['restoredBytesMatch'] = target.read_bytes() == raw
                report['mutations'].append(row)
                print(case['id'], '0/1/0', 'exact=' + case['marker'], flush=True)
        report['invokingSourcesUnchanged'] = all((ROOT / name).read_bytes() == raw for name, raw in original.items())
        report['ok'] = len(report['mutations']) == len(CASES) and report['invokingSourcesUnchanged']
    except BaseException as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        (out / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return int(not report['ok'])


if __name__ == '__main__':
    sys.exit(main())
