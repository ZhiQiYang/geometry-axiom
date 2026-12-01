"""Judge actual Node child events, never matching a passed test's marker."""
import json

def judge(run, *, total, expected_failures=(), assertion=None):
    tag='R205D_EXACT_NODE_OUTCOME'
    events=[json.loads(line) for line in run.stdout.decode().splitlines()]
    rows=[row for row in events if row.get('type') in ('test:pass','test:fail')]
    summaries=[row['data'] for row in events if row.get('type')=='test:summary']
    assert len(rows)==total and len({row['name'] for row in rows})==total,tag+': exact census'
    assert len(summaries)==1,tag+': one complete summary'
    assert all(row['nesting']==0 and not row['skip'] and not row['todo'] for row in rows),tag+': skip/todo/nesting'
    failed={row['name']:row['error'] for row in rows if row['type']=='test:fail'}
    assert set(failed)==set(expected_failures),tag+': wrong failing subtest: '+repr(failed)
    for error in failed.values():
        assert error and error['name']=='AssertionError' and error['code']=='ERR_ASSERTION' and error['failureType']=='testCodeFailure',tag+': not an ordinary assertion'
    if assertion:
        assert any(assertion in error['message'].splitlines()[0] for error in failed.values()),tag+': wrong assertion message'
    counts=summaries[0]['counts']
    assert all(counts.get(key)==value for key,value in {'tests':total,'passed':total-len(failed),'failed':len(failed),'cancelled':0,'skipped':0,'todo':0}.items()),tag+': counts'
    assert summaries[0]['success'] is (not failed) and run.returncode==int(bool(failed)),tag+': exit/summary'
    assert not run.stderr,tag+': stderr'
    return {'summary':summaries[0],'failures':failed}
