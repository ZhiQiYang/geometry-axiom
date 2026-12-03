import hashlib, json, os, subprocess, sys, zipfile
from pathlib import Path
archive=Path('../supervisor/line4-proof/aggregate.zip')
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='95c89401b61edaa40b2d9051955c07913ac054de2baf079e93987f11a1119e97'
tmp=Path(os.environ['RUNNER_TEMP'])
src=tmp/'original';src.mkdir()
with zipfile.ZipFile(archive) as z:
    for name in ('summary.json','mutants_results.json'):
        (src/name).write_bytes(z.read(name))
out=tmp/'adopted';out.mkdir()
def cmd(args):
    return subprocess.check_output(args)
record=json.loads(cmd(['python3','-B','.github/scripts/evidence_records.py','adopt','--root','.','--artifact-dir',str(src)]))
assert record['strict_exit']==0 and record['origin_head']=='5c55551972d8c40314c3f0d4f5168f21b3f0f4a0'
(out/'adoption.json').write_text(json.dumps(record,ensure_ascii=False))
cmd(['python3','-B','.github/scripts/evidence_records.py','check','--root','.'])
prefix='.github/evidence/mutations/'
names=cmd(['git','ls-files','--others','--exclude-standard','-z']).decode().strip('\x00').split('\x00')
names+=cmd(['git','diff','--name-only','HEAD','-z']).decode().strip('\x00').split('\x00')
for name in sorted(set(filter(None,names))):
    assert name.startswith(prefix) and Path(name).is_file(),name
    dest=out/name;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(Path(name).read_bytes())
print(json.dumps(record,ensure_ascii=False))
