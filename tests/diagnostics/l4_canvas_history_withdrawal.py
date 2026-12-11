#!/usr/bin/env python3
"""L4 canvas fixture withdrawals; original assertions/timeouts are unchanged.

Writes original stdout/stderr and an exact 0/1/0 report. Each mutated run must
fail the named test(s), with AssertionError; setup/import/timeout is rejected.
Only the owned fixture/diagnostic files are changed, then restored byte-for-byte.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SUITE = 'tests/test_l4_canvas_history.js'
DERIVED = 'tests/test_derived_host_presentation.js'
FRAMING = 'tests/test_framing_template_browser_scope.js'
ADVERSARY = 'tests/diagnostics/derived_host_registry_adversary.py'
FIRST = 'L4_CANVAS_UNRELATED_REGISTERED_ADDITIONS_KEEP_ORIGINAL_R205D_ORACLE'
SECOND = 'L4_R03_HISTORICAL_IDS_AND_COUNTS_EXACT_WITH_UNRELATED_ADDITIONS'
THIRD = 'L4_R205D_HISTORICAL_COUNT_DRIFT_STILL_REJECTED'
CURRENT_EXPECTED = """  const before=JSON.stringify(current),expected=structuredClone(current.baseline.golden);
  // Fixed historical scope: the archived legacy set plus the two sections
  // retained by the pre-touch oracle. These are its existing exact contracts,
  // not an exclusion list that grows whenever another PR registers a section.
  // Actual values still come from the complete current registry through the
  // ORIGINAL call sites below; never substitute the archive for actual input.
  for(const [id,count] of [['P2052',28],['P1162',504]]){
    assert.ok(!Object.hasOwn(expected.sections,id),'R205D_HISTORY_RETAINED_IDENTITY');
    expected.sections[id]=count;expected.total+=count;
  }
"""
# Both mutants read counts through projectHistoricalCounts, exactly as the
# original call sites project their output since the R550 P420 amendment
# (08ceeeb9f). Reading raw current.golden instead (P420 187 vs historical 124)
# made every mutant throw R205D for that unrelated reason, so THIRD passed
# under them and no longer proved it guards frozen counts on its own.
OLD_EXPECTED = """  const before=JSON.stringify(current),expected=registry.projectHistoricalCounts(current,current.golden);
  // Recreate the pre-L4 subtraction bug using the checkout's declared IDs.
  // Newly injected in-memory IDs remain unaccounted, without a per-PR list.
  const declaredIds=fs.readdirSync(path.join(root,registry.DIRECTORY)).map(file=>path.basename(file,'.json'));
  for(const id of [...declaredIds,'P9998']){
    if(!current.baseline.ids.includes(id)&&!['P2052','P1162'].includes(id)&&Object.hasOwn(expected.sections,id)){
      expected.total-=expected.sections[id];delete expected.sections[id];
    }
  }
"""
CURRENT_R03 = """function synthetic(){const current=require('../geometry-web/canvas_registry.js').legacyView(),old=extension.projectGolden(current.golden);return {old,golden:{...structuredClone(old),total:old.total+extension.COUNT,sections:{...old.sections,P205:extension.COUNT}},plan:current.plan};}
"""
OLD_R03 = """function synthetic(){const r03a=require('./diagnostics/r03a_framing_canvas_extension.cjs'),current=withoutLaterNarrowGolden(r03a.projectGolden(shards.loadGolden())),old=Object.hasOwn(current.sections,'P205')?extension.projectGolden(current):current;return {old,golden:{...structuredClone(old),total:old.total+extension.COUNT,sections:{...old.sections,P205:extension.COUNT}},plan:withoutLaterNarrow(r03a.projectPlan(shards.loadPlan()))};}
function withoutLaterNarrowGolden(golden){const result=structuredClone(golden);if(Object.hasOwn(result.sections,'P20551')){result.total-=result.sections.P20551;delete result.sections.P20551;}return result;}
function withoutLaterNarrow(plan){const result=structuredClone(plan);for(const shard of result.shards)shard.sections=shard.sections.filter(id=>id!=='P20551');return result;}
"""
FROZEN_ANCHOR = "  const before=JSON.stringify(current),expected=structuredClone(current.baseline.golden);\n"
COPY_ACTUAL = FROZEN_ANCHOR + """  const actualCounts=registry.projectHistoricalCounts(current,current.golden);
  for(const id of Object.keys(expected.sections)){
    expected.total+=actualCounts.sections[id]-expected.sections[id];
    expected.sections[id]=actualCounts.sections[id];
  }
"""
MUTATIONS = [
    ('L4_CANVAS_POSITIVE_SCOPE', DERIVED, CURRENT_EXPECTED, OLD_EXPECTED,
     [FIRST, THIRD], 'R205D_HISTORY_EXACT_LEGACY_COUNTS'),
    ('L4_CANVAS_FROZEN_COUNTS', DERIVED, FROZEN_ANCHOR, COPY_ACTUAL,
     [THIRD], 'L4_R205D_FROZEN_COUNT_REJECTED'),
    ('L4_CANVAS_REGISTERED_LEGACY_ROUTE', FRAMING, CURRENT_R03, OLD_R03,
     [SECOND], 'L4_R03_HISTORICAL_IDS_AND_COUNTS_EXACT'),
    ('L4_R205D_ADVERSARY_CAUSE_FRAME', ADVERSARY,
     'and cause_codes[-3:] == expected_codes', 'and True',
     ['L4_R205D_ADVERSARY_REQUIRES_ORIGINAL_CAUSE_AND_FRAME'],
     'L4_R205D_CAUSE_FRAME_REQUIRED'),
]

def run(out, phase):
    argv = ['node', '--test', '--test-reporter=tap', SUITE]
    child = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=300)
    (out / (phase + '.stdout')).write_bytes(child.stdout)
    (out / (phase + '.stderr')).write_bytes(child.stderr)
    text = child.stdout.decode('utf-8', errors='replace')
    failed = re.findall(r'^not ok \d+ - (.+)$', text, re.MULTILINE)
    return {'command': argv, 'cwd': str(ROOT), 'exit': child.returncode,
            'failedTests': failed, 'stdout': phase + '.stdout',
            'stderr': phase + '.stderr',
            'stdoutSha256': hashlib.sha256(child.stdout).hexdigest()}, text

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'geometry-l4-canvas-withdrawals/1', 'browserExecuted': False,
              'formalAcceptance': False, 'mutations': []}
    try:
        for identity, relative, anchor, replacement, failures, marker in MUTATIONS:
            target = ROOT / relative
            original = target.read_bytes()
            source = original.decode('utf-8')
            assert source.count(anchor) == 1, identity + ': exact anchor required'
            mutant = source.replace(anchor, replacement)
            patch = ''.join(difflib.unified_diff(source.splitlines(keepends=True),
                            mutant.splitlines(keepends=True), fromfile='a/'+relative,
                            tofile='b/'+relative))
            (out / (identity + '.patch')).write_text(patch, encoding='utf-8', newline='\n')
            row = {'id': identity, 'target': relative, 'requiredFailureTests': failures,
                   'requiredMarker': marker, 'runs': []}
            try:
                before, _ = run(out, identity + '-before')
                row['runs'].append(before)
                assert before['exit'] == 0 and not before['failedTests'], identity + ': baseline is not green'
                target.write_bytes(mutant.encode('utf-8'))
                bad, raw = run(out, identity + '-withdrawn')
                row['runs'].append(bad)
                assert bad['exit'] == 1, identity + ': withdrawal must exit 1'
                assert sorted(bad['failedTests']) == sorted(failures), identity + ': wrong failure tests'
                assert marker in raw and 'AssertionError' in raw, identity + ': named assertion required'
                assert not re.search(r'ERR_MODULE_NOT_FOUND|MODULE_NOT_FOUND|SyntaxError|ENOENT', raw), identity + ': setup failure'
            finally:
                target.write_bytes(original)
            restored, _ = run(out, identity + '-restored')
            row['runs'].append(restored)
            assert restored['exit'] == 0 and not restored['failedTests'], identity + ': restore is not green'
            assert target.read_bytes() == original, identity + ': bytes not restored'
            row['exits'] = [item['exit'] for item in row['runs']]
            report['mutations'].append(row)
        report['passed'] = True
    except Exception as error:
        report['passed'] = False
        report['error'] = str(error)
        raise
    finally:
        (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0

if __name__ == '__main__':
    sys.exit(main())
