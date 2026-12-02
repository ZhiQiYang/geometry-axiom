from pathlib import Path
import base64,hashlib,json,os,shutil,subprocess as sp,sys

folder=Path(os.environ['RUNNER_TEMP'])/'j8-proof'
folder.mkdir(exist_ok=True)
group=sys.argv[1]
config=json.loads((Path(__file__).with_name('j8-proof-data.json')).read_text())[group]
expect=config['spec']
suite=expect['steps'][0]['checks'][0]['command']['target']
env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1'}

def run(args, *,check=True):
    return sp.run(args,env=env,check=check)
def suite_phase(name,want):
    report=folder/(name+'.json')
    logfile=folder/(name+'.log')
    stdout=folder/(name+'.stdout')
    with stdout.open('wb') as out:
        code=sp.run([sys.executable,'-B','tests/_unittest_runner.py',suite,'--json-out',report,'--log',logfile],env=env,stdout=out,stderr=sp.STDOUT).returncode
    r=json.loads(report.read_text())
    print(name,code,'total',r['total'],'passed',r['passed'],'failed',r['failed'],'skip',r['skipped'],'raw failures',len(r['failures']),flush=True)
    assert not r['skipped'] and not r['blocked_by_error'] and not r['extra_errors']
    assert r['total']==want['total']==r['run']
    if want['outcome']=='pass':
        assert code==0 and r['passed']==r['total'] and r['failed']==0 and not r['failures']
        return
    required=want['failures']
    assert code==1 and r['failed']>0 and len(r['failures'])==len(required)
    log=logfile.read_text()
    for observed,ex in zip(sorted(r['failures'],key=lambda x:x['test']),sorted(required,key=lambda x:x['test'])):
        print(observed,flush=True)
        assert observed['kind']=='failure' and observed['test']==ex['test'] and ex['marker'] in log
    assert r['failed']==len(set(e['test'].split(' (group=',1)[0] for e in required))
    assert r['passed']==r['total']-r['failed']

run(['git','checkout','--detach',expect['base']['value']])
if group=='d64':
    run([sys.executable,'-B','.github/scripts/evidence_records.py','migrate','--root','.'])
    assert not sp.check_output(['git','status','--porcelain','--','.github/evidence/mutations'])
def apply_artifact(ix):
    a=expect['artifacts'][ix]
    data=base64.b64decode(config['patches'][ix],validate=True)
    assert len(data)==a['decoded_bytes'] and hashlib.sha256(data).hexdigest()==a['decoded_sha256']
    patch=folder/a['name'];patch.write_bytes(data)
    def verify(f,kind):
        p=Path(f['path']); key=f[kind]
        if key is None:
            assert not p.exists(), str(p)
        else:
            b=p.read_bytes(); assert len(b)==key['bytes'] and hashlib.sha256(b).hexdigest()==key['sha256'], str(p)
            o=sp.check_output(['git','ls-files','-s','--',str(p)]).decode().split()[0];assert o==key['mode']
    for f in a['files']: verify(f,'before')
    command=['git','apply','--index','--binary','--whitespace=nowarn']
    html='geometry-guide/公理層-閱讀器.html'
    if group=='reader' and ix==1: command+=['--exclude='+html]
    run(command+[str(patch)])
    if group=='reader' and ix==1:
        run([sys.executable,'-B','geometry-guide/sync_axiom_reader.py'])
        run([sys.executable,'-B','geometry-guide/sync_axiom_reader.py','--check'])
        run(['git','add','--',html])
        shutil.copyfile(html,folder/'canonical.html')
    for f in a['files']: verify(f,'after')
apply_artifact(0)
if group=='d64':
    run([sys.executable,'-B','tests/binaries.py','build','model-base'])
    exe=sp.check_output([sys.executable,'-B','-c',"import sys;sys.path.insert(0,'tests');import binaries;print(next(b.path for b in binaries.REGISTRY if b.name=='model-base'))"],env=env,text=True).strip()
    assert Path(exe).is_file()
    env['GEOMETRY_MODEL_BASE']=exe
    run([sys.executable,'-B','tests/binaries.py','status','model-base'])
suite_phase('T',expect['steps'][0]['checks'][0]['expected'])
apply_artifact(1)
tree=sp.check_output(['git','write-tree'],text=True).strip()
print('actual final tree',tree,flush=True)
assert tree==config['tree']
suite_phase('P',expect['steps'][1]['checks'][0]['expected'])
w=expect['withdrawals'][0];path=Path(w['path'])
before=path.read_bytes()
assert hashlib.sha256(before).hexdigest()==w['source_sha256'] and before.count(w['before'].encode())==1
try:
    path.write_bytes(before.replace(w['before'].encode(),w['after'].encode()))
    suite_phase('W',w['checks'][0]['expected'])
finally:
    path.write_bytes(before)
suite_phase('restored',expect['steps'][1]['checks'][0]['expected'])
assert sp.check_output(['git','diff','--name-only'])==b''
