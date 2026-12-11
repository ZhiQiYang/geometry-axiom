"""Named isolation tests for R2054 probes; never a native census or CI receipt.

Run directly, or from the existing R2054_NATIVE_HISTORY Node test. The optional
--root/--probe-source-dir arguments let reviewers test patches without editing
the checkout. All registry mutations are mock views in child processes.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from unittest import mock


NAME = 'node:r03_preview_length'
PEERS = ('node:face_length_overlay', 'node:engineering_override_display')
PENDING_PEERS = ('node:r2054_contract_pending_a', 'node:r2054_contract_pending_b')
# #560 194fd5225 moved the strict receipt guard into historical_native_registry.classify.
GUARD_TRACE = (r'test_unittest_runner\.py", line \d+, in test_workspace_historical_budget\n'
               r'\s+cohorts = historical_native_registry\.classify\(run_all\.ROOT, rows, added\)\n'
               r'(?:\s*[~^]+\n)?'
               r'\s+File "[^"\n]*historical_native_registry\.py", line \d+, in classify\n'
               r'\s+verified = native_registry\.timing_profile\(root\)')
CASES = {
    'existing-own-cost': 'R2054_ADOPTED_EXISTING_COST_REPLACED',
    'pending-peers': 'R2054_PENDING_PEERS_ISOLATED',
    'counted-missing-cost': 'R2054_COUNTED_PEER_MISSING_COST_REJECTED',
    'counted-stale-receipt': 'R2054_COUNTED_PEER_STALE_RECEIPT_REJECTED',
}


def require(condition, marker, details=''):
    if not condition:
        raise AssertionError(marker + ('\n' + details if details else ''))


def snapshot(root):
    paths = [root / 'tests/native_registry.py']
    for folder in ('tests/suites.d', 'tests/native-costs.d'):
        paths.extend(sorted((root / folder).glob('*.json')))
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in paths}


def child(args):
    root = args.root
    sys.path.insert(0, str(root / 'tests'))
    import native_registry
    original_load, original_paths = native_registry.load_registry, native_registry._paths
    original_run_path = runpy.run_path
    before = snapshot(root)
    rows = original_load(root, allow_pending=True)
    by_name = {row['name']: row for row in rows}
    require(NAME in by_name and all(name in by_name for name in PEERS),
            'R2054_ADOPTION_CONTRACT_REAL_INPUTS')
    require(all(by_name[name]['order'].startswith('new/')
                and by_name[name]['expected'].get('mode') == 'count' for name in PEERS),
            'R2054_ADOPTION_CONTRACT_COUNTED_PEERS')
    # These are existing real adopted suites. Their original receipts remain
    # untouched; only the declaration/cost views are varied by the child.
    dropped = set()
    if args.child_case == 'counted-missing-cost':
        dropped.add(PEERS[0])
    dropped_paths = {native_registry.key(name) + '.json' for name in dropped}

    def scenario_load(where, *, allow_pending=False):
        result = deepcopy(original_load(where, allow_pending=True))
        for row in result:
            if row['name'] == NAME and args.child_case == 'existing-own-cost':
                row['expected'] = {'count': 18, 'mode': 'count', 'unit': 'node test'}
            if args.child_case == 'counted-stale-receipt' and row['name'] == PEERS[0]:
                row['execution']['extra_env']['R2054_CONTRACT_CHANGED_DECLARATION'] = '1'
        if args.child_case == 'pending-peers':
            # New sibling declarations are synthetic mock inputs, never
            # persisted or accepted as registry/census evidence. Do not turn
            # a required historical R443/PF6 suite back into a candidate.
            require(not set(PENDING_PEERS) & {row['name'] for row in result},
                    'R2054_ADOPTION_CONTRACT_PENDING_NAMES')
            for name in PENDING_PEERS:
                peer = deepcopy(by_name[NAME])
                peer.update(name=name, order='new/' + native_registry.key(name),
                            expected={'mode': 'pending-ci-census'})
                result.append(peer)
        return result

    with tempfile.TemporaryDirectory(prefix='r2054-adoption-contract-') as directory:
        existing_cost = Path(directory) / (native_registry.key(NAME) + '.json')
        # Deliberately no receipt: this is an existing-path collision fixture,
        # not an assertion that an official import has occurred.
        existing_cost.write_text(json.dumps({
            'kind': 'ci-report', 'name': NAME, 'planning_upper_ms': 123456,
            'schema': 'geometry-native-cost/1', 'source_sha256': '1' * 64,
        }) + '\n', encoding='utf-8')
        existing_bytes = existing_cost.read_bytes()
        pending_cost = Path(directory) / (native_registry.key(PENDING_PEERS[0]) + '.json')
        pending_cost.write_text(json.dumps({
            'kind': 'ci-report', 'name': PENDING_PEERS[0], 'planning_upper_ms': 123456,
            'schema': 'geometry-native-cost/1', 'source_sha256': '2' * 64,
        }) + '\n', encoding='utf-8')
        pending_bytes = pending_cost.read_bytes()

        def scenario_paths(where, folder):
            result = original_paths(where, folder)
            if Path(folder) == native_registry.COSTS:
                result = [path for path in result if path.name not in dropped_paths]
                if args.child_case == 'existing-own-cost':
                    result = [path for path in result if path.name != existing_cost.name]
                    result = sorted([*result, existing_cost])
                elif args.child_case == 'pending-peers':
                    # One pending peer also has a deliberately unusable mock
                    # cost: the isolated view must remove both row and cost.
                    result = sorted([*result, pending_cost])
            return result

        registry_path = root / 'tests/diagnostics/r03_preview_length_registry_probe.py'

        def run_probe(path, *positional, **keywords):
            if Path(path).resolve() != registry_path:
                return original_run_path(path, *positional, **keywords)
            source = (args.probe_source_dir / registry_path.name).read_text(encoding='utf-8')
            namespace = {'__name__': '__main__', '__file__': str(registry_path)}
            exec(compile(source, str(registry_path), 'exec'), namespace)
            return namespace

        adopted_path = root / 'tests/diagnostics/r03_preview_length_adopted_probe.py'
        source = (args.probe_source_dir / adopted_path.name).read_text(encoding='utf-8')
        sys.argv = [str(adopted_path), args.phase]
        try:
            with mock.patch.object(native_registry, 'load_registry', scenario_load), \
                    mock.patch.object(native_registry, '_paths', scenario_paths), \
                    mock.patch.object(runpy, 'run_path', run_probe):
                exec(compile(source, str(adopted_path), 'exec'),
                     {'__name__': '__main__', '__file__': str(adopted_path)})
        finally:
            require(snapshot(root) == before and existing_cost.read_bytes() == existing_bytes
                    and pending_cost.read_bytes() == pending_bytes,
                    'R2054_ADOPTION_CONTRACT_DISK_BYTES_UNCHANGED')
            print('R2054_ADOPTION_CONTRACT_DISK_BYTES_UNCHANGED', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--probe-source-dir', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--child-case', choices=CASES)
    parser.add_argument('--phase', choices=('guard', 'withdrawn'))
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.probe_source_dir = (args.probe_source_dir or args.root / 'tests/diagnostics').resolve()
    if args.child_case:
        require(args.phase is not None, 'R2054_ADOPTION_CONTRACT_PHASE')
        child(args)
        return
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
    results, failures = [], []
    for case, marker in CASES.items():
        runs = []
        phases = ['guard', 'withdrawn', 'guard'] if case in ('existing-own-cost', 'pending-peers') else ['guard', 'withdrawn']
        for index, phase in enumerate(phases):
            command = [sys.executable, '-B', str(Path(__file__).resolve()), '--root', str(args.root),
                       '--probe-source-dir', str(args.probe_source_dir),
                       '--child-case', case, '--phase', phase]
            run = subprocess.run(command, cwd=args.root, capture_output=True, text=True, timeout=60)
            if args.out:
                stem = args.out / f'{case}.{index}.{phase}'
                stem.with_suffix(stem.suffix + '.stdout.log').write_text(run.stdout, encoding='utf-8')
                stem.with_suffix(stem.suffix + '.stderr.log').write_text(run.stderr, encoding='utf-8')
            runs.append(run)
            results.append({'case': case, 'phase': phase, 'exit': run.returncode, 'command': command})
        try:
            detail = '\n'.join(f'{phase}: exit {run.returncode}\n{run.stdout}{run.stderr}'
                               for phase, run in zip(phases, runs))
            require(all('R2054_ADOPTION_CONTRACT_DISK_BYTES_UNCHANGED' in run.stdout for run in runs), marker, detail)
            if case in ('existing-own-cost', 'pending-peers'):
                require([run.returncode for run in runs] == [1, 0, 1], marker, detail)
                for run in (runs[0], runs[2]):
                    require(re.search(GUARD_TRACE, run.stderr) is not None
                            and ('ValueError: R386_NATIVE_COST_RECEIPT_REQUIRED: ' + '0' * 64) in run.stderr,
                            marker, detail)
                require('R2054_REGISTRY_PROBE_PASS' in runs[1].stdout and not runs[1].stderr, marker, detail)
            else:
                require([run.returncode for run in runs] == [1, 1], marker, detail)
                for run in runs:
                    error = ('ValueError: R386_NATIVE_EXACT_COST_COVERAGE: missing=['
                             if case == 'counted-missing-cost'
                             else 'ValueError: R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ')
                    require(error in run.stderr and PEERS[0] in run.stderr
                            and 'in timing_profile' in run.stderr
                            and re.search(GUARD_TRACE, run.stderr) is None, marker, detail)
            print(marker + ': PASS; child exits ' + '/'.join(str(run.returncode) for run in runs), flush=True)
        except AssertionError as error:
            failures.append(str(error))
    if args.out:
        (args.out / 'results.json').write_text(json.dumps({'acceptance': False, 'executions': results,
            'failures': failures}, indent=2) + '\n', encoding='utf-8')
    require(not failures, 'R2054_ADOPTION_CONTRACT', '\n\n'.join(failures))
    print('R2054_ADOPTION_CONTRACT: 4 named checks passed; synthetic diagnostic views only', flush=True)


if __name__ == '__main__':
    main()
