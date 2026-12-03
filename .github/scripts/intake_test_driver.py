#!/usr/bin/env python3
"""低權限固定測試 driver；建置失敗獨立回報，不能算具名紅。"""
from __future__ import annotations
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def main(argv):
    if len(argv) != 5:
        return 64
    profile,target,root_text,needs_text,timeout_text = argv
    root = Path(root_text).resolve()
    judges = Path(__file__).resolve().parent
    runners = load(judges/'intake_runners.py','intake_driver_profiles')
    capture = load(judges/'intake_capture.py','intake_driver_capture')
    needs = json.loads(needs_text)
    timeout = int(timeout_text)
    known = {'core','bridge','model-base','integrity','gdi','engjson','pf3-algorithm'}
    if not isinstance(needs,list) or not set(needs) <= known or not 0 < timeout <= runners.TIMEOUTS[profile]:
        return 64
    record = {'schema':'geometry-intake-driver/1','profile':profile,'target':target,'needs':needs,
              'build_ok':False,'build_log':'','stdout':'','stderr':'','exit_code':2,'argv':[],'timeout':timeout}
    log = io.StringIO()
    process = None
    try:
        binary_env = {}
        if needs and profile != 'canvas-module':
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                binaries = load(root/'tests/binaries.py','geometry_intake_candidate_binaries')
                results = binaries.build(needs)
                for name,result in results.items():
                    print(json.dumps({'binary':name,'status':result.status,'detail':result.detail},ensure_ascii=False))
                if set(results) != set(needs) or any(not r.ok or r.status == 'n/a' for r in results.values()):
                    raise RuntimeError('L1_BUILD_FAILED')
                infos = binaries.inspect_all(needs)
                for name,info in infos.items():
                    binaries.require_fresh(name,str(info.path))
                binary_env = binaries.env_vars(infos)
        record['build_log'] = log.getvalue()
        record['build_ok'] = True
        command = runners.build_command(profile,target,root,judges,binary_env=binary_env,
                                         chrome='/usr/bin/google-chrome' if profile == 'canvas-module' else None)
        record['argv'] = command['argv']
        env = dict(os.environ)
        env.update(command['env'])
        process = subprocess.Popen(command['argv'],cwd=root,env=env,stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
        out,err = capture.collect_output(process,timeout)
        record.update({'stdout':out.decode('utf-8','strict'),'stderr':err.decode('utf-8','strict'), 'exit_code':process.returncode})
    except Exception as exc:
        record['build_log'] = log.getvalue()
        record['error'] = type(exc).__name__+': '+str(exc)
        if isinstance(exc,subprocess.TimeoutExpired):
            record['stdout'] = (exc.output or b'').decode('utf-8','replace')
            record['stderr'] = (exc.stderr or b'').decode('utf-8','replace')
        record['exit_code'] = 2
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            process.stdout.close()
            process.stderr.close()
    print('INTAKE_TEST_DRIVER_RESULT '+json.dumps(record,ensure_ascii=False),flush=True)
    return record['exit_code']

if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
