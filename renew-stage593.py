"""Cloud only. Import exactly six new official measurements onto PR 593, publish output as an artifact only."""
import hashlib,json,shutil,subprocess as sp
from pathlib import Path
import os,time
base=Path.cwd()
audit=Path(__file__).resolve().parent
out=base.parent/'stage'
out.mkdir()
head='30126de5aae9961286f55a0cf3a4fe7fb70428d2'
ref='claude/stack-1796909507'
todo={"P4313":[49560220948,40],"P4314":[49560228692,44],"P4635":[49560236916,8],"P5121":[49560243923,23],"P5091":[49560252569,57],"P5344":[49560258974,23]}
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
assert git('rev-parse','HEAD^{tree}')=='c5e9385a52a370e990b921a0854cc76b6d59463c'
assert git('hash-object',registry)=='7cb76ab8e3443e3eca8c177cd128e037db9b2717'
assert git('status','--porcelain')==''
inventory('pending',[])
def fragment(name):return Path('geometry-web/cdp_sections.d')/(name+'.json')
before={s:read(fragment(s)) for s in todo}
for s,d in before.items():
    assert d['id']==s and d['provenance']['kind']=='ci-capture' and d['execution']['kind']=='module'
    assert d['cost'] and d['assertions']==todo[s][1] and d['provenance']['runId']!=str(todo[s][0])
    assert int(d['cost']['receipt'].split('/')[-2])=={'P4313':15317696036,'P4314':15317866477,'P4635':15317855821,'P5121':15625036040,'P5091':15624874954,'P5344':15630869064}[s]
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
    last_api=time.monotonic()
    assert d['assertions']==before[section]['assertions']==expected and d['cost']['receipt']!=before[section]['cost']['receipt']
    assert before[section]['execution']==d['execution']
    assert before[section]|{key:d[key] for key in ('provenance','cost')}==d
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
assert len(allowed)==18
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

def verify_evidence(which):
    data=sp.check_output(['python3','-B','.github/scripts/evidence_'+which+'.py','check','--root','.'])
    (out/(which+'.json')).write_bytes(data)
    return json.loads(data)
records=verify_evidence('records')
assert records['strict_exit']==0 and records['records']==168
assert records['counts']==dict(killed=159,crashed=1,equivalent=5,retired=3,blocked=0,invalid=0,stale=0,survived=0,unrun=0)
arch=verify_evidence('architecture')
assert arch['ok'] and arch['inputKey']=='310dd33c72b8ee01803622013e6828ad1604bf91d30696941560c94a2ba1922d'
assert any(row['sourceHead']=='0d39d5eadd941e6d2a9d94f6194b459a3a767342' and row['runId']=='49544404986' for row in arch['origins'])
print('RECORDS_AND_ARCH_OK',records['counts'],arch['inputKey'],flush=True)
# Read-only checkout of main is the comparison baseline. Use the original online gate.
main='48c346de9a6057ed8efaf68e07c08f3a44076e01'
trusted=base.parent/'trusted'
assert git('-C',str(trusted),'rev-parse','HEAD')==main
assert git('-C',str(trusted),'rev-parse','HEAD^{tree}')=='88beaf9926d93bad093fff6c02a15584d8811bc0'
env={**os.environ,'GIT_ALTERNATE_OBJECT_DIRECTORIES':str(trusted/'.git'/'objects')}
assert sp.check_output(['git','rev-parse',main+'^{tree}'],env=env).decode().strip()=='88beaf9926d93bad093fff6c02a15584d8811bc0'
remaining=max(0,311-(time.monotonic()-last_api))
print('SPACING_BEFORE_ORIGINAL_ONLINE_GATE',round(remaining),flush=True)
time.sleep(remaining)
verified=sp.check_output(['node',registry,'check','--verify-ci','true','--trusted-ref',main],env=env)
(out/'online.json').write_bytes(verified)
online=json.loads(verified)
ci=online.pop('ciSources')
assert online==result and ci['status']=='verified' and ci['trusted_base']==main
by_path={r['receipt']:r for r in ci['verified_online']}
for section in todo:
    receipt=read(fragment(section))['cost']['receipt']
    record=read(Path(receipt))['artifact']
    assert by_path[receipt]==dict(receipt=receipt,artifactId=record['id'],sha256=record['sha256'])
assert not git('diff','--name-only')
assert git('write-tree')==(out/'git-tree.txt').read_text().strip()
print('RENEW_ONLINE_VERIFIED',len(by_path),'inherited',len(ci['inherited_from_base']),'tree',git('write-tree'),flush=True)
