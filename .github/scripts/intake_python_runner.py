#!/usr/bin/env python3
"""Invoke an immutable copy of the repo unittest entry point and frame its result.

The supervisor owns and captures stdout; neither this wrapper nor the tested
Python runtime is a cryptographic attestation of the honesty of the tests.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile


def main(argv):
    if len(argv) != 2:
        return 64
    root, target = (Path(value).resolve() for value in argv)
    target.relative_to(root / 'tests')
    trusted = Path(__file__).resolve().parents[2] / 'tests' / '_unittest_runner.py'
    data = trusted.read_bytes()
    # A separate trusted snapshot is required; never fall back to candidate code.
    if trusted.resolve() == (root / 'tests' / '_unittest_runner.py').resolve():
        raise ValueError('L1_PYTHON_ENTRY_MUST_BE_TRUSTED_COPY')
    namespace = {'__name__': '_geometry_intake_unittest_entry',
                 '__file__': str(root / 'tests' / '_unittest_runner.py')}
    exec(compile(data, str(trusted), 'exec'), namespace)
    with tempfile.TemporaryDirectory(prefix='geometry-intake-unittest-') as temp:
        report_file, log_file = Path(temp) / 'result.json', Path(temp) / 'run.log'
        code = namespace['main']([str(target), '--json-out', str(report_file), '--log', str(log_file)])
        report = json.loads(report_file.read_text(encoding='utf-8'))
        log = log_file.read_text(encoding='utf-8') if log_file.exists() else ''
    print('INTAKE_PYTHON_RESULT ' + json.dumps({'report': report, 'log': log}, ensure_ascii=False), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
