"""Author-only physical withdrawals of the P2055 historical projection guard.

Synthetic guard inputs are not Canvas measurement, native costs, or formal ME.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess
from derived_host_node_result import judge

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'tests/diagnostics/derived_host_canvas_extension.cjs'
COMMAND=['node','--test','--test-reporter=./tests/diagnostics/derived_host_reporter.cjs','tests/diagnostics/derived_host_canvas_contract.cjs']
MUTANTS=[
    ('R205D_CANVAS_ALLOW_COUNT_DRIFT',
     "  assert.equal(golden.sections[SECTION],COUNT,'R205D_CANVAS_EXACT_COUNT');\n",
     'R205D_CANVAS_WRONG_COUNT_IS_REJECTED'),
    ('R205D_CANVAS_ALLOW_WRONG_OWNER',
     "  assert.deepEqual(plan.shards.map(s=>s.sections.filter(id=>id===SECTION)),[[],[SECTION]],'R205D_CANVAS_EXACT_OWNER');\n",
     'R205D_CANVAS_MISSING_DUPLICATE_OR_WRONG_OWNER_IS_REJECTED'),
    ('R205D_CANVAS_ALLOW_WRONG_NEIGHBORS',
     "  assert.deepEqual(plan.shards[1].sections.slice(at-1,at+2),['P420',SECTION,'P1161'],'R205D_CANVAS_EXACT_NEIGHBORS');\n",
     'R205D_CANVAS_WRONG_NEIGHBORS_ARE_REJECTED'),
]
def digest(data):return hashlib.sha256(data).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    original=SOURCE.read_bytes();results=[]
    try:
        for name,needle,marker in MUTANTS:
            assert original.count(needle.encode())==1,name
            rows=[]
            for phase,source in [('baseline',original),('withdrawn',original.replace(needle.encode(),b'')),('restored',original)]:
                SOURCE.write_bytes(source)
                run=subprocess.run(COMMAND,cwd=ROOT,capture_output=True,timeout=120)
                for stream in ['stdout','stderr']:(out/(name+'.'+phase+'.'+stream)).write_bytes(getattr(run,stream))
                outcome=judge(run,total=6,expected_failures=[marker] if phase=='withdrawn' else ())
                rows.append({'phase':phase,'command':COMMAND,'exit':run.returncode,
                             'sourceSha256':digest(source),'stdoutSha256':digest(run.stdout),'stderrSha256':digest(run.stderr),'nodeOutcome':outcome})
            results.append({'name':name,'marker':marker,'phases':rows})
            print(name,'0/1/0')
    finally:
        SOURCE.write_bytes(original)
        assert SOURCE.read_bytes()==original
        (out/'result.json').write_text(json.dumps({'formalEvidence':False,'scope':'synthetic projection guards only',
             'source':str(SOURCE.relative_to(ROOT)),'sourceSha256':digest(original),'results':results},indent=2)+'\n')
if __name__=='__main__':main()
