#!/usr/bin/env python3
"""Run the Y8 Chromium diagnostic with its own fresh, isolated native service.

The service and browser are children of this one invocation. Every attempt has
new output, raw logs and command metadata. No existing service is reused/stopped.
The current full chain intentionally exits 1 at the unimplemented D07 handoff.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def stop_owned(process):
    if process is None:
        return None
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        return process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        return process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--binary-dir', type=Path)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    out = Path(tempfile.mkdtemp(prefix='y8-' + args.label + '-'))
    binary_dir = args.binary_dir or out / 'native'
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    url = 'http://127.0.0.1:' + str(port) + '/'
    service_argv = [sys.executable, '-B', 'geometry-web/start_local.py', '--port', str(port),
                    '--binary-dir', str(binary_dir)]
    node_argv = ['node', 'tests/diagnostics/y8_pdf_to_schedule_browser.cjs']
    added = {'GEOMETRY_TEST_URL': url, 'GEOMETRY_Y8_ISOLATED': '1',
             'GEOMETRY_Y8_OUT': str(out / 'browser'),
             'GEOMETRY_FEEDBACK_DIR': str(out / 'feedback')}
    for name in ['GEOMETRY_CHROME', 'DEBUG']:
        if os.environ.get(name):
            added[name] = os.environ[name]
    env = dict(os.environ, **added)
    record = {'schema': 'y8-browser-execution/1', 'label': args.label, 'cwd': str(root),
              'env': added, 'startedAt': now(), 'service': {'argv': service_argv},
              'browser': {'argv': node_argv}, 'output': str(out)}
    start = time.monotonic()
    service = browser = None
    exit_code = 2
    handles = {}
    try:
        for name in ['service.stdout.log', 'service.stderr.log', 'browser.stdout.log', 'browser.stderr.log']:
            handles[name] = (out / name).open('wb')
        service = subprocess.Popen(service_argv, cwd=root, env=env,
            stdout=handles['service.stdout.log'], stderr=handles['service.stderr.log'], start_new_session=True)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 180
        startup_errors = []
        while True:
            if service.poll() is not None:
                raise RuntimeError('Y8_SERVICE_EXITED_BEFORE_READY: ' + str(service.returncode))
            try:
                with opener.open(url + 'runtime', timeout=2) as response:
                    runtime = json.load(response)
                if runtime.get('fresh') is True and Path(runtime.get('root', '')).resolve() == root:
                    record['runtime'] = runtime
                    break
                raise RuntimeError('Y8_RUNTIME_NOT_FRESH_OR_WRONG_ROOT: ' + json.dumps(runtime))
            except (OSError, ValueError, RuntimeError) as error:
                startup_errors.append(str(error))
                if time.monotonic() >= deadline:
                    record['startupErrors'] = startup_errors[-10:]
                    raise RuntimeError('Y8_SERVICE_STARTUP_TIMEOUT') from error
                time.sleep(.1)
        record['browser']['startedAt'] = now()
        browser = subprocess.Popen(node_argv, cwd=root, env=env,
            stdout=handles['browser.stdout.log'], stderr=handles['browser.stderr.log'], start_new_session=True)
        try:
            exit_code = browser.wait(timeout=180)
        except subprocess.TimeoutExpired:
            stop_owned(browser)
            exit_code = 124
            record['browser']['timeout'] = True
        record['browser']['exitCode'] = exit_code
        record['browser']['finishedAt'] = now()
    except Exception as error:
        record['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if browser is not None and browser.poll() is None:
            stop_owned(browser)
        record['service']['exitCode'] = stop_owned(service)
        for handle in handles.values():
            handle.close()
        record['exitCode'] = exit_code
        record['seconds'] = time.monotonic() - start
        record['finishedAt'] = now()
        record['logs'] = {}
        for name in handles:
            data = (out / name).read_bytes()
            record['logs'][name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        (out / 'command.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({'exitCode': exit_code, 'output': str(out), 'seconds': record['seconds']}), flush=True)
        for name in ['browser.stdout.log', 'browser.stderr.log']:
            if (out / name).exists():
                print((out / name).read_text(), end='', flush=True)
        if 'error' in record:
            print(record['error'], file=sys.stderr)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
