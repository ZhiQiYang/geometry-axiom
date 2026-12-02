"""H5 source withdrawals: exact failure, original bytes restored; not CI receipts."""
import argparse,hashlib,json,pathlib,re,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
OUT=pathlib.Path(a.out);OUT.mkdir(parents=True,exist_ok=True)
JS='tests/diagnostics/r16_canvas_extension.cjs';PY='tests/test_unittest_runner.py'
CASES=[
 ('H5_DROP_LEGACY_COUNT',JS,"  for (const id of legacyIds)\n    assert.equal(current.golden.sections[id], baseline.golden.sections[id], 'H5_HISTORY_LEGACY_COUNT:' + id);",'', 'H5_HISTORY_LEGACY_COUNT','H5_HISTORY_LEGACY_COUNT_GUARD'),
 ('H5_DROP_OWNER',JS,"    assert.equal(shard.index, owner, 'H5_HISTORY_REGISTERED_OWNER:' + row.id);",'', 'H5_HISTORY_DISCARDED_OWNER','H5_HISTORY_DISCARDED_OWNER_GUARD'),
 ('H5_DROP_SLOT',JS,"      assert.ok(at > shard.sections.indexOf(anchor) &&\n        (owner === 1 || at < shard.sections.indexOf('P359')), 'H5_HISTORY_REGISTERED_SLOT:' + row.id);",'', 'H5_HISTORY_DISCARDED_SLOT','H5_HISTORY_DISCARDED_SLOT_GUARD'),
 ('H5_DROP_HANDOFF',JS,"  assert.deepEqual(observedBoundary, baseline.plan.boundaries, 'H5_HISTORY_HANDOFF');",'', 'H5_HISTORY_HANDOFF','H5_HISTORY_HANDOFF_GUARD'),
 ('H5_DROP_LEGACY_ORDER',JS,"    assert.deepEqual(shard.sections.filter(id=>legacySet.has(id)), old.sections, 'H5_HISTORY_LEGACY_ORDER');",'', 'H5_HISTORY_LEGACY_ORDER','H5_HISTORY_LEGACY_ORDER_GUARD'),
 ('H5_RESTORE_PR_BLACKLIST',PY,"        fragment_additions = {row['name'] for row in rows\n                              if row['order'].startswith('new/')\n                              and row['name'] in verified}","        fragment_additions = (PF6_ADDED_SUITES | R443_ADDED_SUITES | Z2_ADDED_SUITES\n                              | W7_ADDED_SUITES | A1V4_ADDED_SUITES | W1_ADDED_SUITES | X1_ADDED_SUITES | U1_ADDED_SUITES)", 'test_H5_NATIVE_VERIFIED_FUTURE_FRAGMENT','R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS'),
 ('H5_SKIP_STRICT_VERIFICATION',PY,"        verified = native_registry.timing_profile(run_all.ROOT)['added']","        verified = added",'test_H5_NATIVE_UNVERIFIED_ROW_WITH_MATCHING_COST','AssertionError'),
]
results=[]
for name,relative,old,new,case,marker in CASES:
    path=ROOT/relative;original=path.read_bytes();source=original.decode()
    assert source.count(old)==1,name+' source anchor'
    cmd=([sys.executable,'-B','tests/test_h5_native_history.py','H5NativeHistory.'+case,'-v'] if relative==PY else
         ['node','--test','--test-reporter=tap','--test-name-pattern=^'+case+' ','tests/test_h5_registered_history.js'])
    codes=[]
    try:
        for phase in ('baseline','withdrawn','restored'):
            path.write_bytes(source.replace(old,new).encode() if phase=='withdrawn' else original)
            run=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=120)
            (OUT/(name+'.'+phase+'.stdout')).write_bytes(run.stdout)
            (OUT/(name+'.'+phase+'.stderr')).write_bytes(run.stderr)
            codes.append(run.returncode);output=(run.stdout+run.stderr).decode('utf-8','replace')
            if phase=='withdrawn':
                if relative==PY:
                    assert re.search(r'^FAIL: '+re.escape(case)+r'\b',output,re.M),name+' wrong Python case'
                    assert 'FAILED (failures=1)' in output and 'Ran 1 test' in output,name+' incomplete result'
                else:
                    failures=re.findall(r'^not ok \d+ - (.+)$',output,re.M)
                    assert len(failures)==1 and failures[0].startswith(case+' '),name+' wrong Node failure set'
                    assert re.search(r'^# fail 1$',output,re.M),name+' incomplete Node result'
                assert marker in output,name+' wrong assertion'
            else:assert run.returncode==0,name+' baseline/restore not green'
        assert codes==[0,1,0],name+' exits '+str(codes)
    finally:path.write_bytes(original)
    assert path.read_bytes()==original,name+' restore bytes'
    results.append({'name':name,'case':case,'assertion':marker,'exits':codes,'restored_sha256':hashlib.sha256(original).hexdigest()})
    print(name+' 0/1/0 '+case,flush=True)
(OUT/'author-executions.json').write_text(json.dumps({'kind':'local-source-withdrawals-not-ci-receipt','results':results},ensure_ascii=False,indent=2)+'\n')
