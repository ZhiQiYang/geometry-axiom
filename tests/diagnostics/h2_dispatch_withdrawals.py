"""Real-source dispatch withdrawals. Local observations, not CI evidence."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FILES = ['geometry-web/framing-recipes.js', 'geometry-web/framing-template-session.js',
         'geometry-web/framing_template_bridge.inc', 'geometry-web/framing_template_transport.py']


def python_probe():
    sys.path.insert(0, str(ROOT / 'tests'))
    from test_h2_recipe_dispatch import DispatchTransport
    failures, errors = [], []
    class Result(unittest.TextTestResult):
        def addFailure(self, test, err):
            failures.append(str(err[1])); super().addFailure(test, err)
        def addError(self, test, err):
            errors.append(str(err[1])); super().addError(test, err)
        def addSubTest(self, test, subtest, err):
            if err:
                (failures if issubclass(err[0], AssertionError) else errors).append(str(err[1]))
            super().addSubTest(test, subtest, err)
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(DispatchTransport))
    print(json.dumps({'tests': result.testsRun, 'failures': failures, 'errors': errors,
                      'skips': len(result.skipped)}, ensure_ascii=False))
    return 0 if result.wasSuccessful() else 1


def run(source, directory, python=False):
    directory.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, H2_DISPATCH_SOURCE_ROOT=str(source))
    command = ([sys.executable, '-B', str(Path(__file__).resolve()), '--probe-python'] if python else
               ['node', '--test', '--test-reporter='+str(ROOT / 'tests/diagnostics/h2_node_assertion_reporter.cjs'),
                str(ROOT / 'tests/test_h2_recipe_dispatch.js')])
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=300)
    (directory / 'stdout').write_bytes(result.stdout)
    (directory / 'stderr').write_bytes(result.stderr)
    if python:
        observed = json.loads(result.stdout)
        failures, errors = observed['failures'], observed['errors']
        if observed['tests'] != 1 or observed['skips']:
            raise RuntimeError('Python probe did not run its complete selected test')
    else:
        events = [json.loads(line) for line in result.stdout.splitlines()]
        failures = [event['message'] for event in events if event['type'] == 'failure' and event['assertion']]
        errors = [event for event in events if event['type'] == 'failure' and not event['assertion']]
        summaries = [event['data'] for event in events if event['type'] == 'summary']
        if not summaries or summaries[-1].get('counts', {}).get('tests') != 8:
            raise RuntimeError('Node probe did not run all eight tests: '+repr(summaries))
        if summaries[-1]['counts'].get('skipped') or summaries[-1]['counts'].get('cancelled'):
            raise RuntimeError('Node probe skipped or cancelled tests')
        observed = {'events': events}
    row = dict(exit=result.returncode, failures=failures, errors=errors, observed=observed)
    (directory / 'result.json').write_text(json.dumps(row, ensure_ascii=False, indent=2)+'\n')
    return row


def main(out):
    changes = [
        ('W01-JS-complete-pair', FILES[0], 't.id===selector.id&&t.version===selector.version',
         't.version===selector.version', 'H2_UNKNOWN_PAIR_NO_FALLBACK', False),
        ('W02-JS-read-protocol', FILES[1], "'framing-template-read/'+chosen.readVersion",
         "'framing-template-read/'+this.template.version", 'H2_NO_VERSION_ONLY_OR_DEFAULT_DISPATCH', False),
        ('W03-native-read-protocol', FILES[2], 'p->read_version', 'p->version',
         'H2_READ_PROTOCOL_IS_EXPLICIT', False),
        ('W04-Python-complete-pair', FILES[3], "READ_PROTOCOLS.get((template['id'], template['version']))",
         "READ_PROTOCOLS.get(('flat-ceiling', template['version']))", 'H2_TRANSPORT_EXPLICIT_READ_PAIR', True),
    ]
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(prefix='h2-dispatch-withdraw-') as folder:
        source = Path(folder)
        originals = {}
        for name in FILES:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            originals[name] = (ROOT / name).read_bytes()
            target.write_bytes(originals[name])
        for name, file, before, after, marker, python in changes:
            text = originals[file].decode()
            if before not in text:
                raise RuntimeError('Withdrawal anchor missing: '+name)
            baseline = run(source, out / name / 'before', python)
            (source / file).write_text(text.replace(before, after))
            withdrawn = run(source, out / name / 'withdrawn', python)
            (source / file).write_bytes(originals[file])
            restored = run(source, out / name / 'restored', python)
            if [r['exit'] for r in (baseline, withdrawn, restored)] != [0, 1, 0]:
                raise RuntimeError('Expected 0/1/0: '+name)
            if any(r['errors'] for r in (baseline, withdrawn, restored)):
                raise RuntimeError('Setup/non-assertion error is not a kill: '+name)
            if not any(marker in message for message in withdrawn['failures']):
                raise RuntimeError('Expected actual AssertionError message missing: '+name)
            rows.append(dict(name=name, file=file, marker=marker,
                             phases=[baseline, withdrawn, restored]))
        for name, data in originals.items():
            if (ROOT / name).read_bytes() != data:
                raise RuntimeError('Product tree changed during withdrawals: '+name)
    report = {'acceptance': False, 'sources': {name: hashlib.sha256(data).hexdigest()
              for name, data in originals.items()}, 'withdrawals': rows}
    (out / 'observed-results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({'withdrawals': len(rows), 'all_phases': [0, 1, 0]}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe-python', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.probe_python:
        raise SystemExit(python_probe())
    if args.out is None:
        parser.error('--out required')
    main(args.out)
