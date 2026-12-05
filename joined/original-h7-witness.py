import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from shutil import copyfile
repo=Path('product').resolve(); donor=Path('donor').resolve();out=Path('observations').resolve();out.mkdir()
lab=os.environ['CASE'];rev=os.environ['TESTED'];py=sys.executable
def git(root,*args):return subprocess.check_output(['git','-C',str(root),*args])
def h(b):return hashlib.sha256(b).hexdigest()
assert git(repo,'rev-parse','HEAD').decode().strip()==rev
method='tests.test_unittest_runner.NativeShardCoverage.test_workspace_historical_budget'
target=[py,'-B','-m','unittest','-v',method]
summary={'head':rev,'case':lab,'runs':{}}
def save(): (out/'report.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')
def run(tag,cmd,code=0,text=()):
    result=subprocess.run(cmd,cwd=repo,capture_output=True,timeout=720)
    (out/(tag+'.stdout')).write_bytes(result.stdout);(out/(tag+'.stderr')).write_bytes(result.stderr)
    full=(result.stdout+result.stderr).decode();summary['runs'][tag]={'cmd':cmd,'exit':result.returncode,'stdout_sha256':h(result.stdout),'stderr_sha256':h(result.stderr)}
    save()
    print(tag,result.returncode,full[-170:],flush=True)
    assert result.returncode==code and all(x in full for x in text),(tag,full[-3500:])
    return full
def single(tag):return run(tag,target,text=['Ran 1 test','\nOK\n'])
def node(tag,cmd,count):
    raw=run(tag,cmd)
    assert all(re.search(r'^(?:ℹ |# )'+k+r' '+str(n)+r'$',raw,re.M)for k,n in [('tests',count),('pass',count),('fail',0),('skipped',0),('cancelled',0),('todo',0)]),(tag,raw[-750:])
def decl(name):return json.loads((repo/'tests'/'suites.d'/(name.replace(':','__')+'.json')).read_bytes())
def ncmd(name):return ['node',*decl(name)['execution']['cmd']]
if lab in ('public-ninth','candidate-ninth'):
    donor_sha='ed97478b84abebc15fe9116549c5f20277c1f760'
    assert git(donor,'rev-parse','HEAD').decode().strip()==donor_sha
    names=['tests/suites.d/node__b188-stagger-refusal.json','tests/native-costs.d/node__b188-stagger-refusal.json',
           'tests/registry-evidence/native/57897aa58747c9609caff9d2c406f54e03fe731f0c82950937ff56eb1e24326d.json','tests/test_b188_stagger_refusal.js']
    single('before-ninth')
    summary['donor']={'sha':donor_sha,'files':{}}
    try:
        for name in names:
            src=donor/name;dest=repo/name
            assert not dest.exists()
            copyfile(src,dest);b=dest.read_bytes()
            oid=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
            assert oid==git(donor,'rev-parse','HEAD:'+name).decode().strip()
            summary['donor']['files'][name]={'blob':oid,'sha256':h(b)}
        save()
        checker="from pathlib import Path; import sys; sys.path.insert(0,'tests'); import native_registry as r; d=r.timing_profile(Path.cwd())['added']; assert d['node:b188-stagger-refusal']==2000; print('ORIGINAL_VERIFIED_NINTH_COST',d['node:b188-stagger-refusal'])"
        run('actual-ninth-cost',[py,'-B','-c',checker],text=['ORIGINAL_VERIFIED_NINTH_COST 2000'])
        if lab=='public-ninth':single('unlisted-with-valid-receipt')
        else:run('unlisted-with-valid-receipt',target,1,['R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS','node:b188-stagger-refusal','FAILED (failures=1)'])
    finally:
        for name in names:
            if name in summary['donor']['files']:(repo/name).unlink()
    single('restored-ninth')
elif lab=='candidate-regressions':
    run('all19',[py,'-B','-m','unittest','-v','tests.test_unittest_runner'],text=['Ran 19 tests','\nOK\n'])
    node('derived-host31',ncmd('node:derived_host_presentation'),31)
    run('R447-original',[py,'-B','tests/diagnostics/r447_pf6_historical_budget.py'],text=['Ran 6 tests','\nOK\n'])
    withdrawals=run('R447-original-withdrawals',[py,'-B','tests/diagnostics/r447_pf6_historical_budget.py','--withdraw-checks'])
    observed=json.loads(withdrawals)['withdrawals']
    assert len(observed)==5 and all(row['exits']==[0,1,0] for row in observed)
    # This main adversary hides a real member of the active registry only during the targeted check.
    run('live-original-adversary',[py,'-B','tests/diagnostics/derived_host_registry_adversary.py'],1,[
        "R205D_TARGET_NATIVE_RECEIPT: R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"])
    single('original-adversary-restored')
    rel='tests/native-costs.d/node__derived_host_presentation.json'
    path=repo/rel;b=path.read_bytes();sha=git(repo,'rev-parse','HEAD:'+rel).decode().strip()
    assert sha=='73a9ded3bdf4ca9a67e79cbc541715fe0e49c43c'
    try:
        assert b==git(repo,'show','HEAD:'+rel)
        path.unlink()
        run('physical-live-cost-withdrawn',target,1,["R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"])
    finally:path.write_bytes(b)
    single('physical-live-cost-restored')
    h7cost=repo/'tests/native-costs.d/node__h7-stage2-adapter.json'
    stored=h7cost.read_bytes();one=json.loads(stored)
    assert one['planning_upper_ms']==2000
    original_profile=[py,'-B','-c',"from pathlib import Path;import sys;sys.path.insert(0,'tests');import native_registry as r;print(r.timing_profile(Path.cwd())['added']['node:h7-stage2-adapter'])"]
    run('listed-h7-cost-before',original_profile,text=['2000'])
    try:
        assert stored.count(b'"planning_upper_ms": 2000')==1
        h7cost.write_bytes(stored.replace(b'"planning_upper_ms": 2000',b'"planning_upper_ms": 1'))
        run('listed-h7-invalid-cost-profile',original_profile,1,['R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN','timing_profile'])
        run('listed-h7-invalid-cost-replay',target,1,['R386_NATIVE_CI_OBSERVED_COST_AND_MARGIN','timing_profile'])
    finally:h7cost.write_bytes(stored)
    run('listed-h7-cost-restored',original_profile,text=['2000'])
    single('listed-h7-replay-restored')
    p=repo/'tests/test_unittest_runner.py'
    old=p.read_bytes();token=b"'node:r14_app', 'node:r14_host', 'py:test_r14_browser_receipt'";assert old.count(token)==1
    try:
        p.write_bytes(old.replace(token,token+b", 'py:test_panel_fill_grid_source'"))
        affected=[py,'-B','-m','unittest','-v','tests.test_unittest_runner.NativeShardCoverage.test_profile_balances_measured_work']
        run('overlapping-historical-cohorts',affected,1,["R380_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS","FAILED (failures=1)"])
    finally:p.write_bytes(old)
    run('disjoint-historical-cohorts-restored',affected,text=['Ran 1 test','\nOK\n'])
elif lab=='eight-registered':
    groups={'adapter':13,'browser':8,'display':19,'fixture':10,'flow':44,'judge':20,'mesh':33,'runner':10}
    groups['adapter']=int(os.environ.get('ADAPTER_COUNT','13'))
    for group,n in groups.items():
        name='node:h7-stage2-'+group
        assert decl(name)['expected']['count']==n
        node(group,ncmd(name),n)
    assert sum(groups.values())==144+groups['adapter']
elif lab=='six-shard-budget':
    os.chdir(repo)
    sys.path.insert(0,str(repo/'tests'))
    import native_shards,run_all
    suites=run_all.build_suites()
    profiles=native_shards.measured_profiles()
    parts=native_shards.partition_suites(suites,6)
    names=[s.name for p in parts for s in p]
    assert len(parts)==6 and len(suites)==len(names)==len(set(names)) and set(names)=={s.name for s in suites}
    upper={s.name:max(row[s.name] for row in profiles) for s in suites}
    totals=[sum(upper[s.name] for s in part) for part in parts]
    scenarios=[[sum(row[s.name] for s in part) for part in parts] for row in profiles]
    budget={'head':rev,'suite_count':len(suites),'scenario_count':len(profiles),'shard_members':[[s.name for s in p] for p in parts],
            'envelope_ms':totals,'scenarios_ms':scenarios,'maximum_with_overhead_and_margin_ms':max(totals)+120000+30000,'limit_ms':1200000}
    assert len(suites)==366 and len(profiles)==4 and budget['maximum_with_overhead_and_margin_ms']<budget['limit_ms']
    (out/'budget.json').write_text(json.dumps(budget,sort_keys=True,indent=2)+'\n')
    summary['budget']=budget;save()
else:raise ValueError(lab)
assert not git(repo,'status','--porcelain','--untracked-files=normal'),git(repo,'status','--porcelain')
summary['clean']=True;save()
