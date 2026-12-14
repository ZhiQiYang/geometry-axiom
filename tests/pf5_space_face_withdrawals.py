"""Local D41a value-take 0/1/0 checks using the existing exact Node judge.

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
CASES = [
    {'id': 'D41A_WITHDRAW_ENTRY_DECLARATION_GATE',
     'test': 'D41A_SPACE_FACE_ENTRY_ORIGINAL_POSITION_ONLY_WHEN_DECLARED: the face list shows the per-face entry only for boundary faces once the capability is declared',
     'path': SPACE, 'before': "${state.spaceFinishCopyDeclared===true&&state.input?.mode==='plan'&&f.purpose==='boundary'?",
     'after': "${state.input?.mode==='plan'&&f.purpose==='boundary'?",
     'marker': 'D41A_NO_ENTRY_BEFORE_DECLARATION', 'assertion_source': "assert.doesNotMatch(hidden,/data-sm-finish-face|<button/,'D41A_NO_ENTRY_BEFORE_DECLARATION')",
     'operator': 'doesNotMatch', 'expected': {'kind': 'regexp', 'source': 'data-sm-finish-face|<button', 'flags': ''}},
    {'id': 'D41A_WITHDRAW_RETREAT_REQUIRED',
     'test': 'D41A_RETREAT_REQUIRED_NO_DEFAULT: an empty, negative or fractional d never yields a candidate; an explicit 0 does',
     'path': MODULE, 'before': "if(text==='')missing.push('請明填退縮距離 d（mm，可明填 0）；未填不會預設為 0。');",
     'after': "if(text==='')retreat=0;",
     'marker': 'D41A_EMPTY_RETREAT_NO_CANDIDATE', 'assertion_source': "assert.equal(await entry.preview(),false,'D41A_EMPTY_RETREAT_NO_CANDIDATE')",
     'operator': 'strictEqual', 'expected': {'kind': 'boolean', 'value': False}, 'actual': {'kind': 'boolean', 'value': True}},
    {'id': 'D41A_WITHDRAW_TARGET_FRAME_CHECK',
     'test': 'D41A_PREVIEW_CHECKED_AGAINST_SOURCE_AND_CHOICES: a candidate that differs from the read source or the formula is cancelled, never confirmable',
     'path': MODULE, 'before': "v.retreat!==value.retreat||!same(v.targetFrame,t)||!same(p.targetFrame,t)||!same(p.sourceFrame,source.frame)||\n       !c||!same(c.placement?.frame,t)||!same(c.finishSurface?.frame,t)||",
     'after': "v.retreat!==value.retreat||!same(p.sourceFrame,source.frame)||\n       !c||",
     'marker': 'D41A_CANDIDATE_MISMATCH_REFUSED_WRONG_DIRECTION', 'assertion_source': "assert.match(outcome,/不符|不完整/,'D41A_CANDIDATE_MISMATCH_REFUSED_'+label)",
     'operator': 'match', 'expected': {'kind': 'regexp', 'source': '不符|不完整', 'flags': ''}, 'actual': {'kind': 'string', 'value': 'accepted'}},
    {'id': 'I52A_WITHDRAW_INPUT_EXPIRES_CANDIDATE',
     'test': 'I52A_INPUT_CHANGE_EXPIRES_CANDIDATE: changing s, d or any other input cancels the candidate before the value changes',
     'path': MODULE, 'before': "        if(preview)await discard();\n        // Typing", 'after': "        // Typing",
     'marker': 'I52A_CHANGED_retreat_CANCELS', 'assertion_source': "assert.equal(e.of('cancel').length,1,'I52A_CHANGED_'+field+'_CANCELS')",
     'operator': 'strictEqual', 'expected': {'kind': 'number', 'value': 1}, 'actual': {'kind': 'number', 'value': 0}},
    {'id': 'I52A_WITHDRAW_NO_RESEND_AFTER_LOST_REPLY',
     'test': 'I52A_LOST_CONFIRM_REPLY_SETTLED_BY_SAME_OPERATION_ID: no resend, no rollback claim; the recovered receipt decides once',
     'path': MODULE, 'before': "if(phase!=='confirmable'||!preview||uncertain)fail(", 'after': "if(!preview)fail(",
     'marker': 'I52A_UNKNOWN_NO_RESEND', 'assertion_source': "assert.equal(again,'refused','I52A_UNKNOWN_NO_RESEND')",
     'operator': 'strictEqual', 'expected': {'kind': 'string', 'value': 'refused'}, 'actual': {'kind': 'string', 'value': 'resent'}},
    {'id': 'D41A_WITHDRAW_562_2_NO_MODEL_FRAME',
     'test': 'D41A_562_2_NO_MODEL_FRAME_PREFILL_PATH: no product carries a model frame into a finish draft',
     'path': FORM, 'before': 'const frame=value?.frame;', 'after': 'const frame=value?.frame||s.spaceFace?.frame;',
     'marker': '562_2_NO_SPACE_FACE_CARRIER', 'assertion_source': "assert.deepEqual(files.filter(name=>/\\bspaceFace\\b/.test(fs.readFileSync(path.join(web,name),'utf8'))),[],'562_2_NO_SPACE_FACE_CARRIER')",
     'operator': 'deepStrictEqual', 'expected': {'kind': '[object Array]', 'value': ''}, 'actual': {'kind': '[object Array]', 'value': 'panel-fill-workspace.js'}},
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
    report = {'schema': 'pf5-space-face-withdrawals/2', 'scope': 'local Node; Chromium and official ME unverified',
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
