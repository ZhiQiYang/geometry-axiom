"""Physical regression proof for shared historical views; never CI costs."""
from pathlib import Path
import argparse,hashlib,json,subprocess
from derived_host_node_result import judge
ROOT=Path(__file__).resolve().parents[2]
CASES=[
 ('R205D_HISTORY_RESTORE_UNPROJECTED_CALL','tests/test_canvas_shards.js',
  b'const touchInput = r16Extension.registeredBeforeTouch(registered);',
  b'const touchInput = r16Extension.beforeTouch(golden, plan);',
  'R205D_HISTORY_USES_VERIFIED_AGGREGATION_WITH_UNCHANGED_OLD_COUNTS','R16_R433_EXACT_TAIL'),
 ('R205D_HISTORY_OMIT_ORIGINAL_RECEIPT','tests/test_unittest_runner.py',
  b"verified = native_registry.timing_profile(run_all.ROOT)['added']",b'verified = added',
  'R205D_NEW_ROWS_PLUS_FAKE_COST_CANNOT_SKIP_ORIGINAL_RECEIPT_VALIDATION','R205D_FAKE_COST_REJECTED'),
]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);args=p.parse_args();args.out.mkdir(parents=True,exist_ok=False)
 command=['node','--test','--test-reporter=./tests/diagnostics/derived_host_reporter.cjs','tests/test_derived_host_presentation.js']
 records=[]
 for name,file,before,after,test,marker in CASES:
  target=ROOT/file;original=target.read_bytes();assert original.count(before)==1,name+'_SITE';phases=[]
  try:
   for phase,raw in [('baseline',original),('withdrawn',original.replace(before,after,1)),('restored',original)]:
    target.write_bytes(raw);run=subprocess.run(command,cwd=ROOT,capture_output=True,timeout=60)
    for field in ['stdout','stderr']:(args.out/(name+'.'+phase+'.'+field)).write_bytes(getattr(run,field))
    outcome=judge(run,total=23,expected_failures=[test] if phase=='withdrawn' else (),assertion=marker if phase=='withdrawn' else None)
    phases.append({'phase':phase,'command':command,'exit':run.returncode,'source_sha256':hashlib.sha256(raw).hexdigest(),'node_outcome':outcome})
  finally:
   target.write_bytes(original);assert target.read_bytes()==original
  assert [row['exit'] for row in phases]==[0,1,0]
  records.append({'name':name,'file':file,'phases':phases});print(name+' 0/1/0',flush=True)
 (args.out/'result.json').write_text(json.dumps({'schema':'r205d-shared-history-withdrawals/1','browserExecuted':False,'cases':records},indent=2)+'\n')
if __name__=='__main__':main()
