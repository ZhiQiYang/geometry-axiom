"""Use existing assertions with an explicitly instrumented native executable.

This does not create a registry sidecar or claim official mutation receipts.
The bridge helper's documented instrumented-harness path is used, after the
parent's binary hash is checked. No response or product function is mocked.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['core', 'bridge'])
    parser.add_argument('binary', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('selection', type=Path)
    args = parser.parse_args()
    binary = args.binary.resolve()
    if hashlib.sha256(binary.read_bytes()).hexdigest() != args.sha256:
        raise RuntimeError('instrumented binary changed before execution')
    if binary.with_name(binary.name + '.fingerprint.json').exists():
        raise RuntimeError('an instrumented harness must not impersonate a registry binary')
    selection = json.loads(args.selection.read_text())
    if args.kind == 'core':
        import run_tests
        lookup = {s['scene']: s for s in run_tests.TESTS}
        if not selection or len(set(selection)) != len(selection) or set(selection) - set(lookup):
            raise RuntimeError('selection must name distinct existing scenes')
        run_tests.TESTS = [lookup[name] for name in selection]
        sys.argv = ['run_tests.py', str(binary)]
        return run_tests.main()
    from tests import _bridge
    # The normal finder deliberately requires an official registry receipt.
    # These binaries are private source mutations, exactly like the explicit
    # harnesses used by section_profile_mutation_check.py; they have no sidecar.
    _bridge.find_bridge = lambda: str(binary)
    sys.modules['_bridge'] = _bridge
    import bridge_mutation_oracle
    return bridge_mutation_oracle.main([str(binary), *selection])


if __name__ == '__main__':
    raise SystemExit(main())
