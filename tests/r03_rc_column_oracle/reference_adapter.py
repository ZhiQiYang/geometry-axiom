#!/usr/bin/env python3
"""Test-only loader for unchanged issue-205 G sources, not a product generator.

The constructor and independent checker are separate original modules. This
adapter only pins bytes, calls them, and combines their statuses. Ordinary
opening research is deliberately outside this X5 helper's accepted scope.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PINS = {
    'obstacle_oracle.py': '40458176160c02a1c119bf791f1466512e9ba096965f79292cabb14c35c73f55',
    'obstacle_check.py': 'e5a906eb986cab31485287235b838c51c829f3a1d976b4c5fcc02f9ec170ef26',
    'fixtures.py': '7f3b3ace0dfbc9dcc8e0a009c3519bf264df2dad2af63c70b1fe877695c2eb07',
}
REFERENCE = 'geometry-core/framing-template/oracle/framing_oracle.py'
REFERENCE_PIN = '7aa56990aa36abab695aee816c64710ffa60974cf1880879634885259406b359'
_MODULES = {}


def verify_sources(repo_root=REPO):
    records = []
    for name, expected in PINS.items():
        data = (HERE / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise ValueError('X5_G_ORIGINAL_BYTES_CHANGED:' + name)
        records.append(dict(path=name, bytes=len(data), sha256=actual))
    data = (Path(repo_root) / REFERENCE).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != REFERENCE_PIN:
        raise ValueError('X5_POLICY_A_ORIGINAL_BYTES_CHANGED')
    records.append(dict(path=REFERENCE, bytes=len(data), sha256=actual))
    return records


def original(name):
    if name not in PINS:
        raise ValueError('X5_G_UNKNOWN_ORIGINAL')
    if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != PINS[name]:
        raise ValueError('X5_G_ORIGINAL_BYTES_CHANGED:' + name)
    if name not in _MODULES:
        spec = importlib.util.spec_from_file_location('x5_g_' + name[:-3], HERE / name)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULES[name] = module
    return _MODULES[name]


def evaluate(case, repo_root=REPO):
    verify_sources(repo_root)
    if any(o.get('type') == 'hole' for o in case.get('obstacles', [])):
        raise ValueError('X5_G_ORDINARY_OPENING_POLICY_NOT_IN_THIS_HELPER')
    result = original('obstacle_oracle.py').construct(case, repo_root)
    failures = original('obstacle_check.py').check(case, result)
    result['independent_failures'] = failures
    result['status'] = ('conflict' if result['diagnostics'] else
                        'checker_rejected' if failures else 'geometry_ok')
    return result


def frozen_cases():
    """Return original fixtures; consumers explicitly select the RC subset."""
    return original('fixtures.py').cases()


def geometry_members(result):
    """Identity-free comparison shape; no arithmetic or generation here."""
    fields = ('kind', 'role', 'priority', 'axis', 'rect', 'length', 'z0', 'z1')
    rows = [{key: member[key] for key in fields} for member in result['members']]
    return sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', default='column_independent')
    parser.add_argument('--out', type=Path)
    parser.add_argument('--repo', type=Path, default=REPO)
    args = parser.parse_args()
    output = evaluate(frozen_cases()[args.case], args.repo)
    payload = json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2) + '\n'
    if args.out:
        args.out.write_text(payload)
    else:
        print(payload, end='')
    raise SystemExit(0 if output['status'] == 'geometry_ok' else 1)
