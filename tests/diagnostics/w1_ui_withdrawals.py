"""W1/A2 front-end withdrawals: baseline green -> named red -> restored green.

Each withdrawal edits geometry-web/app.js in place, runs the owning check and
requires the named assertion in the raw output, then restores the original
bytes (also on error) and re-runs. Raw stdout/stderr and report.json go to --out.
Author-side diagnostic, not formal Mutation evidence.

  python3 tests/diagnostics/w1_ui_withdrawals.py --out DIR [--browser]
env for native/browser kinds: GEOMETRY_TEST_BRIDGE / GEOMETRY_BRIDGE (fresh bridge).
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / 'geometry-web' / 'app.js'
NODE = ['node', '--test', '--test-reporter=spec', 'tests/test_w1_skeleton_presentation.js']
NATIVE = [sys.executable, 'tests/_unittest_runner.py', 'tests/test_w1_derived_host_projection.py']
GUARD = '''  if (skeletonPickFor(oc.sel.kind, oc.sel.id)) {
    e.preventDefault(); toast("確認後骨架為唯讀；不刪除角材或宿主"); return true;
  }
'''
WITHDRAWALS = [
    ('W1_UI_USES_SAME_BOUNDARY_PLACEMENT', 'node', 'W1_UI_SOURCE_RECT_FORMAL_CHAIN_ONLY',
     '    const local = ([u, v]) => [u, host.sourceVSign * v];',
     '    const source = surfs.find(s => !s.derived && s.boundary === host.sourceBoundaryId);\n'
     '    const local = source ? ([u, v]) => { const d = [0, 1, 2].map(i => host.origin[i] + u * host.u[i] + v * host.v[i] - source.origin[i]);\n'
     '      return [d[0] * source.u[0] + d[1] * source.u[1] + d[2] * source.u[2], d[0] * source.v[0] + d[1] * source.v[1] + d[2] * source.v[2]]; }\n'
     '      : ([u, v]) => [u, host.sourceVSign * v];'),
    ('W1_UI_IGNORES_SIDE', 'node', 'W1_UI_SOURCE_R41_SIDE',
     '    const local = ([u, v]) => [u, host.sourceVSign * v];', '    const local = ([u, v]) => [u, v];'),
    ('W1_UI_WRONG_HOST_IN_CHAIN', 'node', 'W1_UI_INSPECTOR_SOURCE_CHAIN',
     'out.timbers.set(t.id, { id: t.id, role: t.role, host: host.id,', 'out.timbers.set(t.id, { id: t.id, role: t.role, host: host.sourceBoundaryId,'),
    ('W1_UI_BATCH_ROW_RESTORED', 'node', 'W1_UI_NO_BATCH_ROW',
     '    `<p class="ib-note">確認後骨架唯讀；', '    `<div class="kv"><span>生成批次／配方版本</span><b data-skeleton-batch="unconfirmed">未確認</b></div>` +\n    `<p class="ib-note">確認後骨架唯讀；'),
    ('W1_UI_DELETE_GUARD_REMOVED', 'node', 'W1_UI_DELETE_READONLY_GUARD', GUARD, ''),
    ('W1_UI_CLICK_DOES_NOT_PICK', 'node', 'W1_UI_CLICK_RECORDS_PICK', '  oc.skeletonPick = pick;\n  drawObjects(); renderInspector(); revealConfirmedSkeleton();',
     '  drawObjects(); renderInspector(); revealConfirmedSkeleton();'),
    ('W1_UI_LIST_FORGETS_OPEN', 'node', 'W1_UI_LIST_KEEPS_OPEN',
     ' && oc.skeleton?.cards.get(sel.kind + ":" + sel.id)?.length ? " open" : "";',
     ' && false ? " open" : "";'),
    # D16 decision A: putting the list back as its own resident block, or composing it
    # outside 「詳細資料」, must turn red on the named assertions.
    ('W1_UI_LIST_BACK_AS_RESIDENT_BLOCK', 'node', 'W1_UI_NO_RESIDENT_SKELETON_BLOCK',
     '尺寸取自原生角材資料。</p></div>` : "";\n}\n',
     '尺寸取自原生角材資料。</p></div>` : `<div class="inspector-block" data-skeleton-list-resident>確認後骨架 · ${rows.length} 支</div>`;\n}\n'),
    ('W1_UI_LIST_OUTSIDE_TECHNICAL_DETAILS', 'node', 'W1_UI_LIST_INSIDE_MAIN_TECHNICAL_DETAILS',
     '    (readonly ? "" : skeletonTechnicalHTML(sel)) +\n', ''),
    ('W1_UI_SKIPS_SOURCE_CARD', 'native', 'W1_UI_NATIVE_SOURCE_CARD_MEMBERS',
     '    if (host.sourceVSign !== 1 && host.sourceVSign !== -1) continue;', '    continue;'),
    ('W1_UI_NATIVE_IGNORES_SIDE', 'native', 'W1_UI_NATIVE_SOURCE_R41_SIDE',
     '    const local = ([u, v]) => [u, host.sourceVSign * v];', '    const local = ([u, v]) => [u, v];'),
    ('W1_UI_NO_CARD_DRAW', 'browser', 'CARD_DRAWS_ALL', '  if (oc.skeleton) drawConfirmedSkeleton(f, th, k);\n', ''),
    ('W1_UI_NO_REVEAL', 'browser', 'BOUNDARY_CLICK_LENGTH', 'drawObjects(); renderInspector(); revealConfirmedSkeleton();\n}\nfunction revealConfirmedSkeleton',
     'drawObjects(); renderInspector();\n}\nfunction revealConfirmedSkeleton'),
]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(kind, label, out):
    if kind == 'node':
        cmd = NODE
    elif kind == 'native':
        cmd = NATIVE + ['--json-out', str(out / (label + '.json')), '--log', str(out / (label + '.log'))]
    else:
        cmd = ['node', 'tests/diagnostics/w1_skeleton_browser.cjs', '--width', '1400', '--height', '1000', '--cases', 'V1', '--out', str(out / label)]
    proc = subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, LANG='C.UTF-8'), capture_output=True, text=True, timeout=900)
    text = proc.stdout + proc.stderr
    if kind == 'native' and (out / (label + '.log')).exists():
        text += (out / (label + '.log')).read_text()
    (out / (label + '.out')).write_text(text)
    return proc.returncode, text, cmd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--browser', action='store_true', help='also run the real-Chromium withdrawals')
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    original = APP.read_bytes()
    kinds = ['node', 'native'] + (['browser'] if args.browser else [])
    baseline = {kind: run(kind, 'baseline-' + kind, out)[0] for kind in kinds}
    rows, ok = [], all(code == 0 for code in baseline.values())
    for name, kind, target, old, new in WITHDRAWALS:
        if kind not in kinds:
            continue
        text = original.decode('utf-8')
        if text.count(old) != 1:
            rows.append({'name': name, 'error': 'anchor not unique'}); ok = False; continue
        try:
            APP.write_bytes(text.replace(old, new).encode('utf-8'))
            code, output, cmd = run(kind, name, out)
        finally:
            APP.write_bytes(original)
        restored, _, _ = run(kind, name + '-restored', out)
        row = {'name': name, 'kind': kind, 'target': target, 'cmd': cmd, 'exits': [baseline[kind], code, restored],
               'targetNamed': target in output, 'restoredBytesExact': sha(APP.read_bytes()) == sha(original)}
        row['ok'] = row['exits'] == [0, 1, 0] and row['targetNamed'] and row['restoredBytesExact']
        ok &= row['ok']
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    report = {'ok': bool(ok), 'formalEvidence': False, 'appSha256': sha(original), 'baseline': baseline, 'withdrawals': rows}
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print('W1_UI_WITHDRAWALS ' + json.dumps({'ok': report['ok'], 'count': len(rows)}))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
