"""Named L4/new-main withdrawals; setup errors never count as a targeted red."""
import argparse
import ast
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import l4_main_fixture_overlay as overlay
import test_l4_native_history as tests
import test_unittest_runner as runner

CASES = {
    'L4_RECONNECT_WITHDRAW_MAIN_OVERLAY': (
        'test_reconnected_main_cohorts_have_original_positive_contracts',
        'L4_MAIN_RECONNECT_NEW_COHORTS', None),
    'L4_RECONNECT_DROP_W1_ACCOUNTING': (
        'test_reconnected_w1_positive_count_still_guards',
        'L4_MAIN_W1_ACCOUNTING_RETAINED', 'W1_NEW_SUITES_REGISTERED_ONCE'),
    'L4_RECONNECT_DROP_U1_ACCOUNTING': (
        'test_reconnected_u1_positive_order_still_guards',
        'L4_MAIN_U1_ACCOUNTING_RETAINED', 'U1_NEW_SUITES_REGISTERED_IN_NEW_FRAGMENT'),
    'L4_RECONNECT_DROP_X1_ACCOUNTING': (
        'test_reconnected_x1_exact_census_still_guards',
        'L4_MAIN_X1_ACCOUNTING_RETAINED', 'X1_NEW_SUITES_EXACT_CENSUS'),
}


def withdraw(name):
    marker = CASES[name][2]
    if marker is None:
        overlay.apply_main_overlay = lambda destination: None
        return
    method = runner.NativeShardCoverage.test_workspace_historical_budget
    source = textwrap.dedent(inspect.getsource(method))
    parsed = ast.parse(source)
    nodes = [node for node in ast.walk(parsed) if isinstance(node, ast.Expr)
             and isinstance(node.value, ast.Call)
             and any(isinstance(child, ast.Constant) and child.value == marker
                     for child in ast.walk(node))]
    if len(nodes) != 1:
        raise AssertionError('L4_RECONNECT_WITHDRAWAL_SITE: ' + marker)
    node = nodes[0]
    lines = source.splitlines(keepends=True)
    mutated = ''.join(lines[:node.lineno - 1] + lines[node.end_lineno:])
    namespace = dict(vars(runner))
    exec(compile(mutated, '<' + name + '>', 'exec'), namespace)
    runner.NativeShardCoverage.test_workspace_historical_budget = namespace[method.__name__]


def probe(name, withdrawn):
    if withdrawn:
        withdraw(name)
    method, marker, _ = CASES[name]
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromName('NativeHistoryContracts.' + method, tests))
    diagnostics = '\n'.join(detail for _, detail in result.failures)
    if result.testsRun != 1 or result.errors or result.skipped:
        return 2
    if result.failures and marker not in diagnostics:
        return 2
    return 1 if result.failures else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe', choices=CASES)
    parser.add_argument('--withdrawn', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.probe:
        return probe(args.probe, args.withdrawn)
    if args.out is None:
        parser.error('--out is required')
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        parser.error('--out must be empty')
    rows = []
    for name, (method, marker, removed) in CASES.items():
        for phase, withdrawn in [('before', False), ('withdrawn', True), ('restored', False)]:
            cmd = [sys.executable, '-B', str(Path(__file__).resolve()), '--probe', name]
            if withdrawn:
                cmd.append('--withdrawn')
            result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=60)
            record = {'name': name, 'phase': phase, 'command': cmd, 'exit': result.returncode,
                      'test': method, 'marker': marker, 'removed_assertion': removed}
            for stream, raw in [('stdout', result.stdout), ('stderr', result.stderr)]:
                target = args.out / (name + '-' + phase + '.' + stream)
                target.write_bytes(raw)
                record[stream + '_sha256'] = hashlib.sha256(raw).hexdigest()
            rows.append(record)
            (args.out / 'withdrawals.json').write_text(json.dumps(rows, indent=2) + '\n')
            if result.returncode != int(withdrawn):
                raise AssertionError(name + ': wrong ' + phase + ' exit ' + str(result.returncode))
    print(json.dumps({'acceptance': False, 'withdrawals': [
        {'name': name, 'marker': row[1], 'exits': [0, 1, 0]} for name, row in CASES.items()
    ]}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
