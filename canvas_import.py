import subprocess as sp,json,sys,shutil,hashlib,re,os
from pathlib import Path
audit=Path(__file__).parent
product=Path.cwd()
stage=product.parent/'stage'
stage.mkdir()
todo=json.loads((audit/'canvas.json').read_text())
assert sorted(todo)==['P2052','P2055','P20551']
def api(path):
    return sp.check_output(['gh','api','repos/ZhiQiYang/geometry-axiom/actions/'+path])
def run(*args):
    result=sp.run(args,capture_output=True,text=True)
    print(' '.join(args)[:95],result.returncode,result.stdout[-300:],result.stderr[-600:],flush=True)
    return result
records=[]
tool='geometry-web/canvas_registry.js'
for section,row in sorted(todo.items()):
    assert re.fullmatch('P[0-9]+',section)
    rid=row['run']
    workflow=json.loads(api(f'runs/{rid}'))
    assert workflow['head_sha']==row['head'] and workflow['conclusion']=='success' and workflow['run_attempt']==1
    artifact,=[a for a in json.loads(api(f'runs/{rid}/artifacts'))['artifacts'] if a['name']=='canvas-section-'+section]
    aid=artifact['id']
    zipfile=product.parent/(section+'.zip')
    data=api(f'artifacts/{aid}/zip')
    assert artifact['digest']=='sha256:'+hashlib.sha256(data).hexdigest() and artifact['workflow_run']['id']==rid
    zipfile.write_bytes(data)
    result=run('node',tool,'import-cost','--id',section,'--artifact-id',str(aid),'--artifact',str(zipfile))
    if result.returncode:
        other=re.findall(r'R386_CANVAS_COST_RECEIPT_REQUIRED: (P\d+)',result.stderr)
        assert other and all(s in todo and s>section for s in other),result.stderr[-1800:]
    else:
        assert len(records)==len(todo)-1
    fragment=Path('geometry-web/cdp_sections.d')/(section+'.json')
    declared=json.loads(fragment.read_bytes())
    assert declared['provenance']['headSha']==row['head'] and declared['provenance']['kind']=='ci-capture'
    receipt=Path(declared['cost']['receipt'])
    assert receipt==Path('geometry-web/canvas-registry/costs')/section/str(aid)/'receipt.json'
    for file in (fragment,receipt,receipt.parent/'artifact.zip'):
        (stage/file).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(file,stage/file)
    records.append([section,rid,aid,declared['assertions'],row['head']])
assert run('node',tool,'check').returncode==0
sp.run(['node',str(audit/'inventory.cjs'),'.',str(stage/'left.txt')],check=True)
assert not (stage/'left.txt').read_text().strip()
pin=sp.check_output(['node','-e',"const g=require('./geometry-web/canvas_registry.js').load(process.cwd()).golden; console.log(JSON.stringify({sections:Object.keys(g.sections).length,total:g.total,P420:g.sections.P420,P5454:g.sections.P5454}))"])
print('R205D',pin)
(stage/'r205d.json').write_bytes(pin)
(stage/'plan.tsv').write_text(''.join('\t'.join(map(str,r))+'\n' for r in records))

shutil.copyfile(product.parent/'inputs.txt',stage/'inputs.txt')
