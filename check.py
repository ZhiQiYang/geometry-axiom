from pathlib import Path
import hashlib,json,subprocess,sys
target,key,source,scope=sys.argv[1:]
def run(*args,check=True):
    return subprocess.run(args,capture_output=True,check=check)
assert run('git','rev-parse','HEAD').stdout.decode().strip()==target
assert run('git','rev-parse','HEAD^').stdout.decode().strip()==source
files=json.loads(Path('../control/expected.json').read_bytes())
new=run('git','diff','--name-only','HEAD^','HEAD').stdout.decode().splitlines()
assert sorted(new)==sorted(files) and len(new)==10
for path,oid in files.items():
    data=Path(path).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(data)).encode()+bytes(1)+data).hexdigest()==oid
cmd=[sys.executable,'-B','.github/scripts/evidence_architecture.py','check','--root','.']
actual=run(*cmd)
status=json.loads(actual.stdout)
assert status['ok'] and status['inputKey']==key
assert any(row['sourceHead']==source and row['runId']=='47287186394' for row in status['origins'])
root=Path('../raw');root.mkdir()
(root/'check.json').write_bytes(actual.stdout)
print(actual.stdout.decode())
