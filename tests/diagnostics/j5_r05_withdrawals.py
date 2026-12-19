#!/usr/bin/env python3
"""J5 S1 physical withdrawals; raw local evidence, not formal mutation receipts."""
from pathlib import Path
import argparse
import difflib
import hashlib
import json
import re
import subprocess
import time

# PARTIAL_READ_AS_ABSENT withdraws BOTH complete-read guards. Either guard alone
# protects the original assertion; the old single-site withdrawal survives.
MUTATIONS = [{'name': 'PARTIAL_READ_AS_ABSENT', 'marker': 'R05_F4B_PARTIAL_NOT_ABSENT', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'if(saved&&found&&typed(baseline,want)&&current.data.live===true&&current.data.complete===true){', 'after': 'if(saved&&found&&typed(baseline,want)&&current.data.live===true){'}, {'file': 'geometry-web/identity-ledger.js', 'before': '(graph.data.complete !== true || graph.data.live !== true);', 'after': '(graph.data.live !== true);'}]}, {'name': 'DROP_SOURCE_CHECKS', 'marker': 'R05_F4B_SOURCE_CHECKS_PRESENT', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'sourceChecks:modelSourceChecks(record,baseline,result.graph,rows)', 'after': 'sourceChecksOmitted:modelSourceChecks(record,baseline,result.graph,rows)'}]}, {'name': 'INVENT_PROJECT_SCOPE', 'marker': 'R05_F4B_SCOPE_NOT_INVENTED', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "scopeProof:'unverified'", 'after': "scopeProof:'proved'"}]}, {'name': 'CLAIM_PHYSICAL_SAMENESS', 'marker': 'R05_F4B_NO_PHYSICAL_IDENTITY', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "physicalSameness:'unverified'", 'after': "physicalSameness:'proved'"}]}, {'name': 'COLLAPSE_EQUAL_ROWS', 'marker': 'R05_F4B_NO_DIMENSION_DEDUP', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'const result=rows.map(row=>{', 'after': 'const result=rows.slice(0,1).map(row=>{'}]}, {'name': 'IGNORE_LEDGER_ACTIVATION', 'marker': 'R05_F4B_ACTIVE_LEDGER_REQUIRED', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "else if(current.data.identityLedger?.active!==true)status='inactive';", 'after': "else if(current.data.identityLedger?.active!==true)status='same-mark';"}]}, {'name': 'IGNORE_PLACEMENT_ROOT', 'marker': 'R05_F4B_LOCAL_TWO_ROOTS', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'localIncarnationComparison:[local(timberRoot),local(placementRoot)]', 'after': 'localIncarnationComparison:[local(timberRoot),local(timberRoot)]'}]}, {'name': 'RECREATE_AS_CONTINUOUS', 'marker': 'R05_F4B_RECREATE_NOT_CONTINUOUS', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "else status=found.status==='continuous'?(typed(current,want)?'same-mark':'unknown'):found.status;", 'after': "else status=found.status==='continuous'||(want.kind==='timber'&&found.status==='replaced')?'same-mark':found.status;"}]}, {'name': 'DEFINITION_USES_VALUE', 'marker': 'R05_F4B_DEFINITION_NOT_VALUE', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "definition:axis('definitionFingerprint')", 'after': "definition:axis('valueFingerprint')"}]}, {'name': 'VALUE_USES_DEFINITION', 'marker': 'R05_F4B_VALUE_INDEPENDENT', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "effectiveValues:axis('valueFingerprint')", 'after': "effectiveValues:axis('definitionFingerprint')"}]}, {'name': 'IGNORE_SOURCE_CLOSURE', 'marker': 'R05_F4B_CLOSURE_CHANGE', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': ':freshness(baseline,current,roots)};', 'after': ":{contentStatus:'consistent'}};"}]}, {'name': 'IGNORE_EXACT_SUPPORT', 'marker': 'R05_F4B_SUPPORT_NOT_ROOT_HASH', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "equal(a,b)?'consistent':'changed'", 'after': "'consistent'"}]}, {'name': 'IGNORE_NATIVE_COMPLETENESS', 'marker': 'R05_F4B_COMPLETE_NATIVE_REQUIRED', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'const complete=baseline.data.complete===true&&current.data.complete===true&&current.data.live===true;', 'after': 'const complete=true;'}]}, {'name': 'UNKNOWN_SUPPORT_AS_EXACT', 'marker': 'R05_F4B_UNKNOWN_SUPPORT_NOT_EQUAL', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "!complete||!exact(a)||!exact(b)?'unchecked'", 'after': "!complete?'unchecked'"}]}, {'name': 'MISSING_ROOT_AS_EQUAL', 'marker': 'R05_F4B_MISSING_ROOT', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': "if(!haveRoots)return 'missing';", 'after': "if(!haveRoots)return 'consistent';"}]}, {'name': 'TYPED_ROOT_AS_MAP_KEY', 'marker': 'R05_F4B_TYPED_PLACEMENT_ROOT_REQUIRED', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'const haveRoots=[timberRoot,placementRoot].every(root=>typed(baseline,root)&&typed(current,root));', 'after': 'const haveRoots=roots.every(k=>baseline.nodes.has(k)&&current.nodes.has(k));'}]}, {'name': 'BASELINE_LOCAL_TYPED_ROOT', 'marker': 'J5_R05_LOCAL_TYPED_ROOT:baseline:wrong-id', 'targets': [{'file': 'geometry-web/source-inspector.js', 'before': 'if(saved&&found&&typed(baseline,want)&&current.data.live===true&&current.data.complete===true){', 'after': 'if(saved&&found&&current.data.live===true&&current.data.complete===true){'}]}, {'name': 'NATIVE_LEDGER_TYPED_ROOT', 'marker': 'J5_R05_LEDGER_TYPED_GRAPH:wrong-id', 'targets': [{'file': 'geometry-web/identity-ledger.js', 'before': 'root.uncovered || malformedNativeRoot || incompleteNativeRead)', 'after': 'root.uncovered || incompleteNativeRead)'}]}, {'name': 'NATIVE_LEDGER_COMPLETE_READ', 'marker': 'J5_R05_LEDGER_NATIVE_READ:complete:present', 'targets': [{'file': 'geometry-web/identity-ledger.js', 'before': 'root.uncovered || malformedNativeRoot || incompleteNativeRead)', 'after': 'root.uncovered || malformedNativeRoot)'}]}, {'name': 'ORIGINAL_FIXTURE_BYTE_PIN', 'marker': 'J5_R05_FIXTURE_SHA256', 'targets': [{'file': 'tests/fixtures/r05_source_checks.json', 'before': '"schema":"l467-native-source-evidence/1"', 'after': '"schema":"l467-native-source-evidence/2"'}]}]

MUTATIONS.extend([
    {'name': 'DROP_NATIVE_READ_FAULT', 'marker': 'R05_S1_INVALID_READ_PREVIEW:wrong-kind',
     'targets': [{'file': 'geometry-web/identity-ledger.js',
                  'before': "{readFault: incompleteNativeRead ? 'incomplete-read' : 'malformed-root'}",
                  'after': '{}'}]},
    {'name': 'INVALID_READ_PREVIEW_GATE', 'marker': 'R05_S1_INVALID_READ_PREVIEW:wrong-kind',
     'targets': [{'file': 'geometry-web/identity-ledger.js',
                  'before': '      root?.readFault ||\n', 'after': ''}]},
    {'name': 'INVALID_READ_CONFIRM_GATE', 'marker': 'R05_S1_INVALID_READ_CONFIRM:wrong-kind',
     'targets': [{'file': 'geometry-web/identity-ledger.js',
                  'before': '      if (reviewed[i]?.readFault || live[i]?.readFault) return {ok: false, code: "STALE"};\n',
                  'after': ''}]},
    {'name': 'INVALID_READ_MESSAGE', 'marker': 'R05_S1_READ_FAULT_MESSAGE_REQUESTS_REREAD',
     'targets': [{'file': 'geometry-web/model-update-app.js',
                  'before': "current.judged.some(root => root.readFault) ? '來源讀取不完整或不一致，請重新開啟並檢查來源後再預覽。' : '有來源已不存在、已重建或衝突。請明確移除或改指後再預覽。'",
                  'after': "'有來源已不存在、已重建或衝突。請明確移除或改指後再預覽。'"}]},
])

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

def failure_details(text):
    """Parse every spec failure block; unknown shapes fail closed below."""
    parts = re.split(r'(?m)^test at (.+)$', text)
    details = []
    for offset in range(1, len(parts), 2):
        block = parts[offset+1]
        header = re.search(r'(?m)^  ([^\s:\[]+)(?: \[([^\]]+)\])?:', block)
        codes = re.findall(r"(?m)^    code: ['\"]([^'\"]+)['\"],?\r?$", block)
        details.append({'location':parts[offset].strip(),
                        'name':header[1] if header else None,
                        'header_code':header[2] if header else None,
                        'reported_codes':codes})
    return details

def only_assertion_failures(receipt):
    details = receipt['failure_details']
    return (isinstance(receipt['fail'], int) and receipt['fail']>0
            and len(details)==receipt['fail']
            and all(row['name']=='AssertionError' and row['header_code']=='ERR_ASSERTION'
                    and row['reported_codes']==['ERR_ASSERTION'] for row in details))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    command = ['node', '--test', '--test-reporter=spec', 'tests/test_j5_r05_source_diagnostics.cjs']
    originals = {t['file']:(root/t['file']).read_bytes() for m in MUTATIONS for t in m['targets']}
    results = []

    def run(folder, phase):
        start = time.monotonic()
        p = subprocess.run(command, cwd=root, capture_output=True, timeout=300)
        text = (p.stdout+p.stderr).decode('utf-8', errors='replace')
        counts = {}
        for field in ['tests','pass','fail','skipped','cancelled']:
            match = re.search(r'(?m)^.*?'+field+r' (\d+)\s*$', text)
            counts[field] = int(match[1]) if match else None
        for name, raw in [('stdout',p.stdout),('stderr',p.stderr)]:
            (folder/(phase+'.'+name)).write_bytes(raw)
        receipt = {'argv':command, 'cwd':str(root), 'exit':p.returncode,
                   'elapsed_seconds':time.monotonic()-start, **counts,
                   'stdout_sha256':sha(p.stdout), 'stderr_sha256':sha(p.stderr),
                   'failure_details':failure_details(text)}
        save(folder/(phase+'.json'),receipt)
        return receipt,text

    try:
        for mutation in MUTATIONS:
            name, marker = mutation['name'], mutation['marker']
            changes, target_rows, patches = {}, [], []
            for target in mutation['targets']:
                rel, before, after = target['file'],target['before'],target['after']
                original = originals[rel]
                source = original.decode('utf-8')
                assert source.count(before)==1, (name,rel,'non-unique withdrawal',source.count(before))
                changed = source.replace(before,after).encode('utf-8')
                changes[rel] = changed
                patches.extend(difflib.unified_diff(source.splitlines(True), changed.decode('utf-8').splitlines(True),
                    fromfile='a/'+rel,tofile='b/'+rel))
                target_rows.append({**target,'source_sha256':sha(original),'withdrawn_sha256':sha(changed)})
            folder = out/name
            folder.mkdir()
            baseline,_ = run(folder,'baseline')
            assert baseline['exit']==0 and baseline['tests']==16 and baseline['pass']==16
            assert baseline['skipped']==0 and baseline['cancelled']==0
            (folder/'withdrawal.patch').write_text(''.join(patches),encoding='utf-8',newline='\n')
            for rel,changed in changes.items():
                (root/rel).write_bytes(changed)
            try:
                withdrawn,text = run(folder,'withdrawn')
            finally:
                for rel in changes:
                    (root/rel).write_bytes(originals[rel])
            restored,_ = run(folder,'restored')
            ok = (withdrawn['exit']==1 and withdrawn['tests']==16 and withdrawn['fail']>0
                  and withdrawn['skipped']==0 and withdrawn['cancelled']==0
                  and only_assertion_failures(withdrawn)
                  and re.search(r'AssertionError(?: \[[^\]]+\])?: [^\n]*'+re.escape(marker), text)
                  and restored['exit']==0 and restored['tests']==16 and restored['pass']==16
                  and restored['skipped']==0 and restored['cancelled']==0
                  and all((root/path).read_bytes()==originals[path] for path in changes))
            for item in target_rows:
                item['restored_sha256']=sha((root/item['file']).read_bytes())
            row = {'name':name,'marker':marker,'targets':target_rows,
                   'codes':[baseline['exit'],withdrawn['exit'],restored['exit']],
                   'failure_details':withdrawn['failure_details'],
                   'all_failures_ERR_ASSERTION':only_assertion_failures(withdrawn), 'passed':bool(ok)}
            results.append(row)
            save(out/'summary.json',results)
            print(json.dumps(row,ensure_ascii=False),flush=True)
            assert ok, row
    finally:
        for rel,raw in originals.items():
            (root/rel).write_bytes(raw)

if __name__=='__main__':
    main()
