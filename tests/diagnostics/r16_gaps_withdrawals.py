#!/usr/bin/env python3
"""Named withdrawals for tests/test_r16_gaps_slice.js (R16 gap slice).

Each withdrawal copies the real product files and the test into a fresh temp
root, restores exactly one pre-slice behaviour, and runs the same Node test.
Required per withdrawal: baseline pass, withdrawal fails with the named
AssertionError label, restored pass (0/1/0). Syntax/import errors or timeouts
do not count as killed.

usage: python3 -B tests/diagnostics/r16_gaps_withdrawals.py --out DIR_OUTSIDE_CHECKOUT
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = ['geometry-web/app.js', 'geometry-web/app.css', 'geometry-web/index.html',
         'geometry-web/space-workspace.css', 'tests/test_r16_gaps_slice.js']
WITHDRAWALS = [
    ('R16G_W_X5_GLYPH', 'geometry-web/app.js',
     '    del.setAttribute("aria-label",del.title);\n    del.innerHTML = icon("trash");\n',
     '    del.setAttribute("aria-label",del.title);\n    del.textContent = "✕";\n', 'R16G_X5_NO_GLYPH_DELETE'),
    ('R16G_W_X5_DIALOG', 'geometry-web/index.html',
     '<button id="memberClose" class="dialog-close text-button" type="button" aria-label="關閉" title="關閉"><span data-icon="close"></span></button>',
     '<button id="memberClose" class="dialog-close text-button" type="button">✕</button>', 'R16G_X5_DIALOG_CLOSE'),
    ('R16G_W_X7_FILL', 'geometry-web/app.css',
     '.space-plan-col { fill: var(--column-soft); stroke: var(--column);',
     '.space-plan-col { fill: rgba(196,120,26,.45); stroke: #a35d08;', 'R16G_X7_FILL'),
    ('R16G_W_B8_GREY', 'geometry-web/app.css',
     '.face-editor-svg .fe-origin-mark { pointer-events: none; stroke: var(--muted); }',
     '.face-editor-svg .fe-origin-mark { pointer-events: none; }', 'R16G_B8_STROKE_RULE'),
    ('R16G_W_C4_NAME', 'geometry-web/app.css',
     '.slot-row .slot-name { font-weight: 650; color: var(--ink); }\n', '', 'R16G_C4_NAME_WEIGHT'),
    ('R16G_W_C4_AXIS', 'geometry-web/app.css',
     '.slot-row .slot-axis { font-weight: 400; color: var(--muted); }\n', '', 'R16G_C4_AXIS_WEIGHT'),
    ('R16G_W_C5_RIGHT', 'geometry-web/app.js',
     '    `</div>`;\n  /* R16 C5:',
     '    `</div>` +\n    `<div class="inspector-block"><div class="ib-title">操作</div><div class="btn-col">` +\n'
     '    `<button class="btn" id="spEditMembers">編輯成員</button>` +\n    `</div></div>`;\n'
     '  $("spEditMembers").addEventListener("click", () => openMemberDialog(sp.id));\n  /* R16 C5:',
     'R16G_C5_NO_RIGHT_DUPLICATE'),
    ('R16G_W_C6_OPEN', 'geometry-web/index.html',
     '<details class="space-free-rc">', '<details class="space-free-rc" open>', 'R16G_C6_DEFAULT_CLOSED'),
    ('R16G_W_C6_LABEL', 'geometry-web/index.html',
     '可收進的游離構件（全專案）', '游離構件', 'R16G_C6_GLOBAL_LABEL'),
    ('R16G_W_C6_FILTER', 'geometry-web/app.js',
     'for (const { k, o } of outSide.filter(x => !x.o.space))',
     'for (const { k, o } of outSide.filter(x => !x.o.space && Math.abs(x.o.box[0]) < 20000))',
     'R16G_C6_GLOBAL_COLLECTION'),
    ('R16G_W_C7_ID', 'geometry-web/app.js',
     '`<div class="inspector-block"><div class="ib-title">空間 ${sp.id}</div>` +\n',
     '`<div class="inspector-block"><div class="ib-title">空間 ${sp.id}</div>` +\n    `<div class="kv"><span>id</span><b>${sp.id}</b></div>` +\n',
     'R16G_C7_NO_ID_ROW'),
    ('R16G_W_C7_TAG', 'geometry-web/app.js',
     '`<div class="inspector-block"><div class="ib-title">空間 ${sp.id}</div>` +\n',
     '`<div class="inspector-block"><div class="ib-title">空間 ${sp.id}` +\n    `<span class="tag">${sp.closed ? "封閉" : "開放"}</span></div>` +\n',
     'R16G_C7_NO_STATE_BADGE'),
    ('R16G_W_F5_FOCUS', 'geometry-web/space-workspace.css',
     '.sm-workspace summary:focus-visible{outline:2px solid rgba(78,103,232,.55);outline-offset:2px}',
     '.sm-workspace button:focus-visible,.sm-workspace input:focus-visible,.sm-workspace select:focus-visible,.sm-workspace summary:focus-visible{outline:3px solid #8b9dec;outline-offset:3px}',
     'R16G_F5_FOCUS_RING'),
    ('R16G_W_F5_ACCENT', 'geometry-web/space-workspace.css',
     '.sm-edge input,.sm-check input{accent-color:var(--accent);',
     '.sm-edge input,.sm-check input{accent-color:var(--sm-teal);', 'R16G_F5_CHECKBOX_ACCENT'),
    ('R16G_W_F6_SUMMARY', 'geometry-web/space-workspace.css',
     '.sm-commit-summary{font-size:12px!important;', '.sm-commit-summary{font-size:11px!important;',
     'R16G_F6_COMMIT_SUMMARY'),
    ('R16G_W_F6_REVIEW', 'geometry-web/space-workspace.css',
     '.sm-timber-review{font-size:12px;', '.sm-timber-review{font-size:11px;', 'R16G_F6_TIMBER_REVIEW'),
]


def run(root):
    env = dict(os.environ, GEOMETRY_R16G_ROOT=str(root))
    try:
        p = subprocess.run(['node', '--test', '--test-reporter=spec', str(root / 'tests/test_r16_gaps_slice.js')],
                           cwd=root, env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 'timeout', ''
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--only')
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    if out == ROOT or ROOT in out.parents:
        sys.exit('--out must be outside the checkout')
    out.mkdir(parents=True, exist_ok=True)
    results, ok = [], True
    for name, rel, before, after, label in WITHDRAWALS:
        if a.only and name != a.only:
            continue
        with tempfile.TemporaryDirectory(prefix='r16g-') as tmp:
            tmp = pathlib.Path(tmp)
            for f in FILES:
                (tmp / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / f, tmp / f)
            target = tmp / rel
            text = target.read_text(encoding='utf-8')
            if text.count(before) != 1:
                sys.exit(f'{name}: withdrawal target must occur exactly once in {rel}')
            rc0, log0 = run(tmp)
            target.write_text(text.replace(before, after), encoding='utf-8')
            rc1, log1 = run(tmp)
            target.write_text(text, encoding='utf-8')
            rc2, log2 = run(tmp)
        killed = rc1 not in (0, 'timeout') and 'AssertionError' in log1 and label in log1 \
            and 'SyntaxError' not in log1 and 'ReferenceError' not in log1
        verdict = [0 if rc0 == 0 else 1, 1 if killed else 0, 0 if rc2 == 0 else 1]
        ok &= verdict == [0, 1, 0]
        results.append({'withdrawal': name, 'file': rel, 'label': label, 'verdict': verdict})
        (out / f'{name}.log').write_text(f'--- baseline rc={rc0}\n{log0}\n--- withdrawal rc={rc1}\n{log1}\n--- restored rc={rc2}\n{log2}', encoding='utf-8')
        print(name, verdict, flush=True)
    (out / 'summary.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    sys.exit(0 if ok and results else 1)


if __name__ == '__main__':
    main()
