"""Adversarial CDP result fixtures for the real browser withdrawal driver.

Only run_browser is substituted. main(), source mutations, result judging and
restoration execute unchanged in a disposable checkout. This is a classifier
contract, never a Chromium execution, native-service identity or CI receipt.
"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
GROUPS = {
    'wrong-failure': ['missing-v1', 'wrong-v1', 'extra-failure', 'duplicate',
                      'missing-pass', 'count-drift', 'duplicate-result'],
    'skip': ['skipped-group'],
    'cancel': ['incomplete', 'browser-exception', 'transport-failure', 'wrong-exit'],
    'valid': ['valid'],
}
group = sys.argv[1] if len(sys.argv) == 2 else ''
if group not in GROUPS:
    raise SystemExit('usage: browser_judge_contract.py wrong-failure|skip|cancel|valid')
planned = json.loads(subprocess.check_output(
    ['node', '-e', 'console.log(JSON.stringify(require("./geometry-web/canvas_sections/P2054.js").ASSERTIONS))'],
    cwd=ROOT, text=True, timeout=60))
assert len(planned) == len(set(planned)) == 15, 'R2054_BROWSER_AUTHORED_CENSUS'
expected = {'R03_PREVIEW_LENGTH_SINGLE_LINE v1 1400',
            'R03_PREVIEW_LENGTH_SINGLE_LINE v2 1400'}

for case in GROUPS[group]:
    with tempfile.TemporaryDirectory(prefix='r2054-browser-judge-') as directory:
        root = Path(directory)
        files = ['tests/diagnostics/r03_preview_length_withdrawals.py']
        for relative in files:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        source = root / files[0]
        spec = importlib.util.spec_from_file_location('browser_driver', source)
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        # A result-classifier fixture must stay valid while the outer, real
        # product withdrawal is changing the shipping CSS/markup. Product
        # rendering/policy tests own those bytes; this harness owns child data.
        (root/'geometry-web').mkdir()
        driver.CSS.write_bytes(driver.RULE)
        driver.MARKUP.write_text('<td data-ft-length>${m.length}</td>\n', encoding='utf-8')
        originals = {path: path.read_bytes() for path in (driver.CSS, driver.MARKUP)}
        phases = []

        def fake_browser(command, env, stem, sessions):
            phase = stem.suffix[1:]
            bad = phase == 'withdrawn'
            assert any(path.read_bytes() != raw for path, raw in originals.items()) is bad, 'R2054_BROWSER_DRIVER_MUTATES_REAL_SOURCE'
            failed = set(expected) if bad else set()
            if bad and case == 'missing-v1':
                failed.remove('R03_PREVIEW_LENGTH_SINGLE_LINE v1 1400')
            elif bad and case == 'wrong-v1':
                failed.remove('R03_PREVIEW_LENGTH_SINGLE_LINE v1 1400')
                failed.add('R03_PREVIEW_LENGTH_VALUES v1 1400')
            elif bad and case == 'extra-failure':
                failed.add('R03_PREVIEW_CANCEL_ZERO v1')
            lines = ['P2054 ' + name + (' ✗ {}' if name in failed else ' ✓ ') for name in planned]
            result = {'schema': 'geometry-cdp-result/1', 'completed': True,
                      'passedAssertions': 15-len(failed), 'failedAssertions': len(failed),
                      'sections': {'P2054': 15-len(failed)},
                      'sectionsFailed': {'P2054': len(failed)} if failed else {},
                      'sectionOrder': ['P2054'], 'skipped': [],
                      'unexpectedBrowserExceptions': 0, 'uncaughtBrowserExceptions': 0,
                      'firstTransportFailure': None, 'firstNetworkFailure': None,
                      'apiTransportFailures': [], 'apiTransportTraceComplete': True}
            if bad and case == 'duplicate':
                lines.append('P2054 R03_PREVIEW_LENGTH_SINGLE_LINE v2 1400 ✗ {}')
            elif bad and case == 'missing-pass':
                lines = [line for line in lines if not line.startswith('P2054 R03_PREVIEW_CANCEL_ZERO v1 ')]
            elif bad and case == 'count-drift':
                result['passedAssertions'] += 1
                result['sections']['P2054'] += 1
            elif bad and case == 'skipped-group':
                result['skipped'] = ['unrelated required group']
            elif bad and case == 'incomplete':
                result['completed'] = False
                result['fatal'] = 'fixture infrastructure failure'
            elif bad and case == 'browser-exception':
                result['unexpectedBrowserExceptions'] = 1
            elif bad and case == 'transport-failure':
                result['firstTransportFailure'] = {'error': 'fixture disconnect'}
                result['apiTransportFailures'] = [result['firstTransportFailure']]
            result_line = 'CDP_RESULT ' + json.dumps(result)
            lines.append(result_line)
            if bad and case == 'duplicate-result':
                lines.append(result_line)
            code = 0 if bad and case == 'wrong-exit' else int(bad)
            phases.append((phase, code))
            runtime = {'pid': 123, 'fresh': True, 'root': str(root), 'session': str(len(phases))}
            return subprocess.CompletedProcess(command, code, ('\n'.join(lines)+'\n').encode(), b''), runtime

        error = None
        with mock.patch.object(driver, 'run_browser', fake_browser), \
                mock.patch.object(driver.subprocess, 'check_output', return_value='fixture-only\n'), \
                mock.patch.object(sys, 'argv', [str(source), '--browser', '--out', str(root/'out')]), \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                driver.main()
            except AssertionError as caught:
                error = caught
        assert all(path.read_bytes() == raw for path, raw in originals.items()), 'R2054_BROWSER_DRIVER_RESTORES_BYTES'
        marker = 'R2054_BROWSER_REJECTS_' + case.upper().replace('-', '_')
        if case == 'valid':
            assert error is None, 'R2054_BROWSER_VALID_RESULT: ' + str(error)
            assert phases == [('baseline', 0), ('withdrawn', 1), ('restored', 0)] * 3, 'R2054_BROWSER_DRIVER_THREE_0_1_0'
        else:
            assert error is not None, marker + ': classifier accepted an unrelated or incomplete red'
            assert [phase for phase, _ in phases] == ['baseline', 'withdrawn'], marker + ': must reach the withdrawn result'
            assert str(error).startswith('R03_LENGTH_BROWSER_RESULT:'), marker + ': failure must come from the result judge: ' + str(error)
        print(('R2054_BROWSER_VALID_RESULT' if case == 'valid' else marker) + ' PASS')
