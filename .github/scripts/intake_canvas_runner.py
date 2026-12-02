#!/usr/bin/env python3
"""Fixed module-only Chromium driver; preparation failures never become test red."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def main(argv):
    if len(argv) != 1:
        return 64
    root = Path(argv[0]).resolve()
    chrome = os.environ.get('GEOMETRY_CHROME', '')
    if not Path(chrome).is_file() or not os.access(chrome, os.X_OK):
        print('L1_CHROMIUM_SETUP: executable missing', file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix='geometry-intake-browser-') as directory:
        env = dict(os.environ)
        env.update({'GEOMETRY_FEEDBACK_DIR': str(Path(directory) / 'feedback'),
                    'GEOMETRY_CHROME_PROFILE': str(Path(directory) / 'profile')})
        # Existing official build and freshness contracts, no npm install or manifest shell.
        build = subprocess.run([sys.executable, '-B', str(root / 'geometry-web/start_local.py'), '--build-only'],
                               cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        if build.returncode:
            sys.stderr.buffer.write(b'L1_CHROMIUM_BUILD_FAILED\n' + build.stdout)
            return 2
        log_path = Path(directory) / 'server.log'
        with log_path.open('wb') as log:
            server = subprocess.Popen([sys.executable, '-B', '-u', str(root / 'geometry-web/start_local.py'), '--port', '18839'],
                                      cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                ready = False
                for attempt in range(30):
                    if server.poll() is not None:
                        break
                    probe = subprocess.run([sys.executable, '-B', str(root / 'geometry-web/runtime_version.py'), '--probe', '18839'],
                                           cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
                    if probe.returncode == 0:
                        ready = True
                        break
                    time.sleep(1)
                if not ready:
                    print('L1_CHROMIUM_RUNTIME_NOT_FRESH', file=sys.stderr)
                    return 2
                run = subprocess.run(['node', str(root / 'geometry-web/cdp_test.js')], cwd=root, env=env)
                return run.returncode
            finally:
                if server.poll() is None:
                    server.terminate()
                    try:
                        server.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait(timeout=5)
                # Preserve setup diagnostics, even for success; authoritative CDP stdout remains separate.
                sys.stderr.buffer.write(b'L1_CHROMIUM_SERVER_LOG\n' + log_path.read_bytes())


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
