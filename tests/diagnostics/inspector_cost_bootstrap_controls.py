"""Local fault-injection controls for the derived-host negative fixture.

This is not a native measurement, source receipt, or complete acceptance gate.
It never writes the checkout, invents an accepted cost, or changes API/ZIP bytes
on disk. Each control runs in a child and retains its exact stdout/stderr/exit.

pre-cost: missing inspector cost and an exception from a spoofed throw site.
inspector-cost: run only after the inspector's genuine cost has been adopted.
complete: run only after both genuine costs have been adopted.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import types
from unittest import mock


OWN = 'node:derived_host_presentation'
OTHER = 'node:inspector_scoped_restore'
OWN_STALE = 'R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ' + OWN
OWN_MISSING = "R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:derived_host_presentation'] extra=[]"
OTHER_MISSING = "R386_NATIVE_EXACT_COST_COVERAGE: missing=['node:inspector_scoped_restore'] extra=[]"
TARGET = 'R205D_TARGET_NATIVE_RECEIPT: '
MERGE = '            costs = {**costs, NODE_SUITE: checks.A1V4_ADDED_COSTS[NODE_SUITE]}\n'
FALLBACK = "            accepted = [row for row in rows if row['name'] != NODE_SUITE]"
PHASES = {
    'pre-cost': ('missing_inspector', 'spoof_throw_site'),
    'inspector-cost': ('self_stale_baseline', 'other_missing_after_self_stale',
                       'other_stale_after_self_stale', 'other_corrupt_after_self_stale',
                       'claimed_cost_withdrawal'),
    'complete': ('fresh_normal_path', 'unknown_new_added_cost'),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_helper(root):
    path = root / 'tests/diagnostics/derived_host_registry_adversary.py'
    return path, path.read_text(encoding='utf-8')


def load_helper(root, source, filename):
    # __file__ binds the real checkout; compile's filename records the actually
    # executed source (including an explicitly named withdrawal copy).
    module = types.ModuleType('adversary_control_candidate')
    module.__file__ = str(root / 'tests/diagnostics/derived_host_registry_adversary.py')
    sys.path.insert(0, str(root / 'tests'))
    exec(compile(source, str(filename), 'exec'), module.__dict__)
    if module.ROOT != root:
        raise RuntimeError('control root binding differs from the requested checkout')
    return module


def changed_binding(value):
    changed = copy.deepcopy(value)
    old = changed['declaration_sha256']
    changed['declaration_sha256'] = ('1' if old[0] != '1' else '2') + old[1:]
    return changed


def child(args):
    root = args.root.resolve()
    helper_path, source = read_helper(root)
    filename = helper_path
    events = {'fixture_only': True, 'case': args.child,
              'fallback_entered': False, 'own_binding_faults': 0,
              'other_binding_faults': 0, 'other_missing_faults': 0,
              'other_archive_faults': 0, 'spoof_fallback_tripwire': 0}
    if args.child == 'claimed_cost_withdrawal':
        if source.count(MERGE) != 1:
            raise RuntimeError('claimed-cost withdrawal anchor must occur exactly once')
        source = source.replace(MERGE, '', 1)
        filename = args.events.with_suffix('.withdrawn-helper.py')
        filename.write_text(source, encoding='utf-8')
        events['withdrawn_helper_sha256'] = sha(source.encode())
    module = load_helper(root, source, filename)
    registry, shards = module.registry, module.shards
    fallback_lines = [index for index, line in enumerate(source.splitlines(), 1)
                      if line == FALLBACK]
    if len(fallback_lines) != 1:
        raise RuntimeError('fallback observation anchor must occur exactly once')

    def trace(frame, event, _arg):
        if (event == 'line' and frame.f_code.co_filename == str(filename)
                and frame.f_lineno == fallback_lines[0]):
            events['fallback_entered'] = True
        return trace

    original_binding = registry.measurement_binding
    original_paths = registry._paths
    original_source = registry._source
    original_added = shards.added_suite_costs
    other_path = root / registry.COSTS / (registry.key(OTHER) + '.json')
    own_seen = False

    def inject_binding(actual_root, record):
        nonlocal own_seen
        binding = original_binding(actual_root, record)
        if record['name'] == OWN:
            own_seen = True
            events['own_binding_faults'] += 1
            return changed_binding(binding)
        if (args.child == 'other_stale_after_self_stale'
                and record['name'] == OTHER and own_seen):
            events['other_binding_faults'] += 1
            return changed_binding(binding)
        return binding

    def inject_paths(actual_root, folder):
        paths = original_paths(actual_root, folder)
        if (args.child == 'other_missing_after_self_stale'
                and folder == registry.COSTS and own_seen):
            matches = [path for path in paths if path.name == other_path.name]
            if len(matches) != 1:
                raise RuntimeError('missing-cost control requires exactly one real inspector cost')
            events['other_missing_faults'] += 1
            return [path for path in paths if path.name != other_path.name]
        return paths

    other_digest = None
    if args.child == 'other_corrupt_after_self_stale':
        pointer = json.loads(other_path.read_bytes())
        if pointer['kind'] != 'ci-report' or pointer['name'] != OTHER:
            raise RuntimeError('archive control requires the real inspector ci-report pointer')
        other_digest = pointer['source_sha256']

    def inject_source(actual_root, digest):
        data = original_source(actual_root, digest)
        if (args.child == 'other_corrupt_after_self_stale'
                and own_seen and digest == other_digest):
            data = copy.deepcopy(data)
            original_archive = base64.b64decode(data['archive_base64'], validate=True)
            if not original_archive:
                raise RuntimeError('archive control requires an original nonempty ZIP')
            corrupted = bytes([original_archive[0] ^ 0xff]) + original_archive[1:]
            data['archive_base64'] = base64.b64encode(corrupted).decode('ascii')
            events['other_archive_faults'] += 1
        return data

    def spoof_replay():
        # Same complete message, deliberately NOT the official reader's throw.
        raise ValueError(OWN_STALE)

    def forbidden_fallback():
        events['spoof_fallback_tripwire'] += 1
        raise RuntimeError('CONTROL_SPOOF_ENTERED_FALLBACK')

    def unknown_added():
        # Exact unknown-name pattern of the existing R443 historical control.
        # It is an intentionally rejected in-memory claim, never a cost file.
        return {**original_added(), 'node:r443_unregistered_historical': 1000}

    before_trace = sys.gettrace()
    try:
        with contextlib.ExitStack() as stack:
            if args.child in PHASES['inspector-cost']:
                stack.enter_context(mock.patch.object(registry, 'measurement_binding',
                                                       side_effect=inject_binding))
                stack.enter_context(mock.patch.object(registry, '_paths', side_effect=inject_paths))
                stack.enter_context(mock.patch.object(registry, '_source', side_effect=inject_source))
            elif args.child == 'spoof_throw_site':
                stack.enter_context(mock.patch.object(module, 'replay', side_effect=spoof_replay))
                stack.enter_context(mock.patch.object(shards, 'added_suite_costs',
                                                       side_effect=forbidden_fallback))
            elif args.child == 'unknown_new_added_cost':
                stack.enter_context(mock.patch.object(shards, 'added_suite_costs',
                                                       side_effect=unknown_added))
            elif args.child != 'fresh_normal_path':
                raise RuntimeError('unknown child control')
            sys.settrace(trace)
            if args.child == 'unknown_new_added_cost':
                module.replay()
            else:
                module.main()
    finally:
        sys.settrace(before_trace)
        args.events.write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8')


def judge(case, code, stdout, stderr, events):
    failures = []
    target_lines = [line for line in stderr.splitlines() if line.startswith(TARGET)]
    if code != 1:
        failures.append('expected original child exit 1, got %r' % code)
    if stdout:
        failures.append('unexpected stdout; inspect retained raw before accepting')
    successful_negative = case in ('self_stale_baseline', 'fresh_normal_path')
    if successful_negative:
        if target_lines != [TARGET + OWN_MISSING]:
            failures.append('expected exactly the unchanged original target line')
        if not stderr.rstrip().endswith('ValueError: ' + OWN_MISSING):
            failures.append('expected original missing-self-cost ValueError')
    elif target_lines:
        failures.append('a blocked control must not emit the target-success marker')
    required = {
        'missing_inspector': 'ValueError: ' + OTHER_MISSING,
        'spoof_throw_site': 'ValueError: ' + OWN_STALE,
        'other_missing_after_self_stale': 'ValueError: ' + OTHER_MISSING,
        'other_stale_after_self_stale': 'ValueError: R386_NATIVE_STALE_SUITE_SOURCE_OR_EXECUTION: ' + OTHER,
        'other_corrupt_after_self_stale': 'ValueError: R386_NATIVE_ORIGINAL_CI_ARTIFACT_REQUIRED',
        'claimed_cost_withdrawal': 'AssertionError: R205D_ADVERSARY_CLAIMED_COST_REQUIRED',
    }
    if case in required and not stderr.rstrip().endswith(required[case]):
        failures.append('wrong rejection; expected final line ' + required[case])
    if case == 'unknown_new_added_cost' and not (
            'AssertionError:' in stderr and 'R396_NEW_SUITES_HAVE_INDEPENDENT_CI_RECEIPTS' in stderr):
        failures.append('unknown added cost did not reach the original historical rejection')
    if case != 'missing_inspector':
        if events is None:
            failures.append('missing child observer events')
            return failures
        expect_fallback = case in PHASES['inspector-cost']
        if events.get('fallback_entered') is not expect_fallback:
            failures.append('wrong fallback coverage: %r' % events.get('fallback_entered'))
        if expect_fallback and not events.get('own_binding_faults', 0):
            failures.append('official self-binding fault was not exercised')
        fault_key = {
            'other_missing_after_self_stale': 'other_missing_faults',
            'other_stale_after_self_stale': 'other_binding_faults',
            'other_corrupt_after_self_stale': 'other_archive_faults',
        }.get(case)
        if fault_key and not events.get(fault_key, 0):
            failures.append('requested other-receipt fault was not exercised')
        if case == 'spoof_throw_site' and events.get('spoof_fallback_tripwire') != 0:
            failures.append('spoofed exception entered fallback')
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--phase', choices=PHASES)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--child', choices=[case for cases in PHASES.values() for case in cases
                                          if case != 'missing_inspector'])
    parser.add_argument('--events', type=Path)
    args = parser.parse_args()
    if args.child:
        if args.events is None:
            parser.error('--child requires --events')
        child(args)
        return 0
    if args.phase is None or args.out is None:
        parser.error('parent mode requires --phase and --out')
    root, out = args.root.resolve(), args.out.resolve()
    if out == root or root in out.parents:
        parser.error('--out must be outside the checkout')
    out.mkdir(parents=True, exist_ok=False)
    helper, source = read_helper(root)
    inspector_cost = root / 'tests/native-costs.d/node__inspector_scoped_restore.json'
    if args.phase == 'pre-cost' and inspector_cost.exists():
        raise RuntimeError('pre-cost requires the real inspector cost still to be absent')
    if args.phase != 'pre-cost' and not inspector_cost.is_file():
        raise RuntimeError('this phase requires the real adopted inspector cost')
    bound_paths = ['tests/diagnostics/derived_host_registry_adversary.py',
                   'tests/test_unittest_runner.py', 'tests/native_registry.py',
                   'tests/native_shards.py', 'tests/test_derived_host_presentation.js']
    bindings = {rel: sha((root / rel).read_bytes()) for rel in bound_paths}
    results = []
    for case in PHASES[args.phase]:
        events_path = out / (case + '.events.json')
        if case == 'missing_inspector':
            argv = [sys.executable, '-B', str(helper)]
        else:
            argv = [sys.executable, '-B', str(Path(__file__).resolve()), '--root', str(root),
                    '--child', case, '--events', str(events_path)]
        started = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=root, capture_output=True, timeout=60)
            code, stdout, stderr = result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired as error:
            code, stdout, stderr = None, error.stdout or b'', error.stderr or b''
        (out / (case + '.stdout')).write_bytes(stdout)
        (out / (case + '.stderr')).write_bytes(stderr)
        events = json.loads(events_path.read_bytes()) if events_path.exists() else None
        failures = judge(case, code, stdout.decode('utf-8', errors='replace'),
                         stderr.decode('utf-8', errors='replace'), events)
        row = {'case': case, 'argv': argv, 'exit': code,
               'seconds': time.monotonic() - started,
               'stdout': {'file': case + '.stdout', 'bytes': len(stdout), 'sha256': sha(stdout)},
               'stderr': {'file': case + '.stderr', 'bytes': len(stderr), 'sha256': sha(stderr)},
               'events': events, 'control_passed': not failures, 'failures': failures}
        results.append(row)
        print(json.dumps({'case': case, 'exit': code, 'control_passed': not failures,
                          'failures': failures}, ensure_ascii=False), flush=True)
    unchanged = {rel: sha((root / rel).read_bytes()) == before for rel, before in bindings.items()}
    summary = {'kind': 'local explicit fault-injection controls; not a formal CI receipt',
               'phase': args.phase, 'root': str(root), 'helper_sha256': sha(source.encode()),
               'script_sha256': sha(Path(__file__).read_bytes()), 'source_bindings': bindings,
               'checkout_sources_unchanged': unchanged, 'results': results,
               'passed': all(row['control_passed'] for row in results) and all(unchanged.values())}
    (out / 'results.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n',
                                     encoding='utf-8')
    return 0 if summary['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
