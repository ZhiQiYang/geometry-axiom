from pathlib import Path
import base64
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile

cfg=json.loads(Path(__file__).with_name('intake-config.json').read_bytes())
root=Path.cwd();out=Path(os.environ['RUNNER_TEMP'])/'562-adopt';out.mkdir();stage=out/'originals';stage.mkdir()
meta=Path(os.environ['RUNNER_TEMP'])/'official-562'
def sha(data):return hashlib.sha256(data).hexdigest()
def call(label,args,expected=0,cwd=root):
    p=subprocess.run(args,cwd=cwd,capture_output=True)
    for ext,data in [('stdout',p.stdout),('stderr',p.stderr),('exit',str(p.returncode).encode())]:(out/(label+'.'+ext)).write_bytes(data)
    if expected is not None:assert p.returncode==expected,(label,p.stderr[-900:],p.stdout[-168:])
    return p
def unzip(name,item):
    raw=(meta/(name+'.zip')).read_bytes();assert 'sha256:'+sha(raw)==item['digest']
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        names=[z.filename for z in bundle.infolist() if not z.is_dir()]
        assert len(names)==len(set(names)) and all(not Path(p).is_absolute() and '..' not in Path(p).parts for p in names)
        return {p:bundle.read(p) for p in names}

assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==cfg['fixed']
assert subprocess.check_output(['git','-C','../measure','rev-parse','HEAD']).decode().strip()==cfg['measured']
sys.path.insert(0,str(root/'tests'));import native_registry as native
cost=cfg['cost'];product='node:pf5_space_face';key=native.key(product)
# The preparatory checkout differs only by the unsealed suite's census declaration.
decl=Path('tests/suites.d')/(key+'.json');before=json.loads(decl.read_bytes());measure=json.loads((root.parent/'measure'/decl).read_bytes())
assert {k:v for k,v in before.items() if k!='expected'}=={k:v for k,v in measure.items() if k!='expected'}
assert before['expected']['count']==18 and measure['expected']=={'mode':'pending-ci-census'}
assert native.measurement_binding(root,before)==native.measurement_binding(root.parent/'measure',measure)
old_expected=before['expected'];old_cost=json.loads((root/'tests/native-costs.d'/(key+'.json')).read_bytes())
old_source=root/'tests/registry-evidence/native'/(old_cost['source_sha256']+'.json')
try:native._new_receipt(json.loads(old_source.read_bytes()),old_cost,old_expected,root=root,record=before)
except ValueError as e:assert str(e)=='R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: '+product,str(e);(out/'cost-before.txt').write_text(str(e)+'\n')
else:raise AssertionError('the previous receipt unexpectedly verified')
py=[sys.executable,'-B']
call('original-cost-import',py+['tests/native_registry.py','--root','.','--out',str(stage),'--import-suite',product,'--run-id',str(cost['runId']),'--job-id',str(cost['jobId']),'--artifact-id',str(cost['artifactId']),'--member','report.json','--planning-upper-ms',str(old_cost['planning_upper_ms'])],cwd=root.parent/'measure')
for path in stage.rglob('*.json'):
    dest=root/path.relative_to(stage);dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(path.read_bytes())
updated=json.loads(decl.read_bytes());now=json.loads((root/'tests/native-costs.d'/(key+'.json')).read_bytes())
new_raw=(root/'tests/registry-evidence/native'/(now['source_sha256']+'.json')).read_bytes()
assert now['source_sha256']==sha(new_raw) and now['source_sha256']!=old_cost['source_sha256']
source=json.loads(new_raw);report=source['report'];assert report['commit_sha']==cfg['measured'] and report['suite_binding']==native.measurement_binding(root,updated)
assert 'sha256:'+sha(base64.b64decode(source['archive_base64']))==cost['digest']
assert updated['expected']=={'mode':'count','count':21,'unit':'node test'} and native._new_receipt(source,now,updated['expected'],root=root,record=updated)==old_cost['planning_upper_ms']

pack=unzip('ae',cfg['ae']);original=unzip('raw',cfg['raw']);assert len(pack)==10 and len(original)==9
package,=[p for p in pack if p.endswith('/bundle.json')]; key,receipt,_=package.split('/')
obj=json.loads(pack[package]);assert obj['inputKey']==key and obj['origin']['sourceHead']==cfg['fixed'] and obj['origin']['runId']==str(cfg['aeRun'])
prior=call('ae-before',py+['.github/scripts/evidence_architecture.py','check','--root','.'],expected=None)
assert prior.returncode and b'STALE' in prior.stderr and key.encode() in prior.stderr
old={Path(p).name:b for p,b in original.items()};assert len(old)==9 and sha(old['product-architecture-receipt.json'])==receipt
for p,b in pack.items():
    filename=Path(p).name
    if filename!='bundle.json':assert old[filename]==b and obj['files'][filename]=={'bytes':len(b),'sha256':sha(b)}
    rel=Path('.github/evidence/architecture')/p
    assert not (root/rel).exists();(stage/rel).parent.mkdir(parents=True,exist_ok=True);(stage/rel).write_bytes(b)
    (root/rel).parent.mkdir(parents=True,exist_ok=True);(root/rel).write_bytes(b)
ar=json.loads(call('ae-final',py+['.github/scripts/evidence_architecture.py','check','--root','.']).stdout);assert ar['inputKey']==key and ar['origins'][0]['sourceHead']==cfg['fixed']
mr=json.loads(call('me-final',py+['.github/scripts/evidence_records.py','check','--root','.']).stdout);assert mr['records']==152 and mr['strict_exit']==0 and mr['counts']['stale']==0
call('materialize',py+['.github/scripts/evidence_records.py','materialize','--root','.'])
call('me-default',py+['tests/mutate.py','--check'])
data={'key':key,'receipt':receipt,'cost':now['source_sha256'],'me':mr,'files':{p.relative_to(stage).as_posix():sha(p.read_bytes()) for p in stage.rglob('*') if p.is_file()}}
assert len(data['files'])==13
with zipfile.ZipFile(out/'canonical.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
    for name in sorted(data['files']):z.write(stage/name,name)
(out/'verified.json').write_text(json.dumps(data,indent=2)+'\n')
