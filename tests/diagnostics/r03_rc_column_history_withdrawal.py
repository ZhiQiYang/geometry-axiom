#!/usr/bin/env python3
"""Y2 H slot-preservation 0/1/0 with real bridge replies, in a small source closure.

The same explicitly supplied C1 native bridge is used in all three phases.
Only H project-store bytes are withdrawn; no native compiler result, browser
run, measurement count or CI receipt is claimed by this diagnostic.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
STORE = 'geometry-web/project-store.js'
NAME = 'X5_HISTORY_DROP_ATTACHMENT_SLOT_PRESERVATION'
TEST = 'test_X5_N15_native_reply_host_history_preserves_all_attachments'
ASSERTION = 'X5_NATIVE_HOST_UNDO_WHOLE_COLUMN_GROUP'
NEEDLE = 'if (index < 0) records.push(record); else records[index] = record;'
REPLACEMENT = 'if (index >= 0) records.splice(index, 1); records.push(record);'
TEST_SECONDS = 60


def digest(data):
    return hashlib.sha256(data).hexdigest()


def closure():
    paths = {
        'tests/test_framing_template_rc_column.py',
        'tests/test_framing_template.py', 'tests/test_timber_edit.py',
        'geometry-core/framing-template/oracle/framing_oracle.py',
        'tests/diagnostics/r03_rc_column_history_withdrawal.py',
    }
    pending = ['tests/fixtures/r03_rc_column_input.cjs',
               'tests/fixtures/r03_rc_column_history.cjs']
    visited = set()
    while pending:
        relative = pending.pop()
        if relative in visited:
            continue
        visited.add(relative)
        paths.add(relative)
        for request in re.findall(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", (ROOT / relative).read_text()):
            if request.startswith('.'):
                target = ((ROOT / relative).parent / request).resolve()
                pending.append(str(target.relative_to(ROOT)))
    contents = {name: (ROOT / name).read_bytes() for name in sorted(paths)}
    for name, data in contents.items():
        if (ROOT / name).read_bytes() != data:
            raise RuntimeError('Y2_HISTORY_SOURCE_CHANGED_DURING_SNAPSHOT: ' + name)
    return contents


def phase(directory, contents, product, bridge):
    source = directory / 'source'
    source.mkdir(parents=True)
    for name, data in contents.items():
        target = source / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(product if name == STORE else data)
    temporary = directory / 'tmp'
    temporary.mkdir()
    receipts = directory / 'receipts'
    env = dict(os.environ, GEOMETRY_TEST_BRIDGE=str(bridge),
               GEOMETRY_FRAMING_RECEIPTS=str(receipts),
               PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(temporary))
    command = [sys.executable, '-B', '-m', 'unittest', '-v',
               'test_framing_template_rc_column.FramingRcColumnNative.' + TEST]
    begin = time.monotonic()
    process = subprocess.Popen(command, cwd=source / 'tests', env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=TEST_SECONDS)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    (directory / 'test.stdout').write_bytes(stdout)
    (directory / 'test.stderr').write_bytes(stderr)
    host_file = receipts / (TEST + '.host.json')
    host = json.loads(host_file.read_text()) if host_file.exists() else None
    report = None
    if host:
        try:
            report = json.loads(host['stdout'])
        except (KeyError, json.JSONDecodeError):
            pass
    record = dict(command=command, cwd=str(source / 'tests'), env={key:env[key] for key in ('PATH','CC','PYTHON','PYTHONDONTWRITEBYTECODE','TMPDIR','GEOMETRY_TEST_BRIDGE','GEOMETRY_FRAMING_RECEIPTS') if key in env}, exit=process.returncode,
                  timedOut=timed_out, timeoutSeconds=TEST_SECONDS,
                  seconds=round(time.monotonic() - begin, 3),
                  binarySha256=digest(bridge.read_bytes()), productStoreSha256=digest(product),
                  stdoutFile='test.stdout', stderrFile='test.stderr',
                  stdoutSha256=digest(stdout), stderrSha256=digest(stderr),
                  hostChecks=report.get('checks') if report else None,
                  hostAssertionKilled=bool(host and re.search(
                      r'AssertionError \[ERR_ASSERTION\]: ' + re.escape(ASSERTION) + r'(?:\r?\n|$)',
                      host.get('stderr', ''))))
    (directory / 'test.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--bridge', type=Path, default=os.environ.get('GEOMETRY_TEST_BRIDGE'))
    args = parser.parse_args()
    if not args.bridge:
        parser.error('--bridge or GEOMETRY_TEST_BRIDGE is required')
    bridge = args.bridge.resolve()
    if not bridge.is_file() or not os.access(bridge, os.X_OK):
        raise RuntimeError('Y2_HISTORY_NATIVE_BRIDGE_UNAVAILABLE: ' + str(bridge))
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    contents = closure()
    original = contents[STORE]
    source = original.decode('utf-8')
    if source.count(NEEDLE) != 1:
        raise RuntimeError('Y2_HISTORY_SLOT_WITHDRAWAL_REQUIRES_EXACT_ONE_SITE')
    withdrawn = source.replace(NEEDLE, REPLACEMENT).encode('utf-8')
    original_binary = digest(bridge.read_bytes())
    manifest = [dict(path=name, bytes=len(data), sha256=digest(data)) for name, data in contents.items()]
    (output / 'source-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    phases = {}
    for name, product in [('original', original), ('withdrawn', withdrawn), ('restored', original)]:
        if digest(bridge.read_bytes()) != original_binary:
            raise RuntimeError('Y2_HISTORY_SHARED_BINARY_CHANGED_BEFORE_' + name)
        phases[name] = phase(output / name, contents, product, bridge)
    exits = [phases[name]['exit'] for name in ['original', 'withdrawn', 'restored']]
    full = {'undoWorld': True, 'undoFeatures': True, 'redoWorld': True, 'redoFeatures': True}
    changed = {'undoWorld': True, 'undoFeatures': False, 'redoWorld': True, 'redoFeatures': False}
    accepted = (exits == [0, 1, 0] and not any(record['timedOut'] for record in phases.values())
                and phases['original']['hostChecks'] == full
                and phases['withdrawn']['hostChecks'] == changed
                and phases['withdrawn']['hostAssertionKilled']
                and phases['restored']['hostChecks'] == full
                and all(record['binarySha256'] == original_binary for record in phases.values())
                and digest(bridge.read_bytes()) == original_binary)
    summary = dict(schema='x5-native-host-history-withdrawal/1', name=NAME, accepted=accepted,
                   scope='C native replies plus H attachments; only H source withdrawn',
                   sharedNativeBridge=str(bridge), binarySha256=original_binary,
                   compilation='not performed; the unchanged caller-supplied C1 bridge is used in all phases',
                   assertion=ASSERTION, exits=exits, phases=phases)
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(dict(name=NAME, accepted=accepted, exits=exits), ensure_ascii=False))
    return 0 if accepted else 1


if __name__ == '__main__':
    raise SystemExit(main())
