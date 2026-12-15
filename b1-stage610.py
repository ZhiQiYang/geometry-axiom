"""Cloud only. Import exactly one official measurement onto PR 610, publish output as an artifact only."""
import hashlib,json,shutil,subprocess as sp
from pathlib import Path
import os
base=Path.cwd()
audit=Path(__file__).resolve().parent
out=base.parent/'stage'
out.mkdir()
head='084d12bdfadafd3c44580a00fa214fdea7e38777'
ref='claude/canvas-3shards-1797310162'
todo={'P5353':(49542700596,53)}
registry='geometry-web/canvas_registry.js'
def sha(b):return hashlib.sha256(b).hexdigest()
def git(*args):return sp.check_output(['git',*args]).decode().strip()
def api(s):return sp.check_output(['gh','api','repos/ZhiQiYang/geometry-axiom/actions/'+s])
def inventory(label,expected):
    path=out/(label+'.txt')
    sp.run(['node',str(audit/'inventory.cjs'),'.',str(path)],check=True)
    names=path.read_text().split()
    assert names==expected,(names,expected)
def read(path):return json.loads(path.read_bytes())
assert git('rev-parse','HEAD')==head
assert git('rev-parse','HEAD^{tree}')=='9dbb490623f5e89b5709d331345591e48d33f930'
assert git('hash-object',registry)=='7cb76ab8e3443e3eca8c177cd128e037db9b2717'
assert git('status','--porcelain')==''
inventory('pending',list(todo))
def fragment(name):return Path('geometry-web/cdp_sections.d')/(name+'.json')
before={s:read(fragment(s)) for s in todo}
for s,d in before.items():
    assert d['id']==s and d['provenance']=={'kind':'candidate'} and d['cost'] is None and d['assertions']==0
allowed=set()
for i,(section,(rid,expected)) in enumerate(todo.items()):
    print('OFFICIAL_ZIP',section,rid,flush=True)
    item,=[a for a in json.loads(api(f'runs/{rid}/artifacts?per_page=100'))['artifacts'] if a['name']=='canvas-section-'+section]
    wf=item['workflow_run']
    assert wf['head_sha']==head and wf['id']==rid and wf['head_branch']==ref
    assert wf['repository_id']==wf['head_repository_id']==1375165580 and not item['expired']
    aid=int(item['id'])
    assert 0<item['size_in_bytes']<8_000_000
    raw=api(f'artifacts/{aid}/zip')
    assert len(raw)==item['size_in_bytes'] and 'sha256:'+sha(raw)==item['digest']
    source=Path(os.environ['RUNNER_TEMP'])/(str(aid)+'.zip')
    source.write_bytes(raw)
    cost=Path('geometry-web/canvas-registry/costs')/section/str(aid)
    assert not cost.exists()
    r=sp.run(['node',registry,'import-cost','--id',section,'--artifact-id',str(aid),'--artifact',str(source)],capture_output=True)
    print('IMPORT_RESULT',section,'exit',r.returncode,flush=True)
    if r.stderr:print(r.stderr.decode(errors='replace')[:450],flush=True)
    (out/(section+'.stderr')).write_bytes(r.stderr)
    (out/(section+'.stdout')).write_bytes(r.stdout)
    assert r.returncode==0 and json.loads(r.stdout)['id']==section and not r.stderr.strip()
    d=read(fragment(section))
    receipt=cost/'receipt.json'
    zipfile=cost/'artifact.zip'
    assert zipfile.read_bytes()==raw
    assert d['cost']==dict(receipt=str(receipt),sha256=sha(receipt.read_bytes()))
    assert d['provenance']==dict(kind='ci-capture',executionSha=head,headSha=head,runId=str(rid),attempt='1')
    assert d['assertions']==expected
    assert before[section]|{key:d[key] for key in ('provenance','assertions','cost')}==d
    meta=read(receipt)
    m=meta['measured']
    assert m['headSha']==m['executionSha']==head and m['runId']==str(rid) and m['attempt']=='1'
    assert m['assertions']==expected and m['milliseconds']>0
    assert meta['artifact']['id']==aid and meta['artifact']['sha256']==sha(raw) and meta['artifact']['path']==str(zipfile)
    for f in (fragment(section),receipt,zipfile):
        allowed.add(str(f))
        (out/f).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,out/f)
    print('IMPORTED',section,aid,sha(raw),m['assertions'],m['milliseconds'],flush=True)
assert len(allowed)==3
assert git('hash-object',str(fragment('P5354')))=='d44c58d21e3daafe1df750aa9cc08167cec42bb3'
inventory('after-import',[])
def call(mode):
    data=sp.check_output(['node',registry,mode])
    (out/(mode+'.json')).write_bytes(data)
    return json.loads(data)
result=call('check')
assert result['declarations_complete'] and result['data_contract_verified'] and result['acceptance'] is False
assert result['sections']==135 and result['assertions']==12109
plan=call('shard-plan')
gold=call('golden')
pairs=[(len(row['sections']),sum(gold['sections'][key] for key in row['sections'])) for row in plan['shards']]
assert pairs==[(70,1547),(33,4368),(32,6194)],pairs
assert all(k in plan['shards'][2]['sections'] for k in todo)
assert set(gold['sections'])=={k for row in plan['shards'] for k in row['sections']}
assert sum(n for n,c in pairs)==len(gold['sections'])
assert set(git('diff','--name-only','--no-renames').splitlines())==set(map(str,map(fragment,todo)))
sp.run(['git','add','--',*sorted(allowed)],check=True)
assert set(git('diff','--cached','--name-only','--no-renames').splitlines())==allowed
assert not git('diff','--name-only')
(out/'git-tree.txt').write_text(git('write-tree')+'\n')
print('OFFICIAL_CHECK',pairs,'files',len(allowed),'tree',git('write-tree'),flush=True)
# Probe the architecture key on the actual post-import content with the unmodified CLI.
import re
ac=sp.run(['python3','-B','.github/scripts/evidence_architecture.py','check','--root','.'],capture_output=True)
if ac.returncode:
    err=json.loads(ac.stderr)
    assert ac.returncode==1 and err['ok'] is False and err['error']=='STALE',err
    key=re.search(r'[a-f0-9]{64}$',err['message']).group(0)
else:
    err=json.loads(ac.stdout)
    assert err['ok'] is True
    key=err['inputKey']
assert re.fullmatch('[a-f0-9]{64}',key)
(out/'arch-check.json').write_bytes(ac.stderr if ac.returncode else ac.stdout)
print('OFFICIAL_ARCH_CHECK',ac.returncode,key,flush=True)
assert not git('diff','--name-only')
assert git('write-tree')==(out/'git-tree.txt').read_text().strip()
