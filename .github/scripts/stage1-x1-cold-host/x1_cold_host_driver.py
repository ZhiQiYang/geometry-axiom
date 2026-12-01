import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

out=Path(os.environ['RUNNER_TEMP'])/'x1-cold-host'
out.mkdir()
source=Path('geometry-web/framing_template_bridge.inc')
test=Path(__file__).with_name('x1_cold_host_probe.py').resolve()
original=source.read_bytes()
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
product='25f27145c56a8379e70e451db798c689d2bab0bc'
assert head==product
assert subprocess.check_output(['git','hash-object',str(source)],text=True).strip()=='f86142fadab10b845144ed2390bebe294daee2e2'
ls=original.splitlines(keepends=True)
assert b'timber_count' in ls[255] and '已有角材'.encode() in ls[256] and '已有輔助線'.encode() in ls[258]
withdrawn=b''.join(ls[:255]+ls[257:])
shutil.copyfile(test,out/'x1_cold_host_probe.py')
shutil.copyfile(__file__,out/'x1_cold_host_driver.py')
summary={'product':product,'tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],text=True).strip(),'phases':[]}
def save():
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
save()
try:
    for phase,contents in [('baseline',original),('withdrawal',withdrawn),('restore',original)]:
        d=out/phase
        d.mkdir()
        source.write_bytes(contents)
        (d/'source.diff').write_bytes(subprocess.check_output(['git','diff','--',str(source)]))
        build=subprocess.run([sys.executable,'-B','tests/binaries.py','build','--force','bridge'],
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (d/'build.log').write_bytes(build.stdout)
        row={'phase':phase,'source_sha256':hashlib.sha256(contents).hexdigest(),'build_exit':build.returncode}
        summary['phases'].append(row)
        save()
        if build.returncode:
            print(build.stdout.decode()[-1300:],flush=True)
            raise RuntimeError('X1_BRIDGE_BUILD_FAILED')
        run=subprocess.run([sys.executable,'-B',str(test)],env={**os.environ,'X1_PROBE_OUT':str(d)},
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (d/'probe.log').write_bytes(run.stdout)
        row['probe_exit']=run.returncode
        save()
        print(phase,run.returncode,run.stdout.decode()[-1000:],flush=True)
        if phase=='withdrawal':
            assert run.returncode==1 and run.stdout.decode().strip().endswith('AssertionError: X1_COLD_EXISTING_TIMBER_REJECTION')
        else:
            assert run.returncode==0 and 'X1_COLD_EXISTING_TIMBER_REJECTION pass' in run.stdout.decode()
    assert (out/'baseline/source.scene').read_bytes()==(out/'withdrawal/source.scene').read_bytes()==(out/'restore/source.scene').read_bytes()
finally:
    source.write_bytes(original)
    summary['restored_source']=subprocess.run(['git','diff','--quiet','--',str(source)]).returncode==0
    save()
