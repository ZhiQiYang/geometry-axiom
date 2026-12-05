import json
import os
from pathlib import Path
import subprocess
import sys

root=Path.cwd()
out=Path(os.environ['RUNNER_TEMP'])/'seam'/'registry'
out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
report={}
budget='tests.test_unittest_runner.NativeShardCoverage.test_workspace_historical_budget'
target=[sys.executable,'-B','-m','unittest','-v',budget]

def run(tag,cmd,code=0,need=()):
    p=subprocess.run(cmd,cwd=root,capture_output=True,env=env,timeout=600)
    (out/(tag+'.stdout')).write_bytes(p.stdout)
    (out/(tag+'.stderr')).write_bytes(p.stderr)
    combined=(p.stdout+p.stderr).decode()
    report[tag]={'cmd':cmd,'code':p.returncode,'required':need}
    (out/'json.json').write_text(json.dumps(report,indent=2)+'\n')
    assert p.returncode==code and all(word in combined for word in need),(tag,combined[-6000:])
    print(tag, p.returncode, flush=True)
    return combined

def inline(code):
    return [sys.executable,'-B','-c',code]

assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==os.environ['TESTED']
run('clean-before',['git','diff','--exit-code','HEAD'])
run('all19',[sys.executable,'-B','-m','unittest','-v','tests.test_unittest_runner'],need=['Ran 19 tests','\nOK\n'])
run('census',inline("""import sys
sys.path.insert(0,'tests')
import run_all
from native_shards import partition_suites
suites=run_all.build_suites(); names={suite.name for suite in suites}; parts=partition_suites(suites,6)
assert len(suites)==len(names)==382
flat=[suite.name for part in parts for suite in part]
assert len(flat)==382 and set(flat)==names
print('ACTUAL_NATIVE_REGISTRY',len(suites),'DISJOINT_SHARD_MEMBERSHIP',list(map(len,parts)))
"""),need=['ACTUAL_NATIVE_REGISTRY 382'])
run('R447-original',[sys.executable,'-B','tests/diagnostics/r447_pf6_historical_budget.py'],need=['Ran 6 tests','\nOK\n'])
withdrawals=run('R447-original-withdrawals',[sys.executable,'-B','tests/diagnostics/r447_pf6_historical_budget.py','--withdraw-checks'])
rows=json.loads(withdrawals)['withdrawals']
assert len(rows)==5 and all(row['exits']==[0,1,0] for row in rows)
profile=inline("""import sys
from pathlib import Path
sys.path.insert(0,'tests')
import native_registry
print('RECEIPTED_H7_COST',native_registry.timing_profile(Path.cwd())['added']['node:h7-stage2-adapter'])
""")
cost=root/'tests/native-costs.d/node__h7-stage2-adapter.json'
before=cost.read_bytes()
assert before==subprocess.check_output(['git','show','HEAD:'+cost.relative_to(root).as_posix()])
needle=b'"planning_upper_ms": 2000'
assert before.count(needle)==1
run('cost-original',profile,need=['RECEIPTED_H7_COST 2000'])
try:
    cost.write_bytes(before.replace(needle,b'"planning_upper_ms": 1'))
    for tag,cmd in [('cost-one-millisecond-profile',profile),('cost-one-millisecond-budget',target)]:
        run(tag,cmd,1,['R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN','timing_profile'])
finally:
    cost.write_bytes(before)
run('cost-restored',profile,need=['RECEIPTED_H7_COST 2000'])
run('budget-restored',target,need=['Ran 1 test','\nOK\n'])
overlap=inline("""import sys
sys.path.insert(0,'tests')
import test_unittest_runner as runner
from unittest.mock import patch
name='py:test_panel_fill_grid_source'
assert name in runner.R380_ADDED_SUITES and name not in runner.R379_ADDED_SUITES
with patch.object(runner,'R379_ADDED_SUITES',runner.R379_ADDED_SUITES | {name}):
    runner.NativeShardCoverage('test_profile_balances_measured_work').test_profile_balances_measured_work()
""")
run('overlapping-original-cohorts',overlap,1,['R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS','py:test_panel_fill_grid_source'])
run('disjoint-restored',[sys.executable,'-B','-m','unittest','-v','tests.test_unittest_runner.NativeShardCoverage.test_profile_balances_measured_work'],need=['Ran 1 test','\nOK\n'])
assert not subprocess.check_output(['git','status','--porcelain','--untracked-files=normal'])
run('clean-after',['git','diff','--exit-code','HEAD'])
