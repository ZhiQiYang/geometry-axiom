#!/usr/bin/env python3
"""Run a Playwright audit with private real App services and preserved raw output.

No product implementation is replaced. The native executables must pass the
repository's existing freshness check. Each run owns its service and browser.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import socket
import subprocess
import sys
import time
import urllib.request


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--compare-root', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('script', type=Path)
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'runner.json').exists() or (out / 'browser.raw').exists():
        raise SystemExit('Use a new output directory; earlier evidence is preserved.')
    (out / 'test-source.cjs').write_bytes(args.script.resolve().read_bytes())
    (out / 'runner-source.py').write_bytes(Path(__file__).read_bytes())
    roots = [args.root.resolve()]
    if args.compare_root:
        roots.append(args.compare_root.resolve())
    environment = dict(os.environ)
    bridge = environment.get('GEOMETRY_TEST_BRIDGE', '/tmp/geometry-tests/bridge')
    model = environment.get('GEOMETRY_MODEL_BASE', '/tmp/geometry-tests/model-base')
    environment.update(GEOMETRY_TEST_BRIDGE=bridge, GEOMETRY_BRIDGE=bridge,
                       GEOMETRY_MODEL_BASE=model, GEOMETRY_DOM_AUDIT_OUT=str(out))
    processes, services = [], []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    t0 = time.monotonic()
    status = 2
    try:
        for index, root in enumerate(roots):
            check = subprocess.run([sys.executable, '-c',
                'from tests import _bridge; print(_bridge.find_bridge())'],
                cwd=root, env=environment, capture_output=True)
            (out / f'freshness-{index}.raw').write_bytes(check.stdout + check.stderr)
            if check.returncode:
                raise RuntimeError('Native freshness rejected the selected source.')
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                port = sock.getsockname()[1]
            env = dict(environment, GEOMETRY_FEEDBACK_DIR=str(out / f'feedback-{index}'))
            log = (out / f'service-{index}.raw').open('wb')
            def stack():
                resource.setrlimit(resource.RLIMIT_STACK,
                    (16777216, resource.getrlimit(resource.RLIMIT_STACK)[1]))
            service = subprocess.Popen([sys.executable, '-u', str(root / 'geometry-web/serve.py'), str(port)],
                cwd=root, env=env, stdout=log, stderr=log, preexec_fn=stack)
            log.close()
            processes.append(service)
            url = f'http://127.0.0.1:{port}/'
            for attempt in range(150):
                if service.poll() is not None:
                    raise RuntimeError('Private App service exited during startup.')
                try:
                    with opener.open(url + 'runtime', timeout=1) as reply:
                        runtime = json.load(reply)
                    break
                except OSError:
                    time.sleep(.1)
            else:
                raise RuntimeError('Private App startup exceeded 15 seconds.')
            if runtime.get('fresh') is not True or Path(runtime.get('root', '')).resolve() != root:
                raise RuntimeError('Runtime identity mismatch.')
            probe = subprocess.run([sys.executable, 'geometry-web/runtime_version.py', '--probe', str(port)],
                                   cwd=root, env=env, capture_output=True)
            (out / f'runtime-probe-{index}.raw').write_bytes(probe.stdout + probe.stderr)
            if probe.returncode:
                raise RuntimeError('Official runtime probe rejected this service.')
            services.append({'root': str(root), 'url': url, 'pid': service.pid,
                             'runtime': runtime, 'head': subprocess.check_output(
                                 ['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()})
            environment['GEOMETRY_TEST_COMPARE_URL' if index else 'GEOMETRY_TEST_URL'] = url
        (out / 'services.json').write_text(json.dumps(services, indent=2) + '\n')
        command = ['node', str(args.script.resolve())]
        print(json.dumps({'command': command, 'services': services}, ensure_ascii=False), flush=True)
        with (out / 'browser.raw').open('wb') as raw:
            browser = subprocess.Popen(command, cwd=roots[0], env=environment,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            processes.append(browser)
            for line in browser.stdout:
                raw.write(line)
                raw.flush()
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
            status = browser.wait()
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=5)
        raw_path = out / 'browser.raw'
        raw = raw_path.read_bytes() if raw_path.exists() else b''
        (out / 'runner.json').write_text(json.dumps({
            'started': started, 'duration_seconds': time.monotonic()-t0,
            'script': str(args.script.resolve()), 'exit': status, 'services': services,
            'raw_bytes': len(raw), 'raw_sha256': hashlib.sha256(raw).hexdigest(),
        }, indent=2) + '\n')
    return status


if __name__ == '__main__':
    raise SystemExit(main())
