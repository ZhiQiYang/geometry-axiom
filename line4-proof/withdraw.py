"""Run the repository's actual P5121 Chromium checks with the two original G2 reversions."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import time

root=Path.cwd()
out=Path(os.environ['RUNNER_TEMP'])/'g2-browser-withdrawals'
out.mkdir()
app=root/'geometry-web/app.js'
original=app.read_bytes()
expected=os.environ['G2_PRODUCT_HEAD']
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip()==expected
cases={row[0]:row for row in runpy.run_path('tests/diagnostics/g2_w1_withdrawals.py')['CASES']}
targets={'G2_W1_DELETE_GUARD_REMOVED':'W1_DELETE_CANNOT_WRITE',
         'G2_W1_POINTERDOWN_FORGETS_MEMBER':'W1_PICK_EXACT_LENGTH_FORMAL_SOURCE_READONLY'}
summary={'source':expected,'app_sha256':hashlib.sha256(original).hexdigest(),'stages':[]}

def record():
    (out/'report.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')

def run(label,marker=None):
    stage=out/label;stage.mkdir()
    feedback=tempfile.mkdtemp(prefix='geometry-g2-witness-'+label+'-',dir='/tmp')
    env=dict(os.environ,GEOMETRY_TEST_URL='http://127.0.0.1:18839/',
             GEOMETRY_FEEDBACK_DIR=feedback,GEOMETRY_CANVAS_MODULE_ONLY='1',
             GEOMETRY_CANVAS_MODULE='P5121',GEOMETRY_CHROME='/usr/bin/google-chrome',
             GEOMETRY_CHROME_FLAGS='--no-sandbox',PYTHONDONTWRITEBYTECODE='1')
    source_hash=hashlib.sha256(app.read_bytes()).hexdigest()
    with (stage/'server.log').open('wb') as log:
        server=subprocess.Popen([sys.executable,'-u','geometry-web/start_local.py','--port','18839'],
                                env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for attempt in range(30):
                if server.poll() is not None:raise RuntimeError('serve failed, '+label)
                probe=subprocess.run([sys.executable,'geometry-web/runtime_version.py','--probe','18839'],
                                     capture_output=True,env=env)
                if probe.returncode==0:break
                time.sleep(1)
            else:raise RuntimeError('runtime probe failed, '+label)
            (stage/'runtime-probe.json').write_bytes(probe.stdout)
            cmd=['node','geometry-web/cdp_test.js']
            with (stage/'stdout.log').open('wb') as stdout,(stage/'stderr.log').open('wb') as stderr:
                test=subprocess.run(cmd,stdout=stdout,stderr=stderr,env=env,timeout=480)
        finally:
            if server.poll() is None:
                os.killpg(server.pid,signal.SIGTERM)
                try:server.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(server.pid,signal.SIGKILL);server.wait(timeout=8)
    text=(stage/'stdout.log').read_text()
    results=[json.loads(line.removeprefix('CDP_RESULT ')) for line in text.splitlines() if line.startswith('CDP_RESULT ')]
    matches=list(re.finditer(r'^P5121 (W1_[A-Z_]+) (1400|390) ✗',text,re.MULTILINE))
    names=[m.group(1)+' '+m.group(2) for m in matches]
    info={'label':label,'command':cmd,'exit':test.returncode,'source_sha256':source_hash,'namedFailures':names,
          'result':results}
    summary['stages'].append(info);record()
    print(label,'source',source_hash,'exit',test.returncode,'namedFailures',names,flush=True)
    if marker is None:
        result,=results
        assert test.returncode==0 and result['completed'] and result['failedAssertions']==0 and result['sections']=={'P5121':23}
        for name in targets.values():
            for width in (1400,390):assert f'P5121 {name} {width} ✓' in text
    else:
        assert test.returncode==1 and matches and matches[0].group(1)==marker,(label,names)
        assert 'FATAL: ' not in text[:matches[0].start()]

run('baseline')
for key,marker in targets.items():
    _,_,_,_,before,after=cases[key]
    pattern=before.encode()
    assert original.count(pattern)==1
    try:
        app.write_bytes(original.replace(pattern,after.encode()))
        run(key,marker)
    finally:app.write_bytes(original)
    assert app.read_bytes()==original
    run(key+'-restored')
assert app.read_bytes()==original
subprocess.run(['git','diff','--exit-code','--','geometry-web/app.js'],check=True)
summary['restored_bytes_exact']=True;summary['ok']=True;record()
