from pathlib import Path
import json, subprocess as sp, os, tarfile, shutil, hashlib
root=Path.cwd(); temp=Path(os.environ['RUNNER_TEMP']); payload=temp/'j8-incoming.tar.gz'
delivery=temp/'j8-adoption';delivery.mkdir(exist_ok=True);incoming=temp/'j8-candidates';incoming.mkdir(exist_ok=True)
def run(argv,log):
    with (delivery/(log+'.log')).open('wb') as out:
        r=sp.run(argv,stdout=out,stderr=sp.STDOUT)
    print((delivery/(log+'.log')).read_text()[-2400:],flush=True);r.check_returncode()
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
with tarfile.open(payload,'r:gz') as tar:
    tar.extractall(incoming,filter='data')
manifest=json.loads((incoming/'verified-inputs.json').read_text())
assert {p.relative_to(incoming).as_posix():digest(p) for p in incoming.rglob('*') if p.is_file() and p.name!='verified-inputs.json'}==manifest['files']
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip()==manifest['head']
before=sp.check_output(['git','status','--porcelain'],text=True)
assert not before
official=manifest['head']
print('source head',official,'original ME',manifest['mutation_run'],'original AE',manifest['architecture_run'],flush=True)
run(['python3','-B','.github/scripts/evidence_records.py','adopt','--root','.','--artifact-dir',str(incoming/'mutation')],'mutation-adopt')
arch=incoming/'architecture'
run(['python3','-B','.github/scripts/evidence_architecture.py','check','--root','.','--store',str(arch)],'architecture-original')
for p in arch.rglob('*'):
    if p.is_file():
        dest=root/'.github/evidence/architecture'/p.relative_to(arch)
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.exists(): assert dest.read_bytes()==p.read_bytes()
        else: shutil.copyfile(p,dest)
run(['python3','-B','.github/scripts/evidence_records.py','check','--root','.'],'mutation-check')
run(['python3','-B','.github/scripts/evidence_architecture.py','check','--root','.'],'architecture-check')
sp.run(['git','add','--','.github/evidence/'],check=True)
names=sp.check_output(['git','diff','--cached','--name-status','--'],text=True).splitlines()
assert names and all(s.startswith('A\t.github/evidence/') for s in names),names[:5]
tree=sp.check_output(['git','write-tree'],text=True).strip()
print('tool-built tree',tree,'new files',len(names),flush=True)
(delivery/'source-head.txt').write_text(official+'\n')
(delivery/'result-tree.txt').write_text(tree+'\n')
(delivery/'added-files.txt').write_text('\n'.join(names)+'\n')
(delivery/'official-evidence.patch').write_bytes(sp.check_output(['git','diff','--cached','--binary','--full-index']))
