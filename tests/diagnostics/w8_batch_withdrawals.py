"""W8 named C withdrawals, exercised by the real native batch tests.

Every case executes baseline / withdrawn / restored probes (0 / 1 / 0).
The source snapshot and each mutation are isolated from the working tree.
One -O0 baseline binary is reused only when the complete restored snapshot
has its exact original bytes; each mutant gets its own -O0 binary.  Reuse is
explicit in the receipts, never presented as a fresh compilation.

Only the nominated assertion, reached in the nominated test method, counts
as a kill.  Compilation, import, seed, process, cleanup and timeout failures
are BLOCKED.  This diagnostic does not replace the official full suite or
performance evidence, and its capacity case withdraws the early diagnostic,
not the remaining native timber-capacity validator.
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parents[2]
SELF = 'tests/diagnostics/w8_batch_withdrawals.py'
BATCH = 'geometry-web/framing_template_batch_bridge.inc'
TEST = 'tests/test_framing_template_batch.py'
CLASS = 'FramingTemplateBatch'

CASES = {
    'W8_OWNER_ENGINEERING': {
        'file': 'geometry-web/engineering_bridge.inc',
        'old': ' && strcmp(g_preview.command,"framing-template-batch-transaction")',
        'new': '',
        'scope': 'Remove batch ownership exclusion from engineering confirm/cancel.',
        'tests': {
            'test_W815_engineering_confirm_cannot_commit_owned_batch':
                ('W8_OWNER_CROSS_ROUTE_REFUSED',),
            'test_W816_engineering_cancel_cannot_withdraw_owned_batch':
                ('W8_OWNER_CROSS_ROUTE_CANCEL',),
        },
    },
    'W8_OWNER_GENERIC_CANCEL': {
        'file': 'geometry-core/transactions.inc',
        # Stack replay: the typed cancel guard follows the Y3 (engineering_batch) form.
        'old': 'if(g_preview.ready&&g_preview.engineering_batch&&!strcmp(g_preview.command,"framing-template-batch-transaction")){scene_error(path,line_no,"Framing template cancellation requires its own token and owner key");return false;}',
        'new': '/* mutation: let generic line cancellation discard the owned batch */',
        'scope': 'Remove batch ownership exclusion from generic line cancel-preview.',
        'tests': {
            'test_W817_line_cancel_preview_cannot_withdraw_owned_batch':
                ('W8_OWNER_CROSS_ROUTE_REFUSED',),
        },
    },
    'W8_CANCEL_ZERO_WRITE': {
        'file': 'geometry-web/framing_template_bridge.inc',
        'old': 'if(cancel){ /* R03_CANCEL_ZERO_WRITE */',
        'new': 'if(cancel){ /* withdrawn cancel isolation */\n'
               '        history_record(&g_world);\n'
               '        if(app_world_candidate_revalidate(g_preview.transaction,&g_world) && '
               'app_world_candidate_publish(g_preview.transaction,&g_world,true))'
               '{identity_commit_serials();++g_definition_revision;}',
        'scope': 'Publish the sealed candidate and record history during batch cancellation.',
        'tests': {
            'test_W801_batch_native_entry_summary_and_cancel':
                ('W8_CANCEL_ZERO_WORLD_HISTORY_IDS',),
        },
    },
    'W8_DUPLICATE_BOUNDARY': {
        'file': BATCH,
        'old': 'for(size_t k=0;k<i;++k)if(b->faces[k].call.boundary==c->boundary){',
        'new': 'for(size_t k=0;k<i;++k)if(false){ /* withdrawn duplicate admission */',
        'scope': 'Withdraw explicit duplicate-boundary admission and its named rejection.',
        'tests': {
            'test_W806_duplicate_boundary_including_other_frame_rejected':
                ('W8_ANY_FACE_REJECTS_WHOLE_BATCH', 'W8_REJECTION_CAUSE'),
        },
    },
    'W8_GLOBAL_SEAL': {
        'file': BATCH,
        'old': 'if((b->global_code=framing_batch_seal(j))){b->count=0;b->counts_complete=false;return true;}',
        'new': '/* withdrawn request-wide seal; per-face parser blames face 0 */',
        'scope': 'Withdraw the request-wide seal check so a stale/foreign seal is attributed to face 0.',
        'tests': {
            'test_W805_each_face_has_explicit_fields_and_scope_whitelist':
                ('W8_GLOBAL_SEAL_NAMES_NO_FACE',),
        },
    },
    'W8_CAPACITY_PREFLIGHT': {
        'file': BATCH,
        'old': 'framing_batch_limit(b,i,"timbers",f->cumulative,WORLD_MAX_TIMBERS);',
        'new': '/* withdrawn timber preflight; full native capacity remains active */',
        'scope': 'Withdraw early cumulative timber capacity reporting at the first overflow face; '
                 'the complete native capacity validator remains active.',
        'tests': {
            'test_W807_global_512_exact_boundary_and_first_overflow_face':
                ('W8_REJECTION_CAUSE',),
        },
    },
    'W8_CAPACITY_RESOURCE_NAME': {
        'file': BATCH,
        'old': 'framing_batch_limit(b,i,"guides",',
        'new': 'framing_batch_limit(b,i,"timbers",',
        'scope': 'Misreport the guide overflow as the timber resource; the rejection itself remains.',
        'tests': {
            'test_W808_guide_and_placement_limits_are_not_timber_capacity':
                ('W8_CAPACITY_RESOURCE',),
        },
    },
    'W8_CAPACITY_REQUIRED_LIMIT': {
        'file': BATCH,
        'old': 'b->faces[i].required=required;b->faces[i].limit=limit;',
        'new': 'b->faces[i].required=limit;b->faces[i].limit=required;',
        'scope': 'Swap the reported required/limit of an overflow row; the rejection itself remains.',
        'tests': {
            'test_W808_guide_and_placement_limits_are_not_timber_capacity':
                ('W8_CAPACITY_REQUIRED_LIMIT',),
        },
    },
    'W8_COMPLETE_FACE_SUPPORT': {
        'file': BATCH,
        'old': 'for(at=0;at<b->count&&ok;++at)ok=framing_template_check_values(w,&b->faces[at].call);',
        'new': 'for(at=0;at<b->count&&ok;++at)ok=true; /* withdrawn per-face actual-value and R43 check */',
        'scope': 'Withdraw per-face D7-value/R43 support checks after complete native validation; '
                 'the later-face 2000 by 3720 fixture must expose incomplete actual support.',
        'tests': {
            'test_W804_later_scope_and_native_failure_are_atomic':
                ('W8_ANY_FACE_REJECTS_WHOLE_BATCH',),
        },
    },
    'W8_PENDING_OWNER_RETAINED': {
        'file': 'geometry-core/transactions.inc',
        # Stack replay: the retained batch is a Y3 exclusive owner, so the one
        # central guard is its registration in reference_preview_exclusive_owner.
        'old': 'if(g_preview.engineering_batch&&!strcmp(g_preview.command,"framing-template-batch-transaction"))return "framing-template-batch";',
        'new': '/* withdrawn central retained-batch owner registration */',
        'scope': 'Withdraw the batch Y3 exclusive-owner registration so a generic line preview can replace '
                 'and destroy the retained owned batch (the Y3 engineering/timber entry guards lose it too).',
        'tests': {
            'test_W820_line_preview_cannot_replace_owned_batch':
                ('W8_PENDING_SURVIVES_LINE_PREVIEW',),
        },
    },
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def manifest(source):
    return {name: sha(data) for name, data in sorted(source.items())}


def manifest_sha(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())


def run(command, *, cwd, env=None, timeout):
    """Keep every exit, including launch/timeouts; kill descendants on POSIX."""
    started = time.monotonic()
    result = {'command': list(map(str, command)), 'cwd': str(cwd), 'started': now(),
              'exit': None, 'timed_out': False, 'stdout': '', 'stderr': ''}
    try:
        process = subprocess.Popen(result['command'], cwd=cwd, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, encoding='utf-8', errors='replace',
                                   start_new_session=os.name != 'nt')
        try:
            result['stdout'], result['stderr'] = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            result['timed_out'] = True
            if os.name != 'nt':
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            result['stdout'], result['stderr'] = process.communicate()
        result['exit'] = process.returncode
    except OSError as error:
        result['launch_error'] = repr(error)
    result['seconds'] = round(time.monotonic() - started, 6)
    return result


def probe(name, binary, out):
    """A failed import/seed/cleanup cannot impersonate a named test assertion."""
    expected = CASES[name]['tests']
    report = {'schema': 'w8-withdrawal-probe/1', 'case': name,
              'expected_markers': expected, 'events': [], 'status': 'BLOCKED', 'exit': 2}
    try:
        report['binary_sha256'] = sha(binary.read_bytes())
        os.environ['GEOMETRY_TEST_BRIDGE'] = str(binary)
        sys.path.insert(0, str(ROOT / 'tests'))
        module = importlib.import_module('test_framing_template_batch')
        test_class = getattr(module, CLASS)

        class NamedResult(unittest.TextTestResult):
            def record(self, test, outcome, error=None, subtest=None):
                method = getattr(test, '_testMethodName', '')
                event = {'test': test.id(), 'method': method, 'outcome': outcome}
                if subtest is not None:
                    event['subtest'] = str(subtest)
                if error is not None:
                    frames = traceback.extract_tb(error[2])
                    event.update(exception=error[0].__name__, message=str(error[1]),
                                 traceback=''.join(traceback.format_exception(*error)),
                                 frames=[{'file': f.filename, 'line': f.lineno, 'name': f.name}
                                         for f in frames])
                    event['in_selected_test_method'] = any(
                        f.name == method and Path(f.filename).resolve() == ROOT / TEST for f in frames)
                    event['markers'] = [marker for marker in expected.get(method, ())
                                        if marker in str(error[1])]
                    event['named_failure'] = (outcome == 'failure'
                                              and issubclass(error[0], AssertionError)
                                              and event['in_selected_test_method']
                                              and bool(event['markers']))
                report['events'].append(event)

            def addSuccess(self, test):
                super().addSuccess(test)
                self.record(test, 'success')

            def addFailure(self, test, error):
                super().addFailure(test, error)
                self.record(test, 'failure', error)

            def addError(self, test, error):
                super().addError(test, error)
                self.record(test, 'error', error)

            def addSkip(self, test, reason):
                super().addSkip(test, reason)
                self.record(test, 'skip')

            def addSubTest(self, test, subtest, error):
                super().addSubTest(test, subtest, error)
                if error is not None:
                    outcome = 'failure' if issubclass(error[0], test.failureException) else 'error'
                    self.record(test, outcome, error, subtest)

        suite = unittest.TestSuite(test_class(method) for method in expected)
        result = unittest.TextTestRunner(verbosity=2, resultclass=NamedResult).run(suite)
        failures = [event for event in report['events'] if event['outcome'] == 'failure']
        report['tests_run'] = result.testsRun
        report['counts'] = {'failures': len(result.failures), 'errors': len(result.errors),
                            'skips': len(result.skipped), 'expected_failures': len(result.expectedFailures),
                            'unexpected_successes': len(result.unexpectedSuccesses)}
        complete = (result.testsRun == len(expected) and not result.errors and not result.skipped
                    and not result.expectedFailures and not result.unexpectedSuccesses)
        if complete and result.wasSuccessful():
            report.update(status='PASS', exit=0)
        elif (complete and failures and all(e.get('named_failure') for e in failures)
              and {e['method'] for e in failures} == set(expected)):
            report.update(status='NAMED_ASSERTION_FAILURE', exit=1)
    except Exception:
        report['runner_error'] = traceback.format_exc()
    report['markers'] = sorted({m for e in report['events'] for m in e.get('markers', ())})
    save(out, report)
    print(json.dumps({'case': name, 'status': report['status'], 'exit': report['exit'],
                      'markers': report['markers']}, sort_keys=True), flush=True)
    return report['exit']


def snapshot(names):
    sys.path.insert(0, str(ROOT / 'tests'))
    import binaries
    fingerprint, closure, registry_command = binaries.compute_fingerprint(binaries.BY_NAME['bridge'])
    source = {name: (ROOT / name).read_bytes() for name in closure}
    for rel in (SELF, TEST, 'tests/test_framing_template.py', 'tests/test_timber_edit.py',
                'tests/geo300_scene_generator.py', 'tests/binaries.py',
                'geometry-core/framing-template/oracle/framing_oracle.py'):
        source[rel] = (ROOT / rel).read_bytes()
    test_class = next(node for node in ast.parse(source[TEST]).body
                      if isinstance(node, ast.ClassDef) and node.name == CLASS)
    methods = {node.name for node in test_class.body if isinstance(node, ast.FunctionDef)}
    plans = []
    for name in names:
        case = CASES[name]
        if case['file'] not in closure:
            raise RuntimeError('Mutation source is absent from native registry closure: ' + name)
        original = source[case['file']]
        needle = case['old'].encode()
        if original.count(needle) != 1:
            raise RuntimeError('Mutation needle must match exactly once: ' + name)
        if not set(case['tests']).issubset(methods):
            raise RuntimeError('Selected test method is missing: ' + name)
        for markers in case['tests'].values():
            for marker in markers:
                if marker.encode() not in source[TEST]:
                    raise RuntimeError('Selected assertion marker is missing: ' + marker)
        plans.append({'name': name, **case, 'needle_matches': 1,
                      'line': original[:original.index(needle)].count(b'\n') + 1,
                      'baseline_file_sha256': sha(original),
                      'withdrawn_file_sha256': sha(original.replace(needle, case['new'].encode()))})
    return source, sorted(closure), fingerprint, registry_command, plans


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--only', action='append', choices=tuple(CASES))
    parser.add_argument('--plan-only', action='store_true', help='Validate needles and tests, without compilation or probes.')
    parser.add_argument('--cc', default=os.environ.get('CC', 'cc'))
    parser.add_argument('--compile-timeout', type=float, default=900)
    parser.add_argument('--probe-timeout', type=float, default=300)
    parser.add_argument('--probe', choices=tuple(CASES), help=argparse.SUPPRESS)
    parser.add_argument('--binary', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--probe-out', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        if args.binary is None or args.probe_out is None:
            parser.error('--probe requires --binary and --probe-out')
        return probe(args.probe, args.binary.resolve(), args.probe_out.resolve())
    if args.out is None:
        parser.error('--out is required for raw immutable evidence')
    out = args.out.resolve()
    if (out / 'report.json').exists() or (out / 'plan.json').exists():
        parser.error('Evidence already exists: choose a fresh --out directory')
    out.mkdir(parents=True, exist_ok=True)
    report = {'schema': 'w8-native-withdrawals/1', 'started': now(), 'status': 'BLOCKED',
              'cases': [], 'compile_flags': ['-std=c11', '-O0'],
              'baseline_reuse': 'Exact restored input and native-source manifest plus unchanged binary bytes; '
                                'probes execute separately in every phase.'}
    try:
        names = list(dict.fromkeys(args.only or CASES))
        source, native_paths, fingerprint, registry_command, plans = snapshot(names)
        inputs = manifest(source)
        native = {name: inputs[name] for name in native_paths}
        report.update(driver_sha256=inputs[SELF], test_sha256=inputs[TEST],
                      input_sha256=inputs, input_manifest_sha256=manifest_sha(inputs),
                      native_source_manifest_sha256=manifest_sha(native),
                      registry_fingerprint=fingerprint, registry_command=registry_command,
                      mutation_plan=plans)
        report['git_head'] = run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, timeout=15)
        if args.plan_only:
            report.update(status='PLAN_ONLY', finished=now())
            save(out / 'plan.json', report)
            print(json.dumps({'status': 'PLAN_ONLY', 'cases': names,
                              'input_manifest_sha256': report['input_manifest_sha256']}, sort_keys=True))
            return 0
        compiler = shutil.which(args.cc)
        if compiler is None:
            raise RuntimeError('Compiler executable is unavailable: ' + args.cc)
        report['compiler_version'] = run([compiler, '--version'], cwd=ROOT, timeout=15)
        with tempfile.TemporaryDirectory(prefix='w8-withdraw-') as temporary:
            directory = Path(temporary)
            for rel, data in source.items():
                target = directory / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)

            def current_hashes():
                return {name: sha((directory / name).read_bytes()) for name in inputs}

            def compile_binary(binary):
                command = [compiler, '-std=c11', '-O0', str(directory / 'geometry-web/web_bridge.c'),
                           '-o', str(binary), '-lm']
                result = run(command, cwd=directory, timeout=args.compile_timeout)
                result.update(reused=False, input_manifest_sha256=manifest_sha(current_hashes()))
                if binary.is_file():
                    result['binary_sha256'] = sha(binary.read_bytes())
                return result

            baseline = directory / ('baseline-bridge.exe' if os.name == 'nt' else 'baseline-bridge')
            baseline_build = compile_binary(baseline)
            save(out / 'baseline-build.json', baseline_build)
            report['baseline_build'] = baseline_build
            if (baseline_build['exit'] != 0 or baseline_build['timed_out']
                    or 'binary_sha256' not in baseline_build):
                raise RuntimeError('Baseline compilation blocked; no mutation is killed.')
            for name in names:
                case = CASES[name]
                target = directory / case['file']
                original = source[case['file']]
                withdrawn = original.replace(case['old'].encode(), case['new'].encode())
                row = {'name': name, 'scope': case['scope'], 'phases': [], 'status': 'BLOCKED'}
                report['cases'].append(row)
                for phase in ('baseline', 'withdrawn', 'restored'):
                    target.write_bytes(withdrawn if phase == 'withdrawn' else original)
                    actual = current_hashes()
                    expected = dict(inputs)
                    if phase == 'withdrawn':
                        expected[case['file']] = sha(withdrawn)
                    if actual != expected:
                        raise RuntimeError('Isolated snapshot changed outside nominated mutation: ' + name)
                    phase_dir = out / name / phase
                    receipt = {'phase': phase, 'file': case['file'],
                               'source_sha256': actual[case['file']],
                               'input_manifest_sha256': manifest_sha(actual),
                               'native_source_manifest_sha256': manifest_sha({n: actual[n] for n in native_paths}),
                               'expected_exit': 1 if phase == 'withdrawn' else 0}
                    if phase == 'withdrawn':
                        binary = directory / (name + ('-bridge.exe' if os.name == 'nt' else '-bridge'))
                        receipt['compile'] = compile_binary(binary)
                    else:
                        binary = baseline
                        if actual != inputs or sha(binary.read_bytes()) != baseline_build['binary_sha256']:
                            raise RuntimeError('Baseline reuse rejected: inputs or binary bytes changed.')
                        receipt['compile'] = {'reused': True, 'from': str(out / 'baseline-build.json'),
                                              'command': baseline_build['command'],
                                              'exit': baseline_build['exit'],
                                              'binary_sha256': baseline_build['binary_sha256'],
                                              'input_manifest_sha256': manifest_sha(actual),
                                              'reason': 'Exact input snapshot restored; original binary hash rechecked.'}
                    build = receipt['compile']
                    if build['exit'] == 0 and not build.get('timed_out') and 'binary_sha256' in build:
                        receipt['binary_sha256'] = sha(binary.read_bytes())
                        env = dict(os.environ, GEOMETRY_TEST_BRIDGE=str(binary),
                                   GEOMETRY_W8_RECEIPTS=str(phase_dir / 'receipts'),
                                   PYTHONPATH=str(directory / 'tests'), PYTHONDONTWRITEBYTECODE='1')
                        probe_out = phase_dir / 'probe.json'
                        receipt['test'] = run([sys.executable, '-B', str(directory / SELF), '--probe', name,
                                               '--binary', str(binary), '--probe-out', str(probe_out)],
                                              cwd=directory, env=env, timeout=args.probe_timeout)
                        if probe_out.is_file():
                            receipt['probe'] = json.loads(probe_out.read_text(encoding='utf-8'))
                        receipt['markers'] = receipt.get('probe', {}).get('markers', [])
                    else:
                        receipt['blocked'] = 'Compiler/launch/timeout failure; not a kill.'
                    row['phases'].append(receipt)
                    save(phase_dir / 'raw.json', receipt)
                    save(out / 'report.json', report)
                    if phase == 'baseline' and receipt.get('test', {}).get('exit') != 0:
                        row['blocked'] = 'Baseline probe failed; mutation not attempted.'
                        break
                target.write_bytes(original)
                row['result'] = [p.get('test', {}).get('exit') for p in row['phases']]
                if (row['result'] == [0, 1, 0]
                    and [p.get('probe', {}).get('status') for p in row['phases']]
                        == ['PASS', 'NAMED_ASSERTION_FAILURE', 'PASS']
                    and all(not p.get('test', {}).get('timed_out') for p in row['phases'])):
                    row['status'] = 'KILLED_0_1_0'
                elif row['result'] == [0, 0, 0]:
                    row['status'] = 'SURVIVED'
                save(out / name / 'case.json', row)
                save(out / 'report.json', report)
                print(name + ': ' + row['status'] + ' ' + repr(row['result']), flush=True)
            # Registry membership is part of freshness too: a newly restored
            # tracked .c/.h/.inc must not silently escape an existing-file check.
            current_source, _, current_fingerprint, _, _ = snapshot(names)
            current_inputs = manifest(current_source)
            added = sorted(set(current_inputs) - set(inputs))
            removed = sorted(set(inputs) - set(current_inputs))
            changed = sorted(set(added + removed) | {
                rel for rel in set(inputs) & set(current_inputs)
                if current_inputs[rel] != inputs[rel]})
            report['final_registry_fingerprint'] = current_fingerprint
            report['final_input_manifest_sha256'] = manifest_sha(current_inputs)
            report['input_set_changes'] = {'added': added, 'removed': removed}
            report['working_tree_inputs_unchanged'] = not changed
            report['changed_inputs'] = changed
            if changed:
                raise RuntimeError('Evidence inputs changed during the run; evidence is not current.')
        if all(row['status'] == 'KILLED_0_1_0' for row in report['cases']):
            report['status'] = 'PASS'
    except Exception:
        report['blocked_error'] = traceback.format_exc()
    report['finished'] = now()
    save(out / 'report.json', report)
    return 0 if report['status'] == 'PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
