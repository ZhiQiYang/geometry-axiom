from pathlib import Path
import hashlib, json, os, subprocess, sys
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('name')
args=parser.parse_args()
HEAD = '2fe7029b8039ce827c6397cf4731d67690e0b7f6'
NAME=args.name
RUN,measured,count={
    'node:source_schedule_app':(47290459178,'70ca10ee401c708577ee6a22968033d343ae3494',16),
    'node:b188_face_delete_key':(47290827238,HEAD,12),
}[NAME]
root = Path.cwd()
out = Path(os.environ['RUNNER_TEMP']) / 'imported'
out.mkdir(exist_ok=True)
sys.path.insert(0, str(root/'tests'))
import native_registry as n
def fetch(endpoint):
    assert endpoint.startswith('/') and '..' not in endpoint
    return subprocess.check_output(['gh', 'api', 'repos/ZhiQiYang/geometry-axiom'+endpoint])
def data(endpoint): return json.loads(fetch(endpoint))
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip() == HEAD
run = data(f'/actions/runs/{RUN}')
assert run['event'] == 'workflow_dispatch' and run['path'] == '.github/workflows/native-suite-measure.yml'
assert run['conclusion'] == 'success' and run['head_sha'] == measured
job, = data(f'/actions/runs/{RUN}/jobs')['jobs']
artifact, = data(f'/actions/runs/{RUN}/artifacts')['artifacts']
assert job['conclusion']=='success' and artifact['name']=='native-suite-measurement' and not artifact['expired']
key=NAME.replace(':','__')+'.json'
declpath = Path('tests/suites.d')/key
costpath = Path('tests/native-costs.d')/key
decl = json.loads(declpath.read_bytes())
oldcost = json.loads(costpath.read_bytes())
def source(base,cost):
    b = (base/n.SOURCES/(cost['source_sha256']+'.json')).read_bytes()
    assert hashlib.sha256(b).hexdigest()==cost['source_sha256']
    return json.loads(b)
olds = source(root,oldcost)
def judge(cost, src):
    try: return ['green',n._new_receipt(src,cost,decl['expected'],root=root,record=decl)]
    except ValueError as e: return ['red',str(e)]
def red():
    a=judge(oldcost,olds)
    assert a==['red','R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: '+NAME],a
    return a
rows=n.import_ci_cost(root,out,name=NAME,run_id=RUN,job_id=job['id'],artifact_id=artifact['id'],
    member='report.json',planning_upper_ms=oldcost['planning_upper_ms'],fetch=fetch)
newcost=json.loads((out/costpath).read_bytes())
news=source(out,newcost)
states=[red(),judge(newcost,news),red(),judge(newcost,news)]
assert [x[0] for x in states]==['red','green','red','green'],states
assert news['report']['suite_binding']==n.measurement_binding(root,decl)
assert news['report']['rows'][0]['total']==news['report']['rows'][0]['passed']==count
assert news['report']['rows'][0]['skipped']==0
actual_archive=fetch(f'/actions/artifacts/{artifact["id"]}/zip')
assert 'sha256:'+hashlib.sha256(actual_archive).hexdigest()==artifact['digest']
assert len(actual_archive)==artifact['size_in_bytes']
assert len(rows)==2 and {i['path'] for i in rows}=={costpath.as_posix(),(n.SOURCES/(newcost['source_sha256']+'.json')).as_posix()}
verification=dict(head=HEAD,measured_head=measured,run=RUN,job=job['id'],artifact=artifact['id'],artifact_digest=artifact['digest'],
    oldcost=oldcost,newcost=newcost,old_binding=olds['report']['suite_binding'],new_binding=news['report']['suite_binding'],
    oldrun=olds['run']['id'],oldartifact=olds['artifact']['id'],newrow=news['report']['rows'][0],states=states,outputs=rows)
(out/('verification-'+key)).write_text(json.dumps(verification,indent=2)+'\n')
print(json.dumps(verification))
