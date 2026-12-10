#!/usr/bin/env python3
"""Own one private official server, probes and browser in one process namespace."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--port', type=int, default=18887)
    parser.add_argument('--binary-dir', type=Path, default=Path('/tmp/b187-runtime'))
    parser.add_argument('--width', type=int, choices=(1400, 390), required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, APP_URL=f'http://127.0.0.1:{args.port}/', WIDTH=str(args.width),
               OUT=str(out / 'browser'), GEOMETRY_FEEDBACK_DIR=str(out / 'feedback'))
    command = [sys.executable, '-u', str(ROOT / 'geometry-web/start_local.py'), '--port', str(args.port),
               '--binary-dir', str(args.binary_dir.resolve())]
    probe = [sys.executable, str(ROOT / 'geometry-web/runtime_version.py'), '--probe', str(args.port)]
    record = {'schema': 'b187-local-run/1', 'sourceRoot': str(ROOT), 'serverCommand': command,
              'probeCommand': probe, 'browserCommand': ['node', 'tests/diagnostics/b187/walk_regression.js'],
              'width': args.width, 'appURL': env['APP_URL'], 'exit': 1}
    with (out / 'server.log').open('wb') as log:
        server = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        record['serverPid'] = server.pid
        try:
            deadline = time.monotonic() + 180
            while True:
                if server.poll() is not None:
                    raise RuntimeError(f'official server exited: {server.returncode}')
                result = subprocess.run(probe, cwd=ROOT, env=env, capture_output=True, text=True)
                if result.returncode == 0:
                    record['runtimeBefore'] = json.loads(result.stdout)
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError('official probe did not pass: ' + result.stderr)
                time.sleep(.25)
            with (out / 'browser.log').open('wb') as browser_log:
                result = subprocess.run(record['browserCommand'], cwd=ROOT, env=env,
                                        stdout=browser_log, stderr=subprocess.STDOUT)
            record['browserExit'] = result.returncode
            result = subprocess.run(probe, cwd=ROOT, env=env, capture_output=True, text=True)
            record['runtimeAfterExit'] = result.returncode
            record['runtimeAfter'] = json.loads(result.stdout) if result.returncode == 0 else result.stderr
            record['exit'] = record['browserExit'] if result.returncode == 0 else 1
        except Exception as error:
            record['error'] = str(error)
        finally:
            # This exact Popen child belongs to this run. Never search for or stop another service.
            server.send_signal(signal.SIGINT)
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
            record['serverFinalExit'] = server.returncode
            (out / 'run.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record['exit']


if __name__ == '__main__':
    raise SystemExit(main())
