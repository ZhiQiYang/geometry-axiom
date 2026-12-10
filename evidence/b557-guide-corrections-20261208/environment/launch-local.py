from pathlib import Path
import json
import os
import shutil
import subprocess
import time

repo = Path('/tmp/b557-guide-repo')
delivery = Path('/workspace/scratch/dff584e5a447/b557-guide-fix-20261208')
evidence = repo / 'evidence/b557-guide-corrections-20261208'
environment = evidence / 'environment'
environment.mkdir(parents=True, exist_ok=True)
source = delivery / 'repo-files/evidence/b557-guide-corrections-20261208/recheck.cjs'
script = evidence / 'recheck.cjs'
shutil.copyfile(source, script)
for name in ['build.stdout', 'build.stderr']:
    shutil.copyfile(delivery / 'local-validation' / name, environment / name)
env = dict(os.environ)
env.update(APP_URL='http://127.0.0.1:18757/', GEOMETRY_REPO_ROOT=str(repo),
           CHROME='/usr/bin/chromium', OUT=str(evidence / 'raw'),
           GEOMETRY_FEEDBACK_DIR='/tmp/b557-feedback-18757')
command = ['python3', '-u', 'geometry-web/start_local.py', '--port', '18757',
           '--binary-dir', '/tmp/b557-native']
records = []
with (environment / 'service.stdout').open('xb') as so, (environment / 'service.stderr').open('xb') as se:
    service = subprocess.Popen(command, cwd=repo, env=env, stdout=so, stderr=se)
    try:
        deadline = time.monotonic() + 30
        while service.poll() is None and time.monotonic() < deadline:
            if b'http://localhost:18757' in (environment / 'service.stdout').read_bytes():
                break
            time.sleep(0.2)
        for card in ['01', '05']:
            for width in ['1400', '390']:
                argv = ['node', str(script), card, width]
                run = subprocess.run(argv, cwd=repo, env=env)
                row = {'command': argv, 'exit_code': run.returncode}
                records.append(row)
                print(json.dumps(row), flush=True)
    finally:
        if service.poll() is None:
            service.terminate()
            try:
                service.wait(timeout=10)
            except subprocess.TimeoutExpired:
                service.kill()
                service.wait()
        (environment / 'launches.json').write_text(json.dumps({
            'service_command': command, 'service_pid': service.pid,
            'service_exit_code': service.returncode, 'runs': records,
        }, ensure_ascii=False, indent=2) + '\n')
shutil.copyfile(__file__, environment / 'launch-local.py')
