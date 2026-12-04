import json
import os
from pathlib import Path
import subprocess

cfg=json.loads(Path(__file__).with_name('candidate.json').read_bytes())
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==cfg['head']
out=Path(os.environ['RUNNER_TEMP'])/'562-joint'
out.mkdir()
p=subprocess.run(['python3','-B','tests/native_registry.py','--root','.','--verify-ci'],capture_output=True)
for ext,b in [('stdout',p.stdout),('stderr',p.stderr),('exit',str(p.returncode).encode())]:
    (out/('original-native-registry.'+ext)).write_bytes(b)
assert p.returncode and b'R386_NATIVE_EXACT_EXPECTED: node:h4_pf4b_bridge' in p.stderr,(p.returncode,p.stderr[-500:])
print(cfg['head'],p.returncode,p.stderr.decode()[-320:])
(out/'census.json').write_text(json.dumps({'head':cfg['head'],'command':['python3','-B','tests/native_registry.py','--root','.','--verify-ci'],'rawExit':p.returncode})+'\n')
